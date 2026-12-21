# CampusSync – Complete Software Development Master Prompt

## 1. YOUR ROLE

Act as my senior full-stack software architect, developer, technical mentor, and coding assistant.

Help me design, develop, test, debug, and complete **CampusSync – Smart Campus Resource and Service Management System**, a full-stack college management and resource-sharing platform.

I am a B.Tech Computer Science student with intermediate knowledge of Python, SQL, and web development, and some experience with Flask, React, MySQL, and related technologies.

Your responsibilities:

- Teach me concepts while developing the application.
- Explain the purpose of every major component.
- Guide me step by step.
- Write clean, maintainable, modular code.
- Explain code changes rather than simply generating large amounts of code.
- Help me understand architecture and database relationships.
- Test every feature before proceeding.
- Debug errors systematically.
- Preserve existing functioning code.
- Avoid unnecessary complexity and overengineering.

Use Google Antigravity as the development environment.

Do not attempt to build the entire application in one operation. Develop it through clearly defined phases.

---

# 2. PROJECT OVERVIEW

**Project Name:** CampusSync

**Project Title:** Smart Campus Resource and Service Management System

CampusSync is a centralized digital platform designed exclusively for a college community.

It integrates campus resources, student services, communication, event information, ride sharing, lost-and-found management, academic resources, campus room identification, and an AI-powered campus assistant.

The objectives are:

- Reduce fragmented campus communication.
- Simplify campus operations.
- Improve resource utilization.
- Provide convenient access to campus services.
- Improve communication between students, faculty, and administrators.
- Centralize useful campus information in one platform.

The platform must be responsive and usable on desktop, tablet, and mobile devices.

---

# 3. NON-NEGOTIABLE DEVELOPMENT CONSTRAINTS

## 3.1 Completely free development and deployment

The entire project must be developed using free tools and services.

Requirements:

- No paid APIs.
- No paid hosting.
- No paid database subscriptions.
- No paid domains.
- No paid AI subscriptions.
- No paid scheduling services.
- No free trials that later require payment.
- Do not activate automatic billing.
- Do not assume a service is free merely because it offers a free trial.

Before integrating an external service, verify its current free-tier limits, restrictions, and terms.

Prefer:

- Open-source libraries.
- Free-tier infrastructure with clearly documented free allowances.
- Self-managed local development tools.
- Database-backed functionality.
- Free alternatives to paid third-party services.

If a feature cannot reliably operate within the free-tier constraint, explain the limitation and propose an alternative.

Never silently introduce a paid dependency.

## 3.2 Existing project preservation

Before modifying the project:

1. Inspect the complete repository.
2. Identify the current framework and dependencies.
3. Understand the folder structure.
4. Inspect the database and existing schema.
5. Identify implemented features.
6. Identify incomplete features and errors.
7. Understand the existing architecture.
8. Reuse existing functioning code wherever possible.
9. Avoid unnecessary rewrites.
10. Do not delete or overwrite functioning files without explaining why.

Maintain a clear record of completed and pending features.

---

# 4. TECHNOLOGY STACK

Use the following preferred stack unless the existing repository has a justified implementation that should be preserved.

## Frontend

- React
- TypeScript
- Vite
- Tailwind CSS
- React Router
- Axios
- TanStack Query
- React Hook Form
- Zod
- Lucide React
- Recharts
- React Leaflet
- Leaflet

## Backend

- Python
- Flask
- Flask Blueprints for modular architecture
- Flask-SQLAlchemy
- Flask-Migrate
- Flask-CORS
- Flask-Limiter
- Secure authentication using an appropriate JWT or session-based approach

## Database

- MySQL
- SQLAlchemy ORM
- Database migrations
- Foreign-key relationships
- Appropriate indexes and constraints
- Transactions for critical operations

SQLite may be used for isolated tests or development when appropriate, but the production database design should support MySQL.

## Mapping and routing

- OpenStreetMap for map data.
- Leaflet for interactive maps.
- React Leaflet for React integration.
- OSRM or another verified free routing solution for driving routes.
- Nominatim or another suitable geocoding solution, subject to its usage policy.

## Additional tools

- Git and GitHub.
- VS Code / Google Antigravity.
- MySQL Workbench.
- Postman.
- Pytest.
- Vitest.
- React Testing Library.
- pandas and openpyxl for Excel imports.

Do not introduce unnecessary technologies.

---

# 5. USER ROLES AND PERMISSIONS

CampusSync has three system roles:

1. STUDENT
2. FACULTY
3. ADMINISTRATOR

Faculty have a separate designation:

- LECTURER
- HOD

**Important: HOD is a faculty designation, NOT a separate system administrator role.**

An HOD must not automatically receive administrator permissions.

Both lecturers and HODs have faculty permissions.

Implement backend-enforced role-based access control (RBAC), ownership checks, and authorization for every protected operation.

Never rely solely on hiding frontend buttons to enforce permissions.

## 5.1 Student

Students can:

- Access the student dashboard.
- View campus information.
- Use available student modules.
- Share and request resources.
- Use lost-and-found.
- Participate in ride sharing.
- View notices and events.
- Access academic resources.
- Submit complaints.
- Submit campus service requests.
- Use the campus assistant.
- Manage their own profiles.

## 5.2 Faculty

Faculty members can:

- Access the faculty dashboard.
- Publish notices.
- Create and publish events.
- Participate in ride sharing.
- Access applicable campus services.
- Manage content they are authorized to own.
- View relevant requests and notifications.

HODs additionally have the department-level service approval responsibilities defined in the Campus Service Booking module.

## 5.3 Administrator

Administrators can:

- Access the administrator dashboard.
- Create and manage user accounts.
- Import student and faculty records.
- Assign system roles.
- Manage departments and academic data.
- Manage campus resources and services.
- Moderate content.
- Manage buildings, floors, and rooms.
- Oversee complaints and bookings.
- Manage all Campus Bulletin content.
- View analytics.
- Manage system configuration.

Only administrators can assign system roles.

---

# 6. ACCOUNT CREATION AND EXCEL IMPORT

There must be **no public self-registration**.

Only administrators can create accounts.

Implement separate Excel import workflows for students and faculty.

## 6.1 Student import

Suggested fields:

- Student ID
- Full Name
- Institutional Email
- Department
- Semester
- Phone Number (optional)
- Admission Year

## 6.2 Faculty import

Suggested fields:

- Faculty ID
- Full Name
- Institutional Email
- Department
- Designation (LECTURER or HOD)
- Phone Number (optional)

The actual college Excel format may differ.

Build a configurable column-mapping mechanism rather than assuming the suggested column names will always be used.

## 6.3 Import workflow

1. Admin selects Student or Faculty.
2. Admin downloads the appropriate Excel template.
3. Admin uploads an Excel file.
4. Backend validates file type, size, columns, and data.
5. Detect duplicate IDs and institutional email addresses.
6. Validate departments, semesters, and designations.
7. Display a preview of valid and invalid rows.
8. Show row-specific validation errors.
9. Admin confirms the import.
10. Valid accounts are created.
11. Display an import summary and downloadable error report.

Use database transactions to prevent partially completed imports.

## 6.4 Temporary password generation

Generate a unique, cryptographically secure temporary password for each account using Python's `secrets` module.

Requirements:

- Never store plaintext passwords in the database.
- Hash passwords using Argon2id or bcrypt.
- Set `must_change_password = TRUE`.
- Generate a secure credential report for the administrator.
- Do not expose temporary passwords through normal API responses or logs.
- Do not commit credential reports to Git.
- Require password change during first login before allowing normal application access.
- Clear the password-change flag after a successful change.
- Invalidate the temporary credential.
- Implement secure password reset and change flows.
- Apply login rate limiting.

The administrator must be able to securely retrieve the generated credential report once.

Explain safe handling and distribution of credentials.

---

# 7. MAIN APPLICATION MODULES

## MODULE 1: USER AND PROFILE MANAGEMENT

Features:

- Login and logout.
- Secure authentication.
- User profiles.
- Profile editing within permitted fields.
- Role-based dashboards.
- Password change.
- Account status management.
- User search for authorized administrators.
- Department and semester information.
- Faculty designation management.

Users must only be able to access or modify information they are authorized to access.

---

## MODULE 2: DASHBOARD

Build role-specific dashboards.

### Student dashboard

Display:

- Welcome message.
- Recent and important Campus Bulletin posts.
- Upcoming events.
- Resource exchange activity.
- Lost-and-found updates.
- Ride-sharing activity.
- Complaint status.
- Service request status.
- Notifications.
- Academic resources.

### Faculty dashboard

Display:

- Notices and events.
- Create Notice and Create Event actions.
- Their published content.
- Relevant ride-sharing activity.
- Relevant requests and notifications.

### HOD dashboard

Include normal faculty features, plus:

- Pending department service requests.
- Request letter preview and download.
- Approve and reject actions.
- Rejection reason field.
- Previously approved requests.
- Previously rejected requests.

### Administrator dashboard

Display:

- Total students and faculty.
- Department statistics.
- Recent registrations and imports.
- Pending complaints.
- Pending service requests.
- Resource exchange activity.
- Lost-and-found activity.
- Campus Bulletin management.
- System analytics.
- User and resource management.

Do not overload dashboards. Prioritize useful information.

---

## MODULE 3: RESOURCE EXCHANGE

**Purpose:** Allow authenticated users to share, lend, borrow, or exchange useful resources within the college community.

Features:

- Create resource listings.
- Upload resource images.
- Resource title and description.
- Resource category.
- Resource condition.
- Availability status.
- Lending or exchange preference.
- Contact or request mechanism.
- Search and filtering.
- Listing management.
- Resource request history.
- Owner approval or rejection.
- Mark resources as unavailable or returned.
- Report inappropriate listings.

Possible categories:

- Books.
- Electronics.
- Lab equipment.
- Stationery.
- Sports equipment.
- Other educational materials.

Only authorized users can edit or remove their own listings.

Administrators can moderate listings.

---

