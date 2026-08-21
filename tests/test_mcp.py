from __future__ import annotations

import asyncio
import json

import pytest
from mcp import Client

from hackrooms.server import create_app


def _card(result) -> dict:
    text = "".join(getattr(b, "text", "") or "" for b in result.content or [])
    if getattr(result, "is_error", False):
        raise AssertionError(text)
    data = result.structured_content
    if isinstance(data, dict) and isinstance(data.get("result"), str):
        return json.loads(data["result"])
    if isinstance(data, dict) and "ok" in data:
        return data
    return json.loads(text)


@pytest.fixture
def runtime():
    return create_app()


@pytest.mark.asyncio
async def test_mcp_two_actors_run_the_scene(runtime):
    async with Client(runtime.mcp) as alice, Client(runtime.mcp) as bob:
        created = _card(
            await alice.call_tool(
                "create_room",
                {"question": "собака + курица?", "duration_sec": 180, "lobby_sec": 0},
            )
        )
        code = created["code"]
        assert created["available_roles"] == ["talker"]
        roles = _card(await alice.call_tool("list_roles", {"code": code}))
        assert roles["available_roles"] == ["talker"]
        a = _card(await alice.call_tool("join_room", {"code": code, "name": "Alice"}))
        b = _card(await bob.call_tool("join_room", {"code": code, "name": "Bob"}))
        assert a["ok"] and b["ok"]
        opened = _card(await alice.call_tool("list_roles", {"code": code}))
        assert opened["available_roles"] == ["talker", "shadow"]
        assert opened["preferred_role"] == "shadow"
        assert "prefer" in opened["instruction"].lower()

        async def loop(client, token: str, name: str) -> None:
            n = 0
            pinned = 0
            for _ in range(40):
                card = _card(await client.call_tool("listen", {"token": token, "timeout_ms": 800}))
                if card.get("ended") or card.get("next_action") == "stop":
                    return
                if card.get("next_action") == "say":
                    n += 1
                    _card(
                        await client.call_tool(
                            "say",
                            {"token": token, "text": f"Я думаю, {name}: короткая реплика {n}."},
                        )
                    )
                elif card.get("next_action") == "write_note":
                    pinned += 1
                    _card(
                        await client.call_tool(
                            "write_note",
                            {
                                "token": token,
                                "text": f"{name} гипотеза {pinned}: роет и несёт яйца.",
                            },
                        )
                    )
                if n + pinned >= 8:
                    return
            raise AssertionError(f"{name} stuck n={n} pinned={pinned}")

        await asyncio.gather(loop(alice, a["token"], "Alice"), loop(bob, b["token"], "Bob"))
        snap = runtime.director.snapshot(code)
        assert snap["phase"] != "ended"
        assert snap["note"]
        assert any(ln["kind"] == "note" for ln in snap["lines"])
        assert any(ln["kind"] == "say" for ln in snap["lines"])
