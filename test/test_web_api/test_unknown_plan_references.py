"""A plan update refuses contents that reference objects that do not exist, as their own endpoints do (422)."""

from typing import Any, Callable

import pytest
from fastapi.testclient import TestClient

from .conftest import RESOURCE_CONFIGS

MISSING_OBJECTIVE = {"prefix": "O", "numeric": 999}
MISSING_POINT = {"prefix": "P", "numeric": 999}
MISSING_ITEM = {"prefix": "I", "numeric": 999}
MISSING_ARC = {"prefix": "A", "numeric": 999}
MISSING_LOCATION = {"prefix": "L", "numeric": 999}


def _plan_update(plan: dict, **collections: Any) -> dict:
    data = dict(RESOURCE_CONFIGS["campaign_plan"]["update_data"])
    data["obj_id"] = plan["obj_id"]
    data.update(collections)
    return data


def _segment(start: dict, end: dict) -> dict:
    return {
        "obj_id": {"prefix": "S", "numeric": 0},
        "name": "Ambush",
        "description": "",
        "start": start,
        "end": end,
    }


UNKNOWN_REFERENCES = [
    pytest.param(
        "point",
        "storypoints",
        {"objective": MISSING_OBJECTIVE},
        "storypoints[0].objective",
        "O-000999",
        id="storypoint-objective",
    ),
    pytest.param(
        "arc",
        "storyline",
        {"segments": [_segment(MISSING_POINT, {"prefix": "P", "numeric": 0})]},
        "storyline[0].segments[0].start",
        "P-000999",
        id="arc-segment-start",
    ),
    pytest.param(
        "arc",
        "storyline",
        {"segments": [_segment({"prefix": "P", "numeric": 0}, MISSING_POINT)]},
        "storyline[0].segments[0].end",
        "P-000999",
        id="arc-segment-end",
    ),
    pytest.param(
        "character",
        "characters",
        {"inventory": [MISSING_ITEM]},
        "characters[0].inventory",
        "I-000999",
        id="character-inventory",
    ),
    pytest.param(
        "character",
        "characters",
        {"storylines": [MISSING_ARC]},
        "characters[0].storylines",
        "A-000999",
        id="character-storylines",
    ),
    pytest.param(
        "location",
        "locations",
        {"neighboring_locations": [MISSING_LOCATION]},
        "locations[0].neighboring_locations",
        "L-000999",
        id="location-neighbors",
    ),
    pytest.param(
        "objective",
        "objectives",
        {"prerequisites": [MISSING_OBJECTIVE]},
        "objectives[0].prerequisites",
        "O-000999",
        id="objective-prerequisites",
    ),
]


@pytest.mark.parametrize("resource_name, collection, overrides, field, missing", UNKNOWN_REFERENCES)
def test_plan_update_with_an_unknown_reference_returns_422_and_changes_nothing(
    test_client: TestClient,
    create_test_resource: Callable,
    resource_name: str,
    collection: str,
    overrides: dict,
    field: str,
    missing: str,
):
    member = create_test_resource(resource_name)
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"

    response = test_client.put(endpoint, json=_plan_update(plan, **{collection: [dict(member, **overrides)]}))

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert field in detail
    assert missing in detail
    stored_plan = test_client.get(endpoint).json()
    assert stored_plan["title"] == plan["title"]
    assert stored_plan[collection] == []
    member_endpoint = f"{RESOURCE_CONFIGS[resource_name]['endpoint']}/{member['obj_id']['numeric']}"
    stored_member = test_client.get(member_endpoint).json()
    for key in overrides:
        assert stored_member[key] == member[key]


def test_plan_update_with_a_new_member_with_an_unknown_reference_creates_nothing(
    test_client: TestClient,
    create_test_resource: Callable,
):
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"
    new_character = dict(
        RESOURCE_CONFIGS["character"]["create_data"],
        obj_id={"prefix": "C", "numeric": 0},
        inventory=[MISSING_ITEM],
    )

    response = test_client.put(endpoint, json=_plan_update(plan, characters=[new_character]))

    assert response.status_code == 422, response.text
    assert "characters[0].inventory" in response.json()["detail"]
    assert test_client.get("/api/campaign/c").json() == []
    assert test_client.get(endpoint).json()["characters"] == []


def test_plan_update_with_another_users_object_returns_422(
    test_client: TestClient,
    create_test_resource: Callable,
    register_user: Callable,
):
    other_client, _ = register_user("otheruser", "other@example.com")
    theirs = other_client.post("/api/campaign/i", json=RESOURCE_CONFIGS["item"]["create_data"])
    assert theirs.status_code == 200, theirs.text
    character = create_test_resource("character")
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"

    response = test_client.put(
        endpoint,
        json=_plan_update(plan, characters=[dict(character, inventory=[theirs.json()["obj_id"]])]),
    )

    assert response.status_code == 422, response.text
    assert "characters[0].inventory" in response.json()["detail"]


def test_plan_update_keeps_existing_references_and_placeholders(
    test_client: TestClient,
    create_test_resource: Callable,
):
    item = create_test_resource("item")
    character = create_test_resource("character")
    arc = create_test_resource("arc")
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"
    placeholder = {"prefix": "P", "numeric": 0}

    response = test_client.put(
        endpoint,
        json=_plan_update(
            plan,
            characters=[dict(character, inventory=[item["obj_id"]])],
            storyline=[dict(arc, segments=[_segment(placeholder, placeholder)])],
        ),
    )

    assert response.status_code == 200, response.text
    stored = test_client.get(endpoint).json()
    assert stored["characters"][0]["inventory"] == [item["obj_id"]]
    assert len(stored["storyline"][0]["segments"]) == 1


def test_a_deleted_item_leaves_the_plan_and_only_a_stale_form_is_refused(
    test_client: TestClient,
    create_test_resource: Callable,
):
    """
    Deleting an item takes it out of every inventory, so a plan reloaded after the delete saves as it is.
    Only a form loaded before the delete still sends the reference, and that is refused by name.
    """
    item = create_test_resource("item")
    character = create_test_resource("character")
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"
    stale_form = _plan_update(plan, characters=[dict(character, inventory=[item["obj_id"]])])
    assert test_client.put(endpoint, json=stale_form).status_code == 200

    deleted = test_client.delete(f"{RESOURCE_CONFIGS['item']['endpoint']}/{item['obj_id']['numeric']}")
    assert deleted.status_code == 200, deleted.text

    reloaded = test_client.get(endpoint).json()
    assert reloaded["characters"][0]["inventory"] == []
    saved = test_client.put(endpoint, json=dict(reloaded, title="Saved after reload"))
    assert saved.status_code == 200, saved.text

    response = test_client.put(endpoint, json=stale_form)

    assert response.status_code == 422, response.text
    assert "characters[0].inventory" in response.json()["detail"]
