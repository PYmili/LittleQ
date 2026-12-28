import pytest
from starlette.websockets import WebSocketDisconnect

TEST_TOKEN = "test-token"


def _receive_until_done(websocket) -> list[dict]:
    events = []
    while True:
        event = websocket.receive_json()
        events.append(event)
        if event["type"] == "done":
            return events


def test_ws_rejects_wrong_token(client):
    with client.websocket_connect("/ws?token=wrong") as websocket:
        with pytest.raises(WebSocketDisconnect) as exc_info:
            websocket.receive_json()
    assert exc_info.value.code == 4401


def test_ws_rejects_missing_token(client):
    with client.websocket_connect("/ws") as websocket:
        with pytest.raises(WebSocketDisconnect) as exc_info:
            websocket.receive_json()
    assert exc_info.value.code == 4401


def test_ws_ready_and_ping(client):
    with client.websocket_connect(f"/ws?token={TEST_TOKEN}") as websocket:
        assert websocket.receive_json() == {"type": "ready", "protocol": 1, "version": "0.1.0"}
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_ws_chat_event_sequence(client):
    with client.websocket_connect(f"/ws?token={TEST_TOKEN}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "你好"})
        events = _receive_until_done(websocket)

    types = [event["type"] for event in events]
    assert types[0] == "state"
    assert events[0]["state"] == "thinking"
    assert types[1] == "emotion"
    assert events[1]["mood"] == "calm"
    assert events[1]["energy"] == 0.6
    assert events[1]["affinity"] == 0.5
    assert types[-2:] == ["state", "done"]
    assert events[-2]["state"] == "idle"
    assert events[-1]["message_id"]
    assert all(event["session_id"] == "s-1" for event in events)
    assert "token" in types

    tokens = [event["text"] for event in events if event["type"] == "token"]
    assert "".join(tokens).strip()


def test_ws_unknown_message_returns_error_without_closing(client):
    with client.websocket_connect(f"/ws?token={TEST_TOKEN}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "mystery", "session_id": "s-1"})
        error = websocket.receive_json()
        assert error["type"] == "error"
        assert error["code"] == "unsupported_message"
        assert error["session_id"] == "s-1"

        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_ws_invalid_message_returns_error_without_closing(client):
    with client.websocket_connect(f"/ws?token={TEST_TOKEN}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1"})
        error = websocket.receive_json()
        assert error["type"] == "error"
        assert error["code"] == "invalid_message"

        websocket.send_text("not json")
        error = websocket.receive_json()
        assert error["type"] == "error"
        assert error["code"] == "invalid_message"

        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_ws_confirm_response_is_accepted(client):
    with client.websocket_connect(f"/ws?token={TEST_TOKEN}") as websocket:
        websocket.receive_json()
        websocket.send_json(
            {
                "type": "confirm_response",
                "session_id": "s-1",
                "call_id": "c-1",
                "approved": True,
            }
        )
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_ws_cancel_returns_idle_and_done(client):
    with client.websocket_connect(f"/ws?token={TEST_TOKEN}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "cancel", "session_id": "s-1"})
        state = websocket.receive_json()
        done = websocket.receive_json()
        assert state == {"type": "state", "session_id": "s-1", "state": "idle"}
        assert done["type"] == "done"
        assert done["session_id"] == "s-1"
        assert done["message_id"]
