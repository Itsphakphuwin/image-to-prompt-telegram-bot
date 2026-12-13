"""Domain models, detail presets, languages, and style presets."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DetailPreset:
    key: str
    label_th: str
    emoji: str
    instruction: str


@dataclass(frozen=True)
class StylePreset:
    key: str
    label_th: str
    emoji: str
    instruction: str


DETAIL_PRESETS: dict[str, DetailPreset] = {
    "detailed": DetailPreset(
        key="detailed",
        label_th="ละเอียดมาตรฐาน",
        emoji="🪄",
        instruction=(
            "Write a rich, cohesive, well-structured single-paragraph prompt (around 120-200 words) "
            "capturing subject, pose/expression, wardrobe/materials, composition/camera angle, "
            "lighting/shadows, environment/background, color palette, mood, and rendering medium."
        ),
    ),
    "concise": DetailPreset(
        key="concise",
        label_th="สั้นกระชับ",
        emoji="✨",
        instruction=(
            "Write a crisp, high-impact prompt (around 50-85 words) focusing only on the essential "
            "subject, style, composition, lighting, and atmosphere without filler words."
        ),
    ),
    "ultra": DetailPreset(
        key="ultra",
        label_th="ละเอียดมาก (Ultra)",
        emoji="🔍",
        instruction=(
            "Write an exhaustive, production-grade prompt (around 220-340 words) with meticulous "
            "visual fidelity: micro-textures, exact fabric folds, skin/surface finish, focal length "
            "and aperture look, primary/fill/rim light direction, depth layering (foreground, midground, "
            "background), exact color grading, atmosphere, and any visible typography."
        ),
    ),
}

STYLE_PRESETS: dict[str, StylePreset] = {
    "original": StylePreset(
        key="original",
        label_th="ตรงตามต้นฉบับ",
        emoji="📷",
        instruction="Preserve the exact visual style, artistic medium, and aesthetic of the reference image faithfully.",
    ),
    "cinematic": StylePreset(
        key="cinematic",
        label_th="Cinematic Film",
        emoji="🎬",
        instruction=(
            "Reimagine the scene as a cinematic 35mm movie still with dramatic directional lighting, "
            "anamorphic depth of field, subtle film grain, rich color grading, and atmospheric mood."
        ),
    ),
    "anime": StylePreset(
        key="anime",
        label_th="อนิเมะ (Anime)",
        emoji="🌸",
        instruction=(
            "Reimagine the scene in high-budget modern Japanese anime illustration style, with crisp "
            "clean line art, luminous cel shading, expressive lighting, and painterly Makoto Shinkai-inspired background detail."
        ),
    ),
    "3d_render": StylePreset(
        key="3d_render",
        label_th="3D Cute Render",
        emoji="🧸",
        instruction=(
            "Reimagine the scene as a polished 3D stylized render (Blender Cycles / Octane Render), "
            "with soft global illumination, tactile clay/matte and glossy materials, charming proportions, and clean studio depth."
        ),
    ),
    "watercolor": StylePreset(
        key="watercolor",
        label_th="สีน้ำ/ภาพวาด",
        emoji="🎨",
        instruction=(
            "Reimagine the scene as a delicate hand-painted watercolor and ink illustration on textured "
            "cold-press cotton paper, with soft pigment bleeds, gentle washes, and warm artistic brushwork."
        ),
    ),
    "studio_product": StylePreset(
        key="studio_product",
        label_th="สตูดิโอสินค้า",
        emoji="🛍️",
        instruction=(
            "Reimagine the scene as a high-end commercial studio product photograph, with controlled "
            "softbox lighting, clean minimalist staging, razor-sharp focus, luxury editorial aesthetic, and crisp reflections."
        ),
    ),
}

LANGUAGE_LABELS: dict[str, str] = {
    "en": "🇬🇧 อังกฤษ (EN)",
    "th": "🇹🇭 ไทย (TH)",
}


@dataclass(frozen=True)
class PromptResult:
    """Structured output returned by the Gemini Vision prompt generator."""

    prompt: str
    summary_th: str
    aspect_ratio: str = "1:1"
    style_tags: list[str] = field(default_factory=list)
    lighting_note: str = ""
    camera_note: str = ""
    model_used: str = ""
    detail_level: str = "detailed"
    style_key: str = "original"
    language: str = "en"
    custom_instruction: str = ""
