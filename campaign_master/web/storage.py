import pathlib
import uuid
from abc import ABC, abstractmethod

from fastapi import UploadFile

from ..util import get_basic_logger

logger = get_basic_logger(__name__)

LOCAL_URL_PREFIX = "/api/auth/uploads/"
"""Where LocalStorage's files are served (web/auth.py get_upload); a saved file's URL is this plus its key."""


def resolve_upload_path(upload_dir: pathlib.Path, relative: str) -> pathlib.Path | None:
    """
    The file `relative` names under upload_dir, or None when it leads anywhere else.

    The test is on whole path parts: a string prefix test would let "../uploads_old/x" through for an
    upload_dir named "uploads". The upload directory itself is not a file and is refused too.
    """
    root = upload_dir.resolve()
    candidate = (root / relative).resolve()
    if candidate == root or not candidate.is_relative_to(root):
        return None
    return candidate


class StorageBackend(ABC):
    @abstractmethod
    async def save(self, file: UploadFile, key: str) -> str:
        """Save a file and return its URL/path."""

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete a file by its key/path."""

    @abstractmethod
    def key_from_url(self, url: str) -> str | None:
        """The key of a file this backend saved, from the URL save() returned; None for any other URL."""


class LocalStorage(StorageBackend):
    def __init__(self, upload_dir: pathlib.Path):
        self.upload_dir = upload_dir
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> pathlib.Path:
        path = resolve_upload_path(self.upload_dir, key)
        if path is None:
            raise ValueError(f"Storage key leads outside the upload directory: {key!r}")
        return path

    async def save(self, file: UploadFile, key: str) -> str:
        file_path = self._path(key)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        contents = await file.read()
        file_path.write_bytes(contents)
        return f"{LOCAL_URL_PREFIX}{key}"

    async def delete(self, key: str) -> None:
        file_path = self._path(key)
        if file_path.is_file():
            file_path.unlink()

    def key_from_url(self, url: str) -> str | None:
        if url.startswith(LOCAL_URL_PREFIX):
            return url.removeprefix(LOCAL_URL_PREFIX)
        return None


class S3Storage(StorageBackend):
    def __init__(
        self,
        bucket: str,
        region: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        endpoint: str | None = None,
    ):
        import boto3

        kwargs: dict = {}
        if region:
            kwargs["region_name"] = region
        if access_key and secret_key:
            kwargs["aws_access_key_id"] = access_key
            kwargs["aws_secret_access_key"] = secret_key
        if endpoint:
            kwargs["endpoint_url"] = endpoint

        self.s3 = boto3.client("s3", **kwargs)
        self.bucket = bucket
        self.endpoint = endpoint
        self.region = region

    def _url_base(self) -> str:
        """What every saved object's URL starts with; the key follows it."""
        if self.endpoint:
            return f"{self.endpoint}/{self.bucket}/"
        return f"https://{self.bucket}.s3.{self.region or 'us-east-1'}.amazonaws.com/"

    async def save(self, file: UploadFile, key: str) -> str:
        contents = await file.read()
        self.s3.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=contents,
            ContentType=file.content_type or "application/octet-stream",
        )
        return f"{self._url_base()}{key}"

    async def delete(self, key: str) -> None:
        try:
            self.s3.delete_object(Bucket=self.bucket, Key=key)
        except Exception as e:
            logger.warning("Failed to delete S3 object %s: %s", key, e)

    def key_from_url(self, url: str) -> str | None:
        base = self._url_base()
        if url.startswith(base):
            return url.removeprefix(base)
        return None


def generate_file_key(user_id: int, extension: str) -> str:
    """A new, unique key for a user's profile picture. `extension` (".png") comes from the checked type."""
    return f"profile_pictures/{user_id}_{uuid.uuid4().hex}{extension}"


_storage: StorageBackend | None = None


def get_storage() -> StorageBackend:
    global _storage
    if _storage is not None:
        return _storage

    from .settings import Settings

    settings = Settings()
    if settings.s3_bucket:
        _storage = S3Storage(
            bucket=settings.s3_bucket,
            region=settings.s3_region,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            endpoint=settings.s3_endpoint,
        )
    else:
        _storage = LocalStorage(settings.upload_dir)
    return _storage
