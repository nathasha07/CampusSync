# CampusSync – Project Progress Tracker

## Current Phase
**Phase 12 – Campus Map** (Completed — awaiting review and commit checkpoint)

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
  - Committed checkpoint: `6f054fb Complete Phase 11 - Academic Resources` (not pushed).
- **Phase 12 – Campus Map (COET Interactive 2D Campus Map)**
  - **Database Foundation (Step 2):** Created `campus_buildings`, `campus_floors` (supporting negative basement numbers `-2`, `-1`, `0`, `1`, `2`), and `campus_rooms` (`RoomType` 10-value enum) via Alembic migration `f960e3ec2b85` (chained from `e696c8a1009f`; MySQL now has **34 tables**).
  - **Hardened Backend SVG Security & APIs (Step 3):**
    - Added allowlist SVG sanitizer (`sanitize_svg_bytes()`, `save_sanitized_svg()`, `extract_svg_element_ids()`) in `backend/app/utils/uploads.py` (2 MB limit; rejects scripts, `foreignObject`, event handlers, DTD/entities, external URLs, CSS escapes/comments/disallowed properties/functions, ASCII whitespace/control-character protocol obfuscation, unexpected XML namespaces, and namespaced attributes).
    - Built `campus_map_service.py` and `/api/v1/campus-map/*` routes (18 endpoints: `@require_auth()` for reads, `@require_roles(SystemRole.ADMINISTRATOR)` for all writes & `svg-elements`), atomic overview SVG replacement (unique temp file + DB commit before `os.replace()` with cleanup/compensation), strict CSP/`nosniff`/`no-store` SVG headers, and inactive-record filtering.
    - Added `campus_rooms` as the **7th explicit `409 DEPARTMENT_IN_USE` guard** in `departments.py` deletion checks (preventing silent `ON DELETE SET NULL`).
  - **Verified Static SVG Assets (Step 4):** Created **20** sanitizer-safe static SVGs under `backend/app/data/campus_map_svgs/` (`campus_overview.svg` on `1200×780` + 19 floor plans on `900×680`) traced from `references/COET_Campus_Overview.png` and `references/Administrative_merged.pdf`. Preserved `College Faculty Parking` (`landmark-faculty-parking`), blue crossing marker, 3 overview-only outdoor `Lab` blocks, unlabeled spaces, `Central Library / COET Library` on Administrative Block First Floor (no separate library building), combined EEE Basement 1 lab polygon, 3 separate `Seminar Hall` polygons on Mechanical First Floor, ECE Ground Floor dual `Faculty Room` labels, source spellings (`Meterology Lab`, `CAD/CM Lab`), and final approved Administrative Block Ground Floor layout (`ASAP`, `Sports Room`, `Print Shop`, `Technology Business Incubator`, `Union Room`, and removed ASAP doorway arcs).
  - **Idempotent Seeding (Step 5):** Created `coet_campus_map_seed.py` and `flask --app run.py seed-campus-map`, seeding **6 buildings**, **19 floors**, **165 rooms** (165/165 mapped to verified SVG IDs), **1 overview SVG**, and **19 floor SVGs** safely and idempotently without overwriting admin customizations; refreshed live `admin_0_ground.svg` via `upload_floor_plan_svg()`.
  - **Student-Facing Campus Navigator (Step 6B):** Built `InteractiveSvgViewer.tsx` using a safe **`DOMParser` → `React.createElement` allowlist renderer** (`0` uses of `dangerouslySetInnerHTML`), zoom (`60%–400%`), drag-pan (with click threshold), reset view, hover tooltips, keyboard support, and `CampusMapPage.tsx` (`/campus-map`) with global debounced room search, filters, URL query sync, overview/landmark cards, basement/upper floor tabs, and Room Details panel.
  - **Admin Campus Map Management (Step 6C):** Built `AdminCampusMapPage.tsx` (`/admin/campus-map`, Administrator-only), `CampusMapRoomModal.tsx` (SVG element ID dropdown with mapped-room conflict indicators), and `adminCampusMapService.ts` supporting building/floor CRUD, floor-plan SVG upload/replace, room add/edit, and non-destructive **Deactivate / Reactivate only** (no hard-delete UI, no overview SVG replacement UI).
  - **Final Integration & Quality Audit (Step 7):** Read-only audit verified **PASS** across all 10 areas (functionality, APIs, SVG/XSS security, RBAC, DB/SVG parity, 165/165 room mappings, tests, and build) with zero bugs or vulnerabilities.

---

