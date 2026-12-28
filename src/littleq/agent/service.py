import asyncio
import uuid
from collections.abc import AsyncIterator
from typing import Protocol

from littleq.protocol import (
    AgentState,
    Done,
    Emotion,
    Mood,
    ServerEvent,
    State,
    Token,
)


class AgentService(Protocol):
    def chat(self, session_id: str, text: str) -> AsyncIterator[ServerEvent]: ...


PLACEHOLDER_REPLY = (
    "你好，我是小Q。后端已经成功连通，目前还是占位 Agent，真正的对话能力马上就会接入。"
)


class PlaceholderAgent:
    """占位 Agent，后续由真实 Agent 循环替换。"""

    async def chat(self, session_id: str, text: str) -> AsyncIterator[ServerEvent]:
        yield State(session_id=session_id, state=AgentState.THINKING)
        yield Emotion(session_id=session_id, mood=Mood.CALM, energy=0.6, affinity=0.5)
        for chunk in _chunk_text(PLACEHOLDER_REPLY, 8):
            await asyncio.sleep(0)
            yield Token(session_id=session_id, text=chunk)
        yield State(session_id=session_id, state=AgentState.IDLE)
        yield Done(session_id=session_id, message_id=str(uuid.uuid4()))


def _chunk_text(text: str, size: int) -> list[str]:
    return [text[i : i + size] for i in range(0, len(text), size)]
