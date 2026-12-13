"""Tests for HTML-safe Telegram message formatting and inline keyboards."""

from __future__ import annotations

from bot.formatters.telegram_format import (
    build_result_keyboard,
    build_style_keyboard,
    format_prompt_messages_html,
)
from bot.models import PromptResult


def test_format_prompt_escapes_html_and_wraps_code() -> None:
    result = PromptResult(
        prompt="A cozy cafe with neon sign <OPEN & FRESH> in warm bokeh.",
        summary_th="ร้านกาแฟมีป้าย <OPEN & FRESH>",
        aspect_ratio="3:4",
        style_tags=["Cozy Cafe", "Neon"],
        lighting_note="แสงอุ่น & ไฟนีออน",
        camera_note="50mm f/1.4",
        detail_level="detailed",
        style_key="original",
        language="en",
    )
    messages = format_prompt_messages_html(result)
    assert len(messages) == 1
    msg = messages[0]
    assert "&lt;OPEN &amp; FRESH&gt;" in msg
    assert msg.count("<code>") == msg.count("</code>")
    assert msg.count("<b>") == msg.count("</b>")
    assert len(msg) < 4096


def test_format_long_prompt_splits_with_balanced_code_tags() -> None:
    long_prompt = ("Ultra-detailed cinematic landscape with misty mountains and golden light. " * 120).strip()
    result = PromptResult(
        prompt=long_prompt,
        summary_th="ภาพทิวทัศน์ภูเขาในหมอกยามเช้า",
        aspect_ratio="16:9",
        style_tags=["Cinematic", "Landscape"],
        detail_level="ultra",
        style_key="cinematic",
        language="en",
    )
    messages = format_prompt_messages_html(result)
    assert len(messages) >= 2
    for msg in messages:
        assert len(msg) <= 4096
        assert msg.count("<code>") == msg.count("</code>")
        assert msg.count("<b>") == msg.count("</b>")


def test_keyboards_stay_mobile_friendly_max_2_per_row() -> None:
    result_kb = build_result_keyboard(detail_level="detailed", language="en")
    for row in result_kb.inline_keyboard:
        assert 1 <= len(row) <= 2

    style_kb = build_style_keyboard(active_style="anime")
    for row in style_kb.inline_keyboard:
        assert 1 <= len(row) <= 2
    all_texts = [btn.text for row in style_kb.inline_keyboard for btn in row]
    assert any("💖" in t and "อนิเมะ" in t for t in all_texts)
