"""References to objects that do not exist are refused with 422, not saved with the link dropped."""

from typing import Any, Callable

from fastapi.testclient import TestClient

from .conftest import RESOURCE_CONFIGS

MISSING_OBJECTIVE = {"prefix": "O", "numeric": 999}
MISSING_POINT = {"prefix": "P", "numeric": 999}
PLACEHOLDER_POINT = {"prefix": "P", "numeric": 0}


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


def test_segment_with_unknown_start_returns_422_and_saves_nothing(
    test_client: TestClient,
    create_test_resource: Callable,
):
    point = create_test_resource("point")

    response = test_client.post(
        "/api/campaign/s",
        json=_with("segment", start=MISSING_POINT, end=point["obj_id"]),
    )

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert "start" in detail
    assert "P-000999" in detail
    assert test_client.get("/api/campaign/s").json() == []


def test_segment_with_unknown_end_returns_422(
    test_client: TestClient,
    create_test_resource: Callable,
):
    point = create_test_resource("point")

    response = test_client.post(
        "/api/campaign/s",
        json=_with("segment", start=point["obj_id"], end=MISSING_POINT),
    )

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert "end" in detail
    assert "P-000999" in detail


def test_segment_update_with_unknown_end_returns_422_and_keeps_points(
    test_client: TestClient,
    create_test_resource: Callable,
):
    first = create_test_resource("point")
    second = create_test_resource("point")
    segment = create_test_resource("segment", _with("segment", start=first["obj_id"], end=second["obj_id"]))
    endpoint = f"/api/campaign/s/{segment['obj_id']['numeric']}"

    response = test_client.put(
        endpoint,
        json=_update("segment", segment["obj_id"], start=first["obj_id"], end=MISSING_POINT),
    )

    assert response.status_code == 422, response.text
    assert "end" in response.json()["detail"]
    stored = test_client.get(endpoint).json()
    assert stored["name"] == segment["name"]
    assert stored["start"] == first["obj_id"]
    assert stored["end"] == second["obj_id"]


def test_segment_with_placeholder_points_is_accepted(test_client: TestClient):
    response = test_client.post(
        "/api/campaign/s",
        json=_with("segment", start=PLACEHOLDER_POINT, end=PLACEHOLDER_POINT),
    )

    assert response.status_code == 200, response.text


def _embedded_segment(start: dict, end: dict) -> dict[str, Any]:
    return {
        "obj_id": {"prefix": "S", "numeric": 999},
        "name": "Embedded Segment",
        "description": "A segment embedded in an arc",
        "start": start,
        "end": end,
    }


def test_arc_with_unknown_segment_start_returns_422_and_saves_nothing(
    test_client: TestClient,
    create_test_resource: Callable,
):
    point = create_test_resource("point")

    response = test_client.post(
        "/api/campaign/a",
        json=_with("arc", segments=[_embedded_segment(MISSING_POINT, point["obj_id"])]),
    )

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert "segments[0].start" in detail
    assert "P-000999" in detail
    assert test_client.get("/api/campaign/a").json() == []


def test_arc_with_unknown_segment_end_names_its_position(
    test_client: TestClient,
    create_test_resource: Callable,
):
    point = create_test_resource("point")

    response = test_client.post(
        "/api/campaign/a",
        json=_with(
            "arc",
            segments=[
                _embedded_segment(point["obj_id"], point["obj_id"]),
                _embedded_segment(point["obj_id"], MISSING_POINT),
            ],
        ),
    )

    assert response.status_code == 422, response.text
    assert "segments[1].end" in response.json()["detail"]


def test_arc_update_with_unknown_segment_point_returns_422_and_keeps_arc(
    test_client: TestClient,
    create_test_resource: Callable,
):
    arc = create_test_resource("arc")
    endpoint = f"/api/campaign/a/{arc['obj_id']['numeric']}"

    response = test_client.put(
        endpoint,
        json=_update("arc", arc["obj_id"], segments=[_embedded_segment(MISSING_POINT, PLACEHOLDER_POINT)]),
    )

    assert response.status_code == 422, response.text
    assert "segments[0].start" in response.json()["detail"]
    stored = test_client.get(endpoint).json()
    assert stored["name"] == arc["name"]
