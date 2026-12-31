"""What the web app's saves rely on: the token, zero and empty values, and the IDs a save gives back."""

from typing import Any, Callable

import fastapi
import pytest
from fastapi.testclient import TestClient

from campaign_master.content import planning

from .conftest import RESOURCE_CONFIGS

NO_POINT = {"prefix": "P", "numeric": 0}


def _new(prefix: str, name: str, **fields: Any) -> dict:
    """A member as the plan's form adds it, with a placeholder ID."""
    return {"obj_id": {"prefix": prefix, "numeric": 0}, "name": name, "description": "", **fields}


@pytest.mark.parametrize(
    "method, path",
    [("POST", "/api/campaign/p"), ("PUT", "/api/campaign/p/1"), ("DELETE", "/api/campaign/p/1")],
)
def test_story_point_writes_need_the_token(test_app: fastapi.FastAPI, method: str, path: str):
    response = TestClient(test_app).request(method, path, json=RESOURCE_CONFIGS["point"]["create_data"])

    assert response.status_code == 401


def test_second_plan_save_with_the_returned_ids_creates_nothing(
    test_client: TestClient,
    create_test_resource: Callable,
):
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"
    segments = [_new("S", name, start=NO_POINT, end=NO_POINT) for name in ("One", "Two")]
    edited = dict(
        plan,
        storypoints=[_new("P", "First"), _new("P", "Second")],
        storyline=[_new("A", "Arc", segments=segments)],
    )

    first = test_client.put(endpoint, json=edited)
    assert first.status_code == 200, first.text
    saved = first.json()

    # The web form gives new members their IDs by ascending number, in the order it sent them.
    points = {p["name"]: p["obj_id"]["numeric"] for p in saved["storypoints"]}
    assert 0 < points["First"] < points["Second"]
    saved_segments = {s["name"]: s["obj_id"]["numeric"] for s in saved["storyline"][0]["segments"]}
    assert 0 < saved_segments["One"] < saved_segments["Two"]

    second = test_client.put(endpoint, json=saved)
    assert second.status_code == 200, second.text
    assert len(test_client.get("/api/campaign/p").json()) == 2
    assert len(test_client.get("/api/campaign/a").json()) == 1
    assert len(test_client.get("/api/campaign/s").json()) == 2


def test_plan_save_keeps_a_zero_attribute(test_client: TestClient, create_test_resource: Callable):
    character = create_test_resource("character")
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"

    response = test_client.put(endpoint, json=dict(plan, characters=[dict(character, attributes={"Luck": 0})]))

    assert response.status_code == 200, response.text
    assert test_client.get(endpoint).json()["characters"][0]["attributes"] == {"Luck": 0}


def test_agent_temperature_of_zero_is_kept(test_client: TestClient, create_test_resource: Callable):
    agent = create_test_resource("agent_config")
    endpoint = f"/api/campaign/ag/{agent['obj_id']['numeric']}"

    response = test_client.put(endpoint, json=dict(agent, temperature=0))

    assert response.status_code == 200, response.text
    assert test_client.get(endpoint).json()["temperature"] == 0


def test_full_name_can_be_cleared(test_client: TestClient):
    test_client.put("/api/auth/profile", json={"full_name": "Game Master"})
    assert test_client.get("/api/auth/me").json()["full_name"] == "Game Master"

    response = test_client.put("/api/auth/profile", json={"full_name": ""})

    assert response.status_code == 200, response.text
    assert test_client.get("/api/auth/me").json()["full_name"] == ""


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("override, expected", [(0.0, 0.0), (None, 0.9)])
def test_ai_service_keeps_a_temperature_override_of_zero(
    monkeypatch: pytest.MonkeyPatch,
    override: float | None,
    expected: float,
    streaming: bool,
):
    pytest.importorskip("PySide6.QtCore")
    from campaign_master.ai.protocol import CompletionResponse
    from campaign_master.ai.service import AICompletionService

    requests = []

    class FakeProvider:
        def complete(self, request):
            requests.append(request)
            return CompletionResponse(text="ok", finish_reason="stop")

        def complete_streaming(self, request):
            requests.append(request)
            return iter(["ok"])

    service = AICompletionService()
    agent = planning.AgentConfig(obj_id="AG-000001", temperature=0.9, max_tokens=300)
    monkeypatch.setattr(service, "_enabled", True)
    monkeypatch.setattr(service, "_provider", FakeProvider())
    monkeypatch.setattr(service, "_default_agent", agent)

    complete = service.complete_streaming if streaming else service.complete
    complete("Once upon a time", temperature=override)

    assert requests[0].temperature == expected
    assert requests[0].max_tokens == 300
