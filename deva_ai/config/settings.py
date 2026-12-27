
"""Central configuration for DEVA AI.

Reads values from environment variables (loaded from .env when running locally)
and falls back to st.secrets (used on Streamlit Community Cloud).
Every other module imports `settings` from here; nothing else reads os.environ.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _get(key: str, default: str | None = None) -> str | None:
    """Return a config value from env vars first, then st.secrets, else default."""
    value = os.getenv(key)
    if value:
        return value
    try:
        import streamlit as st

        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return default


@dataclass(frozen=True)
class Settings:
    # LLM
    nvidia_api_key: str | None
    model: str
    fallback_model: str
    llm_enable_thinking: bool
    llm_base_url: str
    llm_temperature: float
    llm_timeout_s: int
    llm_max_retries: int
    llm_max_tokens: int

    # Data limits
    max_upload_mb: int
    max_rows_full: int
    chart_sample_rows: int
    model_sample_rows: int

    # Runtime
    workspace_dir: Path
    log_level: str

    @property
    def has_llm(self) -> bool:
        """True when an API key is configured; otherwise the app runs in fallback mode."""
        return bool(self.nvidia_api_key)


def load_settings() -> Settings:
    return Settings(
        nvidia_api_key=_get("NVIDIA_NIM_API_KEY"),
        model=_get(
            "MODEL",
            "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
        ),
        fallback_model=_get("FALLBACK_MODEL", ""),
        llm_enable_thinking=_get(
            "LLM_ENABLE_THINKING", "false"
        ).lower() == "true",
        llm_base_url=_get(
            "LLM_BASE_URL",
            "https://integrate.api.nvidia.com/v1",
        ),
        llm_temperature=float(_get("LLM_TEMPERATURE", "0.3")),
        llm_timeout_s=int(_get("LLM_TIMEOUT_S", "90")),
        llm_max_retries=int(_get("LLM_MAX_RETRIES", "2")),
        llm_max_tokens=int(_get("LLM_MAX_TOKENS", "2048")),
        max_upload_mb=int(_get("MAX_UPLOAD_MB", "50")),
        max_rows_full=int(_get("MAX_ROWS_FULL", "500000")),
        chart_sample_rows=int(_get("CHART_SAMPLE_ROWS", "50000")),
        model_sample_rows=int(_get("MODEL_SAMPLE_ROWS", "20000")),
        workspace_dir=Path(
            _get("WORKSPACE_DIR", str(PROJECT_ROOT / "workspace"))
        ),
        log_level=_get("LOG_LEVEL", "INFO").upper(),
    )


settings = load_settings()
