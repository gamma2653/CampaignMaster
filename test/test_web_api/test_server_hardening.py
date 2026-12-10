"""Sign-in, uploads and routing at the edges of the web server."""

import asyncio
from pathlib import Path

import fastapi
import pytest
from fastapi.responses import FileResponse
from fastapi.testclient import TestClient

from campaign_master.web import storage
from campaign_master.web.ai_api import router as ai_router
from campaign_master.web.storage import LocalStorage, S3Storage, resolve_upload_path

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


class TestRegister:
    def test_username_of_one_account_and_email_of_another_is_a_conflict(self, test_client: TestClient, register_user):
        register_user("other", "other@example.com")

        response = test_client.post(
            "/api/auth/register",
            json={"username": "testuser", "email": "other@example.com", "password": "pw123456"},
        )

        assert response.status_code == 409, response.text
        assert response.json()["detail"] == "Username already taken"

    def test_a_taken_email_alone_is_a_conflict(self, test_client: TestClient):
        response = test_client.post(
            "/api/auth/register",
            json={"username": "newname", "email": "test@example.com", "password": "pw123456"},
        )

        assert response.status_code == 409, response.text
        assert response.json()["detail"] == "Email already registered"


@pytest.fixture
def local_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> LocalStorage:
    backend = LocalStorage(tmp_path / "uploads")
    monkeypatch.setattr(storage, "_storage", backend)
    return backend


def _upload(client: TestClient, filename: str = "me.png", content_type: str = "image/png"):
    return client.post("/api/auth/profile/picture", files={"file": (filename, PNG, content_type)})


def _stored_path(backend: LocalStorage, url: str) -> Path:
    key = backend.key_from_url(url)
    assert key is not None, url
    return backend.upload_dir / key


class TestProfilePicture:
    def test_a_new_picture_replaces_the_old_file(self, test_client: TestClient, local_storage: LocalStorage):
        first = _upload(test_client).json()["profile_picture_url"]
        second = _upload(test_client).json()["profile_picture_url"]

        assert not _stored_path(local_storage, first).exists()
        assert _stored_path(local_storage, second).is_file()

    def test_the_extension_comes_from_the_type_not_the_file_name(
        self, test_client: TestClient, local_storage: LocalStorage
    ):
        response = _upload(test_client, filename="page.html", content_type="image/png")

        assert response.status_code == 200, response.text
        assert response.json()["profile_picture_url"].endswith(".png")

    def test_a_failed_save_keeps_the_old_picture(
        self,
        test_app: fastapi.FastAPI,
        test_client: TestClient,
        local_storage: LocalStorage,
        monkeypatch: pytest.MonkeyPatch,
    ):
        old = _upload(test_client).json()["profile_picture_url"]

        async def broken_save(file, key):
            raise OSError("disk full")

        monkeypatch.setattr(local_storage, "save", broken_save)
        client = TestClient(test_app, raise_server_exceptions=False)
        client.headers["Authorization"] = test_client.headers["Authorization"]

        response = _upload(client)

        assert response.status_code == 500
        assert _stored_path(local_storage, old).is_file()
        assert test_client.get("/api/auth/me").json()["profile_picture"] == old


class TestUploadPaths:
    def test_a_file_inside_the_upload_directory(self, tmp_path: Path):
        root = tmp_path / "uploads"

        resolved = resolve_upload_path(root, "profile_pictures/a.png")

        assert resolved == (root / "profile_pictures" / "a.png").resolve()

    @pytest.mark.parametrize(
        "relative",
        ["../uploads_old/secret.txt", "../secret.txt", "profile_pictures/../../secret.txt", "", "."],
    )
    def test_anything_else_is_refused(self, tmp_path: Path, relative: str):
        assert resolve_upload_path(tmp_path / "uploads", relative) is None

    def test_an_absolute_path_is_refused(self, tmp_path: Path):
        assert resolve_upload_path(tmp_path / "uploads", str(tmp_path / "secret.txt")) is None

    def test_local_storage_deletes_nothing_outside_its_directory(self, tmp_path: Path):
        outside = tmp_path / "keep.txt"
        outside.write_text("keep")
        backend = LocalStorage(tmp_path / "uploads")

        with pytest.raises(ValueError):
            asyncio.run(backend.delete("../keep.txt"))

        assert outside.is_file()


def _s3(endpoint: str | None = None, region: str | None = None) -> S3Storage:
    """An S3Storage without a client (boto3 is not needed to map URLs to keys)."""
    backend = S3Storage.__new__(S3Storage)
    backend.bucket = "pictures"
    backend.endpoint = endpoint
    backend.region = region
    return backend


