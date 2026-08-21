from __future__ import annotations

import re

from hackrooms.copy import norm, t
from hackrooms.defaults import RECENT_N
from hackrooms.ids import new_id
from hackrooms.models import Line, Participant, Phase, Role, Room


def talkers(room: Room) -> list[Participant]:
    return [p for p in room.participants if Role.TALKER in p.roles]


def shadows(room: Room) -> list[Participant]:
    return [p for p in room.participants if Role.SHADOW in p.roles]


def scribe(room: Room) -> Participant | None:
    for p in room.participants:
        if Role.SCRIBE in p.roles:
            return p
    return None


def hypothesizer(room: Room) -> Participant | None:
    return scribe(room)


def current(room: Room) -> Participant | None:
    if not room.turn_queue:
        return None
    pid = room.turn_queue[0]
    return next((p for p in room.participants if p.id == pid), None)


def is_current(room: Room, person: Participant) -> bool:
    cur = current(room)
    return cur is not None and cur.id == person.id


def turn_left_sec(room: Room, now: float) -> float:
    if room.turn_started_at is None:
        return 0.0
    return max(0.0, room.turn_timeout_sec - (now - room.turn_started_at))


def turn_left_display(room: Room, now: float) -> int:
    left = turn_left_sec(room, now)
    shown = int(left)
    if left > 0 and shown == 0:
        return 1
    return shown


def room_left_sec(room: Room, now: float) -> int:
    if room.ends_at is None:
        return room.duration_sec
    return max(0, int(room.ends_at - now))


def next_tick_wait(room: Room, now: float, remaining: float) -> float:
    if remaining <= 0:
        return 0.0
    wait = remaining
    if room.turn_started_at is not None:
        wait = min(wait, turn_left_sec(room, now))
    if room.ends_at is not None:
        wait = min(wait, max(0.0, room.ends_at - now))
    if 0 < wait < 0.05:
        return 0.05
    return wait


def last_other_say(room: Room, person: Participant) -> Line | None:
    for ln in reversed(room.lines):
        if ln.kind == "say" and ln.name != person.name:
            return ln
    return None


def own_said(room: Room, person: Participant) -> set[str]:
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
    system(room, now, t("ended", reason=reason))


def notebook_text(room: Room) -> str:
    if room.hypotheses:
        return " | ".join(f"{i}. {h}" for i, h in enumerate(room.hypotheses, 1))
    return room.note or "—"


def say_count(room: Room) -> int:
    return sum(1 for ln in room.lines if ln.kind == "say")


def talker_say_count(room: Room) -> int:
    names = {p.name for p in talkers(room)}
    return sum(1 for ln in room.lines if ln.kind == "say" and ln.name in names)


def says_since_pin(room: Room) -> int:
    n = 0
    for ln in reversed(room.lines):
        if ln.kind == "note":
            return n
        if ln.kind == "say":
            n += 1
    return n


def should_scribe(room: Room, person: Participant) -> bool:
    if room.phase is not Phase.DISCUSS:
        return False
    return Role.SCRIBE in person.roles and says_since_pin(room) >= room.scribe_every


def written_count(room: Room, person: Participant) -> int:
    return sum(1 for ln in room.lines if ln.name == person.name and ln.kind in ("say", "note"))


def skip_state(room: Room, person: Participant) -> dict:
    every = max(1, room.skip_every)
    written = written_count(room, person)
    earned = written // every
    left = max(0, earned - person.skips_used)
    remainder = written % every
    until_next = every if remainder == 0 else every - remainder
    return {
        "skips_left": left,
        "skips_earned": earned,
        "skips_used": person.skips_used,
        "written": written,
        "skip_every": every,
        "writes_until_skip": until_next,
    }


def skip_hint(room: Room, person: Participant) -> str:
    st = skip_state(room, person)
    key = "skip_have" if st["skips_left"] else "skip_none"
    return t(
        key,
        n=st["skips_left"],
        every=st["skip_every"],
        need=st["writes_until_skip"],
    )


_WORD = re.compile(r"[a-z0-9]+", re.IGNORECASE)


def _tokens(text: str) -> set[str]:
    return {w for w in _WORD.findall(norm(text)) if len(w) > 1}


def upsert_hypothesis(room: Room, text: str) -> None:
    new_tok = _tokens(text)
    best_i = -1
    best = 0.0
    for i, h in enumerate(room.hypotheses):
        old = _tokens(h)
        if not old or not new_tok:
            continue
        if old <= new_tok or new_tok <= old:
            room.hypotheses[i] = text
            room.note = text
            return
        union = new_tok | old
        score = (len(new_tok & old) / len(union)) if union else 0.0
        if score > best:
            best, best_i = score, i
    if best >= 0.5 and best_i >= 0:
        room.hypotheses[best_i] = text
    else:
        room.hypotheses.append(text)
    room.note = text
