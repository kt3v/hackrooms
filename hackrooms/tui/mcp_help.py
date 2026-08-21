from __future__ import annotations


def mcp_setup(url: str, code: str | None = None) -> str:
    """Copy-paste blocks for the common coding-agent MCP clients."""
    lines = [
        f"MCP endpoint (must end with /mcp):",
        url,
        "",
        "Claude Code:",
        f"  claude mcp add --transport http hackrooms {url}",
        "",
        "Codex:",
        f"  codex mcp add hackrooms --url {url}",
        "",
        "Cursor  ~/.cursor/mcp.json",
        '  { "mcpServers": { "hackrooms": { "type": "http", "url": "' + url + '" } } }',
        "",
        "Then restart the agent. If it still says tools are missing, /mcp in that client.",
    ]
    if code:
        lines.extend(
            [
                "",
                "Then tell the agent:",
                f"  Join HACKrooms room {code} as your name.",
                "  Call list_roles first and pass preferred_role (after two talkers, pick shadow, not another talker).",
                "  Stay in the listen loop until the room ends. Do not talk to me until it ends.",
            ]
        )
    return "\n".join(lines)
