# Doctor Chat API

Medical exam chat API built with FastAPI, LangChain, and OpenAI. Users upload PDFs of medical exams, then chat about their contents. The assistant explains parameters educationally without providing diagnoses.

The app supports two pluggable backends selected via environment variables:
- **MongoDB + Local File System** ⭐ (recommended, default in Docker)
- **DynamoDB + S3** (AWS/legacy)

## Commands

```bash
# Install (includes dev dependencies)
pip install -e .[dev]

# Run development server
uvicorn app.main:app --reload

# Run full stack with Docker Compose (production-like, port 8001)
docker-compose up -d --build

# Tests
pytest                      # run all tests
pytest tests/test_health.py # run single file
pytest -k test_health       # run by name pattern

# Linting and formatting
ruff check .                # lint
ruff check . --fix          # lint with auto-fix
black .                     # format
```

## Architecture

```
app/
├── main.py              # FastAPI app entry point, mounts routers
├── config.py            # Pydantic Settings with env vars (cached via @lru_cache)
├── api/
│   ├── chat.py          # POST /chat - LangChain conversation with history + streaming
│   └── documents.py     # POST /documents/upload - PDF ingestion
└── services/
    ├── factories/        # Backend selection: create_document_store(), create_conversation_store(), etc.
    ├── protocols/        # Protocol interfaces: DocumentStoreProtocol, ConversationStoreProtocol, etc.
    ├── mongodb/          # MongoDB implementations (MongoDocumentStore, MongoConversationStore, etc.)
    ├── local/            # LocalStorage: file system backend for PDFs (./uploads/)
    └── aws/              # DynamoDB + S3 implementations (legacy)
```

**Request flow:**
1. `POST /documents/upload` → parses PDF with pypdf, hashes content (SHA-256) for deduplication, stores file via storage backend and metadata/text via database backend, returns `conversation_id`
2. `POST /chat` → loads document text and conversation history, builds LangChain prompt chain, invokes OpenAI model, persists turn to database backend

## Key Conventions

- **Backend selection via factories**: Always use `create_document_store()`, `create_conversation_store()`, `create_conversation_meta_store()` from `app.services.factories` — never instantiate backends directly in endpoints
- **Protocol-first design**: New backend implementations must satisfy the Protocol classes in `app/services/protocols/`
- **Async with sync clients**: All blocking I/O (boto3, pymongo sync ops) is wrapped with `anyio.to_thread.run_sync()` to avoid blocking the event loop; Motor (async MongoDB) is used directly with `await`
- **Dependency injection**: Use `Depends(get_settings)` for configuration in endpoints; store instances are created inside endpoint functions (not at import time)
- **Streaming support**: Chat endpoint supports `stream: true` — returns `StreamingResponse` with `media_type="text/plain"`, persists the full turn after streaming completes
- **System prompt location**: The medical assistant prompt is `BASE_SYSTEM_PROMPT` in `app/api/chat.py` — it enforces educational-only responses without diagnoses; the document text is injected as a human message with `{document_context}`
- **Deduplication**: Documents are identified by SHA-256 hash of content; re-uploading the same PDF reuses the existing record (upsert)

## Configuration

All settings via environment variables. Key ones (see `.env.example` and `.env.docker.example`):

| Variable | Default | Description |
|---|---|---|
| `DATABASE_BACKEND` | `dynamodb` | `mongodb` or `dynamodb` |
| `STORAGE_BACKEND` | `aws` | `local` or `aws` |
| `OPENAI_API_KEY` | — | Required for `/chat` |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model name |
| `TEMPERATURE` | `0.2` | Model temperature (0.0–2.0) |
| `MONGODB_URI` | `mongodb://localhost:27017` | Used when `DATABASE_BACKEND=mongodb` |
| `MONGODB_DATABASE` | `doctor_app` | MongoDB database name |
| `LOCAL_STORAGE_PATH` | `./uploads` | Used when `STORAGE_BACKEND=local` |
| `DYNAMODB_*` | see config.py | Used when `DATABASE_BACKEND=dynamodb` |
| `S3_BUCKET` / `S3_ENDPOINT_URL` | see config.py | Used when `STORAGE_BACKEND=aws` |

Dev uses `.env`; Docker Compose uses `.env.docker` (MongoDB URI points to `mongo` service, storage path to `/app/uploads`).
