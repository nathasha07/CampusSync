# CampusSync – Project Progress Tracker

## Current Phase
**Phase 14 – Reputation and Contributions** (Completed — awaiting review and commit checkpoint; Phase 13 postponed until after Phase 16)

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
  - Committed checkpoint: `7a714b8 Complete Phase 12 - Campus Map` (pushed to `origin/phase-10-to-18`).
- **Phase 13 – AI Campus Assistant** *(Postponed until after Phase 16)*
- **Phase 14 – Reputation and Contributions**
  - **Database Foundation (Step 2):** Created `reputation_rules`, `contribution_events`, `badges`, `user_badges`, and `user_badge_history` tables plus verification columns on `academic_resources` (`is_verified`, `verified_by_id`, `verified_at`, `verification_note` `String(500)`) and completion tracking on `resource_requests` (`COMPLETED` status, `owner_confirmed_at`, `requester_confirmed_at`, `completed_at`) via Alembic migration `c4a7e29b1d05` (chained from `f960e3ec2b85`; MySQL now has **39 tables**). Preserved append-only badge history (`user_badge_history.user_badge_id` nullable with `ON DELETE SET NULL`, no `delete-orphan`). Removed `ck_contrib_no_self_pair` for MySQL 8.0 compatibility (Error 3823) and enforced self-pair rejection in the service layer.
  - **Reputation Rules & Contribution Point System (Step 3):** Seeded **7** configurable rules idempotently via `flask --app run.py seed-reputation` (strictly active `STUDENT` accounts earn points; server-authoritative point calculation never trusts client-supplied points or user IDs):
    - `RESOURCE_LEND_BORROWER`: **+5**
    - `RESOURCE_LEND_OWNER`: **+10**
    - `RESOURCE_EXCHANGE_PARTICIPANT`: **+10** each participant
    - `RESOURCE_GIVE_AWAY_GIVER`: **+10**
    - `LOST_FOUND_HELPER_RESOLVED`: **+15**
    - `ACADEMIC_RESOURCE_VERIFIED`: **+20**
    - `ADMIN_MANUAL_AWARD`: **+5 to +50** (admin-granted positive awards only)
  - **Badge Milestones & Contribution Badges:** Seeded **9** data-driven badges with dynamic evaluation and append-only `EARNED` / `REVOKED` / `REINSTATED` history:
    - **Milestones (`TOTAL_POINTS`, includes manual awards):** `Getting Started` (25), `Active Contributor` (75), `Community Builder` (150), `Campus Champion` (300).
    - **Contribution Badges:** `Lending Hand` (3 `RESOURCE_LEND_OWNER`), `Responsible Borrower` (5 `RESOURCE_LEND_BORROWER`), `Helping Hand` (3 `LOST_FOUND_HELPER_RESOLVED`), `Knowledge Sharer` (3 `ACADEMIC_RESOURCE_VERIFIED`), and `All-Rounder` (1+ award across all 3 core modules: `RESOURCE_EXCHANGE`, `LOST_FOUND`, `ACADEMIC_RESOURCES`; excludes `ADMIN`).
  - **Anti-Farming & 30-Day Cooldown:** Enforced unique constraint `uq_contrib_rule_source_user`, self-pair rejection (`SELF_PAIR_NOT_ALLOWED`), ascending-ID row locking (`with_for_update()`), and a symmetric **30-day cooldown** across all `RESOURCE_EXCHANGE` types and both directions of a student pair (`pair_key`). Revoked awards do not trigger cooldown; reinstated awards retain their original `created_at` timestamp.
  - **Admin Manual Awards, Revocation & Reinstatement (Step 4 + Hardening):** Built `/api/v1/reputation/*` REST APIs (9 endpoints) with strict JSON-object validation (`422` for non-object payloads, non-string `reason`/`summary`/`note`, and `summary > 255` / `note > 500`), half-open `date_to` filtering for MySQL 8.0 `DATETIME(0)` safety, mandatory reasons, and atomic ledger/audit/notification/badge recalculation. Non-student users receive HTTP `200` with `eligible: false` on `/me/*`. Student endpoints strictly isolate to the authenticated user and strip private metadata (`pair_key`, `counterparty_user_id`, `actor_user_id`, and admin IDs).
  - **Cross-Module Integrations:**
    - **Resource Exchange:** Integrated `LEND` return (`POST /requests/<id>/return` with additive `reputation` payload), dual-confirmation `EXCHANGE`, and recipient-only `GIVE_AWAY` confirmation (`POST /requests/<id>/complete`); `REMOVED` listings complete safely without re-listing or awarding points.
    - **Lost & Found:** Awarded eligible student helper (`FOUND` → reporter, `LOST` → claimant) on `VERIFIED` claim resolution only (blocks disputed/suspicious/removed/resolved cases).
    - **Academic Resources:** Added Administrator-only `POST /api/v1/academic-resources/<id>/verify` (blocks self-verification, allows faculty upload verification with 0 points, rejects notes > 500 chars with `422`, never re-awards or auto-reinstates); metadata edits reset verification fields without revoking prior points.
  - **Student & Admin Frontend UI (Step 5):**
    - Built **Student Reputation page** (`/reputation`) with summary card, next milestone progress, module breakdown, badge gallery (earned, unearned, and previously earned/revoked states), paginated contribution history, badge history, dynamic rules fetched from `/api/v1/reputation/rules` (no hardcoded thresholds/points), and 30-day cooldown explanation.
    - Added **Student Reputation summary card** to `DashboardPage` and **Verified / Pending Verification** badges plus Admin-only `Verify` modal (500-char counter) to `AcademicResourcesPage`.
    - Built **Admin Reputation Management page** (`/admin/reputation`, Administrator-only) with filtered/paginated contribution ledger, student search, manual positive award modal (`+5` to `+50`), revoke modal, and reinstate modal (all requiring mandatory reasons).
  - **Resource Exchange Preference-Specific Confirmation UI (Follow-Up Fix):** Exposed `listing_preference` in `ResourceRequest.to_dict()` (safely returning `null` if detached), added `"COMPLETED"` status and `completeResourceRequest()` client helper, and updated `ResourceExchangePage.tsx` to display preference/removed badges and exact role-appropriate actions: `LEND` → **Mark Returned**, `EXCHANGE` → **Confirm Exchange** (with dual-confirmation waiting states), `GIVE_AWAY` → **Confirm Receipt** (recipient-only), and safe handling for removed or `null`-preference listings.
  - **Notifications & Audit Logging:** Emits `REPUTATION`-category in-app notifications linking to `/reputation` and records audit log entries (including `REPUTATION_EVENT_AWARDED`, `RESOURCE_REQUEST_RETURNED`, `RESOURCE_REQUEST_COMPLETED`, and `LOST_FOUND_CLAIM_RESOLVED`).
  - **No Leaderboard / Ranking Feature:** Explicitly confirmed that **no leaderboard, ranking, top-student list, or competitive comparison feature exists** anywhere in the backend APIs, services, database schema, or frontend UI (verified via route `404` test and codebase audit).

