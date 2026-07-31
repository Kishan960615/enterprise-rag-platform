# Architecture

AtlasRAG uses a modular-monolith architecture so contributors can run and understand the complete platform while preserving boundaries that support later extraction.

## Runtime boundaries

- **React web:** first-party API client and evidence-oriented user experience.
- **FastAPI service:** authentication, authorization, resource APIs, retrieval, and streaming.
- **Celery workers:** parsing, chunking, embeddings, and maintenance.
- **Celery beat:** periodic outbox dispatch so committed ingestion work is not
  lost if an API process stops after accepting an upload.
- **PostgreSQL + pgvector:** authoritative relational and vector state.
- **Redis:** worker transport and short-lived coordination.
- **Private storage:** immutable uploaded source objects.

## Data ownership

Every collection, document, chunk, conversation, and message belongs to one workspace. Protected queries take `workspace_id` as a required input and verify membership before access.

## Provider portability

Embedding and chat providers expose application-owned interfaces. The default deterministic providers make local setup and CI reproducible. OpenAI adapters are optional.

## Quality verification

The integration suite exercises the public API against the complete Docker Compose
stack: identity, workspace creation, ingestion, outbox delivery, hybrid retrieval,
retrieval traces, SSE generation, citations, audit events, and refresh-token reuse
detection.

The versioned evaluation corpus measures retrieval Hit@1, Mean Reciprocal Rank,
citation accuracy, answer-term coverage, and out-of-scope refusal behavior using the
deterministic providers. The generated report is intentionally scoped to the checked-in
showcase corpus.

## Key trade-offs

- A modular monolith is easier to operate than premature microservices.
- PostgreSQL keeps metadata and vectors transactionally close.
- A PostgreSQL transactional outbox commits document metadata and ingestion
  intent atomically; Celery keeps the expensive work off request threads.
- Hybrid retrieval combines authorized pgvector and PostgreSQL full-text
  candidates using Reciprocal Rank Fusion and records an inspectable trace.
- SSE fits one-way token streaming without WebSocket lifecycle complexity.
- Deterministic development providers allow the complete flow without paid services.
