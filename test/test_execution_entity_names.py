"""Tests for the names session tracking shows for planned entities (content/executing.py)."""

from campaign_master.content import executing, planning


def _id(prefix: str, numeric: int) -> planning.ID:
    return planning.ID(prefix=prefix, numeric=numeric)


class TestEntityDisplayName:
    def test_name(self):
        character = planning.Character(obj_id=_id("C", 1), name="Grukk")
        assert executing.entity_display_name(character) == "Grukk"

    def test_name_is_trimmed(self):
        location = planning.Location(obj_id=_id("L", 1), name="  Old Mill \n")
        assert executing.entity_display_name(location) == "Old Mill"

    def test_name_preferred_over_description(self):
        point = planning.Point(obj_id=_id("P", 1), name="The Ambush", description="Bandits wait on the road.")
        assert executing.entity_display_name(point) == "The Ambush"

    def test_description_when_there_is_no_name(self):
        point = planning.Point(obj_id=_id("P", 2), description="Bandits wait on the road.")
        assert executing.entity_display_name(point) == "Bandits wait on the road."

    def test_rule_uses_first_line_of_description(self):
        rule = planning.Rule(obj_id=_id("R", 1), description="Flanking grants advantage\nOnly in melee.")
        assert executing.entity_display_name(rule) == "Flanking grants advantage"

    def test_long_description_is_shortened(self):
        objective = planning.Objective(obj_id=_id("O", 1), description="x" * 100)
        name = executing.entity_display_name(objective)
        assert len(name) == executing.DISPLAY_NAME_MAX
        assert name.endswith("...")

    def test_shortening_counts_characters(self):
        smile = "\U0001F642"
        character = planning.Character(obj_id=_id("C", 3), name=smile * 70)
        assert executing.entity_display_name(character) == smile * (executing.DISPLAY_NAME_MAX - 3) + "..."

    def test_plan_title(self):
        plan = planning.CampaignPlan(obj_id=_id("CampPlan", 1), title="The Curse of the Mill")
        assert executing.entity_display_name(plan) == "The Curse of the Mill"

    def test_nothing_to_show(self):
        assert executing.entity_display_name(planning.Character(obj_id=_id("C", 2))) == ""
        assert executing.entity_display_name(planning.Rule(obj_id=_id("R", 2), description="   ")) == ""

    def test_values_that_are_not_text_are_ignored(self):
        class Odd:
            name = 5
            description = None

        assert executing.entity_display_name(Odd()) == ""


class TestPlanEntityNames:
    def test_every_tracked_list_is_named(self):
        plan = planning.CampaignPlan(
            obj_id=_id("CampPlan", 1),
            title="Curse",
            characters=[
                planning.Character(obj_id=_id("C", 1), name="Grukk"),
                planning.Character(obj_id=_id("C", 2)),
            ],
            locations=[planning.Location(obj_id=_id("L", 1), name="Old Mill")],
            items=[planning.Item(obj_id=_id("I", 1), name="Silver Key")],
            storypoints=[planning.Point(obj_id=_id("P", 1), name="The Ambush")],
            objectives=[planning.Objective(obj_id=_id("O", 1), description="Lift the curse")],
            rules=[planning.Rule(obj_id=_id("R", 1), description="Flanking")],
        )

        assert executing.plan_entity_names(plan) == {
            str(_id("C", 1)): "Grukk",
            str(_id("L", 1)): "Old Mill",
            str(_id("I", 1)): "Silver Key",
            str(_id("P", 1)): "The Ambush",
            str(_id("O", 1)): "Lift the curse",
            str(_id("R", 1)): "Flanking",
        }

    def test_empty_plan(self):
        plan = planning.CampaignPlan(obj_id=_id("CampPlan", 2))
        assert executing.plan_entity_names(plan) == {}
