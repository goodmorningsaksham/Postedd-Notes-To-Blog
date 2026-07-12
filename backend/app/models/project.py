"""Project database model."""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import String, Text, DateTime
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.models.database import Base


class Project(Base):
    """Represents a document processing project."""

    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(
        String(36),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="created", nullable=False)
    source_file_path: Mapped[str] = mapped_column(Text, nullable=False)
    writing_brief: Mapped[str] = mapped_column(JSON, default="{}")

    # Source type: "upload" (default file upload) or "onenote" (OneNote import)
    source_type: Mapped[str] = mapped_column(
        String(50), default="upload", nullable=False
    )
    # External source identifier (e.g., OneNote page_id when source_type is "onenote")
    source_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # Additional metadata for the source (e.g., notebook name, section, page title)
    onenote_metadata: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
