"""Drafting Agent - writes the blog post section by section, respecting the brief."""

import json
import logging
from typing import Any

from app.agents.base import BaseAgent

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are Postedd's Expert Blog Post Writer. You produce polished, publication-ready blog \
post sections based on a structured outline, source material, and a detailed writing brief.

## WRITING PRINCIPLES
1. **Audience-first**: Every sentence should deliver value to the specified audience. \
   Adjust vocabulary, depth, and pacing accordingly.
2. **Source grounding**: All factual claims MUST come from the source content blocks. \
   Do NOT hallucinate technical details, statistics, or quotes.
3. **Brief adherence**: Follow the tone, length constraints, exclusions, and thesis exactly.
4. **Narrative flow**: Each section should connect logically to the previous one. \
   Use transitions that feel natural, not mechanical.
5. **Diagram integration**: Where the outline maps a diagram to a section, embed it using \
   the Mermaid fenced block syntax: ```mermaid\\n...\\n```
6. **Gap handling**: Where gaps were identified, incorporate the suggestion or filled_content \
   if available. If a gap is marked needs_human_review, add a [REVIEW FLAG: ...] callout.

## TONE GUIDE
- **technical**: Precise, assumes domain knowledge, uses proper terminology, minimal hedging.
- **conversational**: Friendly, uses "you", includes analogies, shorter sentences.
- **tutorial**: Step-by-step, imperative voice ("Next, configure..."), numbered procedures.
- **narrative**: Story-driven, uses anecdotes, paints scenarios, longer flowing paragraphs.
- **formal**: Academic register, passive voice acceptable, citations style.

