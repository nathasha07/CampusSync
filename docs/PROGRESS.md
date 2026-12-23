# CampusSync – Project Progress Tracker

## Current Phase
**Phase 17 – Integration and Security Testing** (Completed — awaiting review and commit checkpoint; next: teammate completes Phase 13 – AI Campus Assistant, then Phase 18 – Deployment and Documentation)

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
- **Phase 13 – AI Campus Assistant** *(Deferred — to be completed by teammate after Phase 17 is committed/pushed, before Phase 18 – Deployment and Documentation)*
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
  - Committed checkpoint: `6318dbe Complete Phase 14 - Reputation and Contributions`.
  - E2E test data safely cleaned up via supported Admin APIs (events `#1`/`#2` revoked, listing `#1` soft-removed, request `#1` preserved `RETURNED`, test users `#2`/`#3` and dept `TEST` `#2` deactivated, temporary `.xlsx` credential files deleted; `.sql` backups preserved).
- **Phase 15 – Analytics**
  - **Backend Analytics Service & APIs (Step 2):** Created `analytics_service.py` and `routes/analytics.py` mounted at `/api/v1/analytics` with **5 strictly Administrator-only endpoints** (`401` unauthenticated, `403` for `STUDENT`/`LECTURER`/`HOD`, zero new DB tables or migrations; Alembic head remains `c4a7e29b1d05`, 39 tables):
    - `GET /api/v1/analytics/overview` — active user/department counts, live operational queues, academic resource uploads (`uploads_in_range`, `active_uploads`, `all_time_downloads` with `downloads_scope: "ALL_TIME"`), notification read rate, and observed daily `activity_trends` across 8 modules.
    - `GET /api/v1/analytics/departments` *(optional `include_inactive=true`)* — active-only student/faculty counts, active HOD presence, complaints, service requests, and academic uploads per department.
    - `GET /api/v1/analytics/complaints` — category/status/department breakdowns (including `UNASSIGNED`), reopened count, resolution rate, average resolution hours, and daily trends.
    - `GET /api/v1/analytics/services` — status breakdown, approval/rejection/cancellation rates, average decision turnaround, active/inactive catalogue counts, top 15 requested services, category/department demand, and daily trends.
    - `GET /api/v1/analytics/modules` — Resource Exchange, Academic Resources, Lost & Found, Ride Sharing, Campus Bulletin, Notifications, and **aggregate-only Reputation** (zero individual student rankings or leaderboard).
  - **Validation, Privacy & Dashboard Consistency:** Enforced strict `YYYY-MM-DD` half-open `[date_from, date_to + 1 day)` UTC filtering (`422` for invalid or reversed ranges), SQLite/MySQL 8.0 portable SQLAlchemy aggregations (zero N+1 queries), zero PII exposure (no emails, phones, student/faculty IDs, complaint descriptions, verification answers, raw audit details, or IPs), and fixed `dashboard.py` Admin `department_stats` so `student_counts`/`faculty_counts` exclude inactive users.
  - **Frontend Analytics Dashboard & Custom Charts (Step 3):** Created `types/analytics.ts`, `services/analyticsService.ts`, dependency-free accessible React SVG/CSS chart primitives (`AnalyticsCharts.tsx`: `ScopeBadge`, `AnalyticsKpiCard`, `HorizontalBarChart`, `GroupedBarChart`, `StackedBarChart`, `DonutChart`, `TrendLineChart`; zero new npm dependencies, zero `dangerouslySetInnerHTML`), and `AdminAnalyticsPage.tsx` (`/admin/analytics`, protected with `allowedRoles={["ADMINISTRATOR"]}`, added under `Administration` in `AppLayout.tsx`). Features React Query caching (`staleTime: 60_000`), date presets (`Last 7 days`, `Last 30 days`, `Last 90 days`, `All time`), custom range validation, `Refresh` button, light/dark themes, explicit **`Current` / `Selected Period` / `All-time`** scope badges, empty/zero-value/loading/error/retry states, and zero leaderboard/rankings.
  - **Independent Backend Review (Step 2.5):** Verdict **`PASS WITH WARNINGS`** — zero Critical or High findings; known non-blocking limitations documented below.
  - Committed checkpoint: `b7aef5d Complete Phase 15 - Analytics Dashboard`.
