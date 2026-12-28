from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, TypeAdapter

from littleq import __version__

PROTOCOL_VERSION = 1


class AgentState(StrEnum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"
    WORKING = "working"


class Mood(StrEnum):
    CALM = "calm"
    HAPPY = "happy"
    CURIOUS = "curious"
    FOCUSED = "focused"
    CONCERNED = "concerned"


class Permission(StrEnum):
    SAFE = "safe"
    CONFIRM = "confirm"
    DANGEROUS = "dangerous"


class Ping(BaseModel):
    type: Literal["ping"] = "ping"


class Chat(BaseModel):
    type: Literal["chat"] = "chat"
    session_id: str
    text: str


class ConfirmResponse(BaseModel):
    type: Literal["confirm_response"] = "confirm_response"
    session_id: str
    call_id: str
    approved: bool


class Cancel(BaseModel):
    type: Literal["cancel"] = "cancel"
    session_id: str


class Ready(BaseModel):
    type: Literal["ready"] = "ready"
    protocol: int = PROTOCOL_VERSION
    version: str = __version__


class Pong(BaseModel):
    type: Literal["pong"] = "pong"


class State(BaseModel):
    type: Literal["state"] = "state"
    session_id: str
    state: AgentState


class Emotion(BaseModel):
    type: Literal["emotion"] = "emotion"
    session_id: str
    mood: Mood
    energy: float = Field(ge=0.0, le=1.0)
    affinity: float = Field(ge=0.0, le=1.0)


class AsrPartial(BaseModel):
    type: Literal["asr_partial"] = "asr_partial"
    session_id: str
    text: str


class AsrFinal(BaseModel):
    type: Literal["asr_final"] = "asr_final"
    session_id: str
    text: str


class Token(BaseModel):
    type: Literal["token"] = "token"
    session_id: str
    text: str


class ToolCall(BaseModel):
    type: Literal["tool_call"] = "tool_call"
    session_id: str
    call_id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    permission: Permission


class ToolResult(BaseModel):
    type: Literal["tool_result"] = "tool_result"
    session_id: str
    call_id: str
    ok: bool
    summary: str
    output: Any = None


class ConfirmRequest(BaseModel):
    type: Literal["confirm_request"] = "confirm_request"
    session_id: str
    call_id: str
    tool: str
    description: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class Done(BaseModel):
    type: Literal["done"] = "done"
    session_id: str
    message_id: str


class Error(BaseModel):
    type: Literal["error"] = "error"
    session_id: str | None = None
    code: str
    message: str


type ClientMessage = Annotated[
    Ping | Chat | ConfirmResponse | Cancel,
    Field(discriminator="type"),
]

type ServerEvent = Annotated[
    Ready
    | Pong
    | State
    | Emotion
    | AsrPartial
    | AsrFinal
    | Token
    | ToolCall
    | ToolResult
    | ConfirmRequest
    | Done
    | Error,
    Field(discriminator="type"),
]

_client_adapter: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)
_server_adapter: TypeAdapter[ServerEvent] = TypeAdapter(ServerEvent)


def parse_client_message(raw: str | bytes) -> ClientMessage:
    return _client_adapter.validate_json(raw)


def parse_server_event(raw: str | bytes) -> ServerEvent:
    return _server_adapter.validate_json(raw)


def dump_server_event(event: ServerEvent) -> str:
    return event.model_dump_json(exclude_none=True)
