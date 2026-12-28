import asyncio

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from littleq.protocol import AgentState, Done, State, Token
from littleq.server.app import create_app


class EndlessAgent:
    async def chat(self, session_id: str, text: str, confirm=None):
        yield State(session_id=session_id, state=AgentState.THINKING)
        index = 0
        while True:
            await asyncio.sleep(0.01)
            yield Token(session_id=session_id, text=f"{text}-{index}")
            index += 1


class FailingAgent:
    async def chat(self, session_id: str, text: str, confirm=None):
        yield State(session_id=session_id, state=AgentState.THINKING)
        raise RuntimeError("boom")


class ConfirmingAgent:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str, dict]] = []

    async def chat(self, session_id: str, text: str, confirm=None):
        yield State(session_id=session_id, state=AgentState.THINKING)
        approved = await confirm("call-1", "delegate_task", "run task", {"worker": "fake"})
        self.calls.append(("delegate_task", "run task", str(approved), {"worker": "fake"}))
        yield Token(session_id=session_id, text=f"approved={approved}")
        yield State(session_id=session_id, state=AgentState.IDLE)
        yield Done(session_id=session_id, message_id="m-1")


def _receive_until(websocket, event_type: str) -> list[dict]:
    events = []
    while True:
        event = websocket.receive_json()
        events.append(event)
        if event["type"] == event_type:
            return events


def _receive_until_done(websocket, session_id: str) -> list[dict]:
    events = []
    while True:
        event = websocket.receive_json()
        events.append(event)
        if event["type"] == "done" and event["session_id"] == session_id:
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


def test_ws_ready_and_ping(client, settings):
    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        assert websocket.receive_json() == {"type": "ready", "protocol": 1, "version": "0.1.0"}
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_ws_chat_event_sequence(client, settings):
    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "你好"})
        events = _receive_until_done(websocket, "s-1")

    types = [event["type"] for event in events]
    assert types[0] == "state"
    assert events[0]["state"] == "thinking"
    assert types[1] == "emotion"
    assert events[1]["mood"] == "calm"
    assert events[1]["energy"] == 0.5
    assert events[1]["affinity"] == 0.5
    assert types[-2:] == ["state", "done"]
    assert events[-2]["state"] == "idle"
    assert events[-1]["message_id"]
    assert all(event["session_id"] == "s-1" for event in events)
    assert "token" in types

    tokens = [event["text"] for event in events if event["type"] == "token"]
    assert "".join(tokens).strip()


def test_ws_unknown_message_returns_error_without_closing(client, settings):
    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "mystery", "session_id": "s-1"})
        error = websocket.receive_json()
        assert error["type"] == "error"
        assert error["code"] == "unsupported_message"
        assert error["session_id"] == "s-1"

        websocket.send_json({"type": []})
        error = websocket.receive_json()
        assert error == {
            "type": "error",
            "code": "unsupported_message",
            "message": "unsupported message type: list",
        }

        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_ws_invalid_message_returns_error_without_closing(client, settings):
    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1"})
        error = websocket.receive_json()
        assert error["type"] == "error"
        assert error["code"] == "invalid_message"

        websocket.send_text("not json")
        error = websocket.receive_json()
        assert error["type"] == "error"
        assert error["code"] == "invalid_message"

        websocket.send_bytes(b"\x00\x01")
        error = websocket.receive_json()
        assert error == {
            "type": "error",
            "code": "invalid_message",
            "message": "text frame required",
        }

        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_ws_confirm_response_is_accepted(client, settings):
    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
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


