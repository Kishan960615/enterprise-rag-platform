import json
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.api.search import perform_search
from app.config import get_settings
from app.dependencies import CurrentUser, SessionDep, require_membership
from app.models import Conversation, Message
from app.rag import ChatModel
from app.schemas import ChatRequest, ConversationCreate, ConversationView, SearchRequest

router = APIRouter(tags=["Chat"])


@router.get("/workspaces/{workspace_id}/conversations", response_model=list[ConversationView])
async def list_conversations(
    workspace_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> list[Conversation]:
    await require_membership(session, user.id, workspace_id)
    return list(
        (
            await session.scalars(
                select(Conversation)
                .where(
                    Conversation.workspace_id == workspace_id,
                    Conversation.created_by == user.id,
                )
                .order_by(Conversation.created_at.desc())
            )
        ).all()
    )


@router.post("/conversations", response_model=ConversationView, status_code=201)
async def create_conversation(
    payload: ConversationCreate, session: SessionDep, user: CurrentUser
) -> Conversation:
    await require_membership(session, user.id, payload.workspace_id)
    conversation = Conversation(
        workspace_id=payload.workspace_id, title=payload.title, created_by=user.id
    )
    session.add(conversation)
    await session.commit()
    await session.refresh(conversation)
    return conversation


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: uuid.UUID,
    payload: ChatRequest,
    session: SessionDep,
    user: CurrentUser,
) -> StreamingResponse:
    conversation = await session.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    await require_membership(session, user.id, conversation.workspace_id)
    user_message = Message(conversation_id=conversation.id, role="user", content=payload.content)
    assistant = Message(
        conversation_id=conversation.id, role="assistant", content="", status="pending"
    )
    session.add_all([user_message, assistant])
    await session.commit()
    await session.refresh(assistant)
    search_response = await perform_search(
        SearchRequest(
            workspace_id=conversation.workspace_id,
            collection_ids=payload.collection_ids,
            query=payload.content,
            limit=get_settings().retrieval_limit,
        ),
        session,
        user,
    )
    citations: list[dict[str, object]] = [
        {
            "id": f"C{index}",
            "document_id": str(result.document_id),
            "document_title": result.document_title,
            "locator": result.locator,
            "excerpt": result.text[:320],
        }
        for index, result in enumerate(search_response.results, start=1)
    ]

    async def events() -> AsyncIterator[str]:
        yield _event("message.created", {"message_id": str(assistant.id)})
        yield _event(
            "retrieval.completed",
            {"result_count": len(citations), "took_ms": search_response.took_ms},
        )
        for citation in citations:
            yield _event("citation", citation)
        parts: list[str] = []
        try:
            contexts = [
                (str(citation["id"]), result.text)
                for citation, result in zip(citations, search_response.results, strict=True)
            ]
            async for delta in ChatModel(get_settings()).stream(payload.content, contexts):
                parts.append(delta)
                yield _event("token", {"delta": delta})
            assistant.content = "".join(parts).strip()
            assistant.status = "completed"
            assistant.citations = citations
            await session.commit()
            yield _event("message.completed", {"finish_reason": "stop"})
        except Exception:
            assistant.status = "failed"
            await session.commit()
            yield _event(
                "error",
                {"code": "generation_failed", "message": "The answer could not be generated."},
            )

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _event(name: str, data: dict[str, object]) -> str:
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"
