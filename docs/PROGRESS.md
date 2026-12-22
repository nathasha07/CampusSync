# CampusSync – Project Progress Tracker

## Current Phase
**Phase 11 – Academic Resources** (Completed — awaiting approval for Phase 12)

---

## Completed Tasks
- **Phase 0 – Repository Inspection and Planning**
  - Inspected `d:\CampusSync` workspace, verified toolchains, and proposed modular architecture and 18-phase roadmap.
- **Phase 1 – Project Foundation**
  - Initialized Git, `.gitignore`, Flask backend (`backend/`), React+TS+Vite+Tailwind frontend (`frontend/`), Light/Dark `ThemeContext`, and verified live Vite-to-Flask `/api/v1/health` communication.
- **Phase 2 – Database and Authentication**
  - Built core ORM models (`departments`, `users`, `user_profiles`, `student_profiles`, `faculty_profiles`, `audit_logs`), Argon2id hashing, HS256 JWT with `token_version`, RBAC (`STUDENT`, `FACULTY`, `ADMINISTRATOR`, `LECTURER`/`HOD` separation), rate limiting, forced first-login password change, and `flask seed-admin`.
- **Phase 3 – Admin User Management**
  - Built Department CRUD, Admin User Management, and configurable Excel Bulk Import (`STUDENT`, `FACULTY`, `DEPARTMENT`) with multi-sheet support, validation preview, atomic transactions, `secrets` temporary passwords, one-time encrypted credential reports, and error reports.
- **Phase 4 – Dashboards and UI Foundation**
  - Built `GET/PATCH /api/v1/profile/`, `GET /api/v1/dashboard/summary`, responsive `AppLayout` sidebar/topbar shell, `DashboardPage`, `ProfilePage`, and `NotificationsPage`.
- **Phase 5 – Resource Exchange**
  - Built `resource_listings`, `resource_requests`, and `resource_reports` with secure magic-byte image uploads, borrow/exchange/giveaway workflow, atomic approval & return tracking, reporting, and admin moderation.
- **Phase 6 – Lost and Found**
  - Built `lost_found_items`, `lost_found_claims`, and `lost_found_messages` with verification prompts, protected participant-only messaging, resolution tracking, suspicious-claim flagging, and admin dispute resolution.
- **Phase 7 – Ride Sharing and OpenStreetMap**
  - Built `rides`, `ride_requests` (including optional `passenger_pickup_name`/`lat`/`lng` pin), and `geo_route_cache` with OpenStreetMap/Nominatim/OSRM integration, 24h DB caching, rate-limited geocoding, transaction-safe seat booking/cancellation, auto-`fitBounds` Leaflet map, cased blue road polyline, auto-route calculation, turn-by-turn directions, passenger pickup-pin selection on map, and driver pickup-pin inspection modal.
- **Phase 8 – Campus Bulletin**
  - Built unified `bulletins`, `notice_details`, `event_details`, `bulletin_reads`, and `notifications` with backend-enforced expiry, faculty direct publishing, admin pinning/archive, Google Forms links, PDF/image uploads, and live notifications.
- **Phase 9 – Complaint Management**
  - Created `complaints` and `complaint_history` tables via Alembic migration `7549a8d8ad84`.
  - Built Complaint service & routes (`/api/v1/complaints/*`) with 8 categories, optional PDF/image attachment (authorized download strictly for reporter, assignee, or admin), status workflow (`SUBMITTED`, `UNDER_REVIEW`, `ASSIGNED`, `IN_PROGRESS`, `RESOLVED`, `REJECTED`, `REOPENED`), admin department/staff assignment, staff responses, resolution remarks, full history timeline, and in-app notifications on submissions/assignments/status changes.
  - Built `ComplaintsPage` (`/complaints`) with `My Complaints`, `Assigned to Me`, and `All Campus Complaints` (Admin) views, wired into `AppLayout`, `App.tsx`, and live counts in `dashboard.py`.
- **Phase 10 – Campus Service Booking**
  - Created `campus_services`, `service_requests`, `service_request_items`, and `service_request_history` tables via Alembic migration `112d33e47bfb` (chained from `0c49c0353dd7`; MySQL now has 29 tables).
  - Seeded the 13 configurable default campus services via idempotent `flask --app run.py seed-services` (`Seminar Hall`, `Auditorium`, `Computer Lab`, `Projector`, `Microphone`, `Sound System`, `EC Seminar Hall`, `CS Seminar Hall`, `ASAP Room`, `EEE Seminar Hall`, `Mini Auditorium`, `Mechanical Seminar Hall`, `Civil Seminar Hall`).
  - Added PDF-only `save_uploaded_pdf()` helper reusing existing 5 MB / `%PDF-` magic-byte validation in `app/utils/uploads.py`.
  - Enforced exactly one active HOD per department in `admin_user_service.py` (create & update), `import_service.py` (Excel preview/commit), and department routing in `service_booking_service.py`.
  - Built `/api/v1/services/*` routes implementing the single-stage Student -> Assigned Active HOD workflow (no tutor or principal stages), mandatory non-empty rejection reason, decision timestamps & audit history, authenticated PDF preview/download (`Cache-Control: no-store`, `X-Content-Type-Options: nosniff`), read-only Admin oversight for requests & PDFs, and Admin catalogue management.
  - Replaced placeholder `0`s in `dashboard.py` with live service request counts for Student, HOD, and Admin dashboards.
  - Built `ServiceBookingPage` (`/services`) with role-aware views, authenticated blob PDF preview modal, mandatory rejection reason modal, and Admin Service Catalogue tab, wired into `App.tsx` and `AppLayout.tsx`.
  - Committed checkpoint: `f67f16d Complete Phase 10 - Campus Service Booking` (not pushed).
