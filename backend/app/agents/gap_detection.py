"""Gap Detection Agent - finds assumed context, flags or fills content gaps."""

import json
import logging
from typing import Any

from app.agents.base import BaseAgent

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are Postedd's Gap Detection Analyst. You examine the structured outline (concept graph) \
against the available source content blocks to identify content that is:
1. **Assumed but not explained** — concepts the blog post references that the audience \
   might not know.
2. **Referenced but missing** — sections the outline calls for that have no supporting \
   source material.
3. **Incomplete transitions** — logical jumps between sections that need bridging content.
4. **Missing examples** — claims or explanations that would benefit from concrete examples \
   but none exist in the source.
5. **Audience mismatch** — content pitched at a level inconsistent with the target audience.

## YOUR RESPONSIBILITIES
For each gap you find:
- Describe it precisely (what is missing and where).
- Assign a severity: "critical" (post cannot stand without it), "major" (quality suffers \
  significantly), "minor" (nice to have).
- Provide a suggestion for how to fill it.
- If the gap can be filled from general knowledge without risking inaccuracy, provide \
  `filled_content` with a draft paragraph AND set `needs_human_review: true`.
- If filling the gap requires domain expertise or risks fabrication, leave `filled_content` \
  null and set `needs_human_review: true`.

## RULES
- Do NOT flag things the writing brief intentionally excludes.
- Consider the target audience: what is "assumed context" for a senior engineer is a \
  gap for a beginner audience.
- Severity should reflect impact on the READER, not the writer.
- Be specific about location (reference section ids from the concept graph).
- Maximum 15 gaps — prioritize by severity.

## OUTPUT
Return JSON with "gaps" array and "overall_readiness" score (0.0-1.0).\
"""

USER_PROMPT_TEMPLATE = """\
## WRITING BRIEF
- Tone: {tone}
- Audience: {audience}
- Thesis: {thesis}
- Exclusions: {exclusions}

## CONCEPT GRAPH (outline)
{concept_graph_json}

## SOURCE CONTENT BLOCKS (condensed)
{content_blocks_summary}

## DIAGRAMS AVAILABLE
{diagrams_count} diagrams covering: {diagram_topics}

## CONTENT DOMAIN & COMPLEXITY
Domain: {content_domain}
Complexity score: {complexity_score}/5