- **Phase 16 – Notifications**
  - **Core Backend Hardening & Pagination (Step 1):** Hardened `create_notifications_for_users()` (strict `validate_notification_link_path()` rejecting external/protocol-relative/unsafe schemes, backslashes, control chars, and `> 200` chars with `422`; deduplication; positive-integer checks; active-only `User.is_active.is_(True)` DB filtering; **no internal commits**), fixed `DEPARTMENT` bulletin inactive-user targeting, and added `list_user_notifications_paginated()` (`page`, `per_page` `1–50` default `20`, `category`, `unread_only`, independent global `unread_count`, distinct `categories`, and `pagination` metadata) wired into `GET /api/v1/notifications/`.
  - **Cross-Module Notification Integrations & Review Hardening (Step 2):**
    - **Resource Exchange (`resource_service.py`):** Integrated `RESOURCE_EXCHANGE` alerts (`/resources`) for new requests, approve/reject, competing auto-reject, return confirmation, dual `EXCHANGE` confirmations, `GIVE_AWAY` completion, cancellation, reports to active Admins (no reporter details leaked), moderation, and report resolution — with actor exclusion and transition guards preventing duplicate alerts on repeated `moderate_listing()` / `resolve_report()` calls, overlapping `moderate(REMOVED)` + `resolve_report(remove_listing=True)`, and legacy same-user `owner_id == reporter_id` rows.
    - **Lost & Found (`lost_found_service.py`):** Integrated `LOST_FOUND` alerts (`/lost-found`) for new claims (omits `verification_answer`), approve/reject, resolution + competing `Claim Closed`, suspicious-claim alerts to active Admins (omits reason), participant messages (never includes private message body), and dispute resolution — with transition guards preventing duplicate alerts on repeated flagging or dispute resolution.
    - **Ride Sharing (`ride_service.py`):** Integrated `RIDE_SHARING` alerts (`/rides`) for seat requests, approve/reject/cancel, and `CANCELLED`/`REMOVED`/`COMPLETED` transitions, plus a focused **terminal-state validation fix** rejecting any further transitions out of `COMPLETED`, `CANCELLED`, or `REMOVED` for both regular users and Admins with `409 INVALID_STATE` (zero mutation to `moderation_note`, requests, or notifications).
    - **Campus Bulletin (`bulletin_service.py` + `notification_service.py`):** Extracted shared `_resolve_bulletin_recipient_ids()` (returning `[]` defensively if a `DEPARTMENT` notice lacks `department_id`), added `actor_user_id` to `notify_bulletin_published()` so Admin publishing another author's draft excludes the publishing Admin, and added `notify_bulletin_updated()` for published `NORMAL → IMPORTANT/URGENT` notice escalations and `PUBLISHED → CANCELLED` notice/event transitions (blocking `DRAFT → CANCELLED`, `DRAFT → URGENT`, `ARCHIVED → CANCELLED`, and duplicates).
  - **Frontend Notification Layer, Bell & Page Polish (Step 3):**
    - Created dedicated `types/notification.ts`, `services/notificationService.ts`, and `utils/notifications.ts` (`isSafeInternalPath()` client-side defense-in-depth, category & timestamp formatters), keeping thin backward-compatible re-exports in `types/bulletin.ts` and `services/bulletinService.ts`.
    - Upgraded `AppLayout.tsx` notification bell/dropdown (`per_page: 5`, `staleTime: 60_000`, `refetchOnWindowFocus: false`, no polling, `99+` badge cap, `aria-haspopup="true"`, clickable mark-read + safe navigate, Mark All Read, Escape & outside-click dismissal, loading/empty/error+retry states).
    - Upgraded `NotificationsPage.tsx` with All/Unread toggle, backend-driven category filter `<select>`, pagination (`PER_PAGE = 10` with auto-clamp), read/unread badges, formatted category & `<time>` timestamp, clickable mark-read + safe navigate, individual & bulk read actions with inline error alerts, loading/empty/filtered-empty/error+retry states, and responsive layout.
  - **Final Integration & Security Audit (Step 4):** Confirmed exact JSON parity between `Notification.to_dict()` / paginated API and TypeScript types; confirmed all 8 backend notification `link_path` values (`/academic-resources`, `/bulletin`, `/complaints`, `/lost-found`, `/reputation`, `/resources`, `/rides`, `/services`) map to registered authenticated routes in `App.tsx`; confirmed `Notification(...)` is instantiated only inside `create_notifications_for_users()` with zero internal commits; confirmed cross-user `mark_notification_read` ownership (`404`), active-only filtering, and zero sensitive data leakage.
  - Committed checkpoint: `1b59282 Complete Phase 16 - Notifications`.