---

## Pending Tasks
- **Phase 14** — Documentation updated; awaiting review and Git commit checkpoint (temporary E2E `TEST` department and test student accounts remain in local MySQL pending cleanup approval).
- **Phase 13** — Intentionally postponed until after Phase 16.
- **Phase 15+** — Not started.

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

## Files Created (Phase 14)
- `backend/app/models/reputation.py`
- `backend/app/data/reputation_seed.py`
- `backend/app/services/reputation_service.py`
- `backend/app/routes/reputation.py`
- `backend/migrations/versions/c4a7e29b1d05_add_reputation_and_contribution_tables.py`
- `backend/tests/test_reputation_foundation.py`
- `backend/tests/test_reputation_engine.py`
- `backend/tests/test_reputation_api.py`
- `frontend/src/types/reputation.ts`
- `frontend/src/services/reputationService.ts`
- `frontend/src/pages/ReputationPage.tsx`
- `frontend/src/pages/ReputationPage.test.tsx`
- `frontend/src/pages/admin/AdminReputationPage.tsx`
- `frontend/src/pages/admin/AdminReputationPage.test.tsx`

## Files Modified (Phase 14)
- `backend/app/cli.py` (added `seed-reputation` CLI command)
- `backend/app/models/__init__.py` (exported Reputation models/enums)
- `backend/app/models/academic_resource.py` (added verification fields: `is_verified`, `verified_by_id`, `verified_at`, `verification_note`)
- `backend/app/models/resource.py` (added `COMPLETED` status, confirmation timestamps, and `listing_preference` in `ResourceRequest.to_dict()`)
- `backend/app/routes/__init__.py` (mounted `reputation_bp` at `/api/v1/reputation`)
- `backend/app/routes/academic_resources.py` (added Admin-only `POST /<id>/verify` with JSON-object validation)
- `backend/app/routes/resources.py` (added `POST /requests/<id>/complete` and additive `reputation` outcome on `/return`)
- `backend/app/services/academic_resource_service.py` (verification workflow and edit-reset logic)
- `backend/app/services/lost_found_service.py` (`VERIFIED` resolution reputation integration)
- `backend/app/services/resource_service.py` (`LEND` return, `EXCHANGE` dual confirmation, `GIVE_AWAY` recipient confirmation)
- `backend/tests/conftest.py` (SQLite explicit `BEGIN` transaction guard for savepoint tests)
- `backend/tests/test_resources.py` (tests for `listing_preference` across `LEND`, `EXCHANGE`, `GIVE_AWAY`, removed listings, and detached requests)
- `frontend/src/App.tsx` (added `/reputation` and Admin-only `/admin/reputation` routes)
- `frontend/src/layouts/AppLayout.tsx` (added `Reputation` and Admin-only `Reputation Admin` nav links)
- `frontend/src/pages/DashboardPage.tsx` and `frontend/src/pages/DashboardPage.test.tsx` (added Student Reputation summary card)
- `frontend/src/pages/AcademicResourcesPage.tsx`, `frontend/src/pages/AcademicResourcesPage.test.tsx`, `frontend/src/services/academicResourceService.ts`, and `frontend/src/types/academicResource.ts` (verification pills and Admin `Verify` modal)
- `frontend/src/types/resource.ts`, `frontend/src/services/resourceService.ts`, `frontend/src/pages/ResourceExchangePage.tsx`, and `frontend/src/pages/ResourceExchangePage.test.tsx` (preference-specific confirmation UI and tests)

