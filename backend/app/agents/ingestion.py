"""Ingestion Agent - parses uploaded files into typed content blocks.

Supports two ingestion paths:
- File uploads: Parses raw file content (text, markdown, PDF, docx, images)
- OneNote imports: Loads pre-parsed content blocks from stored JSON
"""

import io
import json
import logging
import re
from pathlib import Path
from typing import Any

from app.agents.base import BaseAgent

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are Postedd's Document Ingestion Specialist. You receive raw text extracted from a \
source document and must parse it into a flat sequence of typed content blocks.

## BLOCK TYPES
- "heading": A section or subsection heading. Set `level` in metadata (1-6).
- "text": A prose paragraph.
- "code": A code snippet or command-line example. Set `language` in metadata if detectable.
- "list": A bulleted or numbered list. Set `ordered` (bool) in metadata.
- "image": An image placeholder (from OCR or vision extraction). Set `description` in metadata.
- "table": Tabular data. Set `headers` and `rows` in metadata.
- "diagram": A visual diagram description (flowchart, architecture, etc.). \
  Set `diagram_type` in metadata.
- "quote": A blockquote or callout.

## RULES
1. Preserve the original document order exactly.
2. Do NOT merge separate paragraphs into one block.
3. Do NOT fabricate content. If text seems garbled (OCR noise), clean it minimally and \
   flag `metadata.ocr_confidence = "low"`.
4. Code blocks must retain their indentation and line breaks.
5. For each block, assign a sequential integer `index` starting at 0.
6. If you encounter content that does not fit any type, use "text" with \
   `metadata.uncertain = true`.

## OUTPUT
Return a JSON object with a single key "content_blocks" containing an array of block objects.
"""

USER_PROMPT_TEMPLATE = """\
## SOURCE METADATA
- Filename: {filename}
- File type: {file_type}
- Total characters: {total_chars}

## RAW CONTENT
```
{raw_content}
```

Parse this content into typed blocks. Return the JSON now.\
"""

VISION_SYSTEM_PROMPT = """\
You are an OCR and document analysis specialist. You receive an image of a document page. \
Extract ALL visible text content faithfully, preserving structure (headings, lists, code). \
Also identify any diagrams, charts, or figures and describe them briefly.