- **Phase 17 – Integration and Security Testing**
  - **Production Secret Hardening (`config.py`, `__init__.py`):** Added `DEV_FALLBACK_SECRET_KEY`, `MIN_PRODUCTION_SECRET_LENGTH = 32`, and `validate_production_secrets()`, clearing defaults on `ProductionConfig` and rejecting missing, weak, or fallback `SECRET_KEY` / `JWT_SECRET_KEY` values in production without echoing secrets.
  - **File-Serving Security Headers & Authorization:**
    - Added global `@app.after_request` hook setting `X-Content-Type-Options: nosniff` (`setdefault`) across all responses.
    - Added `Cache-Control: no-store` to complaint attachments (`complaints.py`), Lost & Found images (`lost_found.py`), Resource Exchange images (`resources.py`), and admin import templates/error workbooks (`admin_imports.py`), while preserving existing strict credential-report headers and Campus Map CSP headers.
    - **Bulletin attachment authorization (`bulletins.py`):** `serve_bulletin_file()` now resolves the owning `Bulletin` via `NoticeDetail`/`EventDetail`, enforces `PUBLISHED` + `_can_user_view_bulletin()` for non-admin/non-author users (`403`), rejects missing/invalid filenames (`404`), and sets `Cache-Control: no-store` + `X-Content-Type-Options: nosniff`.
    - **Lost & Found image authorization (`lost_found.py`):** `serve_item_image()` now resolves the owning `LostFoundItem` by sanitized filename, returns `404` when no DB record owns the file, preserves authenticated access for active items, and restricts `REMOVED` item images strictly to the original reporter or `ADMINISTRATOR` (`404` for other authenticated users).
    - **Resource Exchange image authorization (`resources.py`):** `serve_resource_image()` now resolves the owning `ResourceListing` by sanitized filename, returns `404` for orphan images with no owning DB record, preserves authenticated access for active listing images, and restricts `REMOVED` listing images strictly to the listing owner or `ADMINISTRATOR` (`404` for other authenticated users); covered by regression tests in `test_resources.py`.
  - **Hard-Deletion Protections & Row-Locking Symmetry:**
    - **Resource Exchange (`resource_service.py`):** `delete_listing()` locks `ResourceListing` with `with_for_update()` and blocks hard deletion (`409 LISTING_IN_USE`) if any `ResourceRequest`, `ResourceReport`, `LENT_OUT` state, or `ContributionEvent` exists; `create_resource_request()` and `report_listing()` also lock `ResourceListing`.
    - **Lost & Found (`lost_found_service.py`):** `delete_item()` locks `LostFoundItem` with `with_for_update()`, blocks hard deletion (`409 ITEM_IN_USE`) if any `LostFoundClaim`, `LostFoundMessage`, `DISPUTED` state, or `ContributionEvent` exists, and writes `LOST_FOUND_ITEM_DELETED` audit logs only on success; `submit_claim()` and `post_claim_message()` also lock `LostFoundItem`.
  - **Resource Exchange Lifecycle & UI Guards (`resource_service.py`, `ResourceExchangePage.tsx`):**
    - `update_listing()` locks `ResourceListing`, rejects changing `preference` if any request exists (`409 PREFERENCE_LOCKED`), rejects manual `LENT_OUT` (`400 INVALID_STATE`), blocks status changes while an `APPROVED` request exists (`409 LISTING_IN_USE`), blocks re-listing completed `EXCHANGE`/`GIVE_AWAY` listings as `AVAILABLE` (`409 LISTING_COMPLETED`), and deletes superseded images only after `db.session.commit()` (cleaning up newly uploaded images on rollback).
    - `decide_resource_request()` matches `mark_request_returned` / `confirm_request_completion` lock order (`ResourceRequest` → `ResourceListing`).
    - Updated `ResourceExchangePage.tsx` to display the owner availability toggle only for `AVAILABLE` and `UNAVAILABLE` listings (hiding it for `LENT_OUT` and `REMOVED`).
  - **Input Validation & Read-Tracking Hardening:**
    - **Campus Bulletin (`bulletin_service.py`, `bulletins.py`):** Added shared `_parse_notice_priority()` (strict `str` check, `422 VALIDATION_ERROR`), rejected non-object JSON payloads on `PATCH` (`422`), changed `_can_user_view_bulletin()` unknown-audience fallback to `False`, and restricted `mark_bulletin_read()` to `PUBLISHED`, unexpired (`expires_at > utcnow()`, UTC-normalized), and audience-authorized bulletins (`404`/`403`, idempotent, zero writes on rejection).
    - **Admin User Management (`admin_user_service.py`, `admin_users.py`):** Added `_parse_strict_int()` / `_parse_optional_strict_int()` (rejecting booleans, floats, lists, dicts, non-ASCII digits, and values `< 1` with `422`), added `_require_json_object()` on `POST`/`PATCH`, hardened `list_users()` `department_id` query filtering with `.isascii() and .isdigit()`, and refactored `update_user_account()` to validate all inputs into local variables before mutating any ORM attributes.
  - **Read-Only Cross-User Authorization (IDOR) Audit:** Audited **Complaints**, **Lost & Found**, **Academic Resources**, and **Service Booking** end-to-end across routes, services, file downloads, HOD department scoping, and active-user middleware; confirmed the Lost & Found removed-item image gap and also resolved the matching Resource Exchange removed-item image gap — both are fixed and regression-tested in this phase.
  - **Integration & Regression Tests:** Added focused tests across `test_health.py`, `test_bulletins.py`, `test_complaints.py`, `test_resources.py`, `test_lost_found.py`, `test_admin_imports.py`, and `ResourceExchangePage.test.tsx`. Zero migrations, schema changes, seed modifications, or new dependencies.

