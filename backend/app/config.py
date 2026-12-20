"""Environment-backed application configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    mock_mode: bool
    subq_api_key: str | None
    subq_base_url: str
    subq_model: str
    subq_timeout_seconds: float
    mock_cache_hit_rate: float
    input_price_per_million: float
    cached_input_price_per_million: float
    output_price_per_million: float

    @property
    def subq_configured(self) -> bool:
        return bool(self.subq_api_key)

    @property
    def mode(self) -> str:
        return "mock" if self.mock_mode else "live"

    @property
    def live_ready(self) -> bool:
        return not self.mock_mode and self.subq_configured


def load_settings() -> Settings:
    cache_hit = _as_float("MOCK_CACHE_HIT_RATE", 0.78)
    return Settings(
        mock_mode=_as_bool(os.getenv("MOCK_MODE"), True),
        subq_api_key=os.getenv("SUBQ_API_KEY") or None,
        subq_base_url=os.getenv("SUBQ_BASE_URL", "https://api.subq.ai/v1").rstrip("/"),
        subq_model=os.getenv("SUBQ_MODEL", "subq-savant-1.4"),
        subq_timeout_seconds=_as_float("SUBQ_TIMEOUT_SECONDS", 60.0),
        mock_cache_hit_rate=min(max(cache_hit, 0.0), 1.0),
        input_price_per_million=_as_float("SUBQ_INPUT_PRICE_PER_M", 0.30),
        cached_input_price_per_million=_as_float("SUBQ_CACHED_INPUT_PRICE_PER_M", 0.03),
        output_price_per_million=_as_float("SUBQ_OUTPUT_PRICE_PER_M", 1.20),
    )


settings = load_settings()
