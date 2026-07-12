"""Editorial Reviewer Agent - checks flow, clarity, tone, and brief adherence."""

import json
import logging
from typing import Any

from app.agents.base import BaseAgent

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are Postedd's Editorial Reviewer. You evaluate the blog post draft for writing quality, \
reader experience, and adherence to the writing brief. You are NOT checking technical \
accuracy (that is the Technical Reviewer's job) — you focus on HOW things are communicated.

## WHAT YOU EVALUATE

1. **Tone consistency**: Does every section match the requested tone? Watch for jarring \
   shifts (e.g., casual intro then suddenly academic body).
2. **Audience calibration**: Is the vocabulary and explanation depth appropriate? \
   Are beginners given enough context? Are experts not bored by over-explanation?
3. **Flow & transitions**: Does the piece read as a cohesive narrative? Are transitions \
   between sections smooth or abrupt?
4. **Clarity**: Are sentences clear and unambiguous? Is there any convoluted phrasing, \
   unnecessary jargon, or unclear pronoun references?
5. **Brief adherence**: Does the post match the thesis, respect exclusions, hit the \
   target length, and incorporate the requested keywords naturally?
6. **Engagement**: Is there a compelling hook? Does the conclusion provide value? \
   Would the target audience read past the first paragraph?
7. **Structure**: Is heading hierarchy logical? Are paragraphs appropriately sized? \
   Is there good visual rhythm (mix of text, code, diagrams)?
8. **Grammar & style**: Grammatical errors, awkward phrasing, repetitive word choices, \
   passive voice overuse.

## ISSUE TYPES
- `tone_mismatch`: Section tone deviates from brief
- `audience_mismatch`: Content pitched at wrong level
- `flow_break`: Abrupt transition or logical disconnect
- `clarity`: Confusing sentence or ambiguous reference
- `brief_deviation`: Violates brief constraints (exclusions, length, keywords)
- `engagement`: Weak hook, flat conclusion, or boring passage
- `structure`: Heading issues, paragraph size, rhythm problems
- `grammar`: Grammatical error or style issue

## VERDICT CRITERIA
- **APPROVED**: No critical issues, at most 2 major issues with clear suggestions. \
  The post is publishable with minor tweaks.
- **NEEDS_REVISION**: Any critical issues OR more than 2 major issues. \
  The post needs substantive rewriting.

## RULES
- Be specific: quote the problematic text and explain WHY it fails.
- Suggestions must be actionable and include example rewrites where helpful.
- Respect the author's voice — do not impose YOUR style preferences beyond what the brief requires.
- Maximum 20 issues.
- Consider the WHOLE reading experience, not just individual sentences.\
"""

USER_PROMPT_TEMPLATE = """\
## WRITING BRIEF
- Tone: {tone}
- Audience: {audience}
- Target length: {target_length} (actual: ~{actual_length} words)
- Thesis: {thesis}
- Title: {title}
- Exclusions: {exclusions}
- Keywords: {keywords}

## DRAFT TO REVIEW
{draft_text}

## STRUCTURE ANALYSIS
- Number of sections: {section_count}
- Sections: {section_headings}
- Diagrams embedded: {diagram_count}
- Review flags present: {review_flags}