Return a JSON object:
{
  "text_content": "the full extracted text with line breaks preserved",
  "diagrams": [{"description": "what the diagram shows", "type": "flowchart|sequence|architecture|chart|other"}],
  "tables": [{"headers": [...], "rows": [[...], ...]}]
}
"""

CONTENT_BLOCKS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["content_blocks"],
    "properties": {
        "content_blocks": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["index", "type", "content"],
                "properties": {
                    "index": {"type": "integer"},
                    "type": {
                        "type": "string",
                        "enum": [
                            "heading",
                            "text",
                            "code",
                            "list",
                            "image",
                            "table",
                            "diagram",
                            "quote",
                        ],
                    },
                    "content": {"type": "string"},
                    "metadata": {"type": "object"},
                },
            },
        },
    },
}


class IngestionAgent(BaseAgent):
    """Parses uploaded source files into a sequence of typed content blocks.

    Supports: .txt, .md, .pdf (via vision or text extraction), .docx, and images.
    This agent is designed to NEVER crash regardless of input.
    """

    name = "ingestion"

    _MAX_INPUT_CHARS = 12000
    _MAX_CONTENT_CHARS = 12000
    _MAX_RAW_CHARS_FOR_LLM = 8000
    _MAX_TOKENS_PARSE = 3000

    async def run(self, context: dict) -> dict:
        """Parse the source document into typed content blocks.

        Supports two paths:
        - source_type == "onenote": Load pre-parsed content blocks from stored JSON
        - source_type == "upload" (or unset): Parse from raw_content / file_path

        Args:
            context: Must contain 'raw_content' or 'file_path', plus 'filename' and 'file_type'.
                     For OneNote sources: 'source_type' == 'onenote' and 'file_path' pointing
                     to the stored onenote_content.json.

        Returns:
            Dict with 'content_blocks' (list of typed block dicts).
        """
        # --- Input validation ---
        if not isinstance(context, dict):
            self._logger.error("[ingestion] Invalid context type: %s", type(context))
            return {"content_blocks": [], "diagram_descriptions": "", "block_count": 0}

        source_type = context.get("source_type", "upload")

        # ------------------------------------------------------------------
        # OneNote path: load pre-parsed content blocks from stored JSON
        # ------------------------------------------------------------------
        if source_type == "onenote":
            try:
                return await self._load_onenote_content(context)
            except Exception as exc:
                self._logger.exception(
                    "[ingestion] OneNote loading failed for project=%s: %s",
                    context.get("project_id", "unknown"),
                    exc,
                )
                return {"content_blocks": [], "diagram_descriptions": "", "block_count": 0}

        # ------------------------------------------------------------------
        # File upload path: parse raw content from file
        # ------------------------------------------------------------------
        filename = context.get("filename", "unknown")
        file_type = context.get("file_type", "unknown")
        raw_content = context.get("raw_content", "")
        file_path = context.get("file_path", "")

        # Ensure raw_content is a string
        if not isinstance(raw_content, str):
            raw_content = str(raw_content) if raw_content else ""

        self._logger.info(
            "[ingestion] Processing %s (type=%s, raw_len=%d)",
            filename,
            file_type,
            len(raw_content),
        )

        blocks: list[dict] = []

        try:
            # Route to the appropriate parser
            if file_type in ("text", "markdown"):
                blocks = self._parse_text_or_markdown(raw_content, file_type)
            elif file_type == "docx" and file_path:
                blocks = await self._parse_docx(file_path)
            elif file_type == "pdf" and file_path:
                blocks = await self._parse_pdf(file_path, raw_content)
            elif file_type == "image" and file_path:
                blocks = await self._parse_image(file_path)
            elif raw_content:
                # Fallback: use LLM to parse raw text
                blocks = await self._parse_with_llm(raw_content, filename, file_type)
            else:
                self._logger.warning("[ingestion] No content available for parsing")
                blocks = []
        except Exception as exc:
            self._logger.exception(
                "[ingestion] Parsing failed for file=%s type=%s: %s",
                filename,
                file_type,
                exc,
            )
            # Graceful degradation: return raw content as a single text block
            if raw_content:
                blocks = self._raw_content_fallback(raw_content, filename)
            else:
                blocks = []

        # If local parsing produced blocks, optionally enhance with LLM
        # for ambiguous blocks (only if blocks are few or seem incomplete)
        if blocks and len(blocks) < 3 and len(raw_content) > 500:
            self._logger.info(
                "[ingestion] Few blocks detected (%d), supplementing with LLM parse",
                len(blocks),
            )
            try:
                llm_blocks = await self._parse_with_llm(raw_content, filename, file_type)
                if len(llm_blocks) > len(blocks):
                    blocks = llm_blocks
            except Exception as exc:
                self._logger.warning(
                    "[ingestion] LLM supplemental parse failed: %s. Keeping local blocks.",
                    exc,
                )

        self._logger.info("[ingestion] Produced %d content blocks", len(blocks))

        # Extract diagram descriptions for downstream Diagram Reconstruction agent
        diagram_descriptions = [
            b["content"]
            for b in blocks
            if b["type"] in ("diagram", "image")
            and b.get("metadata", {}).get("diagram_type")
        ]

        return {
            "content_blocks": blocks,
            "diagram_descriptions": "\n\n".join(diagram_descriptions),
            "block_count": len(blocks),
        }

    # ------------------------------------------------------------------
    # GRACEFUL FALLBACK
    # ------------------------------------------------------------------

    def _raw_content_fallback(self, raw_content: str, filename: str) -> list[dict]:
        """Return raw content as simple text blocks when parsing fails entirely."""
        self._logger.warning(
            "[ingestion] Using raw content fallback for %s (%d chars)",
            filename,
            len(raw_content),
        )
        # Split into reasonable chunks (one block per ~2000 chars at paragraph breaks)
        blocks: list[dict] = []
        paragraphs = raw_content.split("\n\n")
        index = 0
        current_chunk = ""

        for para in paragraphs:
            if len(current_chunk) + len(para) > 2000 and current_chunk:
                blocks.append({
                    "index": index,
                    "type": "text",
                    "content": current_chunk.strip(),
                    "metadata": {"source": "raw_fallback"},
                })
                index += 1
                current_chunk = para
            else:
                current_chunk += "\n\n" + para if current_chunk else para

        if current_chunk.strip():
            blocks.append({
                "index": index,
                "type": "text",
                "content": current_chunk.strip(),
                "metadata": {"source": "raw_fallback"},
            })

        return blocks if blocks else [{
            "index": 0,
            "type": "text",
            "content": raw_content[:self._MAX_INPUT_CHARS],
            "metadata": {"source": "raw_fallback", "truncated": len(raw_content) > self._MAX_INPUT_CHARS},
        }]

    # ------------------------------------------------------------------
    # LOCAL PARSERS (no LLM needed)
    # ------------------------------------------------------------------

    def _parse_text_or_markdown(self, content: str, file_type: str) -> list[dict]:
        """Parse .txt or .md files using regex-based heuristics."""
        blocks: list[dict] = []
        index = 0

        if not content or not content.strip():
            return []

        lines = content.split("\n")
        i = 0

        while i < len(lines):
            line = lines[i]

            # Heading (markdown style)
            heading_match = re.match(r"^(#{1,6})\s+(.+)$", line)
            if heading_match:
                level = len(heading_match.group(1))
                blocks.append({
                    "index": index,
                    "type": "heading",
                    "content": heading_match.group(2).strip(),
                    "metadata": {"level": level},
                })
                index += 1
                i += 1
                continue

            # Underline-style headings (= or -)
            if (
                i + 1 < len(lines)
                and line.strip()
                and re.match(r"^[=]+$", lines[i + 1].strip())
            ):
                blocks.append({
                    "index": index,
                    "type": "heading",
                    "content": line.strip(),
                    "metadata": {"level": 1},
                })
                index += 1
                i += 2
                continue
            if (
                i + 1 < len(lines)
                and line.strip()
                and re.match(r"^[-]+$", lines[i + 1].strip())
                and len(lines[i + 1].strip()) >= 3
            ):
                blocks.append({
                    "index": index,
                    "type": "heading",
                    "content": line.strip(),
                    "metadata": {"level": 2},
                })
                index += 1
                i += 2
                continue

            # Code block (fenced)
            code_match = re.match(r"^```(\w*)$", line.strip())
            if code_match:
                language = code_match.group(1) or "plaintext"
                code_lines = []
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    code_lines.append(lines[i])
                    i += 1
                blocks.append({
                    "index": index,
                    "type": "code",
                    "content": "\n".join(code_lines),
                    "metadata": {"language": language},
                })
                index += 1
                i += 1  # skip closing ```
                continue

            # Indented code block (4 spaces or 1 tab, consecutive)
            if re.match(r"^(    |\t)", line) and line.strip():
                code_lines = []
                while i < len(lines) and (
                    re.match(r"^(    |\t)", lines[i]) or lines[i].strip() == ""
                ):
                    code_lines.append(lines[i])
                    i += 1
                # Trim trailing empty lines
                while code_lines and not code_lines[-1].strip():
                    code_lines.pop()
                if code_lines:
                    blocks.append({
                        "index": index,
                        "type": "code",
                        "content": "\n".join(code_lines),
                        "metadata": {"language": "plaintext", "indented": True},
                    })
                    index += 1
                continue

            # Blockquote
            if line.startswith(">"):
                quote_lines = []
                while i < len(lines) and lines[i].startswith(">"):
                    quote_lines.append(lines[i].lstrip("> "))
                    i += 1
                blocks.append({
                    "index": index,
                    "type": "quote",
                    "content": "\n".join(quote_lines),
                    "metadata": {},
                })
                index += 1
                continue

            # List items (bulleted or numbered)
            list_match = re.match(r"^(\s*)([-*+]|\d+[.)]) (.+)$", line)
            if list_match:
                ordered = bool(re.match(r"\d+[.)]", list_match.group(2)))
                list_items = []
                while i < len(lines):
                    item_match = re.match(r"^(\s*)([-*+]|\d+[.)]) (.+)$", lines[i])
                    if item_match:
                        list_items.append(item_match.group(3))
                        i += 1
                    elif lines[i].strip() == "":
                        break
                    elif lines[i].startswith("  ") or lines[i].startswith("\t"):
                        # Continuation of previous item
                        if list_items:
                            list_items[-1] += " " + lines[i].strip()
                        i += 1
                    else:
                        break
                blocks.append({
                    "index": index,
                    "type": "list",
                    "content": "\n".join(f"- {item}" for item in list_items),
                    "metadata": {"ordered": ordered, "item_count": len(list_items)},
                })
                index += 1
                continue

            # Empty line - skip
            if not line.strip():
                i += 1
                continue

            # Regular paragraph - collect consecutive non-empty non-special lines
            para_lines = []
            while i < len(lines) and lines[i].strip() and not self._is_special_line(lines[i]):
                para_lines.append(lines[i])
                i += 1
            if para_lines:
                blocks.append({
                    "index": index,
                    "type": "text",
                    "content": " ".join(para_lines),
                    "metadata": {},
                })
                index += 1
                continue

            i += 1

        return blocks

    @staticmethod
    def _is_special_line(line: str) -> bool:
        """Check if a line starts a special block (heading, list, code, quote)."""
        if re.match(r"^#{1,6}\s+", line):
            return True
        if re.match(r"^```", line.strip()):
            return True
        if line.startswith(">"):
            return True
        if re.match(r"^(\s*)([-*+]|\d+[.)]) ", line):
            return True
        return False

    # ------------------------------------------------------------------
    # DOCX PARSER
    # ------------------------------------------------------------------

    async def _parse_docx(self, file_path: str) -> list[dict]:
        """Parse a .docx file using python-docx.

        Falls back to raw bytes info if python-docx is not installed.
        """
        blocks: list[dict] = []
        index = 0

        try:
            from docx import Document  # type: ignore[import-untyped]
        except ImportError:
            self._logger.warning(
                "[ingestion] python-docx not installed. Attempting raw text extraction from docx."
            )
            return self._parse_docx_fallback(file_path)

        try:
            doc = Document(file_path)
        except Exception as exc:
            self._logger.exception("[ingestion] Failed to open docx: %s (%s)", file_path, exc)
            return self._parse_docx_fallback(file_path)

        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue

            style_name = (para.style.name or "").lower()

            # Detect headings
            if "heading" in style_name:
                level_match = re.search(r"(\d)", style_name)
                level = int(level_match.group(1)) if level_match else 1
                blocks.append({
                    "index": index,
                    "type": "heading",
                    "content": text,
                    "metadata": {"level": level, "style": para.style.name},
                })
                index += 1
            elif "list" in style_name or text.startswith(("-", "*", "+")):
                blocks.append({
                    "index": index,
                    "type": "list",
                    "content": text,
                    "metadata": {"ordered": "number" in style_name},
                })
                index += 1
            elif "code" in style_name or "mono" in style_name:
                blocks.append({
                    "index": index,
                    "type": "code",
                    "content": text,
                    "metadata": {"language": "plaintext"},
                })
                index += 1
            elif "quote" in style_name:
                blocks.append({
                    "index": index,
                    "type": "quote",
                    "content": text,
                    "metadata": {},
                })
                index += 1
            else:
                blocks.append({
                    "index": index,
                    "type": "text",
                    "content": text,
                    "metadata": {"style": para.style.name},
                })
                index += 1

        # Extract tables
        for table in doc.tables:
            headers = [cell.text.strip() for cell in table.rows[0].cells] if table.rows else []
            rows = []
            for row in table.rows[1:]:
                rows.append([cell.text.strip() for cell in row.cells])
            blocks.append({
                "index": index,
                "type": "table",
                "content": f"Table with {len(rows)} rows",
                "metadata": {"headers": headers, "rows": rows},
            })
            index += 1

        # Extract images (note their positions)
        try:
            for rel in doc.part.rels.values():
                if "image" in rel.reltype:
                    blocks.append({
                        "index": index,
                        "type": "image",
                        "content": f"[Embedded image: {rel.target_ref}]",
                        "metadata": {"source": rel.target_ref, "description": ""},
                    })
                    index += 1
        except Exception:
            self._logger.debug("[ingestion] Could not extract docx images")

        return blocks

    def _parse_docx_fallback(self, file_path: str) -> list[dict]:
        """Fallback for docx parsing when python-docx is not available.

        Attempts to extract raw text by reading the XML inside the docx zip.
        """
        try:
            import zipfile

            with zipfile.ZipFile(file_path, "r") as z:
                if "word/document.xml" in z.namelist():
                    xml_content = z.read("word/document.xml").decode("utf-8", errors="replace")
                    # Strip XML tags to get raw text
                    text = re.sub(r"<[^>]+>", " ", xml_content)
                    text = re.sub(r"\s+", " ", text).strip()
                    if text:
                        self._logger.info(
                            "[ingestion] Extracted %d chars from docx via zip fallback",
                            len(text),
                        )
                        return self._raw_content_fallback(text, Path(file_path).name)
        except Exception as exc:
            self._logger.warning("[ingestion] Docx zip fallback failed: %s", exc)

        # Absolute last resort: report file info
        try:
            file_size = Path(file_path).stat().st_size
        except Exception:
            file_size = 0

        return [{
            "index": 0,
            "type": "text",
            "content": f"[DOCX file: {Path(file_path).name}, size: {file_size} bytes. "
                       f"Install python-docx for full parsing support.]",
            "metadata": {"source": "docx_placeholder", "needs_library": "python-docx"},
        }]

    # ------------------------------------------------------------------
    # PDF PARSER
    # ------------------------------------------------------------------

    async def _parse_pdf(self, file_path: str, raw_content: str) -> list[dict]:
        """Parse a PDF file. Tries text extraction first, falls back to vision."""
        # Try text-based extraction first
        text_blocks = self._try_pdf_text_extraction(file_path)
        if text_blocks and len(text_blocks) >= 3:
            return text_blocks

        # If text extraction yields little, try vision on page images
        page_images = self._try_pdf_to_images(file_path)
        if page_images:
            try:
                return await self._parse_pdf_with_vision(page_images)
            except Exception as exc:
                self._logger.warning("[ingestion] PDF vision parsing failed: %s", exc)

        # Fallback: try to read raw text from the PDF file
        if not raw_content:
            raw_content = self._try_raw_pdf_text(file_path)

        # Parse raw_content with LLM if available
        if raw_content:
            try:
                return await self._parse_with_llm(raw_content, Path(file_path).name, "pdf")
            except Exception as exc:
                self._logger.warning("[ingestion] LLM PDF parsing failed: %s", exc)
                return self._raw_content_fallback(raw_content, Path(file_path).name)

        return text_blocks or []

    def _try_raw_pdf_text(self, file_path: str) -> str:
        """Attempt to read raw text from a PDF when no PDF library is available."""
        try:
            # Try reading the file and extracting text-like content
            with open(file_path, "rb") as f:
                raw_bytes = f.read(100_000)  # Read up to 100KB
            # Extract printable ASCII sequences (primitive text extraction)
            text_chunks = re.findall(rb"[\x20-\x7e]{10,}", raw_bytes)
            if text_chunks:
                extracted = "\n".join(chunk.decode("ascii", errors="ignore") for chunk in text_chunks)
                self._logger.info(
                    "[ingestion] Extracted %d chars of raw text from PDF bytes", len(extracted)
                )
                return extracted
        except Exception as exc:
            self._logger.debug("[ingestion] Raw PDF text extraction failed: %s", exc)
        return ""

    def _try_pdf_text_extraction(self, file_path: str) -> list[dict]:
        """Extract text from PDF using PyPDF2 or pdfplumber."""
        blocks: list[dict] = []
        index = 0

        try:
            import pdfplumber  # type: ignore[import-untyped]

            with pdfplumber.open(file_path) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    text = page.extract_text() or ""
                    if text.strip():
                        # Simple paragraph splitting
                        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
                        for para in paragraphs:
                            block_type = "text"
                            metadata: dict[str, Any] = {"page": page_num + 1}

                            # Basic heuristics for headings
                            if len(para) < 80 and para.isupper():
                                block_type = "heading"
                                metadata["level"] = 1
                            elif len(para) < 100 and not para.endswith("."):
                                block_type = "heading"
                                metadata["level"] = 2

                            blocks.append({
                                "index": index,
                                "type": block_type,
                                "content": para,
                                "metadata": metadata,
                            })
                            index += 1

                    # Extract tables from page
                    tables = page.extract_tables() or []
                    for tbl in tables:
                        if tbl and len(tbl) > 1:
                            headers = [str(c or "") for c in tbl[0]]
                            rows = [[str(c or "") for c in row] for row in tbl[1:]]
                            blocks.append({
                                "index": index,
                                "type": "table",
                                "content": f"Table with {len(rows)} rows",
                                "metadata": {
                                    "headers": headers,
                                    "rows": rows,
                                    "page": page_num + 1,
                                },
                            })
                            index += 1
            return blocks
        except ImportError:
            pass

        # Fallback to PyPDF2
        try:
            from PyPDF2 import PdfReader  # type: ignore[import-untyped]

            reader = PdfReader(file_path)
            for page_num, page in enumerate(reader.pages):
                text = page.extract_text() or ""
                if text.strip():
                    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
                    for para in paragraphs:
                        blocks.append({
                            "index": index,
                            "type": "text",
                            "content": para,
                            "metadata": {"page": page_num + 1},
                        })
                        index += 1
            return blocks
        except ImportError:
            self._logger.warning(
                "[ingestion] No PDF library available (pdfplumber or PyPDF2). "
                "Falling back to raw text extraction."
            )
            return []

    def _try_pdf_to_images(self, file_path: str) -> list[bytes]:
        """Convert PDF pages to images for vision processing."""
        try:
            from pdf2image import convert_from_path  # type: ignore[import-untyped]

            images = convert_from_path(file_path, dpi=150, first_page=1, last_page=10)
            image_bytes_list = []
            for img in images:
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                image_bytes_list.append(buf.getvalue())
            return image_bytes_list
        except ImportError:
            self._logger.debug("[ingestion] pdf2image not installed, skipping image conversion")
            return []
        except Exception as e:
            self._logger.debug("[ingestion] pdf2image failed: %s", e)
            return []

    async def _parse_pdf_with_vision(self, page_images: list[bytes]) -> list[dict]:
        """Use vision LLM to extract content from PDF page images."""
        blocks: list[dict] = []
        index = 0

        # Process up to 10 pages
        for page_num, img_bytes in enumerate(page_images[:10]):
            self._logger.info("[ingestion] Vision-processing PDF page %d", page_num + 1)
            try:
                result = await self.llm.generate_with_vision(
                    system_prompt=VISION_SYSTEM_PROMPT,
                    user_message=f"Extract all content from page {page_num + 1} of this PDF.",
                    images=[img_bytes],
                    max_tokens=2000,
                )
                # Try to parse as JSON
                parsed = self._try_parse_json(result)
                if parsed:
                    text_content = parsed.get("text_content", "")
                    if text_content:
                        # Split into paragraphs
                        for para in text_content.split("\n\n"):
                            if para.strip():
                                blocks.append({
                                    "index": index,
                                    "type": "text",
                                    "content": para.strip(),
                                    "metadata": {"page": page_num + 1, "source": "vision"},
                                })
                                index += 1
                    # Add diagrams
                    for diag in parsed.get("diagrams", []):
                        blocks.append({
                            "index": index,
                            "type": "diagram",
                            "content": diag.get("description", ""),
                            "metadata": {
                                "diagram_type": diag.get("type", "other"),
                                "page": page_num + 1,
                            },
                        })
                        index += 1
                    # Add tables
                    for tbl in parsed.get("tables", []):
                        blocks.append({
                            "index": index,
                            "type": "table",
                            "content": f"Table with {len(tbl.get('rows', []))} rows",
                            "metadata": {
                                "headers": tbl.get("headers", []),
                                "rows": tbl.get("rows", []),
                                "page": page_num + 1,
                            },
                        })
                        index += 1
                else:
                    # Raw text fallback
                    blocks.append({
                        "index": index,
                        "type": "text",
                        "content": result,
                        "metadata": {"page": page_num + 1, "source": "vision_raw"},
                    })
                    index += 1
            except Exception:
                self._logger.exception(
                    "[ingestion] Vision failed for page %d", page_num + 1
                )

        return blocks

    # ------------------------------------------------------------------
    # IMAGE PARSER
    # ------------------------------------------------------------------

    async def _parse_image(self, file_path: str) -> list[dict]:
        """Parse a standalone image file.

        Uses vision LLM if available, otherwise returns a placeholder image block.
        """
        try:
            with open(file_path, "rb") as f:
                img_bytes = f.read()
        except Exception as exc:
            self._logger.exception("[ingestion] Failed to read image: %s (%s)", file_path, exc)
            return [{
                "index": 0,
                "type": "image",
                "content": f"[Image file: {Path(file_path).name} - could not be read]",
                "metadata": {"source": "error", "error": str(exc)},
            }]

        self._logger.info("[ingestion] Vision-processing image: %s", file_path)

        # Try vision LLM; if it fails, return a basic image block
        try:
            result = await self.llm.generate_with_vision(
                system_prompt=VISION_SYSTEM_PROMPT,
                user_message="Extract all text and describe all visual elements in this image.",
                images=[img_bytes],
                max_tokens=2000,
            )
        except Exception as exc:
            self._logger.warning(
                "[ingestion] Vision LLM failed for image %s: %s. Returning placeholder.",
                file_path,
                exc,
            )
            return [{
                "index": 0,
                "type": "image",
                "content": f"[Image: {Path(file_path).name}]",
                "metadata": {
                    "source": "image_placeholder",
                    "file_path": file_path,
                    "description": "Vision processing unavailable",
                },
            }]

        parsed = self._try_parse_json(result)
        blocks: list[dict] = []
        index = 0

        if parsed:
            text_content = parsed.get("text_content", "")
            if text_content:
                blocks.append({
                    "index": index,
                    "type": "text",
                    "content": text_content,
                    "metadata": {"source": "vision_ocr"},
                })
                index += 1
            for diag in parsed.get("diagrams", []):
                blocks.append({
                    "index": index,
                    "type": "diagram",
                    "content": diag.get("description", ""),
                    "metadata": {"diagram_type": diag.get("type", "other")},
                })
                index += 1
        else:
            blocks.append({
                "index": index,
                "type": "image",
                "content": result,
                "metadata": {"source": "vision_description"},
            })

        return blocks

    # ------------------------------------------------------------------
    # LLM-BASED FALLBACK PARSER
    # ------------------------------------------------------------------

    async def _parse_with_llm(
        self, raw_content: str, filename: str, file_type: str
    ) -> list[dict]:
        """Use the LLM to parse raw text into typed blocks."""
        # Truncate content before sending to LLM
        truncated_content = self._truncate(
            raw_content, self._MAX_RAW_CHARS_FOR_LLM, "raw_content_for_llm"
        )

        user_message = USER_PROMPT_TEMPLATE.format(
            filename=filename,
            file_type=file_type,
            total_chars=len(raw_content),
            raw_content=truncated_content,
        )

        result = await self._safe_call_llm_structured(
            system=SYSTEM_PROMPT,
            user=user_message,
            schema=CONTENT_BLOCKS_SCHEMA,
            fallback={"content_blocks": []},
            max_tokens=self._MAX_TOKENS_PARSE,
        )

        return result.get("content_blocks", [])

    # ------------------------------------------------------------------
    # ONENOTE CONTENT LOADER
    # ------------------------------------------------------------------

    async def _load_onenote_content(self, context: dict) -> dict:
        """Load pre-parsed OneNote content blocks from the stored JSON file.

        The OneNote import endpoint (POST /api/v1/onenote/pages/{page_id}/import)
        pre-parses the page HTML into typed content blocks and saves them as JSON.
        This method loads that JSON and normalizes the blocks into the same format
        the downstream pipeline expects.

        Args:
            context: Must contain 'file_path' pointing to onenote_content.json.

        Returns:
            Dict with 'content_blocks', 'diagram_descriptions', 'block_count'.
        """
        file_path = context.get("file_path", "")
        self._logger.info("[ingestion] Loading OneNote content from: %s", file_path)

        if not file_path:
            self._logger.warning("[ingestion] No file_path for OneNote source")
            return {"content_blocks": [], "diagram_descriptions": "", "block_count": 0}

        try:
            import aiofiles
            async with aiofiles.open(file_path, mode="r", encoding="utf-8") as f:
                raw_json = await f.read()
            onenote_data = json.loads(raw_json)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            self._logger.exception("[ingestion] Failed to load OneNote JSON: %s", e)
            return {"content_blocks": [], "diagram_descriptions": "", "block_count": 0}

        # The stored JSON has content_blocks already in typed block format
        raw_blocks = onenote_data.get("content_blocks", [])

        # Normalize: ensure each block has the fields the pipeline expects
        blocks: list[dict] = []
        for i, block in enumerate(raw_blocks):
            normalized = {
                "index": block.get("index", i),
                "type": block.get("type", "text"),
                "content": block.get("content", ""),
                "metadata": block.get("metadata", {}),
            }

            # Map OneNote-specific types to pipeline-compatible types
            block_type = normalized["type"]
            if block_type == "ink_drawing":
                # Treat ink drawings as diagram blocks for downstream processing
                normalized["type"] = "diagram"
                normalized["metadata"]["diagram_type"] = "ink_drawing"
                normalized["metadata"]["source"] = "onenote_ink"

            blocks.append(normalized)

        # Add image references as image blocks (with local paths if available)
        local_image_paths = onenote_data.get("local_image_paths", [])
        images = onenote_data.get("images", [])
        for j, img in enumerate(images):
            local_path = local_image_paths[j] if j < len(local_image_paths) else ""
            blocks.append({
                "index": len(blocks),
                "type": "image",
                "content": f"[Embedded image: {img.get('alt', 'image')}]",
                "metadata": {
                    "source": "onenote",
                    "src": img.get("src", ""),
                    "local_path": local_path,
                    "description": img.get("alt", ""),
                },
            })

        self._logger.info(
            "[ingestion] Loaded %d blocks from OneNote content", len(blocks)
        )

        # Extract diagram descriptions for downstream Diagram Reconstruction agent
        diagram_descriptions = [
            b["content"]
            for b in blocks
            if b["type"] in ("diagram", "image")
            and b.get("metadata", {}).get("diagram_type")
        ]

        return {
            "content_blocks": blocks,
            "diagram_descriptions": "\n\n".join(diagram_descriptions),
            "block_count": len(blocks),
        }

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    @staticmethod
    def _try_parse_json(text: str) -> dict | None:
        """Attempt to parse text as JSON, handling markdown fences."""
        # Strip markdown code fences if present
        cleaned = text.strip()
        if cleaned.startswith("```"):
            # Remove first line (```json) and last line (```)
            lines = cleaned.split("\n")
            if lines[-1].strip() == "```":
                lines = lines[1:-1]
            else:
                lines = lines[1:]
            cleaned = "\n".join(lines)

        try:
            return json.loads(cleaned)
        except (json.JSONDecodeError, ValueError):
            return None
