# AtlasRAG

**Evidence-first enterprise knowledge retrieval with secure document ingestion, pgvector search, citations, and streaming chat.**

[![CI](https://github.com/Kishan960615/enterprise-rag-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Kishan960615/enterprise-rag-platform/actions)
[![License](https://img.shields.io/badge/license-Apache--2.0-365f91)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.12-365f91)](backend/pyproject.toml)
[![React](https://img.shields.io/badge/react-19-365f91)](frontend/package.json)

AtlasRAG is a self-hostable Retrieval-Augmented Generation platform designed to demonstrate the complete production AI application lifecycle. It accepts enterprise documents, extracts and chunks their content, generates embeddings, stores vectors in PostgreSQL, retrieves authorized evidence, and streams answers with inspectable citations.

It is intentionally more than a “chat with PDF” demo:

- Workspace-scoped identity and role-based access
- PDF, DOCX, Markdown, TXT, and HTML ingestion
- Asynchronous processing with Celery and Redis
- Deterministic local embeddings for zero-cost development
- OpenAI-compatible hosted model adapters
- PostgreSQL 16 with pgvector HNSW search
- Citation-grounded Server-Sent Events chat
- Source inspection and retrieval-debugging interfaces
- Typed FastAPI and React/TypeScript applications
- Docker Compose, migrations, tests, CI, and security scanning

> AtlasRAG answers can be incomplete or incorrect. Verify high-impact decisions against the cited source.

## Architecture

```mermaid
flowchart LR
    User["Knowledge worker"] --> Web["React workspace"]
    Web --> API["FastAPI API"]
    API --> DB["PostgreSQL + pgvector"]
    API --> Redis["Redis"]
    API --> Storage["Private object storage"]
    Redis --> Worker["Celery worker"]
    Worker --> Storage
    Worker --> DB
    Worker --> Embed["Embedding provider"]
    API --> LLM["LLM provider"]
```

The backend is a modular monolith. Routes enforce authentication and workspace authorization, application services coordinate use cases, and provider-specific implementations are isolated behind small interfaces.

## RAG flow

```mermaid
flowchart LR
    A["Validated upload"] --> B["Page and section extraction"]
    B --> C["Structure-aware chunks"]
    C --> D["Embedding batches"]
    D --> E["pgvector HNSW index"]
    Q["Question"] --> F["Authorized vector retrieval"]
    E --> F
    F --> G["Evidence prompt"]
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

## Security model

- Every protected resource query is scoped to an authenticated workspace member.
- Workspace roles distinguish owners, admins, editors, and viewers.
- Passwords use Argon2id.
- Access JWTs are short lived.
- Uploaded file names are normalized and supported MIME types are allowlisted.
- Source objects remain private to the application.
- Secrets, document text, and prompts are excluded from logs.
- Production configuration rejects placeholder secrets and wildcard CORS.

Read [SECURITY.md](SECURITY.md) before deploying with sensitive material.

## Current scope

The repository implements the `v0.1` vertical slice:

- Authentication and workspace isolation
- Collection and document management
- Multi-format parsing and chunking
- Deterministic and OpenAI embedding providers
- pgvector semantic search
- Streaming grounded chat with citations
- Responsive evidence-first web workspace
- Docker Compose and initial migration

The detailed production roadmap is tracked in [docs/ROADMAP.md](docs/ROADMAP.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Significant architectural changes require an Architecture Decision Record.

## License

Apache License 2.0. See [LICENSE](LICENSE).
