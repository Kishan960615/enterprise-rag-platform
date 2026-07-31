# AtlasRAG

**Evidence-first enterprise knowledge retrieval with secure document ingestion, pgvector search, citations, and streaming chat.**

[![CI](https://github.com/Kishan960615/enterprise-rag-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Kishan960615/enterprise-rag-platform/actions)
[![License](https://img.shields.io/badge/license-Apache--2.0-365f91)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.12-365f91)](backend/pyproject.toml)
[![React](https://img.shields.io/badge/react-19-365f91)](frontend/package.json)

AtlasRAG is a self-hostable Retrieval-Augmented Generation platform designed to demonstrate the complete production AI application lifecycle. It accepts enterprise documents, extracts and chunks their content, generates embeddings, stores vectors in PostgreSQL, retrieves authorized evidence, and streams answers with inspectable citations.

![AtlasRAG product walkthrough](docs/assets/atlasrag-demo.gif)

It is intentionally more than a “chat with PDF” demo:

- Workspace-scoped identity and role-based access
- Rotating opaque refresh tokens with reuse detection
- PDF, DOCX, Markdown, TXT, and HTML ingestion
- Durable asynchronous ingestion with a transactional outbox, Celery, and Redis
- Deterministic local embeddings for zero-cost development
- OpenAI-compatible hosted model adapters
- Hybrid PostgreSQL full-text and pgvector search with Reciprocal Rank Fusion
- Citation-grounded Server-Sent Events chat
- Audit history and persisted retrieval traces
- Source inspection and retrieval-mode controls
- Typed FastAPI and React/TypeScript applications
- Docker Compose, migrations, tests, CI, and security scanning

> AtlasRAG answers can be incomplete or incorrect. Verify high-impact decisions against the cited source.

## Verified quality snapshot

The checked-in deterministic evaluation corpus runs without paid APIs and currently
reports:

| Metric | Result |
| --- | ---: |
| Retrieval Hit@1 | 100.0% |
| Mean Reciprocal Rank | 1.000 |
| Citation accuracy | 100.0% |
| Answer term coverage | 100.0% |
| Out-of-scope refusal accuracy | 100.0% |

See the complete, reproducible [RAG evaluation report](docs/EVALUATION.md). These
numbers describe the seven-case showcase corpus—not arbitrary enterprise data.

## Architecture

```mermaid
flowchart LR
    User["Knowledge worker"] --> Web["React workspace"]
    Web --> API["FastAPI API"]
    API --> DB["PostgreSQL + pgvector"]
    API --> Redis["Redis"]
    API --> Storage["Private object storage"]
    DB --> Outbox["Transactional outbox"]
    Scheduler["Celery beat"] --> Outbox
    Outbox --> Redis
    Redis --> Worker["Celery worker"]
    Worker --> Storage
    Worker --> DB
    Worker --> Embed["Embedding provider"]
    API --> LLM["LLM provider"]
```

The backend is a modular monolith. Routes enforce authentication and workspace authorization, application services coordinate use cases, and provider-specific implementations are isolated behind small interfaces.

## Product tour

### Citation-grounded answers

AtlasRAG streams an evidence-bound answer while exposing the exact source excerpts
used during generation.

![Citation-grounded AtlasRAG answer](docs/assets/atlasrag-cited-chat.jpg)

### Inspectable hybrid retrieval

Users can compare hybrid, semantic, and keyword retrieval and retain a trace ID for
every search.

![AtlasRAG hybrid retrieval trace](docs/assets/atlasrag-retrieval-trace.jpg)

## RAG flow

```mermaid
flowchart LR
    A["Validated upload"] --> B["Page and section extraction"]
    B --> C["Structure-aware chunks"]
    C --> D["Embedding batches"]
    D --> E["pgvector HNSW index"]
    Q["Question"] --> F["Authorized semantic retrieval"]
    Q --> K["PostgreSQL full-text retrieval"]
    E --> F
    F --> RRF["Reciprocal Rank Fusion"]
    K --> RRF
    RRF --> T["Persisted retrieval trace"]
    T --> G["Evidence prompt"]
    G --> H["Streaming answer"]
    H --> I["Validated citations"]
```

## Quick start

Requirements:

- Docker Desktop with Compose
- At least 4 GB available memory

```bash
git clone https://github.com/Kishan960615/enterprise-rag-platform.git
cd enterprise-rag-platform
cp .env.example .env
docker compose up --build
```

Open:

- Web application: `http://localhost:5173`
- API documentation: `http://localhost:8000/api/v1/docs`
- Liveness: `http://localhost:8000/api/v1/health/live`

Create an account, create a workspace, add a collection, and upload one of the files in `examples/demo-documents`.

The default configuration uses deterministic local embeddings and a deterministic grounded answer generator. No model API key is required.

## OpenAI mode

Set these values in `.env`:

```dotenv
ATLASRAG_EMBEDDING_PROVIDER=openai
ATLASRAG_LLM_PROVIDER=openai
ATLASRAG_OPENAI_API_KEY=your-key
ATLASRAG_EMBEDDING_DIMENSIONS=1536
```

The migration currently creates a `VECTOR(384)` development index. Before switching dimensions, update the configured migration and rebuild the database:

```bash
docker compose down -v
docker compose up --build
```

Never commit `.env`.

## API example

Register:

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"demo@example.com","display_name":"Demo User","password":"a-secure-demo-password"}'
```

Use the returned access token for workspace, collection, upload, search, and conversation endpoints. Full schemas are available in the generated OpenAPI documentation.

## Repository structure

```text
backend/        FastAPI, SQLAlchemy, Celery, RAG pipeline, tests
frontend/       React, TypeScript, responsive product workspace
infra/docker/   Multi-stage container definitions
docs/           Architecture and operating guidance
examples/       Redistributable demo source material
.github/        CI, security, and dependency automation
```

## Local development

Backend:

```bash
cd backend
uv sync
uv run ruff check .
uv run mypy app
uv run pytest
```

Frontend:

```bash
cd frontend
npm ci
npm run lint
npm test
npm run build
```

Full Docker integration workflow:

```bash
docker compose up -d --build
cd backend
ATLASRAG_E2E_URL=http://localhost:8000/api/v1 \
  uv run pytest tests/integration -m integration
```

Reproduce the quality report:

```bash
cd backend
uv run python scripts/evaluate_rag.py
```

## Security model

- Every protected resource query is scoped to an authenticated workspace member.
- Workspace roles distinguish owners, admins, editors, and viewers.
- Passwords use Argon2id.
- Access JWTs are short lived.
- Opaque refresh tokens are hashed at rest, rotated on use, and revoked as a
  family when reuse is detected.
- Uploaded file names are normalized and supported MIME types are allowlisted.
- Source objects remain private to the application.
- Secrets, document text, and prompts are excluded from logs.
- Production configuration rejects placeholder secrets and wildcard CORS.

Read [SECURITY.md](SECURITY.md) before deploying with sensitive material.

## Current scope

The repository implements the `v0.2` platform-hardening slice:

- Authentication and workspace isolation
- Refresh-token rotation, logout revocation, and reuse detection
- Collection and document management
- Multi-format parsing and chunking
- Deterministic and OpenAI embedding providers
- Transactional outbox dispatch with a dedicated scheduler
- Semantic, keyword, and hybrid RRF retrieval
- Persisted retrieval traces and workspace audit events
- Versioned evaluation corpus and reproducible quality report
- Docker-stack integration coverage from registration through cited generation
- Streaming grounded chat with citations
- Responsive evidence-first web workspace
- Docker Compose, Celery worker and scheduler, and versioned migrations

The detailed production roadmap is tracked in [docs/ROADMAP.md](docs/ROADMAP.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Significant architectural changes require an Architecture Decision Record.

## License

Apache License 2.0. See [LICENSE](LICENSE).
