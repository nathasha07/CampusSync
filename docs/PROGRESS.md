# CampusSync – Project Progress Tracker

## Current Phase
**Phase 10 – Campus Service Booking** (Completed — awaiting approval for Phase 11)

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

---

## Pending Tasks
- **Phase 11 – Academic Resources** (Next, awaiting approval)
  - Upload, subject-wise organization, department/semester filters, search, download, moderation, and tests.

---

## Files Created (Phase 10)
- `backend/app/models/service_booking.py`
- `backend/app/services/service_booking_service.py`
- `backend/app/routes/services.py`
- `backend/migrations/versions/112d33e47bfb_add_campus_service_booking_tables.py`
- `backend/tests/test_service_booking.py`
- `frontend/src/types/serviceBooking.ts`
- `frontend/src/services/serviceBookingService.ts`
- `frontend/src/pages/ServiceBookingPage.tsx`
- `frontend/src/pages/ServiceBookingPage.test.tsx`

## Files Modified (Phase 10)
- `backend/app/models/__init__.py` (exported Service Booking models/enums)
- `backend/app/routes/__init__.py` (mounted `services_bp` at `/api/v1/services`)
- `backend/app/utils/uploads.py` (added PDF-only `save_uploaded_pdf()`)
- `backend/app/services/admin_user_service.py` (enforced one active HOD per department)
- `backend/app/services/import_service.py` (enforced one active HOD per department on Excel import)
- `backend/app/cli.py` (added idempotent `flask seed-services` command)
- `backend/app/routes/dashboard.py` (live Student, HOD, and Admin service request counts)
- `backend/tests/test_admin_imports.py` (updated synthetic fixture faculty `Jamil` from `CSE` to `IT` to satisfy one-active-HOD-per-department rule)
- `frontend/src/App.tsx` (added `/services` protected route)
- `frontend/src/layouts/AppLayout.tsx` (added `Service Booking` nav link)

## Database Changes
- Applied Alembic migration `112d33e47bfb` (down_revision `0c49c0353dd7`) to MySQL `campussync_db`: added `campus_services`, `service_requests`, `service_request_items`, and `service_request_history` (29 tables total) and seeded 13 default services.

## Test Results
- Backend Pytest (`python -m pytest -v`): **33/33 passed** (50.42s).
- Frontend Vitest (`npm test`): **14/14 passed** across 11 test files (23.60s).
- Frontend Build (`npm run build`): **Passed** (`tsc -b && vite build`).

## Decisions Confirmed by User
- Phase 10 decisions: Admin read-only access to service request PDFs; only assigned active HOD approves/rejects; PDF-only 5 MB uploads; exactly one active HOD per department; 13 seeded default services.
