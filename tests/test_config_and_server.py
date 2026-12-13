"""Tests for Settings auto-detection and Starlette ASGI /health & /webhook routes."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from starlette.testclient import TestClient

from bot.config import Settings, load_settings
from bot.server import create_asgi_app


def test_settings_auto_detects_render_webhook(monkeypatch) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:TOKEN")
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaTest")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://my-bot.onrender.com")
    monkeypatch.delenv("WEBHOOK_URL", raising=False)
    monkeypatch.setenv("PORT", "10000")

    settings = load_settings()
    assert settings.effective_mode == "webhook"
    assert settings.webhook_endpoint == "https://my-bot.onrender.com/webhook"
    assert settings.port == 10000
    assert len(settings.effective_webhook_secret) == 48


def test_settings_defaults_to_polling_locally(monkeypatch) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:TOKEN")
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaTest")
    monkeypatch.delenv("WEBHOOK_URL", raising=False)
    monkeypatch.delenv("RENDER_EXTERNAL_URL", raising=False)

    settings = load_settings()
    assert settings.effective_mode == "polling"


def test_asgi_health_and_webhook_secret_validation() -> None:
    settings = Settings(
        telegram_bot_token="123:TOKEN",
        gemini_api_key="AIzaTest",
        webhook_url="https://example.onrender.com",
        webhook_secret="super-secret-token",
    )

    queue: asyncio.Queue = asyncio.Queue()
    fake_ptb = SimpleNamespace(
        bot=SimpleNamespace(
            set_my_commands=AsyncMock(),
            set_webhook=AsyncMock(),
        ),
        update_queue=queue,
        initialize=AsyncMock(),
        start=AsyncMock(),
        stop=AsyncMock(),
        shutdown=AsyncMock(),
    )

    app = create_asgi_app(fake_ptb, settings, register_webhook=False)
    with TestClient(app) as client:
        r_health = client.get("/health")
        assert r_health.status_code == 200
        assert r_health.json()["status"] == "ok"

        r_head = client.head("/health")
        assert r_head.status_code == 200

        # Missing or wrong secret -> 403
        r_forbidden = client.post("/webhook", json={"update_id": 1})
        assert r_forbidden.status_code == 403

        r_wrong = client.post(
            "/webhook",
            json={"update_id": 1},
            headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
        )
        assert r_wrong.status_code == 403

        # Correct secret -> 200 and enqueues update
        r_ok = client.post(
            "/webhook",
            json={"update_id": 999},
            headers={"X-Telegram-Bot-Api-Secret-Token": "super-secret-token"},
        )
        assert r_ok.status_code == 200
        assert r_ok.json() == {"ok": True}
        assert queue.qsize() == 1
