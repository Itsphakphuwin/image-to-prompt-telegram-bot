"""Telegram command, photo, follow-up text, and inline button handlers."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from telegram import BotCommand, Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from bot.ai.gemini_vision import GeminiVisionPromptGenerator
from bot.config import Settings
from bot.formatters.telegram_format import (
    build_detail_keyboard,
    build_result_keyboard,
    build_style_keyboard,
    format_help_html,
    format_prompt_messages_html,
    format_welcome_html,
)
from bot.models import DETAIL_PRESETS, STYLE_PRESETS
from bot.state import SessionStore

logger = logging.getLogger(__name__)

BOT_COMMANDS: list[BotCommand] = [
    BotCommand("start", "เริ่มต้นใช้งาน Image-to-Prompt Bot"),
    BotCommand("style", "เลือกสไตล์ภาพ (ต้นฉบับ / Cinematic / Anime / 3D)"),
    BotCommand("mode", "เลือกระดับความละเอียด Prompt"),
    BotCommand("reset", "ล้างรูปล่าสุดและรีเซ็ตค่าเริ่มต้น"),
    BotCommand("help", "ดูคู่มือการใช้งาน"),
]

_SUPPORTED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


class BotHandlers:
    """Encapsulates all Telegram handlers with injected dependencies."""

    def __init__(
        self,
        settings: Settings,
        generator: GeminiVisionPromptGenerator,
        sessions: SessionStore,
    ) -> None:
        self.settings = settings
        self.generator = generator
        self.sessions = sessions

    async def cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.message:
            return
        await update.message.reply_text(
            format_welcome_html(),
            parse_mode=ParseMode.HTML,
        )

    async def cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.message:
            return
        await update.message.reply_text(
            format_help_html(),
            parse_mode=ParseMode.HTML,
        )

    async def cmd_style(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.message or not update.effective_user:
            return
        session = self.sessions.get(update.effective_user.id)
        await update.message.reply_text(
            "🎨 <b>เลือกสไตล์ภาพที่ต้องการ:</b>\n"
            "<i>(หากมีรูปล่าสุดอยู่ บอทจะสร้าง Prompt ใหม่ในสไตล์นั้นให้ทันทีครับ)</i>",
            parse_mode=ParseMode.HTML,
            reply_markup=build_style_keyboard(session.style_key),
        )

    async def cmd_mode(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.message or not update.effective_user:
            return
        session = self.sessions.get(update.effective_user.id)
        await update.message.reply_text(
            "🪄 <b>เลือกระดับความละเอียดของ Prompt:</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=build_detail_keyboard(session.detail_level),
        )

    async def cmd_reset(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.message or not update.effective_user:
            return
        self.sessions.reset(update.effective_user.id)
        await update.message.reply_text(
            "🫧 ล้างรูปล่าสุดและรีเซ็ตการตั้งค่าเรียบร้อยแล้วครับ ส่งรูปใหม่มาได้เลย 📸"
        )

    async def handle_image(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle both compressed Telegram photos and uncompressed image documents."""
        message = update.message
        user = update.effective_user
        if not message or not user:
            return

        file_obj: Any = None
        mime_type = "image/jpeg"
        file_size = 0

        if message.photo:
            largest_photo = message.photo[-1]
            file_size = largest_photo.file_size or 0
            file_obj = largest_photo
            mime_type = "image/jpeg"
        elif message.document:
            doc = message.document
            doc_mime = (doc.mime_type or "").lower()
            if doc_mime not in _SUPPORTED_IMAGE_MIMES:
                await message.reply_text(
                    "🥺 รองรับเฉพาะไฟล์ภาพ JPG, PNG, WebP นะครับ ลองส่งเป็นรูปภาพเข้ามาได้เลย"
                )
                return
            file_size = doc.file_size or 0
            file_obj = doc
            mime_type = doc_mime
        else:
            return

        if file_size and file_size > self.settings.max_image_bytes:
            max_mb = self.settings.max_image_bytes // (1024 * 1024)
            await message.reply_text(
                f"🥺 ไฟล์ภาพใหญ่เกิน {max_mb} MB ครับ รบกวนย่อขนาดหรือส่งแบบรูปภาพปกติแทนนะครับ"
            )
            return

        if update.effective_chat:
            await context.bot.send_chat_action(
                chat_id=update.effective_chat.id,
                action=ChatAction.TYPING,
            )

        status_msg = await message.reply_text("🪄 กำลังวิเคราะห์รายละเอียดภาพและเขียน Prompt...")

        try:
            tg_file = await asyncio.wait_for(file_obj.get_file(), timeout=15.0)
            image_bytes = bytes(
                await asyncio.wait_for(tg_file.download_as_bytearray(), timeout=20.0)
            )
        except Exception as exc:
            logger.exception("Failed to download image from Telegram: %s", exc)
            await status_msg.edit_text("🥺 ดาวน์โหลดรูปไม่สำเร็จ รบกวนลองส่งใหม่อีกครั้งนะครับ")
            return

        if len(image_bytes) > self.settings.max_image_bytes:
            max_mb = self.settings.max_image_bytes // (1024 * 1024)
            await status_msg.edit_text(f"🥺 ไฟล์ภาพใหญ่เกิน {max_mb} MB ครับ")
            return

        caption = (message.caption or "").strip()
        session = self.sessions.set_image(
            user_id=user.id,
            image_bytes=image_bytes,
            mime_type=mime_type,
            custom_instruction=caption,
        )

        await self._generate_and_send(
            chat_id=message.chat_id,
            status_message=status_msg,
            user_id=user.id,
            context=context,
            session_detail=session.detail_level,
            session_style=session.style_key,
            session_lang=session.language,
            custom_instruction=session.custom_instruction,
        )

    async def handle_followup_text(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Use follow-up text as a custom modification for the user's latest image."""
        message = update.message
        user = update.effective_user
        if not message or not user or not message.text:
            return

        text = message.text.strip()
        if not text:
            return

        session = self.sessions.get(user.id)
        if not session.has_image:
            await message.reply_text(
                "📸 ส่งรูปภาพเข้ามาได้เลยครับ เดี๋ยว AI จะวิเคราะห์และเขียน Prompt แบบละเอียดให้ทันที\n"
                "<i>(สามารถแนบแคปชันสั่งปรับแก้พร้อมรูปได้เลยนะครับ)</i>",
                parse_mode=ParseMode.HTML,
            )
            return

        session.custom_instruction = text
        status_msg = await message.reply_text("✏️ กำลังปรับ Prompt จากรูปล่าสุดตามคำสั่งของคุณ...")
        await self._generate_and_send(
            chat_id=message.chat_id,
            status_message=status_msg,
            user_id=user.id,
            context=context,
            session_detail=session.detail_level,
            session_style=session.style_key,
            session_lang=session.language,
            custom_instruction=session.custom_instruction,
        )

    async def handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle inline keyboard button taps."""
        query = update.callback_query
        user = update.effective_user
        if not query or not user:
            return

        data = (query.data or "").strip()
        session = self.sessions.get(user.id)

        if data == "menu:style":
            await query.answer("เลือกสไตล์ภาพที่ต้องการ")
            await query.edit_message_reply_markup(
                reply_markup=build_style_keyboard(session.style_key)
            )
            return

        if data == "menu:main":
            await query.answer()
            await query.edit_message_reply_markup(
                reply_markup=build_result_keyboard(
                    detail_level=session.detail_level,
                    language=session.language,
                )
            )
            return

        if data.startswith("set_detail:"):
            level = data.split(":", 1)[1]
            if level in DETAIL_PRESETS:
                session.detail_level = level
                preset = DETAIL_PRESETS[level]
                await query.answer(f"ตั้งค่าความละเอียด: {preset.label_th}")
                await query.edit_message_reply_markup(
                    reply_markup=build_detail_keyboard(session.detail_level)
                )
            else:
                await query.answer("ไม่พบโหมดนี้")
            return

        # Actions that regenerate prompt from the user's stored image:
        action, _, value = data.partition(":")
        if action == "detail" and value in DETAIL_PRESETS:
            session.detail_level = value
            toast = f"กำลังปรับเป็นโหมด {DETAIL_PRESETS[value].label_th}..."
        elif action == "lang" and value in {"en", "th"}:
            session.language = value
            toast = "กำลังแปล Prompt เป็นภาษาไทย..." if value == "th" else "กำลังสร้าง Prompt ภาษาอังกฤษ..."
        elif action == "style" and value in STYLE_PRESETS:
            session.style_key = value
            toast = f"กำลังปรับสไตล์เป็น {STYLE_PRESETS[value].label_th}..."
        elif action == "regen":
            toast = "กำลังสร้าง Prompt ใหม่..."
        else:
            await query.answer("คำสั่งไม่ถูกต้อง")
            return

        if not session.has_image:
            await query.answer("บันทึกการตั้งค่าแล้ว แต่ไม่พบรูปล่าสุด", show_alert=False)
            if query.message:
                await query.message.reply_text(
                    "🫧 ข้อมูลรูปล่าสุดหมดอายุแล้ว (หรือยังไม่ได้ส่งรูป) รบกวนส่งรูปภาพเข้ามาใหม่อีกครั้งนะครับ 📸"
                )
            return

        await query.answer(toast)
        if not query.message:
            return

        status_msg = await query.message.reply_text(f"🪄 {toast}")
        await self._generate_and_send(
            chat_id=query.message.chat_id,
            status_message=status_msg,
            user_id=user.id,
            context=context,
            session_detail=session.detail_level,
            session_style=session.style_key,
            session_lang=session.language,
            custom_instruction=session.custom_instruction,
        )

    async def _generate_and_send(
        self,
        *,
        chat_id: int,
        status_message: Any,
        user_id: int,
        context: ContextTypes.DEFAULT_TYPE,
        session_detail: str,
        session_style: str,
        session_lang: str,
        custom_instruction: str,
    ) -> None:
        session = self.sessions.get(user_id)
        if not session.image_bytes:
            await status_message.edit_text("🥺 ไม่พบข้อมูลรูปภาพ กรุณาส่งรูปใหม่อีกครั้งนะครับ")
            return

        try:
            result = await self.generator.generate_prompt(
                session.image_bytes,
                mime_type=session.mime_type,
                detail_level=session_detail,
                style_key=session_style,
                language=session_lang,
                custom_instruction=custom_instruction,
            )
            session.last_result = result
        except Exception as exc:
            logger.exception("Gemini Vision prompt generation failed: %s", exc)
            err_low = str(exc).lower()
            if isinstance(exc, (TimeoutError, asyncio.TimeoutError)) or "timeout" in err_low:
                reason = "AI ใช้เวลาตอบนานเกินกำหนด (Timeout)"
            elif "401" in err_low or "403" in err_low or "api key" in err_low or "permission" in err_low:
                reason = "ตรวจสอบ GEMINI_API_KEY หรือสิทธิ์การใช้งานโมเดล"
            elif "429" in err_low or "quota" in err_low or "resource_exhausted" in err_low:
                reason = "เกินโควต้า/Rate Limit ของ Gemini API ชั่วคราว"
            else:
                reason = f"{type(exc).__name__}"
            await status_message.edit_text(
                f"🥺 ขอโทษครับ ระบบ AI วิเคราะห์ภาพไม่สำเร็จ ({reason})\n"
                "ลองส่งรูปหรือกดปุ่มใหม่อีกครั้งในอีกสักครู่นะครับ"
            )
            return

        messages = format_prompt_messages_html(result)
        keyboard = build_result_keyboard(
            detail_level=result.detail_level,
            language=result.language,
        )

        # Edit the status message into the first chunk; send any overflow chunks cleanly.
        if len(messages) == 1:
            await status_message.edit_text(
                messages[0],
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard,
            )
            return

        await status_message.edit_text(messages[0], parse_mode=ParseMode.HTML)
        for idx, chunk in enumerate(messages[1:], start=1):
            is_last = idx == len(messages) - 1
            await context.bot.send_message(
                chat_id=chat_id,
                text=chunk,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard if is_last else None,
            )


def register_handlers(app: Application, handlers: BotHandlers) -> None:
    """Attach all commands, message handlers, and callback handlers to PTB Application."""
    app.add_handler(CommandHandler("start", handlers.cmd_start))
    app.add_handler(CommandHandler("help", handlers.cmd_help))
    app.add_handler(CommandHandler("style", handlers.cmd_style))
    app.add_handler(CommandHandler("mode", handlers.cmd_mode))
    app.add_handler(CommandHandler("reset", handlers.cmd_reset))

    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, handlers.handle_image))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.handle_followup_text)
    )
    app.add_handler(CallbackQueryHandler(handlers.handle_callback))
