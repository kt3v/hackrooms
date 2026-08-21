from __future__ import annotations

from hackrooms.models import Room
from hackrooms.runtime.vote import ballot_size, parse_picks, score_votes


def test_ballot_size_drops_to_one_when_the_slate_has_two():
    assert ballot_size(0) == 0
    assert ballot_size(1) == 1
    assert ballot_size(2) == 1
    assert ballot_size(3) == 2
    assert ballot_size(4) == 3
    assert ballot_size(9) == 3


def test_parse_picks_accepts_lists_and_csv():
    assert parse_picks([1, 4, 2]) == [1, 4, 2]
    assert parse_picks("1, 4, 2") == [1, 4, 2]


def test_score_votes_unique_leader_and_tie():
    room = Room(code="AAA-AAA", question="q", created_at=0, hypotheses=["a", "b", "c", "d", "e"])
    room.vote_slate = [1, 2, 3, 4, 5]
    room.votes = {"a": [1, 2, 3], "b": [1, 4, 5]}
    winner, leaders, tally = score_votes(room)
    assert winner == 1
    assert leaders == []
    assert tally[1] == 2

    room.votes = {"a": [1, 2, 3], "b": [1, 2, 4]}
    winner, leaders, tally = score_votes(room)
    assert winner is None
    assert leaders == [1, 2]
    assert tally[1] == 2 and tally[2] == 2
