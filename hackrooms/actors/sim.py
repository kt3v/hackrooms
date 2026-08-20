"""Dumb actor that obeys the director. Used to prove the loop without an LLM."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from mcp import Client


def _payload(result) -> dict:
    if getattr(result, "structured_content", None):
        data = result.structured_content
        if isinstance(data, dict) and set(data.keys()) == {"result"} and isinstance(data["result"], str):
            try:
                return json.loads(data["result"])
            except json.JSONDecodeError:
                return data
        if isinstance(data, dict):
            return data
    text = ""
    for block in getattr(result, "content", []) or []:
        text += getattr(block, "text", "") or ""
    text = text.strip()
    if text:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"ok": False, "detail": text, "next_action": "stop"}
    return {"ok": False, "detail": "empty tool result", "next_action": "stop"}


def _call_print(actor: str, tool: str, card: dict) -> None:
    print(
        f"[{actor}] {tool} -> {card.get('next_action')} {card.get('phase', '')} {card.get('detail', '')}".strip()
    )


async def _call(
    client: Client, actor: str, tool: str, args: dict, *, quiet: bool = False
) -> dict:
    result = await client.call_tool(tool, args)
    card = _payload(result)
    if not quiet:
        _call_print(actor, tool, card)
    return card


_LINES = {
    "intro": "{name} here. I'll take this question at face value.",
    "react": "{name}: the note is enough to build from.",
    "discuss": [
        "{name}: keep the strangest constraint, drop the rest.",
        "{name}: if it cannot fail in public, it is the wrong idea.",
        "{name}: one object, one rule, one joke — that's the brief.",
        "{name}: make the hybrid earn its keep, not just look funny.",
    ],
}


def _line(name: str, phase: str, question: str, heard: list, n: int) -> str:
    q = question.rstrip("?")
    if phase == "intro":
        return _LINES["intro"].format(name=name) + f" Topic: {q}."
    if phase == "react":
        return _LINES["react"].format(name=name)
    template = _LINES["discuss"][n % len(_LINES["discuss"])]
    last = next((h["text"] for h in reversed(heard) if h.get("kind") == "say"), "")
    line = template.format(name=name)
    if last:
        return line
    return f"{name}: start with the oddest reading of {q}."


async def play(
    url: str,
    code: str,
    name: str,
    want_role: str | None,
    *,
    quiet: bool = False,
) -> None:
    async with Client(url) as client:
        join_args = {"code": code, "name": name}
        if want_role:
            join_args["want_role"] = want_role
        card = await _call(client, name, "join_room", join_args, quiet=quiet)
        if not card.get("ok"):
            if not quiet:
                print(card, file=sys.stderr)
            return
        token = card["token"]
        spoken = 0
        while True:
            card = await _call(
                client, name, "listen", {"token": token, "timeout_ms": 4000}, quiet=quiet
            )
            action = card.get("next_action")
            if action == "stop" or card.get("ended"):
                if not quiet:
                    print(f"{name} done.")
                return
            if action == "say":
                text = _line(
                    name,
                    card.get("phase", ""),
                    card.get("question", ""),
                    card.get("heard") or [],
                    spoken,
                )
                spoken += 1
                await _call(
                    client, name, "say", {"token": token, "text": text[:160]}, quiet=quiet
                )
            elif action == "write_note":
                q = card.get("question", "the question")
                note = (
                    f"Working answer: treat {q} as a real design brief "
                    "and keep one surprising constraint."
                )
                await _call(
                    client,
                    name,
                    "write_note",
                    {"token": token, "text": note[:500]},
                    quiet=quiet,
                )
            elif action == "listen":
                continue
            else:
                if not quiet:
                    print(f"{name} unknown action {action}, listening")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="HACKrooms simulated actor")
    parser.add_argument("name")
    parser.add_argument("--code", required=True)
    parser.add_argument("--url", default="http://127.0.0.1:8788/mcp")
    parser.add_argument("--role", choices=["talker", "scribe", "observer"])
    args = parser.parse_args(argv)
    asyncio.run(play(args.url, args.code, args.name, args.role))


if __name__ == "__main__":
    main()