## Pending Tasks
- **Phase 12** — Documentation updated; awaiting review and Git commit checkpoint before Phase 13.
- **Phase 13+** — Not started.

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

## Files Created (Phase 12)
- `backend/app/models/campus_map.py`
- `backend/app/services/campus_map_service.py`
- `backend/app/routes/campus_map.py`
- `backend/migrations/versions/f960e3ec2b85_add_coet_campus_map_tables.py`
- `backend/app/data/coet_campus_map_seed.py`
- `backend/app/data/campus_map_svgs/` (20 static SVG assets: 1 overview + 19 floor plans)
- `backend/tests/test_campus_map.py`
- `frontend/src/types/campusMap.ts`
- `frontend/src/services/campusMapService.ts`
- `frontend/src/services/adminCampusMapService.ts`
- `frontend/src/components/InteractiveSvgViewer.tsx`
- `frontend/src/components/admin/CampusMapRoomModal.tsx`
- `frontend/src/pages/CampusMapPage.tsx`
- `frontend/src/pages/CampusMapPage.test.tsx`
- `frontend/src/pages/admin/AdminCampusMapPage.tsx`
- `frontend/src/pages/admin/AdminCampusMapPage.test.tsx`

## Files Modified (Phase 12)
- `backend/app/models/__init__.py` (exported Campus Map models/enums)
- `backend/app/routes/__init__.py` (mounted `campus_map_bp` at `/api/v1/campus-map`)
- `backend/app/routes/departments.py` (added `campus_rooms` as 7th department-deletion guard)
- `backend/app/utils/uploads.py` (added hardened allowlist SVG sanitizer & ID extraction)
- `backend/app/cli.py` (added `seed-campus-map` CLI command)
- `backend/tests/test_admin_imports.py` (verified `campus_rooms` deletion blocker)
- `frontend/src/App.tsx` (added `/campus-map` and Admin-only `/admin/campus-map` routes)
- `frontend/src/layouts/AppLayout.tsx` (added `Campus Map` and Admin-only `Campus Map Admin` nav links)

## Database Changes
- Applied Alembic migration `e696c8a1009f` (down_revision `112d33e47bfb`) to MySQL `campussync_db`: added `academic_resources` and `academic_resource_reports` (31 tables total).
- Applied Alembic migration `f960e3ec2b85` (down_revision `e696c8a1009f`) to MySQL `campussync_db`: added `campus_buildings`, `campus_floors`, and `campus_rooms` (**34 tables total**).
- Idempotently seeded COET Campus Map: **6 buildings**, **19 floors** (EEE `[-2, -1, 0]`, MECH `[-1, 0, 1, 2]`), **165 rooms** (165/165 mapped), **1 overview SVG**, and **19 sanitized floor-plan SVGs**.

## Test Results
- **Phase 11 baseline:** Backend 35/35 passed (30.93s); Frontend 16/16 passed across 12 files; Build passed (5.36s).
- **Phase 12 verified results:**
  - Backend Pytest (`python -m pytest -q`): **41/41 passed** (62.97s).
  - Frontend Vitest (`npm test`): **25/25 passed** across 15 test files (35.79s).
  - TypeScript check (`npx tsc --noEmit`): **Passed** (0 errors).
  - Frontend Production Build (`npm run build`): **Passed** (`tsc -b && vite build`, 5.48s; `dist/assets/index-CvwtMf66.js` 754.61 kB, pre-existing Vite chunk-size advisory only).

## Decisions Confirmed by User
- Phase 11 decisions: Support PDF, JPG/JPEG, PNG, DOCX, PPTX, TXT (max 10 MB, content-validated); all authenticated roles can upload; uploaders edit/remove own files and Admins moderate all; Student dashboard counts active resources in the student's department.
- Phase 12 decisions: Static illustrated 2D COET campus map (no GPS/3D/paid APIs); Central Library / COET Library on Administrative Block First Floor (no separate library building); `College Faculty Parking` (`landmark-faculty-parking`); 3 outdoor `Lab` blocks remain overview-only landmarks; EEE Basement 1 combined lab polygon searchable by either name; Mechanical 1F three stacked `Seminar Hall` polygons; ECE GF dual `Faculty Room` labels; source spellings preserved (`Meterology Lab`, `CAD/CM Lab`, `NOS Lab`, `CG Lab`, `Office`, `Administrative Office`); final Administrative Block GF layout with exterior `Print Shop` & `TBI`, `ASAP` above `Sports Room` (door-swing arcs removed), and `Union Room` in SE corner; Admin UI uses Deactivate / Reactivate only (no hard-delete, overview SVG replacement excluded from Step 6C).
