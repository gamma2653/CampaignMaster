"""Characters and locations that reference objects that do not exist are refused with 422."""

from typing import Any, Callable

from fastapi.testclient import TestClient

from .conftest import RESOURCE_CONFIGS

MISSING_ITEM = {"prefix": "I", "numeric": 999}
MISSING_ARC = {"prefix": "A", "numeric": 999}
MISSING_LOCATION = {"prefix": "L", "numeric": 999}


def _with(resource_name: str, **overrides: Any) -> dict[str, Any]:
    data = dict(RESOURCE_CONFIGS[resource_name]["create_data"])
    data.update(overrides)
    return data


def _update(resource_name: str, obj_id: dict, **overrides: Any) -> dict[str, Any]:
    data = dict(RESOURCE_CONFIGS[resource_name]["update_data"])
    data["obj_id"] = obj_id
    data.update(overrides)
    return data


def test_character_with_unknown_inventory_item_returns_422_and_saves_nothing(test_client: TestClient):
    response = test_client.post("/api/campaign/c", json=_with("character", inventory=[MISSING_ITEM]))

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert "inventory" in detail
    assert "I-000999" in detail
    assert test_client.get("/api/campaign/c").json() == []


def test_character_with_unknown_storyline_returns_422(test_client: TestClient):
    response = test_client.post("/api/campaign/c", json=_with("character", storylines=[MISSING_ARC]))

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert "storylines" in detail
    assert "A-000999" in detail
    assert test_client.get("/api/campaign/c").json() == []


def test_character_update_with_unknown_item_returns_422_and_keeps_stored(
    test_client: TestClient,
    create_test_resource: Callable,
):
    character = create_test_resource("character")
    endpoint = f"/api/campaign/c/{character['obj_id']['numeric']}"

    response = test_client.put(
        endpoint,
        json=_update("character", character["obj_id"], inventory=[MISSING_ITEM]),
    )

    assert response.status_code == 422, response.text
    assert "inventory" in response.json()["detail"]
    stored = test_client.get(endpoint).json()
    assert stored["name"] == character["name"]
    assert stored["inventory"] == []


def test_character_with_another_users_item_returns_422(
    test_client: TestClient,
    register_user: Callable,
):
    other_client, _ = register_user("otheruser", "other@example.com")
    theirs = other_client.post("/api/campaign/i", json=_with("item"))
    assert theirs.status_code == 200, theirs.text

    response = test_client.post("/api/campaign/c", json=_with("character", inventory=[theirs.json()["obj_id"]]))

    assert response.status_code == 422, response.text


def test_location_with_unknown_neighbor_returns_422_and_saves_nothing(test_client: TestClient):
    response = test_client.post(
        "/api/campaign/l",
        json=_with("location", neighboring_locations=[MISSING_LOCATION]),
    )

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert "neighboring_locations" in detail
    assert "L-000999" in detail
    assert test_client.get("/api/campaign/l").json() == []


def test_location_update_with_unknown_neighbor_returns_422_and_keeps_stored(
    test_client: TestClient,
    create_test_resource: Callable,
):
    location = create_test_resource("location")
    endpoint = f"/api/campaign/l/{location['obj_id']['numeric']}"

    response = test_client.put(
        endpoint,
        json=_update("location", location["obj_id"], neighboring_locations=[MISSING_LOCATION]),
    )

    assert response.status_code == 422, response.text
    assert "neighboring_locations" in response.json()["detail"]
    stored = test_client.get(endpoint).json()
    assert stored["name"] == location["name"]
    assert stored["neighboring_locations"] == []
