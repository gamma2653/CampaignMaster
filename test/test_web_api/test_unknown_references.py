"""References to objects that do not exist are refused with 422, not saved with the link dropped."""

from typing import Any, Callable

from fastapi.testclient import TestClient

from .conftest import RESOURCE_CONFIGS

MISSING_OBJECTIVE = {"prefix": "O", "numeric": 999}


def _with(resource_name: str, **overrides: Any) -> dict[str, Any]:
    data = dict(RESOURCE_CONFIGS[resource_name]["create_data"])
    data.update(overrides)
    return data


def _update(resource_name: str, obj_id: dict, **overrides: Any) -> dict[str, Any]:
    data = dict(RESOURCE_CONFIGS[resource_name]["update_data"])
    data["obj_id"] = obj_id
    data.update(overrides)
    return data


def test_point_with_unknown_objective_returns_422(test_client: TestClient):
    response = test_client.post("/api/campaign/p", json=_with("point", objective=MISSING_OBJECTIVE))

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert "objective" in detail
    assert "O-000999" in detail


def test_point_with_unknown_objective_saves_nothing(test_client: TestClient):
    test_client.post("/api/campaign/p", json=_with("point", objective=MISSING_OBJECTIVE))

    response = test_client.get("/api/campaign/p")
    assert response.status_code == 200
    assert response.json() == []


def test_point_update_with_unknown_objective_returns_422_and_keeps_link(
    test_client: TestClient,
    create_test_resource: Callable,
):
    objective = create_test_resource("objective")
    point = create_test_resource("point", _with("point", objective=objective["obj_id"]))
    endpoint = f"/api/campaign/p/{point['obj_id']['numeric']}"

    response = test_client.put(endpoint, json=_update("point", point["obj_id"], objective=MISSING_OBJECTIVE))

    assert response.status_code == 422, response.text
    assert "objective" in response.json()["detail"]
    stored = test_client.get(endpoint).json()
    assert stored["name"] == point["name"]
    assert stored["objective"] == objective["obj_id"]


def test_point_with_placeholder_objective_is_accepted(test_client: TestClient):
    response = test_client.post("/api/campaign/p", json=_with("point", objective={"prefix": "O", "numeric": 0}))

    assert response.status_code == 200, response.text


def test_objective_with_unknown_prerequisite_returns_422_and_saves_nothing(
    test_client: TestClient,
    create_test_resource: Callable,
):
    known = create_test_resource("objective")

    response = test_client.post(
        "/api/campaign/o",
        json=_with("objective", prerequisites=[known["obj_id"], MISSING_OBJECTIVE]),
    )

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert "prerequisites" in detail
    assert "O-000999" in detail
    listed = test_client.get("/api/campaign/o").json()
    assert [o["obj_id"] for o in listed] == [known["obj_id"]]


def test_objective_update_with_unknown_prerequisite_returns_422_and_keeps_stored(
    test_client: TestClient,
    create_test_resource: Callable,
):
    created = create_test_resource("objective")
    endpoint = f"/api/campaign/o/{created['obj_id']['numeric']}"

    response = test_client.put(
        endpoint,
        json=_update("objective", created["obj_id"], prerequisites=[MISSING_OBJECTIVE]),
    )

    assert response.status_code == 422, response.text
    stored = test_client.get(endpoint).json()
    assert stored["description"] == created["description"]
    assert stored["prerequisites"] == []


def test_reference_to_another_users_objective_returns_422(
    test_client: TestClient,
    register_user: Callable,
):
    other_client, _ = register_user("otheruser", "other@example.com")
    theirs = other_client.post("/api/campaign/o", json=_with("objective"))
    assert theirs.status_code == 200, theirs.text

    response = test_client.post("/api/campaign/p", json=_with("point", objective=theirs.json()["obj_id"]))

    assert response.status_code == 422, response.text
