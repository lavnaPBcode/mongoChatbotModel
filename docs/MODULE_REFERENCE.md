# Core Module Reference & Code Guide

This document catalogs the primary modules within the `rag/` application, describing their responsibilities, primary classes, key functions, inputs, outputs, and dependencies.

---

## 1. Presentation & HTTP Dispatchers

### `rag/api_views.py`
- **Responsibility:** Handles DRF API requests, validates inputs using serializers, enforces throttling and permissions, and returns standardized JSON responses.
- **Key Classes & Methods:**
  - `AskView(APIView)`: Main chat endpoint (`POST /api/v1/ask/`). Validates token scope, initializes session state, executes `rag_service.ask()`, saves chat exchanges, and invokes async Mem0 memory updates.
  - `HealthView(APIView)`: System diagnostic probe (`GET /api/v1/health/`).
  - `ChatListView(APIView)`: Lists historical conversation sessions for the authenticated user.
  - `ChatDetailView(APIView)`: Fetches complete message history and citations for a specific `session_id`.
  - `ChatRenameView(APIView)` / `ChatDeleteView(APIView)`: Renames or purges a conversation session.
  - `SearchView(APIView)`: Direct semantic document search endpoint without LLM chat synthesis.
- **Dependencies:** `rag_service`, `chat_memory`, `mem0_memory`, `api_serializers`, `authorization_service`.

### `rag/api_serializers.py`
- **Responsibility:** Data validation, payload typing, and sanitation for incoming HTTP requests.
- **Key Classes:**
  - `AskRequestSerializer`: Validates `question` (2–500 chars), `session_id`, `top_k`, `hops`, `edit_index`, and `history`.
  - `SearchRequestSerializer`: Validates raw query string and collection filters.
  - `ChatRenameRequestSerializer`: Validates updated conversation title.

### `rag/middleware.py`
- **Responsibility:** Request logging and performance auditing.
- **Key Functions:**
  - `request_log_middleware`: Tracks request duration in milliseconds and logs `METHOD PATH -> STATUS in X ms` for all non-static API calls.

---

## 2. Core Orchestration & AI Engine

### `rag/services/rag_service.py`
- **Responsibility:** The central orchestration engine of the RAG pipeline. Manages question validation, safety checks, multi-modal routing (fast paths vs. structured plans vs. semantic search), and grounded response assembly.
- **Key Functions:**
  - `ask(...)`: Coordinates the entire query pipeline.
  - `check_self_identity(question, scope)`: Direct resolution of user name, email, or role from verified tokens without database queries.
  - `check_conversational(question)`: Fast canned responses for greetings, thanks, and goodbyes.
  - `build_context(main_groups, related_groups)`: Formats retrieved document chunks under character budgets (`MAX_CONTEXT_CHARS`) with explicit truncation notices.
- **Dependencies:** `authorization_service`, `structured_query`, `retrieval`, `llm_service`, `chat_memory`, `mem0_memory`, `cache_service`.

### `rag/services/llm_service.py`
- **Responsibility:** Interfaces with **Google Gemini** and **Groq** via OpenAI-compatible endpoints. Enforces the strict Zero-Hallucination prompt and handles model failovers.
- **Key Constants & Functions:**
  - `SYSTEM_PROMPT`: Strict system prompt instructing the model to ground answers in verified records, convert timestamps to IST, and avoid mentioning internal storage terms like "database" or "collection".
  - `generate(prompt, temperature=0.0)`: Invokes Gemini API to generate the final response. Fails over to Groq if Gemini returns an error or times out.
  - `plan_query(prompt)`: Calls the LLM to convert a complex listing/counting question into a JSON query plan.

### `rag/services/authorization_service.py`
- **Responsibility:** Implements Role-Based Access Control (RBAC), anti-OSINT protection, and multi-tenant workspace scoping.
- **Key Classes & Functions:**
  - `AccessScope`: Dataclass storing `user_id`, `is_admin`, `workspace_id`, `user_name`, and `user_role`.
  - `resolve_scope(user_id, email, workspace_id)`: Verifies user existence, role, and workspace membership against MongoDB.
  - `mentions_another_user(question, user_id, current_user_name)`: Detects if a non-admin is attempting to probe another team member's private data, raising `AuthorizationError`.

---

## 3. Database & Retrieval Engines

### `rag/services/mongo_service.py`
- **Responsibility:** Centralized MongoDB Atlas connection pooling, client management, and collection exclusion enforcement.
- **Key Functions:**
  - `get_db()`: Returns the configured PyMongo database client (`flowtask`).
  - `list_collections()`: Discovers available collections dynamically, filtering out blocked audit/system tables.
  - `ping()`: Performs `admin.command('ping')` for health monitoring.

### `rag/services/structured_query.py`
- **Responsibility:** Deterministic aggregation engine for exact counts, lists, personal work inquiries, and multi-collection joins.
- **Key Functions:**
  - `try_current_user_work(...)`: Resolves queries about a user's own tasks, completed work, and projects directly from `db.cards`.
  - `try_structured(...)`: Takes an LLM-generated JSON plan, validates it using Pydantic, executes MongoDB queries, and returns an `ExactResult`.
- **Dependencies:** `schema_catalog`, `mongo_service`, `relationships`, `document_converter`.

### `rag/services/retrieval.py`
- **Responsibility:** Hybrid retrieval engine combining vector embeddings, keyword search, and multi-hop graph expansion.
- **Key Functions:**
  - `search(query, top_k, collections, scope)`: Computes query vector via FastEmbed, queries Qdrant for semantic similarity, queries MongoDB for text matches, and fuses results using Reciprocal Rank Fusion (RRF).
  - `expand(hits, hops)`: Traverses forward and reverse entity relationships (e.g. Card $\rightarrow$ Board, Board $\rightarrow$ Members) to enrich context.
- **Dependencies:** `embedding_service`, `embedding_store`, `keyword_search`, `vector_index`.

### `rag/services/embedding_store.py`
- **Responsibility:** Manages vector storage and payload indexing in **Qdrant**.
- **Key Functions:**
  - `ensure_collection(dimension)`: Creates or verifies the Qdrant collection with cosine distance.
  - `vector_search(vector, limit, allowed_ids)`: Executes vector similarity search in Qdrant with tenant payload filtering.
  - `upsert_batch(points)`: Writes vector chunks and searchable payloads to Qdrant.

---

## 4. Memory, Session & Support Services

### `rag/services/chat_memory.py`
- **Responsibility:** Manages persistent conversation threads and messages in the relational Django database (`db.sqlite3` / PostgreSQL).
- **Key Functions:**
  - `get_session(request, session_id)`: Fetches or initializes a `ChatSession`.
  - `save_exchange(request, session, question, answer, sources)`: Commits user and bot messages with source citations.
  - `get_state(session_id)`: Retrieves the last 10 turns formatted as conversation context.

### `rag/services/mem0_memory.py`
- **Responsibility:** Asynchronous long-term user entity memory integration using Mem0.
- **Key Functions:**
  - `add_async(question, answer, user_id, workspace_id)`: Dispatches a background thread to store facts or preferences learned during the conversation.
  - `search(question, user_id, workspace_id)`: Retrieves semantic memories to personalize responses across sessions.

### `rag/services/cache_service.py`
- **Responsibility:** Thread-safe in-memory caching with Time-To-Live (TTL).
- **Key Classes:**
  - `TTLCache`: Dict-like cache with entry expiration used for `_answer_cache`, `_plans`, and `_name_ids`.
