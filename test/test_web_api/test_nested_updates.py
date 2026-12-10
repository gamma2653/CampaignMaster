"""Edits to objects held by another (a plan's contents, an arc's segments) are saved, not dropped."""

from typing import Any, Callable

import pytest
from fastapi.testclient import TestClient

from .conftest import RESOURCE_CONFIGS

EDITED = "Edited in the plan"


def _plan_update(plan: dict, **collections: Any) -> dict:
    data = dict(RESOURCE_CONFIGS["campaign_plan"]["update_data"])
    data["obj_id"] = plan["obj_id"]
    data.update(collections)
    return data


PLAN_CONTENTS = [
    pytest.param("point", "storypoints", "name", id="storypoint"),
    pytest.param("arc", "storyline", "name", id="arc"),
    pytest.param("character", "characters", "backstory", id="character"),
    pytest.param("location", "locations", "description", id="location"),
    pytest.param("item", "items", "type_", id="item"),
    pytest.param("rule", "rules", "effect", id="rule"),
    pytest.param("objective", "objectives", "description", id="objective"),
]


@pytest.mark.parametrize("resource_name, collection, field", PLAN_CONTENTS)
def test_plan_update_saves_an_edit_to_its_contents(
    test_client: TestClient,
    create_test_resource: Callable,
    resource_name: str,
    collection: str,
    field: str,
):
    member = create_test_resource(resource_name)
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"
    added = test_client.put(endpoint, json=_plan_update(plan, **{collection: [member]}))
    assert added.status_code == 200, added.text

    edited = dict(member, **{field: EDITED})
    response = test_client.put(endpoint, json=_plan_update(plan, **{collection: [edited]}))

    assert response.status_code == 200, response.text
    assert response.json()[collection][0][field] == EDITED
    stored_plan = test_client.get(endpoint).json()
    assert stored_plan[collection][0][field] == EDITED
    member_endpoint = f"{RESOURCE_CONFIGS[resource_name]['endpoint']}/{member['obj_id']['numeric']}"
    assert test_client.get(member_endpoint).json()[field] == EDITED


@pytest.mark.parametrize("resource_name, collection, field", PLAN_CONTENTS)
def test_plan_update_creates_a_new_member(
    test_client: TestClient,
    create_test_resource: Callable,
    resource_name: str,
    collection: str,
    field: str,
):
    """A member added in the plan's form (a placeholder ID, numeric 0) is created, rules included."""
    prefix = RESOURCE_CONFIGS[resource_name]["prefix"]
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"
    new_member = dict(
        RESOURCE_CONFIGS[resource_name]["create_data"],
        obj_id={"prefix": prefix, "numeric": 0},
        **{field: EDITED},
    )

    response = test_client.put(endpoint, json=_plan_update(plan, **{collection: [new_member]}))

    assert response.status_code == 200, response.text
    members = response.json()[collection]
    assert len(members) == 1
    created_id = members[0]["obj_id"]
    assert created_id["prefix"] == prefix
    assert created_id["numeric"] > 0
    assert test_client.get(endpoint).json()[collection][0][field] == EDITED
    member_endpoint = f"{RESOURCE_CONFIGS[resource_name]['endpoint']}/{created_id['numeric']}"
    stored = test_client.get(member_endpoint)
    assert stored.status_code == 200, stored.text
    assert stored.json()[field] == EDITED


def test_plan_update_gives_a_new_member_an_id_of_its_own_type(
    test_client: TestClient,
    create_test_resource: Callable,
):
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"
    new_point = dict(RESOURCE_CONFIGS["point"]["create_data"], obj_id={"prefix": "R", "numeric": 0})

    response = test_client.put(endpoint, json=_plan_update(plan, storypoints=[new_point]))

    assert response.status_code == 200, response.text
    created_id = response.json()["storypoints"][0]["obj_id"]
    assert created_id["prefix"] == "P"
    assert test_client.get(f"/api/campaign/p/{created_id['numeric']}").status_code == 200


