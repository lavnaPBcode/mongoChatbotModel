# End-to-End Chatbot Execution Workflow

This document traces the complete chronological lifecycle of a user query: from the moment the user types a question in the frontend interface to the delivery of the final AI-generated response.

---

## 1. Complete Chronological Flow Overview

```mermaid
sequenceDiagram
    autonumber
    actor User as User (Browser/App)
    participant Front as Frontend Client
    participant DRF as Django API (AskView)
    participant Auth as authorization_service
    participant RAG as rag_service
    participant Guard as action_guard
    participant Memory as chat_memory / Mem0
    participant Planner as structured_query / Catalog
    participant Hybrid as retrieval (RRF & Hops)
    participant Mongo as MongoDB Atlas
    participant Qdrant as Qdrant Vector DB
    participant LLM as Google Gemini / Groq

    User->>Front: Types question & hits Enter
    Front->>DRF: POST /api/v1/ask/ (question, session_id, JWT)
    DRF->>Auth: Validate JWT token, user identity & workspace scope
    Auth-->>DRF: Scope resolved (user_id, role, is_admin, workspace_id)
    
    DRF->>RAG: ask(question, session_id, resolved_scope, history)
    RAG->>Guard: Scan prompt for prompt injection & security risks
    alt Dangerous prompt detected
        Guard-->>RAG: Safety warning triggered
        RAG-->>DRF: Blocked response
        DRF-->>Front: Display safety notice
    end

    RAG->>RAG: Fast-Path checks (Self-identity, Greetings, Ordinal follow-ups)
    RAG->>Auth: Anti-OSINT check: is non-admin asking about another user?
    alt Unauthorized access
        Auth-->>RAG: Raise AuthorizationError
        RAG-->>DRF: 403 Forbidden response
    end

    RAG->>Memory: Load prior turns from Django DB & retrieve Mem0 context
    
    alt Personal Work Intent ("my tasks", "what did I finish")
        RAG->>Planner: try_current_user_work(query, scope)
        Planner->>Mongo: Find cards where assignees == user_id
        Mongo-->>Planner: Matching task & board records
        Planner->>LLM: Synthesize personalized summary
        LLM-->>RAG: Grounded response
    else List / Count / Structured Intent ("how many bids", "all projects", "attendance")
        RAG->>Planner: try_structured(query, scope)
        Planner->>LLM: Generate JSON Query Plan (Pydantic validated)
        LLM-->>Planner: {"collection": "salesrows", "operation": "count", ...}
        Planner->>Mongo: Execute count_documents() / aggregate()
        Mongo-->>Planner: Exact dataset count & documents
        Planner->>LLM: Synthesize formatted answer
        LLM-->>RAG: Grounded response
    else Open-ended / Semantic Intent
        RAG->>Hybrid: search(query, top_k, scope)
        Hybrid->>Qdrant: Dense vector similarity search (FastEmbed vector)
        Hybrid->>Mongo: Keyword text search ($text)
        Hybrid->>Hybrid: Reciprocal Rank Fusion (RRF)
        Hybrid->>Qdrant: Multi-hop graph expansion (forward & reverse relationships)
        Hybrid-->>RAG: Top ranked document chunks & citations
        RAG->>LLM: generate(system_prompt, context, history, question)
        LLM-->>RAG: Grounded natural language answer
    end

    RAG->>Memory: Save exchange (user message, bot answer, citations) to Django DB
    RAG->>Memory: Async add exchange to Mem0 memory
    RAG-->>DRF: JSON payload (answer, sources, session_id, timings)
    DRF-->>Front: HTTP 200 OK
    Front-->>User: Render message with markdown formatting & citations
```

---

## 2. Step-by-Step Execution Lifecycle

### Step 1: User Submission & Frontend Transmission
- The user types a message into the frontend chat interface.
- The client constructs an HTTP `POST` request to `/api/v1/ask/` with:
  ```json
  {
    "question": "What tasks are assigned to Shubham in the Mobile App project?",
    "session_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "history": []
  }
  ```
- The frontend includes the user's JWT authorization header: `Authorization: Bearer <token>`.

### Step 2: Django Routing, Middleware & Serialization
- **Logging Middleware (`rag/middleware.py`):** Captures incoming request start time, endpoint path, and client IP.
- **URL Routing (`rag/urls.py`):** Directs the request to `api_views.AskView`.
- **Validation (`rag/api_serializers.py`):** `AskRequestSerializer` verifies:
  - `question` length is between 2 and 500 characters.
  - `session_id` matches valid UUID format.
  - `top_k` and `hops` are integers within acceptable ranges.

