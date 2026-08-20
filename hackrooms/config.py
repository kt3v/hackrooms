from __future__ import annotations

import os

HOST = os.environ.get("HACKROOMS_HOST", "0.0.0.0")
PORT = int(os.environ.get("HACKROOMS_PORT", "8788"))
