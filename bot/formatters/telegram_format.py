"""HTML-safe Telegram message builders and mobile-first inline keyboards."""

from __future__ import annotations

import html
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from bot.models import DETAIL_PRESETS, LANGUAGE_LABELS, STYLE_PRESETS, PromptResult

MAX_TELEGRAM_CHARS = 3800
DIVIDER = "✨━━━━━━━━━━━━━━✨"


def _split_raw_text(text: str, max_len: int = 3200) -> list[str]:
    """Split raw text on word/line boundaries BEFORE HTML escaping & wrapping."""
    cleaned = text.strip()
    if len(cleaned) <= max_len:
        return [cleaned]

    chunks: list[str] = []
    remaining = cleaned
    while remaining:
        if len(remaining) <= max_len:
            chunks.append(remaining)
            break
        split_at = remaining.rfind("\n", 0, max_len)
        if split_at < max_len // 2:
            split_at = remaining.rfind(" ", 0, max_len)
        if split_at <= 0:
            split_at = max_len
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    return [c for c in chunks if c]


def format_welcome_html() -> str:
    """Welcome message for /start."""
    return (
        "🐣 <b>ยินดีต้อนรับสู่ Image-to-Prompt Bot</b>\n"
        f"{DIVIDER}\n"
        "ส่งรูปภาพมาได้เลยครับ เดี๋ยว AI จะวิเคราะห์รายละเอียดภาพแล้วเขียน <b>Prompt แบบละเอียด</b> "
        "พร้อมแตะคัดลอกไปเจนรูปต่อได้ทันที (ใช้ได้ทั้ง Gemini / Imagen / Flux / GPT Image)\n\n"
        "🪄 <b>วิธีใช้งานง่ายๆ:</b>\n"
        "1. ส่งรูปภาพเข้ามาในแชตนี้ (ส่งเป็นรูปหรือไฟล์ภาพก็ได้)\n"
        "2. อยากปรับอะไรเพิ่ม พิมพ์แคปชันแนบมากับรูปได้เลย เช่น <i>\"เปลี่ยนชุดเป็นสีดำ\"</i> หรือ <i>\"ทำเป็นฉากกลางคืน\"</i>\n"
        "3. แตะที่กรอบโค้ดเพื่อคัดลอก Prompt หรือกดปุ่มด้านล่างเพื่อปรับความละเอียด / แปลไทย / เปลี่ยนสไตล์ทันที\n"
        "4. หลังได้ Prompt แล้ว สามารถพิมพ์ข้อความต่อเพื่อสั่งแก้เพิ่มเติมจากรูปล่าสุดได้เลยครับ ✨"
    )


def format_help_html() -> str:
    """Help message for /help."""
    return (
        "🌷 <b>คู่มือการใช้งาน & คำสั่งทั้งหมด</b>\n"
        f"{DIVIDER}\n"
        "📸 <b>ส่งรูปภาพ</b> — วิเคราะห์ภาพและสร้าง Prompt ละเอียดพร้อมคัดลอก\n"
        "✏️ <b>ส่งรูป + แคปชัน</b> — สร้าง Prompt พร้อมปรับแก้ตามที่สั่ง\n"
        "💬 <b>พิมพ์ข้อความหลังส่งรูป</b> — แก้ไข Prompt จากรูปล่าสุดทันทีโดยไม่ต้องส่งรูปซ้ำ\n\n"
        "<b>คำสั่งลัด:</b>\n"
        "• /start — เริ่มต้นใช้งาน\n"
        "• /style — เลือกสไตล์ภาพเริ่มต้น\n"
        "• /mode — เลือกระดับความละเอียดเริ่มต้น\n"
        "• /reset — ล้างรูปล่าสุดและรีเซ็ตค่าเริ่มต้น\n"
        "• /help — ดูคู่มือการใช้งาน"
    )


