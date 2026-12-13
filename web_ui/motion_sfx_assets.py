#!/usr/bin/env python3
"""
مكتبة أنماط الموشن جرافيك (الأنماط التسعة + المزيج)، ومدير مجلد المؤثرات الصوتية للحركة،
ومحرك تقطيع وقص الصور التلقائي (AI Cutout / Sticker) لتطبيق «المغني».
"""

from __future__ import annotations

import hashlib
import io
import math
import os
import random
import re
import shutil
import struct
import subprocess
import tempfile
import wave
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


BASE_DIR = Path(__file__).resolve().parent
BUILTIN_SFX_DIR = BASE_DIR / "motion_sfx"
SUPPORTED_AUDIO_EXTS = {".wav", ".mp3", ".ogg", ".m4a", ".aac", ".flac"}


# =============================================================================
# 1) أنماط الموشن جرافيك (الأنماط الـ 9 من ورشة خاطر أكاديمي + المزيج الاحترافي)
# =============================================================================
MOTION_STYLES: Dict[str, Dict[str, Any]] = {
    "flat_2d": {
        "id": "flat_2d",
        "name_ar": "فلات ديزاين ثنائي الأبعاد (Flat 2D)",
        "name_en": "Flat Design / 2D",
        "icon": "🎨",
        "summary_ar": "رسوم وأيقونات فيكتور مسطّحة بألوان واضحة بلا عمق أو تدرجات واقعية — مثالي للشروحات السريعة والمحتوى التعليمي.",
        "default_asset_mode": "vector_svg",
        "sfx_profile": "flat",
        "prompt_directive": (
            "نمط الإخراج: Flat Design / 2D Animation — أشكال هندسية وأيقونات فيكتور مسطّحة واضحة الألوان بلا ظلال ثقيلة، "
            "جُمل شاشة قصيرة حيوية (4-8 كلمات)، وانتقالات سريعة متناغمة."
        ),
        "image_style_prompt": (
            "Clean modern flat 2D vector illustration, crisp geometric shapes, bold solid harmonious colors, "
            "no realistic shadows, no gradients, minimalist editorial flat design"
        ),
    },
    "minimal": {
        "id": "minimal",
        "name_ar": "المينيمال الهادئ (Minimal Motion)",
        "name_en": "Minimal Motion Graphics",
        "icon": "⬜",
        "summary_ar": "عناصر قليلة جدًا، مساحات فراغ واسعة، نصوص واضحة وخطوط رشيقة لإيصال رسالة واحدة بوقار وهدوء.",
        "default_asset_mode": "icons_cards",
        "sfx_profile": "minimal",
        "prompt_directive": (
            "نمط الإخراج: Minimal Motion Graphics — قلّل العناصر إلى الحد الأدنى في كل مشهد (نقطة محورية واحدة أو فكرتين)، "
            "اختر عبارات رشيقة مكثفة (3-7 كلمات) تترك فراغًا بصريًا هادئًا وفخمًا."
        ),
        "image_style_prompt": (
            "Ultra-minimalist luxury editorial composition, vast clean negative space, refined thin geometry, "
            "calm monochrome with one subtle warm gold accent"
        ),
    },
    "kinetic_typography": {
        "id": "kinetic_typography",
        "name_ar": "التايبوجرافي الحركي (Kinetic Typography)",
        "name_en": "Kinetic Typography",
        "icon": "🔤",
        "summary_ar": "الكلمات والحروف هي البطل الرئيسي؛ تتبدل أحجامها واتجاهاتها وحركتها بتزامن قوي مع المعنى والصوت.",
        "default_asset_mode": "icons_cards",
        "sfx_profile": "kinetic",
        "prompt_directive": (
            "نمط الإخراج: Kinetic Typography — اجعل الكلمات المفتاحية قصيرة وصادمة بصريًا (2-6 كلمات لكل سطر أو بطاقة)، "
            "وركّز على إبراز الكلمة المحورية والاقتباسات الحاسمة بإيقاع متصاعد."
        ),
        "image_style_prompt": (
            "Abstract high-contrast geometric editorial backdrop with subtle dynamic light beams, dark matte surface, "
            "generous clean center space for oversized bold typography"
        ),
    },
    "animated_infographics": {
        "id": "animated_infographics",
        "name_ar": "الإنفوجرافيك المتحرك (Animated Infographics)",
        "name_en": "Animated Infographics",
        "icon": "📊",
        "summary_ar": "أرقام وعدادات ورسوم بيانية وخرائط ومقارنات وخطوط زمنية لتبسيط العلوم والإحصاءات والتفريعات.",
        "default_asset_mode": "vector_svg",
        "sfx_profile": "infographic",
        "prompt_directive": (
            "نمط الإخراج: Animated Infographics — فضّل مشاهد visual_timeline وdecision_tree وpillars وjourney_map، "
            "واستخدم أرقامًا وإحصاءات ومقارنات واضحة منظّمة في بطاقات ومؤشرات بصرية."
        ),
        "image_style_prompt": (
            "Clean editorial infographic vector diagram aesthetic, subtle blueprint grid, structured geometric nodes, "
            "crisp icons and data visual harmony"
        ),
    },
    "character_based": {
        "id": "character_based",
        "name_ar": "أنيميشن الشخصيات (Character-Based)",
        "name_en": "Character-Based Animation",
        "icon": "🧑‍🏫",
        "summary_ar": "شخصيات مرسومة بمشاهد قصصية وتعبيرية تُقرّب الفكرة عاطفيًا وبصريًا عبر مواقف وحوارات.",
        "default_asset_mode": "ai_cutout",
        "sfx_profile": "character",
        "prompt_directive": (
            "نمط الإخراج: Character-Based Animation — صُغ المشاهد كرحلة قصصية مترابطة (مشكلة ← بحث/تحوّل ← نتيجة عملية)، "
            "واجعل حقل hero_image_prompt ووصف المشاهد يركّز على شخصيات تعليمية محتشمة مرسومة بأسلوب 2D/editorial معبّر بلا نص."
        ),
        "image_style_prompt": (
            "Expressive 2D editorial illustrated scholar/learner character silhouette or stylized storybook figure, "
            "modest classic attire, warm storytelling pose, clean solid studio backdrop for easy cutout"
        ),
    },
    "motion_3d": {
        "id": "motion_3d",
        "name_ar": "الموشن ثلاثي الأبعاد (3D Motion)",
        "name_en": "3D Motion Graphics",
        "icon": "🧊",
        "summary_ar": "مجسمات بحجم وعمق وإضاءة سينمائية وظلال وخامات فاخرة مع حركة منظور ثلاثي الأبعاد.",
        "default_asset_mode": "ai_realistic",
        "sfx_profile": "cinematic_3d",
        "prompt_directive": (
            "نمط الإخراج: 3D Motion Graphics — صِف في hero_image_prompt ومشاهد الخريطة مجسمات ثلاثية الأبعاد فاخرة "
            "بإضاءة استوديوية سينمائية وخامات واضحة (معدن، زجاج، رخام، خشب تراثي) بلا أي نصوص داخل الصور."
        ),
        "image_style_prompt": (
            "High-end Cinema4D / Octane 3D render, sculptural isometric objects with volumetric rim lighting, "
            "soft studio depth of field, matte glass and brushed antique gold materials"
        ),
    },
    "collage_cutout": {
        "id": "collage_cutout",
        "name_ar": "الكولاج والقصاصات (Collage & Cutout)",
        "name_en": "Collage & Cutout",
        "icon": "✂️",
        "summary_ar": "صور مقصوصة وقصاصات ورق ومخطوطات وطوابع وخطوط قلم — مثالي للمحتوى الثقافي والتاريخي والتراثي.",
        "default_asset_mode": "ai_cutout",
        "sfx_profile": "collage",
        "prompt_directive": (
            "نمط الإخراج: Collage & Cutout — اعتمد أسلوب القصص الوثائقية والتاريخية ببطاقات كالقصاصات الورقية والمخطوطات، "
            "واذكر التواريخ والمعالم والأحداث كعناصر بارزة تلتف حولها دوائر تحديد وطوابع بصرية."
        ),
        "image_style_prompt": (
            "Vintage paper cutout collage object, editorial historical photograph or ink etching isolated cleanly "
            "on a pure solid off-white studio background so it can be cut out as a sticker"
        ),
    },
    "whiteboard": {
        "id": "whiteboard",
        "name_ar": "السبورة البيضاء (Whiteboard Animation)",
        "name_en": "Whiteboard Animation",
        "icon": "🖍️",
        "summary_ar": "رسوم خطية وأسهم وملاحظات تُرسم خطًا تلو خط على خلفية سبورة بيضاء بالتزامن مع الشرح التعليمي.",
        "default_asset_mode": "vector_svg",
        "sfx_profile": "whiteboard",
        "prompt_directive": (
            "نمط الإخراج: Whiteboard Animation — اجعل الشرح متسلسلًا خطوة بخطوة (فكرة ← تفرّع بأسهم ← أمثلة ← خلاصة)، "
            "بعبارات تعليمية قصيرة وواضحة تلائم الرسم الخطي على السبورة البيضاء."
        ),
        "image_style_prompt": (
            "Clean black ink hand-drawn marker sketch illustration on pure solid white #FFFFFF whiteboard background, "
            "subtle teal and crimson highlighter accents, educational doodle diagram"
        ),
    },
    "ui_saas": {
        "id": "ui_saas",
        "name_ar": "تحريك الواجهات والتطبيقات (UI / SaaS)",
        "name_en": "UI / SaaS Animation",
        "icon": "💻",
        "summary_ar": "شاشات وبطاقات وأزرار وإشعارات ونوافذ مع مؤشر فأرة متحرك وتكبير للمزايا — مثالي لشرح الأنظمة والخطوات.",
        "default_asset_mode": "icons_cards",
        "sfx_profile": "ui",
        "prompt_directive": (
            "نمط الإخراج: UI / SaaS Animation — نظّم المعلومات في بطاقات واجهة مستخدم واضحة، أزرار، خطوات متتابعة، "
            "وتنبيهات مختصرة تلائم شاشات التطبيقات والأنظمة الرقمية."
        ),
        "image_style_prompt": (
            "Sleek dark glassmorphic SaaS UI dashboard abstract background, soft ambient emerald and cyan glow, "
            "clean minimal interface depth without any text"
        ),
    },
    "flat_kinetic_mix": {
        "id": "flat_kinetic_mix",
        "name_ar": "مزيج فلات + تايبوجرافي حركي (Flat + Kinetic)",
        "name_en": "Flat 2D + Kinetic Mix",
        "icon": "⚡",
        "summary_ar": "المزيج الاحترافي المقترح في الورشة: يجمع وضوح الرسوم المسطّحة 2D مع قوة تحريك العناوين والكلمات.",
        "default_asset_mode": "vector_svg",
        "sfx_profile": "flat",
        "prompt_directive": (
            "نمط الإخراج: Flat 2D + Kinetic Typography Mix — اجمع بين عناوين حركية جريئة ومختصرة جدًا "
            "وبطاقات فلات ثنائية الأبعاد واضحة الأيقونات والألوان بإيقاع سريع مشوّق."
        ),
        "image_style_prompt": (
            "Modern flat 2D editorial vector background with crisp bold geometric framing and generous center space "
            "for kinetic Arabic typography, clean solid colors"
        ),
    },
    "cinematic_video_bg": {
        "id": "cinematic_video_bg",
        "name_ar": "خلفيات فيديو متحركة تحت الشرح (AI Video Backgrounds)",
        "name_en": "Cinematic AI Video Backgrounds",
        "icon": "🎥",
        "summary_ar": "مقاطع فيديو سينمائية حقيقية يولّدها نموذج الفيديو تناسب سياق كل مشهد وتتحرك خلف الشرح والنصوص العربية (مع تصوير جميع الكائنات الحية من الخلف فقط دون استثناء).",
        "default_asset_mode": "ai_video_bg",
        "sfx_profile": "cinematic_3d",
        "prompt_directive": (
            "نمط الإخراج: Cinematic AI Video Backgrounds — خلفيات فيديو سينمائية حقيقية تتحرك خلف الشرح وتُفصَّل على سياق كل مشهد بدقة "
            "(مثل أدخنة وحبال معقدة وصحراء قاحلة وأماكن مظلمة في حديث السحر)، وتُصوَّر جميع الكائنات الحية من الخلف فقط لا من الأمام في جميع الفيديوهات دون استثناء."
        ),
        "image_style_prompt": (
            "Moody cinematic documentary environment, dramatic atmospheric lighting, deep shadows, rich film texture, "
            "if any living creature or human appears it MUST be filmed strictly from behind (rear back-view only, never front view or face)"
        ),
    },
}


