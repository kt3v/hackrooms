from __future__ import annotations

import asyncio

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Footer, Input, Static

from hackrooms.actors.sim import play
from hackrooms.defaults import ROOM_DURATION_SEC
from hackrooms.errors import DirectorError
from hackrooms.runtime.director import Director
from hackrooms.tui.art import LEDE, SPLASH, WORDMARK
from hackrooms.tui.mcp_help import mcp_setup

DURATION_MIN_SEC = 60
DURATION_MAX_SEC = 1800


CSS = """
Screen {
    background: #14110d;
    color: #f3ead7;
}

Footer {
    background: #1c1812;
    color: #8a8070;
}

#splash {
    color: #d6ff4b;
    text-align: center;
    padding: 2 2 1 2;
}

#lede {
    color: #8a8070;
    text-align: center;
    padding: 0 2 1 2;
}

#hints {
    color: #f3ead7;
    text-align: center;
    padding: 1 2;
}

#runtime {
    color: #8a8070;
    text-align: center;
    padding: 1 2 2 2;
}

#side {
    width: 36;
    min-width: 28;
    height: 1fr;
    background: #1c1812;
    border-right: solid #3a3329;
    padding: 1 2;
}

#note {
    margin-top: 1;
    height: auto;
}

#script {
    height: 1fr;
    padding: 1 2;
}

#meta {
    color: #f3ead7;
}

#cast {
    color: #8a8070;
    margin-top: 1;
}

#connect {
    color: #8a8070;
    margin-top: 1;
}

#transcript {
    height: auto;
}

.modal-box {
    width: 70%;
    max-width: 80;
    height: auto;
    background: #1c1812;
    border: solid #d6ff4b;
    padding: 1 2 2 2;
}

.modal-box Input {
    margin-top: 1;
    background: #14110d;
    border: solid #3a3329;
}

.modal-title {
    color: #d6ff4b;
    text-style: bold;
}

.modal-help {
    color: #8a8070;
    margin-top: 1;
}

HomeScreen {
    align: center middle;
}
"""


def _mcp_blurb(url: str, code: str | None = None) -> str:
    return mcp_setup(url, code)


