"""Pipeline state management."""

import enum
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


class PipelineStage(str, enum.Enum):
    """Stages of the document processing pipeline."""

    INTAKE = "intake"
    INGESTION = "ingestion"
    DIAGRAM = "diagram"
    CONCEPT_GRAPH = "concept_graph"
    GAP_DETECTION = "gap_detection"
    DRAFTING = "drafting"
    REVIEW_TECHNICAL = "review_technical"
    REVIEW_EDITORIAL = "review_editorial"
    FORMATTING = "formatting"
    COMPLETE = "complete"
    FAILED = "failed"


# Ordered stages for sequential execution (excluding terminal states)
STAGE_ORDER = [
    PipelineStage.INTAKE,
    PipelineStage.INGESTION,
    PipelineStage.DIAGRAM,
    PipelineStage.CONCEPT_GRAPH,
    PipelineStage.GAP_DETECTION,
    PipelineStage.DRAFTING,
    PipelineStage.REVIEW_TECHNICAL,
    PipelineStage.REVIEW_EDITORIAL,
    PipelineStage.FORMATTING,
]


@dataclass
class PipelineState:
    """Tracks the state of a pipeline run."""

    project_id: str
    current_stage: PipelineStage = PipelineStage.INTAKE
    stages_completed: list[str] = field(default_factory=list)
    stages_remaining: list[str] = field(default_factory=lambda: [s.value for s in STAGE_ORDER])
    error: Optional[str] = None
    result: Optional[dict[str, Any]] = None
    context: dict[str, Any] = field(default_factory=dict)
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    review_iteration: int = 0
    max_review_iterations: int = 2

    def advance_to(self, stage: PipelineStage) -> None:
        """Move the pipeline to the next stage."""
        if self.current_stage != PipelineStage.FAILED:
            self.stages_completed.append(self.current_stage.value)
            if self.current_stage.value in self.stages_remaining:
                self.stages_remaining.remove(self.current_stage.value)
        self.current_stage = stage
        self.updated_at = datetime.now(timezone.utc)

    def fail(self, error_message: str) -> None:
        """Mark the pipeline as failed."""
        self.current_stage = PipelineStage.FAILED
        self.error = error_message
        self.updated_at = datetime.now(timezone.utc)

    def complete(self, result: dict) -> None:
        """Mark the pipeline as complete."""
        self.stages_completed.append(self.current_stage.value)
        self.stages_remaining = []
        self.current_stage = PipelineStage.COMPLETE
        self.result = result
        self.updated_at = datetime.now(timezone.utc)
