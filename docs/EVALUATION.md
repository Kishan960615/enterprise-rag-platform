# RAG Evaluation Report

Generated: 2026-07-31 05:07 UTC

This report evaluates AtlasRAG's deterministic, offline development providers against
the versioned corpus in `evaluation/corpus.json`. It is reproducible without an API key.

## Summary

| Metric | Result |
| --- | ---: |
| Evaluation cases | 7 |
| Answerable cases | 6 |
| Retrieval Hit@1 | 100.0% |
| Mean Reciprocal Rank | 1.000 |
| Citation accuracy | 100.0% |
| Answer term coverage | 100.0% |
| Out-of-scope refusal accuracy | 100.0% |

## Case results

| Case | Mode | Expected source | Rank | Outcome |
| --- | --- | --- | ---: | --- |
| `ops-log-retention` | hybrid | operations-handbook | 1 | PASS |
| `ops-incident-response` | hybrid | operations-handbook | 1 | PASS |
| `security-audit-retention` | hybrid | security-handbook | 1 | PASS |
| `security-review` | hybrid | security-handbook | 1 | PASS |
| `people-access-removal` | hybrid | people-handbook | 1 | PASS |
| `procurement-approval` | hybrid | procurement-guide | 1 | PASS |
| `out-of-scope-cafeteria` | keyword | No result | — | PASS |

## Evaluation configuration

- Corpus: AtlasRAG deterministic showcase evaluation (`1.0`)
- Documents: `operations-handbook.md`, `people-handbook.md`, `procurement-guide.md`, `security-handbook.md`
- Embeddings: deterministic hashed bag-of-words, 384 dimensions
- Generation: deterministic evidence excerpt with source citation
- Retrieval: PostgreSQL full-text search + pgvector + Reciprocal Rank Fusion

## Reproduce

```bash
docker compose up -d --build
cd backend
uv run python scripts/evaluate_rag.py
```

These results describe the checked-in deterministic showcase corpus. They are not a
claim about performance on private enterprise data or hosted model providers.
