"""Runtime configuration, read once from environment variables.

Every setting has a safe default so the app starts with only the values in `.env.example`
(and with none at all). Secrets are held here but never logged: see `Settings.safe_dict`.
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

LLM_PROVIDERS = ("mock", "replay", "anthropic", "openai", "gemini", "ollama")

# code/src/backend/config.py -> parents[2] == code/
CODE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = CODE_DIR / "data"

_SECRET_FIELDS = ("anthropic_api_key", "openai_api_key", "gemini_api_key")


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from exc


@dataclass(frozen=True)
class Settings:
    app_port: int = 8080
    log_level: str = "INFO"
    db_path: str = "var/swarm.db"
    data_dir: Path = DATA_DIR
    llm_provider: str = "mock"
    llm_model: str = ""
    anthropic_api_key: str = field(default="", repr=False)
    openai_api_key: str = field(default="", repr=False)
    gemini_api_key: str = field(default="", repr=False)
    ollama_base_url: str = "http://localhost:11434"
    llm_max_calls_per_swarm: int = 20
    llm_max_tokens_per_swarm: int = 20000

    @classmethod
    def from_env(cls) -> "Settings":
        provider = os.environ.get("LLM_PROVIDER", "mock").strip().lower() or "mock"
        if provider not in LLM_PROVIDERS:
            raise ValueError(f"LLM_PROVIDER must be one of {LLM_PROVIDERS}, got {provider!r}")
        return cls(
            app_port=_int("APP_PORT", 8080),
            log_level=os.environ.get("LOG_LEVEL", "INFO").strip().upper() or "INFO",
            db_path=os.environ.get("DB_PATH", "var/swarm.db").strip() or "var/swarm.db",
            data_dir=Path(os.environ.get("DATA_DIR", "").strip() or DATA_DIR),
            llm_provider=provider,
            llm_model=os.environ.get("LLM_MODEL", "").strip(),
            anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", "").strip(),
            openai_api_key=os.environ.get("OPENAI_API_KEY", "").strip(),
            gemini_api_key=os.environ.get("GEMINI_API_KEY", "").strip(),
            ollama_base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434").strip(),
            llm_max_calls_per_swarm=_int("LLM_MAX_CALLS_PER_SWARM", 20),
            llm_max_tokens_per_swarm=_int("LLM_MAX_TOKENS_PER_SWARM", 20000),
        )

    def safe_dict(self) -> dict:
        """Settings with secrets masked, safe to log or show in the UI."""
        out = asdict(self)
        out["data_dir"] = str(self.data_dir)
        for key in _SECRET_FIELDS:
            out[key] = "***set***" if out[key] else ""
        return out


def get_settings() -> Settings:
    return Settings.from_env()
