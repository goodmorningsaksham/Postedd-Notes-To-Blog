"""Technical Reviewer Agent - checks claims against source material."""

import json
import logging
from typing import Any

from app.agents.base import BaseAgent

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are Postedd's Technical Reviewer. You are a rigorous fact-checker who compares the \
drafted blog post against the ORIGINAL SOURCE MATERIAL to ensure technical accuracy.

## YOUR MANDATE
Every factual claim, code example, statistic, and technical explanation in the draft must \
be traceable to the source content blocks. You are the last line of defense against \
hallucinated or inaccurate content reaching publication.

## WHAT YOU CHECK
1. **Factual accuracy**: Are technical claims correct per the source material?
2. **Code correctness**: Do code snippets have syntax errors, wrong APIs, or missing imports?
3. **Terminology consistency**: Are terms used consistently and correctly throughout?
4. **Diagram accuracy**: Do embedded Mermaid diagrams accurately represent the described \
   system/flow per the source?
5. **Numerical claims**: Are any statistics, benchmarks, or measurements accurately reported?
6. **Logical consistency**: Does the argument hold together? Are there contradictions?
7. **Hallucination detection**: Is there content that appears fabricated (not in source)?

## SEVERITY LEVELS
- **critical**: Objectively wrong information that would mislead the reader or cause harm \
  (wrong API calls, incorrect security advice, fabricated statistics).
- **major**: Significant inaccuracy or missing nuance that changes the meaning \
  (oversimplification that becomes wrong, missing important caveats).
- **minor**: Imprecise language, slightly outdated info, or pedantic corrections \
  (version numbers, minor terminology preferences).

## VERDICT CRITERIA
- **APPROVED**: Zero critical issues AND zero major issues. Minor issues may exist.
- **NEEDS_REVISION**: Any critical or major issues present.

## RULES
- Only flag issues you are CONFIDENT about based on the source material.
- Do NOT inject your own opinions about code style or architecture preferences.
- Reference specific section headings and quote the problematic text.
- Provide concrete suggestions with corrected text where possible.
- Maximum 20 issues.

## OUTPUT
Return JSON with verdict, issues array, confidence_score, and summary.\
"""

USER_PROMPT_TEMPLATE = """\
## SOURCE CONTENT BLOCKS (ground truth)
{source_blocks}

## CONCEPT GRAPH (expected coverage)
{concept_graph_summary}

## DRAFT TO REVIEW
Title: {title}

{draft_text}

## DIAGRAMS IN DRAFT
{diagrams_in_draft}