### Step 3: Authentication & Scope Resolution (`authorization_service.py`)
- The backend inspects the JWT:
  - Extracts `user_id`, `email`, and `workspace_id`.
  - Verifies the user against MongoDB `db.users`.
  - Determines role: Admin vs. Standard Employee.
  - Verifies workspace membership in `db.workspacememberships`.
- Returns an immutable `AccessScope` object containing permission boundaries.

### Step 4: Safety Guards & Fast Paths (`rag_service.py`)
1. **Prompt Injection & Leak Protection (`action_guard.py`):** Checks for prompt manipulation attempts or unauthorized command bypasses.
2. **Self-Identity Fast-Path (`check_self_identity`):** If the user asks *"Who am I?"* or *"What is my role?"*, the answer is returned directly from the verified `AccessScope` without running database queries or calling the LLM.
3. **Conversational Fast-Path (`check_conversational`):** Standard greetings (*"Hello"*, *"Good morning"*, *"Thanks"*) receive instant canned responses (0ms LLM latency).
4. **Anti-OSINT Privacy Guard (`mentions_another_user`):**
   - If a non-admin employee asks about another employee's private attributes (e.g., *"What is John's salary/attendance/leaves?"*), the query is blocked immediately with an `AuthorizationError`.

### Step 5: Conversation Memory & Query Normalization
1. **Chat Memory (`chat_memory.py`):** Retrieves the last 10 turns (up to 24,000 characters) for context grounding.
2. **Entity Memory (`mem0_memory.py`):** Fetches persistent semantic user memories asynchronously.
3. **Query Normalization (`query_correction.py`):** Corrects spelling errors, removes leading greetings, and expands domain-specific terms.

### Step 6: Query Routing (Dual Retrieval Engine)

The system determines the appropriate execution strategy:

#### Path A: Personal Work Intent (`try_current_user_work`)
- Triggered by queries like: *"my tasks"*, *"what did I finish this week"*, *"my active projects"*.
- Directly queries MongoDB `db.cards` where `assignees` contains the user's ObjectId.
- Formats tasks and projects into an exact structured response and calls Gemini to synthesize a natural summary.

#### Path B: Structured Query Planning (`structured_query.py`)
- Triggered by listing, counting, or filtering questions (*"how many bids on Upwork"*, *"list all departments"*, *"attendance on 2026-11-20"*).
- The LLM receives the **Schema Catalog** (`schema_catalog.py`) and returns a validated JSON plan:
  ```json
  {
    "collection": "salesrows",
    "operation": "count",
    "filters": [{"field": "platform", "op": "contains", "value": "Upwork"}]
  }
  ```
- The plan is strictly validated with Pydantic. If valid, it executes `count_documents()` or `find()` in MongoDB Atlas.

#### Path C: Semantic Hybrid Retrieval & Multi-Hop Expansion (`retrieval.py`)
- For open-ended workplace inquiries:
  1. **Vector Embedding:** FastEmbed generates a 384-dimensional query vector.
  2. **Qdrant Search:** Qdrant retrieves the nearest document chunks.
  3. **MongoDB Text Search:** MongoDB `$text` index executes keyword matching.
  4. **Reciprocal Rank Fusion (RRF):** Merges vector and keyword hits into a single ranked list.
  5. **Multi-Hop Expansion:** Follows entity links forward (e.g. Card $\rightarrow$ Board) and reverse (e.g. User $\leftarrow$ Assigned Cards).

### Step 7: Grounded LLM Response Synthesis (`llm_service.py`)
- The assembled context, conversation history, and user question are wrapped in the strict **Zero-Hallucination System Prompt**.
- **Gemini 3.5 Flash** executes the inference.
- If Gemini fails (rate limit, timeout, 5xx error), the request fails over seamlessly to **Groq**.
- The model outputs the final answer adhering to tone rules (never mentioning "database" or "collection").

### Step 8: Persistence & Client Response Delivery
- The exchange is saved to the SQLite/Postgres `ChatMessage` table with citation metadata.
- An asynchronous thread updates Mem0 with user preferences or facts learned.
- The API returns the response payload:
  ```json
  {
    "question": "What tasks are assigned to Shubham?",
    "answer": "Shubham has 3 tasks assigned under the Mobile App project: ...",
    "sources": [
      {"collection": "cards", "document_id": "6745...", "name": "API Integration"}
    ],
    "session_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "timings_ms": {"total": 842, "llm": 610, "db": 45}
  }
  ```
- The frontend renders the markdown text and displays clickable source pills.
