"""Secure file upload validation and storage helpers."""

import os
import uuid

from flask import current_app
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.utils.errors import APIError

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
ATTACHMENT_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".pdf"}
MAX_IMAGE_BYTES = 3 * 1024 * 1024  # 3 MB
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024  # 5 MB


def _matches_image_magic_bytes(header: bytes, ext: str) -> bool:
    if ext == ".png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in (".jpg", ".jpeg"):
        return header.startswith(b"\xff\xd8\xff")
    if ext == ".webp":
        return header.startswith(b"RIFF") and header[8:12] == b"WEBP"
    return False


def _matches_attachment_magic_bytes(header: bytes, ext: str) -> bool:
    if ext == ".pdf":
        return header.startswith(b"%PDF-")
    return _matches_image_magic_bytes(header, ext)


def save_uploaded_image(file_storage: FileStorage, subfolder: str) -> str:
    """Validate an image upload (extension, size, magic bytes) and save with a UUID name."""
    original = secure_filename(file_storage.filename or "")
    _, ext = os.path.splitext(original.lower())
    if ext not in IMAGE_EXTENSIONS:
        raise APIError(
            "Only PNG, JPG, JPEG, and WEBP images are supported.",
            status_code=400,
            code="INVALID_IMAGE_TYPE",
        )

    data = file_storage.read()
    if len(data) == 0:
        raise APIError("Uploaded image is empty.", status_code=400, code="EMPTY_FILE")
    if len(data) > MAX_IMAGE_BYTES:
        raise APIError(
            "Image size exceeds the 3 MB limit.",
            status_code=413,
            code="FILE_TOO_LARGE",
        )

    if not _matches_image_magic_bytes(data[:16], ext):
        raise APIError(
            "File contents do not match a valid image format.",
            status_code=400,
            code="INVALID_IMAGE_CONTENT",
        )

    target_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(target_dir, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{ext}"
    full_path = os.path.join(target_dir, stored_name)
    with open(full_path, "wb") as f:
        f.write(data)

    return stored_name


def save_uploaded_attachment(file_storage: FileStorage, subfolder: str) -> str:
    """Validate a PDF or image attachment and store under UPLOAD_FOLDER/subfolder."""
    original = secure_filename(file_storage.filename or "")
    _, ext = os.path.splitext(original.lower())
    if ext not in ATTACHMENT_EXTENSIONS:
        raise APIError(
            "Only PDF, PNG, JPG, JPEG, and WEBP attachments are supported.",
            status_code=400,
            code="INVALID_FILE_TYPE",
        )

    data = file_storage.read()
    if len(data) == 0:
        raise APIError("Uploaded file is empty.", status_code=400, code="EMPTY_FILE")
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise APIError(
            "Attachment size exceeds the 5 MB limit.",
            status_code=413,
            code="FILE_TOO_LARGE",
        )

    if not _matches_attachment_magic_bytes(data[:16], ext):
        raise APIError(
            "File contents do not match the declared PDF or image format.",
            status_code=400,
            code="INVALID_FILE_CONTENT",
        )

    target_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(target_dir, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{ext}"
    full_path = os.path.join(target_dir, stored_name)
    with open(full_path, "wb") as f:
        f.write(data)

    return stored_name


def save_uploaded_pdf(file_storage: FileStorage, subfolder: str) -> tuple[str, str]:
    """Validate a PDF-only upload (extension, 5 MB limit, %PDF- magic bytes) and store it."""
    original = secure_filename(file_storage.filename or "") or "request-letter.pdf"
    _, ext = os.path.splitext(original.lower())
    if ext != ".pdf":
        raise APIError(
            "Only PDF documents are supported for formal request letters.",
            status_code=400,
            code="INVALID_FILE_TYPE",
        )

    data = file_storage.read()
    if len(data) == 0:
        raise APIError("Uploaded PDF file is empty.", status_code=400, code="EMPTY_FILE")
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise APIError(
            "PDF size exceeds the 5 MB limit.",
            status_code=413,
            code="FILE_TOO_LARGE",
        )

    if not _matches_attachment_magic_bytes(data[:16], ".pdf"):
        raise APIError(
            "File contents do not match a valid PDF document.",
            status_code=400,
            code="INVALID_FILE_CONTENT",
        )

    target_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(target_dir, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}.pdf"
    full_path = os.path.join(target_dir, stored_name)
    with open(full_path, "wb") as f:
        f.write(data)

    return stored_name, original


def delete_uploaded_file(subfolder: str, filename: str | None) -> None:
    """Remove a previously stored file if present."""
    if not filename:
        return
    safe_name = os.path.basename(filename)
    full_path = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder, safe_name)
    if os.path.isfile(full_path):
        os.remove(full_path)