# التوجيه الحتمي اللازم في جميع فيديوهات الخلفية دون استثناء
MANDATORY_BACK_VIEW_VIDEO_RULE = (
    "MANDATORY STRICT CAMERA & AUDIO RULES (ZERO EXCEPTIONS): "
    "1) ALL living beings (humans, people, travelers, riders, scholars, animals, birds, horses, camels, or any creature) "
    "MUST be filmed STRICTLY FROM BEHIND (rear back-view only / walking away / back silhouette). "
    "NEVER show any front view, face, eyes, profile face, or front-facing head of any human or living creature under ANY circumstance. "
    "2) SILENT PURE VISUAL FOOTAGE ONLY: NO music, NO musical instruments, NO singing, NO soundtrack, NO speech, NO audio. "
    "3) STRICTLY NO on-screen text, NO Arabic or English letters, NO captions, NO numbers, NO logos, NO watermarks. "
    "Prioritize atmospheric scenery, symbolic objects, smoke, light, shadows, landscapes, and textures with smooth slow cinematic camera motion suitable as a clean silent video background under Arabic typography."
)


def enforce_video_bg_prompt_rules(raw_prompt: str) -> str:
    """فرض قاعدة تصوير جميع الكائنات الحية من الخلف فقط حتميًا على كل برومبت فيديو قبل إرساله للنموذج."""
    cleaned = str(raw_prompt or "").strip()
    # إزالة أي عبارات قد توحي بالتصوير الأمامي أو إظهار الوجوه
    front_patterns = (
        r"\b(?:facing\s+(?:the\s+)?camera|looking\s+at\s+(?:the\s+)?camera|front[\s-]*view|front[\s-]*facing|"
        r"close[\s-]*up\s+(?:of\s+)?(?:a\s+|the\s+)?face|portrait\s+(?:of\s+)?(?:a\s+|the\s+)?face|"
        r"facial\s+expression|eye\s+contact|looking\s+directly\s+at\s+viewer)\b"
    )
    cleaned = re.sub(front_patterns, "seen from behind", cleaned, flags=re.IGNORECASE)
    if not cleaned:
        cleaned = "Atmospheric moody cinematic documentary background environment with slow drifting dust motes and dramatic lighting"
    if "MANDATORY STRICT CAMERA RULE" not in cleaned.upper():
        cleaned = f"{cleaned[:900].rstrip('. ')}. {MANDATORY_BACK_VIEW_VIDEO_RULE}"
    return cleaned[:1650]


VISUAL_ASSET_MODES: Dict[str, Dict[str, str]] = {
    "auto": {
        "id": "auto",
        "icon": "✨",
        "name_ar": "تلقائي حسب نوع الموشن (موصى به)",
        "desc_ar": "يختار تلقائيًا الأنسب لكل نمط: فيكتور للـ Flat/Whiteboard، قصاصات مقصوصة للـ Collage/Character، صور حقيقية/3D للـ 3D، وفيديوهات AI للخلفيات الفيديوية.",
    },
    "vector_svg": {
        "id": "vector_svg",
        "icon": "📐",
        "name_ar": "رسوم وأيقونات فيكتور (Vector SVG)",
        "desc_ar": "أيقونات ورسوم متجهة فائقة الدقة وقابلة للتحريك الخطي دون كلفة توليد صور.",
    },
    "icons_cards": {
        "id": "icons_cards",
        "icon": "🧩",
        "name_ar": "أيقونات وبطاقات منظّمة (Icons & Cards)",
        "desc_ar": "شارات وأيقونات هندسية وبطاقات واجهة نظيفة تبرز النصوص والحركة.",
    },
    "ai_cutout": {
        "id": "ai_cutout",
        "icon": "✂️",
        "name_ar": "تقطيع وقص صور بالذكاء الاصطناعي (Cutout PNG)",
        "desc_ar": "يولّد عناصر وشخصيات ومعالم ثم يقصّ خلفيتها تلقائيًا إلى PNG شفافة (أو قصاصات ورقية للكولاج).",
    },
    "ai_realistic": {
        "id": "ai_realistic",
        "icon": "🖼️",
        "name_ar": "صور حقيقية / ثلاثية الأبعاد بنماذج الصور (AI)",
        "desc_ar": "يولّد صورًا سينمائية أو مجسمات 3D مخصّصة لكل مشهد عبر نموذج الصور المختار.",
    },
    "ai_video_bg": {
        "id": "ai_video_bg",
        "icon": "🎥",
        "name_ar": "خلفيات فيديو متحركة بنموذج الفيديو (AI Video)",
        "desc_ar": "يولّد مقاطع فيديو MP4 سينمائية مناسبة لسياق كل مشهد تتحرك خلف الشرح (بتوجيه حتمي: جميع الكائنات الحية من الخلف فقط).",
    },
}


def resolve_motion_style(style_id: Optional[str]) -> Dict[str, Any]:
    sid = str(style_id or "flat_kinetic_mix").strip().lower()
    return MOTION_STYLES.get(sid) or MOTION_STYLES["flat_kinetic_mix"]


def resolve_asset_mode(asset_mode: Optional[str], style_id: Optional[str] = None) -> str:
    mode = str(asset_mode or "auto").strip().lower()
    if mode in ("vector_svg", "icons_cards", "ai_cutout", "ai_realistic", "ai_video_bg"):
        return mode
    st = resolve_motion_style(style_id)
    return str(st.get("default_asset_mode") or "vector_svg")