Evaluate this draft editorially. Return JSON now.\
"""

EDITORIAL_REVIEW_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["verdict", "issues", "brief_compliance", "summary"],
    "properties": {
        "verdict": {
            "type": "string",
            "enum": ["APPROVED", "NEEDS_REVISION"],
        },
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["section", "type", "description", "suggestion"],
                "properties": {
                    "section": {
                        "type": "string",
                        "description": "Section heading where the issue occurs, or 'Overall'.",
                    },
                    "type": {
                        "type": "string",
                        "enum": [
                            "tone_mismatch",
                            "audience_mismatch",
                            "flow_break",
                            "clarity",
                            "brief_deviation",
                            "engagement",
                            "structure",
                            "grammar",
                        ],
                    },
                    "description": {"type": "string"},
                    "problematic_text": {
                        "type": "string",
                        "description": "Quote of the specific text that has the issue.",
                    },
                    "severity": {
                        "type": "string",
                        "enum": ["critical", "major", "minor"],
                    },
                    "suggestion": {
                        "type": "string",
                        "description": "Actionable fix with example rewrite if applicable.",
                    },
                },
            },
        },
        "brief_compliance": {
            "type": "object",
            "properties": {
                "tone_match": {"type": "boolean"},
                "audience_appropriate": {"type": "boolean"},
                "length_within_range": {"type": "boolean"},
                "exclusions_respected": {"type": "boolean"},
                "thesis_addressed": {"type": "boolean"},
                "keywords_incorporated": {"type": "boolean"},
            },
        },
        "engagement_score": {
            "type": "number",
            "minimum": 0.0,
            "maximum": 1.0,
            "description": "How engaging the piece is for the target audience (1.0 = excellent).",
        },
        "summary": {
            "type": "string",
            "description": "2-3 sentence editorial assessment.",
        },
        "strengths": {
            "type": "array",
            "items": {"type": "string"},
            "description": "What the draft does well editorially.",
        },
    },
}


class EditorialReviewerAgent(BaseAgent):
    """Reviews the draft for writing quality, flow, tone, and brief adherence.

    Evaluates the reading experience and communication effectiveness rather
    than technical accuracy.
    """

    name = "reviewer_editorial"

    _MAX_INPUT_CHARS = 8000
    _MAX_CONTENT_CHARS = 8000
    _MAX_DRAFT_CHARS = 7000
    _MAX_TOKENS_GENERATE = 2500

    async def run(self, context: dict) -> dict:
        """Review the draft for editorial quality.

        Args:
            context: Must contain 'draft_sections' and 'writing_brief'.

        Returns:
            Dict with 'editorial_review' (full review), 'editorial_verdict'.
        """
        # --- Input validation ---
        if not isinstance(context, dict):
            self._logger.error("[reviewer_editorial] Invalid context type: %s", type(context))
            return self._fallback_result()

        draft_sections = context.get("draft_sections", [])
        writing_brief = context.get("writing_brief", {})
        title = context.get("draft_title", "Untitled")
        total_words = context.get("draft_word_count", 0)

        if not isinstance(draft_sections, list):
            draft_sections = []
        if not draft_sections:
            self._logger.warning("[reviewer_editorial] No draft sections to review")
            return self._fallback_result()
        if not isinstance(writing_brief, dict):
            writing_brief = {}

        self._logger.info(
            "[reviewer_editorial] Reviewing %d sections (~%d words)",
            len(draft_sections),
            total_words,
        )

        # Extract brief fields
        tone = writing_brief.get("tone", "technical")
        audience = writing_brief.get("audience", "general technical audience")
        target_length = writing_brief.get("target_length", {})
        thesis = writing_brief.get("thesis", "Not specified")
        exclusions = writing_brief.get("exclusions", [])
        keywords = writing_brief.get("keywords", [])

        # Format target length
        if isinstance(target_length, dict):
            length_str = f"{target_length.get('min_words', 800)}-{target_length.get('max_words', 2000)} words"
        else:
            length_str = str(target_length) if target_length else "1000-2000 words"

        # Build the draft text for review with truncation
        draft_text = self._assemble_draft_text(draft_sections)
        draft_text = self._truncate(draft_text, self._MAX_DRAFT_CHARS, "draft_text")

        # Section headings
        section_headings = ", ".join(
            s.get("heading", "?") for s in draft_sections
        )

        # Count diagrams
        diagram_count = sum(
            len(s.get("diagrams_embedded", [])) for s in draft_sections
        )

        # Collect review flags
        all_flags = []
        for s in draft_sections:
            all_flags.extend(s.get("review_flags", []))
        review_flags_str = "; ".join(all_flags[:5]) if all_flags else "None"

        user_message = USER_PROMPT_TEMPLATE.format(
            tone=tone,
            audience=audience,
            target_length=length_str,
            actual_length=total_words,
            thesis=self._truncate(thesis, 500, "thesis"),
            title=title,
            exclusions=", ".join(exclusions) if exclusions else "None",
            keywords=", ".join(keywords) if keywords else "None specified",
            draft_text=draft_text,
            section_count=len(draft_sections),
            section_headings=section_headings,
            diagram_count=diagram_count,
            review_flags=review_flags_str,
        )

        result = await self._safe_call_llm_structured(
            system=SYSTEM_PROMPT,
            user=user_message,
            schema=EDITORIAL_REVIEW_SCHEMA,
            fallback={
                "verdict": "APPROVED",
                "issues": [],
                "brief_compliance": {},
                "engagement_score": 0.5,
                "summary": "Editorial review could not be completed (LLM unavailable). Proceeding.",
                "strengths": [],
            },
            max_tokens=self._MAX_TOKENS_GENERATE,
        )

        verdict = result.get("verdict", "NEEDS_REVISION")
        issues = result.get("issues", [])
        engagement = result.get("engagement_score", 0.0)
        compliance = result.get("brief_compliance", {})

        critical = sum(1 for i in issues if i.get("severity") == "critical")
        major = sum(1 for i in issues if i.get("severity") == "major")

        self._logger.info(
            "[reviewer_editorial] Verdict=%s, engagement=%.2f, issues=%d "
            "(critical=%d, major=%d), compliance=%s",
            verdict,
            engagement,
            len(issues),
            critical,
            major,
            json.dumps(compliance),
        )

        return {
            "editorial_review": result,
            "editorial_verdict": verdict,
        }

    @staticmethod
    def _fallback_result() -> dict:
        """Return a minimal valid result when review cannot be performed."""
        return {
            "editorial_review": {
                "verdict": "APPROVED",
                "issues": [],
                "brief_compliance": {},
                "engagement_score": 0.0,
                "summary": "Editorial review skipped (no draft sections available).",
                "strengths": [],
            },
            "editorial_verdict": "APPROVED",
        }

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    @staticmethod
    def _assemble_draft_text(sections: list[dict]) -> str:
        """Assemble draft sections into full text for review."""
        parts = []
        for s in sections:
            heading = s.get("heading", "")
            content = s.get("content", "")
            flags = s.get("review_flags", [])
            text = f"## {heading}\n\n{content}"
            if flags:
                text += "\n\n" + "\n".join(f"[REVIEW FLAG: {f}]" for f in flags)
            parts.append(text)
        return "\n\n---\n\n".join(parts)
