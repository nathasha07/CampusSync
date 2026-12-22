"""Secure file upload validation and storage helpers."""

from io import BytesIO
import os
import uuid
import zipfile

from flask import current_app
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.utils.errors import APIError

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
ATTACHMENT_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".pdf"}
MAX_IMAGE_BYTES = 3 * 1024 * 1024  # 3 MB
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_ACADEMIC_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_OOXML_ENTRIES = 500
MAX_OOXML_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB zip-bomb ceiling
MAX_OOXML_COMPRESSION_RATIO = 100

ACADEMIC_MIME_MAP = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".txt": "text/plain; charset=utf-8",
}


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


def _validate_ooxml_zip(data: bytes, required_entry: str) -> None:
    """Validate DOCX/PPTX ZIP container structure and guard against unsafe archives."""
    if not data.startswith(b"PK\x03\x04"):
        raise APIError(
            "File contents do not match a valid Office Open XML document.",
            status_code=400,
            code="INVALID_FILE_CONTENT",
        )
    try:
        with zipfile.ZipFile(BytesIO(data), "r") as zf:
            infos = zf.infolist()
            if not infos or len(infos) > MAX_OOXML_ENTRIES:
                raise APIError(
                    "Uploaded document archive contains an unsafe number of entries.",
                    status_code=400,
                    code="UNSAFE_ARCHIVE",
                )

            total_uncompressed = 0
            names = set()
            for info in infos:
                name = info.filename.replace("\\", "/")
                if name.startswith("/") or ".." in name.split("/"):
                    raise APIError(
                        "Uploaded document archive contains unsafe file paths.",
                        status_code=400,
                        code="UNSAFE_ARCHIVE",
                    )
                if info.flag_bits & 0x1:
                    raise APIError(
                        "Encrypted Office documents are not supported.",
                        status_code=400,
                        code="ENCRYPTED_ARCHIVE",
                    )
                if info.file_size > MAX_OOXML_UNCOMPRESSED_BYTES:
                    raise APIError(
                        "Uploaded document exceeds the safe uncompressed size limit.",
                        status_code=400,
                        code="UNSAFE_ARCHIVE",
                    )
                total_uncompressed += info.file_size
                if total_uncompressed > MAX_OOXML_UNCOMPRESSED_BYTES:
                    raise APIError(
                        "Uploaded document exceeds the safe uncompressed size limit.",
                        status_code=400,
                        code="UNSAFE_ARCHIVE",
                    )
                if info.file_size > 100 * 1024 and info.compress_size > 0:
                    if (info.file_size / info.compress_size) > MAX_OOXML_COMPRESSION_RATIO:
                        raise APIError(
                            "Uploaded document failed compression safety checks.",
                            status_code=400,
                            code="UNSAFE_ARCHIVE",
                        )
                names.add(name)

            if "[Content_Types].xml" not in names or required_entry not in names:
                raise APIError(
                    "File contents do not match the declared DOCX or PPTX structure.",
                    status_code=400,
                    code="INVALID_FILE_CONTENT",
                )
    except zipfile.BadZipFile as exc:
        raise APIError(
            "Uploaded Office file is corrupted or invalid.",
            status_code=400,
            code="INVALID_FILE_CONTENT",
        ) from exc


def save_uploaded_academic_file(
    file_storage: FileStorage, subfolder: str
) -> dict[str, object]:
    """Validate and save an academic resource (PDF, JPG, JPEG, PNG, DOCX, PPTX, TXT, max 10 MB)."""
    original = secure_filename(file_storage.filename or "")
    _, ext = os.path.splitext(original.lower())
    if ext not in ACADEMIC_MIME_MAP:
        raise APIError(
            "Supported formats: PDF, JPG, JPEG, PNG, DOCX, PPTX, and TXT.",
            status_code=400,
            code="INVALID_FILE_TYPE",
        )

    data = file_storage.read()
    if len(data) == 0:
        raise APIError("Uploaded file is empty.", status_code=400, code="EMPTY_FILE")
    if len(data) > MAX_ACADEMIC_BYTES:
        raise APIError(
            "File size exceeds the 10 MB limit.",
            status_code=413,
            code="FILE_TOO_LARGE",
        )

    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise APIError(
                "File contents do not match a valid PDF document.",
                status_code=400,
                code="INVALID_FILE_CONTENT",
            )
    elif ext in (".jpg", ".jpeg", ".png"):
        if not _matches_image_magic_bytes(data[:16], ext):
            raise APIError(
                "File contents do not match the declared image format.",
                status_code=400,
                code="INVALID_FILE_CONTENT",
            )
    elif ext == ".docx":
        _validate_ooxml_zip(data, "word/document.xml")
    elif ext == ".pptx":
        _validate_ooxml_zip(data, "ppt/presentation.xml")
    elif ext == ".txt":
        if b"\x00" in data:
            raise APIError(
                "Text file contains invalid binary content.",
                status_code=400,
                code="INVALID_FILE_CONTENT",
            )
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise APIError(
                "Text file must be valid UTF-8 plain text.",
                status_code=400,
                code="INVALID_FILE_CONTENT",
            ) from exc

    target_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(target_dir, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{ext}"
    full_path = os.path.join(target_dir, stored_name)
    with open(full_path, "wb") as f:
        f.write(data)

    return {
        "file_filename": stored_name,
        "original_filename": original[:255],
        "file_extension": ext,
        "file_size_bytes": len(data),
        "mime_type": ACADEMIC_MIME_MAP[ext],
    }


def delete_uploaded_file(subfolder: str, filename: str | None) -> None:
    """Remove a previously stored file if present."""
    if not filename:
        return
    safe_name = os.path.basename(filename)
    full_path = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder, safe_name)
    if os.path.isfile(full_path):
        os.remove(full_path)
