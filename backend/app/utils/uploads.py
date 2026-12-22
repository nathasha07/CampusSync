"""Secure file upload validation and storage helpers."""

from io import BytesIO
import os
import re
import uuid
import xml.etree.ElementTree as ET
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
MAX_SVG_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_OOXML_ENTRIES = 500
MAX_OOXML_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB zip-bomb ceiling
MAX_OOXML_COMPRESSION_RATIO = 100

SAFE_SVG_TAGS = {
    "svg",
    "g",
    "rect",
    "circle",
    "ellipse",
    "line",
    "polyline",
    "polygon",
    "path",
    "text",
    "tspan",
    "title",
    "desc",
}
MAPPABLE_SVG_TAGS = {"g", "rect", "circle", "ellipse", "polygon", "polyline", "path"}
SAFE_SVG_ATTRS = {
    "xmlns",
    "viewbox",
    "width",
    "height",
    "x",
    "y",
    "x1",
    "y1",
    "x2",
    "y2",
    "cx",
    "cy",
    "r",
    "rx",
    "ry",
    "d",
    "points",
    "fill",
    "fill-opacity",
    "fill-rule",
    "clip-rule",
    "stroke",
    "stroke-width",
    "stroke-opacity",
    "stroke-dasharray",
    "stroke-linecap",
    "stroke-linejoin",
    "opacity",
    "transform",
    "id",
    "class",
    "style",
    "font-size",
    "font-family",
    "font-weight",
    "text-anchor",
    "dominant-baseline",
    "dx",
    "dy",
    "letter-spacing",
    "role",
    "aria-label",
    "preserveaspectratio",
    "vector-effect",
    "data-room-id",
    "data-building-id",
    "version",
}
UNSAFE_SVG_DECL_RE = re.compile(
    r"<!\s*(DOCTYPE|ENTITY|ELEMENT|ATTLIST)|<\?\s*xml-stylesheet",
    re.IGNORECASE,
)
UNSAFE_SVG_VALUE_RE = re.compile(
    r"(javascript\s*:|vbscript\s*:|data\s*:|expression\s*\(|@import|url\s*\(|behavior\s*:|-moz-binding)",
    re.IGNORECASE,
)
SVG_NAMESPACE = "http://www.w3.org/2000/svg"
ALLOWED_SVG_NAMESPACES = {"", SVG_NAMESPACE}
SAFE_SVG_STYLE_PROPS = {
    "fill",
    "fill-opacity",
    "fill-rule",
    "clip-rule",
    "stroke",
    "stroke-width",
    "stroke-opacity",
    "stroke-dasharray",
    "stroke-dashoffset",
    "stroke-linecap",
    "stroke-linejoin",
    "stroke-miterlimit",
    "opacity",
    "font-size",
    "font-family",
    "font-weight",
    "font-style",
    "text-anchor",
    "dominant-baseline",
    "letter-spacing",
    "vector-effect",
    "cursor",
    "display",
    "visibility",
    "paint-order",
}
SAFE_CSS_FUNCTIONS = {"rgb", "rgba", "hsl", "hsla"}
ASCII_WS_CTRL_RE = re.compile(r"[\x00-\x20\x7f]+")
DISALLOWED_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
CSS_FUNC_RE = re.compile(r"([a-zA-Z_-]+)\s*\(")
VALID_SVG_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.:-]{0,79}$")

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


def _split_xml_name(tag_or_attr: str) -> tuple[str, str]:
    if tag_or_attr.startswith("{") and "}" in tag_or_attr:
        ns, local = tag_or_attr[1:].split("}", 1)
        return ns, local
    return "", tag_or_attr


def _xml_local_name(tag_or_attr: str) -> str:
    _, local = _split_xml_name(tag_or_attr)
    return local


def _normalize_svg_attr_value(raw_val: str) -> str:
    """Strip ASCII control chars and all whitespace to defeat protocol/CSS obfuscation."""
    no_ascii_ws = ASCII_WS_CTRL_RE.sub("", raw_val)
    return re.sub(r"\s+", "", no_ascii_ws)


