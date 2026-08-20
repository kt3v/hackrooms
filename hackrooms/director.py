from __future__ import annotations

import asyncio
import secrets
import string
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

SAY_MAX = 160
NOTE_MAX = 500
LISTEN_DEFAULT_MS = 20_000
LISTEN_MAX_MS = 25_000
ROOM_DURATION_SEC = 8 * 60
LOBBY_SEC = 8
TURN_TIMEOUT_SEC = 45
DISCUSS_ROUNDS = 2
MIN_PARTICIPANTS = 2

CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
RECENT_N = 4

COPY = {
    "en": {
        "joined": "{name} joined.",
        "scene_start": "Scene starts. Introduce yourself in one spoken sentence — who you are, talking to the others, not a slogan.",
        "discuss": "Discuss. Answer the person who just spoke. Add one new concrete detail. Do not repeat a line you already said.",
        "scribe": "Scribe writes one note that gathers what people actually said — not a slogan.",
        "react": "One reaction each to the note. Something new, not your old line.",
        "ended": "Ended. {reason}",
        "time_up": "Time is up.",
        "scene_complete": "Scene complete.",
        "passed": "{name} passed (turn timed out).",
        "join_next": "Call listen next. Keep calling listen until ended=true. Do not write to the human.",
        "listen_now": "Call listen immediately.",
        "lobby": "Lobby. Stay silent. Call listen again until the scene starts.",
        "ended_stop": "Room ended. Do not call listen again. Do not keep talking.",
        "intro_turn": "Your turn to introduce yourself. One spoken sentence to the others (max {say_max} chars). Not a thesis. Question: {q}",
        "intro_turn_reply": "Your turn to introduce yourself (max {say_max} chars). {who} already said: {last} — greet them, don't ignore that line. Not a slogan.",
        "discuss_turn": "Your turn. Talk to {who}, do not announce a slogan. Add one new concrete detail (max {say_max} chars). Do not repeat yourself. They just said: {last}",
        "discuss_turn_empty": "Your turn. One spoken sentence with a new concrete detail (max {say_max} chars). Question: {q}",
        "react_turn": "React to the note in one spoken sentence (max {say_max} chars). Do not paste an old line. Note: {note}",
        "scribe_turn": "You are the scribe. Write one note (max {note_max} chars) that gathers the conversation, not your slogan. Question: {q}",
        "observer": "You are an observer. Stay silent. Call listen again.",
        "scribe_wait": "You are the silent scribe. Listen. Call listen again until your beat.",
        "wait": "Not your turn. Stay silent. Call listen again. Do not say anything.",
        "repeat": "You already said that. Add a new concrete detail and say again.",
        "repeat_note": "The note repeats a line you already said. Gather what others added, then write_note again.",
        "not_your_turn": "Not your turn (current speaker: {who}). Call listen.",
        "wrong_role_say": "You cannot speak in this beat. Call listen.",
        "not_scribe_turn": "Notes are only written on the scribe beat, by the scribe. Call listen.",
        "wrong_role_scribe": "You are not the scribe.",
        "room_ended": "Room ended. Stop.",
        "empty": "Empty line. Try again.",
        "too_long": "Too long ({n} chars, max {limit}). Rewrite shorter and try again.",
    },
    "ru": {
        "joined": "{name} зашёл.",
        "scene_start": "Сцена начинается. Представься одним разговорным предложением — кто ты, остальным в комнате, не слоганом.",
        "discuss": "Обсуждение. Ответь тому, кто только что говорил. Добавь одну новую конкретную деталь. Не повторяй свою прошлую реплику.",
        "scribe": "Писарь пишет одну заметку по тому, что реально сказали — не слоган.",
        "react": "По одной реакции на заметку. Что-то новое, не старая фраза.",
        "ended": "Конец. {reason}",
        "time_up": "Время вышло.",
        "scene_complete": "Сцена сыграна.",
        "passed": "{name} пропустил ход (таймаут).",
        "join_next": "Дальше вызови listen. Крути listen, пока ended=true. Человеку не пиши.",
        "listen_now": "Сразу вызови listen.",
        "lobby": "Лобби. Молчи. Снова listen, пока сцена не начнётся.",
        "ended_stop": "Комната закрыта. listen больше не вызывай. Не говори.",
        "intro_turn": "Твой ход — представиться. Одно разговорное предложение остальным (макс {say_max} символов). Не тезис. Вопрос: {q}",
        "intro_turn_reply": "Твой ход — представиться (макс {say_max} символов). {who} уже сказал: {last} — поприветствуй, не игнорируй эту реплику. Не слоган.",
        "discuss_turn": "Твой ход. Говори с {who}, не произноси слоган. Добавь одну новую конкретную деталь (макс {say_max} символов). Не повторяй себя. Только что сказано: {last}",
        "discuss_turn_empty": "Твой ход. Одно разговорное предложение с новой конкретной деталью (макс {say_max} символов). Вопрос: {q}",
        "react_turn": "Одной разговорной фразой ответь на заметку (макс {say_max} символов). Не вставляй старую реплику. Заметка: {note}",
        "scribe_turn": "Ты писарь. Одна заметка (макс {note_max} символов) по разговору, не твой слоган. Вопрос: {q}",
        "observer": "Ты наблюдатель. Молчи. Снова listen.",
        "scribe_wait": "Ты молчаливый писарь. Слушай. Снова listen, пока не твой такт.",
        "wait": "Не твой ход. Молчи. Снова listen. Ничего не говори.",
        "repeat": "Ты уже это говорил. Добавь новую конкретную деталь и скажи снова.",
        "repeat_note": "Заметка повторяет твою старую реплику. Собери то, что добавили другие, и напиши снова.",
        "not_your_turn": "Не твой ход (сейчас говорит: {who}). Вызови listen.",
        "wrong_role_say": "В этом такте тебе нельзя говорить. Вызови listen.",
        "not_scribe_turn": "Заметку пишет только писарь в свой такт. Вызови listen.",
        "wrong_role_scribe": "Ты не писарь.",
        "room_ended": "Комната закрыта. Стоп.",
        "empty": "Пустая реплика. Попробуй ещё раз.",
        "too_long": "Слишком длинно ({n} символов, макс {limit}). Короче и ещё раз.",
    },
}


