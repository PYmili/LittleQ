import secrets
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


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