def test_plan_update_saves_a_story_points_new_objective(
    test_client: TestClient,
    create_test_resource: Callable,
):
    point = create_test_resource("point")
    objective = create_test_resource("objective")
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"
    test_client.put(endpoint, json=_plan_update(plan, storypoints=[point]))

    linked = dict(point, objective=objective["obj_id"])
    response = test_client.put(endpoint, json=_plan_update(plan, storypoints=[linked]))

    assert response.status_code == 200, response.text
    assert response.json()["storypoints"][0]["objective"] == objective["obj_id"]


@pytest.fixture
def points(create_test_resource: Callable) -> tuple[dict, dict]:
    return create_test_resource("point"), create_test_resource("point")


@pytest.fixture
def segment(create_test_resource: Callable, points: tuple[dict, dict]) -> dict:
    first, second = points
    return create_test_resource(
        "segment",
        {"name": "Approach", "description": "", "start": first["obj_id"], "end": second["obj_id"]},
    )


def _arc_update(arc: dict, segments: list[dict]) -> dict:
    data = dict(RESOURCE_CONFIGS["arc"]["update_data"])
    data["obj_id"] = arc["obj_id"]
    data["segments"] = segments
    return data


def test_arc_update_adds_an_existing_segment(
    test_client: TestClient,
    create_test_resource: Callable,
    segment: dict,
):
    arc = create_test_resource("arc")
    endpoint = f"/api/campaign/a/{arc['obj_id']['numeric']}"

    response = test_client.put(endpoint, json=_arc_update(arc, [segment]))

    assert response.status_code == 200, response.text
    assert [s["obj_id"] for s in response.json()["segments"]] == [segment["obj_id"]]
    assert [s["obj_id"] for s in test_client.get(endpoint).json()["segments"]] == [segment["obj_id"]]


def test_arc_update_saves_an_edit_to_a_segment(
    test_client: TestClient,
    create_test_resource: Callable,
    points: tuple[dict, dict],
    segment: dict,
):
    first, _ = points
    arc = create_test_resource("arc")
    endpoint = f"/api/campaign/a/{arc['obj_id']['numeric']}"
    test_client.put(endpoint, json=_arc_update(arc, [segment]))

    edited = dict(segment, name="Ambush", end=first["obj_id"])
    response = test_client.put(endpoint, json=_arc_update(arc, [edited]))

    assert response.status_code == 200, response.text
    saved = response.json()["segments"][0]
    assert saved["name"] == "Ambush"
    assert saved["end"] == first["obj_id"]
    stored = test_client.get(f"/api/campaign/s/{segment['obj_id']['numeric']}").json()
    assert stored["name"] == "Ambush"


def test_arc_update_removes_a_segment_but_keeps_it(
    test_client: TestClient,
    create_test_resource: Callable,
    segment: dict,
):
    arc = create_test_resource("arc")
    endpoint = f"/api/campaign/a/{arc['obj_id']['numeric']}"
    test_client.put(endpoint, json=_arc_update(arc, [segment]))

    response = test_client.put(endpoint, json=_arc_update(arc, []))

    assert response.status_code == 200, response.text
    assert response.json()["segments"] == []
    assert test_client.get(f"/api/campaign/s/{segment['obj_id']['numeric']}").status_code == 200


def test_arc_update_creates_a_new_segment(test_client: TestClient, create_test_resource: Callable):
    arc = create_test_resource("arc")
    endpoint = f"/api/campaign/a/{arc['obj_id']['numeric']}"
    new_segment = {
        "obj_id": {"prefix": "S", "numeric": 0},
        "name": "Added in the arc",
        "description": "",
        "start": {"prefix": "P", "numeric": 0},
        "end": {"prefix": "P", "numeric": 0},
    }

    response = test_client.put(endpoint, json=_arc_update(arc, [new_segment]))

    assert response.status_code == 200, response.text
    segments = response.json()["segments"]
    assert len(segments) == 1
    assert segments[0]["name"] == "Added in the arc"
    assert segments[0]["obj_id"]["numeric"] > 0


PLACEHOLDER_POINT = {"prefix": "P", "numeric": 0}


