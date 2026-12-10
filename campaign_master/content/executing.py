# Campaign execution models for tracking what happens during gameplay sessions.
from enum import Enum
from typing import ClassVar

from pydantic import BaseModel

from . import planning


class ExecutionStatus(str, Enum):
    NOT_ENCOUNTERED = "not_encountered"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"


class RefinementMode(str, Enum):
    NARRATIVE = "narrative"
    STRUCTURED = "structured"


class ExecutionEntry(BaseModel):
    entity_id: planning.ID
    entity_type: str = ""
    status: ExecutionStatus = ExecutionStatus.NOT_ENCOUNTERED
    raw_notes: str = ""
    refined_notes: str = ""


class CampaignExecution(planning.Object):
    _default_prefix: ClassVar[str] = "EX"
    campaign_plan_id: planning.ID = planning.ID(prefix="CampPlan", numeric=0)
    title: str = ""
    session_date: str = ""
    raw_session_notes: str = ""
    refined_session_notes: str = ""
    refinement_mode: RefinementMode = RefinementMode.NARRATIVE
    entries: list[ExecutionEntry] = []


DISPLAY_NAME_MAX = 60
"""Longest name shown for an entity; longer ones are cut and end in "..."."""


def entity_display_name(entity: object) -> str:
    """
    The name a game master knows an entity by: its name, a plan's title, or the
    first line of a rule's or objective's description. "" when it has none.

    Execution entries store only an entity's ID; this is what is shown for them
    and what the AI is asked to look for in session notes.
    """
    for field in ("name", "title", "description"):
        value = getattr(entity, field, None)
        if isinstance(value, str) and value.strip():
            line = value.strip().splitlines()[0].strip()
            if len(line) > DISPLAY_NAME_MAX:
                line = line[: DISPLAY_NAME_MAX - 3].rstrip() + "..."
            return line
    return ""


def plan_entity_names(plan: "planning.CampaignPlan") -> dict[str, str]:
    """
    The names of every entity a plan tracks (the lists "Populate from Plan"
    uses), keyed by ``str(obj_id)``. Entities without a name are left out.
    """
    names: dict[str, str] = {}
    for entities in (
        plan.characters,
        plan.locations,
        plan.items,
        plan.storypoints,
        plan.objectives,
        plan.rules,
    ):
        for entity in entities:
            name = entity_display_name(entity)
            if name:
                names[str(entity.obj_id)] = name
    return names