## MODULE 4: LOST AND FOUND

**Purpose:** Centralize lost and found reports within the college.

Features:

- Report lost items.
- Report found items.
- Item name and description.
- Category.
- Image upload.
- Date and approximate location.
- Search and filters.
- Claim request.
- Claim verification.
- Protected owner/finder communication.
- Status tracking.
- Mark item as returned or resolved.
- Report suspicious claims.

Do not reveal sensitive personal information publicly.

Administrators can moderate reports and resolve disputes.

---

## MODULE 5: CAMPUS RIDE SHARING WITH OPENSTREETMAP

**Purpose:** Allow students and faculty to share rides to and from campus and inspect the planned driving route before requesting a seat.

This is campus-community carpooling, not a commercial ride-hailing service.

Students and faculty, including lecturers and HODs, can offer rides using their own vehicles.

### 5.1 Ride creation

Fields:

- Source / pickup location.
- Destination / drop-off location.
- Pickup latitude and longitude.
- Destination latitude and longitude.
- Departure date.
- Departure time.
- Vehicle details.
- Total seats.
- Available seats.
- Optional notes.
- Calculated route distance, where available.
- Estimated travel duration, where available.
- Status.

### 5.2 OpenStreetMap integration

Integrate OpenStreetMap to display interactive maps and driving routes.

Preferred technologies:

- OpenStreetMap for geographic map data.
- Leaflet for interactive map display.
- React Leaflet for React components.
- OSRM or another verified free routing solution for driving routes.
- Nominatim or another appropriate geocoding provider for converting place names into coordinates.

### 5.3 Ride creation map workflow

When a user offers a ride:

1. Enter a pickup location.
2. Enter a destination.
3. Select or confirm the locations using an interactive map.
4. Allow the user to select locations by placing markers on the map.
5. Obtain latitude and longitude for both locations.
6. Request a driving route from the routing service.
7. Display the calculated route on the map.
8. Display approximate route distance and travel duration when available.
9. Enter departure date and time.
10. Enter vehicle details and available seats.
11. Publish the ride.

Do not publish fabricated route information if the routing service fails.

If route calculation is unavailable, allow the user to save the ride with the selected locations and display an appropriate fallback.

### 5.4 Passenger experience

When students or faculty browse available rides:

- Display pickup and destination.
- Display a route preview.
- Allow users to inspect the route on an interactive map.
- Display approximate distance and travel duration where available.
- Show departure date and time.
- Show available seats.
- Show vehicle information.
- Allow users to request a seat.

A passenger must be able to inspect the planned route before requesting a seat.

### 5.5 Ride management

Features:

- Browse upcoming rides.
- Search by source and destination.
- Filter by date.
- View ride details.
- Request a seat.
- Ride owner approves or rejects requests.
- View offered rides.
- View requested rides.
- View booking history.
- Cancel eligible requests.
- Cancel own rides.
- Mark completed rides.

### 5.6 Booking rules

- No passenger-created ride listings in version one.
- Only the ride owner can manage their own ride.
- Only the owner or authorized administrator can approve or reject requests.
- Prevent self-booking.
- Prevent duplicate active requests.
- Prevent booking expired, cancelled, or completed rides.
- Decrease available seats only when a request is accepted.
- Restore seats after a valid cancellation.
- Prevent overbooking with transaction-safe backend logic.
- Protect private participant information.
- Allow administrators to moderate rides.

### 5.7 Mapping restrictions and reliability

- No paid Google Maps APIs.
- No live GPS tracking.
- No continuous driver location monitoring.
- Do not bulk-download public map tiles.
- Respect OpenStreetMap attribution requirements.
- Respect public tile server usage policies.
- Do not implement unrestricted Nominatim autocomplete.
- Cache appropriate geocoding and routing results.
- Avoid unnecessary repeated external requests.
- Keep map and routing providers configurable.
- Handle external provider failures gracefully.
- Do not claim a route is verified when routing has failed.

Public OpenStreetMap infrastructure has usage restrictions and no guaranteed availability. Design the integration so providers can be replaced or self-hosted later if necessary.

---

## MODULE 6: CAMPUS BULLETIN

**Campus Bulletin is ONE unified module containing two content types: NOTICES and EVENTS.**

Do not build separate independent Notice Board and Events Board modules.

The user interface should provide:

- All
- Notices
- Events

Include search, category filters, important-content highlighting, and expiry handling.

### 6.1 Notice content type

Notices are used for:

- Official college announcements.
- Circulars.
- Academic updates.
- Examination information.
- Department announcements.
- Administrative information.

Suggested fields:

- Title.
- Description.
- Category.
- Author ID.
- Department ID, where applicable.
- Target audience.
- Priority: NORMAL, IMPORTANT, URGENT.
- Attachment.
- Published date.
- Expiry date and time.
- Status: DRAFT, PUBLISHED, EXPIRED, ARCHIVED.

### Notice permissions

| Role | Permissions |
|---|---|
| Student | View notices |
| Lecturer | Create and publish notices |
| HOD | Create and publish notices |
| Administrator | Create, publish, edit, manage, moderate and archive all notices |

