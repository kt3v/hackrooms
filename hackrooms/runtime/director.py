from __future__ import annotations

import asyncio
import time
from dataclasses import replace
from typing import Callable

from hackrooms.copy import t
from hackrooms.defaults import LISTEN_DEFAULT_MS, LISTEN_MAX_MS
from hackrooms.errors import DirectorError
from hackrooms.ids import new_id, new_token
from hackrooms.models import Participant, Phase, Role, Room
from hackrooms.protocol.cards import build_listen_card, listen_ready, snapshot as snapshot_of
from hackrooms.runtime.ops import (
    add_line,
    begin_phase,
    current,
    end_room,
    is_current,
    next_tick_wait,
    room_left_sec,
    shadows,
    should_scribe,
    skip_state,
    system,
    talker_say_count,
    talkers,
    turn_left_display,
    upsert_hypothesis,
)
from hackrooms.runtime.spec import RoomSpec, classic_spec
from hackrooms.runtime.store import RoomStore
from hackrooms.runtime.waiters import WaiterHub
from hackrooms.runtime.vote import (
    ballot_size,
    format_tally,
    parse_picks,
    score_votes,
    slate_text,
    vote_candidates,
)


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
            ends_at=None,
            lobby_sec=used.lobby_sec,
            duration_sec=used.duration_sec,
            discuss_rounds=max(1, used.discuss_rounds),
            say_max=used.say_max,
            note_max=used.note_max,
            turn_timeout_sec=used.turn_timeout_sec,
            min_participants=used.min_participants,
            shadow_every=used.shadow_every,
            scribe_every=used.scribe_every,
            skip_every=used.skip_every,
            vote_timeout_sec=used.vote_timeout_sec,
            runoff_sec=used.runoff_sec,
            max_runoffs=used.max_runoffs,
        )
        self.store.add(room)
        self._specs[room.code] = used
        return room

    def open_roles(self, room: Room) -> list[str]:
        return self._script(room).available_roles(room)

    def preferred_role(self, room: Room) -> str:
        return self._script(room).preferred_role(room)

    def list_roles(self, code: str) -> dict:
        room = self.get_room(code)
        self._tick(room)
        if room.phase is Phase.ENDED:
            raise DirectorError("room_ended", t("room_ended"), "stop")
        roles = self.open_roles(room)
        preferred = self.preferred_role(room)
        return {
            "ok": True,
            "code": room.code,
            "available_roles": roles,
            "preferred_role": preferred,
            "instruction": t("list_roles", roles=", ".join(roles), preferred=preferred),
            "next_action": "join_room",
        }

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
        role = self._parse_want_role(want_role)
        open_roles = self.open_roles(room)
        chosen = role or Role(self.preferred_role(room))
        if chosen.value not in open_roles:
            raise DirectorError(
                "role_closed",
                t("role_closed", role=chosen.value, roles=", ".join(open_roles)),
                "join_room",
                available_roles=open_roles,
            )
        p = Participant(
            id=new_id(),
            name=clean,
            token=new_token(),
            want_role=chosen,
            joined_at=self.now(),
        )
        if room.phase is Phase.WAITING:
            p.roles = []
        elif chosen is Role.SHADOW:
            p.roles = [Role.SHADOW]
        else:
            p.roles = [Role.TALKER]
        room.participants.append(p)
        self.store.register_token(p.token, room.code, p.id)
        if Role.TALKER in p.roles and room.phase not in (Phase.WAITING, Phase.ENDED):
            self._enqueue_talker(room, p)
        system(room, self.now(), t("joined", name=p.name))
        if room.phase is Phase.WAITING and len(room.participants) >= room.min_participants:
            if room.ends_at is None:
                room.ends_at = self.now() + room.duration_sec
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
            "available_roles": self.open_roles(room),
            "preferred_role": self.preferred_role(room),
            "instruction": t("join_next"),
            "next_action": "listen",
        }

    def _parse_want_role(self, want_role: str | None) -> Role | None:
        if not want_role:
            return None
        raw = want_role.strip().lower()
        if raw == "scribe":
            raw = "talker"
        try:
            return Role(raw)
        except ValueError as exc:
            raise DirectorError("bad_role", t("bad_role"), "join_room") from exc

    def resolve(self, token: str) -> tuple[Room, Participant]:
        return self.store.resolve(token)

    def say(self, token: str, text: str) -> dict:
        room, person = self.resolve(token)
        self._tick(room)
        if room.phase is Phase.ENDED:
            raise DirectorError("room_ended", t("room_ended"), "stop")
        if room.phase is Phase.VOTE:
            raise DirectorError("vote_now", t("vote_now"), "vote")
        spec = self.spec_of(room)
        for rule in spec.rules:
            rule.gate_say(room, person)
        line = text
        for rule in spec.rules:
            line = rule.clean_say(room, person, line)
        add_line(room, self.now(), "say", person.name, line)
        self._consume_turn(room)
        if (
            room.phase is Phase.DISCUSS
            and Role.TALKER in person.roles
            and talker_say_count(room) % room.shadow_every == 0
        ):
            self._enqueue_shadows(room)
        self.waiters.wake(room.code)
        st = skip_state(room, person)
        return {
            "ok": True,
            "accepted": line,
            "skips_left": st["skips_left"],
            "writes_until_skip": st["writes_until_skip"],
            "instruction": t("listen_now"),
            "next_action": "listen",
        }

    def write_note(self, token: str, text: str) -> dict:
        room, person = self.resolve(token)
        self._tick(room)
        if room.phase is Phase.ENDED:
            raise DirectorError("room_ended", t("room_ended"), "stop")
        if room.phase is Phase.VOTE:
            raise DirectorError("vote_now", t("vote_now"), "vote")
        spec = self.spec_of(room)
        for rule in spec.rules:
            rule.gate_note(room, person)
        line = text
        for rule in spec.rules:
            line = rule.clean_note(room, person, line)
        upsert_hypothesis(room, line)
        add_line(room, self.now(), "note", person.name, line)
        self._consume_turn(room)
        self.waiters.wake(room.code)
        st = skip_state(room, person)
        return {
            "ok": True,
            "accepted": line,
            "hypotheses": list(room.hypotheses),
            "skips_left": st["skips_left"],
            "writes_until_skip": st["writes_until_skip"],
            "instruction": t("listen_now"),
            "next_action": "listen",
        }

    def skip(self, token: str) -> dict:
        room, person = self.resolve(token)
        self._tick(room)
        if room.phase is Phase.ENDED:
            raise DirectorError("room_ended", t("room_ended"), "stop")
        if room.phase is Phase.VOTE:
            raise DirectorError("vote_now", t("vote_now"), "vote")
        if not is_current(room, person):
            speaker = current(room)
            who = speaker.name if speaker else "—"
            raise DirectorError(
                "not_your_turn",
                t("not_your_turn", who=who),
                "listen",
            )
        st = skip_state(room, person)
        if st["skips_left"] <= 0:
            nxt = "write_note" if should_scribe(room, person) else "say"
            raise DirectorError(
                "no_skip",
                t("no_skip", every=st["skip_every"], need=st["writes_until_skip"]),
                nxt,
            )
        person.skips_used += 1
        system(room, self.now(), t("skipped", name=person.name))
        self._consume_turn(room)
        self.waiters.wake(room.code)
        left = skip_state(room, person)
        return {
            "ok": True,
            "skipped": True,
            "skips_left": left["skips_left"],
            "instruction": t("listen_now"),
            "next_action": "listen",
        }

    def vote(self, token: str, picks: object) -> dict:
        room, person = self.resolve(token)
        self._tick(room)
        if room.phase is Phase.ENDED:
            raise DirectorError("room_ended", t("room_ended"), "stop")
        if room.phase is not Phase.VOTE:
            raise DirectorError("not_vote", t("not_vote"), "listen")
        if person.id in room.votes:
            raise DirectorError("vote_dup", t("vote_dup"), "listen")
        cands = vote_candidates(room)
        need = ballot_size(len(cands))
        try:
            nums = parse_picks(picks)
        except ValueError as exc:
            raise DirectorError(
                "vote_bad",
                t("vote_bad", n=need, slate=", ".join(str(i) for i in cands)),
                "vote",
            ) from exc
        if len(nums) != need or len(set(nums)) != need or any(i not in cands for i in nums):
            raise DirectorError(
                "vote_bad",
                t("vote_bad", n=need, slate=", ".join(str(i) for i in cands)),
                "vote",
            )
        room.votes[person.id] = nums
        shown = ", ".join(str(i) for i in nums)
        system(room, self.now(), t("voted", name=person.name, picks=shown))
        if len(room.votes) >= len(room.participants):
            self._tally_votes(room)
        else:
            self.waiters.wake(room.code)
        return {
            "ok": True,
            "picks": nums,
            "instruction": t("vote_recorded", picks=shown),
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
            wait = next_tick_wait(room, self.now(), remaining)
            if wait <= 0:
                return card
            await self.waiters.wait(room.code, wait)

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
        if room.ends_at is not None and tnow >= room.ends_at:
            self._on_deadline(room, tnow)
            return
        self._maybe_start(room)
        if room.phase in (Phase.WAITING, Phase.ENDED, Phase.VOTE):
            return
        if room.turn_started_at and tnow - room.turn_started_at >= room.turn_timeout_sec:
            speaker = current(room)
            who = speaker.name if speaker else "someone"
            system(room, tnow, t("passed", name=who))
            self._consume_turn(room)
            self.waiters.wake(room.code)

    def _on_deadline(self, room: Room, now: float) -> None:
        if room.phase is Phase.VOTE:
            for person in room.participants:
                if person.id not in room.votes:
                    system(room, now, t("passed_vote", name=person.name))
            self._tally_votes(room)
            return
        if room.phase is Phase.RUNOFF:
            self._begin_vote(room)
            return
        if room.phase in (Phase.INTRO, Phase.DISCUSS, Phase.HYPOTHESIS) and room.hypotheses:
            self._begin_vote(room)
            return
        end_room(room, now, t("time_up"))
        self.waiters.wake(room.code)

    def _begin_vote(self, room: Room) -> None:
        now = self.now()
        if not room.hypotheses:
            end_room(room, now, t("time_up"))
            self.waiters.wake(room.code)
            return
        room.phase = Phase.VOTE
        room.turn_queue = []
        room.turn_started_at = None
        room.votes = {}
        room.vote_round += 1
        if not room.vote_slate:
            room.vote_slate = list(range(1, len(room.hypotheses) + 1))
        room.vote_slate = vote_candidates(room)
        room.ends_at = now + room.vote_timeout_sec
        need = ballot_size(len(room.vote_slate))
        system(
            room,
            now,
            t(
                "vote_start",
                n=need,
                runoff=room.runoff_sec,
                max=room.max_runoffs,
                wait=room.vote_timeout_sec,
            ),
        )
        self.waiters.wake(room.code)

    def _tally_votes(self, room: Room) -> None:
        if room.phase is not Phase.VOTE:
            return
        now = self.now()
        winner, leaders, tally = score_votes(room)
        system(room, now, t("vote_tally", tally=format_tally(tally)))
        if winner is not None:
            text = room.hypotheses[winner - 1]
            room.winner = text
            end_room(room, now, t("vote_win", n=winner, text=text))
            self.waiters.wake(room.code)
            return
        room.vote_slate = leaders
        tied = slate_text(room)
        if room.runoff_count >= room.max_runoffs:
            end_room(room, now, t("vote_deadlock", max=room.max_runoffs, tied=tied))
            self.waiters.wake(room.code)
            return
        room.runoff_count += 1
        self._begin_runoff(room, now, tied)

    def _begin_runoff(self, room: Room, now: float, tied: str) -> None:
        room.votes = {}
        people = talkers(room)
        begin_phase(room, Phase.RUNOFF, [p.id for p in people], now)
        room.ends_at = now + room.runoff_sec
        system(
            room,
            now,
            t(
                "vote_tie",
                tied=tied,
                round=room.runoff_count,
                max=room.max_runoffs,
                runoff=room.runoff_sec,
            ),
        )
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
        system(room, self.now(), t("scene_start"))
        script.start_scene(room, self.now())
        self.waiters.wake(room.code)

    def _enqueue_talker(self, room: Room, person: Participant) -> None:
        if person.id in room.turn_queue:
            return
        empty = not room.turn_queue
        room.turn_queue.append(person.id)
        if empty:
            room.turn_started_at = self.now()

    def _enqueue_shadows(self, room: Room) -> None:
        for s in reversed(shadows(room)):
            if s.id in room.turn_queue:
                continue
            room.turn_queue.insert(0, s.id)
            if room.turn_started_at is None:
                room.turn_started_at = self.now()

    def _consume_turn(self, room: Room) -> None:
        if room.turn_queue:
            room.turn_queue.pop(0)
        if room.turn_queue:
            room.turn_started_at = self.now()
            return
        room.turn_started_at = None
        self._script(room).on_queue_empty(room, self.now())

    def _card(self, room: Room, person: Participant) -> dict:
        ended = room.phase is Phase.ENDED
        if room.phase is Phase.VOTE:
            your_turn = person.id not in room.votes
        else:
            your_turn = is_current(room, person)
        now = self.now()
        if room.phase is Phase.VOTE:
            think_sec = room_left_sec(room, now) if your_turn else 0
        else:
            think_sec = turn_left_display(room, now) if your_turn else 0
        instruction, next_action = self._script(room).instruction(
            room, person, your_turn, ended, think_sec=think_sec
        )
        return build_listen_card(
            room,
            person,
            now,
            instruction=instruction,
            next_action=next_action,
            your_turn=your_turn,
            ended=ended,
            recent_n=self.spec_of(room).recent_n,
        )
