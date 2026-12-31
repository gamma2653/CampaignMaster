"""Tests for campaign files and saving plans from the desktop GUI (no Qt needed)."""

import json

import pytest

from campaign_master.content import api as content_api
from campaign_master.content import planning
from campaign_master.gui.plan_storage import dump_plan, load_plan, object_data, save_plan


def _linked_plan() -> planning.CampaignPlan:
    """A plan whose objects refer to each other, some of them to objects later in the plan (six links)."""
    return planning.CampaignPlan(
        obj_id="CampPlan-9",
        title="Die Rückkehr",
        summary="First line\nSecond line",
        storypoints=[planning.Point(obj_id="P-21", name="Gate", objective="O-11")],
        storyline=[
            planning.Arc(
                obj_id="A-51",
                name="Main",
                segments=[planning.Segment(obj_id="S-71", name="Opening", start="P-21")],
            )
        ],
        characters=[
            planning.Character(
                obj_id="C-41", name="Hero", attributes={"luck": -2}, storylines=["A-51"], inventory=["I-31"]
            )
        ],
        locations=[
            planning.Location(obj_id="L-61", name="Keep", neighboring_locations=["L-62"]),
            planning.Location(obj_id="L-62", name="Mill"),
        ],
        items=[planning.Item(obj_id="I-31", name="Lamp")],
        rules=[planning.Rule(obj_id="R-81", description="No magic", components=["magic"])],
        objectives=[
            planning.Objective(obj_id="O-11", description="Open the gate", prerequisites=["O-12"]),
            planning.Objective(obj_id="O-12", description="Find the key"),
        ],
    )


def _assert_linked(plan: planning.CampaignPlan) -> None:
    """Every link of _linked_plan is there and leads to the right object, whatever the IDs are."""
    objectives = {o.description: o for o in plan.objectives}
    locations = {loc.name: loc for loc in plan.locations}
    arc, hero, segment = plan.storyline[0], plan.characters[0], plan.storyline[0].segments[0]
    assert plan.storypoints[0].objective == objectives["Open the gate"].obj_id
    assert objectives["Open the gate"].prerequisites == [objectives["Find the key"].obj_id]
    assert segment.start == plan.storypoints[0].obj_id
    assert segment.end.numeric == 0
    assert hero.storylines == [arc.obj_id]
    assert hero.inventory == [plan.items[0].obj_id]
    assert locations["Keep"].neighboring_locations == [locations["Mill"].obj_id]


def test_file_holds_every_id():
    data = json.loads(dump_plan(_linked_plan()))
    assert data["obj_id"] == "CampPlan-000009"
    assert data["storypoints"][0]["obj_id"] == "P-000021"
    assert data["storyline"][0]["segments"][0]["obj_id"] == "S-000071"


def test_import_gives_new_ids_and_keeps_links(db_session):
    plan, dropped = load_plan(dump_plan(_linked_plan()))

    assert dropped == 0
    assert plan.title == "Die Rückkehr"
    assert plan.obj_id == planning.ID(prefix="CampPlan", numeric=1)
    assert plan.storypoints[0].obj_id == planning.ID(prefix="P", numeric=1)
    _assert_linked(plan)


def test_imported_plan_can_be_saved_with_its_links(db_session):
    plan, _ = load_plan(dump_plan(_linked_plan()))

    assert save_plan(plan) is True

    stored = content_api.retrieve_object(plan.obj_id)
    assert isinstance(stored, planning.CampaignPlan)
    _assert_linked(stored)
    assert stored.summary == "First line\nSecond line"
    assert stored.characters[0].attributes == {"luck": -2}
    assert stored.rules[0].components == ["magic"]


def test_saving_again_updates_without_duplicates(db_session):
    plan, _ = load_plan(dump_plan(_linked_plan()))
    save_plan(plan)

    plan.title = "Changed"
    plan.storypoints[0].name = "Broken gate"
    assert save_plan(plan) is False

    assert len(content_api.retrieve_objects(planning.CampaignPlan)) == 1
    assert len(content_api.retrieve_objects(planning.Point)) == 1
    assert len(content_api.retrieve_objects(planning.Segment)) == 1
    stored = content_api.retrieve_object(plan.obj_id)
    assert stored.title == "Changed"
    assert stored.storypoints[0].name == "Broken gate"
    _assert_linked(stored)


def test_ids_the_database_does_not_know_are_kept(db_session):
    """Each update would otherwise give such an object an ID of its own, and store it again."""
    plan = _linked_plan()
    assert save_plan(plan) is True
    assert save_plan(plan) is False

    for object_type, count in ((planning.Point, 1), (planning.Segment, 1), (planning.Rule, 1), (planning.Location, 2)):
        assert len(content_api.retrieve_objects(object_type)) == count
    stored = content_api.retrieve_object(plan.obj_id)
    assert isinstance(stored, planning.CampaignPlan)
    assert stored.storypoints[0].obj_id == planning.ID(prefix="P", numeric=21)
    _assert_linked(stored)


def test_importing_an_export_leaves_the_stored_campaign_alone(db_session):
    original, _ = load_plan(dump_plan(_linked_plan()))
    save_plan(original)
    before = object_data(content_api.retrieve_object(original.obj_id))

    copy, _ = load_plan(dump_plan(original))
    copy.title = "Copy"
    copy.storypoints[0].name = "Other"
    save_plan(copy)

    assert copy.obj_id != original.obj_id
    assert object_data(content_api.retrieve_object(original.obj_id)) == before


def test_file_without_ids_imports_without_links(db_session):
    """Files exported by earlier versions name objects by IDs that no object in the file has."""
    plan, dropped = load_plan(json.dumps(_linked_plan().model_dump(mode="json")))

    assert dropped == 6
    assert plan.storypoints[0].name == "Gate"
    assert plan.storypoints[0].objective is None
    assert plan.storyline[0].segments[0].start.numeric == 0
    assert plan.characters[0].inventory == []
    assert save_plan(plan) is True


@pytest.mark.parametrize("text", ["not json", "[]", "{}", '{"title": "One", "campaign_plan_id": "CampPlan-1"}'])
def test_other_files_are_refused(db_session, text):
    with pytest.raises(ValueError):
        load_plan(text)
    assert content_api.retrieve_ids() == []
