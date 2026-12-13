"""Tests for SessionStore LRU behavior and Telegram handlers."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot.config import Settings
from bot.handlers.telegram_handlers import BotHandlers
from bot.models import PromptResult
from bot.state import SessionStore


class _FakeGenerator:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def generate_prompt(self, image_bytes: bytes, **kwargs) -> PromptResult:
        self.calls.append({"image_bytes": image_bytes, **kwargs})
        return PromptResult(
            prompt="A photorealistic studio shot of a ceramic matcha cup on oak wood.",
            summary_th="แก้วมัทฉะเซรามิกบนโต๊ะไม้โอ๊ค",
            aspect_ratio="4:5",
            style_tags=["Studio", "Minimalist"],
            lighting_note="แสงนุ่มจากด้านข้าง",
            camera_note="85mm Macro",
            detail_level=kwargs.get("detail_level", "detailed"),
            style_key=kwargs.get("style_key", "original"),
            language=kwargs.get("language", "en"),
            custom_instruction=kwargs.get("custom_instruction", ""),
        )


def test_session_store_lru_eviction() -> None:
    store = SessionStore(max_users=2)
    store.set_image(1, b"img1")
    store.set_image(2, b"img2")
    # Access user 1 so user 2 becomes oldest
    assert store.get(1).image_bytes == b"img1"
    store.set_image(3, b"img3")

    assert store.get(1).has_image is True
    assert store.get(3).has_image is True
    # User 2 was evicted -> fresh empty session
    assert store.get(2).has_image is False


@pytest.mark.asyncio
async def test_handle_photo_and_followup_text() -> None:
    settings = Settings(telegram_bot_token="123:ABC", gemini_api_key="test")
    gen = _FakeGenerator()
    sessions = SessionStore(max_users=10)
    handlers = BotHandlers(settings=settings, generator=gen, sessions=sessions)

    status_msg = SimpleNamespace(edit_text=AsyncMock())
    tg_file = SimpleNamespace(download_as_bytearray=AsyncMock(return_value=bytearray(b"jpegdata")))
    photo = SimpleNamespace(file_size=1024, get_file=AsyncMock(return_value=tg_file))
    message = SimpleNamespace(
        chat_id=99,
        photo=[photo],
        document=None,
        caption="เปลี่ยนพื้นหลังเป็นคาเฟ่",
        reply_text=AsyncMock(return_value=status_msg),
    )
    update = SimpleNamespace(
        message=message,
        effective_user=SimpleNamespace(id=42),
        effective_chat=SimpleNamespace(id=99),
    )
    context = SimpleNamespace(bot=SimpleNamespace(send_chat_action=AsyncMock(), send_message=AsyncMock()))

    await handlers.handle_image(update, context)

    assert len(gen.calls) == 1
    assert gen.calls[0]["custom_instruction"] == "เปลี่ยนพื้นหลังเป็นคาเฟ่"
    status_msg.edit_text.assert_awaited_once()
    assert sessions.get(42).has_image is True

    # Follow-up text should refine the same image without re-uploading
    followup_status = SimpleNamespace(edit_text=AsyncMock())
    followup_msg = SimpleNamespace(
        chat_id=99,
        text="ทำให้เป็นฉากกลางคืน",
        reply_text=AsyncMock(return_value=followup_status),
    )
    followup_update = SimpleNamespace(
        message=followup_msg,
        effective_user=SimpleNamespace(id=42),
        effective_chat=SimpleNamespace(id=99),
    )
    await handlers.handle_followup_text(followup_update, context)

    assert len(gen.calls) == 2
    assert gen.calls[1]["custom_instruction"] == "ทำให้เป็นฉากกลางคืน"
    followup_status.edit_text.assert_awaited_once()


@pytest.mark.asyncio
async def test_callback_switches_language_and_regenerates() -> None:
    settings = Settings(telegram_bot_token="123:ABC", gemini_api_key="test")
    gen = _FakeGenerator()
    sessions = SessionStore(max_users=10)
    sessions.set_image(42, b"pngdata", mime_type="image/png")
    handlers = BotHandlers(settings=settings, generator=gen, sessions=sessions)

    status_msg = SimpleNamespace(edit_text=AsyncMock())
    query_msg = SimpleNamespace(chat_id=99, reply_text=AsyncMock(return_value=status_msg))
    query = SimpleNamespace(
        data="lang:th",
        answer=AsyncMock(),
        message=query_msg,
        edit_message_reply_markup=AsyncMock(),
    )
    update = SimpleNamespace(
        callback_query=query,
        effective_user=SimpleNamespace(id=42),
    )
    context = SimpleNamespace(bot=SimpleNamespace(send_message=AsyncMock()))

    await handlers.handle_callback(update, context)

    assert len(gen.calls) == 1
    assert gen.calls[0]["language"] == "th"
    assert gen.calls[0]["mime_type"] == "image/png"
    status_msg.edit_text.assert_awaited_once()
