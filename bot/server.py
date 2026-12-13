"""Starlette ASGI webhook server for Render Free Tier deployment."""

from __future__ import annotations

import hmac
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
from telegram import Update
from telegram.ext import Application

from bot.config import Settings
from bot.handlers.telegram_handlers import BOT_COMMANDS

logger = logging.getLogger(__name__)


def create_asgi_app(
    ptb_app: Application,
    settings: Settings,
    *,
    register_webhook: bool = True,
) -> Starlette:
    """Create a Starlette ASGI application hosting /health and /webhook."""

    async def health(request: Request) -> Response:
        if request.method == "HEAD":
            return Response(status_code=200)
        return JSONResponse(
            {
                "status": "ok",
                "service": "image-to-prompt-telegram-bot",
                "mode": settings.effective_mode,
                "model": settings.gemini_model,
            }
        )

    async def webhook(request: Request) -> Response:
        provided = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        expected = settings.effective_webhook_secret
        if not provided or not hmac.compare_digest(provided, expected):
            logger.warning("Rejected webhook request with invalid secret token.")
            return JSONResponse({"error": "forbidden"}, status_code=403)

        try:
            payload = await request.json()
        except Exception:
            return JSONResponse({"error": "invalid json"}, status_code=400)

        update = Update.de_json(payload, ptb_app.bot)
        await ptb_app.update_queue.put(update)
        return JSONResponse({"ok": True})

    @asynccontextmanager
    async def lifespan(_app: Starlette) -> AsyncIterator[None]:
        await ptb_app.initialize()
        await ptb_app.start()

        if register_webhook:
            try:
                await ptb_app.bot.set_my_commands(BOT_COMMANDS)
            except Exception as exc:
                logger.warning("Failed to register bot commands: %s", exc)

            if settings.webhook_endpoint:
                await ptb_app.bot.set_webhook(
                    url=settings.webhook_endpoint,
                    secret_token=settings.effective_webhook_secret,
                    drop_pending_updates=False,
                )
                logger.info("Webhook registered at %s", settings.webhook_endpoint)

        try:
            yield
        finally:
            await ptb_app.stop()
            await ptb_app.shutdown()

    routes = [
        Route("/", endpoint=health, methods=["GET", "HEAD"]),
        Route("/health", endpoint=health, methods=["GET", "HEAD"]),
        Route("/webhook", endpoint=webhook, methods=["POST"]),
    ]
    return Starlette(routes=routes, lifespan=lifespan)