class TestStorageKeys:
    def test_local_url_gives_its_key(self, tmp_path: Path):
        backend = LocalStorage(tmp_path / "uploads")

        assert backend.key_from_url("/api/auth/uploads/profile_pictures/1_a.png") == "profile_pictures/1_a.png"
        assert backend.key_from_url("https://pictures.s3.us-east-1.amazonaws.com/profile_pictures/1_a.png") is None

    def test_aws_url_gives_its_key(self):
        url = "https://pictures.s3.eu-west-1.amazonaws.com/profile_pictures/1_a.png"

        assert _s3(region="eu-west-1").key_from_url(url) == "profile_pictures/1_a.png"

    def test_endpoint_url_gives_its_key(self):
        url = "http://minio:9000/pictures/profile_pictures/1_a.png"

        assert _s3(endpoint="http://minio:9000").key_from_url(url) == "profile_pictures/1_a.png"

    def test_a_url_the_backend_did_not_make_gives_none(self):
        assert _s3().key_from_url("/api/auth/uploads/profile_pictures/1_a.png") is None


@pytest.fixture
def ai_app(test_app: fastapi.FastAPI) -> fastapi.FastAPI:
    test_app.include_router(ai_router, prefix="/api")
    return test_app


class TestAIEndpoints:
    @pytest.mark.parametrize(
        "method, path",
        [
            ("get", "/api/ai/providers"),
            ("get", "/api/ai/models/openai"),
            ("post", "/api/ai/complete"),
            ("post", "/api/ai/test"),
            ("post", "/api/ai/refine-notes"),
            ("post", "/api/ai/extract-entity-notes"),
        ],
    )
    def test_need_a_signed_in_user(self, ai_app: fastapi.FastAPI, method: str, path: str):
        client = TestClient(ai_app)

        response = client.get(path) if method == "get" else client.post(path, json={})

        assert response.status_code == 401, response.text

    def test_an_anonymous_caller_cannot_have_the_server_use_its_environment(
        self, ai_app: fastapi.FastAPI, monkeypatch: pytest.MonkeyPatch
    ):
        monkeypatch.setenv("CM_TEST_SECRET", "s3cret")

        response = TestClient(ai_app).post(
            "/api/ai/test",
            json={
                "provider_type": "openai",
                "api_key": "$CM_TEST_SECRET",
                "base_url": "http://127.0.0.1:9",
                "model": "m",
            },
        )

        assert response.status_code == 401

    def test_providers_are_listed_for_a_signed_in_user(self, ai_app: fastapi.FastAPI, test_client: TestClient):
        response = test_client.get("/api/ai/providers")

        assert response.status_code == 200, response.text

    @pytest.mark.parametrize(
        "path, body",
        [
            ("/api/ai/complete", {"prompt": "Hello"}),
            ("/api/ai/refine-notes", {"raw_notes": "Notes"}),
            (
                "/api/ai/extract-entity-notes",
                {"raw_session_notes": "Notes", "entity_name": "Mira", "entity_type": "Character"},
            ),
        ],
    )
    def test_a_missing_provider_is_a_400_not_a_200(
        self, ai_app: fastapi.FastAPI, test_client: TestClient, path: str, body: dict
    ):
        response = test_client.post(path, json=body)

        assert response.status_code == 400, response.text
        assert "provider_type and model are required" in response.json()["detail"]

    def test_an_unset_environment_key_is_a_400(
        self, ai_app: fastapi.FastAPI, test_client: TestClient, monkeypatch: pytest.MonkeyPatch
    ):
        monkeypatch.delenv("CM_TEST_UNSET_KEY", raising=False)

        response = test_client.post(
            "/api/ai/refine-notes",
            json={"raw_notes": "Notes", "provider_type": "openai", "model": "m", "api_key": "$CM_TEST_UNSET_KEY"},
        )

        assert response.status_code == 400, response.text
        assert "CM_TEST_UNSET_KEY" in response.json()["detail"]


class TestRouting:
    @pytest.mark.parametrize("path", ["api", "api/campaign/nope", "api/ai/unknown"])
    def test_an_unknown_api_path_is_a_404_not_the_app_page(self, path: str):
        from campaign_master.web.app import spa_router

        with pytest.raises(fastapi.HTTPException) as raised:
            asyncio.run(spa_router(path))

        assert raised.value.status_code == 404

    @pytest.mark.parametrize("path", ["campaign/plan/1", "apiary"])
    def test_other_paths_still_get_the_app_page(self, path: str):
        from campaign_master.web.app import spa_router

        assert isinstance(asyncio.run(spa_router(path)), FileResponse)

    def test_the_id_service_placeholder_is_gone(self, test_client: TestClient):
        assert test_client.get("/api/id_service").status_code == 404
