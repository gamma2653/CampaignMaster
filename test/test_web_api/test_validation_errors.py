"""Model validation errors from planning.py should reach API clients as 422, not 500."""

from typing import Any, Callable

import pytest
from fastapi.testclient import TestClient

from .conftest import RESOURCE_CONFIGS


def _with(resource_name: str, **overrides: Any) -> dict[str, Any]:
    data = dict(RESOURCE_CONFIGS[resource_name]["create_data"])
    data.update(overrides)
    return data


INVALID_CREATES = [
    pytest.param("point", {"objective": {"prefix": "R", "numeric": 1}}, "objective", id="point-objective-prefix"),
    pytest.param("segment", {"start": {"prefix": "O", "numeric": 1}}, "start", id="segment-start-prefix"),
    pytest.param(
        "character", {"inventory": [{"prefix": "A", "numeric": 1}]}, "inventory", id="character-inventory-prefix"
    ),
    pytest.param(
        "location",
        {"neighboring_locations": [{"prefix": "P", "numeric": 1}]},
        "neighboring_locations",
        id="location-neighbor-prefix",
    ),
    pytest.param("point", {"objective": {"prefix": "O", "numeric": -1}}, "numeric", id="negative-numeric"),
    pytest.param("agent_config", {"max_tokens": 0}, "max_tokens", id="agent-max-tokens"),
    pytest.param("agent_config", {"temperature": 3.0}, "temperature", id="agent-temperature"),
    pytest.param("agent_config", {"provider_type": "opnai"}, "provider_type", id="agent-unknown-provider"),
    pytest.param(
        "arc",
        {
            "segments": [
                {
                    "obj_id": {"prefix": "S", "numeric": 1},
                    "name": "Bad Segment",
                    "description": "",
                    "start": {"prefix": "O", "numeric": 1},
                    "end": {"prefix": "P", "numeric": 0},
                }
            ]
        },
        "start",
        id="arc-segment-start-prefix",
    ),
]


@pytest.mark.parametrize("resource_name, overrides, field", INVALID_CREATES)
def test_invalid_create_returns_422(test_client: TestClient, resource_name: str, overrides: dict, field: str):
    endpoint = RESOURCE_CONFIGS[resource_name]["endpoint"]

    response = test_client.post(endpoint, json=_with(resource_name, **overrides))

    assert response.status_code == 422, response.text
    assert field in response.json()["detail"]


@pytest.mark.parametrize("resource_name, overrides, field", INVALID_CREATES)
def test_invalid_create_saves_nothing(test_client: TestClient, resource_name: str, overrides: dict, field: str):
    endpoint = RESOURCE_CONFIGS[resource_name]["endpoint"]

    test_client.post(endpoint, json=_with(resource_name, **overrides))

    response = test_client.get(endpoint)
    assert response.status_code == 200
    assert response.json() == []


def test_invalid_update_returns_422_and_keeps_stored_point(
    test_client: TestClient,
    create_test_resource: Callable,
):
    created = create_test_resource("point")
    numeric = created["obj_id"]["numeric"]
    endpoint = f"/api/campaign/p/{numeric}"

    update = dict(RESOURCE_CONFIGS["point"]["update_data"])
    update["obj_id"] = created["obj_id"]
    update["objective"] = {"prefix": "R", "numeric": 1}
    response = test_client.put(endpoint, json=update)

    assert response.status_code == 422, response.text
    assert "objective" in response.json()["detail"]

    stored = test_client.get(endpoint)
    assert stored.status_code == 200
    assert stored.json()["name"] == created["name"]
    assert stored.json()["objective"] is None


def test_invalid_agent_config_update_returns_422(
    test_client: TestClient,
    create_test_resource: Callable,
):
    created = create_test_resource("agent_config")
    numeric = created["obj_id"]["numeric"]

    update = dict(RESOURCE_CONFIGS["agent_config"]["update_data"])
    update["obj_id"] = created["obj_id"]
    update["temperature"] = -0.5
    response = test_client.put(f"/api/campaign/ag/{numeric}", json=update)

    assert response.status_code == 422, response.text
    assert "temperature" in response.json()["detail"]


def test_unknown_provider_update_returns_422_and_keeps_stored_config(
    test_client: TestClient,
    create_test_resource: Callable,
):
    created = create_test_resource("agent_config")
    numeric = created["obj_id"]["numeric"]
    endpoint = f"/api/campaign/ag/{numeric}"

    update = dict(RESOURCE_CONFIGS["agent_config"]["update_data"])
    update["obj_id"] = created["obj_id"]
    update["provider_type"] = "not-a-provider"
    response = test_client.put(endpoint, json=update)

    assert response.status_code == 422, response.text
    assert "provider_type" in response.json()["detail"]

    stored = test_client.get(endpoint)
    assert stored.status_code == 200
    assert stored.json()["provider_type"] == created["provider_type"]


def test_empty_provider_type_is_still_accepted(test_client: TestClient):
    response = test_client.post("/api/campaign/ag", json=_with("agent_config", provider_type=""))

    assert response.status_code == 200, response.text
    assert response.json()["provider_type"] == ""


def test_invalid_arc_update_returns_422(
    test_client: TestClient,
    create_test_resource: Callable,
):
    created = create_test_resource("arc")
    numeric = created["obj_id"]["numeric"]

    update = dict(RESOURCE_CONFIGS["arc"]["update_data"])
    update["obj_id"] = created["obj_id"]
    update["segments"] = [
        {
            "obj_id": {"prefix": "S", "numeric": 1},
            "name": "Bad Segment",
            "description": "",
            "start": {"prefix": "P", "numeric": 0},
            "end": {"prefix": "C", "numeric": 1},
        }
    ]
    response = test_client.put(f"/api/campaign/a/{numeric}", json=update)

    assert response.status_code == 422, response.text
    assert "end" in response.json()["detail"]


def test_invalid_campaign_update_returns_422_and_keeps_stored_plan(
    test_client: TestClient,
    create_test_resource: Callable,
):
    created = create_test_resource("campaign_plan")
    numeric = created["obj_id"]["numeric"]
    endpoint = f"/api/campaign/campplan/{numeric}"

    update = dict(RESOURCE_CONFIGS["campaign_plan"]["update_data"])
    update["obj_id"] = created["obj_id"]
    update["storypoints"] = [
        {
            "obj_id": "P-000001",
            "name": "Bad Point",
            "description": "",
            "objective": {"prefix": "R", "numeric": 1},
        }
    ]
    response = test_client.put(endpoint, json=update)

    assert response.status_code == 422, response.text
    assert "objective" in response.json()["detail"]

    stored = test_client.get(endpoint)
    assert stored.status_code == 200
    assert stored.json()["title"] == created["title"]
    assert stored.json()["storypoints"] == []
