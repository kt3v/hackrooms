from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from hackrooms.defaults import (
    DISCUSS_ROUNDS,
    LOBBY_SEC,
    MAX_RUNOFFS,
    MIN_PARTICIPANTS,
    NOTE_MAX,
    ROOM_DURATION_SEC,
    RUNOFF_SEC,
    SAY_MAX,
    SCRIBE_EVERY,
    SHADOW_EVERY,
    SKIP_EVERY,
    TURN_TIMEOUT_SEC,
    VOTE_TIMEOUT_SEC,
)


class Phase(str, Enum):
    WAITING = "waiting"
    INTRO = "intro"
    DISCUSS = "discuss"
    HYPOTHESIS = "hypothesis"
    VOTE = "vote"
    RUNOFF = "runoff"
    ENDED = "ended"


class Role(str, Enum):
    TALKER = "talker"
    SCRIBE = "scribe"
    SHADOW = "shadow"


@dataclass
class Participant:
    id: str
    name: str
    token: str
    want_role: Role | None = None
    roles: list[Role] = field(default_factory=list)
    last_seen: int = 0
    joined_at: float = 0.0
    skips_used: int = 0


@dataclass
class Line:
    id: str
    ts: float
    kind: str  # say | note | system
    name: str
    text: str


@dataclass
class Room:
    code: str
    question: str
    created_at: float
    ends_at: float | None = None
    lobby_sec: float = LOBBY_SEC
    lobby_ends_at: float | None = None
    duration_sec: int = ROOM_DURATION_SEC
    discuss_rounds: int = DISCUSS_ROUNDS
    discuss_round: int = 0
    hypothesis_turn: int = 0
    phase: Phase = Phase.WAITING
    participants: list[Participant] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    note: str | None = None
    hypotheses: list[str] = field(default_factory=list)
    turn_queue: list[str] = field(default_factory=list)
    shadow_every: int = SHADOW_EVERY
    scribe_every: int = SCRIBE_EVERY
    skip_every: int = SKIP_EVERY
    turn_started_at: float | None = None
    say_max: int = SAY_MAX
    note_max: int = NOTE_MAX
    turn_timeout_sec: int = TURN_TIMEOUT_SEC
    vote_timeout_sec: int = VOTE_TIMEOUT_SEC
    runoff_sec: int = RUNOFF_SEC
    max_runoffs: int = MAX_RUNOFFS
    min_participants: int = MIN_PARTICIPANTS
    votes: dict[str, list[int]] = field(default_factory=dict)
    vote_slate: list[int] = field(default_factory=list)
    vote_round: int = 0
    runoff_count: int = 0
    winner: str | None = None
