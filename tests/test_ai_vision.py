"""Tests for Gemini Vision 100% Thai 6-section prompt generation, prefix, and fallback."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from bot.ai.gemini_vision import GeminiVisionPromptGenerator, parse_prompt_response
from bot.ai.prompts import PROMPT_PREFIX, SYSTEM_INSTRUCTION, build_vision_user_prompt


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
        style_key="cinematic",
        custom_instruction="เปลี่ยนชุดเป็นสีแดง",
    )
    assert "ภาษาไทยล้วน" in prompt
    assert "6 หัวข้อ" in prompt
    assert "ภาพยนตร์ซีนีมาติก" in prompt
    assert "เปลี่ยนชุดเป็นสีแดง" in prompt
    assert "1. ลักษณะตัวแบบและการแต่งกาย" in SYSTEM_INSTRUCTION
    assert "6. สไตล์และคุณภาพของภาพ" in SYSTEM_INSTRUCTION


def test_parse_prompt_response_prepends_face_lock_prefix() -> None:
    payload = {
        "prompt": "1. ลักษณะตัวแบบและการแต่งกาย\nบุคคล: ชายหนุ่มชาวเอเชีย...",
        "summary_th": "คาเฟ่สไตล์ญี่ปุ่นมินิมอลยามเย็น",
    }
    raw = f"```json\n{json.dumps(payload, ensure_ascii=False)}\n```"
    result = parse_prompt_response(raw, model_used="gemini-4-hydrogen")
    assert result.prompt.startswith(PROMPT_PREFIX)
    assert payload["prompt"] in result.prompt
    assert result.summary_th == payload["summary_th"]
    assert result.model_used == "gemini-4-hydrogen"


def test_parse_prompt_response_does_not_duplicate_prefix() -> None:
    body = f"{PROMPT_PREFIX}\n\n1. ลักษณะตัวแบบและการแต่งกาย\nตัวแบบ: แมวส้มขนฟู"
    result = parse_prompt_response(body)
    assert result.prompt.count(PROMPT_PREFIX) == 1


@pytest.mark.asyncio
async def test_generator_falls_back_on_429() -> None:
    good_json = json.dumps(
        {
            "prompt": "1. ลักษณะตัวแบบและการแต่งกาย\nบุคคล: ชายหนุ่มในชุดลำลอง",
            "summary_th": "ภาพพอร์ตเทรตแสงธรรมชาติ",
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
    assert result.prompt.startswith(PROMPT_PREFIX)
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
    assert result.prompt.startswith(PROMPT_PREFIX)
    assert "แก้วกาแฟเซรามิก" in result.prompt
    assert fake_client.interactions.calls[0]["timeout"] == 15.0