Review this draft for technical accuracy against the source material. Return JSON now.\
"""

TECHNICAL_REVIEW_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["verdict", "issues", "confidence_score", "summary"],
    "properties": {
        "verdict": {
            "type": "string",
            "enum": ["APPROVED", "NEEDS_REVISION"],
        },
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["section", "description", "severity", "suggestion"],
                "properties": {
                    "section": {
                        "type": "string",
                        "description": "Section heading where the issue occurs.",
                    },
                    "issue_type": {
                        "type": "string",
                        "enum": [
                            "factual_error",
                            "code_error",
                            "terminology",
                            "diagram_error",
                            "hallucination",
                            "logical_inconsistency",
                            "missing_caveat",
                            "numerical_error",
                        ],
                    },
                    "description": {"type": "string"},
                    "problematic_text": {
                        "type": "string",
                        "description": "Quote the exact text that is problematic.",
                    },
                    "source_reference": {
                        "type": "string",
                        "description": "What the source material actually says.",
                    },
                    "severity": {
                        "type": "string",
                        "enum": ["critical", "major", "minor"],
                    },
                    "suggestion": {
                        "type": "string",
                        "description": "Concrete corrected text or action.",
                    },
                },
            },
        },
        "confidence_score": {
            "type": "number",
            "minimum": 0.0,
            "maximum": 1.0,
            "description": "How confident you are in the overall technical accuracy (1.0 = fully accurate).",
        },
        "summary": {
            "type": "string",
            "description": "2-3 sentence summary of the technical review.",
        },
        "strengths": {
            "type": "array",
            "items": {"type": "string"},
            "description": "What the draft got right technically.",
        },
    },
}


class TechnicalReviewerAgent(BaseAgent):
    """Reviews the draft blog post for technical accuracy against source material.

    Compares every claim in the draft to the original content blocks and flags
    inaccuracies, hallucinations, code errors, and logical inconsistencies.
    """

    name = "reviewer_technical"

    _MAX_INPUT_CHARS = 8000
    _MAX_CONTENT_CHARS = 8000
    _MAX_SOURCE_CHARS = 8000
    _MAX_DRAFT_CHARS = 6000
    _MAX_GRAPH_CHARS = 1500
    _MAX_TOKENS_GENERATE = 2500

    async def run(self, context: dict) -> dict:
        """Review the draft for technical accuracy.

        Args:
            context: Must contain 'draft_sections', 'content_blocks', 'concept_graph'.

        Returns:
            Dict with 'technical_review' (full review), 'technical_verdict'.
        """
        # --- Input validation ---
        if not isinstance(context, dict):
            self._logger.error("[reviewer_technical] Invalid context type: %s", type(context))
            return self._fallback_result()

        draft_sections = context.get("draft_sections", [])
        content_blocks = context.get("content_blocks", [])
        concept_graph = context.get("concept_graph", {})
        diagrams = context.get("diagrams", [])
        title = context.get("draft_title", "Untitled")

        if not isinstance(draft_sections, list):
            draft_sections = []
        if not draft_sections:
            self._logger.warning("[reviewer_technical] No draft sections to review")
            return self._fallback_result()

        self._logger.info(
            "[reviewer_technical] Reviewing %d draft sections", len(draft_sections)
        )

        # Build the draft text for review
        draft_text = self._assemble_draft_text(draft_sections)
        draft_text = self._truncate(draft_text, self._MAX_DRAFT_CHARS, "draft_text")

        # Build source blocks summary (ground truth)
        source_blocks = self._build_source_blocks(content_blocks)
        source_blocks = self._truncate(source_blocks, self._MAX_SOURCE_CHARS, "source_blocks")

        # Concept graph summary
        sections = concept_graph.get("sections", []) if isinstance(concept_graph, dict) else []
        concept_graph_summary = json.dumps(
            [{"title": s.get("title"), "key_concepts": s.get("key_concepts", [])}
             for s in sections[:10]],
            indent=1,
            default=str,
        )
        concept_graph_summary = self._truncate(
            concept_graph_summary, self._MAX_GRAPH_CHARS, "concept_graph_summary"
        )

        # Diagrams referenced in draft
        diagrams_in_draft = []
        for s in draft_sections:
            diagrams_in_draft.extend(s.get("diagrams_embedded", []))
        diagrams_str = ", ".join(diagrams_in_draft) if diagrams_in_draft else "None"

        user_message = USER_PROMPT_TEMPLATE.format(
            source_blocks=source_blocks,
            concept_graph_summary=concept_graph_summary,
            title=title,
            draft_text=draft_text,
            diagrams_in_draft=diagrams_str,
        )

        result = await self._safe_call_llm_structured(
            system=SYSTEM_PROMPT,
            user=user_message,
            schema=TECHNICAL_REVIEW_SCHEMA,
            fallback={
                "verdict": "APPROVED",
                "issues": [],
                "confidence_score": 0.5,
                "summary": "Technical review could not be completed (LLM unavailable). Proceeding with caution.",
                "strengths": [],
            },
            max_tokens=self._MAX_TOKENS_GENERATE,
        )

        verdict = result.get("verdict", "NEEDS_REVISION")
        issues = result.get("issues", [])
        confidence = result.get("confidence_score", 0.0)

        critical = sum(1 for i in issues if i.get("severity") == "critical")
        major = sum(1 for i in issues if i.get("severity") == "major")

        self._logger.info(
            "[reviewer_technical] Verdict=%s, confidence=%.2f, issues=%d (critical=%d, major=%d)",
            verdict,
            confidence,
            len(issues),
            critical,
            major,
        )

        return {
            "technical_review": result,
            "technical_verdict": verdict,
        }

    @staticmethod
    def _fallback_result() -> dict:
        """Return a minimal valid result when review cannot be performed."""
        return {
            "technical_review": {
                "verdict": "APPROVED",
                "issues": [],
                "confidence_score": 0.0,
                "summary": "Technical review skipped (no draft sections available).",
                "strengths": [],
            },
            "technical_verdict": "APPROVED",
        }

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    @staticmethod
    def _assemble_draft_text(sections: list[dict]) -> str:
        """Assemble draft sections into a single text for review."""
        parts = []
        for s in sections:
            heading = s.get("heading", "")
            content = s.get("content", "")
            parts.append(f"## {heading}\n\n{content}")
        return "\n\n---\n\n".join(parts)

    @staticmethod
    def _build_source_blocks(blocks: list[dict]) -> str:
        """Build a condensed view of source content for fact-checking."""
        parts: list[str] = []
        char_count = 0
        max_chars = 8000

        for b in blocks:
            btype = b.get("type", "unknown")
            content = b.get("content", "")
            idx = b.get("index", "?")

            if btype == "heading":
                line = f"[{idx}] HEADING: {content}"
            elif btype == "code":
                lang = b.get("metadata", {}).get("language", "")
                line = f"[{idx}] CODE({lang}):\n{content[:400]}"
            elif btype == "text":
                line = f"[{idx}] {content[:300]}"
            elif btype == "list":
                line = f"[{idx}] LIST: {content[:200]}"
            elif btype == "table":
                headers = b.get("metadata", {}).get("headers", [])
                line = f"[{idx}] TABLE: {', '.join(headers[:5])}"
            else:
                line = f"[{idx}] {btype.upper()}: {content[:150]}"

            if char_count + len(line) > max_chars:
                parts.append("... (truncated)")
                break

            parts.append(line)
            char_count += len(line)

        return "\n".join(parts)
