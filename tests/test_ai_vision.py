"""Tests for Gemini Vision 100% Thai 6-section prompt generation and fallback."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from bot.ai.gemini_vision import GeminiVisionPromptGenerator, parse_prompt_response
from bot.ai.prompts import SYSTEM_INSTRUCTION, build_vision_user_prompt


class _FakeInteractions:
    def __init__(self, responses: list[object]) -> None:
        self._responses = list(responses)
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        next_item = self._responses.pop(0)
        if isinstance(next_item, Exception):
            raise next_item
        return SimpleNamespace(output_text=next_item)


class _FakeGenAIClient:
    def __init__(self, responses: list[object]) -> None:
        self.interactions = _FakeInteractions(responses)


def test_build_vision_user_prompt_enforces_pure_thai_6_sections() -> None:
    prompt = build_vision_user_prompt(
        detail_level="ultra",
        style_key="cinematic",
        custom_instruction="เปลี่ยนชุดเป็นสีแดง",
    )
    assert "ภาษาไทยล้วน" in prompt
    assert "6 หัวข้อ" in prompt
    assert "ละเอียดมาก" in prompt
    assert "ภาพยนตร์ซีนีมาติก" in prompt
    assert "เปลี่ยนชุดเป็นสีแดง" in prompt
    assert "1. ลักษณะตัวแบบและการแต่งกาย" in SYSTEM_INSTRUCTION
    assert "6. สไตล์และคุณภาพของภาพ" in SYSTEM_INSTRUCTION


def test_parse_prompt_response_strips_code_fences() -> None:
    payload = {
        "prompt": "1. ลักษณะตัวแบบและการแต่งกาย\nบุคคล: ชายหนุ่มชาวเอเชีย...",
        "summary_th": "คาเฟ่สไตล์ญี่ปุ่นมินิมอลยามเย็น",
        "aspect_ratio": "3:4",
        "style_tags": ["ภาพสมจริง", "แสงยามเย็น", "มินิมอล"],
        "lighting_note": "แสงแดดยามเย็นส่องผ่านหน้าต่าง",
        "camera_note": "มุมระดับสายตา ระยะกลาง",
    }
    raw = f"```json\n{json.dumps(payload, ensure_ascii=False)}\n```"
    result = parse_prompt_response(raw, model_used="gemini-4-hydrogen")
    assert result.prompt == payload["prompt"]
    assert result.aspect_ratio == "3:4"
    assert result.style_tags == ["ภาพสมจริง", "แสงยามเย็น", "มินิมอล"]
    assert result.model_used == "gemini-4-hydrogen"


def test_parse_prompt_response_plain_text_fallback() -> None:
    result = parse_prompt_response("1. ลักษณะตัวแบบและการแต่งกาย\nตัวแบบ: แมวส้มขนฟู")
    assert "แมวส้มขนฟู" in result.prompt
    assert result.aspect_ratio == "1:1"


@pytest.mark.asyncio
async def test_generator_falls_back_on_429() -> None:
    good_json = json.dumps(
        {
            "prompt": "1. ลักษณะตัวแบบและการแต่งกาย\nบุคคล: ชายหนุ่มในชุดลำลอง",
            "summary_th": "ภาพพอร์ตเทรตแสงธรรมชาติ",
            "aspect_ratio": "4:5",
            "style_tags": ["ภาพสมจริง", "แสงธรรมชาติ"],
            "lighting_note": "แสงหน้าต่างนุ่มนวล",
            "camera_note": "ระยะใกล้ละลายฉากหลัง",
        },
        ensure_ascii=False,
    )
    fake_client = _FakeGenAIClient(
        [
            RuntimeError("429 RESOURCE_EXHAUSTED: quota exceeded"),
            good_json,
        ]
    )
    gen = GeminiVisionPromptGenerator(
        api_key="test-key",
        model_chain=("gemini-4-hydrogen", "gemini-3.5-flash-lite"),
        client=fake_client,
    )
    result = await gen.generate_prompt(b"\xff\xd8\xff\xe0fakejpeg", mime_type="image/jpeg")

    assert result.model_used == "gemini-3.5-flash-lite"
    assert result.aspect_ratio == "4:5"
    assert len(fake_client.interactions.calls) == 2
    assert fake_client.interactions.calls[0]["model"] == "gemini-4-hydrogen"
    assert fake_client.interactions.calls[1]["model"] == "gemini-3.5-flash-lite"
    assert fake_client.interactions.calls[0]["store"] is False
    assert fake_client.interactions.calls[0]["generation_config"] == {"thinking_level": "low"}
    assert fake_client.interactions.calls[0]["timeout"] == 25.0
    assert fake_client.interactions.calls[0]["response_format"]["mime_type"] == "application/json"


@pytest.mark.asyncio
async def test_generator_falls_back_on_timeout() -> None:
    good_json = json.dumps(
        {
            "prompt": "1. ลักษณะตัวแบบและการแต่งกาย\nวัตถุ: แก้วกาแฟเซรามิก",
            "summary_th": "ภาพตัวอย่าง",
            "aspect_ratio": "1:1",
            "style_tags": ["สตูดิโอ"],
            "lighting_note": "แสงนุ่ม",
            "camera_note": "ระดับสายตา",
        },
        ensure_ascii=False,
    )
    fake_client = _FakeGenAIClient([TimeoutError("request timed out"), good_json])
    gen = GeminiVisionPromptGenerator(
        api_key="test-key",
        model_chain=("gemini-4-hydrogen", "gemini-3.5-flash-lite"),
        client=fake_client,
        request_timeout_s=15.0,
    )
    result = await gen.generate_prompt(b"\xff\xd8\xff\xe0fakejpeg")
    assert result.model_used == "gemini-3.5-flash-lite"
    assert "แก้วกาแฟเซรามิก" in result.prompt
    assert fake_client.interactions.calls[0]["timeout"] == 15.0
