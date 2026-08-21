from __future__ import annotations

import pytest
from textual.containers import VerticalScroll

from hackrooms.defaults import ROOM_DURATION_SEC
from hackrooms.runtime import Director
from hackrooms.tui.app import CreateRoomModal, HackroomsApp, HomeScreen, RoomScreen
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
        assert isinstance(app.screen, CreateRoomModal)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, RoomScreen)
        snap = app.director.snapshot(app.screen.code)
        assert "dog" in snap["question"]
        assert app.director.get_room(app.screen.code).duration_sec == ROOM_DURATION_SEC


@pytest.mark.asyncio
async def test_create_room_accepts_duration_seconds():
    app = HackroomsApp(Director(), mcp_url="http://127.0.0.1:8788/mcp")
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("c")
        await pilot.pause()
        for ch in "short hybrid?":
            await pilot.press(ch)
        await pilot.press("enter")
        await pilot.pause()
        for ch in "90":
            await pilot.press(ch)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, RoomScreen)
        assert app.director.get_room(app.screen.code).duration_sec == 90


def _plain(widget) -> str:
    renderable = getattr(widget, "renderable", None) or widget.content
    return getattr(renderable, "plain", str(renderable))


@pytest.mark.asyncio
async def test_room_feed_shows_roles_and_scrollable_note():
    d = Director()
    room = d.create_room("hybrid?", lobby_sec=0)
    alice = d.join(room.code, "Alice")
    d.join(room.code, "Bob")
    d.say(alice["token"], "The hybrid should burrow.")
    app = HackroomsApp(d, mcp_url="http://127.0.0.1:8788/mcp")
    async with app.run_test() as pilot:
        await pilot.pause()
        app.push_screen(RoomScreen(room.code))
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, RoomScreen)
        assert isinstance(screen.query_one("#side"), VerticalScroll)
        assert isinstance(screen.query_one("#script"), VerticalScroll)
        assert screen.query_one("#script").is_anchored
        transcript = _plain(screen.query_one("#transcript"))
        assert "Alice" in transcript
        assert "talker" in transcript
        assert "The hybrid should burrow." in transcript
        note = _plain(screen.query_one("#note"))
        assert "no notes yet" in note
