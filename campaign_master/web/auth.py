import uuid
from typing import TYPE_CHECKING

import bcrypt
import fastapi
from fastapi import Depends, Header, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session as SASession

from ..content.database import get_session_factory
from ..content.models import AuthToken, AuthUser, ProtoUser
from ..util import get_basic_logger

if TYPE_CHECKING:
    from .storage import StorageBackend

logger = get_basic_logger(__name__)

router = fastapi.APIRouter()

ADMIN_USERNAME = "admin"
ADMIN_EMAIL = "admin@localhost"
ADMIN_DEFAULT_PASSWORD = "admin"


def ensure_admin_user() -> None:
    """Ensure an AuthUser account exists for the default admin ProtoUser (id=0).

    Creates the admin account with default credentials if it doesn't already exist.
    The password should be changed after first login in production environments.
    """
    session = get_session_factory()()
    try:
        existing = session.execute(select(AuthUser).where(AuthUser.proto_user_id == 0)).scalar_one_or_none()

        if existing is not None:
            return

        admin = AuthUser(
            username=ADMIN_USERNAME,
            email=ADMIN_EMAIL,
            full_name="Administrator",
            hashed_password=_hash_password(ADMIN_DEFAULT_PASSWORD),
            proto_user_id=0,
        )
        session.add(admin)
        session.commit()
        logger.info("Created default admin AuthUser for proto_user_id=0")
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    full_name: str | None = None


class ProfileUpdateRequest(BaseModel):
    username: str | None = None
    email: str | None = None
    full_name: str | None = None


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str


class UserResponse(BaseModel):
    username: str
    email: str
    full_name: str | None = None
    proto_user_id: int
    profile_picture: str | None = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


async def get_authenticated_user(authorization: str | None = Header(default=None)) -> AuthUser:
    """FastAPI dependency that extracts and validates the Bearer token,
    returning the authenticated AuthUser (with proto_user_id)."""
    if not authorization or not authorization.startswith("Bearer "):
        raise fastapi.HTTPException(status_code=401, detail="Not authenticated")

    token_str = authorization.removeprefix("Bearer ")

    session = get_session_factory()()
    try:
        token = session.execute(select(AuthToken).where(AuthToken.token == token_str)).scalar_one_or_none()

        if token is None:
            raise fastapi.HTTPException(status_code=401, detail="Invalid or expired token")

        user = token.user
        # Ensure proto_user_id is loaded before closing session
        _ = user.proto_user_id
        return user
    finally:
        session.close()


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest):
    session = get_session_factory()()
    try:
        user = session.execute(select(AuthUser).where(AuthUser.username == request.username)).scalar_one_or_none()

        if user is None or not _verify_password(request.password, user.hashed_password):
            raise fastapi.HTTPException(status_code=401, detail="Invalid username or password")

        token = AuthToken(token=str(uuid.uuid4()), user_id=user.id)
        session.add(token)
        session.commit()

        return AuthResponse(
            access_token=token.token,
            token_type="bearer",
            user=_user_response(user),
        )
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@router.post("/register", response_model=AuthResponse)
async def register(request: RegisterRequest):
    session = get_session_factory()()
    try:
        # Looked up one at a time: the username and the email may each belong to a different account,
        # and a single OR query would then find two rows.
        if (
            session.execute(select(AuthUser).where(AuthUser.username == request.username)).scalar_one_or_none()
            is not None
        ):
            raise fastapi.HTTPException(status_code=409, detail="Username already taken")
        if session.execute(select(AuthUser).where(AuthUser.email == request.email)).scalar_one_or_none() is not None:
            raise fastapi.HTTPException(status_code=409, detail="Email already registered")

        # Create a ProtoUser for this new account
        proto_user = ProtoUser()
        session.add(proto_user)
        session.flush()

        user = AuthUser(
            username=request.username,
            email=request.email,
            full_name=request.full_name,
            hashed_password=_hash_password(request.password),
            proto_user_id=proto_user.id,
        )
        session.add(user)
        session.flush()

        token = AuthToken(token=str(uuid.uuid4()), user_id=user.id)
        session.add(token)
        session.commit()

        return AuthResponse(
            access_token=token.token,
            token_type="bearer",
            user=_user_response(user),
        )
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _user_response(user: AuthUser) -> UserResponse:
    return UserResponse(
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        proto_user_id=user.proto_user_id,
        profile_picture=user.profile_picture,
    )


@router.get("/me", response_model=UserResponse)
async def get_current_user(user: AuthUser = Depends(get_authenticated_user)):
    return _user_response(user)


