"""Campaign executions that reference plans or entities that do not exist are refused with 422."""

from typing import Any, Callable

from fastapi.testclient import TestClient

from .conftest import RESOURCE_CONFIGS

MISSING_PLAN = {"prefix": "CampPlan", "numeric": 999}
MISSING_CHARACTER = {"prefix": "C", "numeric": 999}


def _with(resource_name: str, **overrides: Any) -> dict[str, Any]:
    data = dict(RESOURCE_CONFIGS[resource_name]["create_data"])
    data.update(overrides)
    return data


def _entry(entity_id: dict) -> dict[str, Any]:
    return {
        "entity_id": entity_id,
        "entity_type": "Character",
        "status": "in_progress",
        "raw_notes": "",
        "refined_notes": "",
    }


def test_execution_with_unknown_plan_returns_422_and_saves_nothing(test_client: TestClient):
    response = test_client.post("/api/campaign/ex", json=_with("campaign_execution", campaign_plan_id=MISSING_PLAN))

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert "campaign_plan_id" in detail
    assert "999" in detail
    assert test_client.get("/api/campaign/ex").json() == []


def test_execution_whose_plan_is_not_a_plan_returns_422(
    test_client: TestClient,
    create_test_resource: Callable,
):
    character = create_test_resource("character")

    response = test_client.post(
        "/api/campaign/ex",
        json=_with("campaign_execution", campaign_plan_id=character["obj_id"]),
    )

    assert response.status_code == 422, response.text
    assert "not a campaign plan" in response.json()["detail"]
    assert test_client.get("/api/campaign/ex").json() == []


def test_execution_with_unknown_entry_entity_returns_422_and_saves_nothing(test_client: TestClient):
    response = test_client.post(
        "/api/campaign/ex",
        json=_with("campaign_execution", entries=[_entry(MISSING_CHARACTER)]),
    )

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert "entries[0].entity_id" in detail
    assert "C-000999" in detail
    assert test_client.get("/api/campaign/ex").json() == []


def test_execution_with_existing_plan_and_entity_is_saved(
    test_client: TestClient,
    create_test_resource: Callable,
):
    plan = create_test_resource("campaign_plan")
    character = create_test_resource("character")

    response = test_client.post(
        "/api/campaign/ex",
        json=_with(
            "campaign_execution",
            campaign_plan_id=plan["obj_id"],
            entries=[_entry(character["obj_id"])],
        ),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["campaign_plan_id"] == plan["obj_id"]
    assert body["entries"][0]["entity_id"] == character["obj_id"]


def test_execution_with_another_users_plan_returns_422(
    test_client: TestClient,
    register_user: Callable,
):
    other_client, _ = register_user("otheruser", "other@example.com")
    theirs = other_client.post("/api/campaign/campplan", json=_with("campaign_plan"))
    assert theirs.status_code == 200, theirs.text

    response = test_client.post(
        "/api/campaign/ex",
        json=_with("campaign_execution", campaign_plan_id=theirs.json()["obj_id"]),
    )

    assert response.status_code == 422, response.text


def test_execution_update_with_unknown_entity_returns_422_and_keeps_stored(
    test_client: TestClient,
    create_test_resource: Callable,
):
    execution = create_test_resource("campaign_execution")
    endpoint = f"/api/campaign/ex/{execution['obj_id']['numeric']}"
    data = _with(
        "campaign_execution",
        obj_id=execution["obj_id"],
        title="Changed",
        entries=[_entry(MISSING_CHARACTER)],
    )

    response = test_client.put(endpoint, json=data)

    assert response.status_code == 422, response.text
    assert "entries[0].entity_id" in response.json()["detail"]
    stored = test_client.get(endpoint).json()
    assert stored["title"] == execution["title"]
    assert stored["entries"] == []


def test_execution_update_keeps_references_to_objects_deleted_since(
    test_client: TestClient,
    create_test_resource: Callable,
):
    character = create_test_resource("character")
    entries = [_entry(character["obj_id"])]
    execution = create_test_resource("campaign_execution", _with("campaign_execution", entries=entries))
    deleted = test_client.delete(f"/api/campaign/c/{character['obj_id']['numeric']}")
    assert deleted.status_code == 200, deleted.text
    endpoint = f"/api/campaign/ex/{execution['obj_id']['numeric']}"

    data = _with("campaign_execution", obj_id=execution["obj_id"], title="Notes added later", entries=entries)

    response = test_client.put(endpoint, json=data)

    assert response.status_code == 200, response.text
    assert test_client.get(endpoint).json()["title"] == "Notes added later"
