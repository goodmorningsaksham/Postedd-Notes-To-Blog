"""Diagram Reconstruction Agent - identifies visual diagrams and emits Mermaid code."""

import json
import logging
import re
from typing import Any

from app.agents.base import BaseAgent

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are Postedd's Diagram Reconstruction Specialist. You analyze descriptions of diagrams, \
sketches, flowcharts, and architecture visuals found in source documents and reconstruct \
them as valid Mermaid syntax.

## YOUR RESPONSIBILITIES
1. For each diagram description provided, determine the best Mermaid diagram type:
   - `flowchart TD` or `flowchart LR` for process flows, decision trees
   - `sequenceDiagram` for interactions between actors/systems over time
   - `classDiagram` for object relationships, data models
   - `erDiagram` for entity relationships
   - `graph TD` for hierarchies, org charts, architecture overviews
   - `stateDiagram-v2` for state machines
   - `gantt` for timelines
   - `pie` for proportional data
   - `mindmap` for concept maps

2. Generate syntactically valid Mermaid code that faithfully represents the described \
   diagram. Include:
   - All nodes/entities mentioned
   - All relationships/arrows with labels
   - Appropriate styling (subgraphs for grouping)

3. Write a concise `caption` (1-2 sentences) that summarizes what the diagram shows.

4. If a description is too vague to reconstruct, set `confidence` to "low" and still \
   produce a best-effort diagram.

## RULES
- Do NOT invent entities or relationships not mentioned in the description.
- If the description mentions colors or styling, add Mermaid style directives.
- Each diagram gets a unique `id` like "diagram_1", "diagram_2", etc.
- Test your Mermaid syntax mentally—avoid common errors like missing quotes around \
  labels with spaces.

## OUTPUT
Return a JSON object with key "diagrams" containing an array of diagram objects.
"""

VISION_SYSTEM_PROMPT = """\
You are a technical diagram analyst. You see an image of a diagram (flowchart, \
architecture diagram, sequence diagram, sketch, etc.). Your task:

1. Identify ALL nodes/boxes/entities and their labels.
2. Identify ALL connections/arrows and their labels/directions.
3. Identify groupings (subgraphs, swim lanes, clusters).
4. Determine the diagram type (flow, sequence, architecture, ER, state, hierarchy).
5. Note any annotations, legends, or callouts.

Return a JSON object:
{
  "diagram_type": "flowchart|sequence|architecture|er|state|hierarchy|other",
  "elements": [{"id": "...", "label": "...", "group": "..."}],
  "connections": [{"from": "...", "to": "...", "label": "...", "style": "solid|dashed"}],
  "groups": [{"id": "...", "label": "...", "elements": [...]}],
  "annotations": ["..."],
  "description": "A one-sentence summary of what this diagram represents"
}
"""

USER_PROMPT_TEMPLATE = """\
## DIAGRAM DESCRIPTIONS FROM SOURCE DOCUMENT
{diagram_descriptions}

## CONTENT BLOCKS TAGGED AS DIAGRAMS
{diagram_blocks}

## CONTEXT
The source document is about: {content_domain}

