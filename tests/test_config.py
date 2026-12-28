from pathlib import Path

import pytest
from pydantic import ValidationError

from littleq.config import DEFAULT_AGENT_MAX_REQUESTS, Settings, parse_mcp_args


def test_settings_defaults(monkeypatch):
    for name in (
        "LITTLEQ_AUTH_TOKEN",
        "LITTLEQ_DATA_DIR",
        "LITTLEQ_HOST",
        "LITTLEQ_PORT",
        "LITTLEQ_AI_API_KEY",
        "LITTLEQ_AI_BASE_URL",
        "LITTLEQ_AI_MODEL",
        "LITTLEQ_AGENT_MAX_REQUESTS",
        "LITTLEQ_LOG_LEVEL",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = Settings(_env_file=None)

    assert settings.host == "127.0.0.1"
    assert settings.port == 8765
    assert settings.ai_base_url == "https://api.deepseek.com/v1"
    assert settings.ai_model == "deepseek-chat"
    assert settings.agent_max_requests == DEFAULT_AGENT_MAX_REQUESTS == 120
    assert settings.agent_max_requests > 50
    assert settings.log_level == "INFO"
    assert settings.auth_token
    assert settings.token == settings.auth_token
    assert settings.data_dir == Path.home() / ".littleq"
    assert settings.chrome_devtools_mcp_enabled is True
    assert settings.chrome_devtools_mcp_command == "npx"
    assert "chrome-devtools-mcp@latest" in settings.chrome_devtools_mcp_args
    assert not hasattr(settings, "agent_mode")


def test_settings_keeps_explicit_token_and_expands_path(monkeypatch):
    monkeypatch.delenv("LITTLEQ_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("LITTLEQ_DATA_DIR", raising=False)

    settings = Settings(_env_file=None, auth_token="fixed-token", data_dir="~/custom-littleq")

    assert settings.token == "fixed-token"
    assert settings.data_dir == Path.home() / "custom-littleq"


def test_settings_reads_env_prefix(monkeypatch):
    for name in (
        "LITTLEQ_AUTH_TOKEN",
        "LITTLEQ_DATA_DIR",
        "LITTLEQ_AI_API_KEY",
        "LITTLEQ_AI_BASE_URL",
        "LITTLEQ_AI_MODEL",
    ):
        monkeypatch.delenv(name, raising=False)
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


def test_should_configure_agent_max_requests_and_reject_non_positive(monkeypatch):
    monkeypatch.setenv("LITTLEQ_AGENT_MAX_REQUESTS", "250")
    assert Settings(_env_file=None).agent_max_requests == 250
    with pytest.raises(ValidationError):
        Settings(_env_file=None, agent_max_requests=0)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, agent_max_requests=-1)


def test_parse_mcp_args_splits_defaults_and_preserves_windows_paths():
    assert parse_mcp_args("") == ()
    assert parse_mcp_args("-y chrome-devtools-mcp@latest --headless --isolated") == (
        "-y",
        "chrome-devtools-mcp@latest",
        "--headless",
        "--isolated",
    )
    parsed = parse_mcp_args('--userDataDir "C:\\Users\\me\\data"')
    assert parsed[0] == "--userDataDir"
    assert parsed[1] == "C:\\Users\\me\\data"