---

## Pending Tasks
- **Phase 17 – Integration and Security Testing** — Completed and documentation updated; commit and push first (keep `references/review-crops/` excluded).
- **Phase 13 – AI Campus Assistant** — Teammate to complete after Phase 17 is committed and pushed.
- **Phase 18 – Deployment and Documentation** — After Phase 13 is complete (not started).

## Additional Admin Enhancements (Completed)
- **Safe Delete Department (`DELETE /api/v1/departments/<dept_id>`)**
  - Administrator-only permanent deletion strictly for **inactive** departments with zero linked records across all 6 tables (`student_profiles`, `faculty_profiles` including HOD count, `academic_resources`, `service_requests`, `bulletins`, `complaints`).
  - Frontend confirmation dialog in `DepartmentsPage.tsx` (Activate/Deactivate preserved untouched) with backend & frontend tests (`DepartmentsPage.test.tsx`, `test_safe_department_deletion_rules`).
- **Admin Reputation Default Filter (`AdminReputationPage.tsx`)**
  - Defaulted ledger status filter to `AWARDED` (hiding revoked records on initial load while keeping `All Statuses` and `Revoked` options intact); `Reset Filters` restores `AWARDED`. Covered in `AdminReputationPage.test.tsx`.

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

## Files Created (Phase 15)
- `backend/app/services/analytics_service.py`
- `backend/app/routes/analytics.py`
- `backend/tests/test_analytics.py`
- `frontend/src/types/analytics.ts`
- `frontend/src/services/analyticsService.ts`
- `frontend/src/components/analytics/AnalyticsCharts.tsx`
- `frontend/src/pages/admin/AdminAnalyticsPage.tsx`
- `frontend/src/pages/admin/AdminAnalyticsPage.test.tsx`