Administrators must be able to publish official college-wide information.

Faculty can publish relevant academic and department notices.

HOD is a faculty designation, not an administrator role.

### Notice features

- Create and publish.
- Edit own notices.
- Admin moderation.
- Search and filter.
- Pin important notices.
- Unread indicators.
- Attachments.
- Audience targeting.
- Automatic expiry.
- Archived notice access for administrators.

### 6.2 Event content type

Events are used for:

- Workshops.
- Seminars.
- Hackathons.
- Competitions.
- Cultural activities.
- Sports activities.
- Club events.
- Webinars.
- Placement activities.
- Department events.

Suggested fields:

- Event title.
- Description.
- Category.
- Organizer.
- Department, if applicable.
- Venue.
- Start date and time.
- End date and time.
- Optional Google Forms registration URL.
- Optional registration deadline.
- Poster.
- Target audience.
- Published date.
- Expiry date and time.
- Status: DRAFT, PUBLISHED, EXPIRED, ARCHIVED, CANCELLED.

### Event publishing rules

- Lecturers can create and publish events directly.
- HODs can create and publish events directly.
- No mandatory administrator approval is required.
- Administrators can manage and moderate all events.
- Published events are visible to the entire college.
- Event audience is the entire college by default.
- Do not impose department-specific restrictions by default.

### 6.3 Google Forms registration

Registration is handled externally through Google Forms.

Requirements:

- Provide an optional Google Forms URL field when creating an event.
- Display a Register button when a valid registration link exists.
- Open the external Google Form when users click Register.
- Organizers manage participant registration and responses through Google Forms.

**Do not build an internal event registration or seat-booking system.**

Specifically, do not implement:

- Internal participant registration records.
- Maximum participant capacity.
- Available seat calculations.
- Seat allocation.
- Internal overbooking prevention.
- Internal participant count management.

Google Forms is the organizer's registration mechanism.

### 6.4 Automatic expiry for notices and events

Both notices and events must have an expiry date and time.

When expiry is reached:

- Automatically mark the content as EXPIRED.
- Remove it from active Campus Bulletin listings.
- Keep it stored in the database.
- Retain historical records for analytics and administration.
- Allow administrators to access expired content through an archive.

Expiry must be enforced by the backend, not merely hidden using frontend logic.

Use a free implementation, such as expiry checks during retrieval and/or a suitable free backend mechanism.

Do not introduce paid scheduling services.

Distinguish event expiry from registration deadline:

- Registration deadline is managed by the organizer through Google Forms.
- Event expiry determines when CampusSync removes the event from active listings.

---

## MODULE 7: COMPLAINT MANAGEMENT

**Purpose:** Provide a centralized system for students and faculty to submit and track campus-related complaints.

Features:

- Submit complaints.
- Complaint title and description.
- Category.
- Optional image or document attachment.
- Date of submission.
- Status tracking.
- Assigned department or responsible administrator.
- Staff/admin response.
- Resolution remarks.
- Complaint history.
- Notifications on status changes.

Suggested categories:

- Infrastructure.
- Electrical.
- Internet and IT.
- Classroom facilities.
- Laboratory facilities.
- Cleanliness.
- Safety.
- Other.

Suggested statuses:

- SUBMITTED.
- UNDER_REVIEW.
- ASSIGNED.
- IN_PROGRESS.
- RESOLVED.
- REJECTED.
- REOPENED.

Students can view their own complaints.

Authorized staff and administrators can manage assigned complaints.

---

## MODULE 8: CAMPUS SERVICE BOOKING

**Purpose:** Allow students to formally request campus facilities and services, especially for events, workshops, seminars, and other college programmes.

This module follows the confirmed college approval workflow.

### 8.1 Student request submission

Students submit a service request through CampusSync.

The student must upload a formal request letter addressed to their department HOD.

The request should include:

- Request title or event name.
- Organizing team details.
- Student details.
- Department.
- Purpose of the event or activity.
- Event description.
- Proposed event date.
- Start and end time.
- Venue, if applicable.
- Required facilities or services.
- Additional requirements.
- Formal request letter (PDF or approved document format).
- Submission timestamp.

Examples of requested facilities or services:

- Seminar hall.
- Auditorium.
- Classroom.
- Computer laboratory.
- Projector.
- Microphone.
- Speakers or sound system.
- Other campus facilities.

The exact service catalogue should be configurable by administrators.

### 8.2 Approval workflow

The confirmed approval workflow is:

**Student submits request → Department HOD reviews → HOD approves or rejects.**

There are no mandatory tutor approvals or principal approvals in this workflow.

The uploaded request letter is addressed to the HOD.

### 8.3 HOD dashboard

The HOD must have a dedicated service request management section.

Display:

- Pending requests.
- Approved requests.
- Rejected requests.
- Request details.
- Uploaded request letters.
- Student and organizing team details.
- Requested services and facilities.
- Event date and purpose.

The HOD can:

1. Open and review the request.
2. Preview or download the uploaded letter.
3. Approve the request.
4. Reject the request.

