from __future__ import annotations

from dataclasses import dataclass, replace

from hackrooms.defaults import (
    DISCUSS_ROUNDS,
    LOBBY_SEC,
    MAX_RUNOFFS,
    MIN_PARTICIPANTS,
    NOTE_MAX,
    RECENT_N,
    ROOM_DURATION_SEC,
    RUNOFF_SEC,
    SAY_MAX,
    SCRIBE_EVERY,
    SHADOW_EVERY,
    SKIP_EVERY,
    TURN_TIMEOUT_SEC,
    VOTE_TIMEOUT_SEC,
)
from hackrooms.runtime.rules import (
    # HedgeLead,
    MaxLength,
    NoRepeat,
    NonEmpty,
    RoleGate,
    Rule,
    ScribeBeat,
    TurnGate,
)
from hackrooms.runtime.scripts.classic import ClassicScript
from hackrooms.runtime.scripts.base import SceneScript


@dataclass
class RoomSpec:
    script: SceneScript
    rules: tuple[Rule, ...]
    duration_sec: int = ROOM_DURATION_SEC
    lobby_sec: float = LOBBY_SEC
    discuss_rounds: int = DISCUSS_ROUNDS
    min_participants: int = MIN_PARTICIPANTS
    say_max: int = SAY_MAX
    note_max: int = NOTE_MAX
    turn_timeout_sec: int = TURN_TIMEOUT_SEC
    recent_n: int = RECENT_N
    shadow_every: int = SHADOW_EVERY
    scribe_every: int = SCRIBE_EVERY
    skip_every: int = SKIP_EVERY
    vote_timeout_sec: int = VOTE_TIMEOUT_SEC
    runoff_sec: int = RUNOFF_SEC
    max_runoffs: int = MAX_RUNOFFS

    def without(self, *rule_types: type[Rule]) -> RoomSpec:
        keep = tuple(r for r in self.rules if not isinstance(r, rule_types))
        return replace(self, rules=keep)

    def with_rules(self, *rules: Rule) -> RoomSpec:
        return replace(self, rules=rules)


def classic_spec(**overrides: object) -> RoomSpec:
    spec = RoomSpec(
        script=ClassicScript(),
        rules=(
            TurnGate(),
            RoleGate(),
            ScribeBeat(),
            NonEmpty(),
            # HedgeLead(),  # parked: prefix check made talker lines sound canned
            MaxLength(),
            NoRepeat(),
        ),
    )
    if overrides:
        spec = replace(spec, **overrides)  # type: ignore[arg-type]
    return spec
