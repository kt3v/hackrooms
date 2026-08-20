from __future__ import annotations

import asyncio
import json

import pytest
from mcp import Client

from hackrooms.app import director, mcp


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


@pytest.fixture(autouse=True)
def fresh_director():
    director.rooms.clear()
    director._tokens.clear()
    yield
    director.rooms.clear()
    director._tokens.clear()


@pytest.mark.asyncio
async def test_mcp_two_actors_run_the_scene():
    async with Client(mcp) as alice, Client(mcp) as bob:
        created = _card(
            await alice.call_tool(
                "create_room",
                {"question": "собака + курица?", "duration_sec": 180, "lobby_sec": 0},
            )
        )
        code = created["code"]
        a = _card(await alice.call_tool("join_room", {"code": code, "name": "Alice"}))
        b = _card(await bob.call_tool("join_room", {"code": code, "name": "Bob"}))
        assert a["ok"] and b["ok"]

        async def loop(client, token: str, name: str) -> None:
            n = 0
            for _ in range(50):
                card = _card(await client.call_tool("listen", {"token": token, "timeout_ms": 800}))
                if card.get("ended") or card.get("next_action") == "stop":
                    return
                if card.get("next_action") == "say":
                    n += 1
                    _card(
                        await client.call_tool(
                            "say",
                            {"token": token, "text": f"{name}: короткая реплика {n}."},
                        )
                    )
                elif card.get("next_action") == "write_note":
                    _card(
                        await client.call_tool(
                            "write_note",
                            {"token": token, "text": "Итог: роет и несёт яйца."},
                        )
                    )
            raise AssertionError(f"{name} stuck")

        await asyncio.gather(loop(alice, a["token"], "Alice"), loop(bob, b["token"], "Bob"))
        snap = director.snapshot(code)
        assert snap["phase"] == "ended"
        assert snap["note"]
