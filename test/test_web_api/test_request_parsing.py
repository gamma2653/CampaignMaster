"""A malformed reference or an unknown status in a request is the client's error (422), not the server's (500)."""

from typing import Any, Callable

import pytest
from fastapi.testclient import TestClient

from .conftest import RESOURCE_CONFIGS


def _with(resource_name: str, **overrides: Any) -> dict[str, Any]:
    data = dict(RESOURCE_CONFIGS[resource_name]["create_data"])
    data.update(overrides)
    return data


MALFORMED_CREATES = [
    pytest.param("point", {"objective": {"wrong_key": "value"}}, "objective", id="point-objective-no-keys"),
    pytest.param(
        "objective", {"prerequisites": [{"prefix": "O"}]}, "prerequisites[0]", id="objective-prerequisite-no-numeric"
    ),
    pytest.param("segment", {"start": {"prefix": "P", "numeric": "first"}}, "start", id="segment-start-not-a-number"),
    pytest.param("segment", {"end": {"numeric": 1}}, "end", id="segment-end-no-prefix"),
    pytest.param("character", {"inventory": [{"prefix": "I"}]}, "inventory[0]", id="character-inventory-no-numeric"),
    pytest.param("character", {"storylines": [{"numeric": 1}]}, "storylines[0]", id="character-storyline-no-prefix"),
    pytest.param("location", {"neighboring_locations": [{}]}, "neighboring_locations[0]", id="location-neighbor-empty"),
    pytest.param("arc", {"segments": [{"name": "No IDs"}]}, "segments[0].obj_id", id="arc-segment-no-id"),
    pytest.param(
        "arc",
        {
            "segments": [
                {
                    "obj_id": {"prefix": "S", "numeric": 0},
                    "start": {"prefix": "P"},
                    "end": {"prefix": "P", "numeric": 0},
                }
            ]
        },
        "segments[0].start",
        id="arc-segment-start-no-numeric",
    ),
    pytest.param(
        "campaign_execution", {"campaign_plan_id": {"numeric": 0}}, "campaign_plan_id", id="execution-plan-no-prefix"
    ),
    pytest.param(
        "campaign_execution",
        {"entries": [{"entity_id": {"prefix": "C"}}]},
        "entries[0].entity_id",
        id="execution-entry-no-numeric",
    ),
]


@pytest.mark.parametrize("resource_name, overrides, field", MALFORMED_CREATES)
def test_malformed_reference_in_a_create_is_a_422(
    test_client: TestClient, resource_name: str, overrides: dict, field: str
):
    endpoint = RESOURCE_CONFIGS[resource_name]["endpoint"]

    response = test_client.post(endpoint, json=_with(resource_name, **overrides))

    assert response.status_code == 422, response.text
    assert field in response.json()["detail"]
    assert test_client.get(endpoint).json() == []


MALFORMED_UPDATES = [
    pytest.param("point", {"objective": {"prefix": "O"}}, "objective", "name", id="point"),
    pytest.param("segment", {"start": {}}, "start", "name", id="segment"),
    pytest.param("character", {"inventory": [{"prefix": "I"}]}, "inventory[0]", "name", id="character"),
    pytest.param(
        "location", {"neighboring_locations": [{"numeric": 1}]}, "neighboring_locations[0]", "name", id="location"
    ),
    pytest.param(
        "objective",
        {"prerequisites": [{"prefix": "O", "numeric": "first"}]},
        "prerequisites[0]",
        "description",
        id="objective",
    ),
    pytest.param(
        "campaign_execution", {"campaign_plan_id": {"prefix": "CampPlan"}}, "campaign_plan_id", "title", id="execution"
    ),
]


@pytest.mark.parametrize("resource_name, overrides, field, kept", MALFORMED_UPDATES)
def test_malformed_reference_in_an_update_is_a_422_and_changes_nothing(
    test_client: TestClient,
    create_test_resource: Callable,
    resource_name: str,
    overrides: dict,
    field: str,
    kept: str,
):
    created = create_test_resource(resource_name)
    endpoint = f"{RESOURCE_CONFIGS[resource_name]['endpoint']}/{created['obj_id']['numeric']}"
    update = dict(RESOURCE_CONFIGS[resource_name]["update_data"])
    update["obj_id"] = created["obj_id"]
    update.update(overrides)

    response = test_client.put(endpoint, json=update)

    assert response.status_code == 422, response.text
    assert field in response.json()["detail"]
    assert test_client.get(endpoint).json()[kept] == created[kept]


def test_a_reference_that_is_not_an_object_is_rejected_by_the_request_model(
    test_client: TestClient, create_test_resource: Callable
):
    # References are declared as dicts, so FastAPI answers a non-object itself, with its own error list.
    created = create_test_resource("objective")
    endpoint = f"{RESOURCE_CONFIGS['objective']['endpoint']}/{created['obj_id']['numeric']}"
    update = dict(RESOURCE_CONFIGS["objective"]["update_data"])
    update["obj_id"] = created["obj_id"]
    update["prerequisites"] = ["not an object"]

    response = test_client.put(endpoint, json=update)

    assert response.status_code == 422, response.text
    assert ["body", "prerequisites", 0] in [error["loc"] for error in response.json()["detail"]]
    assert test_client.get(endpoint).json()["description"] == created["description"]


def test_an_unknown_entry_status_is_a_422(test_client: TestClient):
    entries = [{"entity_id": {"prefix": "C", "numeric": 0}, "status": "finished"}]

    response = test_client.post("/api/campaign/ex", json=_with("campaign_execution", entries=entries))

    assert response.status_code == 422, response.text
    assert "status" in response.text
    assert test_client.get("/api/campaign/ex").json() == []


def test_an_unknown_refinement_mode_is_a_422(test_client: TestClient):
    response = test_client.post("/api/campaign/ex", json=_with("campaign_execution", refinement_mode="poetic"))

    assert response.status_code == 422, response.text
    assert "refinement_mode" in response.text


def test_known_status_and_mode_still_round_trip(test_client: TestClient):
    entries = [{"entity_id": {"prefix": "C", "numeric": 0}, "entity_type": "Character", "status": "completed"}]

    response = test_client.post(
        "/api/campaign/ex",
        json=_with("campaign_execution", refinement_mode="structured", entries=entries),
    )

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["refinement_mode"] == "structured"
    assert result["entries"][0]["status"] == "completed"
