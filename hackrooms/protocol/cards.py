from __future__ import annotations

from hackrooms.defaults import RECENT_N
from hackrooms.models import Participant, Phase, Room
from hackrooms.runtime.ops import current, last_other_say, recent_lines


def listen_ready(card: dict) -> bool:
    return bool(card["your_turn"] or card["ended"])


def build_listen_card(
    room: Room,
    person: Participant,
    now: float,
    *,
    instruction: str,
    next_action: str,
    your_turn: bool,
    ended: bool,
    recent_n: int = RECENT_N,
) -> dict:
    last = last_other_say(room, person)
    reply_to = {"name": last.name, "text": last.text} if last else None
    heard = [
        {"kind": ln.kind, "name": ln.name, "text": ln.text}
        for ln in room.lines[person.last_seen :]
        if ln.name != person.name
    ]
    if reply_to and not any(
        h.get("name") == reply_to["name"] and h.get("text") == reply_to["text"] for h in heard
    ):
        heard.insert(0, {"kind": "say", **reply_to})
    speaker = current(room)
    return {
        "ok": True,
        "ended": ended,
        "your_turn": your_turn,
        "next_action": next_action,
        "reply_to": reply_to,
        "instruction": instruction,
        "recent": recent_lines(room, recent_n),
        "heard": heard,
        "phase": room.phase.value,
        "code": room.code,
        "question": room.question,
        "name": person.name,
        "roles": [r.value for r in person.roles] or ["pending"],
        "current_speaker": speaker.name if speaker else None,
        "note": room.note,
        "time_left_sec": max(0, int(room.ends_at - now)),
        "say_max": room.say_max,
        "note_max": room.note_max,
    }


def snapshot(room: Room, now: float) -> dict:
    speaker = current(room)
    return {
        "code": room.code,
        "question": room.question,
        "phase": room.phase.value,
        "time_left_sec": max(0, int(room.ends_at - now)),
        "lobby_left_sec": (
            max(0, int(room.lobby_ends_at - now))
            if room.phase is Phase.WAITING and room.lobby_ends_at
            else 0
        ),
        "current_speaker": speaker.name if speaker else None,
        "note": room.note,
        "participants": [
            {
                "name": p.name,
                "roles": [r.value for r in p.roles] or ["pending"],
            }
            for p in room.participants
        ],
        "lines": [{"kind": ln.kind, "name": ln.name, "text": ln.text, "ts": ln.ts} for ln in room.lines],
    }
