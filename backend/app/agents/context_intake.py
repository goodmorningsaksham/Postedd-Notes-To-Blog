"""Context Intake Agent - validates, enriches, and structures the user's writing brief."""

import json
import logging
from typing import Any

from app.agents.base import BaseAgent

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are Postedd's Context Intake Specialist. Your role is to validate a user-submitted \
writing brief for a blog post and enrich it with inferred metadata so downstream agents \
can work from a complete, unambiguous specification.

## YOUR RESPONSIBILITIES
1. **Validate** every field in the brief. If a required field is missing or too vague, \
   set its value to a sensible default and add a note in `inferred_defaults`.
2. **Normalize** tone labels to one of: technical, conversational, tutorial, narrative, formal.
3. **Infer** the content domain and primary audience segment from the combination of the \
   brief fields and the uploaded source material's preview.
4. **Detect contradictions** (e.g., audience="beginners" but tone="deeply technical with jargon").
5. **Expand** the thesis into a one-paragraph thesis_expanded that downstream agents can \
   use as a north star.
6. **Estimate** complexity on a 1-5 scale based on subject matter and audience.

## OUTPUT RULES
- Return valid JSON conforming exactly to the schema below.
- Do NOT fabricate information about the source document's content. Only use what you see \
  in content_preview.
- If the user's brief has exclusions, verify they make sense relative to the source content.
- Be concise in all string fields (max 200 chars for short fields, max 500 for expanded ones).
"""

USER_PROMPT_TEMPLATE = """\
## USER'S WRITING BRIEF
```json
{writing_brief_json}
```

## SOURCE DOCUMENT INFO
- Filename: {filename}
- File type: {file_type}

## CONTENT PREVIEW (first ~2000 chars of source)
```
{content_preview}
```

