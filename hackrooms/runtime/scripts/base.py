from __future__ import annotations

from typing import Protocol

from hackrooms.models import Participant, Room


class SceneScript(Protocol):
    """Who speaks, which beat is next, what the listen card tells the actor."""

    name: str

    def freeze_roles(self, room: Room) -> None: ...

    def available_roles(self, room: Room) -> list[str]: ...

    def preferred_role(self, room: Room) -> str: ...

    def start_scene(self, room: Room, now: float) -> None: ...

    def on_queue_empty(self, room: Room, now: float) -> None: ...

    def instruction(
        self,
        room: Room,
        person: Participant,
        your_turn: bool,
        ended: bool,
        think_sec: int = 0,
    ) -> tuple[str, str]: ...
