import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import DocumentStatus, Role


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserView(ORMModel):
    id: uuid.UUID
    email: str
    display_name: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserView


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=32, max_length=500)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=32, max_length=500)


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)


class WorkspaceView(ORMModel):
    id: uuid.UUID
    name: str
    slug: str
    created_at: datetime
    role: Role | None = None


class CollectionCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)


class CollectionView(ORMModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    name: str
    description: str
    created_at: datetime


class DocumentView(ORMModel):
    id: uuid.UUID
    collection_id: uuid.UUID
    title: str
    original_filename: str
    content_type: str
    size_bytes: int
    status: DocumentStatus
    error_message: str | None
    created_at: datetime
    ready_at: datetime | None


class SearchRequest(BaseModel):
    workspace_id: uuid.UUID
    collection_ids: list[uuid.UUID] = Field(min_length=1)
    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=8, ge=1, le=30)
    mode: str = Field(default="hybrid", pattern="^(hybrid|semantic|keyword)$")


class SearchResult(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    text: str
    locator: dict[str, Any]
    score: float


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResult]
    took_ms: float
    trace_id: uuid.UUID


class ConversationCreate(BaseModel):
    workspace_id: uuid.UUID
    title: str = Field(default="New conversation", max_length=180)


class ConversationView(ORMModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str
    created_at: datetime


class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    collection_ids: list[uuid.UUID] = Field(min_length=1)


class AuditEventView(ORMModel):
    id: uuid.UUID
    event_type: str
    target_type: str
    target_id: str | None
    details: dict[str, Any]
    created_at: datetime


class RetrievalTraceView(ORMModel):
    id: uuid.UUID
    query: str
    mode: str
    collection_ids: list[str]
    candidate_count: int
    selected_chunk_ids: list[str]
    scores: list[dict[str, Any]]
    duration_ms: int
    created_at: datetime
