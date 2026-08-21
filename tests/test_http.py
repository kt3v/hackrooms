from __future__ import annotations

from starlette.testclient import TestClient

from hackrooms.server import create_app


def test_http_create_snapshot_and_index():
    runtime = create_app()
    with TestClient(runtime.app) as client:
        created = client.post("/api/rooms", json={"question": "What is a hybrid?"})
        assert created.status_code == 200
        data = created.json()
        assert data["ok"] is True
        code = data["code"]
        snap = client.get(f"/api/rooms/{code}")
        assert snap.status_code == 200
        body = snap.json()
        assert body["question"] == "What is a hybrid?"
        assert body["phase"] == "waiting"
        assert body["time_left_sec"] == 480
        custom = client.post(
            "/api/rooms",
            json={"question": "Short hybrid?", "duration_sec": 90},
        )
        assert custom.status_code == 200
        custom_code = custom.json()["code"]
        assert custom.json()["duration_sec"] == 90
        custom_snap = client.get(f"/api/rooms/{custom_code}")
        assert custom_snap.json()["time_left_sec"] == 90
        bad = client.post(
            "/api/rooms",
            json={"question": "Too short?", "duration_sec": 10},
        )
        assert bad.status_code == 400
        page = client.get("/")
        assert page.status_code == 200
        assert b"HACKrooms" in page.content
        assert b'id="notebook"' in page.content
        assert b'id="duration"' in page.content
        assert b"ln.roles" in page.content
        assert b"script.scrollTop = script.scrollHeight" in page.content
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["ok"] is True
        assert health.json()["mcp"].endswith("/mcp")
        assert "join_room" in health.json()["tools"]
        assert "vote" in health.json()["tools"]
        missing = client.get("/api/rooms/NOPE-00")
        assert missing.status_code == 404


def test_mcp_initialize_does_not_reject_odd_host():
    """Agents often send Host=testserver / Origin=null. Local mode must not 421."""
    runtime = create_app()
    headers = {
        "content-type": "application/json",
        "accept": "application/json, text/event-stream",
        "origin": "null",
    }
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "agent", "version": "0"},
        },
    }
    with TestClient(runtime.app) as client:
        res = client.post("/mcp", json=body, headers=headers)
        assert res.status_code == 200, res.text
        assert b"create_room" in res.content or b"tools" in res.content
