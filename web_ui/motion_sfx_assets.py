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
}


VISUAL_ASSET_MODES: Dict[str, Dict[str, str]] = {
    "auto": {
        "id": "auto",
        "icon": "✨",
        "name_ar": "تلقائي حسب نوع الموشن (موصى به)",
        "desc_ar": "يختار تلقائيًا الأنسب لكل نمط: فيكتور للـ Flat/Whiteboard، قصاصات مقصوصة للـ Collage/Character، صور حقيقية/3D للـ 3D.",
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
}


def resolve_motion_style(style_id: Optional[str]) -> Dict[str, Any]:
    sid = str(style_id or "flat_kinetic_mix").strip().lower()
    return MOTION_STYLES.get(sid) or MOTION_STYLES["flat_kinetic_mix"]


def resolve_asset_mode(asset_mode: Optional[str], style_id: Optional[str] = None) -> str:
    mode = str(asset_mode or "auto").strip().lower()
    if mode in ("vector_svg", "icons_cards", "ai_cutout", "ai_realistic"):
        return mode
    st = resolve_motion_style(style_id)
    return str(st.get("default_asset_mode") or "vector_svg")


# =============================================================================
# 2) محرك تقطيع وقص خلفية الصور تلقائيًا (AI Background Cutout -> Transparent PNG)
# =============================================================================
def cutout_image_to_rgba_png(
    raw_image_bytes: bytes,
    *,
    sticker_border: bool = False,
    tolerance: int = 44,
    max_dim: int = 960,
) -> bytes:
    """
    قصّ خلفية الصورة المولَّدة بالذكاء الاصطناعي تلقائيًا إلى PNG شفافة عبر تتبّع الحواف المتصلة (Edge Flood-Fill)
    مع تنعيم الحواف (Anti-aliased Feathering) وإمكانية إضافة إطار قصاصة ورقية بيضاء لنمط الكولاج.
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

    if sticker_border:
        # إضافة حد ورقي أبيض ناصع حول القصاصة (أسلوب الكولاج والقصاصات الاحترافي)
        bw, bh = im.size
        pad_b = 20
        canvas = Image.new("RGBA", (bw + pad_b * 2, bh + pad_b * 2), (0, 0, 0, 0))
        canvas.paste(im, (pad_b, pad_b), im)
        alpha = canvas.split()[3]
        dilated = alpha.filter(ImageFilter.MaxFilter(size=15)).filter(ImageFilter.GaussianBlur(radius=1.0))
        # تعميق حافة الإطار الورقي
        border_mask = dilated.point(lambda v: 255 if v > 80 else int(v * 3))
        paper_layer = Image.new("RGBA", canvas.size, (252, 249, 240, 255))
        paper_layer.putalpha(border_mask)
        # ظل ناعم أسفل القصاصة
        shadow = Image.new("RGBA", canvas.size, (15, 23, 42, 95))
        shadow_alpha = border_mask.filter(ImageFilter.GaussianBlur(radius=6))
        shadow.putalpha(shadow_alpha)
        out = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        out.alpha_composite(shadow, (4, 7))
        out.alpha_composite(paper_layer)
        out.alpha_composite(canvas)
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
        if all_user_paths and cue in ("whoosh", "pop", "stamp"):
            # إذا أضاف المستخدم أصواتًا بأسماء غير إنجليزية نستخدمها كذلك بالتناوب
            pass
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
def build_motion_style_css(motion_style: str) -> str:
    """توليد طبقة CSS فنية مخصّصة لكل نوع من أنواع الموشن جرافيك العشرة."""
    st = str(motion_style or "flat_kinetic_mix").strip().lower()
    common_cutout_css = """
  .scene-cutout-wrap {
    position: absolute;
    pointer-events: none;
    z-index: 6;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .scene-cutout-img {
    max-width: 100%;
    max-height: 100%;
    object-fit: contain;
    filter: drop-shadow(0 18px 28px rgba(0, 0, 0, 0.36));
  }
  .scene-realistic-frame {
    position: absolute;
    right: 64px;
    top: 128px;
    width: 390px;
    height: 250px;
    border-radius: 22px;
    overflow: hidden;
    border: 2px solid var(--gold-dim);
    box-shadow: 0 24px 56px rgba(0,0,0,0.42);
    z-index: 5;
  }
  .scene-realistic-frame img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
"""
    if st == "whiteboard":
        return common_cutout_css + """
  #root {
    background:
      radial-gradient(#cbd5e1 1.25px, transparent 1.25px) 0 0 / 28px 28px,
      linear-gradient(180deg, #ffffff 0%, #f8fafc 100%) !important;
    color: #0f172a !important;
  }
  :root {
    --bg-deep: #ffffff;
    --bg-mid: #f8fafc;
    --card: #ffffff;
    --card-dark: #f1f5f9;
    --gold: #0f766e;
    --gold-dim: rgba(15, 23, 42, 0.22);
    --text: #0f172a;
    --muted: #475569;
  }
  .title-card, .pillar-card, .tl-card, .branch-card, .step-card, .case-card, .quote-box, .outro-card {
    background: #ffffff !important;
    border: 2.5px solid #1e293b !important;
    border-radius: 16px 22px 18px 20px !important;
    box-shadow: 6px 6px 0 rgba(15, 23, 42, 0.14) !important;
    color: #0f172a !important;
  }
  .global-ai-bg-wrap { opacity: 0.16 !important; filter: grayscale(1) contrast(1.3); }
"""
    if st == "collage_cutout":
        return common_cutout_css + """
  #root {
    background:
      repeating-linear-gradient(45deg, rgba(139, 92, 42, 0.04) 0 2px, transparent 2px 18px),
      radial-gradient(110% 100% at 50% 20%, #f4ead5 0%, #e5d4b3 100%) !important;
    color: #1f1912 !important;
  }
  :root {
    --bg-deep: #ede0c8;
    --bg-mid: #f5ebd6;
    --card: #fcf8ef;
    --card-dark: #f2e6cf;
    --gold: #b45309;
    --gold-dim: rgba(120, 53, 15, 0.28);
    --text: #1f1912;
    --muted: #5c4b37;
  }
  .pillar-card, .tl-card, .branch-card, .step-card, .case-card, .quote-box {
    background: #fffdf8 !important;
    border: 2px dashed rgba(120, 53, 15, 0.36) !important;
    box-shadow: 8px 10px 0 rgba(67, 36, 12, 0.16) !important;
    transform-origin: center center;
  }
  .pillar-card:nth-child(odd), .step-card:nth-child(odd) { transform: rotate(-1.4deg); }
  .pillar-card:nth-child(even), .step-card:nth-child(even) { transform: rotate(1.3deg); }
  .pillar-card::before, .quote-box::before {
    content: "";
    position: absolute;
    top: -10px;
    left: 50%;
    transform: translateX(-50%) rotate(-3deg);
    width: 78px;
    height: 18px;
    background: rgba(251, 191, 36, 0.58);
    border: 1px solid rgba(180, 83, 9, 0.25);
  }
"""
    if st == "minimal":
        return common_cutout_css + """
  #root {
    background: linear-gradient(180deg, #0b0e11 0%, #11161c 100%) !important;
  }
  .pillar-card, .tl-card, .branch-card, .step-card, .case-card {
    background: rgba(255, 255, 255, 0.03) !important;
    border: 1px solid rgba(255, 255, 255, 0.12) !important;
    box-shadow: none !important;
    backdrop-filter: none !important;
  }
  .global-ai-bg-wrap { opacity: 0.14 !important; }
"""
    if st == "kinetic_typography":
        return common_cutout_css + """
  .scene-head h2, .title-h1 {
    font-weight: 900 !important;
    letter-spacing: -0.015em !important;
    text-transform: none;
    text-shadow: 0 12px 36px rgba(0, 0, 0, 0.45);
  }
  .title-h1 { font-size: 82px !important; line-height: 1.15 !important; }
  .pillar-card h3, .step-card h3, .tl-card h4 {
    font-size: 27px !important;
    font-weight: 900 !important;
  }
  .pillar-card, .step-card, .tl-card {
    border-width: 2.5px !important;
    border-color: var(--gold) !important;
  }
"""
    if st == "ui_saas":
        return common_cutout_css + """
  .scene-inner::before {
    content: "•  •  •    المغني — واجهة النظام التفاعلية";
    position: absolute;
    top: 66px;
    left: 50%;
    transform: translateX(-50%);
    padding: 5px 18px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.72);
    border: 1px solid rgba(148, 163, 184, 0.28);
    color: #cbd5e1;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.04em;
    pointer-events: none;
  }
  .pillar-card, .tl-card, .branch-card, .step-card, .case-card {
    background: rgba(15, 23, 42, 0.78) !important;
    border: 1px solid rgba(56, 189, 248, 0.32) !important;
    border-radius: 18px !important;
    box-shadow: 0 18px 42px rgba(2, 6, 23, 0.45), inset 0 1px 0 rgba(255,255,255,0.08) !important;
  }
"""
    if st == "motion_3d":
        return common_cutout_css + """
  #root { perspective: 1500px; }
  .pillar-card, .tl-card, .branch-card, .step-card, .case-card, .quote-box {
    transform-style: preserve-3d;
    background: linear-gradient(145deg, rgba(255,255,255,0.10), rgba(15,23,42,0.72)) !important;
    border: 1.5px solid rgba(240, 201, 105, 0.44) !important;
    box-shadow: 0 28px 65px rgba(0,0,0,0.52), inset 0 1px 0 rgba(255,255,255,0.22) !important;
  }
"""
    if st == "character_based":
        return common_cutout_css + """
  .pillar-card, .step-card, .case-card, .quote-box {
    border-radius: 26px !important;
    border-width: 2.5px !important;
  }
  .sub-pill {
    border-radius: 24px !important;
    border: 2px solid var(--gold) !important;
  }
"""
    if st == "flat_2d" or st == "flat_kinetic_mix":
        return common_cutout_css + """
  .pillar-card, .tl-card, .branch-card, .step-card, .case-card {
    box-shadow: 0 8px 0 rgba(0, 0, 0, 0.22) !important;
    border-width: 2px !important;
  }
"""
    return common_cutout_css
