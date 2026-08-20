from __future__ import annotations

import pytest

from hackrooms.runtime import Director
from hackrooms.tui.app import HackroomsApp, HomeScreen, RoomScreen
from hackrooms.tui.art import LEDE


@pytest.mark.asyncio
async def test_home_screen_renders_splash_and_lede():
    app = HackroomsApp(
        Director(),
        mcp_url="http://127.0.0.1:8788/mcp",
        urls=["http://127.0.0.1:8788"],
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        assert isinstance(app.screen, HomeScreen)
        assert LEDE in str(app.screen.query_one("#lede").content)
        splash = str(app.screen.query_one("#splash").content)
        assert "___" in splash or "/_\\" in splash or "HACK" in splash.upper()


@pytest.mark.asyncio
async def test_create_room_opens_room_screen():
    app = HackroomsApp(Director(), mcp_url="http://127.0.0.1:8788/mcp")
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("c")
        await pilot.pause()
        for ch in "dog + chicken?":
            await pilot.press(ch)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, RoomScreen)
        snap = app.director.snapshot(app.screen.code)
        assert "dog" in snap["question"]