@pytest.mark.parametrize("resource_name, collection, field", PLAN_CONTENTS)
def test_plan_update_creates_a_new_member(
    test_client: TestClient,
    create_test_resource: Callable,
    resource_name: str,
    collection: str,
    field: str,
):
    # The plan form adds a member with the placeholder numeric 0. A rule used to be refused with a 500.
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"
    prefix = RESOURCE_CONFIGS[resource_name]["prefix"]
    new_member = dict(RESOURCE_CONFIGS[resource_name]["create_data"], obj_id={"prefix": prefix, "numeric": 0})

    response = test_client.put(endpoint, json=_plan_update(plan, **{collection: [new_member]}))

    assert response.status_code == 200, response.text
    saved = response.json()[collection]
    assert len(saved) == 1
    assert saved[0]["obj_id"]["prefix"] == prefix
    assert saved[0]["obj_id"]["numeric"] > 0
    assert saved[0][field] == new_member[field]
    member_endpoint = f"{RESOURCE_CONFIGS[resource_name]['endpoint']}/{saved[0]['obj_id']['numeric']}"
    assert test_client.get(member_endpoint).json()[field] == new_member[field]


def test_plan_update_refuses_a_member_whose_id_is_another_type(
    test_client: TestClient,
    create_test_resource: Callable,
):
    character = create_test_resource("character")
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"
    as_point = {"obj_id": character["obj_id"], "name": "Not a point", "description": "", "objective": None}

    response = test_client.put(endpoint, json=_plan_update(plan, storypoints=[as_point]))

    assert response.status_code == 422, response.text
    assert "storypoints[0].obj_id" in response.json()["detail"]
    assert test_client.get("/api/campaign/p").json() == []
    assert test_client.get(endpoint).json()["storypoints"] == []


def test_plan_update_refuses_a_member_without_an_id(
    test_client: TestClient,
    create_test_resource: Callable,
):
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"
    no_id = {"name": "No ID", "description": "", "objective": None}

    response = test_client.put(endpoint, json=_plan_update(plan, storypoints=[no_id]))

    assert response.status_code == 422, response.text
    assert "storypoints[0].obj_id" in response.json()["detail"]
    assert test_client.get("/api/campaign/p").json() == []


def test_arc_update_refuses_a_segment_whose_id_is_another_type(
    test_client: TestClient,
    create_test_resource: Callable,
    points: tuple[dict, dict],
):
    first, _ = points
    arc = create_test_resource("arc")
    endpoint = f"/api/campaign/a/{arc['obj_id']['numeric']}"
    not_a_segment = {
        "obj_id": first["obj_id"],
        "name": "Not a segment",
        "description": "",
        "start": PLACEHOLDER_POINT,
        "end": PLACEHOLDER_POINT,
    }

    response = test_client.put(endpoint, json=_arc_update(arc, [not_a_segment]))

    assert response.status_code == 422, response.text
    assert "segments[0].obj_id" in response.json()["detail"]
    assert test_client.get("/api/campaign/s").json() == []
    assert test_client.get(endpoint).json()["segments"] == []


def test_plan_update_refuses_an_arcs_segment_whose_id_is_another_type(
    test_client: TestClient,
    create_test_resource: Callable,
    points: tuple[dict, dict],
):
    first, _ = points
    arc = create_test_resource("arc")
    plan = create_test_resource("campaign_plan")
    endpoint = f"/api/campaign/campplan/{plan['obj_id']['numeric']}"
    not_a_segment = {
        "obj_id": first["obj_id"],
        "name": "Not a segment",
        "description": "",
        "start": PLACEHOLDER_POINT,
        "end": PLACEHOLDER_POINT,
    }

    response = test_client.put(endpoint, json=_plan_update(plan, storyline=[dict(arc, segments=[not_a_segment])]))

    assert response.status_code == 422, response.text
    assert "storyline[0].segments[0].obj_id" in response.json()["detail"]
    assert test_client.get("/api/campaign/s").json() == []
    assert test_client.get(endpoint).json()["storyline"] == []
