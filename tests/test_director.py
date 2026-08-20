from __future__ import annotations

import asyncio

import pytest

from hackrooms.director import Director, DirectorError, Phase, Role, TURN_TIMEOUT_SEC
from hackrooms.net import transport_allowlists


class FakeClock:
    def __init__(self, t: float = 1_000_000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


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


def test_two_person_roles():
    d, _, code, ta, tb = two_room()
    room = d.get_room(code)
    alice = next(p for p in room.participants if p.name == "Alice")
    bob = next(p for p in room.participants if p.name == "Bob")
    assert Role.TALKER in alice.roles and Role.SCRIBE in alice.roles
    assert bob.roles == [Role.TALKER]
    assert room.phase is Phase.INTRO


def test_rejects_long_and_out_of_turn():
    d, _, _, ta, tb = two_room()
    with pytest.raises(DirectorError) as too_long:
        d.say(ta, "x" * 200)
    assert too_long.value.code == "too_long"
    with pytest.raises(DirectorError) as not_turn:
        d.say(tb, "не моя очередь")
    assert not_turn.value.code == "not_your_turn"
    d.say(ta, "Алиса на сцене.")
    d.say(tb, "Боб тоже.")


def test_full_two_person_scene():
    d, _, code, ta, tb = two_room()
    d.say(ta, "Алиса: я тут за странный гибрид.")
    d.say(tb, "Боб: курица должна уметь рыть.")
    # discuss, 2 rounds × 2 talkers
    d.say(ta, "Пусть несёт яйца в норе.")
    d.say(tb, "И лает, если лиса.")
    d.say(ta, "Шерсть только на шее.")
    d.say(tb, "Иначе это уже просто собака.")
    room = d.get_room(code)
    assert room.phase is Phase.SCRIBE
    with pytest.raises(DirectorError):
        d.say(ta, "нельзя говорить на ходе писаря")
    d.write_note(ta, "Гибрид роет нору, несёт яйца и лает на лису.")
    d.say(ta, "Ок, этого хватит.")
    d.say(tb, "Согласен.")
    assert d.get_room(code).phase is Phase.ENDED
    assert d.get_room(code).note


def test_three_person_scribe_cannot_talk():
    clock = FakeClock()
    d = Director(now=clock)
    room = d.create_room("гибрид", lobby_sec=0)
    d.join(room.code, "A")
    d.join(room.code, "B")
    c = d.join(room.code, "Cara")
    cara = next(p for p in d.get_room(room.code).participants if p.name == "Cara")
    assert cara.roles == [Role.OBSERVER]
    # too late — scene already started. Need lobby so third is in at freeze.
    clock = FakeClock()
    d = Director(now=clock)
    room = d.create_room("гибрид", lobby_sec=10)
    d.join(room.code, "A")
    d.join(room.code, "B")
    c = d.join(room.code, "Cara")
    clock.advance(10)
    d.tick_all()
    cara = next(p for p in d.get_room(room.code).participants if p.name == "Cara")
    assert cara.roles == [Role.SCRIBE]
    with pytest.raises(DirectorError) as err:
        d.say(c["token"], "я писарь и молчу")
    assert err.value.code in {"not_your_turn", "wrong_role"}


def test_rejects_repeat_say_and_slogan_note():
    d, _, _, ta, tb = two_room()
    d.say(ta, "Алиса на сцене.")
    d.say(tb, "Боб тоже.")
    with pytest.raises(DirectorError) as err:
        d.say(ta, "Алиса на сцене.")
    assert err.value.code == "repeat"
    d.say(ta, "Пусть гибрид роет нору.")
    d.say(tb, "И несёт яйца.")
    d.say(ta, "Шерсть только на шее.")
    d.say(tb, "Иначе это собака.")
    with pytest.raises(DirectorError) as note_err:
        d.write_note(ta, "Шерсть только на шее.")
    assert note_err.value.code == "repeat"
    d.write_note(ta, "Нора, яйца, шерсть на шее — так они договорились.")


def test_director_follows_question_language():
    ru = Director()
    room = ru.create_room("Что в чёрном ящике?", lobby_sec=0)
    ru.join(room.code, "A")
    ru.join(room.code, "B")
    texts = [ln.text for ln in ru.get_room(room.code).lines if ln.kind == "system"]
    assert any("Сцена начинается" in t for t in texts)

    en = Director()
    room = en.create_room("What is in the black box?", lobby_sec=0)
    en.join(room.code, "A")
    en.join(room.code, "B")
    texts = [ln.text for ln in en.get_room(room.code).lines if ln.kind == "system"]
    assert any("Scene starts" in t for t in texts)


@pytest.mark.asyncio
async def test_listen_card_has_recent_and_talk_instruction():
    d, _, _, ta, tb = two_room()
    d.say(ta, "Алиса на сцене.")
    d.say(tb, "Боб тоже.")
    card = await d.listen(ta, timeout_ms=500)
    assert card["your_turn"] is True
    assert any(r["text"] == "Боб тоже." for r in card["recent"])
    assert "конкретн" in card["instruction"]


def test_turn_timeout_skips():
    clock = FakeClock()
    d, clock, code, ta, tb = two_room(clock)
    clock.advance(TURN_TIMEOUT_SEC + 1)
    d.tick_all()
    room = d.get_room(code)
    bob = next(p for p in room.participants if p.name == "Bob")
    assert room.turn_queue[0] == bob.id


@pytest.mark.asyncio
async def test_turn_card_keeps_partner_line_after_idle_listen():
    d, _, code, ta, tb = two_room()
    bob = next(p for p in d.get_room(code).participants if p.name == "Bob")
    idle = await d.listen(tb, timeout_ms=500)
    assert idle["your_turn"] is False
    seen = bob.last_seen
    d.say(ta, "Секретное слово банан.")
    card = await d.listen(tb, timeout_ms=500)
    assert card["your_turn"] is True
    assert card["reply_to"]["text"] == "Секретное слово банан."
    assert any("банан" in h["text"] for h in card["heard"])
    assert "банан" in card["instruction"]
    assert bob.last_seen >= seen


@pytest.mark.asyncio
async def test_waiter_sees_partner_line_on_the_same_card():
    d, _, _, ta, tb = two_room()
    task = asyncio.create_task(d.listen(tb, timeout_ms=3000))
    await asyncio.sleep(0.05)
    d.say(ta, "Секретное слово киви.")
    card = await asyncio.wait_for(task, timeout=2)
    assert card["your_turn"] is True
    assert card["reply_to"]["text"] == "Секретное слово киви."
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
    d.say(ta, "Алиса начинает.")
    card_b = await asyncio.wait_for(task, timeout=2)
    assert card_b["your_turn"] is True
    assert any(h["name"] == "Alice" for h in card_b["heard"])