## Files Modified (Phase 15 & Uncommitted Admin Polish)
- `backend/app/routes/__init__.py` (mounted `analytics_bp` at `/api/v1/analytics`)
- `backend/app/routes/dashboard.py` (fixed Admin `department_stats` to exclude inactive students/faculty)
- `frontend/src/App.tsx` (registered Admin-only `/admin/analytics` route)
- `frontend/src/layouts/AppLayout.tsx` (added `Analytics` link under `Administration`)
- `frontend/src/pages/admin/AdminReputationPage.tsx` and `frontend/src/pages/admin/AdminReputationPage.test.tsx` (defaulted status filter to `AWARDED` and `Reset Filters` restores `AWARDED`)

## Files Created (Phase 16)
- `backend/tests/test_notifications.py`
- `frontend/src/types/notification.ts`
- `frontend/src/services/notificationService.ts`
- `frontend/src/utils/notifications.ts`
- `frontend/src/layouts/AppLayout.test.tsx`
- `frontend/src/pages/NotificationsPage.test.tsx`

## Files Modified (Phase 16)
- `backend/app/routes/notifications.py` (wired paginated, filtered `list_user_notifications_paginated()`)
- `backend/app/services/notification_service.py` (link validation, active-only filtering, dedup, no internal commit, shared bulletin recipient resolver, `notify_bulletin_published(actor_user_id=...)`, `notify_bulletin_updated()`, pagination)
- `backend/app/services/bulletin_service.py` (actor-excluded publish, `PUBLISHED → CANCELLED` and `NORMAL → IMPORTANT/URGENT` transition triggers)
- `backend/app/services/resource_service.py` (`RESOURCE_EXCHANGE` notifications + `moderate_listing()`/`resolve_report()` duplicate guards)
- `backend/app/services/lost_found_service.py` (`LOST_FOUND` privacy-safe notifications + `flag_suspicious_claim()`/`admin_resolve_dispute()` duplicate guards)
- `backend/app/services/ride_service.py` (`RIDE_SHARING` notifications + terminal-state validation for `COMPLETED`/`CANCELLED`/`REMOVED`)
- `backend/tests/test_reputation_engine.py` (scoped two skipped-award assertions to `category="REPUTATION"`)
- `backend/tests/test_rides.py` (added terminal-state transition rejection tests)
- `frontend/src/types/bulletin.ts` and `frontend/src/services/bulletinService.ts` (backward-compatible re-exports from dedicated notification layer)
- `frontend/src/layouts/AppLayout.tsx` (upgraded bell badge, dropdown, keyboard/outside-click handling, safe navigation, mark-all-read, loading/error states)
- `frontend/src/pages/NotificationsPage.tsx` (All/Unread toggle, backend category filter, pagination, clickable mark-read + navigate, responsive layout)
- `frontend/src/pages/CampusMapPage.test.tsx` (updated mock path to `../services/notificationService`)

