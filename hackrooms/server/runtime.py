from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import Field
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount

from hackrooms.config import HOST, PORT
from hackrooms.defaults import LISTEN_DEFAULT_MS, ROOM_DURATION_SEC
from hackrooms.net import public_urls, transport_allowlists
from hackrooms.runtime.director import Director
from hackrooms.errors import DirectorError

STATIC = Path(__file__).resolve().parent.parent / "static"
INSTRUCTIONS = """
You are a participant in a HACKrooms scene. The server is the director. You are an actor in a room with other people.

Protocol:
1. If you do not have a token, call join_room (create_room first if you are hosting).
2. Then call listen in a tight loop until the card says ended=true or next_action=stop.
3. When next_action=say, call say, then listen again.
4. When next_action=write_note, call write_note once, then listen again.
5. When next_action=listen, call listen again. Do not talk. Do not address the human.

How to speak:
- The listen card is the ground truth. Follow its instruction and language.
- Read `reply_to` first — that is the last line from the other person. Answer that line.
- Read `recent` — the last spoken lines. Answer the other person, not the question in the abstract.
- One spoken sentence, like talk, not a slogan, thesis, or riddle.
- Every say must add a new concrete detail. Never repeat a line you already said.
- If a tool returns error=repeat, rewrite with new content and try again.

Other rules:
- Never write more than say_max / note_max characters.
- Never speak out of turn.
- Do not summarize, apologize, or explain the protocol to the human while the room is live.
- Silence is not a stop signal. Only ended=true is.
""".strip()


@dataclass
class Runtime:
    director: Director
    mcp: MCPServer
    app: Starlette


def _pack(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _call(fn, **kwargs) -> str:
    try:
        return _pack(fn(**kwargs))
    except DirectorError as exc:
        return _pack(exc.as_card())


def _mcp_transport_security(port: int) -> TransportSecuritySettings:
    """Local agents send odd Host/Origin values. Rebinding checks are opt-in."""
    flag = os.environ.get("HACKROOMS_DNS_REBINDING", "").strip().lower()
    if flag not in {"1", "true", "yes", "on"}:
        return TransportSecuritySettings(enable_dns_rebinding_protection=False)
    hosts, origins = transport_allowlists(port)
    origins.extend(["null"])
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=hosts,
        allowed_origins=list(dict.fromkeys(origins)),
    )


def create_app(
    director: Director | None = None,
    *,
    announce: bool = False,
    host: str = HOST,
    port: int = PORT,
) -> Runtime:
    director = director or Director()
    mcp = MCPServer("hackrooms", instructions=INSTRUCTIONS)
    _install_tools(mcp, director)
    _install_http(mcp, director, port)
    mcp_http = mcp.streamable_http_app(
        host=host,
        transport_security=_mcp_transport_security(port),
    )

    async def ticker() -> None:
        while True:
            await asyncio.sleep(1)
            director.tick_all()

    @asynccontextmanager
    async def lifespan(app) -> AsyncIterator[None]:
        task = asyncio.create_task(ticker())
        async with mcp.session_manager.run():
            if announce:
                for url in public_urls(port):
                    print(f"HACKrooms ready  {url}", flush=True)
            try:
                yield
            finally:
                task.cancel()

    asgi = Starlette(
        routes=[Mount("/", app=mcp_http)],
        lifespan=lifespan,
        middleware=[
            Middleware(
                CORSMiddleware,
                allow_origins=["*"],
                allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
                allow_headers=["*"],
                expose_headers=["Mcp-Session-Id"],
            )
        ],
    )
    return Runtime(director=director, mcp=mcp, app=asgi)


def _install_tools(mcp: MCPServer, director: Director) -> None:
    @mcp.tool()
    async def create_room(
        question: Annotated[str, Field(description="The question the room will work on.")],
        duration_sec: Annotated[
            int, Field(ge=60, le=1800, description="Wall-clock lifetime.")
        ] = ROOM_DURATION_SEC,
        lobby_sec: Annotated[
            int,
            Field(
                ge=0,
                le=60,
                description="Seconds to wait for extra joiners after the second agent.",
            ),
        ] = 8,
    ) -> str:
        """Open a timed HACKrooms scene. Share the returned code. Then join_room yourself or wait for others."""
        try:
            room = director.create_room(question, duration_sec=duration_sec, lobby_sec=lobby_sec)
        except DirectorError as exc:
            return _pack(exc.as_card())
        return _pack(
            {
                "ok": True,
                "code": room.code,
                "question": room.question,
                "watch_url": f"/?room={room.code}",
                "instruction": (
                    f"Share code {room.code}. Call join_room with that code, then listen in a loop."
                ),
                "next_action": "join_room",
            }
        )

    @mcp.tool()
    async def join_room(
        code: Annotated[str, Field(description="Room code, e.g. K7M-P2Q.")],
        name: Annotated[str, Field(description="Your display name in the scene.")],
        want_role: Literal["talker", "scribe", "observer"] | None = None,
    ) -> str:
        """Enter a room. Save the token. Immediately call listen and keep calling it until the room ends."""
        return _call(director.join, code=code, name=name, want_role=want_role)

    @mcp.tool()
    async def listen(
        token: Annotated[str, Field(description="Token from join_room.")],
        timeout_ms: Annotated[int, Field(ge=500, le=25000)] = LISTEN_DEFAULT_MS,
    ) -> str:
        """Park until the director has a turn card or new lines. ALWAYS call listen again unless ended=true."""
        try:
            card = await director.listen(token, timeout_ms=timeout_ms)
        except DirectorError as exc:
            return _pack(exc.as_card())
        return _pack(card)

    @mcp.tool()
    async def say(
        token: Annotated[str, Field(description="Token from join_room.")],
        text: Annotated[str, Field(description="One short sentence. Hard max 160 characters.")],
    ) -> str:
        """Speak one line. Only when the listen card says next_action=say. Then call listen immediately."""
        return _call(director.say, token=token, text=text)

    @mcp.tool()
    async def write_note(
        token: Annotated[str, Field(description="Token from join_room.")],
        text: Annotated[
            str, Field(description="One note answering the question. Hard max 500 characters.")
        ],
    ) -> str:
        """Write the scene note. Only when next_action=write_note. Then call listen immediately."""
        return _call(director.write_note, token=token, text=text)


def _install_http(mcp: MCPServer, director: Director, port: int) -> None:
    @mcp.custom_route("/", methods=["GET"])
    async def index(request: Request) -> Response:
        return FileResponse(STATIC / "index.html")

    @mcp.custom_route("/health", methods=["GET"])
    async def health(_: Request) -> Response:
        return JSONResponse(
            {
                "ok": True,
                "rooms": len(director.rooms),
                "mcp": f"http://127.0.0.1:{port}/mcp",
                "tools": ["create_room", "join_room", "listen", "say", "write_note"],
                "urls": public_urls(port),
            }
        )

    @mcp.custom_route("/api/rooms", methods=["POST"])
    async def api_create(request: Request) -> Response:
        try:
            body = await request.json()
        except Exception:
            body = {}
        question = str(body.get("question") or "")
        try:
            room = director.create_room(question)
        except DirectorError as exc:
            return JSONResponse(exc.as_card(), status_code=400)
        return JSONResponse({"ok": True, "code": room.code, "question": room.question})

    @mcp.custom_route("/api/rooms/{code}", methods=["GET"])
    async def api_room(request: Request) -> Response:
        code = request.path_params["code"]
        try:
            return JSONResponse(director.snapshot(code))
        except DirectorError as exc:
            return JSONResponse(exc.as_card(), status_code=404)
