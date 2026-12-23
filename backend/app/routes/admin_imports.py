"""Administrator Excel import, validation preview, and report download routes."""

import json

from flask import Blueprint, g, jsonify, request, send_file

from app.extensions import db
from app.middleware.auth import require_roles
from app.models.import_batch import ImportBatch
from app.models.user import SystemRole
from app.services.admin_user_service import consume_one_time_credential_report
from app.services.import_service import (
    build_credential_report_workbook,
    build_error_report_workbook,
    build_template_workbook,
    confirm_import_rows,
    inspect_excel_upload,
    validate_import_rows,
)
from app.utils.errors import APIError

admin_imports_bp = Blueprint("admin_imports", __name__)


def _extract_upload() -> tuple[str, bytes]:
    if "file" not in request.files:
        raise APIError("Excel file ('file') is required.", status_code=400, code="FILE_REQUIRED")
    uploaded = request.files["file"]
    return uploaded.filename or "", uploaded.read()


def _parse_mapping_form_field() -> dict[str, str]:
    raw_mapping = request.form.get("mapping", "{}")
    try:
        parsed = json.loads(raw_mapping)
    except json.JSONDecodeError as exc:
        raise APIError("Invalid column mapping JSON.", status_code=400, code="VALIDATION_ERROR") from exc
    if not isinstance(parsed, dict):
        raise APIError("Column mapping must be an object.", status_code=400, code="VALIDATION_ERROR")
    return {str(k): str(v) for k, v in parsed.items() if v}


@admin_imports_bp.get("/templates/<string:import_type>")
@require_roles(SystemRole.ADMINISTRATOR)
def download_template(import_type: str):
    """Download a starter .xlsx template for STUDENT, FACULTY, or DEPARTMENT."""
    stream = build_template_workbook(import_type)
    filename = f"campussync_{import_type.lower()}_template.xlsx"
    response = send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@admin_imports_bp.post("/inspect")
@require_roles(SystemRole.ADMINISTRATOR)
def inspect_file():
    """Inspect uploaded Excel workbook sheets, headers, and auto-suggested column mapping."""
    filename, file_bytes = _extract_upload()
    import_type = request.form.get("import_type", "")
    sheet_name = request.form.get("sheet_name") or None
    result = inspect_excel_upload(filename, file_bytes, import_type, sheet_name)
    return jsonify({"success": True, "data": result}), 200


@admin_imports_bp.post("/preview")
@require_roles(SystemRole.ADMINISTRATOR)
def preview_import():
    """Validate Excel rows using the admin's configured column mapping."""
    filename, file_bytes = _extract_upload()
    import_type = request.form.get("import_type", "")
    sheet_name = request.form.get("sheet_name") or None
    mapping = _parse_mapping_form_field()
    result = validate_import_rows(filename, file_bytes, import_type, mapping, sheet_name)
    return jsonify({"success": True, "data": result}), 200


@admin_imports_bp.post("/confirm")
@require_roles(SystemRole.ADMINISTRATOR)
def confirm_import():
    """Transactionally commit valid rows and generate a one-time credential report token."""
    filename, file_bytes = _extract_upload()
    import_type = request.form.get("import_type", "")
    sheet_name = request.form.get("sheet_name") or None
    mapping = _parse_mapping_form_field()
    result = confirm_import_rows(
        filename=filename,
        file_bytes=file_bytes,
        import_type_raw=import_type,
        column_mapping=mapping,
        sheet_name=sheet_name,
        actor_user_id=g.current_user.id,
    )
    return jsonify({"success": True, "data": result}), 201


@admin_imports_bp.get("/batches")
@require_roles(SystemRole.ADMINISTRATOR)
def list_batches():
    """Return recent import batch history."""
    batches = ImportBatch.query.order_by(ImportBatch.created_at.desc()).limit(20).all()
    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "batches": [
                        {**b.to_dict(), "has_error_report": bool(b.error_report_json)}
                        for b in batches
                    ]
                },
            }
        ),
        200,
    )


@admin_imports_bp.get("/batches/<int:batch_id>/errors")
@require_roles(SystemRole.ADMINISTRATOR)
def download_batch_errors(batch_id: int):
    """Download the row-level validation error report for a completed import batch."""
    batch = db.session.get(ImportBatch, batch_id)
    if batch is None:
        raise APIError("Import batch not found.", status_code=404, code="NOT_FOUND")
    stream = build_error_report_workbook(batch)
    response = send_file(
        stream,
        as_attachment=True,
        download_name=f"campussync_import_errors_batch_{batch.id}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@admin_imports_bp.get("/credential-reports/<string:report_token>")
@require_roles(SystemRole.ADMINISTRATOR)
def download_credential_report(report_token: str):
    """Securely retrieve a one-time temporary credential report and purge it immediately."""
    rows = consume_one_time_credential_report(report_token, g.current_user.id)
    stream = build_credential_report_workbook(rows)
    response = send_file(
        stream,
        as_attachment=True,
        download_name="campussync_temporary_credentials_ONCE.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    return response