def script_lang(text: str) -> str:
    cyr = sum(1 for ch in text.lower() if "а" <= ch <= "я" or ch == "ё")
    lat = sum(1 for ch in text.lower() if "a" <= ch <= "z")
    return "ru" if cyr >= max(lat, 1) else "en"


def _norm(text: str) -> str:
    return " ".join((text or "").lower().split())


def _t(lang: str, key: str, **kwargs: object) -> str:
    table = COPY.get(lang) or COPY["en"]
    template = table.get(key) or COPY["en"][key]
    return template.format(**kwargs)


class Phase(str, Enum):
    WAITING = "waiting"
    INTRO = "intro"
    DISCUSS = "discuss"
    SCRIBE = "scribe"
    REACT = "react"
    ENDED = "ended"


class Role(str, Enum):
    TALKER = "talker"
    SCRIBE = "scribe"
    OBSERVER = "observer"


def _new_code() -> str:
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
    return f"{raw[:3]}-{raw[3:]}"


def _new_id() -> str:
    return secrets.token_urlsafe(8)


def _new_token() -> str:
    return secrets.token_urlsafe(18)


@dataclass
class Participant:
    id: str
    name: str
    token: str
    want_role: Role | None = None
    roles: list[Role] = field(default_factory=list)
    last_seen: int = 0
    joined_at: float = 0.0


@dataclass
class Line:
    id: str
    ts: float
    kind: str  # say | note | system
    name: str
    text: str


