"""Models for tracking admin Excel import batches and one-time credential reports."""

from app.extensions import db
from app.models.base import TimestampMixin, utcnow


class ImportBatch(TimestampMixin, db.Model):
    """Audit summary of an administrator bulk import operation."""

    __tablename__ = "import_batches"

    id = db.Column(db.Integer, primary_key=True)
    uploaded_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    import_type = db.Column(db.String(20), nullable=False, index=True)
    filename = db.Column(db.String(255), nullable=False)
    sheet_name = db.Column(db.String(120), nullable=True)
    total_rows = db.Column(db.Integer, nullable=False, default=0)
    created_count = db.Column(db.Integer, nullable=False, default=0)
    skipped_count = db.Column(db.Integer, nullable=False, default=0)
    error_report_json = db.Column(db.Text, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "import_type": self.import_type,
            "filename": self.filename,
            "sheet_name": self.sheet_name,
            "total_rows": self.total_rows,
            "created_count": self.created_count,
            "skipped_count": self.skipped_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CredentialReport(db.Model):
    """Encrypted, single-use temporary credential bundle purged on first download."""

    __tablename__ = "credential_reports"

    id = db.Column(db.Integer, primary_key=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    created_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    import_batch_id = db.Column(
        db.Integer,
        db.ForeignKey("import_batches.id", ondelete="SET NULL"),
        nullable=True,
    )
    encrypted_payload = db.Column(db.Text, nullable=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    consumed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