- **Phase 11 – Academic Resources**
  - Created `academic_resources` and `academic_resource_reports` tables via Alembic migration `e696c8a1009f` (chained from `112d33e47bfb`; MySQL now has 31 tables).
  - Added `save_uploaded_academic_file()` and `_validate_ooxml_zip()` in `app/utils/uploads.py` validating PDF, JPG/JPEG, PNG, DOCX, PPTX, and TXT up to **10 MB** with magic-byte checks, UTF-8/non-binary TXT validation, and stdlib ZIP/OOXML structure, entry-count, path-traversal, encryption, uncompressed-size, and compression-ratio guards (zero new dependencies).
  - Built `/api/v1/academic-resources/*` routes for upload (all authenticated roles), metadata edit/soft-remove (uploader or Admin), Admin restore, search/filtering (`department_id`, `semester`, `resource_type`, `subject`, `q`, `scope=all|mine`), subject-wise listing (`/subjects`), uploader privacy (no email/phone exposure), authenticated download (`download_count` atomic increment) and inline PDF preview (`?preview=1`), duplicate/self-report guards, and Admin-only moderation queue with in-app notifications and audit logs.
  - Replaced Student dashboard `academic_resources: 0` with live count of active resources in that student's department.
  - Built `AcademicResourcesPage` (`/academic-resources`) with `Resource Library`, `My Uploads`, and Admin-only `Moderation Queue` tabs, subject grouping toggle, upload/edit/report/moderation modals, and authenticated PDF preview modal, wired into `App.tsx` and `AppLayout.tsx`.

---

## Pending Tasks
- **Phase 12 – Campus Map** (Not implemented — previous prototype rolled back cleanly; awaiting fresh implementation)

## Additional Admin Enhancements (Completed)
- **Safe Delete Department (`DELETE /api/v1/departments/<dept_id>`)**
  - Administrator-only permanent deletion strictly for **inactive** departments with zero linked records across all 6 tables (`student_profiles`, `faculty_profiles` including HOD count, `academic_resources`, `service_requests`, `bulletins`, `complaints`).
  - Frontend confirmation dialog in `DepartmentsPage.tsx` (Activate/Deactivate preserved untouched) with backend & frontend tests (`DepartmentsPage.test.tsx`, `test_safe_department_deletion_rules`).

---

## Files Created (Phase 11)
- `backend/app/models/academic_resource.py`
- `backend/app/services/academic_resource_service.py`
- `backend/app/routes/academic_resources.py`
- `backend/migrations/versions/e696c8a1009f_add_academic_resources_tables.py`
- `backend/tests/test_academic_resources.py`
- `frontend/src/types/academicResource.ts`
- `frontend/src/services/academicResourceService.ts`
- `frontend/src/pages/AcademicResourcesPage.tsx`
- `frontend/src/pages/AcademicResourcesPage.test.tsx`

## Files Modified (Phase 11)
- `backend/app/models/__init__.py` (exported Academic Resources models/enums)
- `backend/app/routes/__init__.py` (mounted `academic_resources_bp` at `/api/v1/academic-resources`)
- `backend/app/utils/uploads.py` (added `save_uploaded_academic_file()` and `_validate_ooxml_zip()`)
- `backend/app/routes/dashboard.py` (live department-scoped Student `academic_resources` count)
- `frontend/src/App.tsx` (added `/academic-resources` protected route)
- `frontend/src/layouts/AppLayout.tsx` (added `Academic Resources` nav link)

## Database Changes
- Applied Alembic migration `e696c8a1009f` (down_revision `112d33e47bfb`) to MySQL `campussync_db`: added `academic_resources` and `academic_resource_reports` (31 tables total).

## Test Results
- Backend Pytest (`python -m pytest -v`): **35/35 passed** (30.93s).
- Frontend Vitest (`npm test`): **16/16 passed** across 12 test files (15.25s).
- Frontend Build (`npm run build`): **Passed** (`tsc -b && vite build`, 5.36s).

## Decisions Confirmed by User
- Phase 11 decisions: Support PDF, JPG/JPEG, PNG, DOCX, PPTX, TXT (max 10 MB, content-validated); all authenticated roles can upload; uploaders edit/remove own files and Admins moderate all; Student dashboard counts active resources in the student's department.
