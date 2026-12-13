"""Domain models, detail presets, and style presets (100% Thai output)."""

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
            "เขียน Prompt ภาษาไทยล้วนแบบละเอียดครบทั้ง 6 หัวข้อ โดยมีหัวข้อย่อยชัดเจนในแต่ละหมวด "
            "บรรยายรายละเอียดผิวพรรณ พื้นผิววัสดุ เสื้อผ้า ท่าทาง แสงเงา ฉากหลัง มุมกล้อง และสไตล์ภาพอย่างเป็นธรรมชาติ "
            "(ความยาวประมาณ 250-400 คำภาษาไทย)"
        ),
    ),
    "concise": DetailPreset(
        key="concise",
        label_th="สั้นกระชับ",
        emoji="✨",
        instruction=(
            "เขียน Prompt ภาษาไทยล้วนครบทั้ง 6 หัวข้อ แต่ละหัวข้อกระชับชัดเจน 1-2 บรรทัด "
            "เก็บเฉพาะจุดเด่นสำคัญของตัวแบบ แสง ฉากหลัง มุมกล้อง และสไตล์ภาพ (ความยาวประมาณ 120-180 คำภาษาไทย)"
        ),
    ),
    "ultra": DetailPreset(
        key="ultra",
        label_th="ละเอียดมาก",
        emoji="🔍",
        instruction=(
            "เขียน Prompt ภาษาไทยล้วนแบบละเอียดสูงสุดครบทั้ง 6 หัวข้อ แยกหัวข้อย่อยครบทุกมิติ "
            "เก็บรายละเอียดระดับพื้นผิว รูขุมขน เส้นผม รอยยับผ้า วัสดุ แสงสะท้อน เงาตกกระทบ "
            "ชั้นความลึกของฉากหลัง ระยะเลนส์ ความชัดตื้น และโทนสีอย่างประณีต (ความยาวประมาณ 400-600 คำภาษาไทย)"
        ),
    ),
}

STYLE_PRESETS: dict[str, StylePreset] = {
    "original": StylePreset(
        key="original",
        label_th="ตรงตามต้นฉบับ",
        emoji="📷",
        instruction="คงสไตล์ภาพ โทนสี อารมณ์ และรูปแบบงานภาพให้ตรงกับภาพต้นฉบับมากที่สุด",
    ),
    "cinematic": StylePreset(
        key="cinematic",
        label_th="ภาพยนตร์ซีนีมาติก",
        emoji="🎬",
        instruction=(
            "ปรับสไตล์ให้เป็นภาพจากภาพยนตร์ฟิล์ม แสงเงามีมิติชวนหลงใหล ระยะชัดตื้นนุ่มนวล "
            "โทนสีละมุนแบบภาพยนตร์ และมีเกรนฟิล์มบางๆ อย่างเป็นธรรมชาติ"
        ),
    ),
    "anime": StylePreset(
        key="anime",
        label_th="อนิเมะญี่ปุ่น",
        emoji="🌸",
        instruction=(
            "ปรับสไตล์ให้เป็นภาพวาดอนิเมะญี่ปุ่นคุณภาพสูง ลายเส้นคมสะอาด การลงแสงเงาแบบแอนิเมชันยุคใหม่ "
            "สีสันสดใสมีมิติ และฉากหลังวาดละเอียดแบบภาพยนตร์อนิเมะ"
        ),
    ),
    "3d_render": StylePreset(
        key="3d_render",
        label_th="เรนเดอร์ 3 มิติ",
        emoji="🧸",
        instruction=(
            "ปรับสไตล์ให้เป็นงานเรนเดอร์ 3 มิติน่ารักและประณีต แสงนุ่มรอบทิศทาง "
            "พื้นผิววัสดุแบบด้านและเงาสมจริง สัดส่วนมีเสน่ห์ และมิติความลึกแบบสตูดิโอ"
        ),
    ),
    "watercolor": StylePreset(
        key="watercolor",
        label_th="ภาพวาดสีน้ำ",
        emoji="🎨",
        instruction=(
            "ปรับสไตล์ให้เป็นภาพวาดสีน้ำและลายเส้นหมึกบนกระดาษสีน้ำเนื้อหยาบ "
            "มีการไล่สีนุ่มนวล น้ำหนักพู่กันอ่อนช้อย และบรรยากาศอบอุ่นแบบงานศิลปะวาดมือ"
        ),
    ),
    "studio_product": StylePreset(
        key="studio_product",
        label_th="สตูดิโอถ่ายสินค้า",
        emoji="🛍️",
        instruction=(
            "ปรับสไตล์ให้เป็นภาพถ่ายสินค้าในสตูดิโอระดับโฆษณา แสงไฟสตูดิโอนุ่มคมชัด "
            "จัดองค์ประกอบมินิมอลเรียบหรู โฟกัสคมกริบ และเก็บรายละเอียดพื้นผิววัสดุชัดเจน"
        ),
    ),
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
    custom_instruction: str = ""
