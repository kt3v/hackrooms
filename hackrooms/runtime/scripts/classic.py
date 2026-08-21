from __future__ import annotations

from hackrooms.copy import t
from hackrooms.models import Participant, Phase, Role, Room
from hackrooms.runtime.ops import (
    begin_phase,
    last_other_say,
    notebook_text,
    should_scribe,
    skip_hint,
    system,
    talkers,
)
from hackrooms.runtime.vote import ballot_size, slate_text, vote_candidates


class ClassicScript:
    """Lobby freeze → intro → discuss until the clock. Scribe and shadow are behaviors."""

    name = "classic"

    def available_roles(self, room: Room) -> list[str]:
        talkers_in = sum(1 for p in room.participants if _claimed_role(p) is Role.TALKER)
        if talkers_in >= 2:
            return ["talker", "shadow"]
        return ["talker"]

    def preferred_role(self, room: Room) -> str:
        if "shadow" in self.available_roles(room):
            return "shadow"
        return "talker"

    def freeze_roles(self, room: Room) -> None:
        for p in room.participants:
            if p.want_role is Role.SHADOW:
                p.roles = [Role.SHADOW]
            else:
                p.roles = [Role.TALKER]
        people = talkers(room)
        if people:
            if Role.SCRIBE not in people[0].roles:
                people[0].roles.append(Role.SCRIBE)
        has_shadow = any(Role.SHADOW in p.roles for p in room.participants)
        if len(room.participants) >= 3 and not has_shadow:
            for p in reversed(room.participants):
                if p.want_role is Role.TALKER:
                    continue
                if Role.SCRIBE in p.roles:
                    continue
                p.roles = [Role.SHADOW]
                break

    def start_scene(self, room: Room, now: float) -> None:
        begin_phase(room, Phase.INTRO, [p.id for p in talkers(room)], now)
        if not room.turn_queue:
            self.on_queue_empty(room, now)

    def on_queue_empty(self, room: Room, now: float) -> None:
        people = talkers(room)
        if not people:
            return
        if room.phase is Phase.VOTE:
            return
        if room.phase is Phase.INTRO:
            room.discuss_round = 1
            system(room, now, t("discuss"))
            begin_phase(room, Phase.DISCUSS, [p.id for p in people], now)
            if not room.turn_queue:
                self.on_queue_empty(room, now)
            return
        begin_phase(room, room.phase, [p.id for p in people], now)

    def instruction(
        self,
        room: Room,
        person: Participant,
        your_turn: bool,
        ended: bool,
        think_sec: int = 0,
    ) -> tuple[str, str]:
        q = room.question
        notes = notebook_text(room)
        think = think_sec
        hint = skip_hint(room, person)
        last = last_other_say(room, person)
        who = last.name if last else "—"
        last_text = last.text if last else "—"
        if ended:
            return t("ended_stop"), "stop"
        if room.phase is Phase.WAITING:
            return t("lobby"), "listen"
        if room.phase is Phase.VOTE:
            if your_turn:
                cands = vote_candidates(room)
                n = ballot_size(len(cands))
                return (
                    t("vote_turn", think=think, n=n, slate=slate_text(room)),
                    "vote",
                )
            return t("vote_wait"), "listen"
        if room.phase is Phase.RUNOFF:
            if your_turn:
                return (
                    t(
                        "runoff_turn",
                        think=think,
                        slate=slate_text(room),
                        skip_hint=hint,
                        who=who,
                        last=last_text,
                    ),
                    "say",
                )
            if Role.SHADOW in person.roles:
                return t("runoff_shadow", runoff=room.runoff_sec), "listen"
            return t("wait"), "listen"
        if your_turn and should_scribe(room, person):
            return (
                t("scribe_turn", think=think, q=q, notes=notes, skip_hint=hint),
                "write_note",
            )
        if your_turn and Role.SHADOW in person.roles:
            return (
                t(
                    "shadow_turn",
                    think=think,
                    who=who,
                    last=last_text,
                    notes=notes,
                    skip_hint=hint,
                ),
                "say",
            )
        if your_turn and room.phase is Phase.INTRO:
            if last:
                return (
                    t(
                        "intro_turn_reply",
                        think=think,
                        who=who,
                        last=last_text,
                        skip_hint=hint,
                    ),
                    "say",
                )
            return t("intro_turn", think=think, q=q, skip_hint=hint), "say"
        if your_turn:
            if last:
                return (
                    t(
                        "discuss_turn",
                        think=think,
                        who=who,
                        last=last_text,
                        notes=notes,
                        skip_hint=hint,
                    ),
                    "say",
                )
            return (
                t("discuss_turn_empty", think=think, q=q, notes=notes, skip_hint=hint),
                "say",
            )
        if Role.SHADOW in person.roles:
            return t("shadow"), "listen"
        return t("wait"), "listen"


def _claimed_role(person: Participant) -> Role:
    if Role.SHADOW in person.roles or person.want_role is Role.SHADOW:
        return Role.SHADOW
    return Role.TALKER
