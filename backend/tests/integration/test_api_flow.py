import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
import pytest

pytestmark = pytest.mark.integration

API_URL = os.getenv("ATLASRAG_E2E_URL")
if not API_URL:
    pytest.skip("Set ATLASRAG_E2E_URL to run Docker integration tests", allow_module_level=True)

DEMO_DOCUMENT = (
    Path(__file__).parents[3] / "examples" / "demo-documents" / "operations-handbook.md"
)


def _events(response: httpx.Response) -> list[tuple[str, dict[str, Any]]]:
    frames = response.text.strip().split("\n\n")
    parsed: list[tuple[str, dict[str, Any]]] = []
    for frame in frames:
        event = next(line[7:] for line in frame.splitlines() if line.startswith("event: "))
        data = next(line[6:] for line in frame.splitlines() if line.startswith("data: "))
        parsed.append((event, json.loads(data)))
    return parsed


def _wait_until_ready(
    client: httpx.Client,
    headers: dict[str, str],
    collection_id: str,
    document_id: str,
) -> dict[str, Any]:
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        response = client.get(f"/collections/{collection_id}/documents", headers=headers)
        response.raise_for_status()
        document = next(item for item in response.json() if item["id"] == document_id)
        if document["status"] == "ready":
            return document
        if document["status"] == "failed":
            pytest.fail(f"Document indexing failed: {document['error_message']}")
        time.sleep(1)
    pytest.fail("Document did not finish indexing within 45 seconds")


def test_complete_rag_workflow() -> None:
    identity = uuid.uuid4().hex[:10]
    with httpx.Client(base_url=API_URL, timeout=60) as client:
        registration = client.post(
            "/auth/register",
            json={
                "email": f"e2e-{identity}@example.com",
                "display_name": "AtlasRAG E2E",
                "password": "integration-test-password",
            },
        )
        assert registration.status_code == 201
        tokens = registration.json()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        workspace = client.post(
            "/workspaces", headers=headers, json={"name": f"E2E Workspace {identity}"}
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]

        collection = client.post(
            f"/workspaces/{workspace_id}/collections",
            headers=headers,
            json={"name": "Operations", "description": "Verified operational policies"},
        )
        assert collection.status_code == 201
        collection_id = collection.json()["id"]

        with DEMO_DOCUMENT.open("rb") as source:
            upload = client.post(
                f"/collections/{collection_id}/documents",
                headers=headers,
                files={"file": ("operations-handbook.md", source, "text/markdown")},
            )
        assert upload.status_code == 202
        document = _wait_until_ready(client, headers, collection_id, upload.json()["id"])
        assert document["ready_at"]

        search = client.post(
            "/search",
            headers=headers,
            json={
                "workspace_id": workspace_id,
                "collection_ids": [collection_id],
                "query": "How long are production logs retained?",
                "mode": "hybrid",
                "limit": 5,
            },
        )
        assert search.status_code == 200
        search_payload = search.json()
        assert search_payload["results"]
        assert "30 days" in search_payload["results"][0]["text"]

        trace = client.get(
            f"/retrieval-traces/{search_payload['trace_id']}", headers=headers
        )
        assert trace.status_code == 200
        assert trace.json()["selected_chunk_ids"]

        conversation = client.post(
            "/conversations",
            headers=headers,
            json={"workspace_id": workspace_id, "title": "Retention check"},
        )
        assert conversation.status_code == 201
        answer = client.post(
            f"/conversations/{conversation.json()['id']}/messages",
            headers={**headers, "Accept": "text/event-stream"},
            json={
                "content": "How long are production logs retained?",
                "collection_ids": [collection_id],
            },
        )
        assert answer.status_code == 200
        events = _events(answer)
        assert any(name == "citation" for name, _ in events)
        rendered_answer = "".join(
            str(data["delta"]) for name, data in events if name == "token"
        )
        assert "30 days" in rendered_answer
        assert "[C1]" in rendered_answer
        assert events[-1][0] == "message.completed"

        audit = client.get(f"/workspaces/{workspace_id}/audit-events", headers=headers)
        assert audit.status_code == 200
        event_types = {item["event_type"] for item in audit.json()}
        assert {"workspace.created", "collection.created", "document.uploaded"} <= event_types

        rotated = client.post(
            "/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
        )
        assert rotated.status_code == 200
        reused = client.post(
            "/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
        )
        assert reused.status_code == 401
        revoked_family = client.post(
            "/auth/refresh", json={"refresh_token": rotated.json()["refresh_token"]}
        )
        assert revoked_family.status_code == 401