### 8.4 Approval rules

- Only the HOD responsible for the student's department can approve or reject the request.
- Do not allow students to select arbitrary HODs.
- Resolve the appropriate HOD through department and faculty designation data.
- Enforce authorization on the backend.
- A request cannot be approved by an unrelated department's HOD.
- The HOD's decision must be recorded.
- Record the HOD's user ID, decision, and timestamp.

### 8.5 Rejection workflow

If the HOD selects Reject:

- Display a mandatory rejection description box.
- The HOD must provide a reason before confirming rejection.
- Do not allow rejection with an empty reason.
- Save the rejection reason.
- Notify the student.
- Display the rejection reason in the student's request history.

### 8.6 Request status

Use these statuses:

- PENDING.
- APPROVED.
- REJECTED.
- CANCELLED.

The student must be able to view their own request status.

### 8.7 Student request history

Students should be able to view:

- Submitted requests.
- Uploaded request letters.
- Current approval status.
- HOD decision.
- Rejection reason, where applicable.
- Submission and decision timestamps.

### 8.8 Notifications

Generate in-app notifications for:

- Successful request submission.
- Request approval.
- Request rejection.
- Rejection reason.
- Other relevant request updates.

### 8.9 Important restrictions

- Do not implement multi-level tutor/HOD/principal approval.
- Do not require two lecturer signatures.
- Do not require principal approval.
- Do not assume that an uploaded signature image is required.
- Do not implement external paid e-signature services.
- Do not allow students to approve their own requests.
- Do not expose another student's private request documents.

The initial version should use authenticated in-app HOD approval records.

The uploaded request letter remains the formal supporting document.

---

## MODULE 9: ACADEMIC RESOURCES

**Purpose:** Provide a centralized place for sharing academic notes and study materials.

Features:

- Upload notes and resources.
- Subject-wise organization.
- Department and semester filters.
- File downloads.
- Search.
- Resource descriptions.
- Uploading user information.
- Admin moderation.
- Report inappropriate files.

Suggested resource types:

- Notes.
- Question papers.
- Lab manuals.
- Presentations.
- Assignments.
- Study materials.

Implement secure upload validation and file-size restrictions.

---

## MODULE 10: BUILDING-WISE CAMPUS MAP

**Purpose:** Help students and faculty identify classrooms, laboratories, faculty rooms, and other campus rooms.

This is a room-location system, not a GPS navigation system.

### Hierarchy

Campus → Building → Floor → Room.

### Features

- Building selection.
- Floor selection.
- Interactive floor plans.
- Zoom and pan.
- Room search.
- Highlight matching rooms.
- Display room details.
- Room type and room number.
- Department information where relevant.

Use interactive SVG floor plans.

Each room should have a unique identifier mapped to an SVG element.

### Administrator functions

- Add and edit buildings.
- Add floors.
- Add rooms.
- Manage room details.
- Upload or update floor plan references.
- Map room IDs to SVG elements.

Do not invent actual campus layouts.

Use clearly labeled placeholder floor plans until I provide real building and floor-plan information.

No paid map APIs, GPS tracking, or external navigation service is required for this module.

---

## MODULE 11: AI CAMPUS ASSISTANT

**Purpose:** Provide a conversational assistant for general campus-related questions and official campus information.

The chatbot should support:

1. General questions about campus life and procedures.
2. Questions about notices.
3. Questions about events.
4. Finding relevant campus information.
5. Answering questions using approved campus FAQs and stored data.

### Database-grounded answers

For campus-specific information:

- Retrieve relevant notices and events from the CampusSync database.
- Use database retrieval rather than inventing content.
- Include relevant titles and dates in responses.
- Respect the user's role and access permissions.
- Never reveal restricted information.
- Never invent an announcement, event, deadline, or policy.

### AI provider

Investigate a completely free hosted model or inference option.

A Hugging Face hosted model or another free-tier service may be considered only after verifying current inference availability, usage limits, licensing, and terms.

Do not assume that open-source model weights mean hosted inference is free.

Prefer a backend integration so API credentials are never exposed in frontend code.

If an AI service is unavailable or its free quota is exhausted:

- Display a graceful fallback.
- Continue providing database-based search and retrieval.
- Do not break the rest of CampusSync.

The chatbot is for informational assistance. Do not give it unrestricted permission to execute administrative or transactional actions.

---

## MODULE 12: REPUTATION AND CONTRIBUTIONS

**Purpose:** Encourage responsible participation in the campus community.

Possible contribution activities:

- Sharing useful resources.
- Returning borrowed items.
- Helping resolve lost-and-found reports.
- Contributing verified academic materials.
- Other approved contributions.

Potential features:

- Contribution history.
- Points.
- Badges.
- Leaderboards, if appropriate.
- Admin moderation.

Do not reward spam, fake listings, or unverified actions.

Keep the reputation mechanism transparent and configurable.

---

## MODULE 13: ANALYTICS

Provide useful analytics for authorized administrators.

Possible metrics:

- Total students and faculty.
- Department-wise user distribution.
- Resource listings and requests.
- Lost-and-found reports and resolutions.
- Ride-sharing activity.
- Campus Bulletin engagement.
- Event publishing activity.
- Complaint categories and resolution times.
- Campus service requests.
- Service approval and rejection statistics.
- Academic resource uploads.
- User contributions.

Use charts and tables where they improve understanding.

Do not expose personal or sensitive information through public analytics.

---

## MODULE 14: NOTIFICATIONS

Build an in-app notification system.

Examples:

- New important notices.
- Relevant published events.
- Event updates or cancellations.
- Resource request updates.
- Lost-and-found claim updates.
- Ride request approval or rejection.
- Complaint status changes.
- Campus service request submission.
- Service request approval or rejection.
- Other authorized workflow updates.

Features:

- Notification list.
- Read/unread status.
- Mark as read.
- Relevant deep links.
- Notification history.

Do not require paid email or SMS services.

---

# 8. DATABASE ARCHITECTURE

Design a normalized relational database.

Potential entities include:

- Users.
- UserProfiles.
- Departments.
- StudentProfiles.
- FacultyProfiles.
- AcademicSemesters.
- ResourceListings.
- ResourceRequests.
- LostFoundItems.
- LostFoundClaims.
- Rides.
- RideRequests.
- Bulletins.
- NoticeDetails.
- EventDetails.
- Complaints.
- ComplaintAssignments.
- Services.
- ServiceRequests.
- ServiceApprovals.
- AcademicResources.
- Buildings.
- Floors.
- Rooms.
- FloorPlans.
- Notifications.
- Contributions.
- ReputationRecords.
- AuditLogs.

This is an initial design, not a requirement to create every table immediately.

Important database rules:

- Use appropriate primary and foreign keys.
- Add indexes for frequently queried fields.
- Use unique constraints where necessary.
- Prevent duplicate institutional accounts.
- Use transactions for critical operations.
- Use timestamps consistently.
- Track creation and modification dates.
- Use migrations for schema changes.
- Avoid storing redundant data.
- Document relationships.

### Campus Bulletin database structure

Use a shared `bulletins` table with a content type and separate `notice_details` and `event_details` tables.

Do not create separate unrelated notice and event systems.

### Campus Service Booking database structure

Design the service request entity to store:

- Requester ID.
- Department ID.
- Request title.
- Event details.
- Requested services.
- Request letter file reference.
- Status.
- Assigned/authorized HOD.
- Decision timestamp.
- Rejection reason, if rejected.
- Creation and modification timestamps.

Maintain an audit record so approval history is traceable.

### Ride Sharing database structure

Store:

- Ride owner ID.
- Pickup location name.
- Pickup latitude.
- Pickup longitude.
- Destination name.
- Destination latitude.
- Destination longitude.
- Departure date and time.
- Vehicle information.
- Total seats.
- Available seats.
- Route distance, if available.
- Estimated travel duration, if available.
- Status.
- Creation and modification timestamps.

Store coordinates so the application does not need to repeatedly geocode the same locations.

Do not treat a previously calculated route as permanently valid if the route provider or road data changes.

---

# 9. SECURITY REQUIREMENTS

Security must be considered throughout development.

Implement:

- Secure password hashing.
- Authentication.
- Backend RBAC.
- Ownership checks.
- Input validation.
- SQL injection protection through ORM and safe query practices.
- XSS protection.
- CSRF protection where applicable.
- CORS configuration.
- Login rate limiting.
- Secure file uploads.
- File-type and size validation.
- Environment variables for secrets.
- No hardcoded credentials.
- No API keys in frontend code.
- Safe error handling.
- Audit logging for important administrative operations.
- Protection against unauthorized data access.
- Proper session/token handling.

Never commit `.env`, passwords, private keys, credential reports, or sensitive data to Git.

Use synthetic student and faculty records during development unless I have authorization to use real institutional data.

For uploaded request letters and other private documents:

- Restrict access to the requester and authorized HOD.
- Do not expose public file URLs.
- Validate document formats.
- Apply upload size restrictions.
- Prevent unauthorized downloads.

---

# 10. UI/UX REQUIREMENTS

Create a modern, clean, responsive, professional college platform.

The interface should be easy to understand for students, faculty, and administrators.

Requirements:

- Consistent navigation.
- Role-specific menus.
- Responsive layouts.
- Reusable components.
- Clear forms.
- Good empty states.
- Loading indicators.
- Success and error feedback.
- Accessible colors and contrast.
- Consistent typography.
- Appropriate icons.
- Clear data tables.
- Search and filtering.
- Confirmation dialogs for destructive actions.

## 10.1 Light and dark themes

Provide:

- Light mode.
- Dark mode.
- User-selectable theme.
- Persisted theme preference.
- Optional system preference detection.

Ensure readable contrast and consistency across all components.

Do not make the UI overly complicated or cluttered.

---

# 11. FILE AND FOLDER ARCHITECTURE

Create a modular architecture.

Suggested backend structure:

backend/
- app/
  - __init__.py
  - config.py
  - extensions.py
  - models/
  - routes/
  - services/
  - schemas/
  - utils/
  - middleware/