## Files Modified (Phase 17)
- `backend/app/__init__.py` (production secret loading/validation; global `X-Content-Type-Options: nosniff` hook)
- `backend/app/config.py` (`DEV_FALLBACK_SECRET_KEY`, `MIN_PRODUCTION_SECRET_LENGTH`, `validate_production_secrets()`, cleared `ProductionConfig` defaults)
- `backend/app/routes/admin_imports.py` (`Cache-Control: no-store` on template and error-workbook downloads)
- `backend/app/routes/admin_users.py` (`_require_json_object()` on `POST`/`PATCH`; `.isascii()` guard on `department_id`)
- `backend/app/routes/bulletins.py` (JSON-object validation on `PATCH`; `serve_bulletin_file()` authorization and security headers)
- `backend/app/routes/complaints.py` (`Cache-Control: no-store` on `serve_complaint_file()`)
- `backend/app/routes/lost_found.py` (`serve_item_image()` ownership/removed-item authorization, `404` on orphan/unauthorized removed images, `Cache-Control: no-store`)
- `backend/app/routes/resources.py` (`serve_resource_image()` ownership/removed-listing authorization, `404` on orphan/unauthorized removed images, `Cache-Control: no-store`)
- `backend/app/services/admin_user_service.py` (`_parse_strict_int()`, `_parse_optional_strict_int()`, atomic validate-before-mutate `update_user_account()`)
- `backend/app/services/bulletin_service.py` (`_parse_notice_priority()`, fail-closed unknown audience fallback, hardened `mark_bulletin_read()`)
- `backend/app/services/lost_found_service.py` (row locking, `409 ITEM_IN_USE` hard-delete guards, success-only deletion audit log)
- `backend/app/services/resource_service.py` (row locking, `req -> listing` lock order, `PREFERENCE_LOCKED` / `INVALID_STATE` / `LISTING_IN_USE` / `LISTING_COMPLETED` guards, post-commit image cleanup)
- `backend/tests/test_admin_imports.py` (header assertions and strict integer/payload validation tests)
- `backend/tests/test_bulletins.py` (attachment authorization/headers, read-tracking, and priority-validation tests)
- `backend/tests/test_complaints.py` (`nosniff` and `no-store` header assertions)
- `backend/tests/test_health.py` (production secret validation tests)
- `backend/tests/test_lost_found.py` (header assertions, hard-delete guards, row-lock checks, and image authorization tests)
- `backend/tests/test_resources.py` (header assertions, hard-delete guards, lifecycle/preference locks, row-lock checks, and image authorization regression tests)
- `frontend/src/pages/ResourceExchangePage.tsx` (availability toggle shown only for `AVAILABLE` / `UNAVAILABLE`)
- `frontend/src/pages/ResourceExchangePage.test.tsx` (toggle visibility tests for `AVAILABLE`, `UNAVAILABLE`, `LENT_OUT`, and `REMOVED`)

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
- **Phase 15 verified results (including `AdminReputationPage` default filter update):**
  - Backend Pytest (`python -m pytest -q`): **59/59 passed** (89.39s; 0 failed, 0 errors, 0 skipped).
  - Frontend Vitest sequential (`npx vitest run --no-file-parallelism`): **40/40 passed** across 18 test files (122.43s; 0 failed, 0 skipped).
  - TypeScript check (`npx tsc --noEmit`): **Passed** (0 errors).
  - Frontend Production Build (`npm run build`): **Passed** (`tsc -b && vite build`, 15.60s; `1783` modules transformed; `dist/assets/index-BcsxPXT8.js` 855.51 kB, pre-existing Vite chunk-size advisory only).
  - Live MySQL 8.0 read-only smoke test: Verified all 5 `/api/v1/analytics/*` endpoints and `dashboard/summary` returned HTTP `200` with exact live counts; `flask db heads` = `c4a7e29b1d05 (head)`; `flask db check` = `No new upgrade operations detected.`
- **Phase 16 verified results (Steps 1–4 + Ride terminal-state fix):**
  - Backend Pytest (`python -m pytest -q`): **73/73 passed** (116.31s; 0 failed, 0 errors, 0 skipped), including 13 notification tests and terminal-state ride tests.
  - Frontend Vitest sequential (`npx vitest run --no-file-parallelism`): **52/52 passed** across 20 test files (138.60s; 0 failed, 0 skipped), including `AppLayout.test.tsx` (7) and `NotificationsPage.test.tsx` (5).
  - TypeScript check & Production Build (`npm run build` → `tsc -b && vite build`): **Passed** (17.77s; `1785` modules transformed; `dist/assets/index-D7z8-DCV.js` 865.09 kB / gzip 221.57 kB, pre-existing Vite chunk-size advisory only).
  - Database schema unchanged: no new migrations or seed changes (`c4a7e29b1d05`, 39 tables).
