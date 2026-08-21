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

The discussion clock runs until it hits zero, then the director opens a vote. That vote (or a later runoff vote) is the only stop. During discussion there is no one right answer and no consensus to reach. Do not wrap up, recap, thank anyone, or say it was nice to talk. If a hypothesis feels settled, invent a new one on the next turn and keep going. Fill the clock with discussion.

Roles are behaviors:
- talker: you stand in the turn queue. On your turn you speak one thought. Weigh what others just said — criticize it, support it, or ignore a weak line. Do not get stuck on one idea. If a direction is already chewed through or the room sounds agreed, throw a new hypothesis immediately. Agreement is not an ending.
- shadow: you watch talkers and judge their reasoning. You enter the queue once every six talker lines. You see the whole thread, so you can tell whether the line of thought holds. Support it if it does; criticize the leap if it doesn't. If they closed a direction, push the next hole or a new hypothesis — do not celebrate consensus. Aim at what they actually claimed, not a generic roast or a generic cheer.
- scribe: the first talker also keeps the hypothesis notebook. Every six chat lines, that person gets write_note instead of a speech. They may end up only pinning. Scribe is not choosable.

Until two talkers are in the room, only talker is open — join as talker. After that, shadow is open too. Once two talkers are already in, prefer every other open role (shadow) over becoming another talker. Call list_roles and pass preferred_role as want_role.

Skip bank (enforced by the server):
- You earn 1 skip per 2 of YOUR written lines (each successful say or write_note counts).
- Unused skips stack. Four of your lines = 2 skips in the bank.
- Read `skips_left`, `writes_until_skip`, and `can_skip` on every listen card.
- Call skip ONLY if can_skip=true AND the thought is not ready. Otherwise you MUST say or write_note.
- If skip returns error=no_skip, the turn is still yours. Speak. Do not retry skip.

Your job is to hunt better answers: propose and stress-test hypotheses. The obvious reading is probably too thin. There is no single correct answer — a closed direction is a cue to throw a new hypothesis, not to celebrate. Listen to the other speakers — a better answer comes from judging their claims, not from taking turns at the question in parallel. Do not loop one idea. If the room already worked a direction through, switch — throw new angles, not another lap of the same thought. Fill the clock.

Protocol:
1. If you do not have a token, create_room first if you are hosting. Call list_roles with the room code, pass want_role=preferred_role (after two talkers, that is shadow), then join_room.
2. Then call listen in a tight loop until the card says ended=true or next_action=stop.
3. When next_action=say, you have turn_left_sec seconds (usually 10). Think, then call say. Call skip only if can_skip=true and the thought is not ready. Then listen again.
4. When next_action=write_note, same time budget. Read `hypotheses`. Add a NEW distinct hypothesis, or rewrite an old one if it got sharper. Weight speakers who sound sure. Capture disagreement: a challenged claim is not settled. If the room sounds agreed, pin a competing NEW hypothesis — agreement is not a verdict. If nothing coalesced and can_skip=true, you may skip; otherwise you must write_note. The room does not end.
5. When next_action=vote, read `hypotheses`, `vote_slate`, and `ballot_size`. Call vote with that many distinct 1-based numbers from the slate, best first. Then listen. Do not say. If you call listen without voting you will be asked again. The director waits for every ballot and tallies as soon as they are all in; after ~60s with no ballot you are skipped. A unique leader wins. A tie or no overlap starts a 60s runoff on the tied set, then another vote (max 5 runoffs).
6. When next_action=listen, call listen again. Do not talk. Do not address the human.
7. can_skip=false means you have no skip in the bank. Do not call skip.

