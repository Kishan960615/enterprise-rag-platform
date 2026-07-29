import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete

from app.config import get_settings
from app.database import create_task_session_factory
from app.models import Document, DocumentChunk, DocumentStatus
from app.rag import Embeddings, chunk_blocks, extract_text


async def ingest_document(document_id: uuid.UUID) -> None:
    settings = get_settings()
    task_engine, session_factory = create_task_session_factory()
    try:
        async with session_factory() as session:
            document = await session.get(Document, document_id)
            if document is None:
                return
            try:
                document.status = DocumentStatus.parsing
                await session.commit()
                blocks = extract_text(Path(document.storage_key), document.content_type)
                document.status = DocumentStatus.chunking
                await session.commit()
                chunks = chunk_blocks(
                    blocks,
                    settings.chunk_target_words,
                    settings.chunk_overlap_words,
                )
                document.status = DocumentStatus.embedding
                await session.commit()
                vectors = await Embeddings(settings).embed([text for text, _ in chunks])
                await session.execute(
                    delete(DocumentChunk).where(DocumentChunk.document_id == document.id)
                )
                for ordinal, ((text, locator), vector) in enumerate(
                    zip(chunks, vectors, strict=True)
                ):
                    session.add(
                        DocumentChunk(
                            workspace_id=document.workspace_id,
                            collection_id=document.collection_id,
                            document_id=document.id,
                            ordinal=ordinal,
                            text=text,
                            token_count=len(text.split()),
                            locator=locator,
                            embedding=vector,
                        )
                    )
                document.status = DocumentStatus.ready
                document.ready_at = datetime.now(UTC)
                document.error_message = None
                await session.commit()
            except Exception as exc:
                await session.rollback()
                document = await session.get(Document, document_id)
                if document is not None:
                    document.status = DocumentStatus.failed
                    document.error_message = f"Indexing failed: {type(exc).__name__}"
                    await session.commit()
                raise
    finally:
        await task_engine.dispose()