Reconstruct each identified diagram as Mermaid code. Return the JSON now.\
"""

DIAGRAMS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["diagrams"],
    "properties": {
        "diagrams": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "mermaid_code", "caption", "diagram_type"],
                "properties": {
                    "id": {"type": "string"},
                    "mermaid_code": {"type": "string"},
                    "caption": {"type": "string"},
                    "diagram_type": {
                        "type": "string",
                        "enum": [
                            "flowchart",
                            "sequence",
                            "class",
                            "er",
                            "state",
                            "gantt",
                            "pie",
                            "mindmap",
                            "architecture",
                        ],
                    },
                    "original_description": {"type": "string"},
                    "confidence": {
                        "type": "string",
                        "enum": ["high", "medium", "low"],
                    },
                },
            },
        },
    },
}


class DiagramReconstructionAgent(BaseAgent):
    """Identifies diagrams in source content and reconstructs them as Mermaid code.

    Uses vision LLM for images and text LLM for textual diagram descriptions.
    """

    name = "diagram_reconstruction"

    _MAX_INPUT_CHARS = 8000
    _MAX_CONTENT_CHARS = 8000
    _MAX_DESCRIPTION_CHARS = 4000
    _MAX_TOKENS_GENERATE = 2500

    async def run(self, context: dict) -> dict:
        """Identify and reconstruct diagrams from the source material.

        Args:
            context: Should contain 'content_blocks', optionally 'diagram_images',
                     and 'diagram_descriptions'.

        Returns:
            Dict with 'diagrams' (list of {id, mermaid_code, caption, ...}).
        """
        # --- Input validation ---
        if not isinstance(context, dict):
            self._logger.error("[diagram_reconstruction] Invalid context type: %s", type(context))
            return {"diagrams": [], "has_diagrams": False}

        content_blocks = context.get("content_blocks", [])
        diagram_images = context.get("diagram_images", [])
        diagram_descriptions = context.get("diagram_descriptions", "")
        content_domain = context.get("intake_metadata", {}).get("content_domain", "general")

        if not isinstance(content_blocks, list):
            content_blocks = []
        if not isinstance(diagram_descriptions, str):
            diagram_descriptions = str(diagram_descriptions) if diagram_descriptions else ""

        # Collect diagram-typed blocks from ingestion
        diagram_blocks = [
            b for b in content_blocks
            if b.get("type") in ("diagram", "image")
        ]

        self._logger.info(
            "[diagram_reconstruction] Found %d diagram blocks, %d images, %d chars descriptions",
            len(diagram_blocks),
            len(diagram_images),
            len(diagram_descriptions),
        )

        # If no diagrams found at all, return early
        if not diagram_blocks and not diagram_images and not diagram_descriptions:
            self._logger.info("[diagram_reconstruction] No diagrams detected, skipping")
            return {"diagrams": [], "has_diagrams": False}

        all_diagrams: list[dict] = []

        # Process images with vision LLM first
        if diagram_images:
            try:
                vision_diagrams = await self._process_images(diagram_images)
                all_diagrams.extend(vision_diagrams)
            except Exception as exc:
                self._logger.error(
                    "[diagram_reconstruction] Image processing failed: %s", exc
                )

        # Process textual descriptions with structured LLM
        if diagram_blocks or diagram_descriptions:
            try:
                text_diagrams = await self._process_descriptions(
                    diagram_blocks, diagram_descriptions, content_domain
                )
                all_diagrams.extend(text_diagrams)
            except Exception as exc:
                self._logger.error(
                    "[diagram_reconstruction] Description processing failed: %s", exc
                )

        # Deduplicate by content similarity (simple heuristic)
        all_diagrams = self._deduplicate(all_diagrams)

        # Validate Mermaid syntax (basic check)
        for diag in all_diagrams:
            diag["valid_syntax"] = self._validate_mermaid(diag.get("mermaid_code", ""))

        self._logger.info(
            "[diagram_reconstruction] Produced %d diagrams (%d valid syntax)",
            len(all_diagrams),
            sum(1 for d in all_diagrams if d.get("valid_syntax")),
        )

        return {
            "diagrams": all_diagrams,
            "has_diagrams": len(all_diagrams) > 0,
        }

    async def _process_images(self, images: list[bytes]) -> list[dict]:
        """Use vision LLM to analyze diagram images and generate Mermaid."""
        diagrams: list[dict] = []

        for idx, img_bytes in enumerate(images[:5]):  # Limit to 5 images
            self._logger.info(
                "[diagram_reconstruction] Vision-processing image %d", idx + 1
            )
            try:
                # Step 1: Analyze the image structure
                analysis_raw = await self.llm.generate_with_vision(
                    system_prompt=VISION_SYSTEM_PROMPT,
                    user_message="Analyze this diagram image. Identify all elements and connections.",
                    images=[img_bytes],
                    max_tokens=1500,
                )

                analysis = self._try_parse_json(analysis_raw)
                if not analysis:
                    analysis = {"description": analysis_raw, "diagram_type": "flowchart"}

                # Step 2: Convert analysis to Mermaid
                mermaid_code = await self._analysis_to_mermaid(analysis, idx)

                diagrams.append({
                    "id": f"diagram_{idx + 1}",
                    "mermaid_code": mermaid_code,
                    "caption": analysis.get("description", f"Diagram {idx + 1}"),
                    "diagram_type": self._normalize_diagram_type(
                        analysis.get("diagram_type", "flowchart")
                    ),
                    "original_description": analysis.get("description", ""),
                    "confidence": "medium",
                    "source": "image",
                })
            except Exception:
                self._logger.exception(
                    "[diagram_reconstruction] Failed to process image %d", idx + 1
                )

        return diagrams

    async def _analysis_to_mermaid(self, analysis: dict, idx: int) -> str:
        """Convert a structured diagram analysis into Mermaid code via LLM."""
        analysis_text = json.dumps(analysis, indent=2, default=str)
        analysis_text = self._truncate(analysis_text, 3000, "diagram_analysis")

        prompt = (
            "Convert this diagram analysis into valid Mermaid syntax. "
            "Return ONLY the Mermaid code, no markdown fences.\n\n"
            f"Analysis:\n{analysis_text}"
        )

        result = await self._safe_call_llm(
            system="You convert diagram descriptions into valid Mermaid syntax. "
            "Return only the raw Mermaid code, no explanation or markdown fences.",
            user=prompt,
            fallback=f"flowchart TD\n    A[Diagram {idx + 1}] --> B[Details unavailable]",
            max_tokens=1000,
            temperature=0.3,
        )

        # Strip any markdown fences
        return self._strip_mermaid_fences(result)

    async def _process_descriptions(
        self,
        diagram_blocks: list[dict],
        descriptions_text: str,
        content_domain: str,
    ) -> list[dict]:
        """Process textual diagram descriptions into Mermaid code."""
        # Format diagram blocks for the prompt
        blocks_text = ""
        for b in diagram_blocks[:10]:
            blocks_text += f"- [{b.get('metadata', {}).get('diagram_type', 'unknown')}] "
            blocks_text += f"{b.get('content', '')[:300]}\n"

        # Truncate inputs
        descriptions_text = self._truncate(
            descriptions_text, self._MAX_DESCRIPTION_CHARS, "diagram_descriptions"
        )
        blocks_text = self._truncate(blocks_text, 2000, "diagram_blocks_text")

        user_message = USER_PROMPT_TEMPLATE.format(
            diagram_descriptions=descriptions_text,
            diagram_blocks=blocks_text,
            content_domain=content_domain,
        )

        result = await self._safe_call_llm_structured(
            system=SYSTEM_PROMPT,
            user=user_message,
            schema=DIAGRAMS_SCHEMA,
            fallback={"diagrams": []},
            max_tokens=self._MAX_TOKENS_GENERATE,
        )

        diagrams = result.get("diagrams", [])

        # Clean up mermaid code (strip fences if LLM included them)
        for diag in diagrams:
            diag["mermaid_code"] = self._strip_mermaid_fences(
                diag.get("mermaid_code", "")
            )
            diag["source"] = "text_description"

        return diagrams

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    @staticmethod
    def _strip_mermaid_fences(code: str) -> str:
        """Remove markdown code fences from Mermaid output."""
        code = code.strip()
        if code.startswith("```mermaid"):
            code = code[len("```mermaid"):].strip()
        elif code.startswith("```"):
            code = code[3:].strip()
        if code.endswith("```"):
            code = code[:-3].strip()
        return code

    @staticmethod
    def _validate_mermaid(code: str) -> bool:
        """Basic Mermaid syntax validation (checks for common patterns)."""
        if not code.strip():
            return False
        first_line = code.strip().split("\n")[0].strip().lower()
        valid_starts = (
            "flowchart",
            "graph",
            "sequencediagram",
            "classdiagram",
            "erdiagram",
            "statediagram",
            "gantt",
            "pie",
            "mindmap",
            "%%",
        )
        # Also accept if it starts with a Mermaid keyword after possible comment
        return any(first_line.startswith(s) for s in valid_starts)

    @staticmethod
    def _normalize_diagram_type(raw_type: str) -> str:
        """Normalize diagram type to our enum values."""
        mapping = {
            "flowchart": "flowchart",
            "flow": "flowchart",
            "process": "flowchart",
            "sequence": "sequence",
            "class": "class",
            "object": "class",
            "er": "er",
            "entity": "er",
            "state": "state",
            "gantt": "gantt",
            "timeline": "gantt",
            "pie": "pie",
            "mindmap": "mindmap",
            "concept": "mindmap",
            "architecture": "architecture",
            "system": "architecture",
            "hierarchy": "architecture",
        }
        return mapping.get(raw_type.lower(), "flowchart")

    @staticmethod
    def _deduplicate(diagrams: list[dict]) -> list[dict]:
        """Remove diagrams with very similar descriptions."""
        if len(diagrams) <= 1:
            return diagrams

        seen_descriptions: set[str] = set()
        unique: list[dict] = []

        for diag in diagrams:
            # Create a fingerprint from the first 100 chars of the description
            desc = diag.get("original_description", "")[:100].lower().strip()
            if desc and desc in seen_descriptions:
                continue
            seen_descriptions.add(desc)
            unique.append(diag)

        return unique

    @staticmethod
    def _try_parse_json(text: str) -> dict | None:
        """Attempt to parse text as JSON, handling markdown fences."""
        cleaned = text.strip()
        if cleaned.startswith("```"):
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
