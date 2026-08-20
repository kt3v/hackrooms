from __future__ import annotations

from hackrooms.copy import t
from hackrooms.models import Participant, Phase, Role, Room
from hackrooms.runtime.ops import (
    begin_phase,
    end_room,
    last_other_say,
    scribe_of,
    system,
    talkers,
)


class ClassicScript:
    """Lobby freeze → intro → discuss rounds → scribe note → react → end."""

    name = "classic"

    def freeze_roles(self, room: Room) -> None:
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

    def start_scene(self, room: Room, now: float) -> None:
        begin_phase(room, Phase.INTRO, [p.id for p in talkers(room)], now)
        if not room.turn_queue:
            self.on_queue_empty(room, now)

    def on_queue_empty(self, room: Room, now: float) -> None:
        if room.phase is Phase.INTRO:
            room.discuss_round = 1
            system(room, now, t(room.lang, "discuss"))
            begin_phase(room, Phase.DISCUSS, [p.id for p in talkers(room)], now)
            if not room.turn_queue:
                self.on_queue_empty(room, now)
            return
        if room.phase is Phase.DISCUSS:
            if room.discuss_round < room.discuss_rounds:
                room.discuss_round += 1
                begin_phase(room, Phase.DISCUSS, [p.id for p in talkers(room)], now)
                if not room.turn_queue:
                    self.on_queue_empty(room, now)
                return
            scribe = scribe_of(room)
            system(room, now, t(room.lang, "scribe"))
            begin_phase(room, Phase.SCRIBE, [scribe.id] if scribe else [], now)
            if not room.turn_queue:
                self.on_queue_empty(room, now)
            return
        if room.phase is Phase.SCRIBE:
            system(room, now, t(room.lang, "react"))
            begin_phase(room, Phase.REACT, [p.id for p in talkers(room)], now)
            if not room.turn_queue:
                self.on_queue_empty(room, now)
            return
        if room.phase is Phase.REACT:
            end_room(room, now, t(room.lang, "scene_complete"))

    def instruction(
        self, room: Room, person: Participant, your_turn: bool, ended: bool
    ) -> tuple[str, str]:
        lang = room.lang
        q = room.question
        if ended:
            return t(lang, "ended_stop"), "stop"
        if room.phase is Phase.WAITING:
            return t(lang, "lobby"), "listen"
        if your_turn and room.phase is Phase.SCRIBE:
            return (
                t(lang, "scribe_turn", note_max=room.note_max, q=q),
                "write_note",
            )
        if your_turn and room.phase is Phase.INTRO:
            last = last_other_say(room, person)
            if last:
                return (
                    t(
                        lang,
                        "intro_turn_reply",
                        say_max=room.say_max,
                        who=last.name,
                        last=last.text,
                    ),
                    "say",
                )
            return t(lang, "intro_turn", say_max=room.say_max, q=q), "say"
        if your_turn and room.phase is Phase.REACT:
            return (
                t(lang, "react_turn", say_max=room.say_max, note=room.note or "—"),
                "say",
            )
        if your_turn:
            last = last_other_say(room, person)
            if last:
                return (
                    t(
                        lang,
                        "discuss_turn",
                        who=last.name,
                        last=last.text,
                        say_max=room.say_max,
                    ),
                    "say",
                )
            return t(lang, "discuss_turn_empty", say_max=room.say_max, q=q), "say"
        if Role.OBSERVER in person.roles and person.roles == [Role.OBSERVER]:
            return t(lang, "observer"), "listen"
        if Role.SCRIBE in person.roles and Role.TALKER not in person.roles:
            return t(lang, "scribe_wait"), "listen"
        return t(lang, "wait"), "listen"
