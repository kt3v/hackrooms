from __future__ import annotations

import asyncio
import time
from dataclasses import replace
from typing import Callable

from hackrooms.copy import script_lang, t
from hackrooms.defaults import LISTEN_DEFAULT_MS, LISTEN_MAX_MS
from hackrooms.errors import DirectorError
from hackrooms.ids import new_id, new_token
from hackrooms.models import Participant, Phase, Role, Room
from hackrooms.protocol.cards import build_listen_card, listen_ready, snapshot as snapshot_of
from hackrooms.runtime.ops import (
    add_line,
    current,
    end_room,
    is_current,
    system,
)
from hackrooms.runtime.spec import RoomSpec, classic_spec
from hackrooms.runtime.store import RoomStore
from hackrooms.runtime.waiters import WaiterHub


class Director:
    def __init__(
        self,
        now: Callable[[], float] | None = None,
        spec: RoomSpec | None = None,
    ):
        self._now = now or time.time
        self.spec = spec or classic_spec()
        self.store = RoomStore()
        self.waiters = WaiterHub()
        self._specs: dict[str, RoomSpec] = {}

    def now(self) -> float:
        return self._now()

    @property
    def rooms(self) -> dict[str, Room]:
        return self.store.rooms

    @property
    def _tokens(self) -> dict[str, tuple[str, str]]:
        return self.store._tokens

    def spec_of(self, room: Room) -> RoomSpec:
        return self._specs.get(room.code, self.spec)

    def create_room(
        self,
        question: str,
        *,
        duration_sec: int | None = None,
        lobby_sec: float | None = None,
        discuss_rounds: int | None = None,
        code: str | None = None,
        spec: RoomSpec | None = None,
    ) -> Room:
        q = " ".join(question.split())
        if not q:
            raise DirectorError("bad_question", "Question is empty.", "create_room")
        if len(q) > 400:
            raise DirectorError("bad_question", "Question is too long (max 400).", "create_room")
        used = spec or self.spec
        if duration_sec is not None:
            used = replace(used, duration_sec=duration_sec)
        if lobby_sec is not None:
            used = replace(used, lobby_sec=lobby_sec)
        if discuss_rounds is not None:
            used = replace(used, discuss_rounds=max(1, discuss_rounds))
        room_code = self.store.allocate_code(code)
        tnow = self.now()
        room = Room(
            code=room_code,
            question=q,
            created_at=tnow,
            ends_at=tnow + used.duration_sec,
            lobby_sec=used.lobby_sec,
            duration_sec=used.duration_sec,
            lang=script_lang(q),
            discuss_rounds=max(1, used.discuss_rounds),
            say_max=used.say_max,
            note_max=used.note_max,
            turn_timeout_sec=used.turn_timeout_sec,
            min_participants=used.min_participants,
        )
        self.store.add(room)
        self._specs[room.code] = used
        return room

    def get_room(self, code: str) -> Room:
        return self.store.get(code)

    def join(
        self,
        code: str,
        name: str,
        want_role: str | None = None,
    ) -> dict:
        room = self.get_room(code)
        self._tick(room)
        if room.phase is Phase.ENDED:
            raise DirectorError("room_ended", "Room already ended.", "stop")
        clean = " ".join(name.split())
        if not clean or len(clean) > 32:
            raise DirectorError("bad_name", "Name must be 1–32 characters.", "join_room")
        if any(p.name.lower() == clean.lower() for p in room.participants):
            raise DirectorError("name_taken", f"Name {clean!r} is taken.", "join_room")
        role = None
        if want_role:
            try:
                role = Role(want_role.strip().lower())
            except ValueError as exc:
                raise DirectorError(
                    "bad_role",
                    "want_role must be talker, scribe, or observer.",
                    "join_room",
                ) from exc
        p = Participant(
            id=new_id(),
            name=clean,
            token=new_token(),
            want_role=role,
            joined_at=self.now(),
        )
        if room.phase is Phase.WAITING:
            p.roles = []
        else:
            p.roles = [Role.OBSERVER]
        room.participants.append(p)
        self.store.register_token(p.token, room.code, p.id)
        system(room, self.now(), t(room.lang, "joined", name=p.name))
        if room.phase is Phase.WAITING and len(room.participants) >= room.min_participants:
            if room.lobby_ends_at is None:
                room.lobby_ends_at = self.now() + room.lobby_sec
            self._maybe_start(room)
        self.waiters.wake(room.code)
        return {
            "ok": True,
            "token": p.token,
            "name": p.name,
            "code": room.code,
            "question": room.question,
            "phase": room.phase.value,
            "roles": [r.value for r in p.roles],
            "instruction": t(room.lang, "join_next"),
            "next_action": "listen",
        }

    def resolve(self, token: str) -> tuple[Room, Participant]:
        return self.store.resolve(token)

    def say(self, token: str, text: str) -> dict:
        room, person = self.resolve(token)
        self._tick(room)
        if room.phase is Phase.ENDED:
            raise DirectorError("room_ended", t(room.lang, "room_ended"), "stop")
        spec = self.spec_of(room)
        for rule in spec.rules:
            rule.gate_say(room, person)
        line = text
        for rule in spec.rules:
            line = rule.clean_say(room, person, line)
        add_line(room, self.now(), "say", person.name, line)
        self._consume_turn(room)
        self.waiters.wake(room.code)
        return {
            "ok": True,
            "accepted": line,
            "instruction": t(room.lang, "listen_now"),
            "next_action": "listen",
        }

    def write_note(self, token: str, text: str) -> dict:
        room, person = self.resolve(token)
        self._tick(room)
        if room.phase is Phase.ENDED:
            raise DirectorError("room_ended", t(room.lang, "room_ended"), "stop")
        spec = self.spec_of(room)
        for rule in spec.rules:
            rule.gate_note(room, person)
        line = text
        for rule in spec.rules:
            line = rule.clean_note(room, person, line)
        room.note = line
        add_line(room, self.now(), "note", person.name, line)
        self._consume_turn(room)
        self.waiters.wake(room.code)
        return {
            "ok": True,
            "accepted": line,
            "instruction": t(room.lang, "listen_now"),
            "next_action": "listen",
        }

    async def listen(self, token: str, timeout_ms: int = LISTEN_DEFAULT_MS) -> dict:
        room, person = self.resolve(token)
        timeout_ms = max(500, min(int(timeout_ms), LISTEN_MAX_MS))
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_ms / 1000
        while True:
            self._tick(room)
            card = self._card(room, person)
            if listen_ready(card):
                person.last_seen = len(room.lines)
                return card
            remaining = deadline - loop.time()
            if remaining <= 0:
                return card
            await self.waiters.wait(room.code, remaining)

    def tick_all(self) -> None:
        for room in list(self.rooms.values()):
            self._tick(room)

    def snapshot(self, code: str) -> dict:
        room = self.get_room(code)
        self._tick(room)
        return snapshot_of(room, self.now())

    def _script(self, room: Room):
        return self.spec_of(room).script

    def _tick(self, room: Room) -> None:
        if room.phase is Phase.ENDED:
            return
        tnow = self.now()
        if tnow >= room.ends_at:
            end_room(room, tnow, t(room.lang, "time_up"))
            self.waiters.wake(room.code)
            return
        self._maybe_start(room)
        if room.phase in (Phase.WAITING, Phase.ENDED):
            return
        if room.turn_started_at and tnow - room.turn_started_at >= room.turn_timeout_sec:
            speaker = current(room)
            who = speaker.name if speaker else "someone"
            system(room, tnow, t(room.lang, "passed", name=who))
            self._consume_turn(room)
            self.waiters.wake(room.code)

    def _maybe_start(self, room: Room) -> None:
        if room.phase is not Phase.WAITING:
            return
        if len(room.participants) < room.min_participants:
            return
        if room.lobby_ends_at is not None and self.now() < room.lobby_ends_at:
            return
        script = self._script(room)
        script.freeze_roles(room)
        system(room, self.now(), t(room.lang, "scene_start"))
        script.start_scene(room, self.now())
        self.waiters.wake(room.code)

    def _consume_turn(self, room: Room) -> None:
        if room.turn_queue:
            room.turn_queue.pop(0)
        if room.turn_queue:
            room.turn_started_at = self.now()
            return
        room.turn_started_at = None
        self._script(room).on_queue_empty(room, self.now())

    def _card(self, room: Room, person: Participant) -> dict:
        your_turn = is_current(room, person)
        ended = room.phase is Phase.ENDED
        instruction, next_action = self._script(room).instruction(
            room, person, your_turn, ended
        )
        return build_listen_card(
            room,
            person,
            self.now(),
            instruction=instruction,
            next_action=next_action,
            your_turn=your_turn,
            ended=ended,
            recent_n=self.spec_of(room).recent_n,
        )
