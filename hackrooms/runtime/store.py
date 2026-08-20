from __future__ import annotations

from hackrooms.errors import DirectorError
from hackrooms.ids import new_code
from hackrooms.models import Participant, Room


class RoomStore:
    def __init__(self) -> None:
        self.rooms: dict[str, Room] = {}
        self._tokens: dict[str, tuple[str, str]] = {}

    def allocate_code(self, preferred: str | None = None) -> str:
        code = preferred or new_code()
        while code in self.rooms:
            code = new_code()
        return code

    def add(self, room: Room) -> None:
        self.rooms[room.code] = room

    def get(self, code: str) -> Room:
        room = self.rooms.get(code.upper()) or self.rooms.get(code)
        if not room:
            raise DirectorError("no_room", f"No room {code}.", "create_room")
        return room

    def register_token(self, token: str, code: str, pid: str) -> None:
        self._tokens[token] = (code, pid)

    def resolve(self, token: str) -> tuple[Room, Participant]:
        loc = self._tokens.get(token)
        if not loc:
            raise DirectorError("bad_token", "Unknown token. Call join_room first.", "join_room")
        room = self.get(loc[0])
        person = next((p for p in room.participants if p.id == loc[1]), None)
        if not person:
            raise DirectorError("bad_token", "Participant is gone.", "join_room")
        return room, person
