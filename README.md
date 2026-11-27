git remote -v

git remote set-url origin https://github.com/username/new-repo.git

git remote -v

git push -u origin main

# FlowTask AI Chatbot

An enterprise-grade, retrieval-augmented workplace assistant built with **Django**, **MongoDB Atlas**, **Qdrant Vector Database**, and **Google Gemini** (with automated **Groq** failover).

The chatbot provides accurate, zero-hallucination answers regarding projects, tasks, employee attendance, leaves, workplace directories, sales bids, and milestones while strictly isolating data across tenant workspaces and protecting employee privacy.

---

## 📚 Comprehensive Documentation Index

Full documentation is organized inside the [`docs/`](docs/) directory:

1. **[System Overview & Capabilities (`docs/CHATBOT_OVERVIEW.md`)](docs/CHATBOT_OVERVIEW.md)**
   - Executive summary, core capabilities, technology stack, and business domains.
2. **[End-to-End Query Workflow (`docs/CHATBOT_WORKFLOW.md`)](docs/CHATBOT_WORKFLOW.md)**
   - Chronological step-by-step query lifecycle, sequence diagrams, intent routing, and response delivery.
3. **[MongoDB Database Architecture (`docs/DATABASE_ARCHITECTURE.md`)](docs/DATABASE_ARCHITECTURE.md)**
   - Schema definitions for collections (`users`, `boards`, `cards`, `attendancedays`, `leaverequests`, etc.), entity-relationship diagram, blocked collections, and multi-collection join patterns.
4. **[Core Module Reference (`docs/MODULE_REFERENCE.md`)](docs/MODULE_REFERENCE.md)**
   - Detailed technical reference of Django views, serializers, RAG orchestration services, and retrieval utilities.
5. **[System Architecture & Diagrams (`docs/SYSTEM_ARCHITECTURE.md`)](docs/SYSTEM_ARCHITECTURE.md)**
   - Multi-layer architectural diagrams, component interactions, security boundaries, and multi-tier caching strategy.
6. **[Developer & Setup Guide (`docs/DEVELOPER_GUIDE.md`)](docs/DEVELOPER_GUIDE.md)**
   - Prerequisites, installation, environment variables, ingestion commands, running tests, and guidelines for extending the system.

---

## 🚀 Quick Start

### 1. Environment Setup
```bash
python -m venv venv
.\venv\Scripts\activate   # Windows
# source venv/bin/activate # Linux / macOS

pip install -r requirements.txt
```

### 2. Configure Credentials (`.env`)
Copy `.env.example` to `.env` and configure:
- `MONGO_URI` & `MONGO_DATABASE`: MongoDB Atlas connection credentials.
- `QDRANT_URL` & `QDRANT_API_KEY`: Qdrant vector database endpoint.
- `GEMINI_API_KEY`: Google Gemini API key.
- `GROQ_API_KEY`: Groq API key (fallback provider).
- `JWT_SECRET`: Secret for decoding user authentication tokens.

### 3. Ingestion & Database Sync
Populate Qdrant vector embeddings and generate the schema catalog:
```bash
python manage.py ingest --full
```

### 4. Run Development Server
```bash
python manage.py runserver 
- Health probe: `GET http://localhost:8000/api/v1/health/`
- Query endpoint: `POST http://localhost:8000/api/v1/ask/`

---

## 🧪 Running Tests

```bash
pytest rag/tests.py rag/test_regressions.py
```
