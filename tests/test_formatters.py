"""Tests for HTML-safe Telegram message formatting and inline keyboards (pure Thai, heart theme)."""

from __future__ import annotations

from bot.formatters.telegram_format import (
    build_detail_keyboard,
    build_result_keyboard,
    build_style_keyboard,
    format_prompt_messages_html,
)
from bot.models import PromptResult


def test_format_prompt_omits_extra_metadata_and_escapes_html() -> None:
    result = PromptResult(
        prompt="1. ลักษณะตัวแบบและการแต่งกาย\nป้ายร้าน <เปิดบริการ & กาแฟสด> ในโทนอุ่น",
        summary_th="ร้านกาแฟมีป้าย <เปิดบริการ & กาแฟสด>",
        detail_level="detailed",
        style_key="original",
    )
    messages = format_prompt_messages_html(result)
    assert len(messages) == 1
    msg = messages[0]
    assert "&lt;เปิดบริการ &amp; กาแฟสด&gt;" in msg
    assert "สัดส่วนแนะนำ" not in msg
    assert "มุมกล้อง:" not in msg
    assert "แสงและบรรยากาศ:" not in msg
    assert "โทน/สไตล์:" not in msg
    assert msg.count("<code>") == msg.count("</code>")
    assert msg.count("<b>") == msg.count("</b>")
    assert len(msg) < 4096


def test_format_long_prompt_splits_with_balanced_code_tags() -> None:
    long_prompt = ("1. ลักษณะตัวแบบและการแต่งกาย\nรายละเอียดแสงเงาและพื้นผิวสมจริงคมชัดมาก " * 140).strip()
    result = PromptResult(
        prompt=long_prompt,
        summary_th="ภาพทิวทัศน์ภูเขาในหมอกยามเช้า",
        detail_level="ultra",
        style_key="cinematic",
    )
    messages = format_prompt_messages_html(result)
    assert len(messages) >= 2
    for msg in messages:
        assert len(msg) <= 4096
        assert msg.count("<code>") == msg.count("</code>")
        assert msg.count("<b>") == msg.count("</b>")


def test_keyboards_have_no_concise_or_english_and_use_hearts() -> None:
    result_kb = build_result_keyboard(detail_level="detailed")
    for row in result_kb.inline_keyboard:
        assert 1 <= len(row) <= 2
    all_callbacks = [btn.callback_data for row in result_kb.inline_keyboard for btn in row]
    assert not any(cb and cb.startswith("lang:") for cb in all_callbacks)
    assert "detail:concise" not in all_callbacks

    detail_kb = build_detail_keyboard(active_detail="detailed")
    detail_callbacks = [btn.callback_data for row in detail_kb.inline_keyboard for btn in row]
    assert "set_detail:concise" not in detail_callbacks

    style_kb = build_style_keyboard(active_style="anime")
    for row in style_kb.inline_keyboard:
        assert 1 <= len(row) <= 2
    all_texts = [btn.text for row in style_kb.inline_keyboard for btn in row]
    assert any("💖" in t and "อนิเมะ" in t for t in all_texts)
