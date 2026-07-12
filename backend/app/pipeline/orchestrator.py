"""Pipeline orchestrator - runs agents in sequence with event emission."""

import asyncio
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import aiofiles

from app.config import settings
from app.services.llm.base import get_llm_provider
from app.agents.context_intake import ContextIntakeAgent
from app.agents.ingestion import IngestionAgent
from app.agents.diagram_reconstruction import DiagramReconstructionAgent
from app.agents.concept_graph import ConceptGraphAgent
from app.agents.gap_detection import GapDetectionAgent
from app.agents.drafting import DraftingAgent
from app.agents.reviewer_technical import TechnicalReviewerAgent
from app.agents.reviewer_editorial import EditorialReviewerAgent
from app.agents.formatter import FormatterAgent
from app.pipeline.state import PipelineState, PipelineStage, STAGE_ORDER
from app.pipeline.event_bus import PipelineEventBus, get_event_bus

logger = logging.getLogger(__name__)


class PipelineOrchestrator:
    """Orchestrates the document processing pipeline.

    Runs agents in sequence, manages state transitions, handles
    the review feedback loop (max 2 retries), and emits events
    for real-time progress tracking via SSE.

    This class is designed to run within a BackgroundTask.
    """

    _MAX_REVIEW_RETRIES = 2
    _TOTAL_STAGES = len(STAGE_ORDER)
    _AGENT_TIMEOUT_S = 120  # 2 minutes per agent call
    _PIPELINE_TIMEOUT_S = 900  # 15 minutes total
    _AGENT_RETRY_DELAY_S = 5  # Delay before retrying a failed agent

    # Class-level cancellation flags: project_id -> bool
    _cancellation_flags: dict[str, bool] = {}

    # Class-level set of currently-running project_ids for concurrency protection
    _running_projects: set[str] = set()
    _running_lock = asyncio.Lock()

    @classmethod
    def cancel(cls, project_id: str) -> None:
        """Set the cancellation flag for a project's pipeline."""
        cls._cancellation_flags[project_id] = True
        logger.info("[Orchestrator] Cancellation requested for project %s", project_id)

    @classmethod
    def is_cancelled(cls, project_id: str) -> bool:
        """Check if a project's pipeline has been flagged for cancellation."""
        return cls._cancellation_flags.get(project_id, False)

    @classmethod
    def _clear_cancellation(cls, project_id: str) -> None:
        """Clear the cancellation flag for a project."""
        cls._cancellation_flags.pop(project_id, None)

    @classmethod
    async def acquire_project(cls, project_id: str) -> bool:
        """Attempt to acquire exclusive run rights for a project.

        Returns True if acquired, False if the project is already running.
        """
        async with cls._running_lock:
            if project_id in cls._running_projects:
                return False
            cls._running_projects.add(project_id)
            return True

    @classmethod
    async def release_project(cls, project_id: str) -> None:
        """Release the exclusive run lock for a project."""
        async with cls._running_lock:
            cls._running_projects.discard(project_id)

    @classmethod
    def is_project_running(cls, project_id: str) -> bool:
        """Check if a project has an orchestrator currently running."""
        return project_id in cls._running_projects

    def __init__(
        self,
        project_id: str,
        file_path: str,
        writing_brief: dict[str, Any],
        event_bus: Optional[PipelineEventBus] = None,
        resume_from_stage: Optional[PipelineStage] = None,
        resume_context: Optional[dict[str, Any]] = None,
    ):
        self.project_id = project_id
        self.file_path = file_path
        self.writing_brief = writing_brief
        self.state = PipelineState(project_id=project_id)
        self.event_bus = event_bus or get_event_bus()
        self._stages_completed_count = 0
        self._pipeline_start: Optional[datetime] = None
        self._resume_from_stage = resume_from_stage
        self._resume_context = resume_context

        # Initialize LLM provider
        self.llm = get_llm_provider(settings.LLM_PROVIDER)

        # Initialize agents
        self.agents = {
            PipelineStage.INTAKE: ContextIntakeAgent(self.llm),
            PipelineStage.INGESTION: IngestionAgent(self.llm),
            PipelineStage.DIAGRAM: DiagramReconstructionAgent(self.llm),
            PipelineStage.CONCEPT_GRAPH: ConceptGraphAgent(self.llm),
            PipelineStage.GAP_DETECTION: GapDetectionAgent(self.llm),
            PipelineStage.DRAFTING: DraftingAgent(self.llm),
            PipelineStage.REVIEW_TECHNICAL: TechnicalReviewerAgent(self.llm),
            PipelineStage.REVIEW_EDITORIAL: EditorialReviewerAgent(self.llm),
            PipelineStage.FORMATTING: FormatterAgent(self.llm),
        }

        # Stages log for tracking timing
        self.stages_log: list[dict[str, Any]] = []

        # State file path for persistence
        self._state_dir = Path(settings.STORAGE_PATH) / project_id
        self._state_file = self._state_dir / "pipeline_state.json"

    @property
    def progress_percent(self) -> int:
        """Calculate current progress as a percentage."""
        if self._TOTAL_STAGES == 0:
            return 0
        return int((self._stages_completed_count / self._TOTAL_STAGES) * 100)

    async def run(self) -> PipelineState:
        """Execute the full pipeline sequentially.

        Returns:
            The final PipelineState (COMPLETE or FAILED).

        Raises:
            RuntimeError: If the project is already running in another orchestrator.
        """
        # Concurrent pipeline protection
        acquired = await self.acquire_project(self.project_id)
        if not acquired:
            error_msg = (
                f"Project {self.project_id} already has a pipeline running. "
                "Cannot start a second concurrent instance."
            )
            logger.error("[Orchestrator] %s", error_msg)
            self.state.fail(error_msg)
            return self.state

        # Clear any stale cancellation flag from a previous run
        self._clear_cancellation(self.project_id)

        try:
            return await self._run_with_protection()
        finally:
            # Always release the project lock and clear cancellation flag
            await self.release_project(self.project_id)
            self._clear_cancellation(self.project_id)

    async def _run_with_protection(self) -> PipelineState:
        """Inner run method, called after acquiring the project lock."""
        self._pipeline_start = datetime.now(timezone.utc)

        logger.info(
            "[Orchestrator] Starting pipeline for project %s (file: %s)",
            self.project_id,
            self.file_path,
        )

        source_type = self.writing_brief.get("source_type", "upload")

        # If resuming from a previous failed stage, use the saved context
        if self._resume_from_stage and self._resume_context:
            context = dict(self._resume_context)
            logger.info(
                "[Orchestrator] Resuming pipeline from stage %s for project %s",
                self._resume_from_stage.value,
                self.project_id,
            )
        else:
            # Initialize context with file info and writing brief
            context: dict[str, Any] = {
                "project_id": self.project_id,
                "file_path": self.file_path,
                "writing_brief": self.writing_brief,
                "source_type": source_type,
                "filename": self.file_path.rsplit("/", 1)[-1] if "/" in self.file_path else self.file_path,
                "file_type": "json" if source_type == "onenote" else self._detect_file_type(),
                "raw_content": "",
                "content_preview": "",
            }

            # Persist initial state
            await self._persist_state("started", context)

            # For OneNote sources, skip raw file loading since content is pre-parsed JSON.
            # The IngestionAgent detects source_type=="onenote" and loads the JSON directly.
            if source_type == "onenote":
                logger.info(
                    "[Orchestrator] OneNote source detected; skipping raw file load (pre-parsed JSON at %s)",
                    self.file_path,
                )
                # Load a brief preview from the JSON for the ContextIntakeAgent
                try:
                    async with aiofiles.open(self.file_path, mode="r", encoding="utf-8") as f:
                        onenote_data = json.loads(await f.read())
                    # Build a textual preview from the first few content blocks
                    preview_parts: list[str] = []
                    for block in onenote_data.get("content_blocks", [])[:10]:
                        preview_parts.append(block.get("content", ""))
                    context["raw_content"] = "\n\n".join(preview_parts)
                    context["content_preview"] = context["raw_content"][:3000]
                    # Pass pre-parsed blocks directly so ingestion can short-circuit
                    context["content_blocks"] = onenote_data.get("content_blocks", [])
                except Exception as exc:
                    logger.warning("[Orchestrator] Could not pre-load OneNote JSON preview: %s", exc)
                    context["content_preview"] = "[OneNote page - content will be parsed by ingestion agent]"
            else:
                # Standard upload path: load raw file content
                context["raw_content"] = await self._load_file_content()
                context["content_preview"] = context["raw_content"][:3000]

        # Check total pipeline timeout wrapper
        try:
            return await asyncio.wait_for(
                self._run_pipeline_stages(context),
                timeout=self._PIPELINE_TIMEOUT_S,
            )
        except asyncio.TimeoutError:
            error_msg = (
                f"Pipeline exceeded total timeout of {self._PIPELINE_TIMEOUT_S}s "
                f"({self._PIPELINE_TIMEOUT_S // 60} minutes). "
                f"Completed {self._stages_completed_count}/{self._TOTAL_STAGES} stages."
            )
            logger.error("[Orchestrator] %s", error_msg)
            self.state.fail(error_msg)
            self.state.context = self._build_partial_result(context)
            await self._emit_error(self.state.current_stage.value)
            await self._persist_state("timeout", context)
            return self.state

    async def _run_pipeline_stages(self, context: dict[str, Any]) -> PipelineState:
        """Run all pipeline stages (separated for timeout wrapping)."""
        # Determine which stages to run (for resume support)
        pre_review_stages = [
            PipelineStage.INTAKE,
            PipelineStage.INGESTION,
            PipelineStage.DIAGRAM,
            PipelineStage.CONCEPT_GRAPH,
            PipelineStage.GAP_DETECTION,
        ]

        # If resuming, skip stages that were already completed
        if self._resume_from_stage:
            all_stages = STAGE_ORDER
            resume_idx = all_stages.index(self._resume_from_stage)
            # Mark prior stages as completed for progress tracking
            for i in range(resume_idx):
                self._stages_completed_count += 1
            # Filter pre_review_stages to only those at or after resume point
            pre_review_stages = [
                s for s in pre_review_stages
                if all_stages.index(s) >= resume_idx
            ]

        for stage in pre_review_stages:
            # Check cancellation before each stage
            if self.is_cancelled(self.project_id):
                return self._handle_cancellation(context)

            success = await self._run_stage(stage, context)
            if not success:
                # Save partial results before reporting failure
                self.state.context = self._build_partial_result(context)
                await self._emit_error(stage.value)
                await self._persist_state("failed", context)
                return self.state

            # Persist state after each stage completion
            await self._persist_state("in_progress", context)

        # Drafting + Review loop (max retries)
        # If resuming into the drafting/review section, we enter the loop
        should_run_drafting = (
            not self._resume_from_stage
            or STAGE_ORDER.index(self._resume_from_stage) <= STAGE_ORDER.index(PipelineStage.DRAFTING)
        )

        if should_run_drafting:
            review_pass = 0
            while review_pass <= self._MAX_REVIEW_RETRIES:
                # Check cancellation
                if self.is_cancelled(self.project_id):
                    return self._handle_cancellation(context)

                logger.info(
                    "[Orchestrator] Drafting/review iteration %d/%d",
                    review_pass + 1,
                    self._MAX_REVIEW_RETRIES + 1,
                )

                # Draft
                success = await self._run_stage(PipelineStage.DRAFTING, context)
                if not success:
                    self.state.context = self._build_partial_result(context)
                    await self._emit_error(PipelineStage.DRAFTING.value)
                    await self._persist_state("failed", context)
                    return self.state

                await self._persist_state("in_progress", context)

                # Check cancellation
                if self.is_cancelled(self.project_id):
                    return self._handle_cancellation(context)

                # Technical review
                success = await self._run_stage(PipelineStage.REVIEW_TECHNICAL, context)
                if not success:
                    self.state.context = self._build_partial_result(context)
                    await self._emit_error(PipelineStage.REVIEW_TECHNICAL.value)
                    await self._persist_state("failed", context)
                    return self.state

                await self._persist_state("in_progress", context)

                # Check technical verdict
                if context.get("technical_verdict") == "NEEDS_REVISION" and review_pass < self._MAX_REVIEW_RETRIES:
                    tech_review = context.get("technical_review", {})
                    issues = tech_review.get("issues", []) if isinstance(tech_review, dict) else []
                    feedback_lines = [f"- {i.get('description', '')}: {i.get('suggestion', '')}" for i in issues]
                    context["review_feedback"] = "Technical review issues:\n" + "\n".join(feedback_lines)
                    review_pass += 1
                    logger.info("[Orchestrator] Technical review: NEEDS_REVISION, re-drafting")
                    continue

                # Check cancellation
                if self.is_cancelled(self.project_id):
                    return self._handle_cancellation(context)

                # Editorial review
                success = await self._run_stage(PipelineStage.REVIEW_EDITORIAL, context)
                if not success:
                    self.state.context = self._build_partial_result(context)
                    await self._emit_error(PipelineStage.REVIEW_EDITORIAL.value)
                    await self._persist_state("failed", context)
                    return self.state

                await self._persist_state("in_progress", context)

                # Check editorial verdict
                if context.get("editorial_verdict") == "NEEDS_REVISION" and review_pass < self._MAX_REVIEW_RETRIES:
                    ed_review = context.get("editorial_review", {})
                    issues = ed_review.get("issues", []) if isinstance(ed_review, dict) else []
                    feedback_lines = [f"- {i.get('description', '')}: {i.get('suggestion', '')}" for i in issues]
                    context["review_feedback"] = "Editorial review issues:\n" + "\n".join(feedback_lines)
                    review_pass += 1
                    logger.info("[Orchestrator] Editorial review: NEEDS_REVISION, re-drafting")
                    continue

                # Both reviews passed (or max retries exhausted)
                break

        # Check cancellation before final formatting
        if self.is_cancelled(self.project_id):
            return self._handle_cancellation(context)

        # Final formatting
        # If resuming at FORMATTING specifically
        should_run_formatting = (
            not self._resume_from_stage
            or STAGE_ORDER.index(self._resume_from_stage) <= STAGE_ORDER.index(PipelineStage.FORMATTING)
        )

        if should_run_formatting:
            success = await self._run_stage(PipelineStage.FORMATTING, context)
            if not success:
                self.state.context = self._build_partial_result(context)
                await self._emit_error(PipelineStage.FORMATTING.value)
                await self._persist_state("failed", context)
                return self.state

        # Complete
        result = {
            "final_document": context.get("final_document", ""),
            "concept_graph": context.get("concept_graph", {}),
            "gaps": context.get("gaps", []),
            "technical_review": context.get("technical_review", {}),
            "editorial_review": context.get("editorial_review", {}),
        }
        self.state.complete(result=result)

        # Emit completion event
        await self.event_bus.emit_complete(self.project_id, result)

        # Persist final state
        await self._persist_state("complete", context)

        logger.info("[Orchestrator] Pipeline completed for project %s", self.project_id)
        return self.state

    def _handle_cancellation(self, context: dict[str, Any]) -> PipelineState:
        """Handle pipeline cancellation: save partial results and update state."""
        error_msg = "Pipeline cancelled by user"
        logger.info("[Orchestrator] %s for project %s", error_msg, self.project_id)
        self.state.fail(error_msg)
        self.state.context = self._build_partial_result(context)
        # Emit cancel event (uses error event type with cancel message)
        asyncio.ensure_future(self.event_bus.emit_error(
            project_id=self.project_id,
            message=error_msg,
            stage=self.state.current_stage.value if self.state.current_stage != PipelineStage.FAILED else "cancelled",
            progress=self.progress_percent,
        ))
        asyncio.ensure_future(self._persist_state("cancelled", context))
        return self.state

    def _build_partial_result(self, context: dict[str, Any]) -> dict[str, Any]:
        """Build a partial result dict from whatever context has been accumulated."""
        partial: dict[str, Any] = {
            "partial": True,
            "stages_completed": self.state.stages_completed,
            "progress_percent": self.progress_percent,
        }
        # Include any drafts/diagrams/graphs that were generated
        if context.get("final_document"):
            partial["final_document"] = context["final_document"]
        if context.get("draft_sections"):
            partial["draft_sections"] = context["draft_sections"]
        if context.get("concept_graph"):
            partial["concept_graph"] = context["concept_graph"]
        if context.get("diagrams"):
            partial["diagrams"] = context["diagrams"]
        if context.get("gaps"):
            partial["gaps"] = context["gaps"]
        if context.get("technical_review"):
            partial["technical_review"] = context["technical_review"]
        if context.get("editorial_review"):
            partial["editorial_review"] = context["editorial_review"]
        if context.get("content_blocks"):
            partial["content_blocks_count"] = len(context["content_blocks"])
        # Save the full context for potential retry (excluding very large fields)
        resume_ctx = {k: v for k, v in context.items() if k != "raw_content"}
        partial["_resume_context"] = resume_ctx
        return partial

    async def _run_stage(self, stage: PipelineStage, context: dict) -> bool:
        """Run a single pipeline stage with timeout protection and retry.

        Each agent gets one automatic retry with a delay if it fails on the
        first attempt. Timeout errors are not retried.

        Args:
            stage: The stage to execute.
            context: Mutable context dict (updated in place with agent output).

        Returns:
            True if successful, False if failed.
        """
        self.state.advance_to(stage)
        stage_start = datetime.now(timezone.utc)

        logger.info("[Orchestrator] Running stage: %s", stage.value)

        # Emit stage_change event
        await self.event_bus.emit_stage_change(
            project_id=self.project_id,
            stage=stage.value,
            progress=self.progress_percent,
            message=f"Running {stage.value}...",
        )

        agent = self.agents.get(stage)
        if not agent:
            self.state.fail(f"No agent registered for stage: {stage.value}")
            return False

        last_error: Optional[Exception] = None
        max_attempts = 2  # Original attempt + 1 retry

        for attempt in range(1, max_attempts + 1):
            try:
                # Wrap agent.run() in a timeout
                result = await asyncio.wait_for(
                    agent.run(context),
                    timeout=self._AGENT_TIMEOUT_S,
                )

                # Validate result
                if result is None:
                    logger.warning(
                        "[Orchestrator] Stage %s returned None. Using empty dict.",
                        stage.value,
                    )
                    result = {}

                if not isinstance(result, dict):
                    logger.warning(
                        "[Orchestrator] Stage %s returned non-dict (%s). Using empty dict.",
                        stage.value,
                        type(result).__name__,
                    )
                    result = {}

                # Warn on empty results for stages that should produce content
                if not result and stage not in (PipelineStage.DIAGRAM,):
                    logger.warning(
                        "[Orchestrator] Stage %s returned empty result. Continuing with available context.",
                        stage.value,
                    )

                # Merge agent output into context
                context.update(result)

                # Track stage completion
                stage_end = datetime.now(timezone.utc)
                duration_ms = int((stage_end - stage_start).total_seconds() * 1000)
                self.stages_log.append({
                    "stage": stage.value,
                    "started_at": stage_start.isoformat(),
                    "completed_at": stage_end.isoformat(),
                    "duration_ms": duration_ms,
                    "attempts": attempt,
                })
                self._stages_completed_count += 1

                return True

            except asyncio.TimeoutError:
                # Timeouts are not retried
                error_msg = (
                    f"Stage {stage.value} timed out after {self._AGENT_TIMEOUT_S}s"
                )
                logger.error("[Orchestrator] %s", error_msg)
                self.state.fail(error_msg)
                return False

            except Exception as exc:
                last_error = exc
                if attempt < max_attempts:
                    logger.warning(
                        "[Orchestrator] Stage %s failed on attempt %d/%d: %s. "
                        "Retrying in %ds...",
                        stage.value,
                        attempt,
                        max_attempts,
                        exc,
                        self._AGENT_RETRY_DELAY_S,
                    )
                    await asyncio.sleep(self._AGENT_RETRY_DELAY_S)
                else:
                    error_msg = (
                        f"Stage {stage.value} failed after {max_attempts} attempts: {exc}"
                    )
                    logger.exception("[Orchestrator] %s", error_msg)
                    self.state.fail(error_msg)
                    return False

        # Should not reach here, but guard just in case
        self.state.fail(f"Stage {stage.value} failed unexpectedly: {last_error}")
        return False

    # ------------------------------------------------------------------
    # STATE PERSISTENCE
    # ------------------------------------------------------------------

    async def _persist_state(self, status: str, context: dict) -> None:
        """Write intermediate pipeline state to a JSON file.

        This allows the processing page to show meaningful status even if
        the SSE connection drops.

        Args:
            status: Current pipeline status (started, in_progress, complete, failed, timeout).
            context: The current pipeline context.
        """
        try:
            # Ensure directory exists
            self._state_dir.mkdir(parents=True, exist_ok=True)

            elapsed_s = 0.0
            if self._pipeline_start:
                elapsed_s = (datetime.now(timezone.utc) - self._pipeline_start).total_seconds()

            state_data = {
                "project_id": self.project_id,
                "status": status,
                "current_stage": self.state.current_stage.value,
                "stages_completed": self.state.stages_completed,
                "stages_remaining": self.state.stages_remaining,
                "progress_percent": self.progress_percent,
                "stages_log": self.stages_log,
                "error": self.state.error,
                "elapsed_seconds": round(elapsed_s, 1),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }

            # Add summary info for completed pipelines
            if status == "complete":
                state_data["summary"] = {
                    "total_stages": self._stages_completed_count,
                    "total_duration_seconds": round(elapsed_s, 1),
                    "has_final_document": bool(context.get("final_document")),
                    "final_word_count": context.get("final_word_count", 0),
                    "diagrams_count": len(context.get("diagrams", [])),
                    "gaps_count": len(context.get("gaps", [])),
                    "technical_verdict": context.get("technical_verdict", "N/A"),
                    "editorial_verdict": context.get("editorial_verdict", "N/A"),
                    "review_flags_count": len(context.get("review_flags_summary", [])),
                }
            elif status == "failed" or status == "timeout":
                state_data["summary"] = {
                    "total_stages_completed": self._stages_completed_count,
                    "total_duration_seconds": round(elapsed_s, 1),
                    "failure_stage": self.state.current_stage.value,
                    "error": self.state.error,
                }

            async with aiofiles.open(self._state_file, mode="w", encoding="utf-8") as f:
                await f.write(json.dumps(state_data, indent=2, default=str))

            # Also persist the pipeline context for regeneration support
            await self._persist_context(context)

        except Exception as exc:
            # State persistence is best-effort — do not crash the pipeline
            logger.warning(
                "[Orchestrator] Failed to persist pipeline state: %s", exc
            )

    async def _persist_context(self, context: dict) -> None:
        """Persist the full pipeline context for regeneration.

        Saves context (excluding raw_content to save space) to a JSON file
        that can be loaded by a future regeneration run.

        Args:
            context: The current pipeline context dict.
        """
        try:
            self._state_dir.mkdir(parents=True, exist_ok=True)
            context_file = self._state_dir / "pipeline_context.json"

            # Exclude very large fields that are not needed for regeneration
            persistable = {
                k: v for k, v in context.items()
                if k not in ("raw_content",)
            }

            async with aiofiles.open(context_file, mode="w", encoding="utf-8") as f:
                await f.write(json.dumps(persistable, indent=2, default=str))

        except Exception as exc:
            logger.warning(
                "[Orchestrator] Failed to persist pipeline context: %s", exc
            )

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    async def _emit_error(self, stage: str) -> None:
        """Emit an error event with current state info."""
        await self.event_bus.emit_error(
            project_id=self.project_id,
            message=self.state.error or "Unknown error",
            stage=stage,
            progress=self.progress_percent,
        )

    async def _load_file_content(self) -> str:
        """Load the source file content as text.

        For Phase 0, reads the file directly. In production, this would
        use OCR for images, PDF parsing, etc.
        """
        try:
            async with aiofiles.open(self.file_path, mode="r", errors="replace") as f:
                content = await f.read()
            logger.info("[Orchestrator] Loaded file content: %d chars", len(content))
            return content
        except Exception as exc:
            logger.warning("[Orchestrator] Could not read file as text: %s", exc)
            return f"[File at {self.file_path} - binary content not yet processed]"

    def _detect_file_type(self) -> str:
        """Detect file type from file extension."""
        ext = Path(self.file_path).suffix.lower() if self.file_path else ""
        type_map = {
            ".txt": "text",
            ".md": "markdown",
            ".markdown": "markdown",
            ".pdf": "pdf",
            ".docx": "docx",
            ".doc": "docx",
            ".png": "image",
            ".jpg": "image",
            ".jpeg": "image",
            ".gif": "image",
            ".webp": "image",
        }
        return type_map.get(ext, "unknown")
