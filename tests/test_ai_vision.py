"""Tests for Gemini Vision prompt generation, JSON parsing, and model fallback."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from bot.ai.gemini_vision import GeminiVisionPromptGenerator, parse_prompt_response
from bot.ai.prompts import build_vision_user_prompt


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


def test_build_vision_user_prompt_includes_options() -> None:
    prompt = build_vision_user_prompt(
        detail_level="ultra",
        style_key="cinematic",
        language="th",
        custom_instruction="เปลี่ยนชุดเป็นสีแดง",
    )
    assert "ultra" in prompt
    assert "cinematic" in prompt
    assert "Thai" in prompt
    assert "เปลี่ยนชุดเป็นสีแดง" in prompt


def test_parse_prompt_response_strips_code_fences() -> None:
    payload = {
        "prompt": "A serene minimalist Japanese cafe interior at golden hour...",
        "summary_th": "คาเฟ่สไตล์ญี่ปุ่นมินิมอลยามเย็น",
        "aspect_ratio": "3:4",
        "style_tags": ["Minimalist", "Golden Hour", "Editorial"],
        "lighting_note": "แสงแดดยามเย็นส่องผ่านหน้าต่าง",
        "camera_note": "มุมระดับสายตา 35mm ชัดลึกปานกลาง",
    }
    raw = f"```json\n{json.dumps(payload, ensure_ascii=False)}\n```"
    result = parse_prompt_response(raw, model_used="gemini-4-hydrogen")
    assert result.prompt == payload["prompt"]
    assert result.aspect_ratio == "3:4"
    assert result.style_tags == ["Minimalist", "Golden Hour", "Editorial"]
    assert result.model_used == "gemini-4-hydrogen"


def test_parse_prompt_response_plain_text_fallback() -> None:
    result = parse_prompt_response("A hyper-detailed cyberpunk alley in rain.")
    assert result.prompt == "A hyper-detailed cyberpunk alley in rain."
    assert result.aspect_ratio == "1:1"


@pytest.mark.asyncio
async def test_generator_falls_back_on_429() -> None:
    good_json = json.dumps(
        {
            "prompt": "Detailed editorial portrait in soft window light.",
            "summary_th": "ภาพพอร์ตเทรตแสงธรรมชาติ",
            "aspect_ratio": "4:5",
            "style_tags": ["Portrait", "Natural Light"],
            "lighting_note": "แสงหน้าต่างนุ่มนวล",
            "camera_note": "85mm f/1.8 ละลายหลัง",
        }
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
            "prompt": "Fast fallback prompt.",
            "summary_th": "ภาพตัวอย่าง",
            "aspect_ratio": "1:1",
            "style_tags": ["Studio"],
            "lighting_note": "แสงนุ่ม",
            "camera_note": "50mm",
        }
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
    assert result.prompt == "Fast fallback prompt."
    assert fake_client.interactions.calls[0]["timeout"] == 15.0

