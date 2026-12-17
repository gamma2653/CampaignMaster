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


class StorypointCompletion(BaseModel):
    """A session in which a story point was marked Completed."""

    execution_id: planning.ID
    title: str = ""
    session_date: str = ""
    notes: str = ""
    """The entry's refined notes, or its raw notes when it has none."""


class CompletedStorypoint(BaseModel):
    """A story point of a plan and the sessions that completed it."""

    point_id: planning.ID
    name: str = ""
    """As ``entity_display_name`` gives it; "" when the point has none."""
    completions: list[StorypointCompletion] = []
    """Earliest session first; sessions without a date last."""


def _session_order(completion: StorypointCompletion) -> tuple[bool, str, int]:
    """Earliest session first, sessions without a date last, then by execution number."""
    return (not completion.session_date, completion.session_date, completion.execution_id.numeric)


def completed_storypoints(
    plan: "planning.CampaignPlan", executions: list[CampaignExecution]
) -> list[CompletedStorypoint]:
    """
    The plan's story points that a session linked to the plan marked Completed, in the plan's
    order, each with every such session.

    A point completed in one session stays completed even if a later session marks it otherwise:
    each session records what happened in it. Sessions linked to another plan, and entries for
    points no longer in the plan, are left out. Mirrored by ``web/react/completedStorypoints.ts``.
    """
    sessions: dict[planning.ID, list[StorypointCompletion]] = {}
    for execution in executions:
        if execution.campaign_plan_id != plan.obj_id:
            continue
        for entry in execution.entries:
            if entry.status != ExecutionStatus.COMPLETED:
                continue
            completions = sessions.setdefault(entry.entity_id, [])
            # The same point listed twice in one session counts once.
            if any(c.execution_id == execution.obj_id for c in completions):
                continue
            completions.append(
                StorypointCompletion(
                    execution_id=execution.obj_id,
                    title=execution.title.strip(),
                    session_date=execution.session_date.strip(),
                    notes=entry.refined_notes.strip() or entry.raw_notes.strip(),
                )
            )

    result: list[CompletedStorypoint] = []
    for point in plan.storypoints:
        completions = sessions.get(point.obj_id)
        if completions:
            result.append(
                CompletedStorypoint(
                    point_id=point.obj_id,
                    name=entity_display_name(point),
                    completions=sorted(completions, key=_session_order),
                )
            )
    return result