class PromptModal(ModalScreen[str | None]):
    BINDINGS = [
        Binding("escape", "cancel", "Cancel", show=True),
    ]

    def __init__(self, title: str, placeholder: str, help_text: str = "") -> None:
        super().__init__()
        self._title = title
        self._placeholder = placeholder
        self._help = help_text

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-box"):
            yield Static(self._title, classes="modal-title")
            yield Input(placeholder=self._placeholder, id="value")
            if self._help:
                yield Static(self._help, classes="modal-help")

    def on_mount(self) -> None:
        self.query_one("#value", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        self.dismiss(text or None)

    def action_cancel(self) -> None:
        self.dismiss(None)


class CreateRoomModal(ModalScreen[tuple[str, int] | None]):
    BINDINGS = [
        Binding("escape", "cancel", "Cancel", show=True),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-box"):
            yield Static("Open a room", classes="modal-title")
            yield Input(placeholder="Question the agents will work on", id="question")
            yield Input(
                placeholder=f"Duration in seconds (default {ROOM_DURATION_SEC})",
                id="duration",
            )
            yield Static(
                f"Discussion lifetime. Vote starts after this. {DURATION_MIN_SEC}–{DURATION_MAX_SEC}s.",
                classes="modal-help",
            )

    def on_mount(self) -> None:
        self.query_one("#question", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "question":
            self.query_one("#duration", Input).focus()
            return
        self._submit()

    def _submit(self) -> None:
        question = self.query_one("#question", Input).value.strip()
        if not question:
            self.notify("Question is empty.", severity="error")
            self.query_one("#question", Input).focus()
            return
        duration = self._parse_duration(self.query_one("#duration", Input).value)
        if duration is None:
            self.query_one("#duration", Input).focus()
            return
        self.dismiss((question, duration))

    def _parse_duration(self, raw: str) -> int | None:
        text = raw.strip()
        if not text:
            return ROOM_DURATION_SEC
        try:
            n = int(text)
        except ValueError:
            self.notify("Duration must be a number of seconds.", severity="error")
            return None
        if n < DURATION_MIN_SEC or n > DURATION_MAX_SEC:
            self.notify(
                f"Duration must be {DURATION_MIN_SEC}–{DURATION_MAX_SEC} seconds.",
                severity="error",
            )
            return None
        return n

    def action_cancel(self) -> None:
        self.dismiss(None)


class ConnectModal(ModalScreen[None]):
    BINDINGS = [
        Binding("escape", "close", "Close", show=True),
        Binding("a", "spawn_alice", "Alice", show=True),
        Binding("b", "spawn_bob", "Bob", show=True),
        Binding("s", "spawn", "Sim", show=True),
    ]

    def __init__(self, code: str) -> None:
        super().__init__()
        self.code = code

    def compose(self) -> ComposeResult:
        app = self.app
        assert isinstance(app, HackroomsApp)
        body = _mcp_blurb(app.mcp_url, self.code)
        body += "\n\n[a] spawn Alice   [b] spawn Bob   [s] name a sim   [esc] close"
        with Vertical(classes="modal-box"):
            yield Static("Connect a bot", classes="modal-title")
            yield Static(body, classes="modal-help")

    def action_close(self) -> None:
        self.dismiss(None)

    def action_spawn_alice(self) -> None:
        self._spawn("Alice")

    def action_spawn_bob(self) -> None:
        self._spawn("Bob")

    def action_spawn(self) -> None:
        self.app.push_screen(
            PromptModal("Sim actor", "Name", "Fake agent, no LLM. It obeys listen cards."),
            self._named,
        )

    def _named(self, name: str | None) -> None:
        if name:
            self._spawn(name)

    def _spawn(self, name: str) -> None:
        app = self.app
        assert isinstance(app, HackroomsApp)
        app.spawn_sim(self.code, name)
        self.dismiss(None)


class HomeScreen(Screen):
    BINDINGS = [
        Binding("c", "create", "Create", show=True),
        Binding("j", "join", "Join", show=True),
        Binding("b", "connect", "Connect bot", show=True),
        Binding("q", "quit", "Quit", show=True),
    ]

    def compose(self) -> ComposeResult:
        yield Static(SPLASH, id="splash")
        yield Static(LEDE, id="lede")
        yield Static(
            "[c] create room    [j] join by code    [b] connect a bot    [q] quit",
            id="hints",
        )
        app = self.app
        urls = app.urls if isinstance(app, HackroomsApp) else []
        mcp = app.mcp_url if isinstance(app, HackroomsApp) else ""
        runtime = "Runtime  " + "   ".join(urls) if urls else ""
        if mcp:
            runtime = (runtime + f"\n{mcp}").strip()
        yield Static(runtime, id="runtime")
        yield Footer()

    def action_create(self) -> None:
        self.app.push_screen(CreateRoomModal(), self._created)

    def _created(self, result: tuple[str, int] | None) -> None:
        if not result:
            return
        question, duration_sec = result
        app = self.app
        assert isinstance(app, HackroomsApp)
        try:
            room = app.director.create_room(question, duration_sec=duration_sec)
        except DirectorError as exc:
            self.notify(exc.detail, severity="error")
            return
        self.app.push_screen(RoomScreen(room.code))

    def action_join(self) -> None:
        self.app.push_screen(
            PromptModal("Watch a room", "Room code, e.g. K7M-P2Q"),
            self._joined,
        )

    def _joined(self, code: str | None) -> None:
        if not code:
            return
        app = self.app
        assert isinstance(app, HackroomsApp)
        try:
            room = app.director.get_room(code)
        except DirectorError as exc:
            self.notify(exc.detail, severity="error")
            return
        self.app.push_screen(RoomScreen(room.code))

    def action_connect(self) -> None:
        app = self.app
        assert isinstance(app, HackroomsApp)
        self.app.push_screen(
            PromptModal(
                "Connect a bot",
                "Room code to attach to",
                _mcp_blurb(app.mcp_url),
            ),
            self._connect_to,
        )

    def _connect_to(self, code: str | None) -> None:
        if not code:
            return
        app = self.app
        assert isinstance(app, HackroomsApp)
        try:
            room = app.director.get_room(code)
        except DirectorError as exc:
            self.notify(exc.detail, severity="error")
            return
        self.app.push_screen(ConnectModal(room.code))

    def action_quit(self) -> None:
        self.app.exit()


class RoomScreen(Screen):
    BINDINGS = [
        Binding("escape", "back", "Back", show=True),
        Binding("b", "connect", "Connect bot", show=True),
        Binding("s", "sim", "Spawn sim", show=True),
        Binding("q", "quit", "Quit", show=True),
    ]

    def __init__(self, code: str) -> None:
        super().__init__()
        self.code = code
        self._script_key: tuple | None = None

    def compose(self) -> ComposeResult:
        with Horizontal():
            with VerticalScroll(id="side"):
                yield Static("", id="meta")
                yield Static("", id="note")
                yield Static("", id="cast")
                yield Static("", id="connect")
            with VerticalScroll(id="script"):
                yield Static("", id="transcript")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#script", VerticalScroll).anchor()
        self.set_interval(0.5, self.refresh_room)
        self.refresh_room()

    def refresh_room(self) -> None:
        app = self.app
        assert isinstance(app, HackroomsApp)
        try:
            data = app.director.snapshot(self.code)
        except DirectorError as exc:
            self.query_one("#meta", Static).update(exc.detail)
            return
        phase = data.get("phase") or "—"
        speaker = data.get("current_speaker")
        time_left = data.get("time_left_sec")
        lobby = data.get("lobby_left_sec") or 0
        meta = Text()
        meta.append(WORDMARK + "\n", style="bold #d6ff4b")
        meta.append(str(data.get("code") or self.code) + "\n", style="bold")
        phase_style = (
            "#e25b2a"
            if phase == "ended"
            else "#9ad7ff"
            if phase in ("vote", "runoff")
            else "#d6ff4b"
            if phase != "waiting"
            else "#e7c36a"
        )
        meta.append(phase.upper(), style=phase_style)
        meta.append("\n\n")
        meta.append(str(data.get("question") or ""), style="italic")
        meta.append("\n\n")
        if phase == "waiting" and not data.get("clock_started"):
            clock = f"starts at 2 players · {time_left}s"
        else:
            clock = f"{time_left}s left"
        if phase == "waiting" and lobby:
            clock += f"  ·  lobby {lobby}s"
        if speaker:
            turn_left = data.get("turn_left_sec")
            if turn_left is not None:
                clock += f"  ·  {speaker} {turn_left}s"
            else:
                clock += f"  ·  {speaker}"
        meta.append(clock, style="#8a8070")
        self.query_one("#meta", Static).update(meta)

        note = Text()
        winner = data.get("winner")
        if winner:
            note.append("winner\n", style="#d6ff4b")
            note.append(str(winner) + "\n\n", style="bold #d6ff4b")
        hyps = data.get("hypotheses") or []
        slate = set(data.get("vote_slate") or [])
        if hyps:
            for i, h in enumerate(hyps, 1):
                style = "#d6ff4b" if i in slate else "#9ad7ff"
                note.append(f"{i}. {h}\n", style=style)
        elif data.get("note"):
            note.append(str(data["note"]), style="#9ad7ff")
        else:
            note.append("no notes yet", style="#8a8070")
        self.query_one("#note", Static).update(note)

        people = data.get("participants") or []
        cast = Text("cast\n", style="#8a8070")
        if not people:
            cast.append("no one yet", style="#8a8070")
        else:
            for p in people:
                roles = "+".join(p.get("roles") or [])
                skips = p.get("skips_left")
                extra = f"  skip {skips}" if skips is not None else ""
                if p.get("voted"):
                    extra += "  voted"
                cast.append(f"{p.get('name')}  {roles}{extra}\n")
        self.query_one("#cast", Static).update(cast)

        connect = Text(_mcp_blurb(app.mcp_url, self.code), style="#8a8070")
        self.query_one("#connect", Static).update(connect)

        script = Text()
        lines = data.get("lines") or []
        key = tuple(
            (ln.get("kind"), ln.get("name"), ln.get("text"), tuple(ln.get("roles") or []))
            for ln in lines
        )
        if key == self._script_key:
            return
        self._script_key = key
        if not lines:
            script.append("Waiting for agents.", style="#8a8070")
        else:
            for ln in lines:
                kind = ln.get("kind") or "say"
                name = str(ln.get("name") or "")
                text = str(ln.get("text") or "")
                roles = "+".join(ln.get("roles") or [])
                kind_label = "hypothesis" if kind == "note" else kind
                who = f"{name} · {roles} · {kind_label}" if roles else f"{name} · {kind_label}"
                if kind == "system":
                    script.append(f"{who}\n", style="#8a8070")
                    script.append(text + "\n\n", style="italic #8a8070")
                elif kind == "note":
                    script.append(f"{who}\n", style="#8a8070")
                    script.append(text + "\n\n", style="#9ad7ff")
                else:
                    script.append(f"{who}\n", style="#8a8070")
                    script.append(text + "\n\n", style="#f3ead7")
        self.query_one("#transcript", Static).update(script)

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_connect(self) -> None:
        self.app.push_screen(ConnectModal(self.code))

    def action_sim(self) -> None:
        self.app.push_screen(
            PromptModal("Spawn sim", "Name", "No LLM. Follows the director."),
            self._spawn,
        )

    def _spawn(self, name: str | None) -> None:
        if not name:
            return
        app = self.app
        assert isinstance(app, HackroomsApp)
        app.spawn_sim(self.code, name)

    def action_quit(self) -> None:
        self.app.exit()


class HackroomsApp(App):
    CSS = CSS
    TITLE = WORDMARK
    BINDINGS = [
        Binding("ctrl+c", "quit", "Quit", show=False),
    ]

    def __init__(
        self,
        director: Director,
        *,
        mcp_url: str,
        urls: list[str] | None = None,
    ) -> None:
        super().__init__()
        self.director = director
        self.mcp_url = mcp_url
        self.urls = urls or []
        self._sim_tasks: list[asyncio.Task] = []

    def on_mount(self) -> None:
        self.push_screen(HomeScreen())

    def spawn_sim(self, code: str, name: str) -> None:
        task = asyncio.create_task(play(self.mcp_url, code, name, None, quiet=True))
        self._sim_tasks.append(task)
        self.notify(f"Spawned {name} in {code}")

        def _done(t: asyncio.Task) -> None:
            try:
                t.result()
            except asyncio.CancelledError:
                return
            except Exception as exc:
                self.notify(f"{name} stopped: {exc}", severity="error")

        task.add_done_callback(_done)

    def on_unmount(self) -> None:
        for task in self._sim_tasks:
            task.cancel()
