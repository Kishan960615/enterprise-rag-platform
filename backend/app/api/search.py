import time

from fastapi import APIRouter
from sqlalchemy import select

from app.config import get_settings
from app.dependencies import CurrentUser, SessionDep, require_membership
from app.models import Document, DocumentChunk, DocumentStatus
from app.rag import Embeddings
from app.schemas import SearchRequest, SearchResponse, SearchResult

router = APIRouter(tags=["Retrieval"])


async def perform_search(
    payload: SearchRequest, session: SessionDep, user: CurrentUser
) -> SearchResponse:
    await require_membership(session, user.id, payload.workspace_id)
    started = time.perf_counter()
    vector = (await Embeddings(get_settings()).embed([payload.query]))[0]
    distance = DocumentChunk.embedding.cosine_distance(vector)
    rows = (
        await session.execute(
            select(DocumentChunk, Document, distance.label("distance"))
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(
                DocumentChunk.workspace_id == payload.workspace_id,
                DocumentChunk.collection_id.in_(payload.collection_ids),
                Document.status == DocumentStatus.ready,
            )
            .order_by(distance)
            .limit(payload.limit)
        )
    ).all()
    results = [
        SearchResult(
            chunk_id=chunk.id,
            document_id=document.id,
            document_title=document.title,
            text=chunk.text,
            locator=chunk.locator,
            score=max(0.0, 1.0 - float(distance_value)),
        )
        for chunk, document, distance_value in rows
    ]
    return SearchResponse(
        query=payload.query,
        results=results,
        took_ms=round((time.perf_counter() - started) * 1000, 2),
    )


@router.post("/search", response_model=SearchResponse)
async def search(payload: SearchRequest, session: SessionDep, user: CurrentUser) -> SearchResponse:
    return await perform_search(payload, session, user)