@router.post("/logout")
async def logout(request: fastapi.Request):
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token_str = auth_header.removeprefix("Bearer ")
        session = get_session_factory()()
        try:
            token = session.execute(select(AuthToken).where(AuthToken.token == token_str)).scalar_one_or_none()
            if token:
                session.delete(token)
                session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    return {"message": "Logged out"}


ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
}
"""
The picture types accepted, each with the extension a saved picture gets. The extension comes from the
type that was checked, never from the uploaded file's name: a PNG named page.html would otherwise be
stored, and served back, as HTML.
"""
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5MB


@router.put("/profile", response_model=UserResponse)
async def update_profile(
    request: ProfileUpdateRequest,
    user: AuthUser = Depends(get_authenticated_user),
):
    session = get_session_factory()()
    try:
        db_user = session.execute(select(AuthUser).where(AuthUser.id == user.id)).scalar_one()

        if request.username is not None and request.username != db_user.username:
            existing = session.execute(
                select(AuthUser).where(AuthUser.username == request.username)
            ).scalar_one_or_none()
            if existing is not None:
                raise fastapi.HTTPException(status_code=409, detail="Username already taken")
            db_user.username = request.username

        if request.email is not None and request.email != db_user.email:
            existing = session.execute(select(AuthUser).where(AuthUser.email == request.email)).scalar_one_or_none()
            if existing is not None:
                raise fastapi.HTTPException(status_code=409, detail="Email already registered")
            db_user.email = request.email

        if request.full_name is not None:
            db_user.full_name = request.full_name

        session.commit()
        session.refresh(db_user)
        return _user_response(db_user)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@router.put("/password")
async def change_password(
    request: PasswordChangeRequest,
    user: AuthUser = Depends(get_authenticated_user),
):
    session = get_session_factory()()
    try:
        db_user = session.execute(select(AuthUser).where(AuthUser.id == user.id)).scalar_one()

        if not _verify_password(request.current_password, db_user.hashed_password):
            raise fastapi.HTTPException(status_code=400, detail="Current password is incorrect")

        db_user.hashed_password = _hash_password(request.new_password)
        session.commit()
        return {"message": "Password updated successfully"}
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@router.post("/profile/picture")
async def upload_profile_picture(
    file: UploadFile,
    user: AuthUser = Depends(get_authenticated_user),
):
    extension = ALLOWED_IMAGE_TYPES.get(file.content_type or "")
    if extension is None:
        raise fastapi.HTTPException(
            status_code=400,
            detail="Invalid file type. Allowed: JPEG, PNG, GIF, WebP",
        )

    contents = await file.read()
    if len(contents) > MAX_IMAGE_SIZE:
        raise fastapi.HTTPException(status_code=400, detail="File too large. Maximum size is 5MB")
    await file.seek(0)

    from .storage import generate_file_key, get_storage

    storage = get_storage()
    key = generate_file_key(user.id, extension)

    session = get_session_factory()()
    old_picture: str | None = None
    url: str | None = None
    try:
        db_user = session.execute(select(AuthUser).where(AuthUser.id == user.id)).scalar_one()
        old_picture = db_user.profile_picture
        url = await storage.save(file, key)
        db_user.profile_picture = url
        session.commit()
    except Exception:
        session.rollback()
        if url is not None:
            # Saved but never recorded: nothing points at it.
            await _delete_quietly(storage, key)
        raise
    finally:
        session.close()

    # The old picture goes only once the new one is saved and recorded. Deleted first, a failed save
    # left the profile pointing at a file that was gone.
    old_key = storage.key_from_url(old_picture) if old_picture else None
    if old_key and old_key != key:
        await _delete_quietly(storage, old_key)
    return {"profile_picture_url": url}


async def _delete_quietly(storage: "StorageBackend", key: str) -> None:
    """Delete a stored file, logging rather than raising if that fails."""
    try:
        await storage.delete(key)
    except Exception as e:
        logger.warning("Failed to delete stored file %s: %s", key, e)


@router.get("/uploads/{file_path:path}")
async def get_upload(
    file_path: str,
    user: AuthUser = Depends(get_authenticated_user),
):
    """Serve uploaded files with header-based authentication."""
    from .settings import Settings
    from .storage import resolve_upload_path

    # Prevent directory traversal
    requested = resolve_upload_path(Settings().upload_dir, file_path)
    if requested is None:
        raise fastapi.HTTPException(status_code=400, detail="Invalid file path")

    if not requested.is_file():
        raise fastapi.HTTPException(status_code=404, detail="File not found")

    return FileResponse(requested)
