"""Validation rules on the Pydantic planning models (no database needed).

Every object is given an explicit obj_id so that construction never calls
content_api.generate_id().
"""

import pytest
from pydantic import ValidationError

from campaign_master.content import planning


class TestIDValidation:
    def test_negative_numeric_rejected(self):
        with pytest.raises(ValidationError, match="zero or greater"):
            planning.ID(prefix="P", numeric=-1)

    def test_zero_numeric_allowed(self):
        assert planning.ID(prefix="P", numeric=0).numeric == 0


class TestReferencePrefixes:
    def test_point_objective_must_be_objective(self):
        with pytest.raises(ValidationError, match="objective must reference a 'O' ID"):
            planning.Point(obj_id="P-000001", objective=planning.ID(prefix="R", numeric=1))

    def test_point_objective_accepts_objective_and_none(self):
        point = planning.Point(obj_id="P-000001", objective=planning.ID(prefix="O", numeric=1))
        assert point.objective == planning.ID(prefix="O", numeric=1)
        assert planning.Point(obj_id="P-000002", objective=None).objective is None

    @pytest.mark.parametrize("field", ["start", "end"])
    def test_segment_endpoints_must_be_points(self, field):
        with pytest.raises(ValidationError, match=f"{field} must reference a 'P' ID"):
            planning.Segment(obj_id="S-000001", **{field: planning.ID(prefix="O", numeric=1)})

    def test_segment_default_endpoints_are_valid(self):
        segment = planning.Segment(obj_id="S-000001")
        assert segment.start.prefix == "P"
        assert segment.end.prefix == "P"

    def test_character_inventory_must_be_items(self):
        with pytest.raises(ValidationError, match="inventory must reference a 'I' ID"):
            planning.Character(
                obj_id="C-000001",
                inventory=[planning.ID(prefix="I", numeric=1), planning.ID(prefix="L", numeric=2)],
            )

    def test_character_storylines_must_be_arcs(self):
        with pytest.raises(ValidationError, match="storylines must reference a 'A' ID"):
            planning.Character(obj_id="C-000001", storylines=[planning.ID(prefix="S", numeric=1)])

    def test_character_valid_references(self):
        character = planning.Character(
            obj_id="C-000001",
            inventory=[planning.ID(prefix="I", numeric=1)],
            storylines=[planning.ID(prefix="A", numeric=1)],
        )
        assert len(character.inventory) == 1
        assert len(character.storylines) == 1

    def test_location_neighbors_must_be_locations(self):
        with pytest.raises(ValidationError, match="neighboring_locations must reference a 'L' ID"):
            planning.Location(obj_id="L-000001", neighboring_locations=[planning.ID(prefix="C", numeric=1)])

    def test_objective_prerequisites_unrestricted(self):
        objective = planning.Objective(
            obj_id="O-000001",
            prerequisites=[planning.ID(prefix="O", numeric=2), planning.ID(prefix="I", numeric=3)],
        )
        assert len(objective.prerequisites) == 2


class TestLocationCoords:
    @pytest.mark.parametrize(
        "coords",
        [None, (0.0, 0.0), (90.0, 180.0), (-90.0, -180.0), (10.5, 20.5, -11034.0), (1.0, 2.0, 9000.0)],
    )
    def test_valid_coords_are_kept(self, coords):
        assert planning.Location(obj_id="L-000001", coords=coords).coords == coords

    @pytest.mark.parametrize(
        ("coords", "named"),
        [
            ((float("nan"), 0.0), "Latitude must be a finite number"),
            ((0.0, float("inf")), "Longitude must be a finite number"),
            ((0.0, 0.0, float("-inf")), "Altitude must be a finite number"),
            ((90.5, 0.0), "Latitude must be between -90 and 90"),
            ((-91.0, 0.0), "Latitude must be between -90 and 90"),
            ((0.0, 180.5), "Longitude must be between -180 and 180"),
            ((0.0, -200.0, 5.0), "Longitude must be between -180 and 180"),
        ],
    )
    def test_unusable_coords_are_refused(self, coords, named):
        with pytest.raises(ValidationError, match=named):
            planning.Location(obj_id="L-000001", coords=coords)

    def test_coords_problem_is_none_for_valid_coords(self):
        assert planning.coords_problem((40.7128, -74.006)) is None
        assert planning.coords_problem((40.7128, -74.006, 10.0)) is None


class TestAgentConfigValidation:
    @pytest.mark.parametrize("max_tokens", [0, -10])
    def test_max_tokens_must_be_positive(self, max_tokens):
        with pytest.raises(ValidationError, match="max_tokens must be at least 1"):
            planning.AgentConfig(obj_id="AG-000001", max_tokens=max_tokens)

    @pytest.mark.parametrize("temperature", [-0.1, 2.5])
    def test_temperature_out_of_range(self, temperature):
        with pytest.raises(ValidationError, match="temperature must be between"):
            planning.AgentConfig(obj_id="AG-000001", temperature=temperature)

    @pytest.mark.parametrize("temperature", [0.0, 0.7, 2.0])
    def test_temperature_in_range(self, temperature):
        assert planning.AgentConfig(obj_id="AG-000001", temperature=temperature).temperature == temperature