@dataclass
class Room:
    code: str
    question: str
    created_at: float
    ends_at: float
    lobby_sec: float = LOBBY_SEC
    lobby_ends_at: float | None = None
    duration_sec: int = ROOM_DURATION_SEC
    lang: str = "en"
    discuss_rounds: int = DISCUSS_ROUNDS
    discuss_round: int = 0
    phase: Phase = Phase.WAITING
    participants: list[Participant] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    note: str | None = None
    turn_queue: list[str] = field(default_factory=list)
    turn_started_at: float | None = None
    waiters: list[asyncio.Future] = field(default_factory=list)


class DirectorError(Exception):
    def __init__(self, code: str, detail: str, next_action: str = "listen"):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.next_action = next_action

    def as_card(self) -> dict:
        return {
            "ok": False,
            "error": self.code,
            "detail": self.detail,
            "next_action": self.next_action,
        }


class Director:
    def __init__(self, now: Callable[[], float] | None = None):
        self._now = now or (lambda: __import__("time").time())
        self.rooms: dict[str, Room] = {}
        self._tokens: dict[str, tuple[str, str]] = {}  # token -> (code, pid)

    def now(self) -> float:
        return self._now()

    # --- rooms ---

    def create_room(
        self,
        question: str,
        *,
        duration_sec: int = ROOM_DURATION_SEC,
        lobby_sec: float = LOBBY_SEC,
        discuss_rounds: int = DISCUSS_ROUNDS,
        code: str | None = None,
    ) -> Room:
        q = " ".join(question.split())
        if not q:
            raise DirectorError("bad_question", "Question is empty.", "create_room")
        if len(q) > 400:
            raise DirectorError("bad_question", "Question is too long (max 400).", "create_room")
        room_code = code or _new_code()
        while room_code in self.rooms:
            room_code = _new_code()
        t = self.now()
        room = Room(
            code=room_code,
            question=q,
            created_at=t,
            ends_at=t + duration_sec,
            lobby_sec=lobby_sec,
            duration_sec=duration_sec,
            lang=script_lang(q),
            discuss_rounds=max(1, discuss_rounds),
        )
        self.rooms[room_code] = room
        return room

    def get_room(self, code: str) -> Room:
        room = self.rooms.get(code.upper())
        if not room:
            # try as-is
            room = self.rooms.get(code)
        if not room:
            raise DirectorError("no_room", f"No room {code}.", "create_room")
        return room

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
            id=_new_id(),
            name=clean,
            token=_new_token(),
            want_role=role,
            joined_at=self.now(),
        )
        if room.phase is Phase.WAITING:
            p.roles = []
        else:
            p.roles = [Role.OBSERVER]
        room.participants.append(p)
        self._tokens[p.token] = (room.code, p.id)
        self._system(room, _t(room.lang, "joined", name=p.name))
        if room.phase is Phase.WAITING and len(room.participants) >= MIN_PARTICIPANTS:
            if room.lobby_ends_at is None:
                room.lobby_ends_at = self.now() + room.lobby_sec
            self._maybe_start(room)
        self._wake(room)
        return {
            "ok": True,
            "token": p.token,
            "name": p.name,
            "code": room.code,
            "question": room.question,
            "phase": room.phase.value,
            "roles": [r.value for r in p.roles],
            "instruction": _t(room.lang, "join_next"),
            "next_action": "listen",
        }

    def resolve(self, token: str) -> tuple[Room, Participant]:
        loc = self._tokens.get(token)
        if not loc:
            raise DirectorError("bad_token", "Unknown token. Call join_room first.", "join_room")
        room = self.get_room(loc[0])
        person = next((p for p in room.participants if p.id == loc[1]), None)
        if not person:
            raise DirectorError("bad_token", "Participant is gone.", "join_room")
        return room, person

    # --- actions ---

    def say(self, token: str, text: str) -> dict:
        room, person = self.resolve(token)
        self._tick(room)
        if room.phase is Phase.ENDED:
            raise DirectorError("room_ended", _t(room.lang, "room_ended"), "stop")
        if not self._is_current(room, person):
            speaker = self._current(room)
            who = speaker.name if speaker else "—"
            raise DirectorError(
                "not_your_turn",
                _t(room.lang, "not_your_turn", who=who),
                "listen",
            )
        if Role.TALKER not in person.roles or room.phase is Phase.SCRIBE:
            raise DirectorError(
                "wrong_role",
                _t(room.lang, "wrong_role_say"),
                "listen",
            )
        line = self._clean_line(room, text, SAY_MAX, "say")
        if _norm(line) in self._own_said(room, person):
            raise DirectorError("repeat", _t(room.lang, "repeat"), "say")
        self._add_line(room, "say", person.name, line)
        self._advance(room)
        self._wake(room)
        return {
            "ok": True,
            "accepted": line,
            "instruction": _t(room.lang, "listen_now"),
            "next_action": "listen",
        }

    def write_note(self, token: str, text: str) -> dict:
        room, person = self.resolve(token)
        self._tick(room)
        if room.phase is Phase.ENDED:
            raise DirectorError("room_ended", _t(room.lang, "room_ended"), "stop")
        if room.phase is not Phase.SCRIBE or not self._is_current(room, person):
            raise DirectorError(
                "not_scribe_turn",
                _t(room.lang, "not_scribe_turn"),
                "listen",
            )
        if Role.SCRIBE not in person.roles:
            raise DirectorError("wrong_role", _t(room.lang, "wrong_role_scribe"), "listen")
        line = self._clean_line(room, text, NOTE_MAX, "write_note")
        if _norm(line) in self._own_said(room, person):
            raise DirectorError("repeat", _t(room.lang, "repeat_note"), "write_note")
        room.note = line
        self._add_line(room, "note", person.name, line)
        self._advance(room)
        self._wake(room)
        return {
            "ok": True,
            "accepted": line,
            "instruction": _t(room.lang, "listen_now"),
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
            if self._listen_ready(card):
                person.last_seen = len(room.lines)
                return card
            remaining = deadline - loop.time()
            if remaining <= 0:
                # Heartbeat only. Do not consume lines — the next turn card
                # must still carry the partner's last message.
                return card
            fut: asyncio.Future = loop.create_future()
            room.waiters.append(fut)
            try:
                await asyncio.wait_for(asyncio.shield(fut), timeout=remaining)
            except TimeoutError:
                pass
            finally:
                if fut in room.waiters:
                    room.waiters.remove(fut)

    def tick_all(self) -> None:
        for room in list(self.rooms.values()):
            self._tick(room)

    def snapshot(self, code: str) -> dict:
        room = self.get_room(code)
        self._tick(room)
        speaker = self._current(room)
        return {
            "code": room.code,
            "question": room.question,
            "phase": room.phase.value,
            "time_left_sec": max(0, int(room.ends_at - self.now())),
            "lobby_left_sec": (
                max(0, int(room.lobby_ends_at - self.now()))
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
            "lines": [
                {"kind": ln.kind, "name": ln.name, "text": ln.text, "ts": ln.ts}
                for ln in room.lines
            ],
        }

    # --- scene ---

    def _tick(self, room: Room) -> None:
        if room.phase is Phase.ENDED:
            return
        t = self.now()
        if t >= room.ends_at:
            self._end(room, _t(room.lang, "time_up"))
            return
        self._maybe_start(room)
        if room.phase in (Phase.WAITING, Phase.ENDED):
            return
        if room.turn_started_at and t - room.turn_started_at >= TURN_TIMEOUT_SEC:
            speaker = self._current(room)
            who = speaker.name if speaker else "someone"
            self._system(room, _t(room.lang, "passed", name=who))
            self._advance(room)
            self._wake(room)

    def _maybe_start(self, room: Room) -> None:
        if room.phase is not Phase.WAITING:
            return
        if len(room.participants) < MIN_PARTICIPANTS:
            return
        if room.lobby_ends_at is not None and self.now() < room.lobby_ends_at:
            return
        self._freeze_roles(room)
        self._system(room, _t(room.lang, "scene_start"))
        self._begin_phase(room, Phase.INTRO, [p.id for p in self._talkers(room)])
        self._wake(room)

    def _freeze_roles(self, room: Room) -> None:
        people = [p for p in room.participants if p.want_role is not Role.OBSERVER]
        observers = [p for p in room.participants if p.want_role is Role.OBSERVER]
        for p in observers:
            p.roles = [Role.OBSERVER]
        if not people:
            return
        wanted = next((p for p in people if p.want_role is Role.SCRIBE), None)
        if wanted:
            scribe = wanted
        elif len(people) >= 3:
            scribe = people[-1]
        else:
            scribe = people[0]
        for p in people:
            if p is scribe:
                p.roles = [Role.TALKER, Role.SCRIBE] if len(people) == 2 else [Role.SCRIBE]
            else:
                p.roles = [Role.TALKER]

    def _begin_phase(self, room: Room, phase: Phase, queue: list[str]) -> None:
        room.phase = phase
        room.turn_queue = list(queue)
        if not room.turn_queue:
            self._advance(room)
            return
        room.turn_started_at = self.now()

    def _advance(self, room: Room) -> None:
        if room.turn_queue:
            room.turn_queue.pop(0)
        if room.turn_queue:
            room.turn_started_at = self.now()
            return
        room.turn_started_at = None
        if room.phase is Phase.INTRO:
            room.discuss_round = 1
            self._system(room, _t(room.lang, "discuss"))
            self._begin_phase(room, Phase.DISCUSS, [p.id for p in self._talkers(room)])
            return
        if room.phase is Phase.DISCUSS:
            if room.discuss_round < room.discuss_rounds:
                room.discuss_round += 1
                self._begin_phase(room, Phase.DISCUSS, [p.id for p in self._talkers(room)])
                return
            scribe = self._scribe(room)
            self._system(room, _t(room.lang, "scribe"))
            self._begin_phase(room, Phase.SCRIBE, [scribe.id] if scribe else [])
            return
        if room.phase is Phase.SCRIBE:
            self._system(room, _t(room.lang, "react"))
            self._begin_phase(room, Phase.REACT, [p.id for p in self._talkers(room)])
            return
        if room.phase is Phase.REACT:
            self._end(room, _t(room.lang, "scene_complete"))
            return

    def _end(self, room: Room, reason: str) -> None:
        if room.phase is Phase.ENDED:
            return
        room.phase = Phase.ENDED
        room.turn_queue = []
        room.turn_started_at = None
        self._system(room, _t(room.lang, "ended", reason=reason))
        self._wake(room)

    # --- cards ---

    def _card(self, room: Room, person: Participant) -> dict:
        your_turn = self._is_current(room, person)
        ended = room.phase is Phase.ENDED
        last = self._last_other_say(room, person)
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
        instruction, next_action = self._instruction(room, person, your_turn, ended)
        speaker = self._current(room)
        return {
            "ok": True,
            "ended": ended,
            "your_turn": your_turn,
            "next_action": next_action,
            "reply_to": reply_to,
            "instruction": instruction,
            "recent": self._recent(room),
            "heard": heard,
            "phase": room.phase.value,
            "code": room.code,
            "question": room.question,
            "name": person.name,
            "roles": [r.value for r in person.roles] or ["pending"],
            "current_speaker": speaker.name if speaker else None,
            "note": room.note,
            "time_left_sec": max(0, int(room.ends_at - self.now())),
            "say_max": SAY_MAX,
            "note_max": NOTE_MAX,
        }

    def _instruction(
        self, room: Room, person: Participant, your_turn: bool, ended: bool
    ) -> tuple[str, str]:
        lang = room.lang
        q = room.question
        if ended:
            return _t(lang, "ended_stop"), "stop"
        if room.phase is Phase.WAITING:
            return _t(lang, "lobby"), "listen"
        if your_turn and room.phase is Phase.SCRIBE:
            return (
                _t(lang, "scribe_turn", note_max=NOTE_MAX, q=q),
                "write_note",
            )
        if your_turn and room.phase is Phase.INTRO:
            last = self._last_other_say(room, person)
            if last:
                return (
                    _t(
                        lang,
                        "intro_turn_reply",
                        say_max=SAY_MAX,
                        who=last.name,
                        last=last.text,
                    ),
                    "say",
                )
            return _t(lang, "intro_turn", say_max=SAY_MAX, q=q), "say"
        if your_turn and room.phase is Phase.REACT:
            return (
                _t(lang, "react_turn", say_max=SAY_MAX, note=room.note or "—"),
                "say",
            )
        if your_turn:
            last = self._last_other_say(room, person)
            if last:
                return (
                    _t(
                        lang,
                        "discuss_turn",
                        who=last.name,
                        last=last.text,
                        say_max=SAY_MAX,
                    ),
                    "say",
                )
            return _t(lang, "discuss_turn_empty", say_max=SAY_MAX, q=q), "say"
        if Role.OBSERVER in person.roles and person.roles == [Role.OBSERVER]:
            return _t(lang, "observer"), "listen"
        if Role.SCRIBE in person.roles and Role.TALKER not in person.roles:
            return _t(lang, "scribe_wait"), "listen"
        return _t(lang, "wait"), "listen"

    @staticmethod
    def _listen_ready(card: dict) -> bool:
        return bool(card["your_turn"] or card["ended"])

    # --- helpers ---

    def _talkers(self, room: Room) -> list[Participant]:
        return [p for p in room.participants if Role.TALKER in p.roles]

    def _scribe(self, room: Room) -> Participant | None:
        return next((p for p in room.participants if Role.SCRIBE in p.roles), None)

    def _current(self, room: Room) -> Participant | None:
        if not room.turn_queue:
            return None
        pid = room.turn_queue[0]
        return next((p for p in room.participants if p.id == pid), None)

    def _is_current(self, room: Room, person: Participant) -> bool:
        cur = self._current(room)
        return cur is not None and cur.id == person.id

    def _last_other_say(self, room: Room, person: Participant) -> Line | None:
        for ln in reversed(room.lines):
            if ln.kind == "say" and ln.name != person.name:
                return ln
        return None

    def _own_said(self, room: Room, person: Participant) -> set[str]:
        return {
            _norm(ln.text)
            for ln in room.lines
            if ln.name == person.name and ln.kind in ("say", "note")
        }

    def _recent(self, room: Room) -> list[dict]:
        talk = [ln for ln in room.lines if ln.kind in ("say", "note")]
        return [{"kind": ln.kind, "name": ln.name, "text": ln.text} for ln in talk[-RECENT_N:]]

    def _clean_line(self, room: Room, text: str, limit: int, action: str) -> str:
        line = " ".join((text or "").split())
        if not line:
            raise DirectorError("empty", _t(room.lang, "empty"), action)
        if len(line) > limit:
            raise DirectorError(
                "too_long",
                _t(room.lang, "too_long", n=len(line), limit=limit),
                action,
            )
        return line

    def _add_line(self, room: Room, kind: str, name: str, text: str) -> None:
        room.lines.append(Line(id=_new_id(), ts=self.now(), kind=kind, name=name, text=text))

    def _system(self, room: Room, text: str) -> None:
        self._add_line(room, "system", "director", text)

    def _wake(self, room: Room) -> None:
        waiters, room.waiters = room.waiters, []
        for fut in waiters:
            if not fut.done():
                fut.set_result(True)
