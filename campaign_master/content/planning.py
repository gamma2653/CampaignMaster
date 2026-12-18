# Abstract content, such as the class definitions for Campaign, Character, Item, Location, etc.
import math
import re
from typing import Any, ClassVar, Optional, TypeVar

from pydantic import BaseModel, Field, PrivateAttr, ValidationInfo, field_validator, model_validator

from ..util import get_basic_logger

# To avoid circular imports
# if TYPE_CHECKING:
#     from ..content.api import IDService

logger = get_basic_logger(__name__)

id_pattern = re.compile(r"^([a-zA-Z]+)-(\d+)$")

DEFAULT_ID_PREFIX = "MISC"

MAX_AGENT_TEMPERATURE = 2.0
"""
Upper bound for AgentConfig.temperature (the widest range accepted by the supported providers).
"""

MAX_LATITUDE = 90.0
"""Location latitudes lie within [-MAX_LATITUDE, MAX_LATITUDE]."""

MAX_LONGITUDE = 180.0
"""Location longitudes lie within [-MAX_LONGITUDE, MAX_LONGITUDE]."""

_COORD_LABELS = ("Latitude", "Longitude", "Altitude")


def coords_problem(coords: tuple[float, ...]) -> Optional[str]:
    """
    What is wrong with location coordinates (latitude, longitude[, altitude]), or None when they are valid.

    Every value must be finite (NaN and infinities cannot be written as JSON), the latitude within
    [-MAX_LATITUDE, MAX_LATITUDE] and the longitude within [-MAX_LONGITUDE, MAX_LONGITUDE]. The altitude has
    no range. Used by Location, by the database layer (models.LocationCoord) and by the GUI's location editor;
    the web app's coords.ts applies the same rule.
    """
    for label, value in zip(_COORD_LABELS, coords):
        if not math.isfinite(value):
            return f"{label} must be a finite number, not {value}."
    latitude, longitude = coords[0], coords[1]
    if not -MAX_LATITUDE <= latitude <= MAX_LATITUDE:
        return f"Latitude must be between -{MAX_LATITUDE:g} and {MAX_LATITUDE:g}, not {latitude}."
    if not -MAX_LONGITUDE <= longitude <= MAX_LONGITUDE:
        return f"Longitude must be between -{MAX_LONGITUDE:g} and {MAX_LONGITUDE:g}, not {longitude}."
    return None


class ID(BaseModel):
    """
    Group 1: Prefix (e.g., "R", "O", etc.)
    Group 2: Numeric part (e.g., "1", "2", etc.)
    """

    numeric: int
    prefix: str = DEFAULT_ID_PREFIX

    _max_numeric_digits: ClassVar[int] = 6

    def __str__(self) -> str:
        return f"{self.prefix}-{self.numeric:0{self._max_numeric_digits}d}"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ID):
            return self is other
        return self.prefix == other.prefix and self.numeric == other.numeric

    def to_digits(self, max_digits: Optional[int] = None) -> int:
        """
        Get the numeric part of the ID, zero-padded to max_digits.
        """
        if max_digits is None:
            max_digits = self._max_numeric_digits
        return int(f"{self.numeric:0{max_digits}d}")

    @classmethod
    def from_str(cls, id_str: str) -> "ID":
        if not isinstance(id_str, str):
            return id_str
        match = id_pattern.match(id_str)
        if not match:
            raise ValueError(f"Invalid ID format: {id_str}")
        prefix, numeric_str = match.groups()
        numeric = int(numeric_str)
        return cls(prefix=prefix, numeric=numeric)

    @model_validator(mode="before")
    @classmethod
    def validate_id(cls, values: Any) -> Any:
        if isinstance(values, str):
            return cls.from_str(values)
        return values

    @field_validator("prefix", mode="after")
    @classmethod
    def valid_prefix(cls, v: str) -> str:
        if not v.isalpha():
            raise ValueError(f"Invalid prefix: {v}. Must be letters only.")
        return v

    @field_validator("numeric", mode="after")
    @classmethod
    def valid_numeric(cls, v: int) -> int:
        if v < 0:
            raise ValueError(f"Invalid numeric: {v}. Must be zero or greater.")
        return v

    def __hash__(self) -> int:
        return hash((self.prefix, self.numeric))


def _require_prefix(ids: "ID | list[ID] | None", expected: str, field_name: str) -> None:
    """
    Ensure every ID in `ids` uses the `expected` prefix.

    Raises:
        ValueError: If any ID references a different object type.
    """
    if ids is None:
        return
    for ref in ids if isinstance(ids, list) else [ids]:
        if ref.prefix != expected:
            raise ValueError(f"{field_name} must reference a '{expected}' ID, got '{ref}'")


T = TypeVar("T")


