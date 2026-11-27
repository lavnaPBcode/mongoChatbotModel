# FlowTask AI Chatbot: System Overview & Architecture

## 1. Executive Summary & Purpose

The **FlowTask AI Chatbot** is an enterprise-grade workplace intelligence and Retrieval-Augmented Generation (RAG) assistant built on top of **Django (WSGI/ASGI)**, **MongoDB Atlas**, **Qdrant Vector Database**, and **Google Gemini LLM** (with automatic fallback to **Groq/LLaMA**).

The system serves team members, managers, and administrators by answering domain-specific inquiries about:
- **Assigned Tasks and Projects:** Progress, assignees, priorities, and deadlines across task boards.
- **Attendance & Punctuality:** Daily check-ins, check-outs, presence status, work modes (Office/WFH), and late marks.
- **Leave Applications & Policies:** Monthly leave credit rules, leave requests, approval status, and time-off tracking.
- **Workplace Directories & Teams:** Employees, departments, team groupings, roles, and company-wide announcements.
- **Milestones & Sales Tracking:** Bids, client proposals, budgets, deliverables, and payment milestones.

The primary design principle is **Zero-Hallucination Grounding**: the assistant answers strictly using facts verified from the database and structured catalog, enforcing tenant workspace boundaries and role-based privacy (non-admins cannot access other employees' private records).

---

## 2. High-Level System Architecture

The following diagram illustrates the major architectural boundaries and external integrations of the system:

```mermaid
graph TB
    subgraph ClientLayer ["Client Layer"]
        Frontend["Web / Mobile Frontend (React/Next.js)"]
        TokenAuth["User / Guest JWT Authentication"]
    end

    subgraph APILayer ["Django REST Framework Layer"]
        Routing["URL Dispatcher (/api/v1/ask/, /api/v1/chats/)"]
        AuthService["authorization_service (RBAC & Workspace Scope)"]
        Guard["action_guard (Injection & Leak Protection)"]
        SessionMgr["chat_memory (Django ORM Session State)"]
    end

    subgraph CoreEngine ["RAG & Query Routing Engine (rag_service)"]
        QueryNorm["Query Normalization & Spell Correction"]
        IntentRouter{"Intent Classifier & Router"}
        PersonalWork["Direct Mongo Executor (try_current_user_work)"]
        Planner["Structured Query Planner (LLM JSON Planner)"]
        HybridSearch["Hybrid Retrieval Engine (Vector + Mongo Text RRF)"]
    end

    subgraph DataStores ["Data & Memory Layer"]
        MongoDB[("MongoDB Atlas (Business Source of Truth)")]
        Qdrant[("Qdrant Vector DB (Chunk Embeddings & Payloads)")]
        SQLite[("Django DB / SQLite (Chat Sessions & Messages)")]
        Mem0[("Mem0 User Memory (Async Semantic History)")]
    end

    subgraph AIServices ["AI & Embedding Providers"]
        FastEmbed["FastEmbed (all-MiniLM-L6-v2)"]
        GeminiAPI["Google Gemini 3.5 / 2.5 API"]
        GroqAPI["Groq LLaMA Fallback API"]
    end

    Frontend -->|POST JSON with JWT| Routing
    Routing --> AuthService
    AuthService --> Guard
    Guard --> SessionMgr
    SessionMgr --> IntentRouter

    IntentRouter -->|Personal tasks/projects| PersonalWork
    IntentRouter -->|Lists, counts, multi-collection| Planner
    IntentRouter -->|Semantic knowledge/freeform| HybridSearch

    PersonalWork --> MongoDB
    Planner --> MongoDB
    HybridSearch --> FastEmbed
    FastEmbed --> Qdrant
    HybridSearch --> MongoDB

    PersonalWork --> GeminiAPI
    Planner --> GeminiAPI
    HybridSearch --> GeminiAPI
    GeminiAPI -.->|Failover| GroqAPI

    SessionMgr --> SQLite
    SessionMgr --> Mem0
```

---

## 3. Technology Stack & Key Libraries

| Component | Technology | Role & Purpose |
| :--- | :--- | :--- |
| **Backend Framework** | Django 4.x / Django REST Framework | HTTP routing, serialization, session management, middleware, and management commands. |
| **Primary Database** | MongoDB Atlas (PyMongo) | Source-of-truth document store for employees, boards, cards, attendance, leaves, and milestones. |
| **Vector Database** | Qdrant Cloud / Local Qdrant | Dense vector search for 384-dimensional chunk embeddings and keyword payload filtering. |
| **Chat Session DB** | SQLite / PostgreSQL (dj-database-url) | Stores chat threads, user message history, bot replies, and RAG citations. |
| **Primary LLM** | Google Gemini (`gemini-3.5-flash-lite`) | Natural language understanding, query planning, and grounded answer synthesis. |
| **Fallback LLM** | Groq (`openai/gpt-oss-120b` or LLaMA) | Automated failover if Gemini encounters rate limits, downtime, or timeouts. |
| **Embeddings** | FastEmbed (`sentence-transformers/all-MiniLM-L6-v2`) | Local CPU embedding generation (384 dimensions) for zero-cost, low-latency ingestion and search. |
| **User Memory** | Mem0 Platform (`mem0ai`) | Asynchronous cross-turn entity memory stored per user and workspace. |
| **CORS & Security** | `django-cors-headers`, JWT Auth | Secure origin restrictions and token scope validation across requests. |

---

## 4. Key Functional Capabilities

1. **Dual-Mode Query Execution:**
   - **Structured Query Execution:** Questions asking for aggregations, counts, lists, status checks, attendance, or timesheets are executed via exact, deterministic MongoDB aggregation queries generated by the LLM planner or specialized Python handlers.
   - **Semantic RAG Execution:** Open-ended, descriptive, or unstructured questions are retrieved via Reciprocal Rank Fusion (RRF) combining dense vector similarity and MongoDB `$text` search, followed by graph relationship traversal.

2. **Enterprise Multi-Tenancy & Workspace Isolation:**
   - Every user belongs to one or more workspaces. All queries, vector searches, and document retrievals are strictly filtered by `workspace_id`. Cross-tenant data leaks are mathematically impossible at the database query level.

3. **Strict Privacy & Anti-OSINT Protection:**
   - Non-admin users are restricted to viewing only their own private logs (e.g., personal timesheets, personal attendance punches, personal leave balance).
   - If a non-admin attempts to query another employee's private details, `authorization_service.mentions_another_user` rejects the query before any database operation is performed.

4. **Zero-Hallucination Guardrails:**
   - The LLM is explicitly forbidden from assuming or extrapolating missing fields.
   - When data does not exist in the database, the system outputs a standardized refusal or asks for specific clarification instead of generating plausible-sounding hallucinations.

5. **general - specific questions:**

"Show Mohit Gahlyan's remaining leaves"
"Show remaining leaves for Tisha Grover"
"How many short leaves do I have remaining?"
"List employee leave quota balances"
"Who has the most approved leave days?"
"Check Anil Bansal's leave status"
"List all approved leave requests"

Attendance & Punch Records

"Who is present today?"
"Show attendance for today"
"Who is late today?"
"Check Sanjana's attendance"
"Who is on leave today?"
"List employees with half-day attendance"

Tasks, Projects & Teams

"Who is working on Project X?"
"List assignees for Task Y"
"List team members in the Project Flow task"

Employee & Department Info

"List all employees in Frontend"
"Find employees by department"
"List all employees in Stark Edge"

Logged Information

"Help me find information"
"Ask about team members"
"Query active projects"
"Show logged time of Vikas in Chatbot"
"Search for sales leads"

Specific Person Lookup

"Who is Mohit Gahlyan?"
"Find employee by email"
"List users with name X"

Leave-Specific Patterns

"Leaves of Mohit in September"
"Mohit's leaves"
"Anil Bansal's leave requests"
"Who is on leave?"
"Leave balance for Tisha"
"Full-day leave quota"

General & Greeting


"Hi"
"Hello"
"How are you?"