# =============================================================================
# 2) محرك تقطيع وقص خلفية الصور تلقائيًا (AI Background Cutout -> Transparent PNG)
# =============================================================================
def _apply_editorial_halftone_rgba(im: "Image.Image") -> "Image.Image":
    """
    تحويل قصاصة RGBA إلى أسلوب طباعة صحفية نقطية (Vox Editorial B&W Halftone)
    مع الحفاظ التام على قناة الشفافية وحواف القصّ النظيفة.
    """
    from PIL import Image, ImageDraw, ImageOps

    rgba = im.convert("RGBA")
    w, h = rgba.size
    alpha = rgba.split()[3]

    # تحويل لتدرج رمادي عالي التباين بطابع صحفي
    gray = ImageOps.autocontrast(ImageOps.grayscale(rgba.convert("RGB")), cutoff=3)

    # شبكة نقط طباعة مائلة (staggered 45° newsprint screen) سريعة عبر BOX downsampling
    step = max(5, min(8, int(round(min(w, h) / 115.0))))
    cols = max(1, (w + step - 1) // step)
    rows = max(1, (h + step - 1) // step)
    small = gray.resize((cols, rows), Image.Resampling.BOX)
    s_px = small.load()

    # سطح ورق جرائد دافئ مع نقاط حبر طباعي داكن
    dots_canvas = Image.new("RGB", (w, h), (242, 236, 222))
    draw = ImageDraw.Draw(dots_canvas)
    max_r = step * 0.62
    for ry in range(rows):
        cy = int((ry + 0.5) * step)
        row_shift = (step // 2) if (ry % 2 == 1) else 0
        for rx in range(cols):
            lum = s_px[rx, ry]
            darkness = max(0.0, min(1.0, (245.0 - float(lum)) / 245.0))
            if darkness < 0.06:
                continue
            r = max(1.0, (darkness ** 0.85) * max_r)
            cx = int((rx + 0.5) * step) + row_shift
            if cx - r >= w:
                continue
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(20, 17, 15))

    # مزج لطيف (78% نقط الطباعة + 22% تفاصيل التدرج الرمادي) لضمان وضوح الملامح والتفاصيل الدقيقة
    gray_warm = ImageOps.colorize(gray, black=(18, 15, 13), white=(244, 238, 225))
    blended = Image.blend(gray_warm, dots_canvas, 0.78).convert("RGBA")
    blended.putalpha(alpha)
    return blended


def cutout_image_to_rgba_png(
    raw_image_bytes: bytes,
    sticker_border: bool = False,
    tolerance: int = 44,
    max_dim: int = 960,
    halftone: bool = False,
    accent_stroke_color: Optional[Tuple[int, int, int]] = None,
    accent_offset: Tuple[int, int] = (-14, 12),
) -> bytes:
    """
    قصّ خلفية الصورة المولَّدة بالذكاء الاصطناعي تلقائيًا إلى PNG شفافة عبر تتبّع الحواف المتصلة (Edge Flood-Fill)
    مع تنعيم الحواف (Anti-aliased Feathering)، ودعم:
    - إطار قصاصة ورقية بيضاء (`sticker_border`)
    - فلتر الطباعة الصحفية النقطية أبيض وأسود (`halftone`) لطبقة Vox الوسطى
    - ظل/إطار لوني حاد مُزاح خلف القصاصة (`accent_stroke_color`, `accent_offset`) لصناعة بروز ثلاثي الأبعاد.
    """
    from PIL import Image, ImageFilter

    im = Image.open(io.BytesIO(raw_image_bytes)).convert("RGBA")
    if max(im.size) > max_dim:
        im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    w, h = im.size
    px = im.load()

    # أخذ عينات ألوان من الزوايا والحواف لتحديد لون الخلفية الموحّد تلقائيًا
    samples: List[Tuple[int, int, int]] = []
    step_x = max(1, w // 12)
    step_y = max(1, h // 12)
    for x in range(0, w, step_x):
        samples.append(px[x, 0][:3])
        samples.append(px[x, h - 1][:3])
    for y in range(0, h, step_y):
        samples.append(px[0, y][:3])
        samples.append(px[w - 1, y][:3])

    # استخدام الوسيط (median) لمقاومة أي شوائب فردية على الحافة
    rs = sorted(c[0] for c in samples)
    gs = sorted(c[1] for c in samples)
    bs = sorted(c[2] for c in samples)
    mid = len(samples) // 2
    bg_r, bg_g, bg_b = rs[mid], gs[mid], bs[mid]

    tol_sq = tolerance * tolerance
    soft_tol_sq = int((tolerance * 1.55) ** 2)

    visited = bytearray(w * h)
    bg_mask = bytearray(w * h)
    q: deque[Tuple[int, int]] = deque()

    def _dist_sq(x: int, y: int) -> int:
        r, g, b, _ = px[x, y]
        dr = r - bg_r
        dg = g - bg_g
        db = b - bg_b
        return dr * dr + dg * dg + db * db

    for x in range(w):
        for y in (0, h - 1):
            idx = y * w + x
            if not visited[idx] and _dist_sq(x, y) <= soft_tol_sq:
                visited[idx] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            idx = y * w + x
            if not visited[idx] and _dist_sq(x, y) <= soft_tol_sq:
                visited[idx] = 1
                q.append((x, y))

    removed_pixels = 0
    while q:
        cx, cy = q.popleft()
        c_idx = cy * w + cx
        d2 = _dist_sq(cx, cy)
        if d2 <= soft_tol_sq:
            bg_mask[c_idx] = 255 if d2 <= tol_sq else int(255 * (soft_tol_sq - d2) / max(1, soft_tol_sq - tol_sq))
            if bg_mask[c_idx] > 180:
                removed_pixels += 1
            for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                if 0 <= nx < w and 0 <= ny < h:
                    n_idx = ny * w + nx
                    if not visited[n_idx]:
                        visited[n_idx] = 1
                        if _dist_sq(nx, ny) <= soft_tol_sq:
                            q.append((nx, ny))

    # حماية: إن كانت الصورة ذات خلفية معقدة لم يُقص منها شيء يُذكر أو قُصت كلها، نعيدها بإطار ناعم
    ratio = removed_pixels / float(max(1, w * h))
    if 0.04 < ratio < 0.94:
        alpha_img = Image.new("L", (w, h), 255)
        a_px = alpha_img.load()
        for y in range(h):
            row_off = y * w
            for x in range(w):
                m = bg_mask[row_off + x]
                if m:
                    a_px[x, y] = max(0, 255 - m)
        # تنعيم طفيف لقناة الشفافية لإزالة التعرّج
        alpha_img = alpha_img.filter(ImageFilter.GaussianBlur(radius=0.8))
        im.putalpha(alpha_img)

        # قصّ الفراغ الشفاف حول العنصر مع هامش مريح
        bbox = im.getbbox()
        if bbox:
            pad = 18 if sticker_border else 8
            x0 = max(0, bbox[0] - pad)
            y0 = max(0, bbox[1] - pad)
            x1 = min(w, bbox[2] + pad)
            y1 = min(h, bbox[3] + pad)
            im = im.crop((x0, y0, x1, y1))

    if halftone:
        im = _apply_editorial_halftone_rgba(im)

    parsed_accent: Optional[Tuple[int, int, int]] = None
    if isinstance(accent_stroke_color, (tuple, list)) and len(accent_stroke_color) >= 3:
        try:
            parsed_accent = (
                max(0, min(255, int(accent_stroke_color[0]))),
                max(0, min(255, int(accent_stroke_color[1]))),
                max(0, min(255, int(accent_stroke_color[2]))),
            )
        except Exception:
            parsed_accent = None

    if sticker_border or parsed_accent is not None:
        # إضافة حد ورقي أبيض ناصع + اختياريًا ظل/إطار لوني حاد مُزاح خلف القصاصة (أسلوب Vox)
        bw, bh = im.size
        ox, oy = (int(accent_offset[0]), int(accent_offset[1])) if parsed_accent is not None else (0, 0)
        ox = max(-40, min(40, ox))
        oy = max(-40, min(40, oy))
        pad_b = 20 if sticker_border else 10
        extra_l = max(0, -ox)
        extra_r = max(0, ox)
        extra_t = max(0, -oy)
        extra_b = max(0, oy)

        total_w = bw + pad_b * 2 + extra_l + extra_r + 12
        total_h = bh + pad_b * 2 + extra_t + extra_b + 12
        base_x = pad_b + extra_l
        base_y = pad_b + extra_t

        fg_canvas = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
        fg_canvas.paste(im, (base_x, base_y), im)
        fg_alpha = fg_canvas.split()[3]

        out = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))

        # 1) الظل اللوني الحاد المُزاح خلف القصاصة (Vox Offset Marker Silhouette)
        if parsed_accent is not None:
            accent_dilated = fg_alpha.filter(ImageFilter.MaxFilter(size=13 if sticker_border else 9)).filter(
                ImageFilter.GaussianBlur(radius=0.8)
            )
            accent_mask = accent_dilated.point(lambda v: 255 if v > 70 else int(v * 3))
            accent_layer = Image.new("RGBA", (total_w, total_h), (*parsed_accent, 255))
            accent_layer.putalpha(accent_mask)
            # إزاحة صريحة للطبقة اللونية خلف القصاصة مع حماية حدود اللوحة
            shifted_accent = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
            shifted_accent.paste(accent_layer, (ox, oy), accent_layer)
            out.alpha_composite(shifted_accent)

        # 2) الإطار الورقي الأبيض والظل الناعم
        if sticker_border:
            dilated = fg_alpha.filter(ImageFilter.MaxFilter(size=15)).filter(ImageFilter.GaussianBlur(radius=1.0))
            border_mask = dilated.point(lambda v: 255 if v > 80 else int(v * 3))
            paper_layer = Image.new("RGBA", (total_w, total_h), (252, 249, 240, 255))
            paper_layer.putalpha(border_mask)
            shadow = Image.new("RGBA", (total_w, total_h), (15, 23, 42, 92))
            shadow_alpha = border_mask.filter(ImageFilter.GaussianBlur(radius=6))
            shadow.putalpha(shadow_alpha)
            shifted_shadow = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
            shifted_shadow.paste(shadow, (4, 7), shadow)
            out.alpha_composite(shifted_shadow)
            out.alpha_composite(paper_layer)

        # 3) القصاصة نفسها فوق كل شيء
        out.alpha_composite(fg_canvas)
        im = out

    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


# =============================================================================
# 3) مجلد المؤثرات الصوتية المخصّص للحركة (Motion SFX Folder + Real Audio Mixer)
# =============================================================================
_SFX_CUE_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "whoosh": ("whoosh", "swoosh", "swish", "transition", "wipe", "wind", "انتقال", "وش", "هواء"),
    "pop": ("pop", "bubble", "bloop", "blip", "appear", "card", "فقاعة", "بوب", "ظهور"),
    "arrow": ("arrow", "slide", "zip", "glide", "sweep", "سهم", "انزلاق", "مسار"),
    "stamp": ("stamp", "thud", "pin", "drop", "chime", "ding", "bell", "ختم", "دبوس", "رنين"),
    "sparkle": ("sparkle", "magic", "shimmer", "shine", "fanfare", "outro", "intro", "بريق", "خاتمة", "مقدمة"),
    "click": ("click", "tap", "mouse", "button", "switch", "key", "نقر", "زر", "فأرة"),
    "notify": ("notify", "notification", "ping", "alert", "toast", "إشعار", "تنبيه"),
    "paper": ("paper", "cutout", "rip", "tear", "page", "flip", "shutter", "camera", "ورق", "قصاصة", "كولاج"),
    "pen": ("pen", "write", "sketch", "draw", "marker", "chalk", "pencil", "قلم", "رسم", "سبورة"),
    "hit": ("hit", "impact", "boom", "punch", "slam", "kinetic", "ضربة", "إيقاع"),
}


def classify_sfx_filename(filename: str) -> str:
    low = str(filename or "").strip().lower()
    for cue, kws in _SFX_CUE_KEYWORDS.items():
        if any(kw in low for kw in kws):
            return cue
    return "pop"


def _write_mono_wav(path: Path, samples: List[float], sr: int = 44100) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = max((abs(s) for s in samples), default=1.0)
    scale = 0.88 / peak if peak > 0.88 else 1.0
    pcm = bytearray()
    for s in samples:
        v = max(-1.0, min(1.0, s * scale))
        pcm.extend(struct.pack("<h", int(round(v * 32767.0))))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(pcm))