class Object(BaseModel):
    """
    Base class for all objects in the campaign planning system.
    """

    _obj_id: ID | None = PrivateAttr(default=None)
    """
    Internal storage for the object ID. Use the `obj_id` property to access.
    """

    _default_prefix: ClassVar[str] = DEFAULT_ID_PREFIX

    def __init__(self, **data: Any) -> None:
        """
        Initialize the object, optionally with an ID.

        Args:
            obj_id: The object ID (can be ID instance, string like "R-000001", dict, or None)
            **data: Additional fields for the model
        """
        # Pop obj_id BEFORE calling super().__init__() to ensure we capture it
        # before Pydantic processes the data dict
        obj_id = data.pop("obj_id", None)
        super().__init__(**data)
        if obj_id is not None:
            if isinstance(obj_id, str):
                self._obj_id = ID.from_str(obj_id)
            elif isinstance(obj_id, dict):
                self._obj_id = ID(**obj_id)
            else:
                self._obj_id = obj_id
        else:
            # Generate an ID using content_api
            from ..content import api as content_api

            self._obj_id = content_api.generate_id(self._default_prefix, proto_user_id=data.get("proto_user_id", 0))

    @property
    def obj_id(self) -> ID:
        """
        The unique identifier for this object.

        Raises:
            ValueError: If the object has not been assigned an ID yet.
        """
        if self._obj_id is None:
            raise ValueError(
                f"{self.__class__.__name__} has no ID assigned. "
                "Use content.api.create_object() to create objects with IDs."
            )
        return self._obj_id

    @obj_id.setter
    def obj_id(self, value: ID | str | dict) -> None:
        """Set the object ID."""
        if isinstance(value, str):
            self._obj_id = ID.from_str(value)
        elif isinstance(value, dict):
            self._obj_id = ID(**value)
        else:
            self._obj_id = value

    def has_id(self) -> bool:
        """Check if this object has an ID assigned."""
        return self._obj_id is not None

    def __str__(self) -> str:
        id_str = str(self._obj_id) if self._obj_id else "no-id"
        return f"{self.__class__.__name__}({id_str})"


class Rule(Object):
    """
    A class to represent a single rule in a tabletop RPG campaign.
    """

    _default_prefix: ClassVar[str] = "R"
    description: str = ""
    """
    A textual description of the rule.
    """
    effect: str = ""
    """
    A description of the effect of the rule. This may include mechanical effects, narrative effects, or both.
    """
    components: list[str] = []
    """
    A list of components that make up the rule. This may include keywords, phrases, or other elements that define the rule.
    """


class Objective(Object):
    """
    A class to represent a single objective in a campaign plan.
    """

    _default_prefix: ClassVar[str] = "O"
    description: str = ""
    """
    A textual description of the objective.
    """
    components: list[str] = []
    """
    A list of components that make up the objective. This may include keywords, phrases, or other elements that define the objective.
    """

    prerequisites: list[ID] = []
    """
    A list of prerequisites that must be met before the objective can be attempted.
    This may include other objectives, character levels, items, or other conditions.
    """


class Point(Object):
    _default_prefix: ClassVar[str] = "P"
    name: str = ""
    """
    The name of the story point.
    """
    description: str = ""
    """
    A textual description of the story point.
    """
    objective: Optional[ID] = None
    """
    An optional reference to an Objective ID associated with this point.
    """

    @field_validator("objective", mode="after")
    @classmethod
    def objective_is_objective(cls, v: Optional[ID]) -> Optional[ID]:
        _require_prefix(v, "O", "objective")
        return v


class Segment(Object):
    _default_prefix: ClassVar[str] = "S"
    name: str = ""
    """
    The name of the story segment.
    """
    description: str = ""
    """
    A textual description of the story segment.
    """
    # Poetically, the start and end are always defined. (non-optional)
    start: ID = Field(default_factory=lambda: ID(prefix="P", numeric=0))
    """
    The starting point of the segment (reference by ID).
    """
    end: ID = Field(default_factory=lambda: ID(prefix="P", numeric=0))
    """
    The ending point of the segment (reference by ID).
    """

    @field_validator("start", "end", mode="after")
    @classmethod
    def endpoints_are_points(cls, v: ID, info: ValidationInfo) -> ID:
        _require_prefix(v, "P", info.field_name or "point")
        return v


class Arc(Object):
    _default_prefix: ClassVar[str] = "A"
    name: str = ""
    """
    The name of the story arc.
    """
    description: str = ""
    """
    A textual description of the story arc.
    """
    segments: list[Segment] = []
    """
    A list of segments that make up the story arc.
    """


class Item(Object):
    _default_prefix: ClassVar[str] = "I"
    name: str = ""
    """
    The name of the item.
    """
    type_: str = ""
    """
    The type of the item (e.g., weapon, armor, potion).
    """
    description: str = ""
    """
    A textual description of the item.
    """
    properties: dict[str, str] = {}
    """
    A dictionary of properties that define the item's attributes and miscellaneous properties.
    """