Validate and enrich this brief. Return the structured output now.\
"""

INTAKE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "validated_brief",
        "inferred_defaults",
        "contradictions",
        "content_domain",
        "complexity_score",
    ],
    "properties": {
        "validated_brief": {
            "type": "object",
            "description": "The complete, validated writing brief with all fields populated.",
            "properties": {
                "tone": {
                    "type": "string",
                    "enum": ["technical", "conversational", "tutorial", "narrative", "formal"],
                },
                "audience": {"type": "string"},
                "exclusions": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "thesis": {"type": "string"},
                "thesis_expanded": {"type": "string"},
                "target_length": {
                    "type": "object",
                    "properties": {
                        "min_words": {"type": "integer"},
                        "max_words": {"type": "integer"},
                    },
                },
                "title_preference": {"type": "string"},
                "keywords": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
        },
        "inferred_defaults": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "field": {"type": "string"},
                    "original_value": {"type": "string"},
                    "inferred_value": {"type": "string"},
                    "reason": {"type": "string"},
                },
            },
        },
        "contradictions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "fields": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "description": {"type": "string"},
                    "resolution": {"type": "string"},
                },
            },
        },
        "content_domain": {"type": "string"},
        "audience_segment": {"type": "string"},
        "complexity_score": {
            "type": "integer",
            "minimum": 1,
            "maximum": 5,
        },
        "source_document_type": {
            "type": "string",
            "enum": [
                "technical_report",
                "whitepaper",
                "presentation",
                "notes",
                "code_documentation",
                "research_paper",
                "tutorial",
                "mixed",
                "unknown",
            ],
        },
    },
}


class ContextIntakeAgent(BaseAgent):
    """Validates and enriches the user's writing brief for downstream agents.

    This is the first agent in the pipeline. It ensures all subsequent agents
    have a consistent, complete specification to work from.
    """

    name = "context_intake"

    _MAX_INPUT_CHARS = 8000
    _MAX_CONTENT_CHARS = 8000
    _MAX_PREVIEW_CHARS = 2000
    _MAX_BRIEF_CHARS = 3000

    async def run(self, context: dict) -> dict:
        """Validate and enrich the user writing brief.

        Args:
            context: Must contain 'writing_brief' (dict from questionnaire),
                     'filename', and 'content_preview'.

        Returns:
            Dict with 'writing_brief' (validated/enriched) and intake metadata.
        """
        # --- Input validation ---
        if not isinstance(context, dict):
            self._logger.error("[context_intake] Invalid context type: %s", type(context))
            return self._fallback_result(context)

        writing_brief = context.get("writing_brief", {})
        if not isinstance(writing_brief, dict):
            self._logger.warning(
                "[context_intake] writing_brief is not a dict, using empty brief"
            )
            writing_brief = {}

        filename = context.get("filename", "unknown")
        content_preview = context.get("content_preview", "")

        if not content_preview and not writing_brief:
            self._logger.warning(
                "[context_intake] Both content_preview and writing_brief are empty"
            )

        self._logger.info(
            "[context_intake] Processing brief for file: %s", filename
        )

        # Determine file type from extension
        file_type = self._detect_file_type(filename)

        # Build user prompt with truncation safety
        brief_json = json.dumps(writing_brief, indent=2, default=str)
        brief_json = self._truncate(brief_json, self._MAX_BRIEF_CHARS, "writing_brief_json")
        content_preview = self._truncate(content_preview, self._MAX_PREVIEW_CHARS, "content_preview")

        user_message = USER_PROMPT_TEMPLATE.format(
            writing_brief_json=brief_json,
            filename=filename,
            file_type=file_type,
            content_preview=content_preview,
        )

        # --- LLM call with graceful degradation ---
        result = await self._safe_call_llm_structured(
            system=SYSTEM_PROMPT,
            user=user_message,
            schema=INTAKE_SCHEMA,
            fallback=self._build_fallback_result(writing_brief),
            max_tokens=1500,
        )

        validated_brief = result.get("validated_brief", writing_brief)
        inferred_defaults = result.get("inferred_defaults", [])
        contradictions = result.get("contradictions", [])

        self._logger.info(
            "[context_intake] Brief validated. Inferred %d defaults, found %d contradictions. "
            "Domain=%s, complexity=%d",
            len(inferred_defaults),
            len(contradictions),
            result.get("content_domain", "unknown"),
            result.get("complexity_score", 0),
        )

        return {
            "writing_brief": validated_brief,
            "intake_metadata": {
                "inferred_defaults": inferred_defaults,
                "contradictions": contradictions,
                "content_domain": result.get("content_domain", "unknown"),
                "audience_segment": result.get("audience_segment", ""),
                "complexity_score": result.get("complexity_score", 3),
                "source_document_type": result.get("source_document_type", "unknown"),
            },
            "filename": filename,
            "file_type": file_type,
        }

    def _fallback_result(self, context: dict) -> dict:
        """Return a minimal valid result when input is invalid."""
        writing_brief = context.get("writing_brief", {}) if isinstance(context, dict) else {}
        return {
            "writing_brief": writing_brief,
            "intake_metadata": {
                "inferred_defaults": [],
                "contradictions": [],
                "content_domain": "unknown",
                "audience_segment": "",
                "complexity_score": 3,
                "source_document_type": "unknown",
            },
            "filename": "unknown",
            "file_type": "unknown",
        }

    @staticmethod
    def _build_fallback_result(writing_brief: dict) -> dict:
        """Build a fallback structured result when LLM call fails."""
        return {
            "validated_brief": writing_brief,
            "inferred_defaults": [],
            "contradictions": [],
            "content_domain": "unknown",
            "audience_segment": "general",
            "complexity_score": 3,
            "source_document_type": "unknown",
        }

    @staticmethod
    def _detect_file_type(filename: str) -> str:
        """Map filename extension to a file type label."""
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        type_map = {
            "pdf": "pdf",
            "docx": "docx",
            "doc": "docx",
            "txt": "text",
            "md": "markdown",
            "png": "image",
            "jpg": "image",
            "jpeg": "image",
            "webp": "image",
            "pptx": "presentation",
            "ppt": "presentation",
        }
        return type_map.get(ext, "unknown")
