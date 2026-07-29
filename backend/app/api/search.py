import time
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.config import get_settings
from app.dependencies import CurrentUser, SessionDep, require_membership
from app.models import Document, DocumentChunk, DocumentStatus, RetrievalTrace
from app.rag import Embeddings, reciprocal_rank_fusion
from app.schemas import RetrievalTraceView, SearchRequest, SearchResponse, SearchResult

router = APIRouter(tags=["Retrieval"])


async def perform_search(
    payload: SearchRequest, session: SessionDep, user: CurrentUser
) -> SearchResponse:
    await require_membership(session, user.id, payload.workspace_id)
    started = time.perf_counter()
    scope = (
        DocumentChunk.workspace_id == payload.workspace_id,
        DocumentChunk.collection_id.in_(payload.collection_ids),
        Document.status == DocumentStatus.ready,
    )
    candidates: dict[uuid.UUID, tuple[DocumentChunk, Document]] = {}
    component_scores: dict[uuid.UUID, dict[str, float]] = {}
    ranked_lists: list[list[uuid.UUID]] = []

    if payload.mode in {"hybrid", "semantic"}:
        vector = (await Embeddings(get_settings()).embed([payload.query]))[0]
        distance = DocumentChunk.embedding.cosine_distance(vector)
        semantic_rows = (
            await session.execute(
                select(DocumentChunk, Document, distance.label("distance"))
                .join(Document, Document.id == DocumentChunk.document_id)
                .where(*scope)
                .order_by(distance)
                .limit(max(30, payload.limit * 3))
            )
        ).all()
        semantic_ids: list[uuid.UUID] = []
        for chunk, document, distance_value in semantic_rows:
            candidates[chunk.id] = (chunk, document)
            component_scores.setdefault(chunk.id, {})["semantic"] = max(
                0.0, 1.0 - float(distance_value)
            )
            semantic_ids.append(chunk.id)
        ranked_lists.append(semantic_ids)

    if payload.mode in {"hybrid", "keyword"}:
        query = func.websearch_to_tsquery("english", payload.query)
        text_vector = func.to_tsvector("english", DocumentChunk.text)
        rank = func.ts_rank_cd(text_vector, query)
        keyword_rows = (
            await session.execute(
                select(DocumentChunk, Document, rank.label("keyword_rank"))
                .join(Document, Document.id == DocumentChunk.document_id)
                .where(*scope, text_vector.bool_op("@@")(query))
                .order_by(rank.desc())
                .limit(max(30, payload.limit * 3))
            )
        ).all()
        keyword_ids: list[uuid.UUID] = []
        for chunk, document, keyword_rank in keyword_rows:
            candidates[chunk.id] = (chunk, document)
            component_scores.setdefault(chunk.id, {})["keyword"] = float(keyword_rank)
            keyword_ids.append(chunk.id)
        ranked_lists.append(keyword_ids)

    fused = reciprocal_rank_fusion(ranked_lists)
    ranked_ids = sorted(fused, key=lambda item: fused[item], reverse=True)[: payload.limit]
    results = [
        SearchResult(
            chunk_id=chunk_id,
            document_id=document.id,
            document_title=document.title,
            text=chunk.text,
            locator=chunk.locator,
            score=fused[chunk_id],
        )
        for chunk_id in ranked_ids
        for chunk, document in [candidates[chunk_id]]
    ]
    duration_ms = round((time.perf_counter() - started) * 1000)
    trace = RetrievalTrace(
        workspace_id=payload.workspace_id,
        user_id=user.id,
        query=payload.query,
        mode=payload.mode,
        collection_ids=[str(item) for item in payload.collection_ids],
        candidate_count=len(candidates),
        selected_chunk_ids=[str(item) for item in ranked_ids],
        scores=[
            {
                "chunk_id": str(item),
                "fusion": fused[item],
                **component_scores.get(item, {}),
            }
            for item in ranked_ids
        ],
        duration_ms=duration_ms,
    )
    session.add(trace)
    await session.commit()
    return SearchResponse(
        query=payload.query,
        results=results,
        took_ms=float(duration_ms),
        trace_id=trace.id,
    )


@router.post("/search", response_model=SearchResponse)
async def search(payload: SearchRequest, session: SessionDep, user: CurrentUser) -> SearchResponse:
    return await perform_search(payload, session, user)


@router.get("/retrieval-traces/{trace_id}", response_model=RetrievalTraceView)
async def get_retrieval_trace(
    trace_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> RetrievalTrace:
    trace = await session.get(RetrievalTrace, trace_id)
    if trace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Retrieval trace not found")
    await require_membership(session, user.id, trace.workspace_id)
    return trace