def ensure_builtin_sfx_folder() -> Path:
    """ضمان وجود مجلد المؤثرات الصوتية الافتراضي `web_ui/motion_sfx/` مشحونًا بأصوات حركة استوديوية جاهزة."""
    BUILTIN_SFX_DIR.mkdir(parents=True, exist_ok=True)
    sr = 44100
    rng = random.Random(202612)

    def _gen_whoosh() -> List[float]:
        n = int(0.36 * sr)
        lp = 0.0
        out = []
        for i in range(n):
            u = i / float(n)
            env = math.sin(math.pi * u) ** 1.45
            alpha = 0.03 + 0.19 * math.sin(math.pi * u)
            lp += alpha * (rng.uniform(-1.0, 1.0) - lp)
            tone = math.sin(2 * math.pi * (180 + 420 * u) * (i / sr)) * 0.14
            out.append((lp * 0.65 + tone) * env * 0.8)
        return out

    def _gen_pop() -> List[float]:
        n = int(0.11 * sr)
        ph = 0.0
        out = []
        for i in range(n):
            u = i / float(n)
            env = ((1.0 - u) ** 2.3) * min(1.0, u * 24.0)
            freq = 330.0 + 460.0 * math.exp(-u * 7.5)
            ph += 2 * math.pi * freq / sr
            out.append(math.sin(ph) * env * 0.75)
        return out

    def _gen_arrow() -> List[float]:
        n = int(0.19 * sr)
        ph = 0.0
        lp = 0.0
        out = []
        for i in range(n):
            u = i / float(n)
            env = math.sin(math.pi * u) * (1.0 - 0.25 * u)
            freq = 440.0 + 580.0 * (u ** 0.8)
            ph += 2 * math.pi * freq / sr
            lp += 0.14 * (rng.uniform(-1.0, 1.0) - lp)
            out.append((math.sin(ph) * 0.55 + lp * 0.35) * env * 0.6)
        return out

    def _gen_stamp() -> List[float]:
        n = int(0.32 * sr)
        out = [0.0] * n
        for freq, off, amp in ((523.25, 0.0, 0.42), (783.99, 0.045, 0.34), (150.0, 0.0, 0.30)):
            s0 = int(off * sr)
            for i in range(n - s0):
                t = i / float(sr)
                decay = 14.0 if freq < 200 else 7.2
                env = math.exp(-t * decay) * min(1.0, t * 140.0)
                out[s0 + i] += (math.sin(2 * math.pi * freq * t) + 0.2 * math.sin(4 * math.pi * freq * t)) * env * amp
        return out

    def _gen_sparkle() -> List[float]:
        n = int(0.62 * sr)
        out = [0.0] * n
        for freq, off in ((523.25, 0.0), (659.25, 0.065), (783.99, 0.13), (1046.5, 0.195)):
            s0 = int(off * sr)
            for i in range(n - s0):
                t = i / float(sr)
                env = math.exp(-t * 5.2) * min(1.0, t * 90.0)
                out[s0 + i] += (math.sin(2 * math.pi * freq * t) + 0.22 * math.sin(4 * math.pi * freq * t)) * env * 0.32
        return out

    def _gen_click() -> List[float]:
        n = int(0.055 * sr)
        out = []
        for i in range(n):
            t = i / float(sr)
            env = math.exp(-t * 110.0)
            sig = math.sin(2 * math.pi * 1650 * t) * 0.5 + math.sin(2 * math.pi * 3100 * t) * 0.3 + rng.uniform(-0.35, 0.35)
            out.append(sig * env * 0.85)
        return out

    def _gen_notify() -> List[float]:
        n = int(0.38 * sr)
        out = [0.0] * n
        for freq, off in ((880.0, 0.0), (1318.5, 0.08)):
            s0 = int(off * sr)
            for i in range(n - s0):
                t = i / float(sr)
                env = math.exp(-t * 8.5) * min(1.0, t * 120.0)
                out[s0 + i] += math.sin(2 * math.pi * freq * t) * env * 0.48
        return out

    def _gen_paper() -> List[float]:
        n = int(0.24 * sr)
        hp_prev = 0.0
        lp = 0.0
        out = []
        for i in range(n):
            u = i / float(n)
            env = (math.sin(math.pi * u) ** 1.1) * (1.0 - 0.3 * u)
            raw = rng.uniform(-1.0, 1.0)
            hp = raw - hp_prev * 0.86
            hp_prev = raw
            lp += 0.28 * (hp - lp)
            crackle = 1.4 if (i % 730 < 55) else 0.75
            out.append(lp * env * crackle * 0.72)
        return out

    def _gen_pen() -> List[float]:
        n = int(0.28 * sr)
        hp_prev = 0.0
        lp = 0.0
        out = []
        for i in range(n):
            u = i / float(n)
            env = math.sin(math.pi * u) ** 0.8
            raw = rng.uniform(-1.0, 1.0)
            hp = raw - hp_prev * 0.92
            hp_prev = raw
            lp += 0.34 * (hp - lp)
            mod = 0.7 + 0.3 * math.sin(2 * math.pi * 16.0 * (i / sr))
            out.append(lp * env * mod * 0.58)
        return out

    def _gen_hit() -> List[float]:
        n = int(0.22 * sr)
        ph = 0.0
        out = []
        for i in range(n):
            t = i / float(sr)
            env = math.exp(-t * 16.0) * min(1.0, t * 250.0)
            freq = 68.0 + 185.0 * math.exp(-t * 28.0)
            ph += 2 * math.pi * freq / sr
            snap = rng.uniform(-0.4, 0.4) * math.exp(-t * 85.0)
            out.append((math.sin(ph) * 0.85 + snap) * env * 0.85)
        return out

    generators = {
        "whoosh_transition.wav": _gen_whoosh,
        "pop_bubble.wav": _gen_pop,
        "arrow_slide.wav": _gen_arrow,
        "stamp_impact.wav": _gen_stamp,
        "sparkle_reveal.wav": _gen_sparkle,
        "ui_click.wav": _gen_click,
        "ui_notify.wav": _gen_notify,
        "paper_cutout.wav": _gen_paper,
        "pen_sketch.wav": _gen_pen,
        "kinetic_hit.wav": _gen_hit,
    }
    for fname, fn in generators.items():
        fpath = BUILTIN_SFX_DIR / fname
        if not fpath.is_file() or fpath.stat().st_size < 256:
            _write_mono_wav(fpath, fn(), sr=sr)
    return BUILTIN_SFX_DIR


