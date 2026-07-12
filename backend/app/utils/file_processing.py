"""File processing utilities for upload validation and type detection."""

import os
from typing import Optional

# Allowed file extensions with their MIME types
ALLOWED_FILE_TYPES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}

ALLOWED_EXTENSIONS: set[str] = set(ALLOWED_FILE_TYPES.keys())


def get_file_extension(filename: str) -> str:
    """Extract the file extension from a filename (lowercase, includes dot).

    Args:
        filename: The original filename.

    Returns:
        The extension in lowercase (e.g., ".pdf"), or empty string if none.
    """
    if "." not in filename:
        return ""
    return "." + filename.rsplit(".", 1)[-1].lower()


def validate_file_type(filename: str) -> bool:
    """Check if a filename has an allowed extension.

    Args:
        filename: The original filename.

    Returns:
        True if the extension is in the allowed set, False otherwise.
    """
    ext = get_file_extension(filename)
    return ext in ALLOWED_EXTENSIONS


def detect_file_type(filename: str) -> Optional[str]:
    """Detect the MIME type for a given filename based on extension.

    Args:
        filename: The original filename.

    Returns:
        The MIME type string, or None if the extension is not recognized.
    """
    ext = get_file_extension(filename)
    return ALLOWED_FILE_TYPES.get(ext)


def get_storage_path(project_id: str, filename: str) -> str:
    """Build the storage path for a file within a project.

    Args:
        project_id: The UUID string of the project.
        filename: The original filename.

    Returns:
        A relative path: "{project_id}/{filename}"
    """
    # Sanitize filename to prevent path traversal
    safe_filename = os.path.basename(filename)
    return f"{project_id}/{safe_filename}"
