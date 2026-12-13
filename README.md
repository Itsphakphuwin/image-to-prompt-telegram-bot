# Image-to-Prompt Telegram Bot

Telegram Bot ที่วิเคราะห์รูปภาพด้วย **Gemini Vision AI** (`google-genai` Interactions API) แล้วเขียน **Prompt ข้อความแบบละเอียดพร้อมใช้งานทันที** สำหรับนำไปเจนรูปต่อใน **Gemini / Imagen / Flux / GPT Image / Midjourney**

## ฟีเจอร์หลัก

- **วิเคราะห์ภาพละเอียดครบทุกมิติ:** ตัวแบบ (Subject), ท่าทาง/สีหน้า, เสื้อผ้า/วัสดุ, มุมกล้อง/ระยะเลนส์/ชัดตื้น, แสงเงาและบรรยากาศ, ฉากหลัง, โทนสี, สไตล์ภาพ และข้อความบนภาพ (ถ้ามี)
- **แตะคัดลอก Prompt ได้ทันที:** แสดง Prompt ในกล่อง `<code>` แยกส่วนชัดเจน พร้อมสรุปภาษาไทย สัดส่วนภาพแนะนำ (`aspect_ratio`) และโน้ตมุมกล้อง/แสง
- **ปุ่มกดปรับ Prompt ในแชตทันที (ไม่ต้องส่งรูปซ้ำ):**
  - สลับระดับความละเอียด: `✨ แบบสั้นกระชับ` / `🪄 ละเอียดมาตรฐาน` / `🔍 ละเอียดมาก (Ultra)`
  - สลับภาษา: `🇹🇭 แปล Prompt ไทย` / `🇬🇧 Prompt อังกฤษ`
  - เปลี่ยนสไตล์: `📷 ตรงตามต้นฉบับ`, `🎬 Cinematic Film`, `🌸 อนิเมะ (Anime)`, `🧸 3D Cute Render`, `🎨 สีน้ำ/ภาพวาด`, `🛍️ สตูดิโอสินค้า`
  - `🔄 สร้างใหม่`
- **สั่งปรับแก้เพิ่มเติมได้อิสระ:**
  - แนบแคปชันพร้อมรูปตอนส่ง เช่น `"เปลี่ยนชุดเป็นสีดำ"` หรือ `"เปลี่ยนเป็นฉากกลางคืนฝนตก"`
  - หรือพิมพ์ข้อความต่อหลังได้ Prompt เพื่อแก้ไข Prompt จากรูปล่าสุดได้ทันที
- **รองรับทั้งรูปภาพปกติและไฟล์ภาพไม่บีบอัด (JPG / PNG / WebP)**
- **ระบบ Fallback อัตโนมัติ:** ใช้ `gemini-4-hydrogen` เป็นหลัก และสลับไปยัง `gemini-3.5-flash-lite` / `gemini-3.1-flash-lite` อัตโนมัติหากเจอ Rate Limit หรือ 503 ชั่วคราว

## โครงสร้างโปรเจกต์

```text
├── bot/
│   ├── ai/
│   │   ├── gemini_vision.py     # Gemini Interactions API + Retry & Fallback Chain
│   │   └── prompts.py           # Prompt Engineering System Instruction & JSON Schema
│   ├── formatters/
│   │   └── telegram_format.py   # HTML-safe chunker + 1-tap copy + Mobile Inline Keyboards
│   ├── handlers/
│   │   └── telegram_handlers.py # Commands, Photo/Document, Follow-up Text, Callbacks
│   ├── config.py                # Env loader + Render auto-detection
│   ├── models.py                # Detail/Style Presets & PromptResult
│   ├── state.py                 # Bounded LRU in-memory SessionStore
│   ├── server.py                # Starlette ASGI (/health, /webhook with HMAC check)
│   └── main.py                  # Auto Webhook / Polling entry point
├── tests/                       # Unit & ASGI integration tests
├── Dockerfile
├── render.yaml
└── requirements.txt
```

## การรันทดสอบบนเครื่อง (Local Polling)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# ใส่ TELEGRAM_BOT_TOKEN และ GEMINI_API_KEY ในไฟล์ .env

python -m bot.main
```

## การ Deploy ฟรีบน Render (Docker Webhook)

1. เข้าไปที่ [Render Dashboard](https://dashboard.render.com/) -> กด **New +** -> เลือก **Blueprint**
2. เชื่อมต่อ Repository นี้ (`Itsphakphuwin/image-to-prompt-telegram-bot`)
3. ใส่ Environment Variables 2 ค่า:
   - `TELEGRAM_BOT_TOKEN` (จาก `@BotFather`)
   - `GEMINI_API_KEY` (จาก [Google AI Studio](https://aistudio.google.com/apikey))
4. กด **Apply** รอ Build เสร็จ แล้วเปิดเช็ก `/health` จะได้ `{"status": "ok", ...}` และบอทจะตั้งค่า Telegram Webhook ให้อัตโนมัติทันที

## การรัน Automated Tests

```bash
pip install pytest pytest-asyncio httpx
pytest -v
```