def test_ws_cancel_on_idle_session_only_returns_idle(client, settings):
    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "cancel", "session_id": "s-1"})
        assert websocket.receive_json() == {
            "type": "state",
            "session_id": "s-1",
            "state": "idle",
        }
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_ws_cancel_interrupts_active_chat(settings):
    client = TestClient(create_app(settings, agent=EndlessAgent()))
    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "first"})
        events = _receive_until(websocket, "token")
        websocket.send_json({"type": "cancel", "session_id": "s-1"})
        events += _receive_until(websocket, "error")

        assert events[-2] == {"type": "state", "session_id": "s-1", "state": "idle"}
        assert events[-1]["code"] == "cancelled"
        assert events[-1]["session_id"] == "s-1"
        assert all(
            event.get("text", "").startswith("first-")
            for event in events
            if event["type"] == "token"
        )

        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_ws_new_chat_replaces_active_turn(settings):
    client = TestClient(create_app(settings, agent=EndlessAgent()))
    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "first"})
        events = _receive_until(websocket, "token")
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "second"})

        while True:
            event = websocket.receive_json()
            events.append(event)
            if event["type"] == "token" and event["text"].startswith("second-"):
                break

        cancelled_index = next(
            index
            for index, event in enumerate(events)
            if event["type"] == "error" and event["code"] == "cancelled"
        )
        assert events[cancelled_index - 1] == {
            "type": "state",
            "session_id": "s-1",
            "state": "idle",
        }
        new_thinking_index = next(
            index
            for index, event in enumerate(events[cancelled_index + 1 :], start=cancelled_index + 1)
            if event["type"] == "state" and event["state"] == "thinking"
        )
        assert new_thinking_index > cancelled_index
        assert any(
            event["type"] == "token" and event["text"].startswith("second-")
            for event in events[new_thinking_index:]
        )
        assert not any(
            event["type"] == "token" and event["text"].startswith("first-")
            for event in events[new_thinking_index:]
        )


def test_ws_agent_failure_sends_idle_and_error_without_closing(settings):
    client = TestClient(create_app(settings, agent=FailingAgent()))
    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "hi"})
        events = _receive_until(websocket, "error")

        assert [event["type"] for event in events] == ["state", "state", "error"]
        assert events[0]["state"] == "thinking"
        assert events[1] == {"type": "state", "session_id": "s-1", "state": "idle"}
        assert events[2]["code"] == "internal_error"
        assert events[2]["message"] == "boom"

        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_ws_confirm_flow_approves(settings):
    agent = ConfirmingAgent()
    client = TestClient(create_app(settings, agent=agent))
    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "go"})
        assert websocket.receive_json() == {
            "type": "state",
            "session_id": "s-1",
            "state": "thinking",
        }
        request = websocket.receive_json()
        assert request == {
            "type": "confirm_request",
            "session_id": "s-1",
            "call_id": "call-1",
            "tool": "delegate_task",
            "description": "run task",
            "arguments": {"worker": "fake"},
        }
        websocket.send_json(
            {
                "type": "confirm_response",
                "session_id": "s-1",
                "call_id": "call-1",
                "approved": True,
            }
        )
        assert websocket.receive_json() == {
            "type": "token",
            "session_id": "s-1",
            "text": "approved=True",
        }
        assert websocket.receive_json() == {"type": "state", "session_id": "s-1", "state": "idle"}
        assert websocket.receive_json()["type"] == "done"
    assert agent.calls == [("delegate_task", "run task", "True", {"worker": "fake"})]


def test_ws_confirm_response_must_match_session(settings):
    client = TestClient(create_app(settings, agent=ConfirmingAgent()))
    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "go"})
        websocket.receive_json()
        websocket.receive_json()

        websocket.send_json(
            {
                "type": "confirm_response",
                "session_id": "s-2",
                "call_id": "call-1",
                "approved": True,
            }
        )
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}

        websocket.send_json(
            {
                "type": "confirm_response",
                "session_id": "s-1",
                "call_id": "call-1",
                "approved": False,
            }
        )
        assert websocket.receive_json()["text"] == "approved=False"
        assert websocket.receive_json()["state"] == "idle"
        assert websocket.receive_json()["type"] == "done"


def test_ws_cancel_while_waiting_confirmation(settings):
    client = TestClient(create_app(settings, agent=ConfirmingAgent()))
    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "go"})
        websocket.receive_json()
        websocket.receive_json()

        websocket.send_json({"type": "cancel", "session_id": "s-1"})
        state = websocket.receive_json()
        error = websocket.receive_json()
        assert state == {"type": "state", "session_id": "s-1", "state": "idle"}
        assert error["type"] == "error"
        assert error["code"] == "cancelled"

        websocket.send_json(
            {
                "type": "confirm_response",
                "session_id": "s-1",
                "call_id": "call-1",
                "approved": True,
            }
        )
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}