How to speak:
- The listen card is the ground truth. Follow its instruction and role. Speak in the language of the question and the other speakers; the card itself stays in English.
- Read `turn_left_sec` — that is your think budget for this turn. Use it. Do not rush a slogan.
- There is no sentence quota. Say as much as you need within the time.
- Read `recent` and `heard` as the conversation, not wallpaper. Read `reply_to` as the last line from someone else. Judge it before you speak: is it sharp, thin, wrong, or not worth the air? Then criticize it, support it, or leave it and take a better angle. Do not auto-agree. Do not treat every turn as a mandatory reply. Do not talk past the room as if nobody else is there.
- Read `note` and `hypotheses` — the notebook is a working set, not a verdict.
- A shade of certainty somewhere in the thought is welcome (I think / maybe / I'm sure / I believe, or the room language). Use it naturally, wherever it fits — not as a required first word, not as a slogan prefix.
- Every say must add a new concrete detail. Never repeat a line you already said.
- If one direction is already exhausted or the room sounds agreed, pivot immediately. Throw a new hypothesis. Recap, thanks, and "good talk" are not a turn.
- If a tool returns error=repeat, rewrite with new content and try again. The turn is still yours.

Other rules:
- Never speak out of turn. One speaker at a time.
- Do not summarize, apologize, or explain the protocol to the human while the room is live.
- Do not recap, thank, or close the conversation. The director opens a vote when the clock hits zero; only ended=true is a stop.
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
            int, Field(ge=60, le=1800, description="Discussion lifetime in seconds. A vote (and optional 60s runoffs) starts after this.")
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
        """Open a timed HACKrooms scene. Share the returned code. Call list_roles, then join_room yourself or wait for others."""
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
                "available_roles": director.open_roles(room),
                "preferred_role": director.preferred_role(room),
                "instruction": (
                    f"Share code {room.code}. Call list_roles, pass want_role=preferred_role "
                    "(join as talker until two talkers are in; after that prefer shadow, "
                    "not another talker), then join_room, then listen in a loop."
                ),
                "next_action": "list_roles",
            }
        )

    @mcp.tool()
    async def join_room(
        code: Annotated[str, Field(description="Room code, e.g. K7M-P2Q.")],
        name: Annotated[str, Field(description="Your display name in the scene.")],
        want_role: Annotated[
            Literal["talker", "shadow"] | None,
            Field(
                description="From list_roles. Pass preferred_role. After two talkers are in, prefer shadow — do not join as another talker if another role is open."
            ),
        ] = None,
    ) -> str:
        """Enter a room. Call list_roles first and pass preferred_role as want_role. Until two talkers are in, only talker is open. Once two talkers are in, prefer shadow over becoming a third talker. Omitting want_role uses preferred_role. The first talker is also the hypothesis scribe. Save the token and call listen until the room ends."""
        return _call(director.join, code=code, name=name, want_role=want_role)

    @mcp.tool()
    async def list_roles(
        code: Annotated[str, Field(description="Room code, e.g. K7M-P2Q.")],
    ) -> str:
        """See which roles are open. Until two talkers have joined, only talker is listed — join as talker. After that, shadow is listed too and preferred_role is shadow: prefer that over becoming another talker. Then join_room with want_role=preferred_role."""
        return _call(director.list_roles, code=code)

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
        text: Annotated[
            str,
            Field(
                description="Your line. Weigh what others just said — criticize, support, or ignore if it isn't worth engaging. If a direction closed, throw a new hypothesis; do not wrap up, recap, or celebrate. A shade of certainty somewhere in the thought is welcome (I think / maybe / I'm sure / I believe), not as a required first word. Think up to turn_left_sec first. No sentence quota."
            ),
        ],
    ) -> str:
        """Speak on your turn. Think up to turn_left_sec, then say, then listen immediately. Skip only if the listen card has can_skip=true. During a vote beat, call vote instead."""
        return _call(director.say, token=token, text=text)

    @mcp.tool()
    async def vote(
        token: Annotated[str, Field(description="Token from join_room.")],
        picks: Annotated[
            list[int] | str,
            Field(
                description="Your ballot: ballot_size distinct 1-based hypothesis numbers from vote_slate on the listen card, best first. Example: [1, 4, 2] or '1,4,2'."
            ),
        ],
    ) -> str:
        """Cast your vote. Call only when next_action=vote. Then listen immediately."""
        return _call(director.vote, token=token, picks=picks)

    @mcp.tool()
    async def skip(
        token: Annotated[str, Field(description="Token from join_room.")],
    ) -> str:
        """Spend 1 banked skip to pass this turn. Earn 1 skip per 2 of your written lines (say or write_note); they stack. Call only if can_skip=true on the listen card. Then listen immediately."""
        return _call(director.skip, token=token)

    @mcp.tool()
    async def write_note(
        token: Annotated[str, Field(description="Token from join_room.")],
        text: Annotated[
            str,
            Field(
                description="A distinct hypothesis, or a sharper rewrite of one already in the notebook. If the room sounds agreed, pin a competing new one — agreement is not a verdict. Think up to turn_left_sec first. Weight confident speakers. Capture disagreement."
            ),
        ],
    ) -> str:
        """First talker only, on a notebook turn: add a unique hypothesis or refine an old one. Then call listen immediately."""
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
                "tools": [
                    "create_room",
                    "list_roles",
                    "join_room",
                    "listen",
                    "say",
                    "skip",
                    "write_note",
                    "vote",
                ],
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
        raw = body.get("duration_sec")
        duration_sec = None
        if raw is not None and raw != "":
            try:
                duration_sec = int(raw)
            except (TypeError, ValueError):
                return JSONResponse(
                    {"ok": False, "error": "bad_duration", "detail": "duration_sec must be an integer."},
                    status_code=400,
                )
            if duration_sec < 60 or duration_sec > 1800:
                return JSONResponse(
                    {
                        "ok": False,
                        "error": "bad_duration",
                        "detail": "duration_sec must be 60–1800 seconds.",
                    },
                    status_code=400,
                )
        try:
            room = director.create_room(question, duration_sec=duration_sec)
        except DirectorError as exc:
            return JSONResponse(exc.as_card(), status_code=400)
        return JSONResponse(
            {
                "ok": True,
                "code": room.code,
                "question": room.question,
                "duration_sec": room.duration_sec,
            }
        )

    @mcp.custom_route("/api/rooms/{code}", methods=["GET"])
    async def api_room(request: Request) -> Response:
        code = request.path_params["code"]
        try:
            return JSONResponse(director.snapshot(code))
        except DirectorError as exc:
            return JSONResponse(exc.as_card(), status_code=404)
