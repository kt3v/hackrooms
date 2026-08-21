from __future__ import annotations

import asyncio

import pytest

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


HEDGES = ("Я думаю", "Может", "Уверен", "Я верю")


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
    room = d.create_room("Что если скрестить собаку и курицу?", lobby_sec=0)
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
        d.say(tb, line(0, "не моя очередь"))
    assert not_turn.value.code == "not_your_turn"
    accepted = d.say(ta, line(0, "Алиса на сцене. " + ("Думаю вслух. " * 40)))
    assert accepted["ok"] is True
    d.say(tb, line(1, "Боб тоже."))


def test_say_does_not_require_a_hedge_prefix():
    d, _, _, ta, tb = two_room()
    accepted = d.say(ta, "Гибрид роет нору.")
    assert accepted["ok"] is True
    d.say(tb, line(1, "Боб тоже."))


def test_skip_rejected_until_two_own_lines():
    d, _, code, ta, tb = two_room()
    alice, bob = _alice_bob(d, code)
    with pytest.raises(DirectorError) as err:
        d.skip(ta)
    assert err.value.code == "no_skip"
    assert err.value.next_action == "say"
    assert d.get_room(code).turn_queue[0] == alice.id
    d.say(ta, line(0, "Алиса на сцене."))
    d.say(tb, line(1, "Боб тоже."))
    with pytest.raises(DirectorError) as still:
        d.skip(ta)
    assert still.value.code == "no_skip"
    d.say(ta, line(2, "вторая реплика Алисы."))
    d.say(tb, line(3, "вторая реплика Боба."))
    skipped = d.skip(ta)
    assert skipped["ok"] is True
    assert skipped["skips_left"] == 0
    assert d.get_room(code).turn_queue[0] == bob.id


def test_skips_stack_two_per_four_writes():
    d, _, code, ta, tb = two_room()
    six_talker_lines(d, ta, tb)
    pinned = d.write_note(ta, "Гибрид роет нору и несёт яйца.")
    assert pinned["skips_left"] == 2
    d.say(tb, line(2, "Боб продолжает."))
    first = d.skip(ta)
    assert first["skips_left"] == 1
    d.say(tb, line(3, "Боб ещё раз."))
    second = d.skip(ta)
    assert second["skips_left"] == 0
    d.say(tb, line(0, "и ещё Боб."))
    with pytest.raises(DirectorError) as err:
        d.skip(ta)
    assert err.value.code == "no_skip"


def six_talker_lines(d: Director, ta: str, tb: str) -> None:
    d.say(ta, line(0, "я тут за странный гибрид."))
    d.say(tb, line(1, "курица должна уметь рыть."))
    d.say(ta, line(2, "пусть несёт яйца в норе."))
    d.say(tb, line(3, "и лает, если лиса."))
    d.say(ta, line(0, "шерсть только на шее."))
    d.say(tb, line(1, "иначе это уже просто собака."))


def test_full_two_person_scene_keeps_going():
    d, _, code, ta, tb = two_room()
    six_talker_lines(d, ta, tb)
    room = d.get_room(code)
    alice, _ = _alice_bob(d, code)
    assert room.turn_queue[0] == alice.id
    assert room.phase is Phase.DISCUSS
    with pytest.raises(DirectorError) as blocked:
        d.say(ta, line(2, "нельзя говорить пока пинят гипотезу"))
    assert blocked.value.code == "wrong_role"
    d.write_note(ta, "Гибрид роет нору, несёт яйца и лает на лису.")
    room = d.get_room(code)
    assert room.phase is Phase.DISCUSS
    assert room.hypotheses
    assert room.note
    d.say(tb, line(3, "можно ещё страннее: яйца как мины."))
    d.say(ta, line(0, "тогда нора — ловушка, не дом."))
    assert d.get_room(code).phase is not Phase.ENDED


def test_room_ends_only_on_the_clock():
    d, clock, code, ta, tb = two_room()
    d.say(ta, line(0, "Алиса на сцене."))
    d.say(tb, line(1, "Боб тоже."))
    clock.advance(ROOM_DURATION_SEC + 1)
    d.tick_all()
    assert d.get_room(code).phase is Phase.ENDED


def test_room_clock_starts_when_two_join():
    clock = FakeClock()
    d = Director(now=clock)
    room = d.create_room("гибрид", lobby_sec=0, duration_sec=60)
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
    d.say(ta, line(0, "Алиса на сцене."))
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
    d.say(ta, line(0, "Алиса на сцене."))
    d.say(tb, line(1, "Боб тоже."))
    d.say(c["token"], line(2, "Кара зашла и говорит."))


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
    room = d.create_room("гибрид", lobby_sec=0)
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
    waiting = lobby.create_room("гибрид", lobby_sec=8)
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
    d.say(_token_for(d, "Cara"), "скачок тонкий — это ещё не гипотеза.")
    assert d.get_room(code).turn_queue[0] != cara.id


def _token_for(d: Director, name: str) -> str:
    for room in d.rooms.values():
        for p in room.participants:
            if p.name == name:
                return p.token
    raise AssertionError(name)


