"""Compatibility shim. Prefer `hackrooms.runtime`."""

from __future__ import annotations

from hackrooms.defaults import (
    DISCUSS_ROUNDS,
    LISTEN_DEFAULT_MS,
    LISTEN_MAX_MS,
    LOBBY_SEC,
    MIN_PARTICIPANTS,
    NOTE_MAX,
    RECENT_N,
    ROOM_DURATION_SEC,
    SAY_MAX,
    TURN_TIMEOUT_SEC,
)
from hackrooms.errors import DirectorError
from hackrooms.models import Phase, Role
from hackrooms.runtime.director import Director

__all__ = [
    "DISCUSS_ROUNDS",
    "Director",
    "DirectorError",
    "LISTEN_DEFAULT_MS",
    "LISTEN_MAX_MS",
    "LOBBY_SEC",
    "MIN_PARTICIPANTS",
    "NOTE_MAX",
    "Phase",
    "RECENT_N",
    "ROOM_DURATION_SEC",
    "Role",
    "SAY_MAX",
    "TURN_TIMEOUT_SEC",
]