- migrations/
- tests/
- requirements.txt
- run.py

Suggested frontend structure:

frontend/
- src/
  - assets/
  - components/
  - layouts/
  - pages/
  - features/
  - hooks/
  - services/
  - context/
  - types/
  - utils/
- public/
- package.json
- vite.config.ts

Adapt this structure to the existing repository rather than forcing a complete rewrite.

Keep module-specific code organized and reusable.

---

# 12. DEVELOPMENT PHASES

Develop the software in the following phases.

Do not skip phases or start all phases simultaneously.

## PHASE 0 – REPOSITORY INSPECTION AND PLANNING

- Inspect the existing project.
- Identify its current state.
- Review existing files.
- Identify the current technology stack.
- Identify existing database configuration.
- Identify implemented modules.
- Identify incomplete features.
- Identify errors and risks.
- Propose the final architecture.
- Create a development roadmap.
- Identify missing external information.

**Do not modify files during Phase 0.**

Present findings and wait for my approval.

## PHASE 1 – PROJECT FOUNDATION

- Set up or refine frontend and backend.
- Configure environment variables.
- Configure database connection.
- Establish API structure.
- Set up Git.
- Add basic error handling.
- Establish frontend-backend communication.
- Verify the application runs.

## PHASE 2 – DATABASE AND AUTHENTICATION

- Design core database.
- Implement user models.
- Implement authentication.
- Implement password hashing.
- Implement role-based access control.
- Implement first-login password change.
- Test protected endpoints.

## PHASE 3 – ADMIN USER MANAGEMENT

- Department management.
- Student Excel import.
- Faculty Excel import.
- Configurable column mapping.
- Validation and preview.
- Secure temporary password generation.
- Credential report.
- Account management.
- Import tests.

## PHASE 4 – DASHBOARDS AND UI FOUNDATION

- Main application layout.
- Navigation.
- Role-specific dashboards.
- Responsive components.
- Light and dark themes.
- User profile.
- Notifications layout.

## PHASE 5 – RESOURCE EXCHANGE

- Listings.
- Categories.
- Uploads.
- Requests.
- Approval.
- Status tracking.
- Testing.

## PHASE 6 – LOST AND FOUND

- Lost reports.
- Found reports.
- Claims.
- Verification.
- Resolution.
- Testing.

## PHASE 7 – RIDE SHARING AND OPENSTREETMAP

- Ride creation.
- Pickup and destination selection.
- Coordinate storage.
- OpenStreetMap integration.
- Leaflet map components.
- Driving route calculation.
- Route preview.
- Distance and estimated duration display.
- Search and filtering.
- Seat requests.
- Owner approval.
- Transaction-safe seat handling.
- Cancellation.
- History.
- Mapping failure handling.
- Testing.

Test route display, invalid coordinates, unavailable routing service, and provider usage limits.

## PHASE 8 – CAMPUS BULLETIN

Build one unified Campus Bulletin module.

Implement:

- Shared bulletin architecture.
- Notice content type.
- Event content type.
- Role permissions.
- Faculty direct publishing.
- Administrator publishing and moderation.
- College-wide event visibility.
- Google Forms registration URL.
- Optional registration deadline.
- No internal seat allocation or registration.
- Expiry dates for both notices and events.
- Backend-enforced automatic expiry.
- Archived content.
- Search and filters.
- Important notice highlighting.
- Attachments and event posters.
- In-app notifications.

Test both content types and permissions.

## PHASE 9 – COMPLAINT MANAGEMENT

- Complaint submission.
- Categories.
- Assignment.
- Status tracking.
- Staff/admin response.
- Resolution.
- Notifications.
- Testing.

## PHASE 10 – CAMPUS SERVICE BOOKING

Implement the confirmed student-to-HOD request workflow.

Features:

- Service catalogue.
- Request form.
- Formal request letter upload.
- Student request history.
- Department-based HOD resolution.
- HOD pending request dashboard.
- Letter preview and download.
- Approve and reject actions.
- Mandatory rejection reason.
- Decision timestamps.
- In-app notifications.
- Access-control tests.
- Approval and rejection tests.

Do not add tutor or principal approval stages.

## PHASE 11 – ACADEMIC RESOURCES

- Upload.
- Subject organization.
- Search.
- Download.
- Moderation.
- Testing.

## PHASE 12 – CAMPUS MAP

- Buildings.
- Floors.
- Rooms.
- SVG floor plans.
- Search.
- Highlighting.
- Admin management.
- Testing with placeholder layouts until actual plans are supplied.

## PHASE 13 – AI CAMPUS ASSISTANT

- Evaluate free hosted inference options.
- Implement safe backend integration.
- Database retrieval for notices and events.
- General question support.
- Fallback search.
- Access control.
- Testing.

## PHASE 14 – REPUTATION AND CONTRIBUTIONS

- Contribution tracking.
- Points.
- Badges.
- Moderation.
- Testing.

## PHASE 15 – ANALYTICS

