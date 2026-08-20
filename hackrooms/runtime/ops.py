from __future__ import annotations

from hackrooms.copy import t
from hackrooms.defaults import RECENT_N
from hackrooms.ids import new_id
from hackrooms.models import Line, Participant, Phase, Role, Room


def talkers(room: Room) -> list[Participant]:
    return [p for p in room.participants if Role.TALKER in p.roles]


def scribe_of(room: Room) -> Participant | None:
    return next((p for p in room.participants if Role.SCRIBE in p.roles), None)


def current(room: Room) -> Participant | None:
    if not room.turn_queue:
        return None
    pid = room.turn_queue[0]
    return next((p for p in room.participants if p.id == pid), None)


def is_current(room: Room, person: Participant) -> bool:
    cur = current(room)
    return cur is not None and cur.id == person.id


def last_other_say(room: Room, person: Participant) -> Line | None:
    for ln in reversed(room.lines):
        if ln.kind == "say" and ln.name != person.name:
            return ln
    return None


def own_said(room: Room, person: Participant) -> set[str]:
    from hackrooms.copy import norm

    return {
        norm(ln.text)
        for ln in room.lines
        if ln.name == person.name and ln.kind in ("say", "note")
    }


def recent_lines(room: Room, n: int = RECENT_N) -> list[dict]:
    talk = [ln for ln in room.lines if ln.kind in ("say", "note")]
    return [{"kind": ln.kind, "name": ln.name, "text": ln.text} for ln in talk[-n:]]


def add_line(room: Room, now: float, kind: str, name: str, text: str) -> None:
    room.lines.append(Line(id=new_id(), ts=now, kind=kind, name=name, text=text))


def system(room: Room, now: float, text: str) -> None:
    add_line(room, now, "system", "director", text)


def begin_phase(room: Room, phase: Phase, queue: list[str], now: float) -> None:
    room.phase = phase
    room.turn_queue = list(queue)
    room.turn_started_at = now if room.turn_queue else None


def end_room(room: Room, now: float, reason: str) -> None:
    if room.phase is Phase.ENDED:
        return
    room.phase = Phase.ENDED
    room.turn_queue = []
    room.turn_started_at = None
    system(room, now, t(room.lang, "ended", reason=reason))
