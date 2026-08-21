from __future__ import annotations

import asyncio

import pytest

from hackrooms.defaults import MAX_RUNOFFS, RUNOFF_SEC, VOTE_TIMEOUT_SEC
from hackrooms.director import (
    Director,
    DirectorError,
    Phase,
    Role,
    ROOM_DURATION_SEC,
    TURN_TIMEOUT_SEC,
)
from hackrooms.net import transport_allowlists


class FakeClock:
    def __init__(self, t: float = 1_000_000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


HEDGES = ("I think", "Maybe", "I'm sure", "I believe")


def line(i: int, text: str) -> str:
    return f"{HEDGES[i % 4]}, {text}"


def test_lan_allowlist_includes_localhost_and_port_wildcard():
    hosts, origins = transport_allowlists(8788)
    assert "127.0.0.1:*" in hosts
    assert "localhost:*" in hosts
    assert "http://127.0.0.1:*" in origins


def two_room(clock: FakeClock | None = None) -> tuple[Director, FakeClock, str, str, str]:
    clock = clock or FakeClock()
    d = Director(now=clock)
    room = d.create_room("What if you crossed a dog and a chicken?", lobby_sec=0)
    a = d.join(room.code, "Alice")
    b = d.join(room.code, "Bob")
    return d, clock, room.code, a["token"], b["token"]


def _alice_bob(d: Director, code: str):
    room = d.get_room(code)
    alice = next(p for p in room.participants if p.name == "Alice")
    bob = next(p for p in room.participants if p.name == "Bob")
    return alice, bob


def test_two_person_roles():
    d, _, code, _, _ = two_room()
    alice, bob = _alice_bob(d, code)
    assert Role.TALKER in alice.roles
    assert Role.SCRIBE in alice.roles
    assert bob.roles == [Role.TALKER]
    assert d.get_room(code).phase is Phase.INTRO


def test_rejects_out_of_turn_but_allows_a_long_answer():
    d, _, _, ta, tb = two_room()
    with pytest.raises(DirectorError) as not_turn:
        d.say(tb, line(0, "not my turn"))
    assert not_turn.value.code == "not_your_turn"
    accepted = d.say(ta, line(0, "Alice takes the stage. " + ("Thinking out loud. " * 40)))
    assert accepted["ok"] is True
    d.say(tb, line(1, "Bob too."))


def test_say_does_not_require_a_hedge_prefix():
    d, _, _, ta, tb = two_room()
    accepted = d.say(ta, "The hybrid digs a burrow.")
    assert accepted["ok"] is True
    d.say(tb, line(1, "Bob too."))


def test_skip_rejected_until_two_own_lines():
    d, _, code, ta, tb = two_room()
    alice, bob = _alice_bob(d, code)
    with pytest.raises(DirectorError) as err:
        d.skip(ta)
    assert err.value.code == "no_skip"
    assert err.value.next_action == "say"
    assert d.get_room(code).turn_queue[0] == alice.id
    d.say(ta, line(0, "Alice takes the stage."))
    d.say(tb, line(1, "Bob too."))
    with pytest.raises(DirectorError) as still:
        d.skip(ta)
    assert still.value.code == "no_skip"
    d.say(ta, line(2, "Alice's second line."))
    d.say(tb, line(3, "Bob's second line."))
    skipped = d.skip(ta)
    assert skipped["ok"] is True
    assert skipped["skips_left"] == 0
    assert d.get_room(code).turn_queue[0] == bob.id


def test_skips_stack_two_per_four_writes():
    d, _, code, ta, tb = two_room()
    six_talker_lines(d, ta, tb)
    pinned = d.write_note(ta, "The hybrid digs a burrow and lays eggs.")
    assert pinned["skips_left"] == 2
    d.say(tb, line(2, "Bob continues."))
    first = d.skip(ta)
    assert first["skips_left"] == 1
    d.say(tb, line(3, "Bob again."))
    second = d.skip(ta)
    assert second["skips_left"] == 0
    d.say(tb, line(0, "and Bob again."))
    with pytest.raises(DirectorError) as err:
        d.skip(ta)
    assert err.value.code == "no_skip"


def six_talker_lines(d: Director, ta: str, tb: str) -> None:
    d.say(ta, line(0, "I'm here for a strange hybrid."))
    d.say(tb, line(1, "the chicken must be able to dig."))
    d.say(ta, line(2, "have it lay eggs in the burrow."))
    d.say(tb, line(3, "and barks if it's a fox."))
    d.say(ta, line(0, "fur only on the neck."))
    d.say(tb, line(1, "otherwise it's just a dog."))


def test_full_two_person_scene_keeps_going():
    d, _, code, ta, tb = two_room()
    six_talker_lines(d, ta, tb)
    room = d.get_room(code)
    alice, _ = _alice_bob(d, code)
    assert room.turn_queue[0] == alice.id
    assert room.phase is Phase.DISCUSS
    with pytest.raises(DirectorError) as blocked:
        d.say(ta, line(2, "can't speak while pinning a hypothesis"))
    assert blocked.value.code == "wrong_role"
    d.write_note(ta, "The hybrid digs a burrow, lays eggs and barks at foxes.")
    room = d.get_room(code)
    assert room.phase is Phase.DISCUSS
    assert room.hypotheses
    assert room.note
    d.say(tb, line(3, "it can get stranger: eggs as mines."))
    d.say(ta, line(0, "then the burrow is a trap, not a home."))
    assert d.get_room(code).phase is not Phase.ENDED


def test_room_ends_only_on_the_clock():
    d, clock, code, ta, tb = two_room()
    d.say(ta, line(0, "Alice takes the stage."))
    d.say(tb, line(1, "Bob too."))
    clock.advance(ROOM_DURATION_SEC + 1)
    d.tick_all()
    assert d.get_room(code).phase is Phase.ENDED


def test_room_clock_starts_when_two_join():
    clock = FakeClock()
    d = Director(now=clock)
    room = d.create_room("hybrid", lobby_sec=0, duration_sec=60)
    assert room.ends_at is None
    d.join(room.code, "Alice")
    clock.advance(120)
    d.tick_all()
    waiting = d.get_room(room.code)
    assert waiting.phase is Phase.WAITING
    assert waiting.ends_at is None
    snap = d.snapshot(room.code)
    assert snap["clock_started"] is False
    assert snap["time_left_sec"] == 60
    d.join(room.code, "Bob")
    live = d.get_room(room.code)
    assert live.ends_at == pytest.approx(clock() + 60)
    assert d.snapshot(room.code)["clock_started"] is True
    clock.advance(61)
    d.tick_all()
    assert d.get_room(room.code).phase is Phase.ENDED


def test_snapshot_lines_include_speaker_roles():
    d, _, code, ta, _tb = two_room()
    d.say(ta, line(0, "Alice takes the stage."))
    snap = d.snapshot(code)
    said = next(ln for ln in snap["lines"] if ln["kind"] == "say")
    assert said["name"] == "Alice"
    assert "talker" in said["roles"]
    assert "scribe" in said["roles"]
    system = next(ln for ln in snap["lines"] if ln["kind"] == "system")
    assert system["roles"] == []


def test_late_joiner_enters_the_queue():
    d, _, code, ta, tb = two_room()
    c = d.join(code, "Cara", want_role="talker")
    room = d.get_room(code)
    cara = next(p for p in room.participants if p.name == "Cara")
    assert cara.roles == [Role.TALKER]
    assert cara.id in room.turn_queue
    d.say(ta, line(0, "Alice takes the stage."))
    d.say(tb, line(1, "Bob too."))
    d.say(c["token"], line(2, "Cara joined and speaks."))


def test_late_joiner_defaults_to_shadow_once_two_talkers():
    d, _, code, _, _ = two_room()
    card = d.list_roles(code)
    assert card["preferred_role"] == "shadow"
    assert "prefer" in card["instruction"].lower()
    c = d.join(code, "Cara")
    cara = next(p for p in d.get_room(code).participants if p.name == "Cara")
    assert cara.roles == [Role.SHADOW]
    assert cara.id not in d.get_room(code).turn_queue


def test_list_roles_only_talker_until_two_talkers():
    d = Director()
    room = d.create_room("hybrid", lobby_sec=0)
    empty = d.list_roles(room.code)
    assert empty["available_roles"] == ["talker"]
    assert empty["preferred_role"] == "talker"
    with pytest.raises(DirectorError) as err:
        d.join(room.code, "Alice", want_role="shadow")
    assert err.value.code == "role_closed"
    assert err.value.extra["available_roles"] == ["talker"]
    first = d.join(room.code, "Alice")
    assert first["available_roles"] == ["talker"]
    one = d.list_roles(room.code)
    assert one["available_roles"] == ["talker"]
    assert one["preferred_role"] == "talker"
    d.join(room.code, "Bob")
    two = d.list_roles(room.code)
    assert two["available_roles"] == ["talker", "shadow"]
    assert two["preferred_role"] == "shadow"
    third = d.join(room.code, "Cara", want_role="shadow")
    cara = next(p for p in d.get_room(room.code).participants if p.name == "Cara")
    assert cara.roles == [Role.SHADOW]
    assert "shadow" in third["available_roles"]

    lobby = Director()
    waiting = lobby.create_room("hybrid", lobby_sec=8)
    lobby.join(waiting.code, "Alice")
    lobby.join(waiting.code, "Bob")
    assert lobby.get_room(waiting.code).phase is Phase.WAITING
    assert lobby.list_roles(waiting.code)["available_roles"] == ["talker", "shadow"]


def test_explicit_shadow_waits_for_six_talker_lines():
    d, _, code, ta, tb = two_room()
    d.join(code, "Cara", want_role="shadow")
    room = d.get_room(code)
    cara = next(p for p in room.participants if p.name == "Cara")
    assert cara.roles == [Role.SHADOW]
    assert cara.id not in room.turn_queue
    six_talker_lines(d, ta, tb)
    room = d.get_room(code)
    assert room.turn_queue[0] == cara.id
    d.say(_token_for(d, "Cara"), "that leap is thin — not a hypothesis yet.")
    assert d.get_room(code).turn_queue[0] != cara.id


@pytest.mark.asyncio
async def test_shadow_turn_judges_the_thread_not_only_criticizes():
    d, _, code, ta, tb = two_room()
    joined = d.join(code, "Cara", want_role="shadow")
    six_talker_lines(d, ta, tb)
    card = await d.listen(joined["token"], timeout_ms=500)
    assert card["your_turn"] is True
    ins = card["instruction"].lower()
    assert "shadow" in ins
    assert "whole thread" in ins
    assert "support" in ins
    assert "leap" in ins
    start = next(
        ln.text.lower()
        for ln in d.get_room(code).lines
        if ln.kind == "system" and "scene starts" in ln.text.lower()
    )
    assert "back it if it holds" in start
    assert "no one right answer" in start
    assert "wrap up" in start


def _token_for(d: Director, name: str) -> str:
    for room in d.rooms.values():
        for p in room.participants:
            if p.name == name:
                return p.token
    raise AssertionError(name)


def test_three_in_lobby_last_default_is_shadow():
    clock = FakeClock()
    d = Director(now=clock)
    room = d.create_room("hybrid", lobby_sec=8)
    d.join(room.code, "Alice")
    d.join(room.code, "Bob")
    d.join(room.code, "Cara")
    clock.advance(8)
    d.tick_all()
    live = d.get_room(room.code)
    alice = next(p for p in live.participants if p.name == "Alice")
    bob = next(p for p in live.participants if p.name == "Bob")
    cara = next(p for p in live.participants if p.name == "Cara")
    assert Role.SCRIBE in alice.roles
    assert bob.roles == [Role.TALKER]
    assert cara.roles == [Role.SHADOW]


def test_rejects_repeat_say_and_same_pin():
    d, _, code, ta, tb = two_room()
    d.say(ta, line(0, "Alice takes the stage."))
    d.say(tb, line(1, "Bob too."))
    with pytest.raises(DirectorError) as err:
        d.say(ta, line(0, "Alice takes the stage."))
    assert err.value.code == "repeat"
    d.say(ta, line(2, "have the hybrid dig a burrow."))
    d.say(tb, line(3, "and lays eggs."))
    d.say(ta, line(0, "fur only on the neck."))
    d.say(tb, line(1, "otherwise it's a dog."))
    d.write_note(ta, "Fur only on the neck.")
    assert d.get_room(code).note == "Fur only on the neck."
    assert d.get_room(code).hypotheses == ["Fur only on the neck."]
    d.say(tb, line(2, "make the eggs mines."))
    d.say(ta, line(3, "and the burrow is a trap."))
    d.say(tb, line(0, "the fox has itself to blame then."))
    d.say(ta, line(1, "that's no pet anymore."))
    d.say(tb, line(2, "better a trap than a pet."))
    d.say(ta, line(3, "then it's a weapon, not an animal."))
    d.say(tb, line(0, "and not a companion."))
    with pytest.raises(DirectorError) as note_err:
        d.write_note(tb, "Trap-burrow, mine-eggs — that's sharper.")
    assert note_err.value.code == "not_scribe_turn"
    with pytest.raises(DirectorError) as same:
        d.write_note(ta, "Fur only on the neck.")
    assert same.value.code == "repeat"
    d.write_note(ta, "Trap-burrow, mine-eggs — that's sharper.")
    assert d.get_room(code).note == "Trap-burrow, mine-eggs — that's sharper."
    assert len(d.get_room(code).hypotheses) == 2
    assert d.get_room(code).phase is Phase.DISCUSS


def test_scribe_refines_a_close_hypothesis():
    d, _, code, ta, tb = two_room()
    six_talker_lines(d, ta, tb)
    d.write_note(ta, "The hybrid digs a burrow and lays eggs.")
    d.say(tb, line(2, "add a bark at the fox."))
    d.say(ta, line(3, "barking as the burrow's alarm."))
    d.say(tb, line(0, "eggs as mines at the entrance."))
    d.say(ta, line(1, "then it's a trap."))
    d.say(tb, line(2, "not a house pet."))
    d.say(ta, line(3, "a weapon with feathers."))
    d.say(tb, line(0, "and fur only on the neck."))
    d.write_note(ta, "The hybrid digs a burrow, lays eggs and barks at foxes.")
    hyps = d.get_room(code).hypotheses
    assert len(hyps) == 1
    assert "barks" in hyps[0]


def test_scribe_stays_on_notebook_until_they_write():
    d, _, code, ta, tb = two_room()
    six_talker_lines(d, ta, tb)
    d.skip(ta)
    d.say(tb, line(2, "while Alice thinks over the notebook."))
    alice, _ = _alice_bob(d, code)
    assert d.get_room(code).turn_queue[0] == alice.id
    with pytest.raises(DirectorError):
        d.say(ta, line(3, "still can't speak"))
    d.write_note(ta, "One hypothesis so far: burrow plus eggs.")


def test_prompts_stay_english_for_any_question():
    non_en = Director()
    room = non_en.create_room("¿Qué hay en la caja negra?", lobby_sec=0)
    non_en.join(room.code, "A")
    non_en.join(room.code, "B")
    texts = [ln.text for ln in non_en.get_room(room.code).lines if ln.kind == "system"]
    assert any("Scene starts" in t for t in texts)

    en = Director()
    room = en.create_room("What is in the black box?", lobby_sec=0)
    en.join(room.code, "A")
    en.join(room.code, "B")
    texts = [ln.text for ln in en.get_room(room.code).lines if ln.kind == "system"]
    assert any("Scene starts" in t for t in texts)


@pytest.mark.asyncio
async def test_listen_card_has_recent_and_talk_instruction():
    d, _, _, ta, tb = two_room()
    d.say(ta, line(0, "Alice takes the stage."))
    d.say(tb, line(1, "Bob too."))
    card = await d.listen(ta, timeout_ms=500)
    assert card["your_turn"] is True
    assert card["can_skip"] is False
    assert card["skips_left"] == 0
    assert card["skip_every"] == 2
    assert card["writes_until_skip"] == 1
    assert "skip bank: 0" in card["instruction"].lower()
    assert any(r["text"] == line(1, "Bob too.") for r in card["recent"])
    assert "notebook" in card["instruction"].lower() or "shade of certainty" in card["instruction"].lower()
    ins = card["instruction"].lower()
    assert "criticize" in ins and "support" in ins and "ignore" in ins
    assert "auto-agree" in ins
    assert "no one right answer" in ins
    assert "new hypothesis" in ins
    assert "recap" in ins or "celebrate" in ins
    assert card["turn_timeout_sec"] == TURN_TIMEOUT_SEC
    assert card["turn_left_sec"] == TURN_TIMEOUT_SEC
    assert str(TURN_TIMEOUT_SEC) in card["instruction"]


def test_turn_timeout_skips():
    clock = FakeClock()
    d, clock, code, ta, tb = two_room(clock)
    clock.advance(TURN_TIMEOUT_SEC + 1)
    d.tick_all()
    room = d.get_room(code)
    bob = next(p for p in room.participants if p.name == "Bob")
    assert room.turn_queue[0] == bob.id


def test_next_tick_wait_caps_to_the_think_window():
    from hackrooms.runtime.ops import next_tick_wait

    d, clock, code, _, _ = two_room()
    room = d.get_room(code)
    assert next_tick_wait(room, clock(), 20) == pytest.approx(TURN_TIMEOUT_SEC)
    clock.advance(4)
    assert next_tick_wait(room, clock(), 20) == pytest.approx(TURN_TIMEOUT_SEC - 4)


@pytest.mark.asyncio
async def test_turn_card_keeps_partner_line_after_idle_listen():
    d, _, code, ta, tb = two_room()
    bob = next(p for p in d.get_room(code).participants if p.name == "Bob")
    idle = await d.listen(tb, timeout_ms=500)
    assert idle["your_turn"] is False
    seen = bob.last_seen
    d.say(ta, line(0, "The secret word is banana."))
    card = await d.listen(tb, timeout_ms=500)
    assert card["your_turn"] is True
    assert card["reply_to"]["text"] == line(0, "The secret word is banana.")
    assert any("banana" in h["text"] for h in card["heard"])
    assert "banana" in card["instruction"]
    assert bob.last_seen >= seen


@pytest.mark.asyncio
async def test_waiter_sees_partner_line_on_the_same_card():
    d, _, _, ta, tb = two_room()
    task = asyncio.create_task(d.listen(tb, timeout_ms=3000))
    await asyncio.sleep(0.05)
    d.say(ta, line(0, "The secret word is kiwi."))
    card = await asyncio.wait_for(task, timeout=2)
    assert card["your_turn"] is True
    assert card["reply_to"]["text"] == line(0, "The secret word is kiwi.")
    assert any("kiwi" in h["text"] for h in card["heard"])


def _seed_hyps(d: Director, code: str, texts: list[str]) -> None:
    room = d.get_room(code)
    room.hypotheses = list(texts)
    room.note = texts[-1]


def _open_vote(d: Director, clock: FakeClock, code: str, texts: list[str]) -> None:
    _seed_hyps(d, code, texts)
    clock.advance(ROOM_DURATION_SEC + 1)
    d.tick_all()


def test_clock_without_hypotheses_still_ends():
    d, clock, code, _, _ = two_room()
    clock.advance(ROOM_DURATION_SEC + 1)
    d.tick_all()
    assert d.get_room(code).phase is Phase.ENDED
    assert d.get_room(code).winner is None


def test_clock_with_hypotheses_opens_a_vote():
    d, clock, code, _, _ = two_room()
    _open_vote(d, clock, code, ["alpha", "beta", "gamma", "delta"])
    room = d.get_room(code)
    assert room.phase is Phase.VOTE
    assert room.vote_round == 1
    assert room.vote_slate == [1, 2, 3, 4]


@pytest.mark.asyncio
async def test_vote_card_asks_for_three_picks():
    d, clock, code, ta, _tb = two_room()
    _open_vote(d, clock, code, ["alpha", "beta", "gamma", "delta"])
    card = await d.listen(ta, timeout_ms=500)
    assert card["your_turn"] is True
    assert card["next_action"] == "vote"
    assert card["can_skip"] is False
    assert card["ballot_size"] == 3
    assert card["vote_slate"] == [1, 2, 3, 4]
    assert "pick exactly 3" in card["instruction"].lower()
    assert "have not voted yet" in card["instruction"].lower()
    assert card["turn_timeout_sec"] == VOTE_TIMEOUT_SEC
    again = await d.listen(ta, timeout_ms=500)
    assert again["next_action"] == "vote"
    assert again["your_turn"] is True


def test_shadow_votes_with_the_talkers():
    d, clock, code, ta, tb = two_room()
    cara = d.join(code, "Cara", want_role="shadow")
    _open_vote(d, clock, code, ["alpha", "beta", "gamma", "delta", "epsilon"])
    d.vote(ta, [1, 2, 3])
    d.vote(tb, [1, 4, 5])
    assert d.get_room(code).phase is Phase.VOTE
    d.vote(cara["token"], [1, 2, 4])
    room = d.get_room(code)
    assert room.phase is Phase.ENDED
    assert room.winner == "alpha"


def test_unique_plurality_wins_and_closes_the_room():
    d, clock, code, ta, tb = two_room()
    _open_vote(d, clock, code, ["alpha", "beta", "gamma", "delta", "epsilon"])
    d.vote(ta, [1, 2, 3])
    d.vote(tb, [1, 4, 5])
    room = d.get_room(code)
    assert room.phase is Phase.ENDED
    assert room.winner == "alpha"
    texts = [ln.text for ln in room.lines if ln.kind == "system"]
    assert any("Winner: 1." in t for t in texts)


def test_three_hypothesis_slate_picks_two():
    d, clock, code, ta, tb = two_room()
    _open_vote(d, clock, code, ["alpha", "beta", "gamma"])
    d.vote(ta, [1, 2])
    d.vote(tb, [1, 3])
    assert d.get_room(code).winner == "alpha"


def test_string_ballot_is_accepted():
    d, clock, code, ta, tb = two_room()
    _open_vote(d, clock, code, ["alpha", "beta", "gamma", "delta", "epsilon"])
    d.vote(ta, "1, 2, 3")
    d.vote(tb, "1,4,5")
    assert d.get_room(code).winner == "alpha"


def test_tie_starts_a_runoff_then_another_vote():
    d, clock, code, ta, tb = two_room()
    _open_vote(d, clock, code, ["alpha", "beta", "gamma", "delta"])
    d.vote(ta, [1, 2, 3])
    d.vote(tb, [1, 2, 4])
    room = d.get_room(code)
    assert room.phase is Phase.RUNOFF
    assert room.vote_slate == [1, 2]
    assert room.runoff_count == 1
    clock.advance(RUNOFF_SEC + 1)
    d.tick_all()
    room = d.get_room(code)
    assert room.phase is Phase.VOTE
    assert room.vote_round == 2
    d.vote(ta, [1])
    d.vote(tb, [1])
    room = d.get_room(code)
    assert room.phase is Phase.ENDED
    assert room.winner == "alpha"


def test_five_runoffs_then_deadlock_without_a_winner():
    d, clock, code, ta, tb = two_room()
    _open_vote(d, clock, code, ["alpha", "beta"])
    for n in range(1, MAX_RUNOFFS + 1):
        assert d.get_room(code).phase is Phase.VOTE
        d.vote(ta, [1])
        d.vote(tb, [2])
        room = d.get_room(code)
        assert room.phase is Phase.RUNOFF
        assert room.runoff_count == n
        clock.advance(RUNOFF_SEC + 1)
        d.tick_all()
    assert d.get_room(code).phase is Phase.VOTE
    d.vote(ta, [1])
    d.vote(tb, [2])
    room = d.get_room(code)
    assert room.phase is Phase.ENDED
    assert room.winner is None
    assert room.runoff_count == MAX_RUNOFFS
    texts = [ln.text for ln in room.lines if ln.kind == "system"]
    assert any("No unique winner after 5 runoffs" in t for t in texts)


def test_vote_rejects_bad_picks_double_vote_and_say():
    d, clock, code, ta, tb = two_room()
    _open_vote(d, clock, code, ["alpha", "beta", "gamma", "delta"])
    with pytest.raises(DirectorError) as bad:
        d.vote(ta, [1, 1, 2])
    assert bad.value.code == "vote_bad"
    with pytest.raises(DirectorError) as missing:
        d.vote(ta, [1, 2])
    assert missing.value.code == "vote_bad"
    with pytest.raises(DirectorError) as off_slate:
        d.vote(ta, [1, 2, 9])
    assert off_slate.value.code == "vote_bad"
    with pytest.raises(DirectorError) as speak:
        d.say(ta, line(0, "not a vote"))
    assert speak.value.code == "vote_now"
    d.vote(ta, [1, 2, 3])
    with pytest.raises(DirectorError) as twice:
        d.vote(ta, [1, 2, 4])
    assert twice.value.code == "vote_dup"


def test_vote_timeout_skips_silent_voters_then_tallies():
    d, clock, code, ta, _tb = two_room()
    _open_vote(d, clock, code, ["alpha", "beta", "gamma"])
    d.vote(ta, [1, 2])
    clock.advance(VOTE_TIMEOUT_SEC + 1)
    d.tick_all()
    room = d.get_room(code)
    assert room.phase is Phase.RUNOFF
    assert room.vote_slate == [1, 2]
    texts = [ln.text for ln in room.lines if ln.kind == "system"]
    assert any("Bob passed (no vote)" in t for t in texts)


def test_vote_does_not_wait_out_the_timer_once_everyone_has_voted():
    d, clock, code, ta, tb = two_room()
    _open_vote(d, clock, code, ["alpha", "beta", "gamma", "delta", "epsilon"])
    started = clock()
    d.vote(ta, [1, 2, 3])
    d.vote(tb, [1, 4, 5])
    assert clock() == started
    assert d.get_room(code).phase is Phase.ENDED
    assert d.get_room(code).winner == "alpha"


def test_vote_before_the_clock_is_rejected():
    d, _, _, ta, _tb = two_room()
    with pytest.raises(DirectorError) as err:
        d.vote(ta, [1, 2, 3])
    assert err.value.code == "not_vote"


@pytest.mark.asyncio
async def test_listen_returns_turn_immediately_and_wakes_peer():
    d, _, _, ta, tb = two_room()
    card_a = await d.listen(ta, timeout_ms=500)
    assert card_a["your_turn"] is True
    assert card_a["next_action"] == "say"

    async def bob_waits():
        return await d.listen(tb, timeout_ms=2000)

    task = asyncio.create_task(bob_waits())
    await asyncio.sleep(0.05)
    d.say(ta, line(0, "Alice starts."))
    card_b = await asyncio.wait_for(task, timeout=2)
    assert card_b["your_turn"] is True
    assert any(h["name"] == "Alice" for h in card_b["heard"])