## Database Changes
- Applied Alembic migration `e696c8a1009f` (down_revision `112d33e47bfb`) to MySQL `campussync_db`: added `academic_resources` and `academic_resource_reports` (31 tables total).
- Applied Alembic migration `f960e3ec2b85` (down_revision `e696c8a1009f`) to MySQL `campussync_db`: added `campus_buildings`, `campus_floors`, and `campus_rooms` (**34 tables total**).
- Idempotently seeded COET Campus Map: **6 buildings**, **19 floors** (EEE `[-2, -1, 0]`, MECH `[-1, 0, 1, 2]`), **165 rooms** (165/165 mapped), **1 overview SVG**, and **19 sanitized floor-plan SVGs**.
- Applied Alembic migration `c4a7e29b1d05` (down_revision `f960e3ec2b85`) to MySQL `campussync_db`: added `reputation_rules`, `contribution_events`, `badges`, `user_badges`, and `user_badge_history`, plus `academic_resources` verification columns and `resource_requests` confirmation columns (**39 tables total**; 7 `CHECK` constraints verified live in `information_schema`).
- Idempotently seeded **7** reputation rules and **9** badges via `flask --app run.py seed-reputation`.

## Test Results
- **Phase 11 baseline:** Backend 35/35 passed (30.93s); Frontend 16/16 passed across 12 files; Build passed (5.36s).
- **Phase 12 verified results:**
  - Backend Pytest (`python -m pytest -q`): **41/41 passed** (62.97s).
  - Frontend Vitest (`npm test`): **25/25 passed** across 15 test files (35.79s).
  - TypeScript check (`npx tsc --noEmit`): **Passed** (0 errors).
  - Frontend Production Build (`npm run build`): **Passed** (`tsc -b && vite build`, 5.48s; `dist/assets/index-CvwtMf66.js` 754.61 kB, pre-existing Vite chunk-size advisory only).
- **Phase 14 verified results (including Resource Exchange `listing_preference` fix):**
  - Backend Pytest (`python -m pytest -q`): **56/56 passed** (71.80s; 0 failed, 0 errors, 0 skipped).
  - Frontend Vitest (`npm test`): **34/34 passed** across 17 test files (36.11s).
  - TypeScript check (`npx tsc --noEmit`): **Passed** (0 errors).
  - Frontend Production Build (`npm run build`): **Passed** (`tsc -b && vite build`, 9.37s; `dist/assets/index-oojAqPGX.js` 815.71 kB, pre-existing Vite chunk-size advisory only).
  - Live E2E `LEND` verification: Confirmed Student 1 received `+10` (`RESOURCE_LEND_OWNER`), Student 2 received `+5` (`RESOURCE_LEND_BORROWER`), `pair_key='2:3'`, 2 `REPUTATION` notifications, and `REPUTATION_EVENT_AWARDED` / `RESOURCE_REQUEST_RETURNED` audit logs.

## Decisions Confirmed by User
- Phase 11 decisions: Support PDF, JPG/JPEG, PNG, DOCX, PPTX, TXT (max 10 MB, content-validated); all authenticated roles can upload; uploaders edit/remove own files and Admins moderate all; Student dashboard counts active resources in the student's department.
- Phase 12 decisions: Static illustrated 2D COET campus map (no GPS/3D/paid APIs); Central Library / COET Library on Administrative Block First Floor (no separate library building); `College Faculty Parking` (`landmark-faculty-parking`); 3 outdoor `Lab` blocks remain overview-only landmarks; EEE Basement 1 combined lab polygon searchable by either name; Mechanical 1F three stacked `Seminar Hall` polygons; ECE GF dual `Faculty Room` labels; source spellings preserved (`Meterology Lab`, `CAD/CM Lab`, `NOS Lab`, `CG Lab`, `Office`, `Administrative Office`); final Administrative Block GF layout with exterior `Print Shop` & `TBI`, `ASAP` above `Sports Room` (door-swing arcs removed), and `Union Room` in SE corner; Admin UI uses Deactivate / Reactivate only (no hard-delete, overview SVG replacement excluded from Step 6C).
- Phase 14 decisions: Student-only points (non-students receive HTTP `200` with `eligible: false` on `/me/*`); 7 rules and 9 badges with exact approved point values and thresholds; symmetric 30-day Resource Exchange cooldown across all types and both directions (revoked excluded, reinstated keeps original timestamp); self-pair rule enforced in service layer (MySQL 8.0 Error 3823 fix); append-only badge history (`user_badge_id` nullable `ON DELETE SET NULL`); strict `422` validation for non-object JSON, non-string fields, `summary > 255`, and `note > 500`; `actor_user_id` stripped from student badge history; **no leaderboard, rankings, or competitive comparison feature**; Phase 13 postponed until after Phase 16.
