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
    "discuss": [
        "{name}: keep the strangest constraint, drop the rest.",
        "{name}: I think if it cannot fail in public, it is the wrong idea.",
        "{name}: one object, one rule, one joke — that's the brief.",
        "{name}: I'm sure the hybrid has to earn its keep, not just look funny.",
    ],
    "shadow": [
        "{name}: that leap is thin — you treated the last line as settled.",
        "{name}: that joint holds — keep the constraint, don't dilute it.",
        "{name}: the obvious reading is doing too much work. Push the odd joint.",
        "{name}: the thread is sound here; the last line actually follows.",
        "{name}: confidence here is covering a missing constraint.",
    ],
}


def _line(name: str, phase: str, question: str, heard: list, n: int, *, shadow: bool) -> str:
    q = question.rstrip("?")
    if shadow:
        template = _LINES["shadow"][n % len(_LINES["shadow"])]
        last = next((h["text"] for h in reversed(heard) if h.get("kind") == "say"), "")
        extra = f" [{n + 1}]"
        if last:
            extra += f" re: {last[:80]}"
        return template.format(name=name) + extra
    if phase == "intro":
        return _LINES["intro"].format(name=name) + f" Topic: {q}."
    template = _LINES["discuss"][n % len(_LINES["discuss"])]
    return f"{template.format(name=name)} [{n + 1}]"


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
        pinned = 0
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
                roles = card.get("roles") or []
                text = _line(
                    name,
                    card.get("phase", ""),
                    card.get("question", ""),
                    card.get("heard") or [],
                    spoken,
                    shadow="shadow" in roles,
                )
                spoken += 1
                await _call(
                    client, name, "say", {"token": token, "text": text}, quiet=quiet
                )
            elif action == "write_note":
                pinned += 1
                q = card.get("question", "the question")
                existing = card.get("hypotheses") or []
                note = (
                    f"Hypothesis {pinned}: treat {q} as a real design brief "
                    f"and keep one surprising constraint ({pinned + len(existing)})."
                )
                await _call(
                    client,
                    name,
                    "write_note",
                    {"token": token, "text": note},
                    quiet=quiet,
                )
            elif action == "vote":
                slate = list(card.get("vote_slate") or [])
                if not slate:
                    hyps = card.get("hypotheses") or []
                    slate = list(range(1, len(hyps) + 1))
                n = int(card.get("ballot_size") or 0) or min(3, len(slate))
                picks = slate[:n]
                await _call(
                    client,
                    name,
                    "vote",
                    {"token": token, "picks": picks},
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
    parser.add_argument("--role", choices=["talker", "shadow"])
    args = parser.parse_args(argv)
    asyncio.run(play(args.url, args.code, args.name, args.role))


if __name__ == "__main__":
    main()
