import os
import tomllib
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

LIMIT = 25 * 1024**2


def bounded(data: bytes) -> bytes:
    if len(data) > LIMIT:
        raise ValueError("25 MiB limit exceeded")
    return data


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", case_sensitive=True)
    GEMINI_API_KEY: str = Field("", repr=False)
    GROQ_API_KEY: str = Field("", repr=False)
    OPENROUTER_API_KEY: str = Field("", repr=False)
    OLLAMA_BASE_URL: str = ""
    TELEGRAM_BOT_TOKEN: str = Field("", repr=False)
    TELEGRAM_CHAT_ID: str = Field("", repr=False)

    @classmethod
    def load(cls, path: Path = Path(".streamlit/secrets.toml")) -> "Settings":
        raw: dict[str, Any] = (
            tomllib.loads(path.read_text("utf8")) if path.exists() else {}
        )
        return cls(
            **{
                k: str(os.environ.get(k, raw.get(k, ""))).strip()
                for k in cls.model_fields
            }
        )
