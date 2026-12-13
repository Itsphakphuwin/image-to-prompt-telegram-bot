"""Prompt engineering templates and JSON schema for Gemini Vision."""

from __future__ import annotations

from bot.models import DETAIL_PRESETS, STYLE_PRESETS

SYSTEM_INSTRUCTION = """You are an elite Visual Prompt Engineer specializing in reverse-engineering reference images into universal, ready-to-use text-to-image prompts for modern AI image generators (Gemini / Imagen, Flux, GPT Image, Midjourney).

Core Rules:
1. Write the `prompt` field as a DIRECT, READY-TO-PASTE generation prompt. NEVER start with meta-phrases like "This image shows...", "A prompt for...", or "Recreate this image...".
2. Write in vivid, natural, cohesive descriptive prose (not messy comma-separated keyword spam).
3. Carefully observe and encode every key visual element from the image:
   - Subject & Action: appearance, pose, expression, gaze, clothing fabrics/colors/fit, accessories, props, or product shape/material/finish.
   - Composition & Camera: shot size (close-up, medium, full-body, wide), camera angle (eye-level, low-angle, overhead/flat-lay), framing, depth of field / bokeh, lens look (e.g., 35mm, 85mm portrait, macro).
   - Lighting & Shadows: light source, direction, softness/hardness, highlights, rim light, reflections, atmospheric haze, time of day.
   - Environment & Background: foreground, midground, background elements, surface textures, architectural or natural details.
   - Color Palette & Medium: dominant and accent hues, color grading, artistic medium (candid photography, editorial studio shot, 3D render, anime illustration, watercolor, etc.), texture and finish.
   - Visible Text: if the image contains readable text, signage, or packaging typography, describe its exact wording, placement, and typographic style cleanly.
4. Stay 100% faithful to the reference image UNLESS the user explicitly specifies a style transformation or custom modification instruction—in which case seamlessly apply their requested changes while keeping the rest of the scene coherent.
5. Output valid JSON matching the requested schema only."""

PROMPT_RESPONSE_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "prompt": {
            "type": "string",
            "description": "The complete, ready-to-paste image generation prompt in the requested language.",
        },
        "summary_th": {
            "type": "string",
            "description": "A concise 1-sentence Thai summary of what is in the image.",
        },
        "aspect_ratio": {
            "type": "string",
            "description": "Closest standard aspect ratio of the image, e.g. 1:1, 3:4, 4:3, 9:16, 16:9, 2:3, 3:2, or 4:5.",
        },
        "style_tags": {
            "type": "array",
            "items": {"type": "string"},
            "description": "3 to 5 short visual style tags.",
        },
        "lighting_note": {
            "type": "string",
            "description": "Short Thai phrase describing the lighting and atmosphere.",
        },
        "camera_note": {
            "type": "string",
            "description": "Short Thai phrase describing camera angle, framing, and lens/DOF.",
        },
    },
    "required": [
        "prompt",
        "summary_th",
        "aspect_ratio",
        "style_tags",
        "lighting_note",
        "camera_note",
    ],
}


def build_vision_user_prompt(
    detail_level: str = "detailed",
    style_key: str = "original",
    language: str = "en",
    custom_instruction: str = "",
) -> str:
    """Build the user instruction passed alongside the image to Gemini Vision."""
    detail = DETAIL_PRESETS.get(detail_level, DETAIL_PRESETS["detailed"])
    style = STYLE_PRESETS.get(style_key, STYLE_PRESETS["original"])

    lang_rule = (
        "Write the `prompt` field in natural, idiomatic, high-precision English (optimal for Gemini, Imagen, Flux, GPT Image)."
        if language != "th"
        else "Write the `prompt` field in natural, vivid, detailed Thai (ภาษาไทย) ready to paste into AI image generators that support Thai prompts."
    )

    parts = [
        "Analyze the attached reference image carefully and generate a ready-to-use text-to-image prompt.",
        f"- Detail level ({detail.key}): {detail.instruction}",
        f"- Visual style ({style.key}): {style.instruction}",
        f"- Prompt language: {lang_rule}",
        "- Always write `summary_th`, `lighting_note`, and `camera_note` in natural, concise Thai.",
    ]

    cleaned_custom = custom_instruction.strip()
    if cleaned_custom:
        parts.append(
            f"- User custom modification request (MUST apply this change to the generated prompt): {cleaned_custom}"
        )

    return "\n".join(parts)