class Character(Object):
    _default_prefix: ClassVar[str] = "C"
    name: str = ""
    """
    The name of the character.
    """
    role: str = ""
    """
    The role of the character (e.g., hero, villain, NPC).
    """
    backstory: str = ""
    """
    A brief backstory for the character.
    """
    attributes: dict[str, int] = {}
    """
    A dictionary of attributes that define the character's capabilities (e.g., strength, intelligence).
    """
    skills: dict[str, int] = {}
    """
    A dictionary of skills that the character possesses (e.g., stealth, persuasion).
    """
    storylines: list[ID] = []
    """
    A list of storylines that the character is involved in.
    """
    inventory: list[ID] = []
    """
    A list of item IDs that the character possesses.
    """

    @field_validator("storylines", mode="after")
    @classmethod
    def storylines_are_arcs(cls, v: list[ID]) -> list[ID]:
        _require_prefix(v, "A", "storylines")
        return v

    @field_validator("inventory", mode="after")
    @classmethod
    def inventory_are_items(cls, v: list[ID]) -> list[ID]:
        _require_prefix(v, "I", "inventory")
        return v


class Location(Object):
    _default_prefix: ClassVar[str] = "L"
    name: str = ""
    """
    The name of the location.
    """
    description: str = ""
    """
    A textual description of the location.
    """
    neighboring_locations: list[ID] = []
    """
    A list of IDs of neighboring locations.
    """

    @field_validator("neighboring_locations", mode="after")
    @classmethod
    def neighbors_are_locations(cls, v: list[ID]) -> list[ID]:
        _require_prefix(v, "L", "neighboring_locations")
        return v

    coords: Optional[tuple[float, float] | tuple[float, float, float]] = None  # (latitude, longitude[, altitude])
    """
    The geographical coordinates of the location in-universe.
    NOTE: It is up to the CampaignPlan to define the coordinate system, via a Rule.
    Checked by coords_problem: finite values, a latitude within +-90 and a longitude within +-180.
    """

    @field_validator("coords", mode="after")
    @classmethod
    def coords_are_valid(
        cls, v: Optional[tuple[float, float] | tuple[float, float, float]]
    ) -> Optional[tuple[float, float] | tuple[float, float, float]]:
        if v is not None:
            problem = coords_problem(v)
            if problem:
                raise ValueError(problem)
        return v


class AgentConfig(Object):
    """
    Configuration for an AI completion agent.

    Stores the settings for connecting to an AI provider (Anthropic, OpenAI, Ollama)
    and the parameters for text completion requests.
    """

    _default_prefix: ClassVar[str] = "AG"

    name: str = ""
    """User-friendly name for this agent configuration."""

    provider_type: str = ""
    """The AI provider type: 'anthropic', 'openai', or 'ollama'."""

    api_key: str = ""
    """
    API key for cloud providers.
    Can be the actual key or an environment variable reference like '$ANTHROPIC_API_KEY'.
    """

    base_url: str = ""
    """
    Base URL for API calls.
    Required for Ollama (e.g., 'http://localhost:11434').
    Optional override for cloud providers.
    """

    model: str = ""
    """Model identifier (e.g., 'claude-sonnet-4-20250514', 'gpt-4o', 'llama3.1')."""

    max_tokens: int = 500
    """Maximum tokens to generate in completion responses."""

    temperature: float = 0.7
    """Sampling temperature (0.0 = deterministic, 1.0+ = creative)."""

    is_default: bool = False
    """Whether this is the default agent for AI completions."""

    is_enabled: bool = True
    """Whether this agent is currently enabled and available for use."""

    system_prompt: str = ""
    """Optional custom system prompt to append to the default TTRPG context."""

    @field_validator("max_tokens", mode="after")
    @classmethod
    def positive_max_tokens(cls, v: int) -> int:
        if v < 1:
            raise ValueError(f"max_tokens must be at least 1, got {v}")
        return v

    @field_validator("temperature", mode="after")
    @classmethod
    def temperature_in_range(cls, v: float) -> float:
        if not 0.0 <= v <= MAX_AGENT_TEMPERATURE:
            raise ValueError(f"temperature must be between 0.0 and {MAX_AGENT_TEMPERATURE}, got {v}")
        return v


class CampaignPlan(Object):
    """
    A class to represent a campaign plan, loaded from a JSON file.
    """

    _default_prefix: ClassVar[str] = "CampPlan"
    title: str = ""
    version: str = ""
    setting: str = ""
    summary: str = ""
    storypoints: list[Point] = []
    storyline: list[Arc] = []
    characters: list[Character] = []
    locations: list[Location] = []
    items: list[Item] = []
    rules: list[Rule] = []
    objectives: list[Objective] = []


from .executing import CampaignExecution

ALL_OBJECT_TYPES: list[type[Object]] = [
    Rule,
    Objective,
    Point,
    Segment,
    Arc,
    Item,
    Character,
    Location,
    CampaignPlan,
    AgentConfig,
    CampaignExecution,
]

PREFIX_TO_OBJECT_TYPE = {obj_type._default_prefix: obj_type for obj_type in ALL_OBJECT_TYPES}
