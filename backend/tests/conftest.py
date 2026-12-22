"""Shared pytest fixtures for backend unit and API tests."""

import pytest
from sqlalchemy import event

from app import create_app
from app.extensions import db
from app.models import (
    Department,
    FacultyDesignation,
    FacultyProfile,
    StudentProfile,
    SystemRole,
    User,
    UserProfile,
)
from app.utils.security import hash_password


@pytest.fixture()
def app(tmp_path):
    """Create a Flask app configured for isolated testing with fresh tables."""
    test_app = create_app("testing", config_overrides={"UPLOAD_FOLDER": str(tmp_path / "uploads")})
    with test_app.app_context():
        if test_app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite"):
            # Enable real outer BEGIN transactions so pysqlite SAVEPOINTs roll back cleanly.
            @event.listens_for(db.engine, "connect")
            def _sqlite_disable_implicit_tx(dbapi_conn, _conn_record):
                dbapi_conn.isolation_level = None

            @event.listens_for(db.engine, "begin")
            def _sqlite_emit_begin(conn):
                raw_conn = getattr(conn.connection, "driver_connection", None)
                if raw_conn is not None and raw_conn.in_transaction:
                    return
                conn.exec_driver_sql("BEGIN")

        db.create_all()
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Return a Flask test client for making HTTP requests."""
    return app.test_client()


@pytest.fixture()
def seed_users(app):
    """Populate synthetic department and role-diverse user accounts for auth/RBAC tests."""
    with app.app_context():
        dept = Department(code="CSE", name="Computer Science and Engineering")
        db.session.add(dept)
        db.session.flush()

        def create_user(
            email: str,
            full_name: str,
            role: SystemRole,
            password: str = "Campus@1234",
            must_change_password: bool = False,
            is_active: bool = True,
        ) -> User:
            user = User(
                email=email,
                password_hash=hash_password(password),
                role=role,
                must_change_password=must_change_password,
                is_active=is_active,
            )
            db.session.add(user)
            db.session.flush()
            db.session.add(UserProfile(user_id=user.id, full_name=full_name))
            return user

        student = create_user("student1@campus.edu", "Aarav Student", SystemRole.STUDENT)
        db.session.add(
            StudentProfile(
                user_id=student.id,
                student_id="CS2024001",
                department_id=dept.id,
                semester=4,
                admission_year=2024,
            )
        )

        temp_student = create_user(
            "tempstudent@campus.edu",
            "Temp Student",
            SystemRole.STUDENT,
            password="TempPass@999",
            must_change_password=True,
        )
        db.session.add(
            StudentProfile(
                user_id=temp_student.id,
                student_id="CS2024002",
                department_id=dept.id,
                semester=4,
                admission_year=2024,
            )
        )

        lecturer = create_user("lecturer@campus.edu", "Prof. Meera", SystemRole.FACULTY)
        db.session.add(
            FacultyProfile(
                user_id=lecturer.id,
                faculty_id="FAC1001",
                department_id=dept.id,
                designation=FacultyDesignation.LECTURER,
            )
        )

        hod = create_user("hod@campus.edu", "Dr. Rajesh HOD", SystemRole.FACULTY)
        db.session.add(
            FacultyProfile(
                user_id=hod.id,
                faculty_id="FAC1002",
                department_id=dept.id,
                designation=FacultyDesignation.HOD,
            )
        )

        admin = create_user("admin@campus.edu", "Campus Admin", SystemRole.ADMINISTRATOR)
        inactive = create_user(
            "inactive@campus.edu",
            "Inactive User",
            SystemRole.STUDENT,
            is_active=False,
        )
        db.session.add(
            StudentProfile(
                user_id=inactive.id,
                student_id="CS2024099",
                department_id=dept.id,
                semester=2,
                admission_year=2025,
            )
        )

        db.session.commit()
        return {
            "department_id": dept.id,
            "student_email": student.email,
            "student_id": "CS2024001",
            "temp_student_email": temp_student.email,
            "lecturer_email": lecturer.email,
            "hod_email": hod.email,
            "hod_faculty_id": "FAC1002",
            "admin_email": admin.email,
            "inactive_email": inactive.email,
        }
