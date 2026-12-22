"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

VALID_PROVIDER_MODES = frozenset({"mock", "official"})


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Immutable runtime configuration for the PPOB & Game ID server."""

    host: str = "127.0.0.1"
    port: int = 8000
    provider_mode: str = "mock"
    webhook_secret: str = "dev-webhook-secret-change-me"
    db_path: str = ":memory:"
    ppob_username: str = ""
    ppob_api_key: str = ""
    ppob_base_url: str = "https://api.digiflazz.com/v1"
    webhook_tolerance_seconds: int = 300

    def __post_init__(self) -> None:
        if self.provider_mode not in VALID_PROVIDER_MODES:
            allowed = ", ".join(sorted(VALID_PROVIDER_MODES))
            raise ValueError(
                f"Invalid provider_mode {self.provider_mode!r}; expected one of: {allowed}"
            )
        if not (0 <= self.port <= 65535):
            raise ValueError(f"Port must be between 0 and 65535, got {self.port}")
        if self.webhook_tolerance_seconds < 0:
            raise ValueError("webhook_tolerance_seconds must be non-negative")


def load_config(env: Mapping[str, str] | None = None) -> AppConfig:
    """Build an ``AppConfig`` from environment variables (defaults to ``os.environ``)."""
    source = os.environ if env is None else env
    return AppConfig(
        host=source.get("PPOB_HOST", "127.0.0.1").strip() or "127.0.0.1",
        port=int(source.get("PPOB_PORT", "8000")),
        provider_mode=source.get("PPOB_PROVIDER", "mock").strip().lower(),
        webhook_secret=source.get("PPOB_WEBHOOK_SECRET", "dev-webhook-secret-change-me"),
        db_path=source.get("PPOB_DB_PATH", ":memory:").strip() or ":memory:",
        ppob_username=source.get("PPOB_USERNAME", "").strip(),
        ppob_api_key=source.get("PPOB_API_KEY", "").strip(),
        ppob_base_url=source.get("PPOB_BASE_URL", "https://api.digiflazz.com/v1").strip(),
        webhook_tolerance_seconds=int(source.get("PPOB_WEBHOOK_TOLERANCE_SECONDS", "300")),
    )