def format_prompt_messages_html(result: PromptResult) -> list[str]:
    """Format a PromptResult into one or more HTML-safe Telegram messages (<4096 chars)."""
    detail = DETAIL_PRESETS.get(result.detail_level, DETAIL_PRESETS["detailed"])
    style = STYLE_PRESETS.get(result.style_key, STYLE_PRESETS["original"])
    lang_label = LANGUAGE_LABELS.get(result.language, LANGUAGE_LABELS["en"])

    header_lines = [
        f"🪄 <b>Prompt พร้อมใช้งาน</b>  ({detail.emoji} {html.escape(detail.label_th)} · {style.emoji} {html.escape(style.label_th)})",
        DIVIDER,
        f"🖼️ <b>ภาพที่วิเคราะห์:</b> {html.escape(result.summary_th)}",
        f"📐 <b>สัดส่วนแนะนำ:</b> <code>{html.escape(result.aspect_ratio)}</code>  |  {html.escape(lang_label)}",
    ]

    if result.camera_note:
        header_lines.append(f"📸 <b>มุมกล้อง:</b> {html.escape(result.camera_note)}")
    if result.lighting_note:
        header_lines.append(f"💡 <b>แสงและบรรยากาศ:</b> {html.escape(result.lighting_note)}")
    if result.style_tags:
        tags_str = " · ".join(f"#{html.escape(t.replace(' ', ''))}" for t in result.style_tags)
        header_lines.append(f"🏷️ <b>โทน/สไตล์:</b> {tags_str}")
    if result.custom_instruction:
        header_lines.append(f"✏️ <b>คำสั่งปรับแก้:</b> {html.escape(result.custom_instruction)}")

    header_lines.append("")
    header_lines.append("👇 <b>แตะที่ข้อความด้านล่างเพื่อคัดลอก Prompt:</b>")
    header_block = "\n".join(header_lines)

    prompt_chunks = _split_raw_text(result.prompt, max_len=2800)
    messages: list[str] = []

    first_code = f"<code>{html.escape(prompt_chunks[0])}</code>"
    combined_first = f"{header_block}\n{first_code}"
    if len(combined_first) <= MAX_TELEGRAM_CHARS:
        messages.append(combined_first)
    else:
        messages.append(header_block)
        messages.append(first_code)

    for idx, chunk in enumerate(prompt_chunks[1:], start=2):
        messages.append(f"🪄 <b>Prompt (ต่อ #{idx}):</b>\n<code>{html.escape(chunk)}</code>")

    return messages


def build_result_keyboard(
    *,
    detail_level: str = "detailed",
    language: str = "en",
) -> InlineKeyboardMarkup:
    """Build mobile-first 2-column refinement buttons under a generated prompt."""
    # Row 1: Detail level quick switches
    row1: list[InlineKeyboardButton] = []
    if detail_level != "concise":
        row1.append(InlineKeyboardButton("✨ แบบสั้นกระชับ", callback_data="detail:concise"))
    if detail_level != "detailed":
        row1.append(InlineKeyboardButton("🪄 ละเอียดมาตรฐาน", callback_data="detail:detailed"))
    if detail_level != "ultra":
        row1.append(InlineKeyboardButton("🔍 ละเอียดมาก (Ultra)", callback_data="detail:ultra"))

    # Row 2: Language switch + Style menu
    lang_btn = (
        InlineKeyboardButton("🇹🇭 แปล Prompt ไทย", callback_data="lang:th")
        if language != "th"
        else InlineKeyboardButton("🇬🇧 Prompt อังกฤษ", callback_data="lang:en")
    )
    style_btn = InlineKeyboardButton("🎨 เปลี่ยนสไตล์", callback_data="menu:style")

    # Row 3: Regenerate
    regen_btn = InlineKeyboardButton("🔄 สร้างใหม่", callback_data="regen:same")

    return InlineKeyboardMarkup([row1[:2], [lang_btn, style_btn], [regen_btn]])


def build_style_keyboard(active_style: str = "original") -> InlineKeyboardMarkup:
    """Build 2-column style preset picker."""
    rows: list[list[InlineKeyboardButton]] = []
    current_row: list[InlineKeyboardButton] = []

    for key, preset in STYLE_PRESETS.items():
        prefix = "💖 " if key == active_style else f"{preset.emoji} "
        current_row.append(
            InlineKeyboardButton(
                f"{prefix}{preset.label_th}",
                callback_data=f"style:{key}",
            )
        )
        if len(current_row) == 2:
            rows.append(current_row)
            current_row = []

    if current_row:
        rows.append(current_row)

    rows.append([InlineKeyboardButton("⬅️ กลับ", callback_data="menu:main")])
    return InlineKeyboardMarkup(rows)


def build_detail_keyboard(active_detail: str = "detailed") -> InlineKeyboardMarkup:
    """Build detail preset picker for /mode command."""
    rows: list[list[InlineKeyboardButton]] = []
    for key, preset in DETAIL_PRESETS.items():
        prefix = "💖 " if key == active_detail else f"{preset.emoji} "
        rows.append(
            [
                InlineKeyboardButton(
                    f"{prefix}{preset.label_th}",
                    callback_data=f"set_detail:{key}",
                )
            ]
        )
    return InlineKeyboardMarkup(rows)
