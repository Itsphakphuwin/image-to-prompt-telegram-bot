"""Application configuration loaded from environment variables."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from dotenv import load_dotenv

DEFAULT_MODEL_CHAIN: tuple[str, ...] = (
    "gemini-4-hydrogen",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
)


def _derive_webhook_secret(bot_token: str) -> str:
    """Deterministically derive a Telegram-safe webhook secret token."""
    digest = hashlib.sha256(f"img2prompt-webhook:{bot_token}".encode("utf-8")).hexdigest()
    return digest[:48]


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings for the Telegram bot and ASGI server."""

    telegram_bot_token: str
    gemini_api_key: str
    gemini_model: str = "gemini-4-hydrogen"
    bot_mode: str = "auto"  # auto | webhook | polling
    webhook_url: str = ""
    webhook_secret: str = ""
    host: str = "0.0.0.0"
    port: int = 8080
    max_image_bytes: int = 15 * 1024 * 1024  # 15 MB
    log_level: str = "INFO"

    @property
    def effective_mode(self) -> str:
        mode = self.bot_mode.strip().lower()
        if mode in {"webhook", "polling"}:
            return mode
        return "webhook" if self.webhook_url else "polling"

    @property
    def effective_webhook_secret(self) -> str:
        if self.webhook_secret:
            return self.webhook_secret
        return _derive_webhook_secret(self.telegram_bot_token)

    @property
    def webhook_endpoint(self) -> str:
        base = self.webhook_url.rstrip("/")
        if not base:
            return ""
        if base.endswith("/webhook"):
            return base
        return f"{base}/webhook"

    @property
    def model_chain(self) -> tuple[str, ...]:
        primary = self.gemini_model.strip() or DEFAULT_MODEL_CHAIN[0]
        ordered = [primary]
        for candidate in DEFAULT_MODEL_CHAIN:
            if candidate not in ordered:
                ordered.append(candidate)
        return tuple(ordered)


def load_settings() -> Settings:
    """Load settings from `.env` (if present) and process environment."""
    load_dotenv()

    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen").strip() or "gemini-4-hydrogen"
    bot_mode = os.getenv("BOT_MODE", "auto").strip().lower() or "auto"

    webhook_url = (
        os.getenv("WEBHOOK_URL", "").strip()
        or os.getenv("RENDER_EXTERNAL_URL", "").strip()
    )
    webhook_secret = os.getenv("WEBHOOK_SECRET", "").strip()
    host = os.getenv("HOST", "0.0.0.0").strip() or "0.0.0.0"

    port_raw = os.getenv("PORT", "8080").strip() or "8080"
    try:
        port = int(port_raw)
    except ValueError:
        port = 8080

    max_mb_raw = os.getenv("MAX_IMAGE_MB", "15").strip() or "15"
    try:
        max_image_bytes = max(1, int(max_mb_raw)) * 1024 * 1024
    except ValueError:
        max_image_bytes = 15 * 1024 * 1024

    log_level = os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO"

    return Settings(
        telegram_bot_token=bot_token,
        gemini_api_key=gemini_key,
        gemini_model=gemini_model,
        bot_mode=bot_mode,
        webhook_url=webhook_url,
        webhook_secret=webhook_secret,
        host=host,
        port=port,
        max_image_bytes=max_image_bytes,
        log_level=log_level,
    )
