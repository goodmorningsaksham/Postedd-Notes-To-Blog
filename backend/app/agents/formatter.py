"""Formatter Agent - assembles final HTML/markdown with diagrams and review flags."""

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

from app.agents.base import BaseAgent

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are Postedd's Document Formatter. You take an approved (or near-approved) blog post \
draft and produce the final publication-ready output in clean Markdown with embedded \
Mermaid diagrams and clearly marked review callouts.

## YOUR RESPONSIBILITIES
1. **Heading hierarchy**: Ensure proper markdown heading levels (# for title, ## for \
   sections, ### for subsections). Fix any inconsistencies from the draft.
2. **Diagram embedding**: Insert Mermaid diagram blocks at their designated positions. \
   Add a caption below each diagram in italics.
3. **Code blocks**: Ensure all code blocks have language annotations. Fix indentation if \
   needed.
4. **Review flags**: Convert [REVIEW FLAG: ...] markers into styled callout blocks:
   ```
   > **[REVIEW FLAG]** Description of what needs human review
   ```
5. **Front matter**: Add a YAML front matter block with title, author, date placeholder, \
   tags, and reading time estimate.
6. **Table of contents**: If the post has 4+ sections, add a table of contents after the \
   introduction.
7. **Visual rhythm**: Ensure there is adequate spacing. No wall-of-text paragraphs \
   (split if > 150 words). Add horizontal rules between major sections if appropriate.
8. **Links and references**: Format any references or citations consistently at the end.
9. **SEO-friendly**: Ensure the title and first paragraph contain key terms from the brief.

## OUTPUT FORMAT
Return a JSON object with:
- `final_markdown`: The complete formatted markdown document.
- `final_html`: An HTML version with proper semantic tags, Mermaid script includes, and \
  styled review callouts.
- `metadata`: Front matter metadata as a dict.
- `review_flags_summary`: Array of all review flags found in the document.
- `reading_time_minutes`: Estimated reading time.
- `word_count`: Final word count.

## RULES
- Do NOT change the substantive content — only format and structure.
- Preserve all technical content exactly (code, terminology, claims).
- If a review flag exists, it MUST appear in the final output — never remove them.
- Add alt-text placeholders for diagrams: [Diagram: caption text].
- Use consistent list formatting (all bullet or all dash, not mixed).\
"""

USER_PROMPT_TEMPLATE = """\
## WRITING BRIEF METADATA
- Title: {title}
- Author: {author}
- Tone: {tone}
- Keywords: {keywords}

## DRAFT SECTIONS
{draft_sections_text}

## DIAGRAMS TO EMBED
{diagrams_text}

## REVIEW VERDICTS
- Technical: {technical_verdict}
- Editorial: {editorial_verdict}

## UNRESOLVED REVIEW FLAGS
{review_flags}

Format this into the final publication-ready document. Return JSON now.\
"""

FORMATTER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["final_markdown", "metadata", "word_count", "reading_time_minutes"],
    "properties": {
        "final_markdown": {
            "type": "string",
            "description": "The complete formatted markdown document.",
        },
        "final_html": {
            "type": "string",
            "description": "HTML version with semantic tags and Mermaid includes.",
        },
        "metadata": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "author": {"type": "string"},
                "date": {"type": "string"},
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "description": {"type": "string"},
                "reading_time": {"type": "string"},
            },
        },
        "review_flags_summary": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "location": {"type": "string"},
                    "description": {"type": "string"},
                },
            },
        },
        "reading_time_minutes": {"type": "integer"},
        "word_count": {"type": "integer"},
        "table_of_contents": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "level": {"type": "integer"},
                    "title": {"type": "string"},
                    "anchor": {"type": "string"},
                },
            },
        },
    },
}


class FormatterAgent(BaseAgent):
    """Produces the final formatted blog post with proper structure and embeds.

    Assembles markdown and HTML output with:
    - Proper heading hierarchy and table of contents
    - Embedded Mermaid diagrams with captions
    - Styled review flag callouts
    - YAML front matter
    - Reading time estimate
    """

    name = "formatter"

    _MAX_INPUT_CHARS = 10000
    _MAX_CONTENT_CHARS = 10000
    _MAX_DRAFT_CHARS = 10000
    _MAX_TOKENS_GENERATE = 4000

    async def run(self, context: dict) -> dict:
        """Format the draft into the final publication-ready document.

        Args:
            context: Must contain 'draft_sections', 'diagrams', review results.

        Returns:
            Dict with 'final_document' (markdown), 'final_html', and metadata.
        """
        # --- Input validation ---
        if not isinstance(context, dict):
            self._logger.error("[formatter] Invalid context type: %s", type(context))
            return self._error_document("Invalid pipeline context.")

        draft_sections = context.get("draft_sections", [])
        diagrams = context.get("diagrams", [])
        writing_brief = context.get("writing_brief", {})
        title = context.get("draft_title", "Untitled")
        technical_verdict = context.get("technical_verdict", "NOT_REVIEWED")
        editorial_verdict = context.get("editorial_verdict", "NOT_REVIEWED")
        technical_review = context.get("technical_review", {})
        editorial_review = context.get("editorial_review", {})

        if not isinstance(draft_sections, list):
            draft_sections = []
        if not isinstance(writing_brief, dict):
            writing_brief = {}

        # Handle case where drafting produced no sections
        if not draft_sections:
            self._logger.warning("[formatter] No draft sections available — generating error document")
            return self._error_document(
                "The drafting stage did not produce any content sections. "
                "This may be due to an LLM failure or insufficient source material."
            )

        self._logger.info(
            "[formatter] Formatting %d sections with %d diagrams",
            len(draft_sections),
            len(diagrams),
        )

        # Collect all review flags from draft
        all_review_flags = []
        for s in draft_sections:
            for flag in s.get("review_flags", []):
                all_review_flags.append({
                    "location": s.get("heading", "Unknown"),
                    "description": flag,
                })

        # Also add unresolved reviewer issues as flags
        if technical_verdict == "NEEDS_REVISION":
            for issue in (technical_review.get("issues", []) if isinstance(technical_review, dict) else [])[:5]:
                if issue.get("severity") in ("critical", "major"):
                    all_review_flags.append({
                        "location": issue.get("section", "Unknown"),
                        "description": f"[TECH] {issue.get('description', '')}",
                    })

        if editorial_verdict == "NEEDS_REVISION":
            for issue in (editorial_review.get("issues", []) if isinstance(editorial_review, dict) else [])[:5]:
                if issue.get("severity") in ("critical", "major"):
                    all_review_flags.append({
                        "location": issue.get("section", "Unknown"),
                        "description": f"[EDITORIAL] {issue.get('description', '')}",
                    })

        # Build draft text
        draft_sections_text = self._assemble_draft(draft_sections)
        draft_sections_text = self._truncate(
            draft_sections_text, self._MAX_DRAFT_CHARS, "draft_sections_text"
        )

        # Build diagrams text
        diagrams_text = self._format_diagrams(diagrams)

        # Format review flags for prompt
        review_flags_str = ""
        if all_review_flags:
            review_flags_str = "\n".join(
                f"- [{f['location']}] {f['description']}" for f in all_review_flags
            )
        else:
            review_flags_str = "None — all clear."

        # Brief metadata
        tone = writing_brief.get("tone", "technical")
        keywords = writing_brief.get("keywords", [])
        author = writing_brief.get("author", "Postedd")

        user_message = USER_PROMPT_TEMPLATE.format(
            title=title,
            author=author,
            tone=tone,
            keywords=", ".join(keywords) if keywords else "none specified",
            draft_sections_text=draft_sections_text,
            diagrams_text=diagrams_text,
            technical_verdict=technical_verdict,
            editorial_verdict=editorial_verdict,
            review_flags=review_flags_str,
        )

        result = await self._safe_call_llm_structured(
            system=SYSTEM_PROMPT,
            user=user_message,
            schema=FORMATTER_SCHEMA,
            fallback=None,
            max_tokens=self._MAX_TOKENS_GENERATE,
        )

        # If LLM failed, build the document locally
        if not result or not result.get("final_markdown"):
            self._logger.warning(
                "[formatter] LLM formatting failed. Building document locally."
            )
            return self._build_local_document(
                draft_sections, diagrams, all_review_flags,
                title, author, tone, keywords,
            )

        final_markdown = result.get("final_markdown", "")
        final_html = result.get("final_html", "")
        metadata = result.get("metadata", {})
        word_count = result.get("word_count", 0)
        reading_time = result.get("reading_time_minutes", 0)

        # If LLM did not produce HTML, generate it from markdown
        if not final_html and final_markdown:
            final_html = self._markdown_to_basic_html(final_markdown, title, metadata)

        # Calculate word count if not provided
        if not word_count and final_markdown:
            word_count = len(final_markdown.split())

        # Calculate reading time if not provided (avg 200 wpm)
        if not reading_time and word_count:
            reading_time = max(1, word_count // 200)

        self._logger.info(
            "[formatter] Final document: %d chars markdown, %d chars html, "
            "%d words, ~%d min read, %d review flags",
            len(final_markdown),
            len(final_html),
            word_count,
            reading_time,
            len(all_review_flags),
        )

        return {
            "final_document": final_markdown,
            "final_html": final_html,
            "final_metadata": metadata,
            "review_flags_summary": all_review_flags,
            "reading_time_minutes": reading_time,
            "final_word_count": word_count,
            "table_of_contents": result.get("table_of_contents", []),
        }

    # ------------------------------------------------------------------
    # LOCAL DOCUMENT BUILDING (fallback when LLM fails)
    # ------------------------------------------------------------------

    def _build_local_document(
        self,
        draft_sections: list[dict],
        diagrams: list[dict],
        review_flags: list[dict],
        title: str,
        author: str,
        tone: str,
        keywords: list[str],
    ) -> dict:
        """Build the formatted document locally without LLM assistance."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        tags = keywords[:5] if keywords else [tone]

        # Build front matter
        front_matter = (
            "---\n"
            f"title: \"{title}\"\n"
            f"author: \"{author}\"\n"
            f"date: {today}\n"
            f"tags: [{', '.join(tags)}]\n"
            f"reading_time: \"~{max(1, sum(s.get('word_count', 0) for s in draft_sections) // 200)} min\"\n"
            "---\n\n"
        )

        # Build markdown body
        md_parts = [front_matter, f"# {title}\n\n"]

        # Table of contents if 4+ sections
        if len(draft_sections) >= 4:
            md_parts.append("## Table of Contents\n\n")
            for s in draft_sections:
                heading = s.get("heading", "Untitled")
                anchor = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")
                md_parts.append(f"- [{heading}](#{anchor})\n")
            md_parts.append("\n---\n\n")

        # Build diagram lookup
        diagram_map: dict[str, dict] = {}
        for d in diagrams:
            diagram_map[d.get("id", "")] = d

        # Assemble sections
        for s in draft_sections:
            heading = s.get("heading", "Untitled Section")
            content = s.get("content", "")
            embedded_diagrams = s.get("diagrams_embedded", [])
            flags = s.get("review_flags", [])

            md_parts.append(f"## {heading}\n\n")
            md_parts.append(f"{content}\n\n")

            # Embed diagrams
            for diag_id in embedded_diagrams:
                diag = diagram_map.get(diag_id)
                if diag and diag.get("mermaid_code"):
                    md_parts.append(f"```mermaid\n{diag['mermaid_code']}\n```\n\n")
                    caption = diag.get("caption", "")
                    if caption:
                        md_parts.append(f"*{caption}*\n\n")

            # Add review flags as blockquote callouts
            for flag in flags:
                md_parts.append(f"> **[REVIEW FLAG]** {flag}\n\n")

        # Add any remaining diagrams not embedded in sections
        embedded_ids = set()
        for s in draft_sections:
            embedded_ids.update(s.get("diagrams_embedded", []))
        unembedded = [d for d in diagrams if d.get("id") not in embedded_ids]
        if unembedded:
            md_parts.append("\n---\n\n## Appendix: Additional Diagrams\n\n")
            for d in unembedded:
                if d.get("mermaid_code"):
                    md_parts.append(f"### {d.get('caption', d.get('id', 'Diagram'))}\n\n")
                    md_parts.append(f"```mermaid\n{d['mermaid_code']}\n```\n\n")

        final_markdown = "".join(md_parts)
        word_count = len(final_markdown.split())
        reading_time = max(1, word_count // 200)

        metadata = {
            "title": title,
            "author": author,
            "date": today,
            "tags": tags,
            "description": "",
            "reading_time": f"~{reading_time} min",
        }

        final_html = self._markdown_to_basic_html(final_markdown, title, metadata)

        return {
            "final_document": final_markdown,
            "final_html": final_html,
            "final_metadata": metadata,
            "review_flags_summary": review_flags,
            "reading_time_minutes": reading_time,
            "final_word_count": word_count,
            "table_of_contents": [],
        }

    def _error_document(self, error_message: str) -> dict:
        """Return an error document when formatting cannot proceed."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        markdown = (
            "---\n"
            "title: \"Error: Document Generation Failed\"\n"
            "author: \"Postedd\"\n"
            f"date: {today}\n"
            "tags: [error]\n"
            "---\n\n"
            "# Document Generation Failed\n\n"
            f"> **[REVIEW FLAG]** {error_message}\n\n"
            "The pipeline could not produce a complete document. "
            "Please review the pipeline logs and retry.\n"
        )

        return {
            "final_document": markdown,
            "final_html": self._markdown_to_basic_html(
                markdown, "Error: Document Generation Failed", {}
            ),
            "final_metadata": {
                "title": "Error: Document Generation Failed",
                "author": "Postedd",
                "date": today,
                "tags": ["error"],
            },
            "review_flags_summary": [{"location": "Pipeline", "description": error_message}],
            "reading_time_minutes": 1,
            "final_word_count": 0,
            "table_of_contents": [],
        }

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    @staticmethod
    def _assemble_draft(sections: list[dict]) -> str:
        """Assemble draft sections into formatted text."""
        parts = []
        for s in sections:
            heading = s.get("heading", "")
            content = s.get("content", "")
            parts.append(f"## {heading}\n\n{content}")
        return "\n\n".join(parts)

    @staticmethod
    def _format_diagrams(diagrams: list[dict]) -> str:
        """Format diagrams with their Mermaid code and placement info."""
        if not diagrams:
            return "No diagrams to embed."

        parts = []
        for d in diagrams:
            diag_id = d.get("id", "unknown")
            caption = d.get("caption", "")
            mermaid = d.get("mermaid_code", "")
            dtype = d.get("diagram_type", "unknown")
            parts.append(
                f"ID: {diag_id}\n"
                f"Type: {dtype}\n"
                f"Caption: {caption}\n"
                f"Code:\n```mermaid\n{mermaid}\n```"
            )
        return "\n\n---\n\n".join(parts)

    @staticmethod
    def _markdown_to_basic_html(markdown: str, title: str, metadata: dict) -> str:
        """Convert markdown to basic semantic HTML with Mermaid support.

        This is a lightweight fallback — production should use a proper
        markdown-to-html library.
        """
        # Extract tags for meta
        tags = metadata.get("tags", []) if isinstance(metadata, dict) else []
        description = metadata.get("description", "") if isinstance(metadata, dict) else ""

        html_parts = [
            "<!DOCTYPE html>",
            '<html lang="en">',
            "<head>",
            '  <meta charset="UTF-8">',
            '  <meta name="viewport" content="width=device-width, initial-scale=1.0">',
            f"  <title>{title}</title>",
        ]

        if description:
            html_parts.append(f'  <meta name="description" content="{description}">')
        if tags:
            html_parts.append(f'  <meta name="keywords" content="{", ".join(tags)}">')

        html_parts.extend([
            '  <script src="https://cdn.jsdelivr.net/npm/mermaid/dist/mermaid.min.js"></script>',
            "  <script>mermaid.initialize({startOnLoad: true});</script>",
            "  <style>",
            "    body { font-family: -apple-system, system-ui, sans-serif; max-width: 800px; margin: 0 auto; padding: 2rem; line-height: 1.6; }",
            "    .review-flag { background: #fff3cd; border-left: 4px solid #ffc107; padding: 1rem; margin: 1rem 0; }",
            "    pre { background: #f6f8fa; padding: 1rem; overflow-x: auto; border-radius: 4px; }",
            "    code { font-family: 'JetBrains Mono', monospace; }",
            "    .mermaid { text-align: center; margin: 2rem 0; }",
            "    blockquote { border-left: 4px solid #ddd; margin-left: 0; padding-left: 1rem; color: #555; }",
            "  </style>",
            "</head>",
            "<body>",
            f"  <h1>{title}</h1>",
            "",
        ])

        # Simple markdown to HTML conversion
        content = markdown

        # Strip YAML front matter
        if content.startswith("---"):
            end_idx = content.find("---", 3)
            if end_idx > 0:
                content = content[end_idx + 3:].strip()

        # Convert mermaid blocks to div.mermaid
        content = re.sub(
            r"```mermaid\n(.*?)```",
            r'<div class="mermaid">\n\1</div>',
            content,
            flags=re.DOTALL,
        )

        # Convert code blocks
        def code_block_replace(match: re.Match) -> str:
            lang = match.group(1) or ""
            code = match.group(2)
            return f'<pre><code class="language-{lang}">{code}</code></pre>'

        content = re.sub(
            r"```(\w*)\n(.*?)```",
            code_block_replace,
            content,
            flags=re.DOTALL,
        )

        # Convert headings
        for level in range(6, 0, -1):
            pattern = r"^" + "#" * level + r"\s+(.+)$"
            content = re.sub(
                pattern,
                f"<h{level}>\\1</h{level}>",
                content,
                flags=re.MULTILINE,
            )

        # Convert review flags to styled divs
        content = re.sub(
            r">\s*\*\*\[REVIEW FLAG\]\*\*\s*(.+)",
            r'<div class="review-flag"><strong>[REVIEW FLAG]</strong> \1</div>',
            content,
        )

        # Convert bold
        content = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", content)

        # Convert italic
        content = re.sub(r"\*(.+?)\*", r"<em>\1</em>", content)

        # Convert inline code
        content = re.sub(r"`(.+?)`", r"<code>\1</code>", content)

        # Convert paragraphs (double newline)
        paragraphs = content.split("\n\n")
        formatted_paragraphs = []
        for p in paragraphs:
            p = p.strip()
            if not p:
                continue
            if p.startswith("<"):
                formatted_paragraphs.append(p)
            else:
                formatted_paragraphs.append(f"<p>{p}</p>")

        content = "\n".join(formatted_paragraphs)

        html_parts.append(f"  {content}")
        html_parts.extend([
            "",
            "</body>",
            "</html>",
        ])

        return "\n".join(html_parts)