- **Phase 17 verified results:**
  - Backend Pytest (`python -m pytest -q`): **86/86 passed** (84.51s; 0 failed, 0 errors, 0 skipped), including focused Resource Exchange suite **9/9 passed** (9.91s) and Lost & Found suite **5/5 passed** (14.94s).
  - Frontend Vitest sequential (full suite, prior to backend-only `lost_found.py` edit; no frontend changes since): **53/53 passed** across **20/20 test files**.
  - Affected Frontend Test (`npx vitest run src/pages/ResourceExchangePage.test.tsx`): **4/4 passed** (10.27s).
  - TypeScript check & Production Build (`npm run build` → `tsc -b && vite build`): **Passed** (12.62s; `1785` modules transformed; `dist/assets/index-ClMs8YP9.js` 865.12 kB / gzip 221.58 kB, pre-existing Vite chunk-size advisory only).
  - Formatting (`git diff --check`): **Clean** (exit code `0`).
  - Database schema unchanged: no new migrations, schema changes, seed changes, or live DB modifications (`c4a7e29b1d05`, 39 tables).

## Known Limitations (Phase 15)
- `academic_resources.download_count` is a cumulative counter (no per-download timestamp table); `all_time_downloads` carries `downloads_scope: "ALL_TIME"`.
- `academic_resources.total_storage_bytes` is also unfiltered (all-time, includes soft-removed files) without a `storage_scope` key in the JSON response (labeled **`All-time`** in the UI).
- `academic_resources.verification_rate_pct` divides `verified_count` (all uploads in range, including removed) by `total_uploads` (`active + removed`), whereas `unverified_active_count` counts active uploads only.
- `ride_sharing.seat_utilization_pct` excludes `CANCELLED`/`REMOVED` rides, whereas `verified_routes_pct` includes all rides in the selected period.
- `bulletins.recorded_reads` and `unique_readers` filter by `BulletinRead.read_at`, while post counts filter by `Bulletin.created_at`.
- `departments.totals.complaints` excludes unassigned complaints and hidden inactive departments (labeled explicitly in UI).
- Average turnaround calculations (`_avg_hours`) fetch matching timestamp pairs into Python for SQLite/MySQL portability; fine at campus scale but worth optimizing in SQL for very large (100k+) notification tables.
- `include_inactive` silently coerces non-`"true"` values to `false` (consistent with existing endpoints); `trends` / `activity_trends` return observed dates only with no multi-year cap (no fabricated zeros).
- No Google Forms click tracking, Campus Map view tracking, or session-duration tracking exists without new tables.
- Parallel Vitest execution can occasionally hit RTL's default `1000ms` timeout in `AdminCampusMapPage.test.tsx` (`findByText("ASAP")`) under heavy Windows CPU load; sequential execution passes `18/18` (`40/40`).

## Known Limitations (Phase 16)
- `EventDetail` has no `priority` column in the current schema — priority escalation notifications (`NORMAL → IMPORTANT/URGENT`) apply to `NOTICE` bulletins only; cancellation notifications apply to both published `NOTICE` and `EVENT` bulletins.
- In `Resource Exchange`, completing an already-`APPROVED` request on a `REMOVED` listing sends standard completion wording (`Completed` / `Return Confirmed`) without explicitly noting the listing remains removed and zero reputation points were awarded.
- In `Campus Bulletin`, cycling a published notice `NORMAL → URGENT → NORMAL → URGENT` will notify again on the second escalation because `old_priority` is `NORMAL`.
- Pre-existing Vite chunk-size advisory (`>500 kB` minified JS bundle) and Node `ExperimentalWarning: localStorage` / React Router v7 future-flag warnings remain unchanged.
- Live browser E2E testing of the notification bell against a running MySQL-backed server was not re-executed in this step; integration parity was verified via automated tests, route-map audits, and type/API inspection.

