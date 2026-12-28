import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from littleq.config import Settings
from littleq.server.app import create_app

TEST_TOKEN = "test-token"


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
    return TestClient(create_app(settings))
