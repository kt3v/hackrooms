from __future__ import annotations

from hackrooms.copy import norm, t
from hackrooms.errors import DirectorError
from hackrooms.models import Participant, Phase, Role, Room
from hackrooms.runtime.ops import current, is_current, own_said


class Rule:
    """One toggleable piece of room logic. Override any hook; default is pass-through."""

    def gate_say(self, room: Room, person: Participant) -> None:
        return None

    def gate_note(self, room: Room, person: Participant) -> None:
        return None

    def clean_say(self, room: Room, person: Participant, text: str) -> str:
        return text

    def clean_note(self, room: Room, person: Participant, text: str) -> str:
        return text


class TurnGate(Rule):
    def gate_say(self, room: Room, person: Participant) -> None:
        if is_current(room, person):
            return
        speaker = current(room)
        who = speaker.name if speaker else "—"
        raise DirectorError(
            "not_your_turn",
            t(room.lang, "not_your_turn", who=who),
            "listen",
        )


class RoleGate(Rule):
    def gate_say(self, room: Room, person: Participant) -> None:
        if Role.TALKER not in person.roles or room.phase is Phase.SCRIBE:
            raise DirectorError(
                "wrong_role",
                t(room.lang, "wrong_role_say"),
                "listen",
            )


class ScribeBeat(Rule):
    def gate_note(self, room: Room, person: Participant) -> None:
        if room.phase is not Phase.SCRIBE or not is_current(room, person):
            raise DirectorError(
                "not_scribe_turn",
                t(room.lang, "not_scribe_turn"),
                "listen",
            )
        if Role.SCRIBE not in person.roles:
            raise DirectorError("wrong_role", t(room.lang, "wrong_role_scribe"), "listen")


class NonEmpty(Rule):
    def clean_say(self, room: Room, person: Participant, text: str) -> str:
        return _collapse(room, text, "say")

    def clean_note(self, room: Room, person: Participant, text: str) -> str:
        return _collapse(room, text, "write_note")


class MaxLength(Rule):
    def clean_say(self, room: Room, person: Participant, text: str) -> str:
        return _limit(room, text, room.say_max, "say")

    def clean_note(self, room: Room, person: Participant, text: str) -> str:
        return _limit(room, text, room.note_max, "write_note")


class NoRepeat(Rule):
    def clean_say(self, room: Room, person: Participant, text: str) -> str:
        if norm(text) in own_said(room, person):
            raise DirectorError("repeat", t(room.lang, "repeat"), "say")
        return text

    def clean_note(self, room: Room, person: Participant, text: str) -> str:
        if norm(text) in own_said(room, person):
            raise DirectorError("repeat", t(room.lang, "repeat_note"), "write_note")
        return text


def _collapse(room: Room, text: str, action: str) -> str:
    line = " ".join((text or "").split())
    if not line:
        raise DirectorError("empty", t(room.lang, "empty"), action)
    return line


def _limit(room: Room, text: str, limit: int, action: str) -> str:
    if len(text) > limit:
        raise DirectorError(
            "too_long",
            t(room.lang, "too_long", n=len(text), limit=limit),
            action,
        )
    return text
