# MongoDB Database Architecture & Collection Catalog

This document details the MongoDB Atlas database structure, collections, document schemas, reference mechanisms, and retrieval mappings utilized by the FlowTask Chatbot.

---

## 1. Database Overview & Design Principles

- **Database Engine:** MongoDB Atlas (Replica Set)
- **Primary Database Name:** `flowtask` (configured via `MONGO_DATABASE`)
- **Isolation Principle:** Multi-tenant workspace partitioning via `workspaceId` / `workspace` reference fields.
- **Reference Integrity:** Inter-collection relationships are maintained via 24-character hexadecimal `ObjectId` strings. The chatbot uses `relationships.py` and `schema_catalog.py` to automatically resolve IDs into human-readable display names across joins.

---

## 2. Core Collections & Schema Details

```mermaid
erDiagram
    workspaces ||--o{ workspacememberships : contains
    users ||--o{ workspacememberships : joins
    departments ||--o{ users : assigns
    departments ||--o{ boards : categorizes
    workspaces ||--o{ boards : owns
    boards ||--o{ cards : contains
    cards ||--o{ subtasks : contains
    cards }o--o{ users : assignees
    boards }o--o{ users : members
    users ||--o{ attendancedays : records
    users ||--o{ leaverequests : submits
    leavepolicies ||--o{ leavepolicyversions : versions
    boards ||--o{ milestones : tracks
    workspaces ||--o{ announcements : publishes
```

---

### Collection 1: `users`
- **Purpose:** Central employee and user directory. Stores contact details, roles, and profile information.
- **Key Fields:**
  - `_id`: Unique MongoDB ObjectId.
  - `name`, `fullName`, `firstName`, `lastName`: Employee display names.
  - `email`: Corporate email address.
  - `role`: System authorization role (e.g. `admin`, `employee`, `manager`).
  - `title`: Professional job title (e.g. "Senior Frontend Developer").
  - `department`: ObjectId referencing `departments`.
  - `lastActiveWorkspace`: ObjectId referencing the primary `workspaces`.
- **Chatbot Usage:** Used to resolve person names in user queries into user IDs for card/attendance lookups. Also used to answer directory and role inquiries.

---

### Collection 2: `boards`
- **Purpose:** Represents high-level **Projects** (the UI refers to them as Projects; stored as `boards` in MongoDB).
- **Key Fields:**
  - `_id`: Project ObjectId.
  - `name`: Project title (e.g. "Mobile App", "CRM Modernization").
  - `description`: Scope and project details.
  - `status`: Current lifecycle state (`planning`, `in_progress`, `completed`, `archived`).
  - `priority`: Urgency level (`low`, `medium`, `high`, `urgent`).
  - `projectType`: Category of work (e.g. `Inhouse`, `Client`).
  - `startDate`, `dueDate`: Milestone timestamps (UTC).
  - `members`: Array of ObjectIds referencing `users`.
  - `workspaceId`: ObjectId referencing `workspaces`.
  - `clientDetails.clientName`: Name of the external client (if applicable).
- **Chatbot Usage:** Queried when users ask about project status, team membership, deadlines, or completed initiatives.

---

### Collection 3: `cards`
- **Purpose:** Represents individual **Tasks** or actionable work items within a project.
- **Key Fields:**
  - `_id`: Task ObjectId.
  - `title`: Name/summary of the task.
  - `description`: Detailed specifications and requirements.
  - `board`: ObjectId referencing the parent project in `boards`.
  - `assignees`: Array of ObjectIds referencing assigned `users`.
  - `status`: State of work (`todo`, `in_progress`, `review`, `completed`, `done`).
  - `dueDate`: Task deadline.
  - `loggedTime`: Nested array containing employee work logs:
    - `user`: ObjectId of the employee.
    - `hours`: Decimal hours worked.
    - `date`: Timestamp of work performed.
    - `description`: Log entry comments.
  - `workspaceId`: ObjectId referencing `workspaces`.
- **Chatbot Usage:** Queried for work assignments, completed tasks, overdue items, and logged time hours.

---