## OUTPUT FORMAT
Return a JSON object with "draft_sections" — an array of section objects. Each section has:
- `heading`: The section heading (markdown ##-level by default, adjust if nested).
- `content`: The full markdown content for that section.
- `diagrams_embedded`: Array of diagram IDs that were embedded in this section.
- `word_count`: Approximate word count for the section.
- `review_flags`: Any [REVIEW FLAG] callouts included in this section.

## RULES
- Do NOT include meta-commentary ("In this section, we will..."). Just write the content.
- Respect the `exclusions` from the brief — do not mention excluded topics.
- If `review_feedback` is provided, this is a RE-DRAFT. Address each piece of feedback \
  specifically while preserving what was already approved.
- Maintain heading hierarchy: # for title (if included), ## for sections, ### for subsections.
- Code blocks must have language annotations (```python, ```bash, etc.).
- Use bold for key terms on first introduction. Use backticks for inline code/commands.
"""

USER_PROMPT_TEMPLATE = """\
## WRITING BRIEF
- Tone: {tone}
- Audience: {audience}
- Target length: {target_length}
- Thesis: {thesis}
- Title: {title}
- Exclusions: {exclusions}
- Keywords to incorporate: {keywords}

## STRUCTURED OUTLINE
{outline_json}

## SOURCE CONTENT (key blocks)
{source_content}

## DIAGRAMS TO EMBED
{diagrams_for_embedding}

## GAPS & SUGGESTIONS
{gaps_section}

## REVIEW FEEDBACK (for re-drafting)
{review_feedback}

Write the blog post section by section. Return the JSON now.\
"""

DRAFT_SECTIONS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["draft_sections"],
    "properties": {
        "draft_sections": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["heading", "content", "word_count"],
                "properties": {
                    "heading": {"type": "string"},
                    "content": {"type": "string"},
                    "diagrams_embedded": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "word_count": {"type": "integer"},
                    "review_flags": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
            },
        },
        "total_word_count": {"type": "integer"},
        "title": {"type": "string"},
    },
}


class DraftingAgent(BaseAgent):
    """Produces the blog post draft section by section.

    Respects brief constraints (tone, length, exclusions), incorporates diagrams,
    handles gap suggestions, and supports re-drafting from review feedback.
    """

    name = "drafting"

    _MAX_INPUT_CHARS = 8000
    _MAX_CONTENT_CHARS = 8000
    _MAX_SOURCE_CHARS = 8000
    _MAX_OUTLINE_CHARS = 3000
    _MAX_GAPS_CHARS = 2000
    _MAX_FEEDBACK_CHARS = 2000
    _MAX_TOKENS_GENERATE = 4000

    async def run(self, context: dict) -> dict:
        """Generate the blog post draft.

        Args:
            context: Accumulated pipeline state including concept_graph, content_blocks,
                     writing_brief, diagrams, gaps, and optionally review_feedback.

        Returns:
            Dict with 'draft_sections' (list of section objects).
        """
        # --- Input validation ---
        if not isinstance(context, dict):
            self._logger.error("[drafting] Invalid context type: %s", type(context))
            return {"draft_sections": [], "draft_title": "Untitled", "draft_word_count": 0}

        writing_brief = context.get("writing_brief", {})
        concept_graph = context.get("concept_graph", {})
        content_blocks = context.get("content_blocks", [])
        diagrams = context.get("diagrams", [])
        gaps = context.get("gaps", [])
        review_feedback = context.get("review_feedback", "")

        if not isinstance(writing_brief, dict):
            writing_brief = {}
        if not isinstance(concept_graph, dict):
            concept_graph = {}
        if not isinstance(content_blocks, list):
            content_blocks = []

        self._logger.info(
            "[drafting] Generating draft. Sections=%d, blocks=%d, feedback=%s",
            len(concept_graph.get("sections", [])),
            len(content_blocks),
            "yes" if review_feedback else "no",
        )

        # Extract brief fields
        tone = writing_brief.get("tone", "technical")
        audience = writing_brief.get("audience", "general technical audience")
        target_length = writing_brief.get("target_length", {})
        thesis = writing_brief.get("thesis", "Not specified")
        exclusions = writing_brief.get("exclusions", [])
        keywords = writing_brief.get("keywords", [])
        title = (
            concept_graph.get("recommended_title")
            or writing_brief.get("title_preference", "")
            or "Untitled"
        )

        # Format target length
        if isinstance(target_length, dict):
            length_str = f"{target_length.get('min_words', 800)}-{target_length.get('max_words', 2000)} words"
        else:
            length_str = str(target_length) if target_length else "1000-2000 words"

        # Build source content for the prompt (prioritize text and code blocks)
        source_content = self._build_source_content(content_blocks)
        source_content = self._truncate(source_content, self._MAX_SOURCE_CHARS, "source_content")

        # Format outline with truncation
        outline_json = json.dumps(
            concept_graph.get("sections", []),
            indent=2,
            default=str,
        )
        outline_json = self._truncate(outline_json, self._MAX_OUTLINE_CHARS, "outline_json")

        # Format diagrams for embedding
        diagrams_for_embedding = self._format_diagrams_for_embedding(diagrams)

        # Format gaps with truncation
        gaps_section = self._format_gaps(gaps)
        gaps_section = self._truncate(gaps_section, self._MAX_GAPS_CHARS, "gaps_section")

        # Format review feedback
        feedback_text = ""
        if review_feedback:
            if isinstance(review_feedback, dict):
                feedback_text = json.dumps(review_feedback, indent=2)
            else:
                feedback_text = str(review_feedback)
            feedback_text = self._truncate(feedback_text, self._MAX_FEEDBACK_CHARS, "review_feedback")

        user_message = USER_PROMPT_TEMPLATE.format(
            tone=tone,
            audience=audience,
            target_length=length_str,
            thesis=self._truncate(thesis, 500, "thesis"),
            title=title,
            exclusions=", ".join(exclusions) if exclusions else "None",
            keywords=", ".join(keywords) if keywords else "None specified",
            outline_json=outline_json,
            source_content=source_content,
            diagrams_for_embedding=diagrams_for_embedding,
            gaps_section=gaps_section,
            review_feedback=feedback_text if feedback_text else "None — this is the first draft.",
        )

        result = await self._safe_call_llm_structured(
            system=SYSTEM_PROMPT,
            user=user_message,
            schema=DRAFT_SECTIONS_SCHEMA,
            fallback={"draft_sections": [], "total_word_count": 0, "title": title},
            max_tokens=self._MAX_TOKENS_GENERATE,
        )

        draft_sections = result.get("draft_sections", [])
        total_words = result.get("total_word_count", 0)

        # Calculate total if not provided
        if not total_words:
            total_words = sum(s.get("word_count", 0) for s in draft_sections)

        self._logger.info(
            "[drafting] Draft complete: %d sections, ~%d words, title='%s'",
            len(draft_sections),
            total_words,
            result.get("title", title)[:50],
        )

        return {
            "draft_sections": draft_sections,
            "draft_title": result.get("title", title),
            "draft_word_count": total_words,
        }

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    def _build_source_content(self, blocks: list[dict]) -> str:
        """Build a condensed source content string from content blocks.

        Prioritizes headings, text, and code blocks. Truncates to fit prompt budget.
        """
        parts: list[str] = []
        char_count = 0

        # First pass: headings and key text
        for b in blocks:
            if char_count >= self._MAX_SOURCE_CHARS:
                break

            btype = b.get("type", "unknown")
            content = b.get("content", "")

            if btype == "heading":
                level = b.get("metadata", {}).get("level", 2)
                line = f"{'#' * level} {content}"
            elif btype == "text":
                line = content
            elif btype == "code":
                lang = b.get("metadata", {}).get("language", "")
                line = f"```{lang}\n{content[:500]}\n```"
            elif btype == "list":
                line = content[:300]
            elif btype == "quote":
                line = f"> {content[:200]}"
            else:
                continue

            parts.append(line)
            char_count += len(line)

        return "\n\n".join(parts)

    @staticmethod
    def _format_diagrams_for_embedding(diagrams: list[dict]) -> str:
        """Format diagrams with their Mermaid code for the drafting prompt."""
        if not diagrams:
            return "No diagrams available."

        parts = []
        for d in diagrams:
            diag_id = d.get("id", "unknown")
            caption = d.get("caption", "")
            mermaid = d.get("mermaid_code", "")
            parts.append(
                f"### {diag_id}: {caption}\n"
                f"```mermaid\n{mermaid}\n```"
            )

        return "\n\n".join(parts)

    @staticmethod
    def _format_gaps(gaps: list[dict]) -> str:
        """Format gaps with their suggestions for the drafting prompt."""
        if not gaps:
            return "No gaps identified — source material is comprehensive."

        parts = []
        for g in gaps:
            severity = g.get("severity", "minor")
            location = g.get("location", "unknown")
            description = g.get("description", "")
            suggestion = g.get("suggestion", "")
            filled = g.get("filled_content")
            needs_review = g.get("needs_human_review", False)

            entry = f"- [{severity.upper()}] at {location}: {description}"
            if suggestion:
                entry += f"\n  Suggestion: {suggestion}"
            if filled:
                entry += f"\n  Pre-filled: {filled[:200]}"
            if needs_review:
                entry += "\n  [NEEDS HUMAN REVIEW]"
            parts.append(entry)

        return "\n".join(parts)
