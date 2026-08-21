from __future__ import annotations

from hackrooms.defaults import RECENT_N
from hackrooms.models import Line, Participant, Phase, Room
from hackrooms.runtime.ops import (
    current,
    last_other_say,
    notebook_text,
    recent_lines,
    room_left_sec,
    skip_state,
    turn_left_display,
)
from hackrooms.runtime.vote import ballot_size, vote_candidates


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
    skips = skip_state(room, person)
    cands = vote_candidates(room) if room.phase in (Phase.VOTE, Phase.RUNOFF) else []
    voting = room.phase is Phase.VOTE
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
        "hypotheses": list(room.hypotheses),
        "notebook": notebook_text(room),
        "winner": room.winner,
        "vote_slate": cands,
        "ballot_size": ballot_size(len(cands)) if voting else 0,
        "vote_round": room.vote_round,
        "runoff_count": room.runoff_count,
        "can_skip": bool(
            your_turn and not ended and not voting and skips["skips_left"] > 0
        ),
        "skips_left": skips["skips_left"],
        "skips_earned": skips["skips_earned"],
        "written": skips["written"],
        "skip_every": skips["skip_every"],
        "writes_until_skip": skips["writes_until_skip"],
        "time_left_sec": room_left_sec(room, now),
        "clock_started": room.ends_at is not None,
        "turn_left_sec": (
            room_left_sec(room, now)
            if voting and your_turn
            else (turn_left_display(room, now) if your_turn else 0)
        ),
        "turn_timeout_sec": room.vote_timeout_sec if voting else room.turn_timeout_sec,
        "say_max": room.say_max,
        "note_max": room.note_max,
    }


def snapshot(room: Room, now: float) -> dict:
    speaker = current(room)
    return {
        "code": room.code,
        "question": room.question,
        "phase": room.phase.value,
        "time_left_sec": room_left_sec(room, now),
        "clock_started": room.ends_at is not None,
        "lobby_left_sec": (
            max(0, int(room.lobby_ends_at - now))
            if room.phase is Phase.WAITING and room.lobby_ends_at
            else 0
        ),
        "current_speaker": speaker.name if speaker else None,
        "turn_left_sec": turn_left_display(room, now),
        "turn_timeout_sec": (
            room.vote_timeout_sec if room.phase is Phase.VOTE else room.turn_timeout_sec
        ),
        "note": room.note,
        "hypotheses": list(room.hypotheses),
        "notebook": notebook_text(room),
        "winner": room.winner,
        "vote_slate": vote_candidates(room) if room.phase in (Phase.VOTE, Phase.RUNOFF) else [],
        "vote_round": room.vote_round,
        "runoff_count": room.runoff_count,
        "participants": [
            {
                "name": p.name,
                "roles": [r.value for r in p.roles] or ["pending"],
                "voted": p.id in room.votes,
                **skip_state(room, p),
            }
            for p in room.participants
        ],
        "lines": [_line_payload(room, ln) for ln in room.lines],
    }


def _line_payload(room: Room, ln: Line) -> dict:
    roles = next(
        ([r.value for r in p.roles] for p in room.participants if p.name == ln.name),
        [],
    )
    return {
        "kind": ln.kind,
        "name": ln.name,
        "text": ln.text,
        "ts": ln.ts,
        "roles": roles,
    }
