"""Pydantic models for OneNote API responses and internal data structures."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class ContentBlockType(str, Enum):
    """Types of content blocks extracted from a OneNote page."""

    TEXT = "text"
    HEADING = "heading"
    CODE = "code"
    IMAGE = "image"
    TABLE = "table"
    INK_DRAWING = "ink_drawing"
    LIST = "list"
    QUOTE = "quote"


class NotebookInfo(BaseModel):
    """Simplified notebook information."""

    id: str
    name: str
    created_date: Optional[datetime] = None
    section_count: int = 0


class SectionInfo(BaseModel):
    """Simplified section information."""

    id: str
    name: str
    page_count: int = 0
    notebook_id: str


class PageInfo(BaseModel):
    """Simplified page information."""

    id: str
    title: str
    created_date: Optional[datetime] = None
    last_modified: Optional[datetime] = None
    preview_text: Optional[str] = None


class ContentBlock(BaseModel):
    """A single typed content block extracted from a OneNote page."""

    index: int
    type: ContentBlockType
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ImageReference(BaseModel):
    """Reference to an embedded image in a OneNote page."""

    src: str = Field(description="Graph API URL for the image resource")
    alt: str = ""
    data_id: Optional[str] = None
    local_path: Optional[str] = None


class InkReference(BaseModel):
    """Reference to an ink drawing element in a OneNote page."""

    src: str = Field(description="Graph API URL for the ink image")
    data_id: Optional[str] = None
    local_path: Optional[str] = None


class OneNotePageContent(BaseModel):
    """Full parsed content of a OneNote page."""

    page_id: str
    title: str
    content_blocks: list[ContentBlock] = Field(default_factory=list)
    images: list[ImageReference] = Field(default_factory=list)
    ink_drawings: list[InkReference] = Field(default_factory=list)
    raw_html: str = Field(default="", description="Original HTML from Graph API")


class ImportPageRequest(BaseModel):
    """Request body for importing a OneNote page."""

    user_id: str = Field(default="anonymous", description="Local user identifier")
    project_name: Optional[str] = Field(
        default=None,
        description="Optional project name override (defaults to page title)",
    )


class ImportPageResponse(BaseModel):
    """Response from importing a OneNote page."""

    project_id: str
    page_id: str
    title: str
    block_count: int
    image_count: int
    source_type: str = "onenote"
