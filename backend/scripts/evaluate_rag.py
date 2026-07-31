#!/usr/bin/env python3
import argparse
import json
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from app.evaluation import EvaluationResult, expected_rank, summarize, term_coverage


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate a running deterministic AtlasRAG stack")
    parser.add_argument("--api-url", default="http://localhost:8000/api/v1")
    parser.add_argument(
        "--corpus", type=Path, default=Path("../evaluation/corpus.json")
    )
    parser.add_argument(
        "--documents", type=Path, default=Path("../examples/demo-documents")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("../docs/EVALUATION.md")
    )
    return parser.parse_args()


def wait_for_documents(
    client: httpx.Client,
    headers: dict[str, str],
    collection_id: str,
    expected_count: int,
) -> None:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        response = client.get(f"/collections/{collection_id}/documents", headers=headers)
        response.raise_for_status()
        documents = response.json()
        if len(documents) == expected_count and all(
            item["status"] == "ready" for item in documents
        ):
            return
        failed = [item for item in documents if item["status"] == "failed"]
        if failed:
            raise RuntimeError(f"Indexing failed: {failed}")
        time.sleep(1)
    raise TimeoutError("Evaluation documents did not finish indexing")


def parse_events(response: httpx.Response) -> list[tuple[str, dict[str, Any]]]:
    parsed: list[tuple[str, dict[str, Any]]] = []
    for frame in response.text.strip().split("\n\n"):
        event = next(line[7:] for line in frame.splitlines() if line.startswith("event: "))
        data = next(line[6:] for line in frame.splitlines() if line.startswith("data: "))
        parsed.append((event, json.loads(data)))
    return parsed


def bootstrap(
    client: httpx.Client, document_dir: Path
) -> tuple[dict[str, str], str, str, list[Path]]:
    identity = uuid.uuid4().hex[:10]
    registration = client.post(
        "/auth/register",
        json={
            "email": f"evaluation-{identity}@example.com",
            "display_name": "AtlasRAG Evaluation",
            "password": "evaluation-test-password",
        },
    )
    registration.raise_for_status()
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    workspace = client.post(
        "/workspaces", headers=headers, json={"name": f"Evaluation {identity}"}
    )
    workspace.raise_for_status()
    workspace_id = workspace.json()["id"]
    collection = client.post(
        f"/workspaces/{workspace_id}/collections",
        headers=headers,
        json={"name": "Evaluation Corpus", "description": "Deterministic benchmark sources"},
    )
    collection.raise_for_status()
    collection_id = collection.json()["id"]
    documents = sorted(document_dir.glob("*.md"))
    for path in documents:
        with path.open("rb") as source:
            response = client.post(
                f"/collections/{collection_id}/documents",
                headers=headers,
                files={"file": (path.name, source, "text/markdown")},
            )
        response.raise_for_status()
    wait_for_documents(client, headers, collection_id, len(documents))
    return headers, workspace_id, collection_id, documents


def evaluate_case(
    client: httpx.Client,
    headers: dict[str, str],
    workspace_id: str,
    collection_id: str,
    case: dict[str, Any],
) -> EvaluationResult:
    search = client.post(
        "/search",
        headers=headers,
        json={
            "workspace_id": workspace_id,
            "collection_ids": [collection_id],
            "query": case["question"],
            "mode": case["mode"],
            "limit": 5,
        },
    )
    search.raise_for_status()
    results = search.json()["results"]
    expected_document = case["expected_document"]
    if expected_document is None:
        return EvaluationResult(
            case_id=case["id"],
            rank=None,
            citation_correct=None,
            answer_term_coverage=None,
            refusal_correct=not results,
        )

    rank = expected_rank(results, expected_document, case["expected_terms"])
    conversation = client.post(
        "/conversations",
        headers=headers,
        json={"workspace_id": workspace_id, "title": case["id"]},
    )
    conversation.raise_for_status()
    answer = client.post(
        f"/conversations/{conversation.json()['id']}/messages",
        headers={**headers, "Accept": "text/event-stream"},
        json={"content": case["question"], "collection_ids": [collection_id]},
    )
    answer.raise_for_status()
    events = parse_events(answer)
    citations = [data for name, data in events if name == "citation"]
    answer_text = "".join(str(data["delta"]) for name, data in events if name == "token")
    return EvaluationResult(
        case_id=case["id"],
        rank=rank,
        citation_correct=any(
            citation.get("document_title") == expected_document for citation in citations
        ),
        answer_term_coverage=term_coverage(answer_text, case["expected_terms"]),
        refusal_correct=None,
    )


def percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def render_report(
    corpus: dict[str, Any],
    documents: list[Path],
    cases: list[dict[str, Any]],
    results: list[EvaluationResult],
) -> str:
    summary = summarize(results)
    result_by_id = {result.case_id: result for result in results}
    rows = []
    for case in cases:
        result = result_by_id[case["id"]]
        expected = case["expected_document"] or "No result"
        outcome = (
            "PASS"
            if result.refusal_correct is True
            or (
                result.rank is not None
                and result.citation_correct is True
                and result.answer_term_coverage == 1.0
            )
            else "FAIL"
        )
        rows.append(
            f"| `{case['id']}` | {case['mode']} | {expected} | "
            f"{result.rank or '—'} | {outcome} |"
        )
    generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    return f"""# RAG Evaluation Report

Generated: {generated}

This report evaluates AtlasRAG's deterministic, offline development providers against
the versioned corpus in `evaluation/corpus.json`. It is reproducible without an API key.

## Summary

| Metric | Result |
| --- | ---: |
| Evaluation cases | {summary.cases} |
| Answerable cases | {summary.answerable_cases} |
| Retrieval Hit@1 | {percent(summary.hit_at_1)} |
| Mean Reciprocal Rank | {summary.mean_reciprocal_rank:.3f} |
| Citation accuracy | {percent(summary.citation_accuracy)} |
| Answer term coverage | {percent(summary.answer_term_coverage)} |
| Out-of-scope refusal accuracy | {percent(summary.refusal_accuracy)} |

## Case results

| Case | Mode | Expected source | Rank | Outcome |
| --- | --- | --- | ---: | --- |
{chr(10).join(rows)}

## Evaluation configuration

- Corpus: {corpus['name']} (`{corpus['version']}`)
- Documents: {", ".join(f"`{path.name}`" for path in documents)}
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
"""


def main() -> None:
    args = parse_args()
    corpus = json.loads(args.corpus.read_text())
    cases = corpus["cases"]
    with httpx.Client(base_url=args.api_url, timeout=90) as client:
        headers, workspace_id, collection_id, documents = bootstrap(client, args.documents)
        results = [
            evaluate_case(client, headers, workspace_id, collection_id, case)
            for case in cases
        ]
    report = render_report(corpus, documents, cases, results)
    args.output.write_text(report)
    print(report)


if __name__ == "__main__":
    main()
