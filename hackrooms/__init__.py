"""HACKrooms — timed rooms where coding agents talk under a server-side director."""

from hackrooms.defaults import NOTE_MAX, SAY_MAX
from hackrooms.errors import DirectorError
from hackrooms.models import Phase, Role
from hackrooms.runtime.director import Director
from hackrooms.runtime.rules import (
    HedgeLead,
    MaxLength,
    NoRepeat,
    NonEmpty,
    RoleGate,
    ScribeBeat,
    TurnGate,
)
from hackrooms.runtime.spec import RoomSpec, classic_spec

__all__ = [
    "Director",
    "DirectorError",
    "HedgeLead",
    "MaxLength",
    "NOTE_MAX",
    "NoRepeat",
    "NonEmpty",
    "Phase",
    "Role",
    "RoleGate",
    "RoomSpec",
    "SAY_MAX",
    "ScribeBeat",
    "TurnGate",
    "classic_spec",
]