### Collection 4: `attendancedays`
- **Purpose:** Daily employee attendance and clock-in/out records.
- **Key Fields:**
  - `user`: ObjectId referencing `users`.
  - `date`: Calendar date string (`YYYY-MM-DD`).
  - `presenceState`: Attendance status (`PRESENT`, `ABSENT`, `HALF_PRESENT`, `MISSING_CHECKOUT`, `NOT_STARTED`).
  - `punctualityState`: Arrival punctuality (`ON_TIME`, `LATE`, `EARLY_EXIT`).
  - `workMode`: Location mode (`OFFICE`, `WFH`).
  - `firstCheckInAt`: UTC timestamp of first punch-in (converted to IST by chatbot).
  - `lastCheckOutAt`: UTC timestamp of final punch-out.
  - `totalWorkingMinutes`: Total tracked work duration.
- **Chatbot Usage:** Queried when users ask *"Who was absent today?"*, *"Did Rohan check in on time?"*, or *"Show my attendance history for this week."*

---

### Collection 5: `leaverequests` & `leavepolicies`
- **Purpose:** Employee time-off requests, approvals, and workplace leave guidelines.
- **Key Fields (`leaverequests`):**
  - `user`: ObjectId referencing `users`.
  - `leaveType`: Categorization (e.g. `Full Leave`, `Halfday Leave`, `Short Leave`).
  - `startDate`, `endDate`: Duration of requested leave.
  - `status`: Approval state (`PENDING`, `APPROVED`, `REJECTED`, `CANCELLED`).
  - `reason`: Employee justification note.
- **Key Fields (`leavepolicyversions`):**
  - `effectiveFrom`: Version activation date.
  - `leaveTypeRules`: Array detailing monthly accruals, credit timing, and weekend handling.
- **Chatbot Usage:** Answers questions regarding employee leave applications, approval statuses, and monthly leave crediting rules.

---

### Collection 6: `salesrows`
- **Purpose:** Business development pipeline, Upwork bids, proposals, and client outreach.
- **Key Fields:**
  - `platform`: Bidding platform (e.g. `Upwork`, `LinkedIn`, `Direct`).
  - `technology`: Pitched technical stack (e.g. `Python`, `React`, `Shopify`).
  - `clientBudget`: Financial value/rate quoted.
  - `clientLocation`: Geography of client.
  - `replyFromClient`: Whether the client responded (`Yes`/`No`).
  - `monthName`: Calendar month of bid submission.
- **Chatbot Usage:** Queried for sales metrics: *"How many bids did we submit on Upwork in September?"*

---

### Collection 7: `departments`, `teams`, `holidays`, `announcements`
- **`departments`:** Company departments (`Frontend`, `Design`, `Sales`, `Shopify`, `SEO`, `Backend`).
- **`teams`:** Functional sub-teams within departments.
- **`holidays`:** Company calendar holidays (`name`, `date`, `type`).
- **`announcements`:** Official company updates (`title`, `description`, `category`, `isPinned`, `createdAt`).

---

## 3. Blocked & Excluded Collections (Security Boundary)

To prevent data exfiltration, privacy violations, or database bloat, the following collections are **strictly blacklisted** in `rag/services/mongo_service.py` and are never indexed or queried:

- `activities`, `auditlogs`, `superadminauditlogs`, `salesactivitylogs` (raw audit event streams).
- `trackingscreenshots`, `trackingcaptureanchors`, `trackingcaptureleases` (ephemeral desktop monitoring data).
- `attendanceevents`, `activityintervals` (sub-minute raw biometric punches).
- `refreshsessions`, `_migrations`, `chatsyncoutboxes`, `attachmentquarantines`.

---

## 4. Multi-Collection Relationship Resolution Example

**Scenario:** A user asks: *"What tasks is Rohan working on in the CRM project?"*

```mermaid
flowchart LR
    Q["Query: 'What tasks is Rohan working on in the CRM project?'"] --> U["1. Lookup 'Rohan' in db.users\n-> Returns ObjectId('65a1...')"]
    Q --> B["2. Lookup 'CRM' in db.boards\n-> Returns ObjectId('65b2...')"]
    U --> C["3. Query db.cards:\n{ 'assignees': ObjectId('65a1...'), 'board': ObjectId('65b2...') }"]
    B --> C
    C --> R["4. Return Matching Tasks\n-> ['Design Lead Schema', 'Setup Webhooks']"]
    R --> LLM["5. Pass to Gemini for Grounded Natural Response"]
```

The system resolves entities in two stages:
1. Translates human names (*"Rohan"*, *"CRM"*) to their canonical MongoDB ObjectIds.
2. Executes a targeted join query on `cards` using the resolved foreign keys, ensuring zero cross-tenant contamination.