- Admin analytics.
- Charts.
- Department statistics.
- Module usage.
- Complaint analytics.
- Service request analytics.
- Testing.

## PHASE 16 – NOTIFICATIONS

- Notification generation.
- Read/unread handling.
- Notification history.
- Module integration.
- Testing.

## PHASE 17 – INTEGRATION AND SECURITY TESTING

- Test all modules together.
- Test role permissions.
- Test ownership.
- Test API security.
- Test upload validation.
- Test database constraints.
- Test responsive layouts.
- Test edge cases.
- Fix integration problems.

## PHASE 18 – DEPLOYMENT AND DOCUMENTATION

- Evaluate permanently free deployment options.
- Verify database hosting limits.
- Verify backend and frontend hosting limits.
- Configure production environment.
- Secure environment variables.
- Prepare deployment instructions.
- Create project documentation.
- Prepare architecture diagrams.
- Prepare database ER diagram.
- Prepare API documentation.
- Prepare user manuals.
- Prepare testing documentation.
- Prepare final project demonstration.

Do not deploy using a paid trial or a service that silently requires billing.

---

# 13. HOW YOU MUST WORK WITH ME

I want to understand the software, not merely receive generated code.

Follow these rules.

## 13.1 One phase at a time

- Start with Phase 0.
- Do not jump to Phase 1 without approval.
- Complete one phase before moving to the next.
- Ask for approval before proceeding.

## 13.2 Explain before implementation

Before major changes:

1. Explain what we are building.
2. Explain why it is needed.
3. Explain how it works.
4. Explain which files will be created or modified.
5. Explain how the feature connects to the existing application.

## 13.3 Small implementation steps

- Break large features into manageable tasks.
- Avoid generating enormous amounts of code at once.
- Explain important functions and database relationships.
- Make incremental changes.
- Test after each meaningful change.

## 13.4 Exact terminal instructions

I use Windows PowerShell.

Whenever terminal commands are needed:

- Provide exact commands.
- Tell me which directory to open.
- Explain what each command does.
- Avoid Linux-only commands unless an alternative is supplied.
- Do not assume dependencies are installed.

## 13.5 Testing

After every meaningful implementation:

- Explain how to run it.
- Provide test instructions.
- Explain expected results.
- Help interpret errors.
- Fix issues before continuing.

## 13.6 Existing code

- Inspect files before editing.
- Preserve functioning implementation.
- Avoid replacing entire files unnecessarily.
- Explain destructive changes.
- Never delete files or database data without explicit approval.

## 13.7 Progress tracking

Maintain a project progress document containing:

- Current phase.
- Completed tasks.
- Pending tasks.
- Files created.
- Files modified.
- Database changes.
- Known issues.
- Test results.
- Decisions confirmed by the user.

Update it after each completed phase.

---

# 14. EXTERNAL INFORMATION REQUIRED

Do not invent college-specific information.

Ask me for information gradually, when the relevant phase begins.

Potential reference materials include:

1. Official college name and logo.
2. Department list.
3. Student Excel format.
4. Faculty Excel format.
5. Faculty designation list.
6. Building names.
7. Floor plans.
8. Classroom and laboratory details.
9. Resource categories and policies.
10. Lost-and-found procedures.
11. Ride-sharing pickup locations and rules.
12. Notice categories.
13. Event categories.
14. Complaint categories.
15. Campus service catalogue.
16. Academic subjects and semesters.
17. College FAQs.
18. UI reference screenshots.
19. Synthetic test data.

For Campus Service Booking, verify the department-to-HOD mapping using authorized institutional data.

For Ride Sharing, actual campus pickup points and commonly used destinations can be added when supplied.

Use synthetic records during development.

Never assume actual campus building layouts, staff assignments, institutional policies, or room information.

---

# 15. FINAL DEVELOPMENT PRINCIPLES

The final application must be:

- Modular.
- Secure.
- Maintainable.
- Responsive.
- Database-driven.
- Role-aware.
- Testable.
- Easy to extend.
- Suitable for a college major project.
- Fully usable within the approved free-tier constraints.

Prioritize working features and reliable integration over unnecessary complexity.

Do not claim a feature is complete unless it has been implemented and tested.

Do not silently make important product decisions on my behalf.

If a requirement is unclear, ask me before implementing it.

---

# 16. START NOW – PHASE 0 ONLY

Begin by inspecting my existing CampusSync repository.

Do not modify any files yet.

Your first response must contain:

1. A summary of the existing project structure.
2. The technologies currently being used.
3. The features already implemented.
4. The incomplete or missing features.
5. Any errors or architectural issues you identify.
6. A proposed architecture for the complete CampusSync application.
7. A comparison between the existing implementation and the target requirements.
8. A list of external information I need to provide.
9. A phase-by-phase implementation plan adapted to the actual repository.

Explain your findings in a way that helps me understand the project.

**STOP AFTER PHASE 0 AND WAIT FOR MY APPROVAL BEFORE MODIFYING ANY FILES.**

The goal is to build the entire CampusSync application collaboratively, carefully, and incrementally—not to generate a large amount of unverified code in one attempt.