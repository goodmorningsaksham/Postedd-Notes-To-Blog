"""Concept Graph Agent - builds a structured outline (sections, subtopics, relationships)."""

import json
import logging
from typing import Any

from app.agents.base import BaseAgent

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are Postedd's Concept Graph Architect. You analyze ingested content blocks and the \
user's writing brief to build a structured outline that will guide the Drafting agent.

## YOUR RESPONSIBILITIES
1. **Identify sections**: Determine the logical top-level sections the blog post should have. \
   This is NOT necessarily 1:1 with the source document structure—you are designing the \
   BLOG POST outline.
2. **Map subtopics**: Under each section, list the specific subtopics to cover.
3. **Tag key concepts**: For each section, list the key technical/domain concepts that must \
   be defined or explained.
4. **Define relationships**: Identify how sections relate to each other (prerequisites, \
   builds-upon, contrasts-with, exemplifies).
5. **Assign ordering**: Determine the best narrative flow. Consider:
   - Does the audience need background first? (tutorial/beginner)
   - Should you lead with the conclusion? (executive/busy audience)
   - Is there a natural chronological or logical progression?
6. **Map diagrams**: Indicate which diagrams (by id) naturally belong with which section.

## RULES
- The outline must respect the writing brief's `exclusions` — omit any topics the user \
  explicitly wants excluded.
- Target the `target_length` from the brief when deciding depth/breadth.
- If the source material covers more than what a single blog post should, recommend \
  splitting and note which sections are essential vs. optional.
- Keep section titles crisp and engaging (not generic like "Introduction" unless the brief \
  calls for formal structure).

## OUTPUT
Return a JSON object matching the schema exactly.
"""

USER_PROMPT_TEMPLATE = """\
## WRITING BRIEF
- Tone: {tone}
- Audience: {audience}
- Target length: {target_length}
- Thesis: {thesis}
- Exclusions: {exclusions}
- Title preference: {title_preference}

## CONTENT BLOCKS SUMMARY
Total blocks: {block_count}
Block types present: {block_types}

## HEADINGS FOUND IN SOURCE
{headings}

## KEY TEXT CONTENT (condensed)
{text_summary}

## DIAGRAMS AVAILABLE
{diagrams_summary}

## CONTENT DOMAIN
{content_domain}

