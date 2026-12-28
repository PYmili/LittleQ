import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from littleq.config import Settings
from littleq.emotion.state import EmotionState
from littleq.protocol import AgentState, Done, State, Token
from littleq.server.app import create_app

TEST_TOKEN = "test-token"


class StubAgent:
    """测试专用协议桩，不调用模型，用于验证连接/协议/静态资源。"""

    async def chat(
        self,
        session_id: str,
        text: str,
        confirm=None,
    ):
        yield State(session_id=session_id, state=AgentState.THINKING)
        yield EmotionState().to_event(session_id)
        yield Token(session_id=session_id, text=f"echo: {text}")
        yield State(session_id=session_id, state=AgentState.IDLE)
        yield Done(session_id=session_id, message_id="stub-message")


@pytest.fixture(autouse=True)
def disable_real_model_requests(monkeypatch):
    monkeypatch.setattr("pydantic_ai.models.ALLOW_MODEL_REQUESTS", False)


@pytest.fixture
def workdir() -> Iterator[Path]:
    with tempfile.TemporaryDirectory(prefix="littleq-test-") as path:
        yield Path(path)


@pytest.fixture
def settings(workdir: Path) -> Settings:
    return Settings(_env_file=None, auth_token=TEST_TOKEN, data_dir=workdir / "data")


@pytest.fixture
def client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings, agent=StubAgent()))
