import re
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.dependencies import CurrentUser, SessionDep, require_membership
from app.models import Collection, Role, Workspace, WorkspaceMember
from app.schemas import CollectionCreate, CollectionView, WorkspaceCreate, WorkspaceView

router = APIRouter(tags=["Workspaces"])


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


@router.get("/workspaces", response_model=list[WorkspaceView])
async def list_workspaces(session: SessionDep, user: CurrentUser) -> list[WorkspaceView]:
    rows = (
        await session.execute(
            select(Workspace, WorkspaceMember.role)
            .join(WorkspaceMember)
            .where(WorkspaceMember.user_id == user.id)
            .order_by(Workspace.created_at)
        )
    ).all()
    return [
        WorkspaceView(
            id=workspace.id,
            name=workspace.name,
            slug=workspace.slug,
            created_at=workspace.created_at,
            role=role,
        )
        for workspace, role in rows
    ]


@router.post("/workspaces", response_model=WorkspaceView, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    payload: WorkspaceCreate, session: SessionDep, user: CurrentUser
) -> Workspace:
    base_slug = slugify(payload.name)
    slug = base_slug
    suffix = 1
    while await session.scalar(select(Workspace.id).where(Workspace.slug == slug)):
        suffix += 1
        slug = f"{base_slug}-{suffix}"
    workspace = Workspace(name=payload.name, slug=slug, created_by=user.id)
    session.add(workspace)
    await session.flush()
    session.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=Role.owner))
    await session.commit()
    await session.refresh(workspace)
    return workspace


@router.get("/workspaces/{workspace_id}/collections", response_model=list[CollectionView])
async def list_collections(
    workspace_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> list[Collection]:
    await require_membership(session, user.id, workspace_id)
    return list(
        (
            await session.scalars(
                select(Collection)
                .where(Collection.workspace_id == workspace_id)
                .order_by(Collection.created_at)
            )
        ).all()
    )


@router.post(
    "/workspaces/{workspace_id}/collections",
    response_model=CollectionView,
    status_code=status.HTTP_201_CREATED,
)
async def create_collection(
    workspace_id: uuid.UUID,
    payload: CollectionCreate,
    session: SessionDep,
    user: CurrentUser,
) -> Collection:
    await require_membership(session, user.id, workspace_id, {Role.owner, Role.admin, Role.editor})
    existing = await session.scalar(
        select(Collection.id).where(
            Collection.workspace_id == workspace_id, Collection.name == payload.name
        )
    )
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "Collection name already exists")
    collection = Collection(
        workspace_id=workspace_id,
        name=payload.name,
        description=payload.description,
        created_by=user.id,
    )
    session.add(collection)
    await session.commit()
    await session.refresh(collection)
    return collection