def _validate_svg_style_attr(raw_style: str) -> None:
    """Restrict SVG inline style attributes to safe visual properties and non-obfuscated values."""
    if "\\" in raw_style or "/*" in raw_style or "*/" in raw_style:
        raise APIError(
            "CSS escapes and comments are not allowed in SVG style attributes.",
            status_code=400,
            code="UNSAFE_SVG_VALUE",
        )
    if any(ch in raw_style for ch in ("@", "{", "}", "<", ">")):
        raise APIError(
            "Disallowed CSS syntax detected in SVG style attribute.",
            status_code=400,
            code="UNSAFE_SVG_VALUE",
        )
    for decl in raw_style.split(";"):
        stripped = decl.strip()
        if not stripped:
            continue
        if ":" not in stripped:
            raise APIError(
                "Malformed CSS declaration in SVG style attribute.",
                status_code=400,
                code="UNSAFE_SVG_VALUE",
            )
        prop, val = stripped.split(":", 1)
        prop_name = prop.strip().lower()
        prop_val = val.strip()
        if prop_name not in SAFE_SVG_STYLE_PROPS:
            raise APIError(
                f"Disallowed CSS property '{prop_name}' in SVG style attribute.",
                status_code=400,
                code="UNSAFE_SVG_VALUE",
            )
        norm_val = _normalize_svg_attr_value(prop_val)
        if UNSAFE_SVG_VALUE_RE.search(prop_val) or UNSAFE_SVG_VALUE_RE.search(norm_val):
            raise APIError(
                f"Unsafe value detected in SVG style property '{prop_name}'.",
                status_code=400,
                code="UNSAFE_SVG_VALUE",
            )
        for fn_match in CSS_FUNC_RE.finditer(prop_val):
            if fn_match.group(1).lower() not in SAFE_CSS_FUNCTIONS:
                raise APIError(
                    f"Disallowed CSS function '{fn_match.group(1)}()' in SVG style attribute.",
                    status_code=400,
                    code="UNSAFE_SVG_VALUE",
                )
        for fn_match in CSS_FUNC_RE.finditer(norm_val):
            if fn_match.group(1).lower() not in SAFE_CSS_FUNCTIONS:
                raise APIError(
                    f"Disallowed CSS function '{fn_match.group(1)}()' in SVG style attribute.",
                    status_code=400,
                    code="UNSAFE_SVG_VALUE",
                )


def sanitize_svg_bytes(raw_bytes: bytes) -> bytes:
    """Strictly validate and sanitize an SVG document against XSS, XXE, and external refs."""
    if len(raw_bytes) == 0:
        raise APIError("Uploaded SVG file is empty.", status_code=400, code="EMPTY_FILE")
    if len(raw_bytes) > MAX_SVG_BYTES:
        raise APIError(
            "SVG file exceeds the 2 MB size limit.",
            status_code=413,
            code="FILE_TOO_LARGE",
        )
    if b"\x00" in raw_bytes:
        raise APIError(
            "SVG file contains invalid binary content.",
            status_code=400,
            code="INVALID_SVG_CONTENT",
        )

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise APIError(
            "SVG file must be valid UTF-8 XML.",
            status_code=400,
            code="INVALID_SVG_CONTENT",
        ) from exc

    if UNSAFE_SVG_DECL_RE.search(text):
        raise APIError(
            "SVG DOCTYPE, ENTITY, DTD, and stylesheet declarations are not allowed.",
            status_code=400,
            code="UNSAFE_SVG",
        )

    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise APIError(
            "Uploaded file is not well-formed SVG XML.",
            status_code=400,
            code="INVALID_SVG_CONTENT",
        ) from exc

    root_ns, root_local = _split_xml_name(root.tag)
    if root_ns not in ALLOWED_SVG_NAMESPACES:
        raise APIError(
            f"Disallowed XML namespace '{root_ns}' in SVG.",
            status_code=400,
            code="UNSAFE_SVG_NAMESPACE",
        )
    if root_local.lower() != "svg":
        raise APIError(
            "Root XML element must be <svg>.",
            status_code=400,
            code="INVALID_SVG_CONTENT",
        )

    seen_ids: set[str] = set()
    for elem in root.iter():
        elem_ns, elem_local = _split_xml_name(elem.tag)
        if elem_ns not in ALLOWED_SVG_NAMESPACES:
            raise APIError(
                f"Disallowed XML namespace '{elem_ns}' in SVG.",
                status_code=400,
                code="UNSAFE_SVG_NAMESPACE",
            )
        tag_name = elem_local.lower()
        if tag_name not in SAFE_SVG_TAGS:
            raise APIError(
                f"Disallowed SVG element '<{tag_name}>' detected.",
                status_code=400,
                code="UNSAFE_SVG_ELEMENT",
            )

        clean_attrs: dict[str, str] = {}
        seen_attr_locals: set[str] = set()
        for attr_key, attr_val in elem.attrib.items():
            attr_ns, raw_attr_local = _split_xml_name(attr_key)
            attr_local = raw_attr_local.lower()
            if attr_ns:
                raise APIError(
                    f"Namespaced attribute '{raw_attr_local}' is not allowed in SVG files.",
                    status_code=400,
                    code="UNSAFE_SVG_ATTRIBUTE",
                )
            if attr_local.startswith("on"):
                raise APIError(
                    f"Event handler attribute '{attr_local}' is not allowed in SVG files.",
                    status_code=400,
                    code="UNSAFE_SVG_ATTRIBUTE",
                )
            if attr_local in ("href", "src", "action", "formaction"):
                raise APIError(
                    f"Reference attribute '{attr_local}' is not allowed in SVG files.",
                    status_code=400,
                    code="UNSAFE_SVG_ATTRIBUTE",
                )
            if attr_local not in SAFE_SVG_ATTRS:
                raise APIError(
                    f"Disallowed SVG attribute '{attr_local}' detected.",
                    status_code=400,
                    code="UNSAFE_SVG_ATTRIBUTE",
                )
            if attr_local in seen_attr_locals:
                raise APIError(
                    f"Duplicate SVG attribute '{attr_local}' detected.",
                    status_code=400,
                    code="UNSAFE_SVG_ATTRIBUTE",
                )
            seen_attr_locals.add(attr_local)

            raw_val = attr_val or ""
            if DISALLOWED_CTRL_RE.search(raw_val):
                raise APIError(
                    f"Control characters are not allowed in attribute '{attr_local}'.",
                    status_code=400,
                    code="UNSAFE_SVG_VALUE",
                )
            norm_val = _normalize_svg_attr_value(raw_val)
            if UNSAFE_SVG_VALUE_RE.search(raw_val) or UNSAFE_SVG_VALUE_RE.search(norm_val):
                raise APIError(
                    f"Unsafe URL or style value detected in attribute '{attr_local}'.",
                    status_code=400,
                    code="UNSAFE_SVG_VALUE",
                )
            if attr_local == "style":
                _validate_svg_style_attr(raw_val)
            if attr_local == "id":
                elem_id = raw_val.strip()
                if not VALID_SVG_ID_RE.match(elem_id):
                    raise APIError(
                        f"Invalid SVG element id '{elem_id}'.",
                        status_code=400,
                        code="INVALID_SVG_ID",
                    )
                if elem_id in seen_ids:
                    raise APIError(
                        f"Duplicate SVG element id '{elem_id}' found in SVG.",
                        status_code=400,
                        code="DUPLICATE_SVG_ID",
                    )
                seen_ids.add(elem_id)
                clean_attrs["id"] = elem_id
            else:
                clean_attrs[attr_key] = attr_val

        elem.attrib.clear()
        elem.attrib.update(clean_attrs)

    ET.register_namespace("", SVG_NAMESPACE)
    return ET.tostring(root, encoding="utf-8", xml_declaration=False)