## Known Limitations (Phase 17)
- Several routes outside the Phase 17 scope (`complaints.py`, `lost_found.py`, `academic_resources.py`, `services.py`) still use `request.get_json(silent=True) or {}` without `isinstance(..., dict)`; `lost_found.py` `GET /?reporter_id=` still uses `reporter_raw.isdigit()` without `.isascii()`; `admin_user_service.py` `update_user_account()` still uses `bool(payload["is_active"])`.
- Negative authorization test coverage can be expanded further in `test_complaints.py`, `test_lost_found.py`, `test_academic_resources.py`, and `test_service_booking.py` (documented in the read-only IDOR audit).
- Deployment is **not** started or complete.

## Decisions Confirmed by User
- Phase 11 decisions: Support PDF, JPG/JPEG, PNG, DOCX, PPTX, TXT (max 10 MB, content-validated); all authenticated roles can upload; uploaders edit/remove own files and Admins moderate all; Student dashboard counts active resources in the student's department.
- Phase 12 decisions: Static illustrated 2D COET campus map (no GPS/3D/paid APIs); Central Library / COET Library on Administrative Block First Floor (no separate library building); `College Faculty Parking` (`landmark-faculty-parking`); 3 outdoor `Lab` blocks remain overview-only landmarks; EEE Basement 1 combined lab polygon searchable by either name; Mechanical 1F three stacked `Seminar Hall` polygons; ECE GF dual `Faculty Room` labels; source spellings preserved (`Meterology Lab`, `CAD/CM Lab`, `NOS Lab`, `CG Lab`, `Office`, `Administrative Office`); final Administrative Block GF layout with exterior `Print Shop` & `TBI`, `ASAP` above `Sports Room` (door-swing arcs removed), and `Union Room` in SE corner; Admin UI uses Deactivate / Reactivate only (no hard-delete, overview SVG replacement excluded from Step 6C).
- Phase 14 decisions: Student-only points (non-students receive HTTP `200` with `eligible: false` on `/me/*`); 7 rules and 9 badges with exact approved point values and thresholds; symmetric 30-day Resource Exchange cooldown across all types and both directions (revoked excluded, reinstated keeps original timestamp); self-pair rule enforced in service layer (MySQL 8.0 Error 3823 fix); append-only badge history (`user_badge_id` nullable `ON DELETE SET NULL`); strict `422` validation for non-object JSON, non-string fields, `summary > 255`, and `note > 500`; `actor_user_id` stripped from student badge history; **no leaderboard, rankings, or competitive comparison feature**; Phase 13 postponed until after Phase 16.
- Phase 15 decisions: Administrator-only analytics APIs and UI (`/admin/analytics`); dependency-free React SVG/CSS chart components (no Recharts or added npm packages); no new DB tables or migrations; strict zero-PII and aggregate-only reputation metrics (no leaderboards or rankings); fixed `dashboard.py` `department_stats` to exclude inactive students and faculty; explicit `Current` / `Selected Period` / `All-time` metric scope labeling.
- Phase 16 decisions: Zero new DB tables, migrations, or npm packages; no leaderboard introduced; strict same-origin relative `link_path` validation on both backend and frontend; no aggressive polling (React Query `staleTime` + `refetchOnWindowFocus: false`); Ride Sharing `COMPLETED`, `CANCELLED`, and `REMOVED` enforced as terminal states (`409 INVALID_STATE` for both users and Admins); original bulletin author receives notification when an Admin publishes their draft while the publishing Admin is excluded.
- Phase 17 decisions: Zero new DB tables, migrations, seed edits, or npm packages; explicit strong `SECRET_KEY` and `JWT_SECRET_KEY` required in production; global `X-Content-Type-Options: nosniff` + targeted `Cache-Control: no-store` headers; strict ownership/audience authorization for bulletin attachments, Lost & Found images, and Resource Exchange images (`404` for orphan or unauthorized removed-item images); hard deletion blocked when historical workflow/contribution records exist in Resource Exchange and Lost & Found; remaining sequence: commit/push Phase 17 first, teammate completes Phase 13 – AI Campus Assistant, then Phase 18 – Deployment and Documentation; `references/review-crops/` kept untracked and excluded.
