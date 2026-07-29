import hashlib
import mimetypes
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from sqlalchemy import select

from app.audit import record_audit
from app.config import get_settings
from app.dependencies import CurrentUser, SessionDep, require_membership
from app.ingestion import ingest_document
from app.models import Collection, Document, Role
from app.outbox import dispatch_outbox_once, enqueue_ingestion
from app.schemas import DocumentView
from app.workers.celery_app import celery_app

router = APIRouter(tags=["Documents"])
settings = get_settings()
SUPPORTED = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    "text/markdown",
    "text/html",
}


async def _collection(session: SessionDep, collection_id: uuid.UUID) -> Collection:
    collection = await session.get(Collection, collection_id)
    if collection is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Collection not found")
    return collection


@router.get("/collections/{collection_id}/documents", response_model=list[DocumentView])
async def list_documents(
    collection_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> list[Document]:
    collection = await _collection(session, collection_id)
    await require_membership(session, user.id, collection.workspace_id)
    return list(
        (
            await session.scalars(
                select(Document)
                .where(Document.collection_id == collection_id)
                .order_by(Document.created_at.desc())
            )
        ).all()
    )


@router.post(
    "/collections/{collection_id}/documents",
    response_model=DocumentView,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document(
    collection_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    file: Annotated[UploadFile, File()],
) -> Document:
    collection = await _collection(session, collection_id)
    await require_membership(
        session, user.id, collection.workspace_id, {Role.owner, Role.admin, Role.editor}
    )
    safe_name = Path(file.filename or "document").name
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "File exceeds 25 MiB")
    content_type = file.content_type or mimetypes.guess_type(safe_name)[0] or ""
    if content_type not in SUPPORTED:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Unsupported document type")
    checksum = hashlib.sha256(content).hexdigest()
    duplicate = await session.scalar(
        select(Document).where(
            Document.collection_id == collection_id, Document.checksum_sha256 == checksum
        )
    )
    if duplicate:
        raise HTTPException(status.HTTP_409_CONFLICT, "This document is already indexed")
    document_id = uuid.uuid4()
    destination = settings.storage_path / str(collection.workspace_id) / str(collection_id)
    destination.mkdir(parents=True, exist_ok=True)
    storage_path = destination / f"{document_id}-{safe_name}"
    storage_path.write_bytes(content)
    document = Document(
        id=document_id,
        workspace_id=collection.workspace_id,
        collection_id=collection_id,
        title=Path(safe_name).stem,
        original_filename=safe_name,
        content_type=content_type,
        size_bytes=len(content),
        checksum_sha256=checksum,
        storage_key=str(storage_path),
        created_by=user.id,
    )
    session.add(document)
    if settings.env != "test":
        session.add(enqueue_ingestion(str(document.id)))
    record_audit(
        session,
        "document.uploaded",
        "document",
        actor_user_id=user.id,
        workspace_id=collection.workspace_id,
        target_id=document.id,
        details={"content_type": content_type, "size_bytes": len(content)},
    )
    await session.commit()
    await session.refresh(document)
    if settings.env == "test":
        await ingest_document(document.id)
    else:
        await dispatch_outbox_once(celery_app)
    return document


@router.post("/documents/{document_id}/retry", response_model=DocumentView)
async def retry_document(
    document_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> Document:
    document = await session.get(Document, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    await require_membership(
        session, user.id, document.workspace_id, {Role.owner, Role.admin, Role.editor}
    )
    session.add(enqueue_ingestion(str(document.id)))
    await session.commit()
    await dispatch_outbox_once(celery_app)
    return document


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(document_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> None:
    document = await session.get(Document, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    await require_membership(
        session, user.id, document.workspace_id, {Role.owner, Role.admin, Role.editor}
    )
    path = Path(document.storage_key)
    record_audit(
        session,
        "document.deleted",
        "document",
        actor_user_id=user.id,
        workspace_id=document.workspace_id,
        target_id=document.id,
    )
    await session.delete(document)
    await session.commit()
    path.unlink(missing_ok=True)