def save_sanitized_svg(
    file_storage: FileStorage,
    subfolder: str,
    fixed_filename: str | None = None,
) -> str:
    """Validate, sanitize, and store an uploaded SVG file (UUID name unless fixed_filename set)."""
    original = secure_filename(file_storage.filename or "")
    _, ext = os.path.splitext(original.lower())
    if ext != ".svg":
        raise APIError(
            "Only SVG (.svg) files are supported.",
            status_code=400,
            code="INVALID_FILE_TYPE",
        )

    sanitized = sanitize_svg_bytes(file_storage.read())
    target_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(target_dir, exist_ok=True)

    stored_name = os.path.basename(fixed_filename) if fixed_filename else f"{uuid.uuid4().hex}.svg"
    if not stored_name.lower().endswith(".svg"):
        stored_name = f"{stored_name}.svg"
    full_path = os.path.join(target_dir, stored_name)
    with open(full_path, "wb") as f:
        f.write(sanitized)

    return stored_name


def extract_svg_element_ids(file_path: str) -> list[dict[str, str]]:
    """Safely extract unique mappable element IDs from a stored SVG file."""
    if not os.path.isfile(file_path):
        raise APIError("SVG file not found.", status_code=404, code="NOT_FOUND")
    with open(file_path, "rb") as f:
        raw = f.read()
    clean = sanitize_svg_bytes(raw)
    root = ET.fromstring(clean)

    results: list[dict[str, str]] = []
    for elem in root.iter():
        tag_name = _xml_local_name(elem.tag).lower()
        elem_id = elem.attrib.get("id")
        if elem_id and tag_name in MAPPABLE_SVG_TAGS:
            results.append({"id": elem_id, "tag": tag_name})
    results.sort(key=lambda item: item["id"].lower())
    return results


def delete_uploaded_file(subfolder: str, filename: str | None) -> None:
    """Remove a previously stored file if present."""
    if not filename:
        return
    safe_name = os.path.basename(filename)
    full_path = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder, safe_name)
    if os.path.isfile(full_path):
        os.remove(full_path)
