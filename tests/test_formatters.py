"""Tests for HTML-safe Telegram message formatting and inline keyboards (pure Thai)."""

from __future__ import annotations

from bot.formatters.telegram_format import (
    build_result_keyboard,
    build_style_keyboard,
    format_prompt_messages_html,
)
from bot.models import PromptResult


def test_format_prompt_escapes_html_and_wraps_code() -> None:
    result = PromptResult(
        prompt="1. ลักษณะตัวแบบและการแต่งกาย\nป้ายร้าน <เปิดบริการ & กาแฟสด> ในโทนอุ่น",
        summary_th="ร้านกาแฟมีป้าย <เปิดบริการ & กาแฟสด>",
        aspect_ratio="3:4",
        style_tags=["คาเฟ่อบอุ่น", "แสงนีออน"],
        lighting_note="แสงอุ่น & ไฟนีออน",
        camera_note="ระยะกลาง ละลายฉากหลัง",
        detail_level="detailed",
        style_key="original",
    )
    messages = format_prompt_messages_html(result)
    assert len(messages) == 1
    msg = messages[0]
    assert "&lt;เปิดบริการ &amp; กาแฟสด&gt;" in msg
    assert msg.count("<code>") == msg.count("</code>")
    assert msg.count("<b>") == msg.count("</b>")
    assert len(msg) < 4096


def test_format_long_prompt_splits_with_balanced_code_tags() -> None:
    long_prompt = ("1. ลักษณะตัวแบบและการแต่งกาย\nรายละเอียดแสงเงาและพื้นผิวสมจริงคมชัดมาก " * 140).strip()
    result = PromptResult(
        prompt=long_prompt,
        summary_th="ภาพทิวทัศน์ภูเขาในหมอกยามเช้า",
        aspect_ratio="16:9",
        style_tags=["ภาพยนตร์", "ทิวทัศน์"],
        detail_level="ultra",
        style_key="cinematic",
    )
    messages = format_prompt_messages_html(result)
    assert len(messages) >= 2
    for msg in messages:
        assert len(msg) <= 4096
        assert msg.count("<code>") == msg.count("</code>")
        assert msg.count("<b>") == msg.count("</b>")


def test_keyboards_stay_mobile_friendly_and_have_no_english_toggle() -> None:
    result_kb = build_result_keyboard(detail_level="detailed")
    for row in result_kb.inline_keyboard:
        assert 1 <= len(row) <= 2
    all_callbacks = [btn.callback_data for row in result_kb.inline_keyboard for btn in row]
    assert not any(cb and cb.startswith("lang:") for cb in all_callbacks)

    style_kb = build_style_keyboard(active_style="anime")
    for row in style_kb.inline_keyboard:
        assert 1 <= len(row) <= 2
    all_texts = [btn.text for row in style_kb.inline_keyboard for btn in row]
    assert any("💖" in t and "อนิเมะ" in t for t in all_texts)
