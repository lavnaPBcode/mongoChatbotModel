# Developer Guide: Setup, Configuration & Extension

This guide covers local environment setup, configuration options, running tests, database ingestion, and best practices for extending the chatbot.

---

## 1. Prerequisites & Environment Setup

- **Python Version:** Python 3.10 or 3.11 (configured in `.python-version`)
- **Primary Database:** MongoDB Atlas cluster with network access enabled
- **Vector Database:** Qdrant Cloud cluster or local embedded Qdrant
- **LLM API Keys:** Google Gemini API Key (primary) and Groq API Key (fallback)

### Installation Steps

1. **Clone the repository and create a virtual environment:**
   ```bash
   cd mongoChatbotModel
   python -m venv venv
   .\venv\Scripts\activate   # Windows
   # source venv/bin/activate # Linux / macOS
   ```

2. **Install dependencies:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. **Configure Environment Variables (`.env`):**
   Copy `.env.example` to `.env` and fill in your connection credentials:
   ```env
   # --- MongoDB Atlas ---
   MONGO_URI=mongodb+srv://<user>:<password>@cluster0.mongodb.net/flowtask
   MONGO_DATABASE=flowtask

   # --- Qdrant Vector Storage ---
   QDRANT_URL=https://<your-qdrant-cluster-url>.qdrant.io
   QDRANT_API_KEY=<your-qdrant-api-key>
   QDRANT_COLLECTION=rag_chunks

   # --- Google Gemini LLM ---
   LLM_PROVIDER=gemini
   LLM_MODEL=gemini-3.5-flash-lite
   GEMINI_API_KEY=<your-google-ai-studio-key>

   # --- Groq Fallback LLM ---
   LLM_FALLBACK_PROVIDER=groq
   LLM_FALLBACK_MODEL=openai/gpt-oss-120b
   GROQ_API_KEY=<your-groq-api-key>

   # --- Embeddings ---
   EMBEDDING_PROVIDER=local
   EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2

   # --- Security & JWT ---
   JWT_SECRET=your-secure-jwt-secret-key
   DJANGO_SECRET_KEY=django-secure-key-here
   DJANGO_DEBUG=True
   ```

4. **Initialize Django Database Migrations:**
   ```bash
   python manage.py migrate
   ```

---

## 2. Document Ingestion Pipeline

To populate Qdrant vector storage and build the schema catalog from MongoDB Atlas:

```bash
# Ingest all MongoDB collections into Qdrant and build catalog.json:
python manage.py ingest --full

# Incremental update (ingests only modified records since last run):
python manage.py ingest
```

### What Ingestion Does:
1. Samples collections from MongoDB Atlas.
2. Builds `vector_store/catalog.json` describing collection fields and references.
3. Converts documents to searchable chunks via `document_converter.py`.
4. Embeds chunks using FastEmbed (`all-MiniLM-L6-v2`).
5. Upserts points into the Qdrant `rag_chunks` collection.

---

## 3. Running the Server

Start the Django development server:
```bash
python manage.py runserver 0.0.0.0:8000
```
- API Base: `http://localhost:8000/api/v1/`
- Health Probe: `http://localhost:8000/api/v1/health/`
- Ask Endpoint: `http://localhost:8000/api/v1/ask/`

---

## 4. Running Tests & Quality Verification

Run the comprehensive regression and integration test suite:

```bash
# Run full test suite with pytest:
pytest rag/tests.py rag/test_regressions.py

# Run specific regression suite with Django test runner:
python manage.py test rag.test_regressions
```

---

## 5. How to Extend the System

### Adding a New MongoDB Collection to the Chatbot
1. Ensure the collection is not listed in `ALWAYS_BLOCKED_COLLECTIONS` in `rag/services/mongo_service.py`.
2. Add custom name resolution fields to `NAME_FIELDS` in `rag/services/document_converter.py` if the collection uses non-standard display attributes (e.g. `clientName` instead of `name`).
3. If the collection requires specialized structured query handling, define its action schema in `rag/services/llm_service.py` (`PLANNER_PROMPT`) and add an execution branch in `rag/services/structured_query.py`.
4. Re-run ingestion:
   ```bash
   python manage.py ingest --full
   ```

### Tuning LLM Prompts & Guardrails
- **Tone & Persona Rules:** Edit `SYSTEM_PROMPT` in `rag/services/llm_service.py`. Ensure zero-hallucination rules and IST timestamp conversions remain strictly enforced.
- **Safety & Injection Filters:** Edit `rag/services/action_guard.py` to add regex patterns blocking newly identified prompt injection vectors or data leakage patterns.