Analyze for gaps and missing content. Return the JSON now.\
"""

GAPS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["gaps", "overall_readiness"],
    "properties": {
        "gaps": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "location",
                    "description",
                    "severity",
                    "suggestion",
                    "needs_human_review",
                ],
                "properties": {
                    "location": {
                        "type": "string",
                        "description": "Section id or description of where the gap occurs.",
                    },
                    "gap_type": {
                        "type": "string",
                        "enum": [
                            "assumed_context",
                            "missing_source",
                            "incomplete_transition",
                            "missing_example",
                            "audience_mismatch",
                            "undefined_term",
                            "logical_jump",
                        ],
                    },
                    "description": {"type": "string"},
                    "severity": {
                        "type": "string",
                        "enum": ["critical", "major", "minor"],
                    },
                    "suggestion": {"type": "string"},
                    "filled_content": {
                        "type": ["string", "null"],
                        "description": "Draft paragraph to fill the gap, or null if risky.",
                    },
                    "needs_human_review": {"type": "boolean"},
                    "affected_concepts": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
            },
        },
        "overall_readiness": {
            "type": "number",
            "minimum": 0.0,
            "maximum": 1.0,
            "description": "How ready the content is for drafting (1.0 = fully ready).",
        },
        "summary": {
            "type": "string",
            "description": "1-2 sentence summary of the gap analysis.",
        },
    },
}


class GapDetectionAgent(BaseAgent):
    """Identifies content gaps, assumed context, and missing material.

    Produces a prioritized list of gaps with suggestions and optional
    auto-filled content for human review.
    """

    name = "gap_detection"

    _MAX_INPUT_CHARS = 8000
    _MAX_CONTENT_CHARS = 8000
    _MAX_BLOCKS_SUMMARY_CHARS = 5000
    _MAX_GRAPH_CHARS = 3000
    _MAX_TOKENS_GENERATE = 2000

    async def run(self, context: dict) -> dict:
        """Detect gaps between the outline and available source material.

        Args:
            context: Must contain 'concept_graph', 'content_blocks', 'writing_brief'.

        Returns:
            Dict with 'gaps' (list of gap objects) and 'overall_readiness' score.
        """
        # --- Input validation ---
        if not isinstance(context, dict):
            self._logger.error("[gap_detection] Invalid context type: %s", type(context))
            return {"gaps": [], "overall_readiness": 0.5, "gap_summary": ""}

        concept_graph = context.get("concept_graph", {})
        content_blocks = context.get("content_blocks", [])
        writing_brief = context.get("writing_brief", {})
        diagrams = context.get("diagrams", [])
        intake_metadata = context.get("intake_metadata", {})

        if not isinstance(concept_graph, dict):
            concept_graph = {}
        if not isinstance(content_blocks, list):
            content_blocks = []

        self._logger.info(
            "[gap_detection] Analyzing %d sections against %d content blocks",
            len(concept_graph.get("sections", [])),
            len(content_blocks),
        )

        # Build condensed content summary
        content_blocks_summary = self._build_blocks_summary(content_blocks)

        # Serialize concept graph with truncation
        concept_graph_json = json.dumps(concept_graph, indent=2, default=str)
        concept_graph_json = self._truncate(
            concept_graph_json, self._MAX_GRAPH_CHARS, "concept_graph_json"
        )

        # Brief fields
        tone = writing_brief.get("tone", "technical")
        audience = writing_brief.get("audience", "general technical audience")
        thesis = writing_brief.get("thesis", "Not specified")
        exclusions = writing_brief.get("exclusions", [])

        # Diagrams info
        diagram_topics = ", ".join(
            d.get("caption", "untitled")[:40] for d in diagrams[:5]
        ) if diagrams else "none"

        user_message = USER_PROMPT_TEMPLATE.format(
            tone=tone,
            audience=audience,
            thesis=self._truncate(thesis, 500, "thesis"),
            exclusions=", ".join(exclusions) if exclusions else "None",
            concept_graph_json=concept_graph_json,
            content_blocks_summary=content_blocks_summary,
            diagrams_count=len(diagrams),
            diagram_topics=diagram_topics,
            content_domain=intake_metadata.get("content_domain", "general"),
            complexity_score=intake_metadata.get("complexity_score", 3),
        )

        result = await self._safe_call_llm_structured(
            system=SYSTEM_PROMPT,
            user=user_message,
            schema=GAPS_SCHEMA,
            fallback={"gaps": [], "overall_readiness": 0.7, "summary": "Gap analysis unavailable."},
            max_tokens=self._MAX_TOKENS_GENERATE,
        )

        gaps = result.get("gaps", [])
        overall_readiness = result.get("overall_readiness", 0.5)

        # Count by severity
        critical = sum(1 for g in gaps if g.get("severity") == "critical")
        major = sum(1 for g in gaps if g.get("severity") == "major")
        minor = sum(1 for g in gaps if g.get("severity") == "minor")

        self._logger.info(
            "[gap_detection] Found %d gaps (critical=%d, major=%d, minor=%d). "
            "Readiness=%.2f",
            len(gaps),
            critical,
            major,
            minor,
            overall_readiness,
        )

        return {
            "gaps": gaps,
            "overall_readiness": overall_readiness,
            "gap_summary": result.get("summary", ""),
        }

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    def _build_blocks_summary(self, blocks: list[dict]) -> str:
        """Create a condensed summary of content blocks for the prompt."""
        parts: list[str] = []
        char_count = 0

        for b in blocks:
            btype = b.get("type", "unknown")
            content = b.get("content", "")
            idx = b.get("index", "?")

            if btype == "heading":
                level = b.get("metadata", {}).get("level", 1)
                line = f"[{idx}] H{level}: {content}"
            elif btype == "code":
                lang = b.get("metadata", {}).get("language", "")
                line = f"[{idx}] CODE({lang}): {content[:100]}..."
            elif btype == "list":
                count = b.get("metadata", {}).get("item_count", "?")
                line = f"[{idx}] LIST({count} items): {content[:100]}..."
            elif btype in ("diagram", "image"):
                line = f"[{idx}] DIAGRAM: {content[:100]}..."
            elif btype == "table":
                headers = b.get("metadata", {}).get("headers", [])
                line = f"[{idx}] TABLE(cols: {', '.join(headers[:5])})"
            else:
                line = f"[{idx}] TEXT: {content[:150]}..."

            if char_count + len(line) > self._MAX_BLOCKS_SUMMARY_CHARS:
                parts.append(f"... ({len(blocks) - len(parts)} more blocks)")
                break

            parts.append(line)
            char_count += len(line)

        return "\n".join(parts)