Build the concept graph / structured outline for this blog post.\
"""

CONCEPT_GRAPH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["sections", "narrative_strategy", "recommended_title"],
    "properties": {
        "sections": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "title", "subtopics", "key_concepts", "order"],
                "properties": {
                    "id": {"type": "string"},
                    "title": {"type": "string"},
                    "subtopics": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "key_concepts": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "term": {"type": "string"},
                                "needs_definition": {"type": "boolean"},
                                "source_block_indices": {
                                    "type": "array",
                                    "items": {"type": "integer"},
                                },
                            },
                        },
                    },
                    "order": {"type": "integer"},
                    "estimated_words": {"type": "integer"},
                    "diagram_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["essential", "recommended", "optional"],
                    },
                },
            },
        },
        "relationships": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "from_section": {"type": "string"},
                    "to_section": {"type": "string"},
                    "type": {
                        "type": "string",
                        "enum": [
                            "prerequisite",
                            "builds_upon",
                            "contrasts_with",
                            "exemplifies",
                            "summarizes",
                        ],
                    },
                },
            },
        },
        "narrative_strategy": {
            "type": "string",
            "description": "Brief explanation of the chosen narrative arc and ordering rationale.",
        },
        "recommended_title": {"type": "string"},
        "split_recommendation": {
            "type": "object",
            "properties": {
                "should_split": {"type": "boolean"},
                "reason": {"type": "string"},
                "suggested_parts": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
        },
    },
}


class ConceptGraphAgent(BaseAgent):
    """Builds a structured blog post outline from ingested content and writing brief.

    Produces a tree of sections with subtopics, key concepts, diagram mappings,
    and inter-section relationships to guide the Drafting agent.
    """

    name = "concept_graph"

    _MAX_INPUT_CHARS = 8000
    _MAX_CONTENT_CHARS = 8000
    _MAX_TEXT_SUMMARY_CHARS = 6000
    _MAX_TOKENS_GENERATE = 2500

    async def run(self, context: dict) -> dict:
        """Build the concept graph / structured outline.

        Args:
            context: Must contain 'content_blocks', 'writing_brief', and 'diagrams'.

        Returns:
            Dict with 'concept_graph' (the structured outline tree).
        """
        # --- Input validation ---
        if not isinstance(context, dict):
            self._logger.error("[concept_graph] Invalid context type: %s", type(context))
            return {"concept_graph": self._fallback_graph()}

        content_blocks = context.get("content_blocks", [])
        writing_brief = context.get("writing_brief", {})
        diagrams = context.get("diagrams", [])
        intake_metadata = context.get("intake_metadata", {})

        if not isinstance(content_blocks, list):
            content_blocks = []
        if not isinstance(writing_brief, dict):
            writing_brief = {}

        self._logger.info(
            "[concept_graph] Building outline from %d blocks", len(content_blocks)
        )

        # Extract info for prompt
        tone = writing_brief.get("tone", "technical")
        audience = writing_brief.get("audience", "general technical audience")
        target_length = writing_brief.get("target_length", {})
        thesis = writing_brief.get("thesis", "Not specified")
        exclusions = writing_brief.get("exclusions", [])
        title_preference = writing_brief.get("title_preference", "Not specified")

        # Collect headings from blocks
        headings = self._extract_headings(content_blocks)

        # Summarize text content (with truncation)
        text_summary = self._summarize_text_blocks(content_blocks)
        text_summary = self._truncate(text_summary, self._MAX_TEXT_SUMMARY_CHARS, "text_summary")

        # Format diagrams summary
        diagrams_summary = self._format_diagrams(diagrams)

        # Block type distribution
        block_types = self._get_block_type_distribution(content_blocks)

        # Format target length
        if isinstance(target_length, dict):
            length_str = f"{target_length.get('min_words', 800)}-{target_length.get('max_words', 2000)} words"
        else:
            length_str = str(target_length) if target_length else "1000-2000 words"

        user_message = USER_PROMPT_TEMPLATE.format(
            tone=tone,
            audience=audience,
            target_length=length_str,
            thesis=self._truncate(thesis, 500, "thesis"),
            exclusions=", ".join(exclusions) if exclusions else "None",
            title_preference=title_preference,
            block_count=len(content_blocks),
            block_types=block_types,
            headings=headings,
            text_summary=text_summary,
            diagrams_summary=diagrams_summary,
            content_domain=intake_metadata.get("content_domain", "general"),
        )

        result = await self._safe_call_llm_structured(
            system=SYSTEM_PROMPT,
            user=user_message,
            schema=CONCEPT_GRAPH_SCHEMA,
            fallback=self._fallback_graph(),
            max_tokens=self._MAX_TOKENS_GENERATE,
        )

        sections = result.get("sections", [])
        relationships = result.get("relationships", [])

        self._logger.info(
            "[concept_graph] Outline built: %d sections, %d relationships, strategy='%s'",
            len(sections),
            len(relationships),
            result.get("narrative_strategy", "")[:50],
        )

        return {
            "concept_graph": result,
        }

    # ------------------------------------------------------------------
    # FALLBACK
    # ------------------------------------------------------------------

    @staticmethod
    def _fallback_graph() -> dict:
        """Return a minimal valid concept graph when LLM call fails."""
        return {
            "sections": [
                {
                    "id": "section_1",
                    "title": "Introduction",
                    "subtopics": ["Overview"],
                    "key_concepts": [],
                    "order": 1,
                    "estimated_words": 500,
                    "diagram_ids": [],
                    "priority": "essential",
                },
                {
                    "id": "section_2",
                    "title": "Main Content",
                    "subtopics": ["Details"],
                    "key_concepts": [],
                    "order": 2,
                    "estimated_words": 1000,
                    "diagram_ids": [],
                    "priority": "essential",
                },
                {
                    "id": "section_3",
                    "title": "Conclusion",
                    "subtopics": ["Summary"],
                    "key_concepts": [],
                    "order": 3,
                    "estimated_words": 300,
                    "diagram_ids": [],
                    "priority": "essential",
                },
            ],
            "relationships": [],
            "narrative_strategy": "Standard introduction-body-conclusion structure (fallback).",
            "recommended_title": "Untitled Post",
        }

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_headings(blocks: list[dict]) -> str:
        """Extract heading blocks formatted as an indented list."""
        headings = []
        for b in blocks:
            if b.get("type") == "heading":
                level = b.get("metadata", {}).get("level", 1)
                indent = "  " * (level - 1)
                headings.append(f"{indent}- [{level}] {b.get('content', '')}")
        return "\n".join(headings) if headings else "No explicit headings found in source."

    @staticmethod
    def _summarize_text_blocks(blocks: list[dict]) -> str:
        """Collect first N chars of text blocks as a condensed summary."""
        text_parts = []
        char_count = 0
        max_chars = 6000

        for b in blocks:
            if b.get("type") in ("text", "quote"):
                content = b.get("content", "")
                if char_count + len(content) > max_chars:
                    remaining = max_chars - char_count
                    text_parts.append(content[:remaining] + "...")
                    break
                text_parts.append(content)
                char_count += len(content)

        return "\n\n".join(text_parts) if text_parts else "No text content available."

    @staticmethod
    def _format_diagrams(diagrams: list[dict]) -> str:
        """Format available diagrams as a brief list."""
        if not diagrams:
            return "No diagrams available."
        parts = []
        for d in diagrams:
            parts.append(
                f"- {d.get('id', '?')}: [{d.get('diagram_type', 'unknown')}] "
                f"{d.get('caption', 'No caption')}"
            )
        return "\n".join(parts)

    @staticmethod
    def _get_block_type_distribution(blocks: list[dict]) -> str:
        """Get a count of each block type."""
        counts: dict[str, int] = {}
        for b in blocks:
            btype = b.get("type", "unknown")
            counts[btype] = counts.get(btype, 0) + 1
        return ", ".join(f"{k}: {v}" for k, v in sorted(counts.items()))
