"""Entry point supporting both Render Webhook mode and local Polling mode."""

from __future__ import annotations

import logging
import sys

import uvicorn
from telegram.ext import Application

from bot.ai.gemini_vision import GeminiVisionPromptGenerator
from bot.config import Settings, load_settings
from bot.handlers.telegram_handlers import BOT_COMMANDS, BotHandlers, register_handlers
from bot.server import create_asgi_app
from bot.state import SessionStore


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        stream=sys.stdout,
    )


def build_application(settings: Settings, *, use_updater: bool) -> Application:
    """Wire dependencies and construct the python-telegram-bot Application."""
    if not settings.telegram_bot_token:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN environment variable.")
    if not settings.gemini_api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

    builder = Application.builder().token(settings.telegram_bot_token).concurrent_updates(True)
    if not use_updater:
        builder = builder.updater(None)
    ptb_app = builder.build()

    generator = GeminiVisionPromptGenerator(
        api_key=settings.gemini_api_key,
        model_chain=settings.model_chain,
    )
    sessions = SessionStore(max_users=100)
    handlers = BotHandlers(settings=settings, generator=generator, sessions=sessions)
    register_handlers(ptb_app, handlers)
    return ptb_app


async def _post_init_polling(ptb_app: Application) -> None:
    await ptb_app.bot.set_my_commands(BOT_COMMANDS)


def main() -> None:
    settings = load_settings()
    _configure_logging(settings.log_level)
    logger = logging.getLogger(__name__)

    mode = settings.effective_mode
    logger.info(
        "Starting Image-to-Prompt Bot in %s mode (primary model: %s)",
        mode,
        settings.gemini_model,
    )

    if mode == "webhook":
        ptb_app = build_application(settings, use_updater=False)
        asgi_app = create_asgi_app(ptb_app, settings)
        uvicorn.run(
            asgi_app,
            host=settings.host,
            port=settings.port,
            log_level=settings.log_level.lower(),
        )
    else:
        ptb_app = build_application(settings, use_updater=True)
        ptb_app.post_init = _post_init_polling
        ptb_app.run_polling(drop_pending_updates=False)


if __name__ == "__main__":
    main()
