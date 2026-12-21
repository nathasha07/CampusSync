"""SQLAlchemy ORM models exported for Alembic migrations and app usage."""

from app.models.audit_log import AuditLog
from app.models.bulletin import (
    Bulletin,
    BulletinRead,
    BulletinStatus,
    BulletinType,
    EventDetail,
    NoticeDetail,
    NoticePriority,
)
from app.models.complaint import (
    Complaint,
    ComplaintCategory,
    ComplaintHistory,
    ComplaintStatus,
)
from app.models.department import Department
from app.models.import_batch import CredentialReport, ImportBatch
from app.models.lost_found import (
    ClaimStatus,
    LostFoundCategory,
    LostFoundClaim,
    LostFoundItem,
    LostFoundItemStatus,
    LostFoundMessage,
    LostFoundType,
)
from app.models.notification import Notification
from app.models.resource import (
    ExchangePreference,
    ReportStatus,
    ResourceCategory,
    ResourceCondition,
    ResourceListing,
    ResourceReport,
    ResourceRequest,
    ResourceRequestStatus,
    ResourceStatus,
)
from app.models.ride import GeoRouteCache, Ride, RideRequest, RideRequestStatus, RideStatus
from app.models.user import (
    FacultyDesignation,
    FacultyProfile,
    StudentProfile,
    SystemRole,
    User,
    UserProfile,
)

__all__ = [
    "AuditLog",
    "Bulletin",
    "BulletinRead",
    "BulletinStatus",
    "BulletinType",
    "ClaimStatus",
    "Complaint",
    "ComplaintCategory",
    "ComplaintHistory",
    "ComplaintStatus",
    "CredentialReport",
    "Department",
    "EventDetail",
    "ExchangePreference",
    "FacultyDesignation",
    "FacultyProfile",
    "GeoRouteCache",
    "ImportBatch",
    "LostFoundCategory",
    "LostFoundClaim",
    "LostFoundItem",
    "LostFoundItemStatus",
    "LostFoundMessage",
    "LostFoundType",
    "NoticeDetail",
    "NoticePriority",
    "Notification",
    "ReportStatus",
    "ResourceCategory",
    "ResourceCondition",
    "ResourceListing",
    "ResourceReport",
    "ResourceRequest",
    "ResourceRequestStatus",
    "ResourceStatus",
    "Ride",
    "RideRequest",
    "RideRequestStatus",
    "RideStatus",
    "StudentProfile",
    "SystemRole",
    "User",
    "UserProfile",
]
