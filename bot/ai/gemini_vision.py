"""Gemini Vision provider using the Google GenAI Interactions API."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
import time
from typing import Any

from google import genai

from bot.ai.prompts import (
    PROMPT_RESPONSE_SCHEMA,
    SYSTEM_INSTRUCTION,
    build_vision_user_prompt,
)
from bot.config import DEFAULT_MODEL_CHAIN
from bot.models import PromptResult

logger = logging.getLogger(__name__)

_CODE_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.IGNORECASE)
_VALID_RATIOS = {"1:1", "3:4", "4:3", "9:16", "16:9", "2:3", "3:2", "4:5", "5:4"}
DEFAULT_REQUEST_TIMEOUT_S = 25.0


def _strip_code_fences(raw: str) -> str:
    return _CODE_FENCE_RE.sub("", raw.strip()).strip()


def _is_retryable_503(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "503" in msg or "unavailable" in msg or "high demand" in msg or "overloaded" in msg


def _should_fallback(exc: Exception) -> bool:
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        return True
    msg = str(exc).lower()
    keywords = (
        "429",
        "resource_exhausted",
        "quota",
        "rate limit",
        "500",
        "502",
        "503",
        "504",
        "deadline_exceeded",
        "timed out",
        "timeout",
        "unavailable",
        "overloaded",
        "404",
        "not_found",
        "not found",
        "deprecated",
        "unsupported model",
    )
    return any(k in msg for k in keywords)


def parse_prompt_response(
    raw_text: str,
    *,
    model_used: str = "",
    detail_level: str = "detailed",
    style_key: str = "original",
    language: str = "en",
    custom_instruction: str = "",
) -> PromptResult:
    """Parse Gemini JSON output defensively with graceful plain-text fallback."""
    cleaned = _strip_code_fences(raw_text)
    if not cleaned:
        raise ValueError("AI returned an empty response.")

    data: dict[str, Any] | None = None
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            data = parsed
    except json.JSONDecodeError:
        # Attempt to salvage embedded JSON object if surrounded by extra text.
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
                if isinstance(parsed, dict):
                    data = parsed
            except json.JSONDecodeError:
                data = None

    if data is None:
        return PromptResult(
            prompt=cleaned,
            summary_th="วิเคราะห์ภาพและสร้าง Prompt เรียบร้อยแล้ว",
            aspect_ratio="1:1",
            style_tags=[],
            lighting_note="",
            camera_note="",
            model_used=model_used,
            detail_level=detail_level,
            style_key=style_key,
            language=language,
            custom_instruction=custom_instruction,
        )

    prompt_text = str(data.get("prompt") or "").strip()
    if not prompt_text:
        raise ValueError("AI JSON response did not contain a 'prompt' field.")

    summary_th = str(data.get("summary_th") or "วิเคราะห์ภาพและสร้าง Prompt เรียบร้อยแล้ว").strip()
    raw_ratio = str(data.get("aspect_ratio") or "1:1").strip()
    aspect_ratio = raw_ratio if raw_ratio in _VALID_RATIOS else "1:1"

    raw_tags = data.get("style_tags") or []
    style_tags = [str(tag).strip() for tag in raw_tags if str(tag).strip()][:5]

    lighting_note = str(data.get("lighting_note") or "").strip()
    camera_note = str(data.get("camera_note") or "").strip()

    return PromptResult(
        prompt=prompt_text,
        summary_th=summary_th,
        aspect_ratio=aspect_ratio,
        style_tags=style_tags,
        lighting_note=lighting_note,
        camera_note=camera_note,
        model_used=model_used,
        detail_level=detail_level,
        style_key=style_key,
        language=language,
        custom_instruction=custom_instruction,
    )


class GeminiVisionPromptGenerator:
    """Async wrapper around google-genai Interactions API with model fallback."""

    def __init__(
        self,
        api_key: str,
        model_chain: tuple[str, ...] = DEFAULT_MODEL_CHAIN,
        client: Any | None = None,
        request_timeout_s: float = DEFAULT_REQUEST_TIMEOUT_S,
    ) -> None:
        if not api_key and client is None:
            raise ValueError("GEMINI_API_KEY is required.")
        self._client = client if client is not None else genai.Client(api_key=api_key)
        self._model_chain = model_chain or DEFAULT_MODEL_CHAIN
        self._request_timeout_s = max(5.0, float(request_timeout_s))

    def _call_model_sync(
        self,
        model_name: str,
        user_prompt: str,
        image_b64: str,
        mime_type: str,
    ) -> str:
        interaction = self._client.interactions.create(
            model=model_name,
            system_instruction=SYSTEM_INSTRUCTION,
            input=[
                {"type": "text", "text": user_prompt},
                {
                    "type": "image",
                    "data": image_b64,
                    "mime_type": mime_type,
                },
            ],
            generation_config={"thinking_level": "low"},
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": PROMPT_RESPONSE_SCHEMA,
            },
            store=False,
            timeout=self._request_timeout_s,
        )
        return (interaction.output_text or "").strip()

    async def _invoke_with_timeout(
        self,
        model_name: str,
        user_prompt: str,
        image_b64: str,
        mime_type: str,
    ) -> str:
        started = time.monotonic()
        raw_text = await asyncio.wait_for(
            asyncio.to_thread(
                self._call_model_sync,
                model_name,
                user_prompt,
                image_b64,
                mime_type,
            ),
            timeout=self._request_timeout_s + 5.0,
        )
        logger.info("Gemini %s responded in %.2fs", model_name, time.monotonic() - started)
        return raw_text

    async def generate_prompt(
        self,
        image_bytes: bytes,
        *,
        mime_type: str = "image/jpeg",
        detail_level: str = "detailed",
        style_key: str = "original",
        language: str = "en",
        custom_instruction: str = "",
    ) -> PromptResult:
        """Analyze an image and return a structured PromptResult."""
        if not image_bytes:
            raise ValueError("Image data is empty.")

        image_b64 = base64.b64encode(image_bytes).decode("utf-8")
        user_prompt = build_vision_user_prompt(
            detail_level=detail_level,
            style_key=style_key,
            language=language,
            custom_instruction=custom_instruction,
        )
        effective_mime = mime_type or "image/jpeg"

        last_error: Exception | None = None
        for idx, model_name in enumerate(self._model_chain):
            try:
                raw_text = await self._invoke_with_timeout(
                    model_name,
                    user_prompt,
                    image_b64,
                    effective_mime,
                )
                return parse_prompt_response(
                    raw_text,
                    model_used=model_name,
                    detail_level=detail_level,
                    style_key=style_key,
                    language=language,
                    custom_instruction=custom_instruction,
                )
            except Exception as exc:
                last_error = exc
                if _is_retryable_503(exc):
                    logger.warning("Transient 503 on %s, retrying once in 1.5s...", model_name)
                    await asyncio.sleep(1.5)
                    try:
                        raw_text = await self._invoke_with_timeout(
                            model_name,
                            user_prompt,
                            image_b64,
                            effective_mime,
                        )
                        return parse_prompt_response(
                            raw_text,
                            model_used=model_name,
                            detail_level=detail_level,
                            style_key=style_key,
                            language=language,
                            custom_instruction=custom_instruction,
                        )
                    except Exception as retry_exc:
                        last_error = retry_exc

                has_next = idx + 1 < len(self._model_chain)
                if has_next and _should_fallback(last_error):
                    logger.warning(
                        "Model %s failed (%s); falling back to %s",
                        model_name,
                        last_error,
                        self._model_chain[idx + 1],
                    )
                    continue
                raise

        assert last_error is not None
        raise last_error
