from __future__ import annotations

from collections import Counter

from hackrooms.defaults import BALLOT_MAX
from hackrooms.models import Room


def vote_candidates(room: Room) -> list[int]:
    n = len(room.hypotheses)
    if room.vote_slate:
        return [i for i in room.vote_slate if 1 <= i <= n]
    return list(range(1, n + 1))


def ballot_size(n: int) -> int:
    if n <= 1:
        return n
    return min(BALLOT_MAX, n - 1)


def slate_text(room: Room) -> str:
    parts = [f"{i}. {room.hypotheses[i - 1]}" for i in vote_candidates(room)]
    return " | ".join(parts) if parts else "—"


def parse_picks(raw: object) -> list[int]:
    if raw is None:
        return []
    if isinstance(raw, str):
        items = [p.strip() for p in raw.replace(";", ",").split(",") if p.strip()]
    elif isinstance(raw, (list, tuple)):
        items = list(raw)
    else:
        items = [raw]
    out: list[int] = []
    for item in items:
        if isinstance(item, bool) or item is None:
            raise ValueError("bad pick")
        if isinstance(item, int):
            out.append(item)
            continue
        text = str(item).strip()
        if text.isdigit():
            out.append(int(text))
            continue
        raise ValueError("bad pick")
    return out


def score_votes(room: Room) -> tuple[int | None, list[int], dict[int, int]]:
    cands = vote_candidates(room)
    counts: Counter[int] = Counter()
    for picks in room.votes.values():
        for i in picks:
            if i in cands:
                counts[i] += 1
    tally = {i: counts.get(i, 0) for i in cands}
    if not any(tally.values()):
        return None, list(cands), tally
    top = max(tally.values())
    leaders = [i for i in cands if tally[i] == top]
    if len(leaders) == 1:
        return leaders[0], [], tally
    return None, leaders, tally


def format_tally(tally: dict[int, int]) -> str:
    if not tally:
        return "—"
    return " ".join(f"{i}×{n}" for i, n in tally.items())
