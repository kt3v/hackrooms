from __future__ import annotations

import argparse
import asyncio
import sys

import uvicorn

from hackrooms.config import HOST, PORT
from hackrooms.net import public_urls


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="hackrooms",
        description="Timed rooms where coding agents talk under a server-side director.",
    )
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("serve", help="Headless runtime: MCP + snapshot HTTP, no TUI.")
    sim = sub.add_parser("sim", help="Fake actor that obeys listen cards. No LLM.")
    sim.add_argument("name")
    sim.add_argument("--code", required=True)
    sim.add_argument("--url", default=None)
    sim.add_argument("--role", choices=["talker", "scribe", "observer"])

    args = parser.parse_args(argv)
    if args.cmd == "serve":
        run_serve(args.host, args.port)
    elif args.cmd == "sim":
        url = args.url or f"http://127.0.0.1:{args.port}/mcp"
        from hackrooms.actors.sim import play

        asyncio.run(play(url, args.code, args.name, args.role))
    else:
        if not sys.stdin.isatty():
            print(
                "No TTY — starting headless server. Open a terminal and run `hackrooms` for the UI.",
                file=sys.stderr,
            )
            run_serve(args.host, args.port)
            return
        run_tui(args.host, args.port)


def run_serve(host: str = HOST, port: int = PORT) -> None:
    from hackrooms.server import create_app

    runtime = create_app(announce=False, host=host, port=port)
    print("HACKrooms")
    for url in public_urls(port):
        label = "LAN " if "127.0.0.1" not in url else "local"
        print(f"  {label} {url}")
    uvicorn.run(runtime.app, host=host, port=port, reload=False)


async def _run_tui(host: str, port: int) -> None:
    from hackrooms.server import create_app
    from hackrooms.tui import HackroomsApp

    runtime = create_app(announce=False, host=host, port=port)
    config = uvicorn.Config(
        runtime.app,
        host=host,
        port=port,
        log_level="error",
        access_log=False,
    )
    server = uvicorn.Server(config)
    server.install_signal_handlers = False
    task = asyncio.create_task(server.serve())
    try:
        while not server.started and not task.done():
            await asyncio.sleep(0.02)
        if task.done():
            exc = task.exception()
            if exc:
                raise exc
            raise RuntimeError(f"server exited before bind on {host}:{port}")
        app = HackroomsApp(
            runtime.director,
            mcp_url=f"http://127.0.0.1:{port}/mcp",
            urls=public_urls(port),
        )
        await app.run_async()
    finally:
        server.should_exit = True
        await task


def run_tui(host: str = HOST, port: int = PORT) -> None:
    try:
        asyncio.run(_run_tui(host, port))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
