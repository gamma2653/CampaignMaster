"""
Campaign plans as JSON files and as database records, for the desktop GUI. Holds no Qt code.

An object's ID is a private attribute, so pydantic's own dump leaves it out. Files written here hold every
object's ID, because objects refer to each other by ID.
"""

import json
from typing import Any, Iterator

from campaign_master.content import api as content_api
from campaign_master.content import planning
from campaign_master.content.database import transaction
from campaign_master.content.models import ObjectID

_CONTENTS: dict[str, type[planning.Object]] = {
    "storypoints": planning.Point,
    "storyline": planning.Arc,
    "characters": planning.Character,
    "locations": planning.Location,
    "items": planning.Item,
    "rules": planning.Rule,
    "objectives": planning.Objective,
}
"""The lists of objects a plan holds."""


def plan_objects(plan: planning.CampaignPlan) -> Iterator[planning.Object]:
    """The plan and every object in it, an arc's segments right after the arc."""
    yield plan
    for field in _CONTENTS:
        for obj in getattr(plan, field):
            yield obj
            if isinstance(obj, planning.Arc):
                yield from obj.segments


def object_data(obj: planning.Object) -> dict[str, Any]:
    """The object as plain JSON data, with its ID and those of the objects embedded in it."""
    data: dict[str, Any] = {"obj_id": str(obj.obj_id), **obj.model_dump(mode="json")}
    for field in type(obj).model_fields:
        value = getattr(obj, field)
        if isinstance(value, list) and value and isinstance(value[0], planning.Object):
            data[field] = [object_data(member) for member in value]
    return data


def dump_plan(plan: planning.CampaignPlan) -> str:
    """The text of a campaign file (see load_plan)."""
    return json.dumps(object_data(plan), indent=2, ensure_ascii=False)


def load_plan(text: str) -> tuple[planning.CampaignPlan, int]:
    """
    Read a campaign file as a new campaign, not stored yet, and count the links that had to be left out.

    Every object gets a new ID and the links between them follow, so an import never touches a campaign that
    is stored already: the IDs in a file from another computer belong to other objects here. A link to an
    object the file does not hold is left out. That is every link in a file written before IDs were exported.

    Raises ValueError for text that is not a campaign file.
    """
    data = json.loads(text)
    if (
        not isinstance(data, dict)
        or "campaign_plan_id" in data  # A session
        or not any(field in data for field in planning.CampaignPlan.model_fields)
    ):
        raise ValueError("This file does not hold a campaign plan.")

    # Placeholder IDs until the whole file has been checked, so a file that is refused uses up no numbers.
    old_ids: list[planning.ID | None] = []
    for member, object_type in _raw_objects(data):
        old_ids.append(_read_id(member.get("obj_id")))
        member["obj_id"] = f"{object_type._default_prefix}-0"
    plan = planning.CampaignPlan(**data)

    new_ids: dict[planning.ID, planning.ID] = {}
    with transaction() as session:
        for obj, old_id in zip(plan_objects(plan), old_ids, strict=True):
            obj.obj_id = content_api.generate_id(obj._default_prefix, session=session, proto_user_id=0)
            if old_id is not None:
                new_ids[old_id] = obj.obj_id

    dropped = sum(_relink(obj, new_ids) for obj in plan_objects(plan))
    return plan, dropped


def save_plan(plan: planning.CampaignPlan) -> bool:
    """
    Store the plan and everything in it, whether or not it is stored already. Returns True if it was new.
    """
    stored = content_api.retrieve_object(plan.obj_id, proto_user_id=0)
    known = {obj.obj_id for obj in plan_objects(stored)} if isinstance(stored, planning.CampaignPlan) else set()

    with transaction() as session:
        for obj in plan_objects(plan):
            # An object whose ID the database does not know would get another one from each update below, and so
            # be stored twice. Registered first, it keeps the ID it has here.
            prefix, numeric = obj.obj_id.prefix, obj.obj_id.numeric
            if content_api._retrieve_id(prefix, numeric, session=session, proto_user_id=0) is None:
                session.add(ObjectID(prefix=prefix, numeric=numeric, proto_user_id=0))
                session.flush()
        if stored is None:
            empty = planning.CampaignPlan(
                obj_id=plan.obj_id,  # type: ignore[arg-type]
                title=plan.title,
                version=plan.version,
                setting=plan.setting,
                summary=plan.summary,
            )
            content_api._create_object(empty, session=session, proto_user_id=0)
        content_api.update_object(plan, session=session, proto_user_id=0)
        if any(obj.obj_id not in known for obj in plan_objects(plan)):
            # A link is saved only if its target is stored. With all of them stored now, save the links too.
            session.expire_all()
            content_api.update_object(plan, session=session, proto_user_id=0)
    return stored is None


def _raw_objects(data: dict[str, Any]) -> Iterator[tuple[dict[str, Any], type[planning.Object]]]:
    """The JSON objects of a campaign file with their types, in the order of plan_objects."""
    yield data, planning.CampaignPlan
    for field, object_type in _CONTENTS.items():
        for member in _raw_members(data, field):
            yield member, object_type
            if object_type is planning.Arc:
                for segment in _raw_members(member, "segments"):
                    yield segment, planning.Segment


def _raw_members(data: dict[str, Any], field: str) -> list[dict[str, Any]]:
    """The JSON objects in a list. Anything else in its place is left for the model to refuse."""
    members = data.get(field)
    return [member for member in members if isinstance(member, dict)] if isinstance(members, list) else []


def _read_id(value: Any) -> planning.ID | None:
    """An object's ID as a file holds it ("R-000001" or its parts), or None when it holds none."""
    if value is None:
        return None
    if isinstance(value, str):
        return planning.ID.from_str(value)
    if isinstance(value, dict):
        return planning.ID(**value)
    raise ValueError(f"Invalid ID: {value}")


def _relink(obj: planning.Object, new_ids: dict[planning.ID, planning.ID]) -> int:
    """Point the object's links at the new IDs. Returns how many had no new ID and were left out."""
    dropped = 0
    for field in type(obj).model_fields:
        value = getattr(obj, field)
        if isinstance(value, planning.ID) and value.numeric:
            new_id = new_ids.get(value)
            if new_id is None:
                dropped += 1
                if isinstance(obj, planning.Segment):
                    # A segment's ends are never None: number 0 means there is no point.
                    new_id = planning.ID(prefix=value.prefix, numeric=0)
            setattr(obj, field, new_id)
        elif isinstance(value, list) and value and isinstance(value[0], planning.ID):
            kept = [new_ids[ref] for ref in value if ref in new_ids]
            dropped += len(value) - len(kept)
            setattr(obj, field, list(dict.fromkeys(kept)))
    return dropped
