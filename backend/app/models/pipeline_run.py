"""PipelineRun database model."""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.models.database import Base


class PipelineRun(Base):
    """Represents a single execution of the processing pipeline."""

    __tablename__ = "pipeline_runs"

    id: Mapped[uuid.UUID] = mapped_column(
        String(36),
        primary_key=True,
        default=uuid.uuid4,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        String(36),
        ForeignKey("projects.id"),
        nullable=False,
    )
    parent_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        String(36),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(50),
        default="pending",
        nullable=False,
    )
    current_stage: Mapped[str] = mapped_column(
        String(50),
        default="intake",
        nullable=False,
    )
    progress_percent: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    stages_log: Mapped[Optional[list]] = mapped_column(JSON, default=list, nullable=True)
    result: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    final_document: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    review_flags: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