def list_sfx_folder(
    user_sfx_dir: Optional[Path] = None,
    custom_folder: str = "",
) -> Dict[str, Any]:
    """استعراض كافة ملفات المؤثرات الصوتية في المجلد المخصّص (المجلد المحلي + مرفوعات المستخدم + المكتبة المدمجة)."""
    ensure_builtin_sfx_folder()
    entries: List[Dict[str, Any]] = []

    def _scan(folder: Optional[Path], scope: str) -> None:
        if not folder or not folder.is_dir():
            return
        try:
            for item in sorted(folder.iterdir()):
                if not item.is_file():
                    continue
                if item.suffix.lower() not in SUPPORTED_AUDIO_EXTS:
                    continue
                entries.append({
                    "name": item.name,
                    "scope": scope,
                    "cue": classify_sfx_filename(item.name),
                    "size_kb": max(1, round(item.stat().st_size / 1024)),
                    "path": str(item),
                })
        except Exception:
            pass

    custom_path: Optional[Path] = None
    custom_valid = False
    if custom_folder and str(custom_folder).strip():
        cp = Path(str(custom_folder).strip()).expanduser()
        if cp.is_dir():
            custom_path = cp
            custom_valid = True
            _scan(cp, "custom")

    if user_sfx_dir:
        user_sfx_dir.mkdir(parents=True, exist_ok=True)
        _scan(user_sfx_dir, "user")

    _scan(BUILTIN_SFX_DIR, "builtin")

    return {
        "builtin_dir": str(BUILTIN_SFX_DIR),
        "user_dir": str(user_sfx_dir) if user_sfx_dir else "",
        "custom_folder": str(custom_folder or "").strip(),
        "custom_folder_valid": custom_valid,
        "count": len(entries),
        "user_count": sum(1 for e in entries if e["scope"] in ("user", "custom")),
        "builtin_count": sum(1 for e in entries if e["scope"] == "builtin"),
        "files": entries,
    }


