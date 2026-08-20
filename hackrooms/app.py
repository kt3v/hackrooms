from __future__ import annotations

from hackrooms.cli import main
from hackrooms.server import create_app

_runtime = create_app(announce=True)
director = _runtime.director
mcp = _runtime.mcp
app = _runtime.app

__all__ = ["app", "director", "main", "mcp"]