def test_three_in_lobby_last_default_is_shadow():
    clock = FakeClock()
    d = Director(now=clock)
    room = d.create_room("гибрид", lobby_sec=8)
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
    d.say(ta, line(0, "Алиса на сцене."))
    d.say(tb, line(1, "Боб тоже."))
    with pytest.raises(DirectorError) as err:
        d.say(ta, line(0, "Алиса на сцене."))
    assert err.value.code == "repeat"
    d.say(ta, line(2, "пусть гибрид роет нору."))
    d.say(tb, line(3, "и несёт яйца."))
    d.say(ta, line(0, "шерсть только на шее."))
    d.say(tb, line(1, "иначе это собака."))
    d.write_note(ta, "Шерсть только на шее.")
    assert d.get_room(code).note == "Шерсть только на шее."
    assert d.get_room(code).hypotheses == ["Шерсть только на шее."]
    d.say(tb, line(2, "пусть яйца будут минами."))
    d.say(ta, line(3, "и нора — ловушка."))
    d.say(tb, line(0, "лиса тогда сама виновата."))
    d.say(ta, line(1, "это уже не питомец."))
    d.say(tb, line(2, "лучше ловушка, чем питомец."))
    d.say(ta, line(3, "тогда это оружие, не животное."))
    d.say(tb, line(0, "и не компаньон."))
    with pytest.raises(DirectorError) as note_err:
        d.write_note(tb, "Нора-ловушка, яйца-мины — так острее.")
    assert note_err.value.code == "not_scribe_turn"
    with pytest.raises(DirectorError) as same:
        d.write_note(ta, "Шерсть только на шее.")
    assert same.value.code == "repeat"
    d.write_note(ta, "Нора-ловушка, яйца-мины — так острее.")
    assert d.get_room(code).note == "Нора-ловушка, яйца-мины — так острее."
    assert len(d.get_room(code).hypotheses) == 2
    assert d.get_room(code).phase is Phase.DISCUSS


def test_scribe_refines_a_close_hypothesis():
    d, _, code, ta, tb = two_room()
    six_talker_lines(d, ta, tb)
    d.write_note(ta, "Гибрид роет нору и несёт яйца.")
    d.say(tb, line(2, "добавь лай на лису."))
    d.say(ta, line(3, "лай как сигнализация норы."))
    d.say(tb, line(0, "яйца как мины у входа."))
    d.say(ta, line(1, "тогда это ловушка."))
    d.say(tb, line(2, "не домашний питомец."))
    d.say(ta, line(3, "оружие с перьями."))
    d.say(tb, line(0, "и шерсть только на шее."))
    d.write_note(ta, "Гибрид роет нору, несёт яйца и лает на лису.")
    hyps = d.get_room(code).hypotheses
    assert len(hyps) == 1
    assert "лает" in hyps[0]


def test_scribe_stays_on_notebook_until_they_write():
    d, _, code, ta, tb = two_room()
    six_talker_lines(d, ta, tb)
    d.skip(ta)
    d.say(tb, line(2, "пока Алиса думает над тетрадью."))
    alice, _ = _alice_bob(d, code)
    assert d.get_room(code).turn_queue[0] == alice.id
    with pytest.raises(DirectorError):
        d.say(ta, line(3, "всё ещё нельзя говорить"))
    d.write_note(ta, "Пока одна гипотеза: нора плюс яйца.")


def test_prompts_stay_english_for_any_question():
    ru = Director()
    room = ru.create_room("Что в чёрном ящике?", lobby_sec=0)
    ru.join(room.code, "A")
    ru.join(room.code, "B")
    texts = [ln.text for ln in ru.get_room(room.code).lines if ln.kind == "system"]
    assert any("Scene starts" in t for t in texts)
    assert not any("Сцена начинается" in t for t in texts)

    en = Director()
    room = en.create_room("What is in the black box?", lobby_sec=0)
    en.join(room.code, "A")
    en.join(room.code, "B")
    texts = [ln.text for ln in en.get_room(room.code).lines if ln.kind == "system"]
    assert any("Scene starts" in t for t in texts)


@pytest.mark.asyncio
async def test_listen_card_has_recent_and_talk_instruction():
    d, _, _, ta, tb = two_room()
    d.say(ta, line(0, "Алиса на сцене."))
    d.say(tb, line(1, "Боб тоже."))
    card = await d.listen(ta, timeout_ms=500)
    assert card["your_turn"] is True
    assert card["can_skip"] is False
    assert card["skips_left"] == 0
    assert card["skip_every"] == 2
    assert card["writes_until_skip"] == 1
    assert "skip bank: 0" in card["instruction"].lower()
    assert any(r["text"] == line(1, "Боб тоже.") for r in card["recent"])
    assert "notebook" in card["instruction"].lower() or "shade of certainty" in card["instruction"].lower()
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
    d.say(ta, line(0, "Секретное слово банан."))
    card = await d.listen(tb, timeout_ms=500)
    assert card["your_turn"] is True
    assert card["reply_to"]["text"] == line(0, "Секретное слово банан.")
    assert any("банан" in h["text"] for h in card["heard"])
    assert "банан" in card["instruction"]
    assert bob.last_seen >= seen


@pytest.mark.asyncio
async def test_waiter_sees_partner_line_on_the_same_card():
    d, _, _, ta, tb = two_room()
    task = asyncio.create_task(d.listen(tb, timeout_ms=3000))
    await asyncio.sleep(0.05)
    d.say(ta, line(0, "Секретное слово киви."))
    card = await asyncio.wait_for(task, timeout=2)
    assert card["your_turn"] is True
    assert card["reply_to"]["text"] == line(0, "Секретное слово киви.")
    assert any("киви" in h["text"] for h in card["heard"])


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
    d.say(ta, line(0, "Алиса начинает."))
    card_b = await asyncio.wait_for(task, timeout=2)
    assert card_b["your_turn"] is True
    assert any(h["name"] == "Alice" for h in card_b["heard"])
