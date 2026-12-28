from pathlib import Path

import pytest
from pydantic import ValidationError

from littleq.config import Settings


def test_settings_defaults(monkeypatch):
    monkeypatch.delenv("LITTLEQ_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("LITTLEQ_DATA_DIR", raising=False)
    monkeypatch.delenv("LITTLEQ_HOST", raising=False)
    monkeypatch.delenv("LITTLEQ_PORT", raising=False)

    settings = Settings(_env_file=None)

    assert settings.host == "127.0.0.1"
    assert settings.port == 8765
    assert settings.ai_base_url == "https://api.deepseek.com/v1"
    assert settings.ai_model == "deepseek-chat"
    assert settings.log_level == "INFO"
    assert settings.auth_token
    assert settings.token == settings.auth_token
    assert settings.data_dir == Path.home() / ".littleq"


def test_settings_keeps_explicit_token_and_expands_path(monkeypatch):
    monkeypatch.delenv("LITTLEQ_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("LITTLEQ_DATA_DIR", raising=False)

    settings = Settings(_env_file=None, auth_token="fixed-token", data_dir="~/custom-littleq")

    assert settings.token == "fixed-token"
    assert settings.data_dir == Path.home() / "custom-littleq"


def test_settings_reads_env_prefix(monkeypatch):
    monkeypatch.setenv("LITTLEQ_HOST", "127.0.0.1")
    monkeypatch.setenv("LITTLEQ_PORT", "9000")
    monkeypatch.setenv("LITTLEQ_AUTH_TOKEN", "env-token")
    monkeypatch.setenv("LITTLEQ_LOG_LEVEL", "DEBUG")

    settings = Settings(_env_file=None)

    assert settings.port == 9000
    assert settings.token == "env-token"
    assert settings.log_level == "DEBUG"


def test_settings_rejects_non_loopback_host():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, host="0.0.0.0")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, host="192.168.1.10")
