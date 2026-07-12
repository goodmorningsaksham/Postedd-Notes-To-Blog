"""OneNote HTML parser - converts OneNote page HTML into structured content blocks."""

import logging
import re
from typing import Any

from bs4 import BeautifulSoup, Tag

from app.schemas.onenote import (
    ContentBlock,
    ContentBlockType,
    ImageReference,
    InkReference,
)

logger = logging.getLogger(__name__)


class OneNoteHTMLParser:
    """Parses OneNote page HTML into structured content blocks.

    OneNote's page content endpoint returns a specific HTML dialect with:
    - <div> with data-id attributes for sections
    - <p> with style attributes for formatting (font-family monospace = code)
    - <img> with src pointing to Graph API URLs for images/ink
    - <table> for tables
    - <h1>-<h6> for headings (but OneNote often uses styled <p> instead)
    - Ink strokes appear as <img> elements with specific class or data attributes
    """

    # Patterns that indicate monospace/code styling in OneNote HTML
    _MONOSPACE_FONTS = frozenset([
        "consolas",
        "courier",
        "courier new",
        "lucida console",
        "monaco",
        "menlo",
        "monospace",
        "source code pro",
        "fira code",
    ])

    # OneNote ink image pattern: images from the ink recognition endpoint
    _INK_SRC_PATTERN = re.compile(
        r"https://graph\.microsoft\.com/.*?/\$value|"
        r"oneNoteResource|inkml|ink",
        re.IGNORECASE,
    )

    def parse(self, html: str) -> list[ContentBlock]:
        """Parse OneNote page HTML into typed content blocks.

        Args:
            html: Raw HTML string from the Graph API page content endpoint.

        Returns:
            Ordered list of ContentBlock objects.
        """
        soup = BeautifulSoup(html, "lxml")

        # Remove <head>, <style>, <script> elements
        for tag in soup.find_all(["head", "style", "script"]):
            tag.decompose()

        body = soup.find("body") or soup
        blocks: list[ContentBlock] = []
        index = 0

        for element in body.children:
            if not isinstance(element, Tag):
                # Skip bare NavigableString (whitespace, etc.)
                text = element.strip() if hasattr(element, "strip") else ""
                if text:
                    blocks.append(ContentBlock(
                        index=index,
                        type=ContentBlockType.TEXT,
                        content=text,
                        metadata={},
                    ))
                    index += 1
                continue

            new_blocks = self._process_element(element, index)
            for block in new_blocks:
                block.index = index
                blocks.append(block)
                index += 1

        logger.info(
            "[OneNoteParser] Parsed %d content blocks from HTML (%d chars)",
            len(blocks),
            len(html),
        )
        return blocks

    def extract_images(self, html: str) -> list[ImageReference]:
        """Extract all image references from the page HTML.

        Args:
            html: Raw HTML from Graph API.

        Returns:
            List of ImageReference objects with Graph API URLs.
        """
        soup = BeautifulSoup(html, "lxml")
        images: list[ImageReference] = []

        for img in soup.find_all("img"):
            src = img.get("src", "")
            if not src:
                continue

            # Skip ink drawings (handled separately)
            if self._is_ink_element(img):
                continue

            images.append(ImageReference(
                src=src,
                alt=img.get("alt", ""),
                data_id=img.get("data-id"),
            ))

        return images

    def extract_ink_elements(self, html: str) -> list[InkReference]:
        """Extract ink drawing references from the page HTML.

        OneNote ink strokes are exported as SVG images or rasterized images
        with specific identifiers.

        Args:
            html: Raw HTML from Graph API.

        Returns:
            List of InkReference objects.
        """
        soup = BeautifulSoup(html, "lxml")
        ink_refs: list[InkReference] = []

        for img in soup.find_all("img"):
            if self._is_ink_element(img):
                src = img.get("src", "")
                if src:
                    ink_refs.append(InkReference(
                        src=src,
                        data_id=img.get("data-id"),
                    ))

        return ink_refs

    # ------------------------------------------------------------------
    # PRIVATE METHODS
    # ------------------------------------------------------------------

    def _process_element(self, element: Tag, start_index: int) -> list[ContentBlock]:
        """Process a single top-level HTML element into content blocks.

        Args:
            element: A BeautifulSoup Tag.
            start_index: Current block index (used for placeholder).

        Returns:
            List of ContentBlock(s) derived from this element.
        """
        tag_name = element.name.lower() if element.name else ""
        blocks: list[ContentBlock] = []

        # Headings
        if tag_name in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(tag_name[1])
            text = element.get_text(strip=True)
            if text:
                blocks.append(ContentBlock(
                    index=0,
                    type=ContentBlockType.HEADING,
                    content=text,
                    metadata={"level": level},
                ))
            return blocks

        # Tables
        if tag_name == "table":
            block = self._parse_table(element)
            if block:
                blocks.append(block)
            return blocks

        # Pre-formatted / code blocks
        if tag_name == "pre":
            text = element.get_text(separator="\n")
            lang = self._detect_language_hint(element)
            blocks.append(ContentBlock(
                index=0,
                type=ContentBlockType.CODE,
                content=text,
                metadata={"language": lang},
            ))
            return blocks

        # Images at top level
        if tag_name == "img":
            block = self._process_img(element)
            if block:
                blocks.append(block)
            return blocks

        # Divs (OneNote section containers) - recurse into children
        if tag_name == "div":
            for child in element.children:
                if isinstance(child, Tag):
                    child_blocks = self._process_element(child, start_index + len(blocks))
                    blocks.extend(child_blocks)
                else:
                    text = child.strip() if hasattr(child, "strip") else ""
                    if text:
                        blocks.append(ContentBlock(
                            index=0,
                            type=ContentBlockType.TEXT,
                            content=text,
                            metadata={},
                        ))
            return blocks

        # Paragraphs (may be styled as code or headings in OneNote)
        if tag_name == "p":
            return self._process_paragraph(element)

        # Ordered and unordered lists
        if tag_name in ("ul", "ol"):
            block = self._process_list(element)
            if block:
                blocks.append(block)
            return blocks

        # Blockquote
        if tag_name == "blockquote":
            text = element.get_text(separator="\n", strip=True)
            if text:
                blocks.append(ContentBlock(
                    index=0,
                    type=ContentBlockType.QUOTE,
                    content=text,
                    metadata={},
                ))
            return blocks

        # Fallback: extract text content from any other element
        text = element.get_text(separator="\n", strip=True)
        if text:
            blocks.append(ContentBlock(
                index=0,
                type=ContentBlockType.TEXT,
                content=text,
                metadata={"tag": tag_name},
            ))

        return blocks

    def _process_paragraph(self, element: Tag) -> list[ContentBlock]:
        """Process a <p> element, detecting code styling or heading styling.

        OneNote frequently uses styled <p> tags instead of semantic <h1>-<h6> or <pre>.
        """
        blocks: list[ContentBlock] = []

        # Check for embedded images within the paragraph
        imgs = element.find_all("img")
        for img in imgs:
            block = self._process_img(img)
            if block:
                blocks.append(block)

        text = element.get_text(separator="\n", strip=True)
        if not text:
            return blocks

        # Detect code block: monospace font-family in style attribute
        if self._detect_code_block(element):
            blocks.append(ContentBlock(
                index=0,
                type=ContentBlockType.CODE,
                content=text,
                metadata={"language": "plaintext", "source": "styled_paragraph"},
            ))
            return blocks

        # Detect heading: large font-size or bold-only short content
        heading_level = self._detect_heading_from_style(element)
        if heading_level:
            blocks.append(ContentBlock(
                index=0,
                type=ContentBlockType.HEADING,
                content=text,
                metadata={"level": heading_level, "source": "styled_paragraph"},
            ))
            return blocks

        # Regular text paragraph
        blocks.append(ContentBlock(
            index=0,
            type=ContentBlockType.TEXT,
            content=text,
            metadata={},
        ))
        return blocks

    def _process_list(self, element: Tag) -> ContentBlock | None:
        """Process a <ul> or <ol> into a list content block."""
        items: list[str] = []
        for li in element.find_all("li", recursive=False):
            item_text = li.get_text(strip=True)
            if item_text:
                items.append(item_text)

        if not items:
            return None

        ordered = element.name.lower() == "ol"
        content_lines = []
        for i, item in enumerate(items):
            prefix = f"{i + 1}." if ordered else "-"
            content_lines.append(f"{prefix} {item}")

        return ContentBlock(
            index=0,
            type=ContentBlockType.LIST,
            content="\n".join(content_lines),
            metadata={"ordered": ordered, "item_count": len(items)},
        )

    def _process_img(self, img: Tag) -> ContentBlock | None:
        """Process an <img> element into an image or ink_drawing block."""
        src = img.get("src", "")
        if not src:
            return None

        if self._is_ink_element(img):
            return ContentBlock(
                index=0,
                type=ContentBlockType.INK_DRAWING,
                content=f"[Ink drawing: {img.get('alt', 'handwritten content')}]",
                metadata={"src": src, "data_id": img.get("data-id", "")},
            )

        return ContentBlock(
            index=0,
            type=ContentBlockType.IMAGE,
            content=f"[Image: {img.get('alt', 'embedded image')}]",
            metadata={"src": src, "alt": img.get("alt", ""), "data_id": img.get("data-id", "")},
        )

    def _parse_table(self, table: Tag) -> ContentBlock | None:
        """Parse an HTML <table> into a table content block."""
        rows_data: list[list[str]] = []

        for tr in table.find_all("tr"):
            cells = []
            for cell in tr.find_all(["th", "td"]):
                cells.append(cell.get_text(strip=True))
            if cells:
                rows_data.append(cells)

        if not rows_data:
            return None

        # First row as headers
        headers = rows_data[0] if rows_data else []
        data_rows = rows_data[1:] if len(rows_data) > 1 else []

        return ContentBlock(
            index=0,
            type=ContentBlockType.TABLE,
            content=f"Table with {len(data_rows)} data rows and {len(headers)} columns",
            metadata={"headers": headers, "rows": data_rows},
        )

    def _detect_code_block(self, element: Tag) -> bool:
        """Detect if an element is styled as code (monospace font).

        Args:
            element: A BeautifulSoup Tag to check.

        Returns:
            True if the element appears to be a code block.
        """
        style = element.get("style", "")
        if not style:
            # Also check child spans
            for child in element.find_all("span"):
                child_style = child.get("style", "")
                if self._style_has_monospace(child_style):
                    return True
            return False

        return self._style_has_monospace(style)

    def _style_has_monospace(self, style: str) -> bool:
        """Check if a CSS style string contains a monospace font-family."""
        if not style:
            return False
        style_lower = style.lower()
        # Extract font-family value
        font_match = re.search(r"font-family\s*:\s*([^;]+)", style_lower)
        if font_match:
            font_value = font_match.group(1).strip().strip("'\"")
            for mono_font in self._MONOSPACE_FONTS:
                if mono_font in font_value:
                    return True
        return False

    def _detect_heading_from_style(self, element: Tag) -> int | None:
        """Detect if a paragraph is styled as a heading via font-size or weight.

        Returns:
            Heading level (1-6) or None if not a heading.
        """
        style = element.get("style", "")
        if not style:
            return None

        style_lower = style.lower()

        # Check for large font size
        size_match = re.search(r"font-size\s*:\s*([\d.]+)(px|pt|em)", style_lower)
        if size_match:
            size_val = float(size_match.group(1))
            unit = size_match.group(2)

            # Normalize to approximate pt
            if unit == "px":
                size_val = size_val * 0.75
            elif unit == "em":
                size_val = size_val * 12

            # Map size to heading level
            if size_val >= 24:
                return 1
            elif size_val >= 18:
                return 2
            elif size_val >= 14:
                return 3

        # Check for bold + short content as heading indicator
        if "font-weight" in style_lower:
            weight_match = re.search(r"font-weight\s*:\s*(\w+)", style_lower)
            if weight_match:
                weight = weight_match.group(1)
                if weight in ("bold", "700", "800", "900"):
                    text = element.get_text(strip=True)
                    if text and len(text) < 100:
                        return 3

        return None

    def _is_ink_element(self, img: Tag) -> bool:
        """Determine if an <img> element represents ink content.

        OneNote exports handwritten ink as images with specific patterns
        in their src URL or class attributes.
        """
        src = img.get("src", "")
        classes = img.get("class", [])
        if isinstance(classes, str):
            classes = classes.split()

        # Check class-based indicators
        ink_classes = {"ink", "inkDrawing", "onenote-ink"}
        if any(cls in ink_classes for cls in classes):
            return True

        # Check data attributes
        if img.get("data-render-type") == "ink":
            return True

        # Check src URL patterns for ink resources
        if self._INK_SRC_PATTERN.search(src) and "inkml" in src.lower():
            return True

        return False

    @staticmethod
    def _detect_language_hint(element: Tag) -> str:
        """Try to detect a language hint from class attributes of a code element."""
        classes = element.get("class", [])
        if isinstance(classes, str):
            classes = classes.split()

        for cls in classes:
            if cls.startswith("language-"):
                return cls[len("language-"):]
            if cls.startswith("lang-"):
                return cls[len("lang-"):]

        return "plaintext"
