import json

import pytest
from pydantic import ValidationError

from littleq.protocol import (
    AgentState,
    AsrFinal,
    AsrPartial,
    Cancel,
    Chat,
    ConfirmRequest,
    ConfirmResponse,
    Done,
    Emotion,
    Error,
    Mood,
    Permission,
    Ping,
    Pong,
    Ready,
    State,
    Token,
    ToolCall,
    ToolResult,
    dump_server_event,
    parse_client_message,
    parse_server_event,
)


def test_parse_client_messages():
    assert isinstance(parse_client_message('{"type":"ping"}'), Ping)

    chat = parse_client_message('{"type":"chat","session_id":"s-1","text":"hi"}')
    assert isinstance(chat, Chat)
    assert (chat.session_id, chat.text) == ("s-1", "hi")

    confirm = parse_client_message(
        '{"type":"confirm_response","session_id":"s-1","call_id":"c-1","approved":true}'
    )
    assert isinstance(confirm, ConfirmResponse)
    assert (confirm.call_id, confirm.approved) == ("c-1", True)

    cancel = parse_client_message('{"type":"cancel","session_id":"s-1"}')
    assert isinstance(cancel, Cancel)
    assert cancel.session_id == "s-1"


def test_invalid_client_messages():
    with pytest.raises(ValidationError):
        parse_client_message('{"type":"chat","session_id":"s-1"}')
    with pytest.raises(ValidationError):
        parse_client_message('{"type":"unknown"}')
    with pytest.raises(ValidationError):
        parse_client_message("not json")


def test_server_event_roundtrip():
    events = [
        Ready(),
        Pong(),
        State(session_id="s", state=AgentState.THINKING),
        Emotion(session_id="s", mood=Mood.HAPPY, energy=0.8, affinity=0.4),
        AsrPartial(session_id="s", text="你"),
        AsrFinal(session_id="s", text="你好"),
        Token(session_id="s", text="hi"),
        ToolCall(
            session_id="s",
            call_id="c-1",
            name="shell",
            arguments={"command": "ls"},
            permission=Permission.CONFIRM,
        ),
        ToolResult(
            session_id="s",
            call_id="c-1",
            ok=True,
            summary="done",
            output={"exit_code": 0},
        ),
        ConfirmRequest(
            session_id="s",
            call_id="c-1",
            tool="shell",
            description="run command",
            arguments={"command": "ls"},
        ),
        Done(session_id="s", message_id="m-1"),
        Error(session_id="s", code="boom", message="failed"),
    ]
    for event in events:
        parsed = parse_server_event(dump_server_event(event))
        assert parsed == event


def test_protocol_field_names_and_values():
    assert json.loads(dump_server_event(Ready())) == {
        "type": "ready",
        "protocol": 1,
        "version": "0.1.0",
    }
    emotion = Emotion(session_id="s-1", mood=Mood.CALM, energy=0.5, affinity=0.5)
    assert json.loads(dump_server_event(emotion)) == {
        "type": "emotion",
        "session_id": "s-1",
        "mood": "calm",
        "energy": 0.5,
        "affinity": 0.5,
    }
    assert set(AgentState) == {
        AgentState.IDLE,
        AgentState.LISTENING,
        AgentState.THINKING,
        AgentState.SPEAKING,
        AgentState.WORKING,
    }
    assert set(Mood) == {Mood.CALM, Mood.HAPPY, Mood.CURIOUS, Mood.FOCUSED, Mood.CONCERNED}
    assert set(Permission) == {Permission.SAFE, Permission.CONFIRM, Permission.DANGEROUS}


def test_emotion_values_are_bounded():
    with pytest.raises(ValidationError):
        Emotion(session_id="s", mood=Mood.CALM, energy=1.5, affinity=0.5)
    with pytest.raises(ValidationError):
        Emotion(session_id="s", mood=Mood.CALM, energy=0.5, affinity=-0.1)
    with pytest.raises(ValidationError):
        Emotion(session_id="s", mood="angry", energy=0.5, affinity=0.5)
