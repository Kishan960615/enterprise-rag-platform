import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select, update

from app.audit import record_audit
from app.config import get_settings
from app.dependencies import CurrentUser, SessionDep
from app.models import RefreshToken, User
from app.schemas import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserView,
)
from app.security import (
    create_access_token,
    create_refresh_secret,
    hash_password,
    hash_refresh_secret,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


def issue_refresh_token(
    session: SessionDep, user_id: uuid.UUID, family_id: uuid.UUID | None = None
) -> tuple[str, RefreshToken]:
    secret = create_refresh_secret()
    token = RefreshToken(
        user_id=user_id,
        family_id=family_id or uuid.uuid4(),
        token_hash=hash_refresh_secret(secret),
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days),
    )
    session.add(token)
    return secret, token


def token_response(user: User, refresh_secret: str) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user.id),
        refresh_token=refresh_secret,
        expires_in=settings.access_token_minutes * 60,
        user=UserView.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, session: SessionDep) -> TokenResponse:
    email = payload.email.lower()
    if await session.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account already exists")
    user = User(
        email=email,
        display_name=payload.display_name,
        password_hash=hash_password(payload.password),
    )
    session.add(user)
    await session.flush()
    refresh_secret, _ = issue_refresh_token(session, user.id)
    record_audit(
        session,
        "auth.user_registered",
        "user",
        actor_user_id=user.id,
        target_id=user.id,
    )
    await session.commit()
    await session.refresh(user)
    return token_response(user, refresh_secret)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, session: SessionDep) -> TokenResponse:
    user = await session.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    refresh_secret, _ = issue_refresh_token(session, user.id)
    record_audit(
        session,
        "auth.login_succeeded",
        "user",
        actor_user_id=user.id,
        target_id=user.id,
    )
    await session.commit()
    return token_response(user, refresh_secret)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, session: SessionDep) -> TokenResponse:
    now = datetime.now(UTC)
    token = await session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_secret(payload.refresh_token)
        )
    )
    if token is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token")
    if token.revoked_at is not None or token.rotated_at is not None:
        await session.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == token.family_id)
            .values(revoked_at=now)
        )
        record_audit(
            session,
            "auth.refresh_reuse_detected",
            "refresh_token_family",
            actor_user_id=token.user_id,
            target_id=token.family_id,
        )
        await session.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token reuse detected")
    if token.expires_at <= now:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token expired")
    user = await session.get(User, token.user_id)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    new_secret, replacement = issue_refresh_token(session, user.id, token.family_id)
    await session.flush()
    token.rotated_at = now
    token.replaced_by_id = replacement.id
    record_audit(
        session,
        "auth.token_refreshed",
        "user",
        actor_user_id=user.id,
        target_id=user.id,
    )
    await session.commit()
    return token_response(user, new_secret)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(payload: LogoutRequest, session: SessionDep) -> None:
    token = await session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_secret(payload.refresh_token)
        )
    )
    if token is None:
        return
    now = datetime.now(UTC)
    await session.execute(
        update(RefreshToken).where(RefreshToken.family_id == token.family_id).values(revoked_at=now)
    )
    record_audit(
        session,
        "auth.logged_out",
        "user",
        actor_user_id=token.user_id,
        target_id=token.user_id,
    )
    await session.commit()


@router.get("/me", response_model=UserView)
async def me(user: CurrentUser) -> User:
    return user