def _load_audio_mono_float(path: Path, sr: int = 44100) -> Optional[List[float]]:
    """قراءة أي ملف صوتي (WAV مباشرة، أو MP3/OGG/M4A/AAC عبر FFmpeg) وتحويله إلى عينات Mono Float."""
    if not path.is_file():
        return None
    if path.suffix.lower() == ".wav":
        try:
            with wave.open(str(path), "rb") as wf:
                nch = wf.getnchannels()
                sw = wf.getsampwidth()
                rate = wf.getframerate()
                frames = wf.readframes(wf.getnframes())
            if sw == 2 and rate == sr:
                vals = struct.unpack(f"<{len(frames)//2}h", frames)
                if nch == 1:
                    return [v / 32768.0 for v in vals]
                return [sum(vals[i:i + nch]) / (nch * 32768.0) for i in range(0, len(vals), nch)]
        except Exception:
            pass

    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if not ffmpeg or not os.path.exists(ffmpeg):
        return None
    try:
        proc = subprocess.run(
            [
                ffmpeg, "-y", "-i", str(path),
                "-ac", "1", "-ar", str(sr), "-f", "s16le", "-t", "3.0", "pipe:1",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=15,
            check=False,
        )
        raw = proc.stdout or b""
        if len(raw) < 4:
            return None
        vals = struct.unpack(f"<{len(raw)//2}h", raw[: (len(raw) // 2) * 2])
        return [v / 32768.0 for v in vals]
    except Exception:
        return None


# تعيين المؤثرات المناسبة لكل نمط موشن
_STYLE_CUE_REMAP: Dict[str, Dict[str, str]] = {
    "whiteboard": {"whoosh": "paper", "pop": "pen", "arrow": "pen", "stamp": "stamp", "sparkle": "sparkle"},
    "collage_cutout": {"whoosh": "paper", "pop": "paper", "arrow": "whoosh", "stamp": "stamp", "sparkle": "sparkle"},
    "ui_saas": {"whoosh": "whoosh", "pop": "click", "arrow": "click", "stamp": "notify", "sparkle": "notify"},
    "kinetic_typography": {"whoosh": "whoosh", "pop": "hit", "arrow": "whoosh", "stamp": "hit", "sparkle": "sparkle"},
    "minimal": {"whoosh": "whoosh", "pop": "pop", "arrow": "arrow", "stamp": "notify", "sparkle": "sparkle"},
}


def mix_sfx_from_folder(
    cues: List[Tuple[float, str]],
    total_duration: float,
    out_wav_path: str,
    *,
    user_sfx_dir: Optional[Path] = None,
    custom_folder: str = "",
    motion_style: str = "flat_kinetic_mix",
    sr: int = 44100,
) -> Dict[str, Any]:
    """
    مزج مسار المؤثرات الصوتية النهائي (`sfx.wav`) بسحب الأصوات الفعلية من المجلد المخصّص للحركة
    (أولوية لمجلد المستخدم المحلي والمرفوعات، ثم مكتبة `web_ui/motion_sfx/` المدمجة).
    """
    info = list_sfx_folder(user_sfx_dir=user_sfx_dir, custom_folder=custom_folder)
    files = info["files"]
    if not files:
        return {"ok": False, "used_files": [], "folder_files_count": 0}

    # تجميع الملفات حسب النوع مع أولوية للملفات المخصّصة من المستخدم ثم المدمجة
    by_cue_user: Dict[str, List[Path]] = {}
    by_cue_builtin: Dict[str, List[Path]] = {}
    all_user_paths: List[Path] = []
    for f in files:
        p = Path(f["path"])
        c = str(f["cue"] or "pop")
        if f["scope"] in ("custom", "user"):
            by_cue_user.setdefault(c, []).append(p)
            all_user_paths.append(p)
        else:
            by_cue_builtin.setdefault(c, []).append(p)

    dur = max(1.0, float(total_duration or 10.0))
    n_samples = int(round(dur * sr)) + sr // 2
    buf = [0.0] * n_samples
    cache: Dict[str, Optional[List[float]]] = {}
    used_names: List[str] = []
    remap = _STYLE_CUE_REMAP.get(str(motion_style or "").strip().lower(), {})

    def _pick_file(cue: str, idx: int) -> Optional[Path]:
        c = remap.get(cue, cue)
        if by_cue_user.get(c):
            lst = by_cue_user[c]
            return lst[idx % len(lst)]
        if by_cue_user.get(cue):
            lst = by_cue_user[cue]
            return lst[idx % len(lst)]
        if all_user_paths:
            # إذا أضاف المستخدم أصواتًا بأسماء مخصّصة نستخدمها بالتناوب مباشرةً بأولوية على المدمج
            return all_user_paths[idx % len(all_user_paths)]
        if by_cue_builtin.get(c):
            lst = by_cue_builtin[c]
            return lst[idx % len(lst)]
        if by_cue_builtin.get(cue):
            lst = by_cue_builtin[cue]
            return lst[idx % len(lst)]
        if by_cue_builtin.get("pop"):
            return by_cue_builtin["pop"][0]
        return Path(files[0]["path"])

    for idx, (t0, kind) in enumerate(cues):
        if t0 < 0 or t0 > dur:
            continue
        chosen = _pick_file(str(kind or "pop"), idx)
        if not chosen:
            continue
        key = str(chosen)
        if key not in cache:
            cache[key] = _load_audio_mono_float(chosen, sr=sr)
        clip = cache[key]
        if not clip:
            continue
        if chosen.name not in used_names:
            used_names.append(chosen.name)
        start = int(t0 * sr)
        gain = 0.52 if kind in ("whoosh", "paper") else 0.44
        max_len = min(len(clip), n_samples - start)
        for i in range(max_len):
            buf[start + i] += clip[i] * gain

    _write_mono_wav(Path(out_wav_path), buf, sr=sr)
    return {
        "ok": True,
        "used_files": used_names,
        "folder_files_count": len(files),
        "user_files_count": info["user_count"],
    }


# =============================================================================
# 4) أنماط CSS وحركات GSAP المخصّصة لكل نوع من أنماط الموشن الـ 10
# =============================================================================
def get_style_gsap_profile(motion_style: str) -> Dict[str, Any]:
    """ملف حركة GSAP مخصّص لكل نمط موشن حتى تختلف الحركة الفعلية بين الأنماط العشرة."""
    st = str(motion_style or "flat_kinetic_mix").strip().lower()
    profiles: Dict[str, Dict[str, Any]] = {
        "collage_cutout": {
            "card_from": "{ y: -70, scale: 0.72, rotation: -8, opacity: 0, duration: 0.62, ease: 'back.out(2.0)' }",
            "title_from": "{ y: -55, rotation: -4, scale: 0.85, opacity: 0, duration: 0.68, ease: 'back.out(1.8)' }",
            "exit_to": "{ y: 40, rotation: 3, opacity: 0, duration: 0.36, ease: 'power2.in' }",
        },
        "whiteboard": {
            "card_from": "{ clipPath: 'inset(0 0 0 100%)', opacity: 0.15, duration: 0.72, ease: 'power2.inOut' }",
            "title_from": "{ clipPath: 'inset(0 0 0 100%)', opacity: 0.2, duration: 0.78, ease: 'power2.inOut' }",
            "exit_to": "{ opacity: 0, y: -14, duration: 0.32, ease: 'power2.in' }",
        },
        "kinetic_typography": {
            "card_from": "{ x: 110, skewX: -8, scale: 0.88, opacity: 0, duration: 0.44, ease: 'expo.out' }",
            "title_from": "{ scale: 1.42, skewX: -6, opacity: 0, duration: 0.52, ease: 'expo.out' }",
            "exit_to": "{ x: -120, skewX: 6, opacity: 0, duration: 0.30, ease: 'expo.in' }",
        },
        "motion_3d": {
            "card_from": "{ rotationX: 28, rotationY: -16, z: -120, y: 40, opacity: 0, transformPerspective: 1200, duration: 0.72, ease: 'power3.out' }",
            "title_from": "{ rotationX: -24, z: -160, scale: 0.88, opacity: 0, transformPerspective: 1200, duration: 0.78, ease: 'power3.out' }",
            "exit_to": "{ rotationY: 16, z: -100, opacity: 0, transformPerspective: 1200, duration: 0.38, ease: 'power2.in' }",
        },
        "ui_saas": {
            "card_from": "{ y: 36, scale: 0.93, opacity: 0, duration: 0.54, ease: 'power4.out' }",
            "title_from": "{ y: 28, scale: 0.96, opacity: 0, duration: 0.56, ease: 'power4.out' }",
            "exit_to": "{ y: -24, scale: 0.97, opacity: 0, duration: 0.32, ease: 'power3.in' }",
        },
        "minimal": {
            "card_from": "{ y: 16, opacity: 0, duration: 0.78, ease: 'power2.out' }",
            "title_from": "{ y: 18, opacity: 0, duration: 0.82, ease: 'power2.out' }",
            "exit_to": "{ opacity: 0, duration: 0.40, ease: 'power1.inOut' }",
        },
        "flat_2d": {
            "card_from": "{ y: 48, scale: 0.82, opacity: 0, duration: 0.52, ease: 'back.out(1.9)' }",
            "title_from": "{ y: 60, scale: 0.86, opacity: 0, duration: 0.56, ease: 'back.out(1.7)' }",
            "exit_to": "{ scale: 0.92, opacity: 0, duration: 0.32, ease: 'power2.in' }",
        },
        "character_based": {
            "card_from": "{ y: 52, scale: 0.78, rotation: 3, opacity: 0, duration: 0.62, ease: 'back.out(2.1)' }",
            "title_from": "{ scale: 0.75, y: 35, opacity: 0, duration: 0.64, ease: 'back.out(2.0)' }",
            "exit_to": "{ scale: 0.88, opacity: 0, duration: 0.34, ease: 'power2.in' }",
        },
        "animated_infographics": {
            "card_from": "{ x: 64, opacity: 0, duration: 0.52, ease: 'power3.out' }",
            "title_from": "{ y: 32, opacity: 0, duration: 0.56, ease: 'power3.out' }",
            "exit_to": "{ x: -48, opacity: 0, duration: 0.32, ease: 'power2.in' }",
        },
        "flat_kinetic_mix": {
            "card_from": "{ y: 38, scale: 0.90, opacity: 0, duration: 0.50, ease: 'back.out(1.5)' }",
            "title_from": "{ y: 44, scale: 0.94, opacity: 0, duration: 0.56, ease: 'expo.out' }",
            "exit_to": "{ scale: 1.05, opacity: 0, duration: 0.34, ease: 'power2.in' }",
        },
    }
    return profiles.get(st) or profiles["flat_kinetic_mix"]


def build_motion_style_css(motion_style: str) -> str:
    """توليد طبقة CSS فنية شاملة ومميّزة لكل نمط من أنماط الموشن الـ 10 وتطابق جميع محددات HyperFrames و Instant."""
    st = str(motion_style or "flat_kinetic_mix").strip().lower()
    all_cards = (
        ".pillar-st-card, .cause-card, .prayer-stage, .dt-panel, .quiz-bubble, "
        ".lm-card, .outro-card, .pillar-card, .tl-card, .branch-card, .step-card, .case-card, .quote-box"
    )
    common_cutout_css = """
  .scene-hero-media {
    display: flex;
    align-items: center;
    justify-content: center;
    margin: 8px auto 14px;
    max-width: 92%;
    z-index: 12;
    position: relative;
  }
  .scene-cutout-hero {
    height: 260px;
    max-width: 440px;
    object-fit: contain;
    filter: drop-shadow(0 18px 28px rgba(0, 0, 0, 0.30));
  }
  .scene-cutout-badge {
    height: 195px;
    max-width: 320px;
    object-fit: contain;
    filter: drop-shadow(0 14px 22px rgba(0, 0, 0, 0.28));
  }
  .scene-realistic-banner {
    width: 560px;
    max-width: 90%;
    height: 230px;
    border-radius: 22px;
    overflow: hidden;
    border: 2.5px solid var(--gold);
    box-shadow: 0 22px 54px rgba(0,0,0,0.40);
  }
  .scene-realistic-banner img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }
  .scene-cutout-wrap {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    margin: 6px auto 10px;
    z-index: 12;
  }
  .scene-cutout-img {
    max-width: 100%;
    max-height: 100%;
    object-fit: contain;
    filter: drop-shadow(0 16px 24px rgba(0, 0, 0, 0.30));
  }
"""
    if st == "whiteboard":
        return common_cutout_css + f"""
  :root {{
    --bg-deep: #ffffff;
    --bg-mid: #f8fafc;
    --card: #ffffff;
    --card-dark: #f1f5f9;
    --gold: #0f766e;
    --gold-dim: rgba(15, 23, 42, 0.26);
    --emerald: #0d9488;
    --emerald-soft: rgba(13, 148, 136, 0.12);
    --sky: #1d4ed8;
    --sky-soft: rgba(29, 78, 216, 0.10);
    --text: #0f172a;
    --muted: #334155;
  }}
  html, body, #root {{
    background:
      radial-gradient(#cbd5e1 1.35px, transparent 1.35px) 0 0 / 26px 26px,
      linear-gradient(180deg, #ffffff 0%, #f8fafc 100%) !important;
    color: #0f172a !important;
  }}
  .bg-star-pat, .orb, .bg-grid, .global-ai-vignette {{ display: none !important; }}
  .hud-brand, .hud-chapter {{
    background: #ffffff !important;
    border: 2.5px solid #0f172a !important;
    color: #0f172a !important;
    box-shadow: 4px 4px 0 #0f172a !important;
  }}
  .c1-title, .sec-hd h2 {{
    color: #0f172a !important;
    text-shadow: none !important;
    background: linear-gradient(180deg, transparent 58%, rgba(250, 204, 21, 0.55) 58%, rgba(250, 204, 21, 0.55) 92%, transparent 92%);
    padding: 0 14px;
    display: inline-block;
  }}
  .c1-sub, .sec-hd p, .pillar-st-card p, .cause-card p, .outro-sum, .lm-role, .dt-item, .quiz-text {{
    color: #1e293b !important;
    text-shadow: none !important;
  }}
  {all_cards} {{
    background: #ffffff !important;
    border: 3px solid #0f172a !important;
    border-radius: 18px 24px 16px 22px !important;
    box-shadow: 7px 7px 0 rgba(15, 23, 42, 0.16) !important;
    color: #0f172a !important;
    backdrop-filter: none !important;
  }}
  .dt-item {{ background: #f8fafc !important; border: 2px dashed #475569 !important; }}
  .pillar-st-card h3, .cause-card h3, .lm-top, .outro-quote {{ color: #0f766e !important; }}
  .c1-kicker, .c1-pill, .src-chip, .map-stat {{
    background: #fef9c3 !important;
    border: 2.5px solid #0f172a !important;
    color: #0f172a !important;
  }}
  .sub-pill {{
    background: #ffffff !important;
    border: 2.5px solid #0f172a !important;
    color: #0f172a !important;
    box-shadow: 5px 5px 0 rgba(15, 23, 42, 0.18) !important;
  }}
"""
    if st == "collage_cutout":
        return common_cutout_css + f"""
  :root {{
    --bg-deep: #ead9bc;
    --bg-mid: #f5ead4;
    --card: #fffdf7;
    --card-dark: #f3e6cc;
    --gold: #9a3412;
    --gold-dim: rgba(120, 53, 15, 0.34);
    --emerald: #115e59;
    --emerald-soft: rgba(17, 94, 89, 0.13);
    --sky: #9f1239;
    --sky-soft: rgba(159, 18, 57, 0.11);
    --text: #1f1710;
    --muted: #574330;
  }}
  html, body, #root {{
    background:
      repeating-linear-gradient(45deg, rgba(120, 53, 15, 0.045) 0 2px, transparent 2px 16px),
      radial-gradient(120% 100% at 50% 18%, #f6ebd6 0%, #e4cfa8 100%) !important;
    color: #1f1710 !important;
  }}
  .bg-star-pat, .orb, .global-ai-vignette {{ display: none !important; }}
  .bg-grid {{
    opacity: 0.32 !important;
    background-image: linear-gradient(rgba(120, 53, 15, 0.10) 1px, transparent 1px), linear-gradient(90deg, rgba(120, 53, 15, 0.10) 1px, transparent 1px) !important;
    background-size: 44px 44px !important;
  }}
  .hud-brand, .hud-chapter {{
    background: #fffdf7 !important;
    border: 2px dashed #9a3412 !important;
    color: #7c2d12 !important;
    box-shadow: 4px 5px 0 rgba(67, 36, 12, 0.18) !important;
    transform: rotate(-1deg);
  }}
  .c1-title, .sec-hd h2 {{
    color: #1f1710 !important;
    text-shadow: 3px 3px 0 rgba(255, 253, 247, 0.9) !important;
  }}
  .c1-sub, .sec-hd p, .pillar-st-card p, .cause-card p, .outro-sum, .lm-role, .dt-item, .quiz-text {{
    color: #291d14 !important;
    text-shadow: none !important;
  }}
  {all_cards} {{
    position: relative !important;
    background: #fffdf7 !important;
    border: 2.5px dashed rgba(120, 53, 15, 0.48) !important;
    border-radius: 10px !important;
    box-shadow: 10px 12px 0 rgba(67, 36, 12, 0.18) !important;
    color: #1f1710 !important;
    backdrop-filter: none !important;
  }}
  .pillar-st-card:nth-child(odd), .cause-card:nth-child(odd), .quiz-bubble:nth-child(odd) {{ transform: rotate(-1.5deg); }}
  .pillar-st-card:nth-child(even), .cause-card:nth-child(even), .quiz-bubble:nth-child(even) {{ transform: rotate(1.4deg); }}
  .pillar-st-card::before, .outro-card::before, .dt-panel::before, .cause-card::before {{
    content: "";
    position: absolute;
    top: -12px;
    left: 50%;
    transform: translateX(-50%) rotate(-3deg);
    width: 96px;
    height: 22px;
    background: rgba(245, 158, 11, 0.56);
    border: 1px solid rgba(146, 64, 14, 0.28);
    box-shadow: 0 2px 6px rgba(0,0,0,0.12);
    z-index: 4;
  }}
  .dt-item {{ background: #faf0dc !important; border: 1.5px dashed rgba(120, 53, 15, 0.35) !important; }}
  .pillar-st-card h3, .cause-card h3, .lm-top, .outro-quote {{ color: #9a3412 !important; }}
  .c1-kicker, .c1-pill, .src-chip {{
    background: #fef3c7 !important;
    border: 2px solid #9a3412 !important;
    color: #7c2d12 !important;
    box-shadow: 4px 5px 0 rgba(67, 36, 12, 0.15) !important;
  }}
  .sub-pill {{
    background: #fffdf7 !important;
    border: 2px solid #9a3412 !important;
    color: #1f1710 !important;
    box-shadow: 6px 6px 0 rgba(67, 36, 12, 0.22) !important;
  }}
"""
    if st == "minimal":
        return common_cutout_css + f"""
  :root {{
    --bg-deep: #fafafa;
    --bg-mid: #f4f4f5;
    --card: #ffffff;
    --card-dark: #f4f4f5;
    --gold: #18181b;
    --gold-dim: rgba(24, 24, 27, 0.16);
    --emerald: #0f766e;
    --emerald-soft: rgba(15, 118, 110, 0.08);
    --sky: #18181b;
    --sky-soft: rgba(24, 24, 27, 0.06);
    --text: #09090b;
    --muted: #52525b;
  }}
  html, body, #root {{
    background: #fafafa !important;
    color: #09090b !important;
  }}
  .bg-star-pat, .orb, .bg-grid, .global-ai-vignette {{ display: none !important; }}
  .hud-brand, .hud-chapter {{
    background: transparent !important;
    border: 1px solid #d4d4d8 !important;
    color: #18181b !important;
    box-shadow: none !important;
  }}
  .c1-title, .sec-hd h2 {{
    color: #09090b !important;
    text-shadow: none !important;
    font-weight: 900 !important;
  }}
  .c1-sub, .sec-hd p, .pillar-st-card p, .cause-card p, .outro-sum, .lm-role, .dt-item, .quiz-text {{
    color: #27272a !important;
    text-shadow: none !important;
  }}
  {all_cards} {{
    background: #ffffff !important;
    border: 1px solid #e4e4e7 !important;
    border-radius: 14px !important;
    box-shadow: 0 2px 10px rgba(0,0,0,0.03) !important;
    color: #09090b !important;
    backdrop-filter: none !important;
  }}
  .dt-item {{ background: #f4f4f5 !important; border: 1px solid #e4e4e7 !important; }}
  .pillar-st-card h3, .cause-card h3, .lm-top, .outro-quote {{ color: #09090b !important; }}
  .sub-pill {{
    background: #09090b !important;
    border: 1px solid #27272a !important;
    color: #fafafa !important;
    box-shadow: none !important;
  }}
"""
    if st == "kinetic_typography":
        return common_cutout_css + f"""
  :root {{
    --bg-deep: #09090b;
    --bg-mid: #18181b;
    --card: rgba(24, 24, 27, 0.88);
    --card-dark: #09090b;
    --gold: #facc15;
    --gold-dim: rgba(250, 204, 21, 0.55);
    --emerald: #22d3ee;
    --emerald-soft: rgba(34, 211, 238, 0.14);
    --sky: #f43f5e;
    --sky-soft: rgba(244, 63, 94, 0.14);
    --text: #ffffff;
    --muted: #d4d4d8;
  }}
  html, body, #root {{
    background: radial-gradient(100% 80% at 50% 10%, #1c1917 0%, #09090b 75%) !important;
    color: #ffffff !important;
  }}
  .bg-star-pat {{ display: none !important; }}
  .c1-title {{
    font-size: 92px !important;
    font-weight: 900 !important;
    line-height: 1.08 !important;
    color: #facc15 !important;
    text-shadow: 0 10px 40px rgba(250, 204, 21, 0.25) !important;
  }}
  .sec-hd h2 {{
    font-size: 56px !important;
    font-weight: 900 !important;
    color: #facc15 !important;
    letter-spacing: -0.5px !important;
  }}
  {all_cards} {{
    background: rgba(9, 9, 11, 0.84) !important;
    border: 3px solid #facc15 !important;
    border-radius: 6px !important;
    box-shadow: 10px 10px 0 #facc15 !important;
    color: #ffffff !important;
  }}
  .pillar-st-card h3, .cause-card h3 {{ font-size: 38px !important; color: #facc15 !important; }}
  .pillar-st-card p, .cause-card p, .outro-sum {{ color: #f4f4f5 !important; }}
  .dt-item {{ background: rgba(250, 204, 21, 0.10) !important; border-right: 6px solid #facc15 !important; border-radius: 4px !important; color: #ffffff !important; }}
"""
    if st == "ui_saas":
        return common_cutout_css + f"""
  :root {{
    --bg-deep: #0f172a;
    --bg-mid: #1e293b;
    --card: rgba(30, 41, 59, 0.92);
    --card-dark: rgba(15, 23, 42, 0.94);
    --gold: #38bdf8;
    --gold-dim: rgba(56, 189, 248, 0.34);
    --emerald: #34d399;
    --emerald-soft: rgba(52, 211, 153, 0.14);
    --sky: #818cf8;
    --sky-soft: rgba(129, 140, 248, 0.14);
    --text: #f8fafc;
    --muted: #cbd5e1;
  }}
  html, body, #root {{
    background: radial-gradient(120% 90% at 20% 10%, #1e1b4b 0%, #0f172a 60%, #020617 100%) !important;
    color: #f8fafc !important;
  }}
  .bg-star-pat {{ display: none !important; }}
  .hud-brand, .hud-chapter {{
    background: rgba(15, 23, 42, 0.88) !important;
    border: 1px solid rgba(148, 163, 184, 0.28) !important;
    color: #38bdf8 !important;
    border-radius: 12px !important;
  }}
  {all_cards} {{
    position: relative !important;
    padding-top: 52px !important;
    background: rgba(15, 23, 42, 0.88) !important;
    border: 1.5px solid rgba(56, 189, 248, 0.35) !important;
    border-radius: 18px !important;
    box-shadow: 0 24px 60px rgba(2, 6, 23, 0.55), inset 0 1px 0 rgba(255,255,255,0.10) !important;
    color: #f8fafc !important;
  }}
  .pillar-st-card::before, .outro-card::before, .dt-panel::before, .prayer-stage::before {{
    content: "●  ●  ●";
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 36px;
    padding: 0 18px;
    display: flex;
    align-items: center;
    justify-content: flex-end;
    letter-spacing: 3px;
    font-size: 13px;
    color: #64748b;
    background: rgba(255, 255, 255, 0.04);
    border-bottom: 1px solid rgba(148, 163, 184, 0.16);
    border-radius: 18px 18px 0 0;
  }}
  .dt-item {{ background: rgba(30, 41, 59, 0.85) !important; border: 1px solid rgba(148, 163, 184, 0.2) !important; color: #f8fafc !important; }}
"""
    if st == "motion_3d":
        return common_cutout_css + f"""
  #root {{
    perspective: 1500px;
    background: radial-gradient(110% 95% at 75% 15%, #1e1b4b 0%, #090d1f 62%, #030712 100%) !important;
  }}
  .bg-star-pat {{ display: none !important; }}
  {all_cards} {{
    transform-style: preserve-3d;
    background: linear-gradient(145deg, rgba(255,255,255,0.14), rgba(15,23,42,0.78)) !important;
    border: 1.5px solid rgba(240, 201, 105, 0.48) !important;
    border-radius: 28px !important;
    box-shadow: 0 32px 72px rgba(0,0,0,0.62), inset 0 1.5px 0 rgba(255,255,255,0.28) !important;
    color: #f8fafc !important;
  }}
  .pillar-st-card p, .cause-card p, .outro-sum, .dt-item {{ color: #f1f5f9 !important; }}
"""
    if st == "flat_2d":
        return common_cutout_css + f"""
  :root {{
    --bg-deep: #1e293b;
    --bg-mid: #1e293b;
    --card: #f8fafc;
    --card-dark: #e2e8f0;
    --gold: #f59e0b;
    --gold-dim: #0f172a;
    --emerald: #10b981;
    --emerald-soft: #d1fae5;
    --sky: #3b82f6;
    --sky-soft: #dbeafe;
    --text: #0f172a;
    --muted: #334155;
  }}
  html, body, #root {{
    background: #1d4ed8 !important;
    color: #ffffff !important;
  }}
  .bg-star-pat, .orb, .global-ai-vignette {{ display: none !important; }}
  .c1-title, .sec-hd h2 {{ color: #fef08a !important; text-shadow: 5px 5px 0 #0f172a !important; }}
  .c1-sub, .sec-hd p {{ color: #e0f2fe !important; text-shadow: none !important; }}
  {all_cards} {{
    background: #ffffff !important;
    border: 4px solid #0f172a !important;
    border-radius: 20px !important;
    box-shadow: 10px 10px 0 #0f172a !important;
    color: #0f172a !important;
    backdrop-filter: none !important;
  }}
  .pillar-st-card h3, .cause-card h3, .lm-top, .outro-quote {{ color: #1d4ed8 !important; }}
  .pillar-st-card p, .cause-card p, .outro-sum, .lm-role, .dt-item, .quiz-text {{ color: #0f172a !important; }}
  .dt-item {{ background: #eff6ff !important; border: 2px solid #0f172a !important; }}
  .hud-brand, .hud-chapter {{ background: #fef08a !important; border: 3px solid #0f172a !important; color: #0f172a !important; box-shadow: 4px 4px 0 #0f172a !important; }}
  .sub-pill {{ background: #0f172a !important; border: 3px solid #fef08a !important; color: #ffffff !important; box-shadow: 6px 6px 0 rgba(0,0,0,0.35) !important; }}
"""
    if st == "character_based":
        return common_cutout_css + f"""
  :root {{
    --bg-deep: #fff7ed;
    --bg-mid: #ffedd5;
    --card: #ffffff;
    --card-dark: #fed7aa;
    --gold: #ea580c;
    --gold-dim: rgba(234, 88, 12, 0.35);
    --emerald: #0d9488;
    --emerald-soft: rgba(13, 148, 136, 0.14);
    --sky: #7c3aed;
    --sky-soft: rgba(124, 58, 237, 0.12);
    --text: #292524;
    --muted: #57534e;
  }}
  html, body, #root {{
    background: linear-gradient(160deg, #fff7ed 0%, #ffedd5 55%, #fef3c7 100%) !important;
    color: #292524 !important;
  }}
  .bg-star-pat, .orb, .global-ai-vignette {{ display: none !important; }}
  .c1-title, .sec-hd h2 {{ color: #9a3412 !important; text-shadow: none !important; }}
  .c1-sub, .sec-hd p, .pillar-st-card p, .cause-card p, .outro-sum, .dt-item, .quiz-text {{ color: #292524 !important; text-shadow: none !important; }}
  {all_cards} {{
    background: #ffffff !important;
    border: 3.5px solid #ea580c !important;
    border-radius: 34px !important;
    box-shadow: 0 12px 0 rgba(234, 88, 12, 0.22) !important;
    color: #292524 !important;
    backdrop-filter: none !important;
  }}
  .dt-item {{ background: #fff7ed !important; border: 2px solid #fdba74 !important; border-radius: 22px !important; }}
  .hud-brand, .hud-chapter {{ background: #ffffff !important; border: 2.5px solid #ea580c !important; color: #9a3412 !important; }}
  .sub-pill {{ background: #ffffff !important; border: 3px solid #ea580c !important; color: #292524 !important; border-radius: 28px !important; }}
"""
    if st == "animated_infographics":
        return common_cutout_css + f"""
  :root {{
    --bg-deep: #061826;
    --bg-mid: #0a2540;
    --card: rgba(10, 37, 64, 0.90);
    --card-dark: rgba(6, 24, 38, 0.95);
    --gold: #00d4ff;
    --gold-dim: rgba(0, 212, 255, 0.35);
    --emerald: #00e5a0;
    --emerald-soft: rgba(0, 229, 160, 0.14);
    --sky: #f59e0b;
    --sky-soft: rgba(245, 158, 11, 0.15);
    --text: #f0f9ff;
    --muted: #93c5fd;
  }}
  html, body, #root {{
    background: radial-gradient(110% 100% at 50% 10%, #0d3154 0%, #061826 78%) !important;
    color: #f0f9ff !important;
  }}
  .bg-grid {{
    opacity: 0.42 !important;
    background-image: linear-gradient(rgba(0, 212, 255, 0.14) 1px, transparent 1px), linear-gradient(90deg, rgba(0, 212, 255, 0.14) 1px, transparent 1px) !important;
    background-size: 48px 48px !important;
  }}
  {all_cards} {{
    background: rgba(10, 37, 64, 0.90) !important;
    border: 1.5px solid rgba(0, 212, 255, 0.42) !important;
    border-right: 6px solid #00d4ff !important;
    border-radius: 16px !important;
    box-shadow: 0 18px 44px rgba(0, 0, 0, 0.42) !important;
    color: #f0f9ff !important;
  }}
  .pillar-st-card p, .cause-card p, .outro-sum, .dt-item {{ color: #e0f2fe !important; }}
"""
    # flat_kinetic_mix (المزيج العصري)
    return common_cutout_css + f"""
  .c1-title {{ font-weight: 900 !important; letter-spacing: -0.02em !important; }}
  {all_cards} {{
    border-width: 2.5px !important;
    box-shadow: 0 10px 0 rgba(0, 0, 0, 0.24), 0 18px 40px rgba(0,0,0,0.28) !important;
  }}
"""


# =============================================================================
# 6) صمام أمان موحّد: منع كتابة «الفصل / المشهد / المحور / الجزء / الشريحة» على الشاشة
#    في جميع أنواع الموشن جرافيك + قاعدة المؤثرات الحركية والصوتية للكتابة
# =============================================================================
NO_META_SCENE_LABELS_PROMPT_RULE: str = (
    "قاعدة حتمية في جميع أنواع الموشن دون استثناء: يُمنع منعًا باتًا كتابة أي تسميات تنظيمية على الشاشة مثل "
    "«الفصل الأول/الثاني»، «المشهد الأول»، «المحور الأول»، «الجزء ١»، «الشريحة»، «القسم»، «المبحث»، «الفقرة»، "
    "أو «Scene 1 / Chapter 1 / Part 1» في الترويسة (`kicker`) أو العنوان (`headline`) أو أي عنصر مرئي؛ "
    "بل يجب أن تكون كل ترويسة وعنوان عبارة موضوعية حية من صلب المحتوى العلمي نفسه (مثل: حقيقة السحر، شروط المفتي، الدليل الشرعي)."
)

KINETIC_TYPOGRAPHY_CRAFT_RULE: str = (
    "مؤثرات حركية وصوتية إلزامية للكتابة في جميع أنواع الموشن (متزامنة مع مؤثرات الصوت SFX):\n"
    "- السقوط مع ارتداد (Gravity Drop & Slam Bounce مع boom/hit SFX)\n"
    "- الاهتزاز الخفيف عند التأكيد (Impact Shake مع hit/pop SFX)\n"
    "- سرعة الظهور المتتابع للكلمات والسطور (Snappy Word/Line Stagger مع tick/click/pop SFX)\n"
    "- تكبير الخط المفاجئ للكلمة الجوهرية (Scale Punch / Emphasis Zoom مع chime/sparkle SFX)\n"
    "- التظليل الحي بالماركر (Animated Highlighter Sweep scaleX: 0→1 مع marker/whoosh SFX)\n"
    "- رسم خط حي تحت العبارة المهمة (Animated SVG Underline strokeDashoffset→0 مع pen/whoosh SFX)\n"
    "- رسم دائرة حية حول الكلمة المحورية (Animated SVG Circle strokeDashoffset→0 مع marker/sparkle SFX)"
)

_META_NOUNS_AR = (
    r"(?:ال)?(?:فصل|مشهد|محور|جزء|شريحة|قسم|فقرة|مبحث|وحدة|مقطع|لوحة|بطاقة)"
)
_META_ORDINAL_AR = (
    r"(?:الأول|الاول|الأولى|الاولى|الثاني|الثانية|الثالث|الثالثة|الرابع|الرابعة|"
    r"الخامس|الخامسة|السادس|السادسة|السابع|السابعة|الثامن|الثامنة|التاسع|التاسعة|"
    r"العاشر|العاشرة|الافتتاحي|الافتتاحية|الختامي|الختامية|الرئيسي|الرئيس|الأخير|الأخيرة|"
    r"[0-9٠-٩]+(?:\s*/\s*[0-9٠-٩]+)?)"
)
_RE_META_PREFIX = re.compile(
    rf"^\s*(?:(?:[0-9٠-٩]+\s*/\s*[0-9٠-٩]+)\s*[·•:\-–—|]\s*)?"
    rf"(?:{_META_NOUNS_AR}\s+{_META_ORDINAL_AR}|(?:scene|chapter|part|slide|section)\s+[0-9]+)"
    rf"\s*(?:[·•:\-–—|/]+\s*)?",
    flags=re.IGNORECASE,
)
_RE_META_STANDALONE = re.compile(
    rf"^\s*(?:{_META_NOUNS_AR}(?:\s+{_META_ORDINAL_AR})?|(?:scene|chapter|part|slide|section)(?:\s+[0-9]+)?|[0-9٠-٩]+\s*/\s*[0-9٠-٩]+)\s*$",
    flags=re.IGNORECASE,
)


def strip_meta_scene_labels(text: str, fallback: str = "") -> str:
    """
    تنظيف أي نص يُعرض على الشاشة من التسميات الميتا المحظورة («الفصل الأول»، «المشهد ٢»، «المحور الأول»، «الجزء 1»، «الشريحة»...).
    - إذا كان في أول النص مثل «الفصل الأول · حقيقة السحر» ← يُبقي «حقيقة السحر» فقط.
    - إذا كان النص كله مجرد تسمية ميتا مثل «المشهد 1» ← يُعيد `fallback` (أو سلسلة فارغة).
    """
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if not s:
        return str(fallback or "").strip()
    # إزالة ترقيم «١ / ٤ · ...» أو «الفصل الأول: ...» المتكرر في البداية
    for _ in range(3):
        cleaned = _RE_META_PREFIX.sub("", s).strip(" ·•:-–—|")
        if cleaned == s:
            break
        s = cleaned
    if not s or _RE_META_STANDALONE.match(s):
        fb = str(fallback or "").strip()
        if fb and not _RE_META_STANDALONE.match(fb):
            return fb
        return ""
    return s

