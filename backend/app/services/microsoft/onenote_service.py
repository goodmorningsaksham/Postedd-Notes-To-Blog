"""High-level service for fetching and processing OneNote content."""

import logging
from pathlib import Path
from typing import Optional

import httpx

from app.schemas.onenote import (
    ContentBlock,
    ImageReference,
    InkReference,
    NotebookInfo,
    OneNotePageContent,
    PageInfo,
    SectionInfo,
)
from app.services.microsoft.graph_client import GraphClient
from app.services.microsoft.html_parser import OneNoteHTMLParser

logger = logging.getLogger(__name__)


class OneNoteService:
    """High-level service for fetching and processing OneNote content.

    Wraps the low-level GraphClient with parsing and content extraction logic
    to produce structured content blocks suitable for the ingestion pipeline.
    """

    __test__ = False  # Prevent pytest from collecting as test class

    def __init__(self, graph_client: GraphClient):
        self.graph = graph_client
        self._parser = OneNoteHTMLParser()

    async def list_notebooks(self) -> list[NotebookInfo]:
        """List all notebooks accessible to the authenticated user.

        Returns:
            Simplified notebook list with id, name, created_date, section_count.
        """
        raw_notebooks = await self.graph.list_notebooks()

        notebooks: list[NotebookInfo] = []
        for nb in raw_notebooks:
            section_count = 0
            # OneNote API sometimes includes sectionsUrl but not inline count
            sections = nb.get("sections", [])
            if sections:
                section_count = len(sections)
            elif nb.get("sectionsUrl"):
                # sectionsUrl exists but sections not inlined; leave count as 0
                # (caller can use list_sections to get actual count)
                pass

            notebooks.append(NotebookInfo(
                id=nb["id"],
                name=nb.get("displayName", "Untitled Notebook"),
                created_date=nb.get("createdDateTime"),
                section_count=section_count,
            ))

        logger.info("[OneNote] Listed %d notebooks", len(notebooks))
        return notebooks

    async def list_sections(self, notebook_id: str) -> list[SectionInfo]:
        """List all sections in a notebook.

        Args:
            notebook_id: The Graph API ID of the notebook.

        Returns:
            List of SectionInfo with id, name, page_count, notebook_id.
        """
        raw_sections = await self.graph.list_sections(notebook_id)

        sections: list[SectionInfo] = []
        for sec in raw_sections:
            page_count = 0
            pages = sec.get("pages", [])
            if pages:
                page_count = len(pages)

            sections.append(SectionInfo(
                id=sec["id"],
                name=sec.get("displayName", "Untitled Section"),
                page_count=page_count,
                notebook_id=notebook_id,
            ))

        logger.info(
            "[OneNote] Listed %d sections for notebook %s", len(sections), notebook_id
        )
        return sections

    async def list_pages(self, section_id: str) -> list[PageInfo]:
        """List all pages in a section.

        Args:
            section_id: The Graph API ID of the section.

        Returns:
            List of PageInfo with id, title, created_date, last_modified, preview_text.
        """
        raw_pages = await self.graph.list_pages(section_id)

        pages: list[PageInfo] = []
        for pg in raw_pages:
            pages.append(PageInfo(
                id=pg["id"],
                title=pg.get("title", "Untitled Page"),
                created_date=pg.get("createdDateTime"),
                last_modified=pg.get("lastModifiedDateTime"),
                preview_text=pg.get("contentUrl", None),
            ))

        # Try to get preview text for pages (best-effort)
        for page in pages:
            try:
                preview = await self.graph.get_page_preview(page.id)
                page.preview_text = preview.get("previewText", "")
            except Exception:
                # Preview is non-critical, skip on error
                pass

        logger.info(
            "[OneNote] Listed %d pages for section %s", len(pages), section_id
        )
        return pages

    async def fetch_page_content(self, page_id: str) -> OneNotePageContent:
        """Fetch and parse the full content of a OneNote page.

        Retrieves the HTML content from Graph API and parses it into
        structured content blocks (text, heading, code, image, table, ink).

        Args:
            page_id: The Graph API ID of the page.

        Returns:
            OneNotePageContent with parsed blocks, image refs, and ink refs.
        """
        logger.info("[OneNote] Fetching page content for page_id=%s", page_id)

        # Fetch raw HTML
        html_content = await self.graph.get_page_content(page_id)

        # Parse into content blocks
        content_blocks = self._parser.parse(html_content)

        # Extract image and ink references
        images = self._parser.extract_images(html_content)
        ink_drawings = self._parser.extract_ink_elements(html_content)

        # Determine page title from the HTML (first heading) or use default
        title = "Untitled Page"
        for block in content_blocks:
            if block.type == "heading":
                title = block.content
                break

        page_content = OneNotePageContent(
            page_id=page_id,
            title=title,
            content_blocks=content_blocks,
            images=images,
            ink_drawings=ink_drawings,
            raw_html=html_content,
        )

        logger.info(
            "[OneNote] Parsed page %s: %d blocks, %d images, %d ink drawings",
            page_id,
            len(content_blocks),
            len(images),
            len(ink_drawings),
        )
        return page_content

    async def download_page_images(
        self,
        page_content: OneNotePageContent,
        storage_path: str,
    ) -> list[str]:
        """Download embedded images from Graph API to local storage.

        Images in OneNote pages are referenced via Graph API URLs that require
        authentication. This method downloads them to local storage for offline
        access and pipeline processing.

        Args:
            page_content: The parsed page content containing image references.
            storage_path: Base directory to save images into.

        Returns:
            List of local file paths where images were saved.
        """
        storage_dir = Path(storage_path)
        storage_dir.mkdir(parents=True, exist_ok=True)

        local_paths: list[str] = []
        all_refs = list(page_content.images) + [
            ImageReference(src=ink.src, data_id=ink.data_id)
            for ink in page_content.ink_drawings
        ]

        for i, img_ref in enumerate(all_refs):
            try:
                local_path = await self._download_single_image(
                    img_ref.src, storage_dir, i
                )
                if local_path:
                    img_ref.local_path = local_path
                    local_paths.append(local_path)
            except Exception:
                logger.exception(
                    "[OneNote] Failed to download image %d from %s",
                    i,
                    img_ref.src[:100],
                )

        logger.info(
            "[OneNote] Downloaded %d/%d images to %s",
            len(local_paths),
            len(all_refs),
            storage_path,
        )
        return local_paths

    async def _download_single_image(
        self,
        src_url: str,
        storage_dir: Path,
        index: int,
    ) -> Optional[str]:
        """Download a single image from a Graph API URL.

        Args:
            src_url: The Graph API URL for the image resource.
            storage_dir: Directory to save the image into.
            index: Numeric index for filename uniqueness.

        Returns:
            Local file path if successful, None otherwise.
        """
        if not src_url:
            return None

        # Determine file extension from URL or default to png
        ext = "png"
        if ".jpg" in src_url.lower() or ".jpeg" in src_url.lower():
            ext = "jpg"
        elif ".gif" in src_url.lower():
            ext = "gif"
        elif ".svg" in src_url.lower():
            ext = "svg"

        filename = f"image_{index:03d}.{ext}"
        file_path = storage_dir / filename

        # Use the Graph client's authenticated HTTP client to download
        # The image URLs are full Graph API URLs requiring the Bearer token
        async with httpx.AsyncClient(
            headers={"Authorization": f"Bearer {self.graph.access_token}"},
            timeout=30.0,
            follow_redirects=True,
        ) as client:
            response = await client.get(src_url)

        if response.status_code == 200:
            file_path.write_bytes(response.content)
            logger.debug("[OneNote] Downloaded image: %s", filename)
            return str(file_path)
        else:
            logger.warning(
                "[OneNote] Image download failed (%d): %s",
                response.status_code,
                src_url[:100],
            )
            return None
