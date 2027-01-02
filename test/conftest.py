"""Pytest configuration and fixtures for CampaignMaster tests."""

import gc
from typing import Iterator

import fastapi
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from campaign_master.content import database
from campaign_master.content.models import Base


@pytest.fixture(scope="session", autouse=True)
def test_engine() -> Iterator[Engine]:
    """
    Session-scoped fixture that makes an in-memory SQLite database the active one.

    It is autouse, so no test can reach the real database (campaignmaster.db or DB_db_scheme), even one
    without db_session: an Object built without an obj_id asks content.api for an ID, and the web app's
    lifespan creates tables. The schema is created here, so such code finds empty tables.
    """
    engine = database.configure_test_database(
        db_scheme="sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    yield engine
    database.reset_to_default_database()


def _destroy_widgets() -> None:
    """
    Has Qt destroy every widget that is left, each with its children.

    Only widgets without a parent are deleted here: the top-level ones include popups that belong to a combo box
    or a menu bar, which destroys them itself.
    """
    from PySide6 import QtCore, QtWidgets

    for widget in QtWidgets.QApplication.topLevelWidgets():
        if widget.parent() is None:
            widget.deleteLater()
    # No event loop runs in the tests, so deferred deletions have to be asked for
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete.value)


@pytest.fixture(autouse=True)
def collect_qt_objects(request: pytest.FixtureRequest) -> Iterator[None]:
    """
    Destroys the Qt widgets a GUI test leaves behind, here on the main thread.

    A form and its AI fields refer to each other, so only the garbage collector frees them. It runs on whichever
    thread triggers it. In a later web test that can be the TestClient's worker thread, and destroying a widget
    outside the GUI thread can crash the process. So Qt destroys the widgets first, in its own order, and the
    collector is left with Python objects that no longer own a widget.
    """
    yield
    if "qapp" in request.fixturenames:
        _destroy_widgets()
        gc.collect()


@pytest.fixture(scope="function")
def db_session(test_engine: Engine):
    """
    Function-scoped fixture that provides a clean database for each test.

    Recreates all tables before the test, and again after it, so the next test (with or without this
    fixture) starts from empty tables rather than from this test's data or a dropped schema.
    """
    Base.metadata.drop_all(test_engine)
    Base.metadata.create_all(test_engine)
    yield
    Base.metadata.drop_all(test_engine)
    Base.metadata.create_all(test_engine)


@pytest.fixture(scope="function")
def test_app(db_session) -> fastapi.FastAPI:
    """
    Creates a fresh FastAPI app with API and auth routers for testing.
    """
    app = fastapi.FastAPI()

    from campaign_master.web.api import router as api_router
    from campaign_master.web.auth import router as auth_router

    app.include_router(api_router, prefix="/api")
    app.include_router(auth_router, prefix="/api/auth")

    return app


def _register_user(client: TestClient, username: str, email: str, password: str = "testpass123") -> str:
    """Register a user and return the auth token."""
    response = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "password": password,
        },
    )
    assert response.status_code == 200, f"Failed to register user: {response.text}"
    return response.json()["access_token"]


@pytest.fixture(scope="function")
def test_client(test_app: fastapi.FastAPI) -> Iterator[TestClient]:
    """
    TestClient for API tests, uses test database.

    Registers a default test user and includes auth headers
    on all requests via a wrapper.
    """
    with TestClient(test_app) as client:
        # Register a default test user
        token = _register_user(client, "testuser", "test@example.com")
        client.headers["Authorization"] = f"Bearer {token}"
        yield client
