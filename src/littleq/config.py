import os
import secrets
import shlex
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
DEFAULT_AGENT_MAX_REQUESTS = 120


def parse_mcp_args(value: str) -> tuple[str, ...]:
    """按当前平台规则拆分 MCP 启动参数（Windows 保留反斜杠路径并剥离外层引号）。"""
    if not value.strip():
        return ()
    posix = os.name != "nt"
    lexer = shlex.shlex(value, posix=posix)
    lexer.whitespace_split = True
    lexer.commenters = ""
    tokens = list(lexer)
    if not posix:
        tokens = [
            token[1:-1]
            if len(token) >= 2 and token[0] == token[-1] and token[0] in {"'", '"'}
            else token
            for token in tokens
        ]
    return tuple(tokens)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="LITTLEQ_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = "127.0.0.1"
    port: int = 8765
    auth_token: str = ""
    data_dir: Path = Path("~/.littleq")
    ai_api_key: str = ""
    ai_base_url: str = "https://api.deepseek.com/v1"
    ai_model: str = "deepseek-chat"
    agent_max_requests: int = Field(default=DEFAULT_AGENT_MAX_REQUESTS, gt=0)
    worker_timeout_seconds: int = Field(default=600, gt=0)
    max_worker_tasks: int = Field(default=4, gt=0)
    max_output_chars: int = Field(default=8000, gt=0)
    claude_permission_mode: Literal[
        "acceptEdits",
        "auto",
        "bypassPermissions",
        "manual",
        "dontAsk",
        "plan",
    ] = "acceptEdits"
    claude_max_budget_usd: float = Field(default=5.0, ge=0)
    chrome_devtools_mcp_enabled: bool = True
    chrome_devtools_mcp_command: str = "npx"
    chrome_devtools_mcp_args: str = "-y chrome-devtools-mcp@latest --headless --isolated"
    log_level: str = "INFO"

    @field_validator("host", mode="after")
    @classmethod
    def _require_loopback(cls, value: str) -> str:
        if value not in LOOPBACK_HOSTS:
            raise ValueError(f"host must be loopback ({', '.join(sorted(LOOPBACK_HOSTS))})")
        return value

    @field_validator("auth_token", mode="after")
    @classmethod
    def _generate_token(cls, value: str) -> str:
        return value or secrets.token_urlsafe(24)

    @field_validator("data_dir", mode="after")
    @classmethod
    def _expand_data_dir(cls, value: Path) -> Path:
        return value.expanduser()

    @property
    def token(self) -> str:
        return self.auth_token

    @property
    def memory_db_path(self) -> Path:
        return self.data_dir / "memory.db"
