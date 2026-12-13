#!/usr/bin/env python3
"""
استوديو الإخراج الاحترافي للموشن جرافيك بالذكاء الاصطناعي (motion_director_pipeline.py) — v1.16.22

ينفّذ خطوات العمل الاحترافي الخمس كاملةً (دون التوقف عند عينة 20%):
  1) التخطيط وبناء الفكرة (البريف: brief.json + brief.md)
  2) تحويل الفكرة لمشاهد وتجهيز السكربت وتزامن الفويس أوفر (storyboard.json + narration.mp3)
  3) تجهيز الخامات الفعلية (assets/ + sfx/ + reference/ + assets_manifest.json)
  4) صياغة البرومبت الهندسي الاحترافي الكامل (production_prompt.md)
  5) التنفيذ الكامل على النموذج (Opus/Sonnet/Gemini) + المراجعة الآلية الشاملة + التعديل الآلي
     + التغليف المتوافق 100% مع مشغل المعاينة وتصدير HyperFrames 1080p MP4.
"""

from __future__ import annotations

import base64
import html as _html
import json
import os
import re
import shutil
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import motion_sfx_assets as msa
import motion_styles_studio as mss
import hyperframes_studio as hfs


BASE_DIR = Path(__file__).resolve().parent

DEFAULT_DIRECTOR_PLANNER_MODELS: Tuple[str, ...] = (
    "anthropic/claude-sonnet-5.5",
    "google/gemini-3.8-flash",
    "google/gemini-3.5-flash-lite",
)

DEFAULT_DIRECTOR_CODER_MODELS: Tuple[str, ...] = (
    "anthropic/claude-opus-5.5",
    "anthropic/claude-sonnet-5.5",
    "google/gemini-4-carbon",
    "google/gemini-3.8-flash",
)


def _escape_unescaped_inner_quotes(s: str) -> str:
    """إصلاح علامات التنصيص المزدوجة غير المهربة داخل القيم النصية في JSON (مثل "قبل السلام")."""
    out: List[str] = []
    in_str = False
    esc = False
    n = len(s)
    i = 0
    while i < n:
        ch = s[i]
        if esc:
            out.append(ch)
            esc = False
            i += 1
            continue
        if ch == "\\":
            out.append(ch)
            if in_str:
                esc = True
            i += 1
            continue
        if ch == '"':
            if not in_str:
                in_str = True
                out.append(ch)
            else:
                # هل هذه نهاية النص فعلاً؟ نفحص أول حرف غير فراغي بعدها
                j = i + 1
                while j < n and s[j] in " \t\r\n":
                    j += 1
                nxt = s[j] if j < n else ""
                if nxt in (",", "}", "]", ":", ""):
                    in_str = False
                    out.append(ch)
                else:
                    out.append('\\"')
            i += 1
            continue
        if in_str and ch in ("\n", "\r"):
            out.append("\\n" if ch == "\n" else "")
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def extract_json_resilient(raw: str) -> Dict[str, Any]:
    """استخراج JSON بمرونة عالية مع إصلاح الفواصل الزائدة وعلامات التنصيص العربية غير المهرَّبة."""
    s = str(raw or "").strip()
    m = re.search(r"```(?:json)?\s*(\{[\s\S]*\})\s*```", s, flags=re.I)
    if m:
        s = m.group(1).strip()
    start, end = s.find("{"), s.rfind("}")
    if start >= 0 and end > start:
        s = s[start:end + 1]
    elif start >= 0:
        s = s[start:]

    candidates = [s]
    # إزالة الفواصل الزائدة قبل } أو ]
    s_no_trail = re.sub(r",\s*([}\]])", r"\1", s)
    candidates.append(s_no_trail)
    # إصلاح التنصيصات الداخلية غير المهرّبة
    s_fixed_q = re.sub(r",\s*([}\]])", r"\1", _escape_unescaped_inner_quotes(s))
    candidates.append(s_fixed_q)

    last_err: Optional[Exception] = None
    for cand in candidates:
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict):
                return obj
        except Exception as exc:
            last_err = exc

    # إن كان النص مقطوعًا قبل الإغلاق في مصفوفة scenes: إنقاذ المشاهد المكتملة
    m_sc = re.search(r'"scenes"\s*:\s*\[', s_fixed_q)
    if m_sc:
        arr_part = s_fixed_q[m_sc.end():]
        rescued: List[Dict[str, Any]] = []
        depth = 0
        obj_start = -1
        in_str = False
        esc = False
        for idx, ch in enumerate(arr_part):
            if esc:
                esc = False
                continue
            if ch == "\\" and in_str:
                esc = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if in_str:
                continue
            if ch == "{":
                if depth == 0:
                    obj_start = idx
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0 and obj_start >= 0:
                    chunk = arr_part[obj_start:idx + 1]
                    try:
                        parsed_sc = json.loads(re.sub(r",\s*([}\]])", r"\1", chunk))
                        if isinstance(parsed_sc, dict):
                            rescued.append(parsed_sc)
                    except Exception:
                        pass
                    obj_start = -1
        if rescued:
            return {"scenes": rescued}

    raise ValueError(f"JSON parse failed: {last_err}")

SUPPORTED_REF_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


# =============================================================================
# الفلسفة الفنية والحركية لكل نمط (توجيه إخراجي احترافي — لا قالب جامد مكرر!)
# =============================================================================
STYLE_CRAFT_GUIDES: Dict[str, Dict[str, Any]] = {
    "collage_cutout": {
        "craft_name": "Vox-Style 3-Layer Editorial Mixed-Media Paper Collage & Cutout Motion",
        "art_direction": (
            "- Tactile Vox-style editorial paper-craft world: ONE locked continuous folded kraft paper background (`paper_kraft.jpg`) "
            "  stays continuously alive across the ENTIRE film so transitions feel like ONE continuous camera shot (props animate in/out rather than full-screen cuts).\n"
            "- 3-LAYER 2.5D DEPTH ARCHITECTURE:\n"
            "  • Layer 1 (Background, z-index 0): Shared continuous warm kraft paper + subtle ruled editorial grid.\n"
            "  • Layer 2 (Midground, z-index 6): Black-and-white newspaper **Halftone** cutouts with sharp crimson offset marker silhouettes (`#cc2222`), "
            "    popping up STAGGERED *from behind* the foreground layer (`y: 240→0`, `ease: 'back.out(1.7)'`).\n"
            "  • Layer 3 (Foreground, z-index 12): Full-color focal landmark/object cutouts with crisp white paper rims rising FIRST (`y: 280→0`, `ease: 'back.out(1.5)'`).\n"
            "- Diverse visual compositions across EVERY scene — NEVER repeat the same layout twice!\n"
            "  • Mix freely across scenes: (1) 3-layer depth cutout stage, (2) Vox data-driven scene with giant animated stat + live self-drawing SVG rising line/bar chart on taped graph paper, "
            "    (3) editorial contour/route map SVG with live dashed red path (`stroke-dashoffset`) & split comparison cards, (4) archival documentary spread with torn newsprint & hand-drawn red marker circle, "
            "    (5) high-contrast dark charcoal ripped-paper climax banner.\n"
            "- STRICT ANTI-CLICHÉ RULE: Do NOT force a Polaroid photo frame with caption or a postage stamp into every scene. "
            "  Use framed photos, stamps, or tape ONLY where they genuinely serve that scene's story.\n"
            "- Motion signature: intentional spring choreography synced to narration beats (`back.out(1.6)` pops, staggered midground reveal behind foreground, "
            "  subtle stepped micro-wobble `steps(4)` on paper accents, live SVG chart/route/marker stroke drawing).\n"
            "- Typography: Expressive editorial Arabic pairing — bold `Cairo` / `Amiri` headlines contrasted with organic "
            "  handwritten crimson annotations in `Aref Ruqaa`."
        ),
        "recommended_fonts": ["Amiri", "Cairo", "Aref Ruqaa"],
        "textures": ["paper_kraft.jpg", "paper_cream.jpg"],
        "default_palette": {
            "bg": "#c89b6e",
            "surface": "#f5ecd9",
            "primary": "#1f1914",
            "secondary": "#b91c1c",
            "accent": "#d97706",
            "ink": "#1a1511",
            "muted": "#5c4d3e",
        },
    },
    "flat_2d": {
        "craft_name": "Modern Geometric Flat 2D Vector Motion Graphics",
        "art_direction": (
            "- Bold, joyful, ultra-crisp 2D vector world: clean geometric blocks, custom inline SVG illustrations & icons, "
            "  hard graphic offset shadows or clean flat planes, zero muddy gradients or photoreal clutter.\n"
            "- Vary scene compositions: split diagonal wipes, bold icon grids, step-by-step flow diagrams, big callout shapes, "
            "  and morphing geometric transitions.\n"
            "- Motion signature: snappy elastic pops (`back.out(1.6)`), crisp scale-ins, bouncing icons, and rhythmic color-block wipes.\n"
            "- Typography: Clean geometric Arabic (`Rubik` + `Cairo`)."
        ),
        "recommended_fonts": ["Rubik", "Cairo"],
        "textures": [],
        "default_palette": {
            "bg": "#1d4ed8",
            "surface": "#ffffff",
            "primary": "#facc15",
            "secondary": "#10b981",
            "accent": "#f97316",
            "ink": "#0f172a",
            "muted": "#475569",
        },
    },
    "minimal": {
        "craft_name": "Luxury Swiss Minimalist Editorial Motion",
        "art_direction": (
            "- Vast intentional negative space (at least 45-60% clean open canvas), refined architectural hairlines, "
            "  ultra-high typographic hierarchy, and at most 1 focal visual per scene.\n"
            "- Vary layouts gracefully: asymmetric left/right editorial margins, centered manifesto statements, thin vertical rule splits, "
            "  and hairline progress markers.\n"
            "- Motion signature: silky decelerating reveals (`power3.out` / `expo.out`), clip-path text unveilings, subtle scale breathing, zero gimmicks.\n"
            "- Typography: Refined modern Arabic (`IBM Plex Sans Arabic` + `Amiri`)."
        ),
        "recommended_fonts": ["IBM Plex Sans Arabic", "Amiri", "Cairo"],
        "textures": [],
        "default_palette": {
            "bg": "#f7f6f2",
            "surface": "#ffffff",
            "primary": "#111111",
            "secondary": "#b45309",
            "accent": "#0f766e",
            "ink": "#111111",
            "muted": "#52525b",
        },
    },
    "kinetic_typography": {
        "craft_name": "High-Energy Arabic Kinetic Typography",
        "art_direction": (
            "- Typography IS the hero visual! Oversized dramatic Arabic words filling 60-85% of the viewport, "
            "  zero heavy card boxes.\n"
            "- Flip high-contrast color palettes sharply between scenes (e.g. obsidian+amber → crimson+ivory → off-white+ink → emerald+gold) "
            "  for dynamic editorial momentum.\n"
            "- Vary typographic choreography: masked line slams, stacked vertical word builds, scale-punch hero words, "
            "  horizontal ticker ribbons, split-screen contrast words, and bold animated underlines.\n"
            "- Typography: Impactful Arabic display (`Lalezar` + `Cairo` Black)."
        ),
        "recommended_fonts": ["Lalezar", "Cairo", "Rubik"],
        "textures": [],
        "default_palette": {
            "bg": "#0b0b0f",
            "surface": "#18181b",
            "primary": "#f59e0b",
            "secondary": "#ef4444",
            "accent": "#10b981",
            "ink": "#ffffff",
            "muted": "#a1a1aa",
        },
    },
    "animated_infographics": {
        "craft_name": "Broadcast Data-Driven Animated Infographics",
        "art_direction": (
            "- Crisp editorial data storytelling: custom animated SVG gauges, progress rings (`stroke-dashoffset`), "
            "  animated bar/line charts, branching decision trees, timelines, and comparative split tables.\n"
            "- Every scene visualizes structure or quantitative relationships rather than plain paragraphs.\n"
            "- Motion signature: smooth SVG path drawing, counting/expanding data bars, node-to-node connector lines drawing sequentially.\n"
            "- Typography: High-legibility technical Arabic (`IBM Plex Sans Arabic` + `Cairo`)."
        ),
        "recommended_fonts": ["IBM Plex Sans Arabic", "Cairo"],
        "textures": ["dot_grid.png"],
        "default_palette": {
            "bg": "#071a2b",
            "surface": "#0e2a42",
            "primary": "#00d4ff",
            "secondary": "#f59e0b",
            "accent": "#10b981",
            "ink": "#f0f9ff",
            "muted": "#93c5fd",
        },
    },
    "character_based": {
        "craft_name": "Storybook Editorial Character-Driven Animation",
        "art_direction": (
            "- Warm narrative storytelling led by expressive illustrated characters/cutouts paired with speech callouts, "
            "  environmental props, and emotional progression (problem → discovery → insight → resolution).\n"
            "- Integrate AI character cutouts smoothly with illustrated SVG environments, warm backdrop shapes, and gentle idle bobbing.\n"
            "- Motion signature: playful squash/stretch entrances (`back.out(1.5)`), subtle breathing sway, and organic scene pans.\n"
            "- Typography: Friendly expressive Arabic (`Lemonada` + `Cairo`)."
        ),
        "recommended_fonts": ["Lemonada", "Cairo"],
        "textures": [],
        "default_palette": {
            "bg": "#fff7ed",
            "surface": "#ffffff",
            "primary": "#ea580c",
            "secondary": "#0f766e",
            "accent": "#f59e0b",
            "ink": "#292524",
            "muted": "#57534e",
        },
    },
    "motion_3d": {
        "craft_name": "Cinematic 3D Perspective & Glassmorphic Motion",
        "art_direction": (
            "- Rich spatial depth using CSS 3D transforms (`perspective: 1400px`, `rotateX/Y`, layered `translateZ` planes), "
            "  volumetric rim lighting, glassmorphic dark surfaces, specular highlights, and studio-lit AI 3D visuals.\n"
            "- Vary camera-like perspective shifts across scenes (tilt-in cards, orbiting layers, parallax depth reveals).\n"
            "- Motion signature: smooth cinematic camera easing (`power3.inOut` / `expo.out`) with continuous gentle depth drift.\n"
            "- Typography: Sculptural regal Arabic (`El Messiri` + `Cairo`)."
        ),
        "recommended_fonts": ["El Messiri", "Cairo"],
        "textures": [],
        "default_palette": {
            "bg": "#060b18",
            "surface": "rgba(255,255,255,0.08)",
            "primary": "#f59e0b",
            "secondary": "#6366f1",
            "accent": "#22d3ee",
            "ink": "#f8fafc",
            "muted": "#cbd5e1",
        },
    },
    "whiteboard": {
        "craft_name": "Hand-Drawn Whiteboard & Sketch Explainer Animation",
        "art_direction": (
            "- Authentic clean studio whiteboard / subtle dot-grid drawing surface (`#fbfbf8`), dark marker ink, "
            "  colored highlighter strokes (yellow/mint/coral), and live hand-drawn SVG sketches.\n"
            "- Vary compositions: mind-map diagrams, boxed flow arrows, numbered sketch lists, compare-columns, and circled key takeaways.\n"
            "- Motion signature: live right-to-left text reveal (`clip-path: inset(0 0 0 100%)` → `inset(0 0 0 0%)`), "
            "  SVG sketch line drawing (`stroke-dashoffset`), and animated marker highlights sweeping behind key terms.\n"
            "- Typography: Natural handwritten + clean educational Arabic (`Aref Ruqaa` + `Cairo`)."
        ),
        "recommended_fonts": ["Aref Ruqaa", "Cairo", "IBM Plex Sans Arabic"],
        "textures": ["dot_grid.png"],
        "default_palette": {
            "bg": "#fbfbf8",
            "surface": "#ffffff",
            "primary": "#111827",
            "secondary": "#2563eb",
            "accent": "#fde047",
            "ink": "#111827",
            "muted": "#4b5563",
        },
    },
    "ui_saas": {
        "craft_name": "Sleek SaaS Product & Interactive UI Showcase Motion",
        "art_direction": (
            "- Crisp modern software interface choreography: floating app windows, interactive cards, command palettes, "
            "  live status pills, animated SVG cursor navigating and clicking buttons with ripple feedback, and sliding toast notifications.\n"
            "- Vary UI frames per scene (dashboard view, search/filter demo, notification flow, metrics panel, mobile/desktop focus).\n"
            "- Motion signature: silky Apple-keynote spring transitions, precise cursor travel paths, click compression, and micro-interactions.\n"
            "- Typography: Crisp UI Arabic (`IBM Plex Sans Arabic` + `Cairo`)."
        ),
        "recommended_fonts": ["IBM Plex Sans Arabic", "Cairo"],
        "textures": [],
        "default_palette": {
            "bg": "#0b1120",
            "surface": "#111827",
            "primary": "#38bdf8",
            "secondary": "#818cf8",
            "accent": "#10b981",
            "ink": "#f8fafc",
            "muted": "#94a3b8",
        },
    },
    "flat_kinetic_mix": {
        "craft_name": "Dynamic Flat Vector + Kinetic Typography Hybrid",
        "art_direction": (
            "- High-retention educational hybrid combining punchy oversized Arabic kinetic typography with crisp 2D vector "
            "  illustrations, animated diagrams, and bold geometric color shifts.\n"
            "- Alternate rhythm across scenes: bold typographic hook → geometric concept diagram → split visual comparison "
            "  → iconic steps/stats → memorable typographic climax.\n"
            "- Motion signature: energetic rhythmic pacing, masked word reveals, crisp vector snaps, zero visual clutter.\n"
            "- Typography: Expressive modern Arabic (`Rubik` + `Lalezar` + `Cairo`)."
        ),
        "recommended_fonts": ["Rubik", "Lalezar", "Cairo"],
        "textures": [],
        "default_palette": {
            "bg": "#0f172a",
            "surface": "#1e293b",
            "primary": "#10b981",
            "secondary": "#f59e0b",
            "accent": "#38bdf8",
            "ink": "#f8fafc",
            "muted": "#cbd5e1",
        },
    },
    "cinematic_video_bg": {
        "craft_name": "Cinematic Documentary Motion with Context-Matched AI Video Backgrounds",
        "art_direction": (
            "- Full-bleed atmospheric AI-generated MP4 video backgrounds (`<video muted playsinline loop preload='auto' data-start='...' data-duration='...'>`) "
            "  running seamlessly behind crisp, broadcast-grade Arabic explanatory overlays.\n"
            "- EVERY scene's video background is visually tailored to the exact semantic context of the narration "
            "  (e.g., if discussing magic/السحر: curling dark smoke, knotted ancient ropes, arid twilight desert, shadowy stone chambers; "
            "  if discussing history/jurisprudence: warm sunlit stone arches, desert horizon at dusk, drifting ink/parchment dust, calm flowing water).\n"
            "- MANDATORY UNBREAKABLE VIDEO RULE: ALL living beings (humans, travelers, scholars, animals, birds) in EVERY video MUST be filmed "
            "  STRICTLY FROM BEHIND (rear back-view only, NEVER front-facing or showing faces) without exception.\n"
            "- Overlay craft — **100% FREE-FLOATING TYPOGRAPHY (ZERO BOXES OR CONTAINERS!)**: NEVER put Arabic text inside frosted cards, panels, bordered boxes, or opaque containers over the video! Let every headline, highlight, bullet, and bottom caption float **completely free** directly on top of the moving silent AI video, relying ONLY on a gentle natural cinema vignette gradient (`rgba(4,7,14,0.12)` → `rgba(4,7,14,0.74)`) and crisp multi-layered `text-shadow` so 100% of the moving video breathes visibly behind the letters.\n"
            "- STRICT RTL & ZERO META-LABELS: ALWAYS keep `direction: rtl; text-align: right` (or centered hero). NEVER use `justify-content: space-between` on full-height containers, NEVER use `text-align: left`, NEVER drop bullets, and **NEVER write «الفصل الأول/المشهد/المحور/الجزء/الشريحة»** anywhere on screen!\n"
            "- Kinetic Typography Motion & SFX Signature: Combine rapid word-by-word reveals (`stagger: 0.08`, `tick`/`pop` SFX), gravity drop & bounce (`bounce.out`, `boom` SFX), sharp impact shake (`keyframes`, `hit` SFX), focal keyword scale punch (`chime` SFX), live animated highlighter sweep (`scaleX: 0→1`, `marker` SFX), hand-drawn SVG underline (`strokeDashoffset → 0`, `pen` SFX), and hand-drawn SVG emphasis circle around key words (`marker`/`sparkle` SFX).\n"
            "- Typography: Regal editorial Arabic (`Amiri` / `El Messiri` display + `Cairo` / `IBM Plex Sans Arabic` clean body)."
        ),
        "recommended_fonts": ["Amiri", "Cairo", "El Messiri"],
        "textures": [],
        "default_palette": {
            "bg": "#06080e",
            "surface": "rgba(10,14,24,0.62)",
            "primary": "#f5c451",
            "secondary": "#e2e8f0",
            "accent": "#d97706",
            "ink": "#f8fafc",
            "muted": "#cbd5e1",
        },
    },
}


def get_style_craft_guide(motion_style: str) -> Dict[str, Any]:
    st = msa.resolve_motion_style(motion_style)["id"]
    return STYLE_CRAFT_GUIDES.get(st, STYLE_CRAFT_GUIDES["flat_kinetic_mix"])


# =============================================================================
# المرحلة 1: التخطيط وبناء الفكرة (البريف — Brief)
# =============================================================================
def build_brief_system_prompt(motion_style: str, aspect: str, asset_mode: str) -> str:
    st_meta = msa.resolve_motion_style(motion_style)
    craft = get_style_craft_guide(st_meta["id"])
    dim = "1080×1920 (طولي 9:16)" if aspect == "9:16" else "1920×1080 (عرضي 16:9)"
    return (
        "أنت مخرج إبداعي أول (Senior Motion Graphics Creative Director) تُعد «ملف البريف الاحترافي» (الخطوة 1 من صناعة الموشن جرافيك).\n"
        f"النمط المطلوب: {st_meta['name_ar']} ({st_meta['name_en']})\n"
        f"المقاس: {dim}\n"
        f"وضع الخامات البصرية: {asset_mode}\n"
        f"فلسفة النمط الإخراجية:\n{craft['art_direction']}\n\n"
        "أخرج كائن JSON صالحًا فقط (دون أي نص خارج JSON) بالمفاتيح التالية:\n"
        "{\n"
        '  "project_title": "عنوان جذاب ومكثف للمشروع بالعربية (3-8 كلمات)",\n'
        '  "discipline": "المجال المعرفي أو العلمي",\n'
        '  "target_audience": "الجمهور المستهدف بدقة",\n'
        '  "core_message": "الرسالة الجوهرية الواحدة التي يجب أن ترسخ في ذهن المشاهد",\n'
        '  "goal": "الهدف من الفيديو (تعليمي / إقناعي / تبسيط مفهوم / توثيق...)",\n'
        '  "tone": "النبرة والأسلوب (مثل: تحريري مشوّق ووقور / حيوي سريع / قصصي دافئ)",\n'
        '  "target_duration_sec": 45,\n'
        '  "palette": {"bg":"#...","surface":"#...","primary":"#...","secondary":"#...","accent":"#...","ink":"#...","muted":"#..."},\n'
        '  "fonts": {"display":"...", "body":"...", "accent":"..."},\n'
        '  "allowed": ["4-5 قواعد مسموحة ومحبّذة بصريًا وحركيًا تناسب هذا المشروع وهذا النمط"],\n'
        '  "forbidden": ["4-5 ممنوعات صارمة تمنع القوالب الجامدة والتكرار وتشوه العربية"]\n'
        "}\n"
        "قواعد إلزامية:\n"
        "- اختر الخطوط حصريًا من هذه القائمة المتوفرة محليًا: Cairo, Amiri, Aref Ruqaa, Lalezar, Rubik, IBM Plex Sans Arabic, Lemonada, El Messiri.\n"
        "- في قائمة forbidden امنع بوضوح: تكرار تركيب بصري واحد في كل المشاهد، أو وضع أشرطة HUD/ترجمة ثابتة تقليدية، أو تكديس فقرات طويلة.\n"
        "- اجعل الألوان ذات تباين عالٍ جدًا ومريح للقراءة بالعربية.\n"
        "- قاعدة JSON صارمة: ممنوع استخدام علامات التنصيص الإنجليزية المزدوجة (\") داخل النصوص العربية؛ استخدم الأقواس العربية «...» فقط."
    )


def build_brief_user_prompt(
    source_text: str,
    title: str = "",
    user_brief_notes: str = "",
    reference_names: Optional[List[str]] = None,
) -> str:
    parts = []
    if title:
        parts.append(f"العنوان المقترح: {title}")
    if user_brief_notes:
        parts.append(f"توجيهات وملاحظات صاحب المشروع (أولوية قصوى):\n{user_brief_notes.strip()}")
    if reference_names:
        parts.append(f"ملفات المرجع البصري المرفقة (Reference): {', '.join(reference_names)}")
    parts.append(f"المحتوى العلمي/المعرفي المراد تحويله إلى موشن جرافيك:\n{source_text[:18000]}")
    return "\n\n".join(parts)


def validate_brief(
    raw: Dict[str, Any],
    *,
    motion_style: str,
    aspect: str,
    asset_mode: str,
    fallback_title: str = "عرض موشن جرافيك احترافي",
    user_brief_notes: str = "",
) -> Dict[str, Any]:
    st_meta = msa.resolve_motion_style(motion_style)
    craft = get_style_craft_guide(st_meta["id"])
    allowed_fonts = {
        "Cairo", "Amiri", "Aref Ruqaa", "Lalezar",
        "Rubik", "IBM Plex Sans Arabic", "Lemonada", "El Messiri",
    }
    raw_pal = raw.get("palette") if isinstance(raw.get("palette"), dict) else {}
    def_pal = craft["default_palette"]
    palette = {
        k: str(raw_pal.get(k) or def_pal[k]).strip()
        for k in ("bg", "surface", "primary", "secondary", "accent", "ink", "muted")
    }
    raw_fonts = raw.get("fonts") if isinstance(raw.get("fonts"), dict) else {}
    rec_fonts = craft.get("recommended_fonts") or ["Cairo", "IBM Plex Sans Arabic", "Amiri"]
    def _pick_font(val: Any, fb: str) -> str:
        s = str(val or "").strip()
        return s if s in allowed_fonts else fb

    fonts = {
        "display": _pick_font(raw_fonts.get("display"), rec_fonts[0]),
        "body": _pick_font(raw_fonts.get("body"), rec_fonts[1] if len(rec_fonts) > 1 else "Cairo"),
        "accent": _pick_font(raw_fonts.get("accent"), rec_fonts[-1]),
    }

    try:
        dur = int(round(float(raw.get("target_duration_sec") or 45)))
    except Exception:
        dur = 45
    dur = max(24, min(95, dur))

    allowed = [str(x).strip() for x in (raw.get("allowed") or []) if str(x).strip()][:6]
    if not allowed:
        allowed = [
            f"تطبيق لغة نمط {st_meta['name_ar']} بمرونة وتنوع بصري بين كل مشهد وآخر",
            "نصوص عربية قصيرة عالية التباين بمساحات تنفس مريحة للقراءة",
            "حركة GSAP متدرجة ومؤثرات صوتية متزامنة مع لحظات الدخول والإبراز",
        ]
    forbidden = [str(x).strip() for x in (raw.get("forbidden") or []) if str(x).strip()][:6]
    if not forbidden:
        forbidden = [
            "عدم تكرار نفس القالب أو التركيب البصري في أكثر من مشهد",
            "عدم فرض طابع بريدي أو إطار بولارويد موحد على جميع المشاهد",
            "عدم وضع شريط HUD علوي أو شريط ترجمة سفلي ثابت يقيّد التصميم",
            "عدم تكديس نصوص طويلة أو تداخل العناصر فوق بعضها",
        ]

    return {
        "project_title": str(raw.get("project_title") or fallback_title).strip()[:110],
        "discipline": str(raw.get("discipline") or "محتوى معرفي وتعليمي").strip()[:80],
        "target_audience": str(raw.get("target_audience") or "المهتمون والباحثون والجمهور العام المتعلم").strip()[:220],
        "core_message": str(raw.get("core_message") or fallback_title).strip()[:280],
        "goal": str(raw.get("goal") or "تبسيط الفكرة وإيصالها بصريًا وحركيًا بأعلى احترافية").strip()[:220],
        "tone": str(raw.get("tone") or "احترافي مشوّق وواضح").strip()[:140],
        "target_duration_sec": dur,
        "aspect": "9:16" if aspect == "9:16" else "16:9",
        "motion_style": st_meta["id"],
        "motion_style_ar": st_meta["name_ar"],
        "motion_style_en": st_meta["name_en"],
        "asset_mode": msa.resolve_asset_mode(asset_mode, st_meta["id"]),
        "palette": palette,
        "fonts": fonts,
        "allowed": allowed,
        "forbidden": forbidden,
        "user_brief_notes": str(user_brief_notes or "").strip()[:1200],
    }


def render_brief_markdown(brief: Dict[str, Any]) -> str:
    pal = brief.get("palette") or {}
    fnt = brief.get("fonts") or {}
    allowed_md = "\n".join(f"- {x}" for x in (brief.get("allowed") or []))
    forbid_md = "\n".join(f"- {x}" for x in (brief.get("forbidden") or []))
    notes = brief.get("user_brief_notes") or ""
    return (
        f"# البريف الإبداعي — {brief.get('project_title', '')}\n\n"
        f"- **المجال:** {brief.get('discipline', '')}\n"
        f"- **الجمهور المستهدف:** {brief.get('target_audience', '')}\n"
        f"- **الرسالة الجوهرية:** {brief.get('core_message', '')}\n"
        f"- **الهدف:** {brief.get('goal', '')}\n"
        f"- **النبرة (Tone):** {brief.get('tone', '')}\n"
        f"- **النمط (Style):** {brief.get('motion_style_ar', '')} ({brief.get('motion_style_en', '')})\n"
        f"- **المقاس:** {brief.get('aspect', '16:9')} · **المدة المستهدفة:** ~{brief.get('target_duration_sec', 45)} ثانية\n"
        f"- **الألوان:** الخلفية `{pal.get('bg')}` · السطح `{pal.get('surface')}` · الرئيسي `{pal.get('primary')}` · الثانوي `{pal.get('secondary')}` · التمييز `{pal.get('accent')}` · الحبر `{pal.get('ink')}`\n"
        f"- **الخطوط:** العناوين `{fnt.get('display')}` · المتن `{fnt.get('body')}` · اللمسة اليدوية/الثانوية `{fnt.get('accent')}`\n"
        + (f"- **توجيهات صاحب المشروع:** {notes}\n" if notes else "")
        + f"\n## المسموح والمطلوب\n{allowed_md}\n\n## الممنوع\n{forbid_md}\n"
    )


# =============================================================================
# المرحلة 2: تحويل الفكرة لمشاهد وتجهيز السكربت (Storyboard)
# =============================================================================
def build_storyboard_system_prompt(brief: Dict[str, Any]) -> str:
    craft = get_style_craft_guide(brief["motion_style"])
    dim = "1080×1920 (طولي 9:16)" if brief["aspect"] == "9:16" else "1920×1080 (عرضي 16:9)"
    asset_mode = brief.get("asset_mode", "vector_svg")
    want_video_bg = (brief.get("motion_style") == "cinematic_video_bg") or (asset_mode == "ai_video_bg")
    want_img = asset_mode in ("ai_cutout", "ai_realistic")
    if want_video_bg:
        img_rule = (
            'هذا المشروع يعتمد على «خلفيات فيديو متحركة تحت الشرح» (`ai_video_bg`): يجب في **كل مشهد بلا استثناء** ملء الحقل "video_bg": '
            '{"needed": true, "prompt_en": "..."} بوصف سينمائي إنجليزي غني ومطابق بدقة لسياق ذلك المشهد '
            '(مثلاً في حديث السحر: أدخنة داكنة متصاعدة، حبال معقدة، صحراء قاحلة وقت الغسق، أماكن مظلمة ومهجورة). '
            'توجيه حتمي لازم في جميع الفيديوهات دون استثناء: أي كائن حي (إنسان أو حيوان أو طائر) يظهر في الفيديو يجب أن يُصوَّر **من الخلف فقط (rear back-view / filmed strictly from behind)** ولا يُصوَّر من الأمام ولا يظهر وجهه أبدًا، وبلا أي نص أو حروف داخل الفيديو! '
            'واجعل "image_asset": {"needed": false}.'
        )
    elif want_img:
        if brief.get("motion_style") == "collage_cutout":
            img_rule = (
                'هذا المشروع بنمط «الكولاج والقصاصات بأسلوب Vox ثلاثي الطبقات»: يمكنك طلب قصاصات AI في 2 إلى 4 مشاهد عبر "image_asset" '
                'مع تحديد الطبقة "layer": ("foreground" لقصاصة مقدمة ملونة، أو "midground_halftone" لقصاصة طبقة وسطى تُحوّل تلقائيًا إلى نقط طباعة أبيض وأسود بظل أحمر مُزاح، أو "scene_photo" لصورة أرشيفية)، '
                'ويمكنك في مشهد افتتاحي أو ذروة إضافة حقل اختياري "midground_prompt_en" لتوليد طبقة وسطى نقطية تنبت من خلف طبقة المقدمة الملونة!'
            )
        else:
            img_rule = (
                'يمكنك طلب صورة AI (cutout أو scene_photo أو illustration) في المشاهد التي ترفع القيمة البصرية فعلاً (2 إلى 4 مشاهد كحد أقصى) عبر الحقل "image_asset".'
            )
    else:
        img_rule = (
            'وضع الخامات الحالي يعتمد على الفيكتور/الأيقونات والتايبوجرافي، فاجعل "image_asset": {"needed": false} وركّز على رسوم SVG مخصّصة وحركة قوية.'
        )
    video_bg_schema_line = (
        '      "video_bg": {"needed": true, "prompt_en": "Vivid cinematic English video background prompt tailored to this scene context; ANY living being MUST be filmed strictly from behind (rear back-view only, never front view); NO text"},\n'
        if want_video_bg else ""
    )
    return (
        "أنت كاتب سيناريو ومخرج مشاهد موشن جرافيك (الخطوة 2: تحويل الفكرة إلى مشاهد مترابطة + فويس أوفر).\n"
        f"النمط: {brief['motion_style_ar']} ({brief['motion_style_en']}) · المقاس: {dim}\n"
        f"فلسفة النمط:\n{craft['art_direction']}\n\n"
        "أخرج كائن JSON صالحًا فقط بهذا البناء:\n"
        "{\n"
        '  "scenes": [\n'
        "    {\n"
        '      "scene_id": "scene_1",\n'
        '      "role": "hook | context | concept | comparison | evidence | steps | climax | outro",\n'
        '      "layout_archetype": "اسم تركيب بصري فريد لهذا المشهد (لا يتكرر في أي مشهد آخر!)",\n'
        '      "headline": "عنوان شاشة موجز وقوي (3-7 كلمات)",\n'
        '      "subline": "سطر شارح مختصر جدًا (4-10 كلمات أو فارغ)",\n'
        '      "key_callout": "العبارة أو الرقم أو الخلاصة التي ستُبرز حركيًا (2-6 كلمات)",\n'
        '      "bullets": ["نقطة موجزة 1 (اختياري)", "نقطة موجزة 2"],\n'
        '      "narration": "نص التعليق الصوتي العربي الفصيح السلس (12-26 كلمة) يكفي وقته لقراءة الشاشة بارتياح",\n'
        '      "estimated_duration_sec": 7.5,\n'
        '      "visual_direction": "وصف إخراجي دقيق للطبقات البصرية وتوزيعها في الإطار وحركة الدخول والإبراز والخروج وتنويعها عن باقي المشاهد",\n'
        '      "sfx_cues": [{"offset_ratio": 0.08, "cue_type": "whoosh|paper|pop|marker|click|stamp|chime|notify|tick|boom"}],\n'
        f'{video_bg_schema_line}'
        '      "image_asset": {"needed": false, "kind": "cutout|scene_photo|illustration", "prompt_en": "English visual prompt without ANY text or letters"}\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        "شروط صارمة:\n"
        "- اصنع 5 أو 6 مشاهد متماسكة دراميًا تغطي الفكرة كاملةً.\n"
        f"- {msa.NO_META_SCENE_LABELS_PROMPT_RULE}\n"
        f"- {msa.KINETIC_TYPOGRAPHY_CRAFT_RULE}\n"
        "- يُمنع منعًا باتًا تكرار نفس `layout_archetype` أو نفس التكوين البصري في مشهدين!\n"
        "- نصوص الشاشة مكثفة وقابلة للقراءة فورًا (لا فقرات طويلة أبدًا) بينما الشرح التفصيلي يكون في التعليق الصوتي `narration`.\n"
        f"- {img_rule}\n"
        "- إذا طلبت صورة AI في `prompt_en` فيجب أن تكون بالإنجليزية وبلا أي نصوص أو حروف داخل الصورة، وإذا كانت `cutout` فاطلب كائنًا معزولًا على خلفية بيضاء صافية لقصّه تلقائيًا.\n"
        "- قاعدة JSON صارمة: ممنوع استخدام علامات التنصيص الإنجليزية المزدوجة (\") داخل أي نص عربي أو وصف إخراجي؛ استخدم الأقواس العربية «...» بدلًا منها دائمًا، وأبقِ وصف `visual_direction` مركزًا في 2–3 جمل واضحة."
    )


def build_storyboard_user_prompt(
    brief: Dict[str, Any],
    source_text: str,
    available_sfx: Optional[List[str]] = None,
) -> str:
    sfx_note = ", ".join(available_sfx[:20]) if available_sfx else "whoosh, paper, pop, marker, click, chime"
    return (
        f"البريف المعتمد:\n{render_brief_markdown(brief)}\n"
        f"المؤثرات الصوتية المتاحة في مجلد الأصوات: {sfx_note}\n\n"
        f"المحتوى المصدر:\n{source_text[:28000]}"
    )


def validate_storyboard(raw: Dict[str, Any], brief: Dict[str, Any]) -> Dict[str, Any]:
    raw_scenes = raw.get("scenes") if isinstance(raw.get("scenes"), list) else []
    scenes: List[Dict[str, Any]] = []
    cursor = 0.0
    used_layouts: set = set()
    valid_cues = {"whoosh", "paper", "pop", "marker", "click", "stamp", "chime", "notify", "tick", "boom"}
    fallback_layouts = [
        "hero_statement_reveal",
        "asymmetric_editorial_split",
        "visual_diagram_flow",
        "stacked_focal_callouts",
        "contrast_comparison_spread",
        "dramatic_verdict_climax",
    ]
    for i, sc in enumerate(raw_scenes[:7]):
        if not isinstance(sc, dict):
            continue
        headline = msa.strip_meta_scene_labels(str(sc.get("headline") or ""), fallback=brief.get("project_title") or "")[:110] or str(brief.get("project_title") or "عرض معرفي")[:110]
        subline = msa.strip_meta_scene_labels(str(sc.get("subline") or ""), fallback="")[:140]
        key_callout = msa.strip_meta_scene_labels(str(sc.get("key_callout") or headline), fallback=headline)[:95]
        bullets = [
            msa.strip_meta_scene_labels(str(b), fallback="")[:90]
            for b in (sc.get("bullets") or [])
            if msa.strip_meta_scene_labels(str(b), fallback="")
        ][:4]
        narration = str(sc.get("narration") or f"{headline}. {subline}").strip()[:420]

        # حساب مدة مريحة للقراءة بناءً على عدد الكلمات (الخطوة 2: وقت كافٍ للقراءة)
        word_count = len(re.findall(r"\S+", narration))
        reading_sec = max(5.2, round(word_count / 2.25 + 1.4, 2))
        try:
            est = float(sc.get("estimated_duration_sec") or reading_sec)
        except Exception:
            est = reading_sec
        dur = round(max(4.8, min(14.0, max(est, reading_sec * 0.85))), 2)

        layout = str(sc.get("layout_archetype") or fallback_layouts[i % len(fallback_layouts)]).strip()[:70]
        if layout in used_layouts:
            layout = f"{layout}_{i + 1}"
        used_layouts.add(layout)

        cues_clean: List[Dict[str, Any]] = []
        for c in (sc.get("sfx_cues") or [])[:4]:
            if not isinstance(c, dict):
                continue
            ct = str(c.get("cue_type") or "whoosh").strip().lower()
            if ct not in valid_cues:
                ct = "whoosh"
            try:
                ratio = max(0.02, min(0.92, float(c.get("offset_ratio") or 0.1)))
            except Exception:
                ratio = 0.1
            cues_clean.append({"offset_ratio": round(ratio, 3), "cue_type": ct})
        if not cues_clean:
            cues_clean = [{"offset_ratio": 0.08, "cue_type": "paper" if brief["motion_style"] == "collage_cutout" else "whoosh"}]

        img_raw = sc.get("image_asset") if isinstance(sc.get("image_asset"), dict) else {}
        img_needed = bool(img_raw.get("needed")) and bool(str(img_raw.get("prompt_en") or "").strip())
        img_kind = str(img_raw.get("kind") or "cutout").strip().lower()
        if img_kind not in ("cutout", "scene_photo", "illustration"):
            img_kind = "cutout"
        img_layer = str(img_raw.get("layer") or "").strip().lower()
        if img_layer not in ("foreground", "midground_halftone", "scene_photo", ""):
            img_layer = ""
        mid_prompt_en = str(img_raw.get("midground_prompt_en") or "").strip()[:360]

        want_vbg = (brief.get("motion_style") == "cinematic_video_bg") or (brief.get("asset_mode") == "ai_video_bg")
        vbg_raw = sc.get("video_bg") if isinstance(sc.get("video_bg"), dict) else {}
        vbg_prompt = str(vbg_raw.get("prompt_en") or "").strip()[:700]
        if want_vbg and not vbg_prompt:
            # توليد وصف خلفي سينمائي افتراضي متسق مع المشهد إذا أغفل النموذج الحقل
            vbg_prompt = (
                f"Atmospheric moody cinematic documentary background environment reflecting '{brief.get('discipline') or 'historical knowledge'}', "
                "slow drifting ambient light and soft shadows, deep film contrast, slow camera glide"
            )
        if vbg_prompt:
            vbg_prompt = msa.enforce_video_bg_prompt_rules(vbg_prompt)

        scenes.append({
            "scene_id": f"scene_{i + 1}",
            "role": str(sc.get("role") or ("hook" if i == 0 else "concept")).strip()[:30],
            "layout_archetype": layout,
            "headline": headline,
            "subline": subline,
            "key_callout": key_callout,
            "bullets": bullets,
            "narration": narration,
            "duration": dur,
            "start_sec": round(cursor, 2),
            "end_sec": round(cursor + dur, 2),
            "visual_direction": str(sc.get("visual_direction") or f"تكوين بصري مبتكر بأسلوب {brief['motion_style_ar']}").strip()[:500],
            "sfx_cues": cues_clean,
            "video_bg": {
                "needed": bool(want_vbg or vbg_raw.get("needed")),
                "prompt_en": vbg_prompt,
            },
            "image_asset": {
                "needed": img_needed and not want_vbg,
                "kind": img_kind,
                "layer": img_layer,
                "prompt_en": str(img_raw.get("prompt_en") or "").strip()[:360],
                "midground_prompt_en": mid_prompt_en,
            },
        })
        cursor += dur

    if not scenes:
        scenes = [{
            "scene_id": "scene_1",
            "role": "hook",
            "layout_archetype": "hero_statement_reveal",
            "headline": brief["project_title"],
            "subline": brief["core_message"][:90],
            "key_callout": brief["discipline"],
            "bullets": [],
            "narration": brief["core_message"],
            "duration": 8.0,
            "start_sec": 0.0,
            "end_sec": 8.0,
            "visual_direction": f"مشهد افتتاحي قوي يعكس هوية {brief['motion_style_ar']}",
            "sfx_cues": [{"offset_ratio": 0.08, "cue_type": "whoosh"}],
            "image_asset": {"needed": False, "kind": "cutout", "prompt_en": ""},
        }]
        cursor = 8.0

    return {
        "title": brief["project_title"],
        "discipline": brief["discipline"],
        "motion_style": brief["motion_style"],
        "aspect": brief["aspect"],
        "total_duration": round(cursor, 2),
        "scenes": scenes,
    }


def apply_exact_audio_durations(storyboard: Dict[str, Any], exact_durs: List[float]) -> Dict[str, Any]:
    scenes = storyboard.get("scenes") or []
    if len(exact_durs) != len(scenes):
        return storyboard
    cursor = 0.0
    for sc, d_sec in zip(scenes, exact_durs):
        d_clean = max(3.8, round(float(d_sec), 2))
        sc["duration"] = d_clean
        sc["start_sec"] = round(cursor, 2)
        cursor += d_clean
        sc["end_sec"] = round(cursor, 2)
    storyboard["total_duration"] = round(cursor, 2)
    return storyboard


# =============================================================================
# المرحلة 3: تجهيز الخامات (Assets + Textures + SFX + Reference + Manifest)
# =============================================================================
def collect_director_video_bg_jobs(
    storyboard: Dict[str, Any],
    brief: Dict[str, Any],
    asset_mode: str,
    aspect: str = "16:9",
) -> List[Dict[str, Any]]:
    """تجميع مهام توليد فيديوهات الخلفية المتحركة لكل مشهد مع فرض قاعدة التصوير من الخلف حتميًا."""
    style_id = msa.resolve_motion_style(brief.get("motion_style"))["id"]
    resolved_mode = msa.resolve_asset_mode(asset_mode, style_id)
    if style_id != "cinematic_video_bg" and resolved_mode != "ai_video_bg":
        return []

    scenes = storyboard.get("scenes") or []
    jobs: List[Dict[str, Any]] = []
    for sc in scenes[:6]:
        vb = sc.get("video_bg") if isinstance(sc.get("video_bg"), dict) else {}
        raw_p = str(vb.get("prompt_en") or "").strip()
        if not raw_p:
            raw_p = f"Atmospheric cinematic background scene for {brief.get('project_title') or 'documentary explanation'}, moody lighting, slow gliding camera"
        enforced_prompt = msa.enforce_video_bg_prompt_rules(raw_p)
        jobs.append({
            "key": f"{sc['scene_id']}_bg_video",
            "scene_id": sc["scene_id"],
            "filename": f"assets/{sc['scene_id']}_bg.mp4",
            "aspect": "9:16" if aspect == "9:16" else "16:9",
            "duration": min(8, max(5, int(round(float(sc.get("duration") or 6.0))))),
            "start_sec": float(sc.get("start_sec") or 0.0),
            "scene_duration": float(sc.get("duration") or 6.0),
            "prompt": enforced_prompt,
            "description": raw_p[:240],
        })
    return jobs


def collect_director_image_jobs(
    storyboard: Dict[str, Any],
    brief: Dict[str, Any],
    asset_mode: str,
    aspect: str = "16:9",
) -> List[Dict[str, Any]]:
    st_meta = msa.resolve_motion_style(brief["motion_style"])
    style_id = st_meta["id"]
    resolved_mode = msa.resolve_asset_mode(asset_mode, style_id)
    if resolved_mode not in ("ai_cutout", "ai_realistic"):
        return []

    scenes = storyboard.get("scenes") or []
    jobs: List[Dict[str, Any]] = []
    style_hint = st_meta.get("image_style_prompt") or ""
    photo_size = "1024x1536" if aspect == "9:16" else "1536x1024"

    max_jobs = 6 if style_id == "collage_cutout" else 4
    for idx, sc in enumerate(scenes):
        if len(jobs) >= max_jobs:
            break
        ia = sc.get("image_asset") if isinstance(sc.get("image_asset"), dict) else {}
        if not ia.get("needed") or not ia.get("prompt_en"):
            continue
        kind = str(ia.get("kind") or "cutout").lower()
        layer_req = str(ia.get("layer") or "").lower()
        mid_prompt_raw = str(ia.get("midground_prompt_en") or "").strip()
        is_cutout = (kind == "cutout") or (resolved_mode == "ai_cutout" and kind != "scene_photo" and layer_req != "scene_photo")
        if is_cutout:
            is_collage = style_id == "collage_cutout"
            # في الكولاج بأسلوب Vox: توزيع تلقائي بين طبقة المقدمة الملونة والطبقة الوسطى النقطية أبيض وأسود بظل أحمر مُزاح
            if is_collage:
                if layer_req == "midground_halftone" or (not layer_req and idx % 2 == 1 and not mid_prompt_raw):
                    layer_role = "midground_halftone"
                    use_halftone = True
                    accent_col = (204, 34, 34)
                    accent_off = (-14, 12)
                else:
                    layer_role = "foreground"
                    use_halftone = False
                    accent_col = (217, 119, 6)
                    accent_off = (12, 10)
            else:
                layer_role = "foreground"
                use_halftone = False
                accent_col = None
                accent_off = (-14, 12)

            prompt = (
                f"{ia['prompt_en']}. Isolated single focal subject centered on a pure solid white #FFFFFF studio background, "
                f"clean sharp outer silhouette for easy transparent cutout, {style_hint}. "
                "STRICT: NO text, NO letters, NO numbers, NO watermarks."
            )
            jobs.append({
                "key": f"{sc['scene_id']}_asset",
                "scene_id": sc["scene_id"],
                "filename": f"assets/{sc['scene_id']}_cutout.png",
                "kind": "cutout",
                "layer_role": layer_role,
                "cutout": True,
                "sticker_border": style_id in ("collage_cutout", "character_based"),
                "halftone": use_halftone,
                "accent_stroke_color": accent_col,
                "accent_offset": accent_off,
                "size": "1024x1024",
                "prompt": prompt,
                "description": ia["prompt_en"],
            })
            # إذا طلب المخرج طبقة وسطى نقطية مرافقة للمقدمة الملونة في مشهد Vox ثلاثي الطبقات:
            if is_collage and mid_prompt_raw and len(jobs) < max_jobs:
                mid_prompt = (
                    f"{mid_prompt_raw}. Isolated single documentary subject centered on a pure solid white #FFFFFF studio background, "
                    "high-contrast crisp silhouette ready for B&W newspaper halftone cutout. "
                    "STRICT: NO text, NO letters, NO numbers, NO watermarks."
                )
                jobs.append({
                    "key": f"{sc['scene_id']}_mid_asset",
                    "scene_id": sc["scene_id"],
                    "filename": f"assets/{sc['scene_id']}_mid_halftone.png",
                    "kind": "cutout",
                    "layer_role": "midground_halftone",
                    "cutout": True,
                    "sticker_border": True,
                    "halftone": True,
                    "accent_stroke_color": (204, 34, 34),
                    "accent_offset": (-14, 12),
                    "size": "1024x1024",
                    "prompt": mid_prompt,
                    "description": mid_prompt_raw,
                })
        else:
            prompt = (
                f"{ia['prompt_en']}. {style_hint}. High-end editorial visual composition. "
                "STRICT: NO text, NO letters, NO numbers, NO watermarks."
            )
            jobs.append({
                "key": f"{sc['scene_id']}_asset",
                "scene_id": sc["scene_id"],
                "filename": f"assets/{sc['scene_id']}_visual.png",
                "kind": kind,
                "layer_role": "scene_photo",
                "cutout": False,
                "sticker_border": False,
                "halftone": False,
                "accent_stroke_color": None,
                "size": photo_size,
                "prompt": prompt,
                "description": ia["prompt_en"],
            })
    return jobs


def prepare_style_textures(project_dir: Path, motion_style: str, width: int, height: int) -> List[Dict[str, Any]]:
    assets_dir = project_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    craft = get_style_craft_guide(motion_style)
    out: List[Dict[str, Any]] = []
    for tex in craft.get("textures") or []:
        target = assets_dir / tex
        if tex == "paper_kraft.jpg":
            if mss.generate_kraft_paper_texture(target, width, height):
                out.append({
                    "path": f"./assets/{tex}",
                    "type": "texture",
                    "width": width,
                    "height": height,
                    "description": "Warm folded kraft paper studio background texture with diagonal crease and subtle paper fibers",
                })
        elif tex == "paper_cream.jpg":
            if _generate_cream_paper_texture(target, min(width, 1280), min(height, 1280)):
                out.append({
                    "path": f"./assets/{tex}",
                    "type": "texture",
                    "width": min(width, 1280),
                    "height": min(height, 1280),
                    "description": "Soft archival cream uncoated editorial paper texture for layered clippings and cards",
                })
        elif tex == "dot_grid.png":
            if _generate_dot_grid_texture(target, 64, 64):
                out.append({
                    "path": f"./assets/{tex}",
                    "type": "tile_texture",
                    "width": 64,
                    "height": 64,
                    "description": "Subtle seamless dot-grid background pattern tile",
                })
    return out


def _generate_cream_paper_texture(out_path: Path, width: int = 1280, height: int = 900) -> bool:
    try:
        import random
        from PIL import Image, ImageFilter
        img = Image.new("RGB", (width, height), (245, 237, 222))
        rng = random.Random(108)
        px = img.load()
        for y in range(0, height, 2):
            for x in range(0, width, 2):
                d = rng.randint(-5, 5)
                c = (
                    max(0, min(255, 245 + d)),
                    max(0, min(255, 237 + d)),
                    max(0, min(255, 222 + d)),
                )
                px[x, y] = c
                if x + 1 < width:
                    px[x + 1, y] = c
                if y + 1 < height:
                    px[x, y + 1] = c
        img = img.filter(ImageFilter.GaussianBlur(radius=0.6))
        img.save(out_path, format="JPEG", quality=88)
        return True
    except Exception:
        return False


def _generate_dot_grid_texture(out_path: Path, width: int = 64, height: int = 64) -> bool:
    try:
        from PIL import Image, ImageDraw
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        dr = ImageDraw.Draw(img)
        for y in (16, 48):
            for x in (16, 48):
                dr.ellipse((x - 1, y - 1, x + 1, y + 1), fill=(120, 130, 150, 55))
        img.save(out_path, format="PNG")
        return True
    except Exception:
        return False


def mix_director_sfx(
    storyboard: Dict[str, Any],
    project_dir: Path,
    motion_style: str,
    user_sfx_dir: Optional[Path] = None,
    custom_sfx_folder: str = "",
) -> Tuple[bool, Dict[str, Any]]:
    total_dur = float(storyboard.get("total_duration") or 30.0)
    cues: List[Tuple[float, str]] = []
    for sc in (storyboard.get("scenes") or []):
        st = float(sc.get("start_sec") or 0.0)
        dur = float(sc.get("duration") or 6.0)
        for c in (sc.get("sfx_cues") or []):
            t = st + dur * float(c.get("offset_ratio") or 0.1)
            cues.append((max(0.05, round(t, 2)), str(c.get("cue_type") or "whoosh")))
    if not cues:
        cues = [(0.15, "whoosh")]
    sfx_path = project_dir / "sfx.wav"
    sfx_info = msa.mix_sfx_from_folder(
        cues=cues,
        total_duration=total_dur + 0.5,
        out_wav_path=str(sfx_path),
        user_sfx_dir=user_sfx_dir,
        custom_folder=custom_sfx_folder,
        motion_style=motion_style,
    )
    has_sfx = bool(sfx_info.get("ok") and sfx_path.is_file())
    return has_sfx, sfx_info


def copy_reference_files(project_dir: Path, ref_paths: Optional[List[Path]] = None) -> List[Dict[str, Any]]:
    if not ref_paths:
        return []
    ref_dir = project_dir / "reference"
    ref_dir.mkdir(parents=True, exist_ok=True)
    copied: List[Dict[str, Any]] = []
    for p in ref_paths[:3]:
        try:
            if not p.is_file() or p.suffix.lower() not in SUPPORTED_REF_IMAGE_EXTS:
                continue
            dst = ref_dir / p.name
            shutil.copy2(p, dst)
            copied.append({
                "name": p.name,
                "path": f"./reference/{p.name}",
                "abs_path": str(dst),
            })
        except Exception:
            continue
    return copied


def build_assets_manifest(
    project_dir: Path,
    texture_entries: List[Dict[str, Any]],
    generated_image_entries: List[Dict[str, Any]],
    reference_entries: List[Dict[str, Any]],
    has_narration: bool,
    narr_filename: str,
    has_sfx: bool,
    sfx_info: Dict[str, Any],
    generated_video_entries: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    manifest = {
        "gsap_script": "./gsap.min.js",
        "textures": texture_entries,
        "scene_images": generated_image_entries,
        "scene_videos": list(generated_video_entries or []),
        "reference_files": [{"name": r["name"], "path": r["path"]} for r in reference_entries],
        "audio": {
            "narration": f"./{narr_filename}" if has_narration and narr_filename else None,
            "sfx_mix": "./sfx.wav" if has_sfx else None,
            "sfx_sources_used": list((sfx_info or {}).get("used_files") or []),
        },
    }
    (project_dir / "assets_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


# =============================================================================
# المرحلة 4: صياغة البرومبت الهندسي الاحترافي الكامل (Master Production Prompt)
# =============================================================================
def synthesize_master_production_prompt(
    brief: Dict[str, Any],
    storyboard: Dict[str, Any],
    assets_manifest: Dict[str, Any],
    width: int,
    height: int,
) -> str:
    craft = get_style_craft_guide(brief["motion_style"])
    total_dur = float(storyboard.get("total_duration") or 30.0)
    is_v = height > width
    safe_margin = "64px horizontal, 120px top/bottom" if is_v else "88px horizontal, 72px vertical"

    scenes_block_lines: List[str] = []
    for idx, sc in enumerate(storyboard.get("scenes") or []):
        bullets_str = " | ".join(sc.get("bullets") or [])
        cues_str = ", ".join(
            f"{sc['start_sec'] + sc['duration'] * c['offset_ratio']:.2f}s ({c['cue_type']})"
            for c in (sc.get("sfx_cues") or [])
        )
        scenes_block_lines.append(
            f"### Scene {idx + 1} (`{sc['scene_id']}`) — [{sc['start_sec']:.2f}s → {sc['end_sec']:.2f}s] (duration: {sc['duration']:.2f}s)\n"
            f"- **Role:** {sc.get('role')} · **Unique Layout Archetype:** `{sc.get('layout_archetype')}`\n"
            f"- **Headline (MUST appear verbatim in Arabic):** {sc.get('headline')}\n"
            + (f"- **Subline:** {sc.get('subline')}\n" if sc.get("subline") else "")
            + f"- **Key Callout (highlight visually):** {sc.get('key_callout')}\n"
            + (f"- **Bullets:** {bullets_str}\n" if bullets_str else "")
            + f"- **Voiceover Context (timed to this exact window):** {sc.get('narration')}\n"
            + f"- **Art & Motion Direction:** {sc.get('visual_direction')}\n"
            + f"- **Synced SFX Moments:** {cues_str}\n"
        )
    scenes_block = "\n".join(scenes_block_lines)

    assets_lines: List[str] = []
    for t in (assets_manifest.get("textures") or []):
        assets_lines.append(f"- `{t['path']}` ({t.get('width')}×{t.get('height')}, {t.get('type')}): {t.get('description')}")
    for im in (assets_manifest.get("scene_images") or []):
        role_note = f", layer=`{im.get('layer_role')}`" if im.get("layer_role") else ""
        ht_note = ", B&W_halftone_red_offset=True" if im.get("halftone") else ""
        assets_lines.append(
            f"- `{im['path']}` (for `{im.get('scene_id')}`, kind=`{im.get('kind')}`, cutout={im.get('cutout')}{role_note}{ht_note}): {im.get('description')}"
        )
    scene_videos = assets_manifest.get("scene_videos") or []
    for vid in scene_videos:
        assets_lines.append(
            f"- `{vid['path']}` (BACKGROUND VIDEO MP4 for `{vid.get('scene_id')}`, data-start=`{vid.get('start_sec', 0):.2f}`, data-duration=`{vid.get('scene_duration', 6):.2f}`): {vid.get('description')}"
        )
    if not assets_lines:
        assets_lines.append("- No external image files required — craft bespoke rich inline SVGs, shapes, typography, and motion layers directly in HTML/CSS/SVG.")
    assets_block = "\n".join(assets_lines)

    video_bg_contract = ""
    if scene_videos:
        video_bg_contract = (
            "\n## 3B. Mandatory Animated Video Background Integration Rules\n"
            "- EVERY scene that has a `scene_videos` MP4 entry above MUST render it as a full-bleed background layer inside its `<section class=\"scene\">` using EXACTLY:\n"
            '  `<video class="bg-video" src="./assets/scene_X_bg.mp4" data-start="{start_sec}" data-duration="{duration}" muted playsinline loop preload="auto"></video>`\n'
            "- Style `.bg-video` with `position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; pointer-events: none; z-index: 0;`.\n"
            "- ALWAYS place ONLY a soft natural cinema vignette gradient (`z-index: 1`, `rgba(4,7,14,0.12)` → `rgba(4,7,14,0.74)`) directly over `.bg-video`, and float ALL Arabic text (`z-index: 2`) **COMPLETELY FREE WITHOUT ANY BOXES, CONTAINERS, CARDS, BORDERS, OR PANEL BACKGROUNDS** — rely on crisp multi-layered `text-shadow` so the silent AI video remains 100% open and alive behind the typography!\n"
        )

    collage_vox_contract = ""
    if brief.get("motion_style") == "collage_cutout":
        collage_vox_contract = (
            "\n## 3C. Mandatory Vox-Style 3-Layer Collage Choreography Rules\n"
            "- **ONE CONTINUOUS SHOT (LOCKED PAPER WORLD):** Keep the shared kraft paper texture (`./assets/paper_kraft.jpg`) permanently anchored on `#stage` / `#root` across ALL scenes from 0.00s to the end. NEVER use black fades or full-screen opacity washes that break the shared paper world; instead, spring props/cutouts/clippings cleanly in and out of the frame.\n"
            "- **TRUE 3-LAYER 2.5D DEPTH:** For scenes with cutouts, layer `foreground` cutouts at `z-index: 12` and `midground_halftone` cutouts (already processed with B&W halftone + crimson offset silhouette) at `z-index: 6`. Animate the foreground UP first (`y: 260→0`, `ease: 'back.out(1.55)'`), then stagger the midground halftone popping up **from behind** the foreground (`y: 220→0`, `rotation: -12→-4`, `ease: 'back.out(1.75)'`).\n"
            "- **DATA-DRIVEN EDITORIAL VARIETY:** Include at least ONE scene with a live self-drawing SVG rising line/bar chart or big animated metric on taped graph paper, and at least ONE scene with an editorial SVG route/contour map or high-contrast dark charcoal ripped-paper verdict banner — NEVER repeat the same Polaroid layout across scenes!\n"
        )

    ref_note = ""
    if assets_manifest.get("reference_files"):
        names = ", ".join(r["name"] for r in assets_manifest["reference_files"])
        ref_note = (
            f"\n## Visual Reference Guidance\n"
            f"Reference images attached (`{names}`): study their lighting, editorial polish, tactile craft, typography contrast, and pacing. "
            "Draw artistic inspiration from their quality and visual mood WITHOUT copying their literal text or cloning identical stamps/frames across scenes.\n"
        )

    pal = brief.get("palette") or {}
    fnt = brief.get("fonts") or {}

    return f"""# Master Motion Graphics Production Prompt — FULL FINAL DELIVERY (NO 20% SAMPLE)

You are an elite Arabic Motion Graphics Art Director & GSAP 3 Creative Coder.
Your mission is to build the **COMPLETE, FINAL, BROADCAST-GRADE** motion graphics production directly in ONE delivery (do NOT stop at a 20% preview — code ALL scenes from 0.00s to {total_dur:.2f}s completely!).

## 1. Creative Brief
- **Title:** {brief['project_title']}
- **Discipline:** {brief['discipline']}
- **Target Audience:** {brief['target_audience']}
- **Core Message:** {brief['core_message']}
- **Goal:** {brief['goal']}
- **Tone:** {brief['tone']}
- **Canvas:** `{width}px × {height}px` ({brief['aspect']}), 30fps, exact total duration `{total_dur:.2f}s`, `dir="rtl"`
- **Motion Style:** {brief['motion_style_ar']} ({craft['craft_name']})
- **Color Palette:** bg=`{pal.get('bg')}`, surface=`{pal.get('surface')}`, primary=`{pal.get('primary')}`, secondary=`{pal.get('secondary')}`, accent=`{pal.get('accent')}`, ink=`{pal.get('ink')}`, muted=`{pal.get('muted')}`
- **Local Arabic Fonts Available:** display=`'{fnt.get('display')}'`, body=`'{fnt.get('body')}'`, accent=`'{fnt.get('accent')}'` (all of `Cairo`, `Amiri`, `Aref Ruqaa`, `Lalezar`, `Rubik`, `IBM Plex Sans Arabic`, `Lemonada`, `El Messiri` are locally loaded — never add external CDN font links).

## 2. Style Craft Philosophy & Anti-Template Rules
{craft['art_direction']}

**Allowed:**
{chr(10).join('- ' + x for x in brief.get('allowed') or [])}

**Strictly Forbidden:**
{chr(10).join('- ' + x for x in brief.get('forbidden') or [])}
- ZERO legacy HUD top bars (`hud-top`), ZERO fixed bottom subtitle bars (`sub-bar`), ZERO repetitive 3-card grids (`pillar-st-card`).
- **STRICTLY ZERO META-LABELS ON SCREEN:** NEVER render «الفصل الأول/الثاني», «المشهد الأول», «المحور الأول», «الجزء 1», «الشريحة», «القسم», «1/5 · الفصل», or `Scene 1 / Chapter 1` anywhere in the HTML! Every heading or tag must be pure subject-matter Arabic content from the topic itself.
- **MANDATORY KINETIC TYPOGRAPHY MOTION & SFX (ALL STYLES):** Animate Arabic text expressively across scenes using GSAP — combine **gravity drop & bounce** (`y: -85, ease: "bounce.out"`), **sharp impact shake** (`keyframes` x/rotation micro-tremor), **snappy rapid word-by-word reveal** (`stagger: 0.08`, `power4.out`), **scale punch** on key words (`scale: 1 → 1.18 → 1.04`), **live highlighter sweep** (`scaleX: 0→1` marker wash behind key phrase), **live hand-drawn SVG underline** (`strokeDashoffset → 0`), and **live hand-drawn SVG circle** around focal words — synchronized cleanly to the scene timestamps and SFX cues!
- NEVER repeat the same scene layout twice — every single scene must feel freshly art-directed!
{ref_note}
## 3. Exact Project Assets Manifest (Local Relative Paths Only)
{assets_block}
- **STRICT ASSET RULE:** Only use `<img src="...">`, `<video src="...">`, or `url(...)` paths listed verbatim above. NEVER invent nonexistent filenames or external `http(s)://` media URLs! Create additional visual props, icons, torn paper edges, tape strips, marker circles, arrows, charts, and decorative geometry using **rich inline SVG** and CSS.
{video_bg_contract}{collage_vox_contract}

## 4. Scene-by-Scene Storyboard & Exact Timestamps (Synced to Audio)
{scenes_block}

## 5. Strict Technical Contract (HyperFrames 1080p MP4 + Interactive Preview)
Return a **single clean HTML document** inside a ```html ... ``` fenced block with EXACTLY this structure:
1. `<style>` containing all custom CSS targeting `#root` (`width: {width}px; height: {height}px; position: relative; overflow: hidden;`) and your scene elements. Keep generous safe margins (`{safe_margin}`) so NO text or focal visual ever clips outside the `{width}×{height}` canvas.
2. `<div id="root" data-composition-id="root" data-width="{width}" data-height="{height}" data-fps="30" data-start="0" data-duration="{total_dur:.2f}">` containing ALL `{len(storyboard.get('scenes') or [])}` `<section class="scene" id="scene_1">` … `<section class="scene" id="scene_N">` layers stacked absolutely (`position: absolute; inset: 0; opacity: 0; overflow: hidden;`). Do NOT put `<audio>` tags inside `#root` (the runtime injects `narration` and `sfx.wav` automatically).
3. `<script>` using GSAP 3 (`gsap` is already loaded from `./gsap.min.js`):
   - Create ONE master paused timeline: `const tl = gsap.timeline({{ paused: true }});`
   - Animate EVERY scene cleanly at its EXACT `start_sec` → `end_sec` timestamp!
   - At `start_sec`, bring the scene to `opacity: 1` (`tl.set("#scene_i", {{ opacity: 1 }}, start_sec)`), choreograph layered staggered entrances, highlight/SVG stroke drawing (`strokeDashoffset`) aligned with SFX cues, and cleanly transition out at `end_sec - 0.35` (except the final scene which holds smoothly until `{total_dur:.2f}s`).
   - Add an explicit end marker `tl.to({{}}, {{ duration: 0.01 }}, {total_dur:.2f});` so `tl.duration()` matches `{total_dur:.2f}s`.
   - Register the timeline for HyperFrames and the player:
     ```js
     window.__timelines = window.__timelines || {{}};
     window.__timelines["root"] = tl;
     ```
   - **CRITICAL:** NO `setInterval`, NO `setTimeout`, NO un-synced CSS `@keyframes` animations, NO `document.write`, NO external JS libraries. Every motion must be driven 100% deterministically by `tl` so `tl.time(t)` scrubs cleanly at any frame!
   - Use **large, bold, ultra-legible Arabic typography** (`headline` 56px–92px, `subline`/`callout` 30px–44px, `bullets` 24px–32px) with crisp contrast against backgrounds.
   - Keep the complete HTML+CSS+SVG+GSAP crisp, clean, and well-structured (~320–620 lines total) so every scene is complete and never truncated.

Output ONLY the complete ```html ... ``` code block now."""


# =============================================================================
# المرحلة 5: استخراج الكود + التجميع + المراجعة الآلية الشاملة + التعديل الآلي
# =============================================================================
def extract_generated_html_parts(raw_reply: str) -> Dict[str, str]:
    """استخراج <style> ومحتوى #root و<script> من رد النموذج بأمان عالٍ."""
    text = str(raw_reply or "").strip()
    # استخراج أول كتلة ```html إن وُجدت
    m_fence = re.search(r"```(?:html)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
    if m_fence:
        text = m_fence.group(1).strip()

    styles = re.findall(r"<style[^>]*>([\s\S]*?)</style>", text, flags=re.IGNORECASE)
    style_css = "\n".join(s.strip() for s in styles if s.strip())

    # استخراج جميع سكربتات الكود (مع استبعاد <script src=...>)
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>", text, flags=re.IGNORECASE)
    timeline_js = "\n".join(s.strip() for s in scripts if s.strip())

    # استخراج داخل #root إن وُجد، وإلا داخل <body>
    root_inner = ""
    m_root = re.search(r'<div[^>]*\bid=["\']root["\'][^>]*>([\s\S]*)', text, flags=re.IGNORECASE)
    if m_root:
        after_root = m_root.group(1)
        # قصّ قبل أول <script أو </body>
        cut = re.split(r"<script\b|</body\s*>", after_root, maxsplit=1, flags=re.IGNORECASE)[0]
        # إزالة آخر </div> مغلق لـ #root
        last_div = cut.rfind("</div>")
        root_inner = (cut[:last_div] if last_div != -1 else cut).strip()
    else:
        m_body = re.search(r"<body[^>]*>([\s\S]*?)</body>", text, flags=re.IGNORECASE)
        if m_body:
            body_clean = re.sub(r"<script[\s\S]*?</script>", "", m_body.group(1), flags=re.IGNORECASE)
            body_clean = re.sub(r"<style[\s\S]*?</style>", "", body_clean, flags=re.IGNORECASE)
            root_inner = body_clean.strip()

    # تنظيف أي وسوم <audio> حقنها النموذج بالخطأ حتى لا تتضارب مع مشغلنا
    root_inner = re.sub(r"<audio\b[^>]*>[\s\S]*?</audio>", "", root_inner, flags=re.IGNORECASE)

    # ضمان تسجيل window.__timelines["root"]
    if timeline_js and "__timelines" not in timeline_js:
        if re.search(r"\b(?:const|let|var)\s+tl\b", timeline_js):
            timeline_js += '\nwindow.__timelines = window.__timelines || {};\nwindow.__timelines["root"] = tl;\n'

    return {
        "style_css": style_css,
        "root_inner_html": root_inner,
        "timeline_js": timeline_js,
        "raw_html": text,
    }


def assemble_director_project(
    *,
    parts: Dict[str, str],
    project_dir: Path,
    brief: Dict[str, Any],
    storyboard: Dict[str, Any],
    width: int,
    height: int,
    has_narration: bool,
    narr_filename: str,
    has_sfx: bool,
) -> Dict[str, Any]:
    """تجميع index.html (HyperFrames 1080p) وpreview.html (مشغّل تفاعلي متجاوب) من كود النموذج."""
    project_dir.mkdir(parents=True, exist_ok=True)
    total_dur = float(storyboard.get("total_duration") or 30.0)
    scenes = storyboard.get("scenes") or []

    # نسخ gsap.min.js المحلي
    gsap_src = hfs.find_gsap_js()
    if gsap_src and Path(gsap_src).exists():
        shutil.copy2(gsap_src, project_dir / "gsap.min.js")

    audio_tags: List[str] = []
    if has_narration and narr_filename:
        audio_tags.append(
            f'<audio id="narrAudio" src="./{_html.escape(narr_filename)}" data-start="0" data-duration="{total_dur:.2f}" preload="auto"></audio>'
        )
    if has_sfx:
        audio_tags.append(
            f'<audio id="sfxAudio" src="./sfx.wav" data-start="0" data-duration="{total_dur:.2f}" preload="auto"></audio>'
        )

    title_esc = _html.escape(str(brief.get("project_title") or "موشن جرافيك احترافي"))
    resolved_style = _html.escape(str(brief.get("motion_style") or "flat_kinetic_mix"))
    resolved_asset_mode = _html.escape(str(brief.get("asset_mode") or "vector_svg"))
    gsap_tag = '<script src="./gsap.min.js"></script>' if (project_dir / "gsap.min.js").exists() else ""

    # إزالة أي قواعد عامة على html/body من CSS النموذج حتى لا تكسر مشغل preview.html
    sanitized_css = re.sub(
        r"(?i)(?:^|\})\s*(?:html\s*,\s*body|html|body)\s*\{[^}]*\}",
        lambda m: "}" if m.group(0).startswith("}") else "",
        parts.get("style_css") or "",
    )

    base_css = f"""
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  #root {{ position: relative; width: {width}px; height: {height}px; overflow: hidden; direction: rtl; }}
  {sanitized_css}
"""

    timeline_js = parts.get("timeline_js") or ""
    composition_body = f"""
<div id="root" class="ms-director ms-style-{resolved_style}" data-composition-id="root" data-engine="ai_director" data-motion-style="{resolved_style}" data-asset-mode="{resolved_asset_mode}" data-width="{width}" data-height="{height}" data-fps="30" data-start="0" data-duration="{total_dur:.2f}">
  {"".join(audio_tags)}
  {parts.get("root_inner_html") or ""}
</div>
<script>
try {{
{timeline_js}
}} catch (e) {{
  window.__directorRuntimeError = String(e && (e.stack || e.message) || e);
  console.error("Director timeline error:", e);
}}
window.__timelines = window.__timelines || {{}};
if (!window.__timelines["root"] && typeof tl !== "undefined") {{
  window.__timelines["root"] = tl;
}}
</script>"""

    brief_fonts = (brief.get("fonts") or {}).values() if isinstance(brief.get("fonts"), dict) else []
    inline_fonts = mss.stage_project_local_fonts(
        project_dir,
        html_hint=base_css + "\n" + composition_body,
        extra_families=brief_fonts,
    )
    index_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title_esc}</title>
{f'<style data-almoghni-local-fonts="1">{inline_fonts}</style>' if inline_fonts else ""}
{gsap_tag}
<style>
  html, body {{ width: {width}px; height: {height}px; margin: 0; padding: 0; overflow: hidden; background: #0b0b0f; }}
{base_css}
</style>
</head>
<body>
{composition_body}
</body>
</html>"""

    scene_starts_json = json.dumps(
        [{"t": float(sc.get("start_sec") or 0.0), "h": str(sc.get("headline") or "")} for sc in scenes],
        ensure_ascii=False,
    )
    preview_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title_esc}</title>
<link href="/static/css/local_fonts.css" rel="stylesheet" />
{gsap_tag}
<style>
{base_css}
  html, body {{
    width: 100%; height: 100%; margin: 0; padding: 6px;
    background: #0c0c0e; display: flex; flex-direction: column; gap: 6px; overflow: hidden;
  }}
  #stageWrap {{
    position: relative; flex: 1 1 auto; min-height: 0; width: 100%;
    display: flex; align-items: center; justify-content: center;
    overflow: hidden; border-radius: 8px; background: #141418;
  }}
  #root {{ transform-origin: center center; box-shadow: 0 20px 56px rgba(0,0,0,0.55); flex-shrink: 0; }}
  #playerBar {{
    flex: 0 0 auto; width: 100%; z-index: 99;
    display: flex; flex-direction: row; flex-wrap: nowrap; align-items: center; gap: 6px;
    background: rgba(18, 18, 22, 0.96); border: 1px solid rgba(255,255,255,0.14);
    border-radius: 8px; padding: 6px 10px; overflow-x: auto; scrollbar-width: none;
  }}
  #playerBar::-webkit-scrollbar {{ display: none; }}
  .pb-group {{ display: inline-flex; align-items: center; gap: 5px; flex: 0 0 auto; }}
  #playerBar button {{
    flex: 0 0 auto; white-space: nowrap;
    border: 1px solid rgba(255,255,255,0.16); background: rgba(255,255,255,0.08);
    color: #f8fafc; border-radius: 6px; padding: 5px 12px; font-size: 12.5px; font-weight: 700;
    cursor: pointer; font-family: "Cairo", sans-serif;
  }}
  #playerBar button:hover {{ background: rgba(255,255,255,0.18); }}
  #playerBar button.on {{ background: #f59e0b; color: #09090b; border-color: #f59e0b; }}
  #pScrub {{ flex: 1 1 auto; min-width: 90px; accent-color: #f59e0b; cursor: pointer; height: 5px; }}
  #pTime {{ flex: 0 0 auto; white-space: nowrap; font-size: 12px; color: #cbd5e1; min-width: 72px; text-align: center; font-variant-numeric: tabular-nums; font-family: "Cairo", sans-serif; }}
</style>
</head>
<body>
<div id="stageWrap">
{composition_body}
</div>
<div id="playerBar">
  <button id="pPlay" type="button">⏸ إيقاف</button>
  <button id="pReplay" type="button">↺ إعادة</button>
  <input id="pScrub" type="range" min="0" max="{total_dur:.2f}" step="0.02" value="0" />
  <span id="pTime">0:00 / {int(total_dur)//60}:{int(total_dur)%60:02d}</span>
  <div class="pb-group" id="pJumps"></div>
  <button id="pSfx" type="button" class="on">🔔 مؤثرات</button>
</div>
<script>
const W = {width}, H = {height}, TOTAL = {total_dur:.2f}, JUMPS = {scene_starts_json};
const rootEl = document.getElementById("root");
const stageWrapEl = document.getElementById("stageWrap");
const narrEl = document.getElementById("narrAudio");
const sfxEl = document.getElementById("sfxAudio");
const pPlay = document.getElementById("pPlay");
const pReplay = document.getElementById("pReplay");
const pSfx = document.getElementById("pSfx");
const pScrub = document.getElementById("pScrub");
const pTime = document.getElementById("pTime");
const pJumps = document.getElementById("pJumps");
const masterTl = (window.__timelines && window.__timelines["root"]) || (typeof gsap !== "undefined" ? gsap.timeline({{ paused: true }}) : {{ time: () => {{}} }});

function fit() {{
  const cw = Math.max(100, (stageWrapEl ? stageWrapEl.clientWidth : window.innerWidth) - 4);
  const ch = Math.max(80, (stageWrapEl ? stageWrapEl.clientHeight : window.innerHeight - 54) - 4);
  const s = Math.min(cw / W, ch / H);
  rootEl.style.transform = `scale(${{s}})`;
}}
window.addEventListener("resize", fit); fit(); setTimeout(fit, 60);

let sfxOn = true;
if (sfxEl) sfxEl.volume = narrEl ? 0.68 : 0.94;
function fmt(s) {{ s = Math.max(0, Math.floor(s)); return `${{Math.floor(s/60)}}:${{(s%60)<10?'0':''}}${{s%60}}`; }}
JUMPS.forEach((j, i) => {{
  const b = document.createElement("button");
  b.type = "button"; b.textContent = String(i + 1); b.title = j.h;
  b.onclick = () => seek(j.t + 0.02);
  pJumps.appendChild(b);
}});
let playing = true, curT = 0, lastTs = null;
const bgVideos = Array.from(rootEl ? rootEl.querySelectorAll("video") : []);
bgVideos.forEach((v) => {{ v.muted = true; v.playsInline = true; v.loop = true; }});
function syncBgVideos(playNow, forceSeek) {{
  bgVideos.forEach((v) => {{
    const vStart = parseFloat(v.getAttribute("data-start") || "0") || 0;
    const vDur = parseFloat(v.getAttribute("data-duration") || String(TOTAL)) || TOTAL;
    const inWin = (curT >= vStart - 0.15) && (curT <= vStart + vDur + 0.15);
    if (inWin) {{
      const localT = Math.max(0, curT - vStart);
      const vd = (v.duration && isFinite(v.duration) && v.duration > 0.2) ? v.duration : 0;
      const targetT = vd ? (localT % vd) : localT;
      if (forceSeek || Math.abs((v.currentTime || 0) - targetT) > 0.45) {{
        try {{ v.currentTime = targetT; }} catch (e) {{}}
      }}
      if (playNow) {{ if (v.paused) v.play().catch(() => {{}}); }}
      else {{ if (!v.paused) v.pause(); }}
    }} else {{
      if (!v.paused) v.pause();
    }}
  }});
}}
function syncMedia(playNow, forceSeek) {{
  if (narrEl) {{
    try {{ narrEl.currentTime = Math.min(curT, narrEl.duration || curT); }} catch (e) {{}}
    if (playNow) narrEl.play().catch(() => {{}}); else narrEl.pause();
  }}
  if (sfxEl) {{
    sfxEl.muted = !sfxOn;
    try {{ sfxEl.currentTime = Math.min(curT, sfxEl.duration || curT); }} catch (e) {{}}
    if (playNow && sfxOn) sfxEl.play().catch(() => {{}}); else sfxEl.pause();
  }}
  syncBgVideos(playNow, !!forceSeek);
}}
function seek(t) {{
  curT = Math.max(0, Math.min(TOTAL, t));
  if (masterTl && typeof masterTl.time === "function") masterTl.time(curT);
  syncMedia(playing, true);
  pScrub.value = String(curT);
  pTime.textContent = `${{fmt(curT)}} / ${{fmt(TOTAL)}}`;
}}
pPlay.onclick = () => {{
  playing = !playing;
  if (playing && curT >= TOTAL - 0.05) curT = 0;
  pPlay.textContent = playing ? "⏸ إيقاف" : "▶ تشغيل";
  syncMedia(playing, true);
}};
pReplay.onclick = () => {{ playing = true; pPlay.textContent = "⏸ إيقاف"; seek(0); }};
pSfx.onclick = () => {{
  sfxOn = !sfxOn; pSfx.classList.toggle("on", sfxOn);
  if (sfxEl) {{ sfxEl.muted = !sfxOn; if (playing && sfxOn) sfxEl.play().catch(() => {{}}); else sfxEl.pause(); }}
}};
pScrub.oninput = () => seek(parseFloat(pScrub.value || "0"));
function tick(ts) {{
  if (playing) {{
    if (narrEl && !narrEl.paused && !narrEl.ended && narrEl.currentTime > 0) curT = narrEl.currentTime;
    else if (lastTs !== null) curT += (ts - lastTs) / 1000;
    lastTs = ts;
    if (curT >= TOTAL) {{ curT = TOTAL; playing = false; pPlay.textContent = "▶ إعادة"; syncMedia(false, false); }}
    if (masterTl && typeof masterTl.time === "function") masterTl.time(curT);
    syncBgVideos(playing, false);
    if (document.activeElement !== pScrub) pScrub.value = String(curT);
    pTime.textContent = `${{fmt(curT)}} / ${{fmt(TOTAL)}}`;
  }} else {{ lastTs = null; }}
  requestAnimationFrame(tick);
}}
if (masterTl && typeof masterTl.time === "function") masterTl.time(0);
syncMedia(true, true);
requestAnimationFrame(tick);
</script>
</body>
</html>"""

    (project_dir / "index.html").write_text(index_html, encoding="utf-8")
    (project_dir / "preview.html").write_text(preview_html, encoding="utf-8")
    return {
        "project_dir": str(project_dir),
        "index_html": str(project_dir / "index.html"),
        "preview_html": str(project_dir / "preview.html"),
        "width": width,
        "height": height,
        "duration": total_dur,
    }


def audit_director_project(
    *,
    parts: Dict[str, str],
    project_dir: Path,
    storyboard: Dict[str, Any],
    width: int,
    height: int,
    run_browser_check: bool = True,
) -> Dict[str, Any]:
    """
    المراجعة الآلية الشاملة للنسخة الكاملة (ثابتة + تشغيل حي في Chromium إن توفّر):
    تفحص العربية والخطوط ومسارات الخامات وتزامن التايملاين وخلوّه من الأخطاء ومن القالب القديم.
    """
    issues: List[Dict[str, str]] = []
    root_html = parts.get("root_inner_html") or ""
    timeline_js = parts.get("timeline_js") or ""
    style_css = parts.get("style_css") or ""

    # 1) فحص وجود البنية الأساسية
    if len(root_html) < 200:
        issues.append({"severity": "critical", "code": "empty_dom", "message": "محتوى المشاهد داخل #root قصير جدًا أو فارغ."})
    if len(timeline_js) < 80 or "gsap" not in timeline_js.lower():
        issues.append({"severity": "critical", "code": "missing_gsap", "message": "كود حركة GSAP غير موجود أو ناقص."})
    if "__timelines" not in timeline_js:
        issues.append({"severity": "critical", "code": "missing_timeline_reg", "message": "لم يُسجّل التايملاين على window.__timelines['root']."})

    # 2) فحص غياب القالب القديم
    for legacy_cls in ("hud-top", "sub-bar", "pillar-st-card"):
        if legacy_cls in root_html or legacy_cls in style_css:
            issues.append({"severity": "high", "code": "legacy_chrome", "message": f"وُجد عنصر من القالب القديم ({legacy_cls}) ويجب إزالته."})

    # 3) فحص وجود جميع عناوين المشاهد العربية
    scenes = storyboard.get("scenes") or []
    missing_scenes: List[str] = []
    for sc in scenes:
        hl = str(sc.get("headline") or "").strip()
        if hl and hl[:14] not in root_html:
            missing_scenes.append(sc.get("scene_id") or hl)
    if missing_scenes:
        issues.append({
            "severity": "high",
            "code": "missing_scenes",
            "message": f"المشاهد التالية ناقصة أو محذوفة من HTML: {', '.join(missing_scenes)}",
        })

    # 4) فحص جميع مسارات الصور والخامات المشار إليها
    referenced_paths = set(re.findall(r'(?:src|href)=["\'](\./assets/[^"\']+|assets/[^"\']+)["\']', root_html))
    referenced_paths.update(re.findall(r'url\(["\']?(\./assets/[^"\')]+|assets/[^"\')]+)["\']?\)', style_css + " " + root_html))
    for rp in sorted(referenced_paths):
        rel = rp[2:] if rp.startswith("./") else rp
        if not (project_dir / rel).is_file():
            issues.append({
                "severity": "critical",
                "code": "missing_asset",
                "message": f"مسار خامة غير موجود على القرص: {rp}",
            })

    # فحص عدم وجود صور أو فيديوهات خارجية http(s)
    ext_imgs = re.findall(r'<(?:img|video|source)[^>]+src=["\'](https?://[^"\']+)["\']', root_html, flags=re.IGNORECASE)
    if ext_imgs:
        issues.append({
            "severity": "high",
            "code": "external_img_url",
            "message": f"وُجدت روابط وسائط خارجية ممنوعة: {', '.join(ext_imgs[:3])}",
        })

    # إذا وُجدت ملفات فيديو خلفية في assets/ للنمط cinematic_video_bg نتحقق من تضمين <video> فعليًا
    existing_bg_vids = list((project_dir / "assets").glob("*_bg.mp4")) if (project_dir / "assets").is_dir() else []
    if existing_bg_vids and "<video" not in root_html.lower():
        issues.append({
            "severity": "high",
            "code": "missing_video_bg_tags",
            "message": "توجد فيديوهات خلفية مولّدة في ./assets/ ولكن الكود لم يُدرج وسوم <video> لتشغيلها تحت الشرح.",
        })

    # 5) فحص حي سريع في Chromium عبر Playwright (إن توفّر دون تعطيل)
    browser_checked = False
    browser_meta: Dict[str, Any] = {}
    if run_browser_check and not any(x["severity"] == "critical" for x in issues):
        try:
            browser_checked, browser_issues, browser_meta = _run_live_chromium_audit(
                project_dir, scenes, width, height
            )
            issues.extend(browser_issues)
        except Exception as exc:
            browser_meta["skipped_reason"] = str(exc)[:180]

    critical_count = sum(1 for x in issues if x["severity"] == "critical")
    high_count = sum(1 for x in issues if x["severity"] == "high")
    passed = (critical_count == 0 and high_count == 0)
    return {
        "passed": passed,
        "critical_count": critical_count,
        "high_count": high_count,
        "issues": issues,
        "browser_checked": browser_checked,
        "browser_meta": browser_meta,
    }


def _run_live_chromium_audit(
    project_dir: Path,
    scenes: List[Dict[str, Any]],
    width: int,
    height: int,
) -> Tuple[bool, List[Dict[str, str]], Dict[str, Any]]:
    """فحص حي سريع للـ DOM والتايملاين والأخطاء البرمجية وصلاحية الصور عبر Chromium."""
    from playwright.sync_api import sync_playwright

    class _QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(project_dir), **kwargs)

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), _QuietHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    issues: List[Dict[str, str]] = []
    meta: Dict[str, Any] = {}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": width, "height": height})
                page_errors: List[str] = []
                page.on("pageerror", lambda err: page_errors.append(str(err)))
                page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="networkidle", timeout=15000)

                rt_err = page.evaluate("() => window.__directorRuntimeError || ''")
                if rt_err:
                    issues.append({"severity": "critical", "code": "js_runtime_error", "message": f"خطأ JS داخل التايملاين: {rt_err[:240]}"})
                if page_errors:
                    issues.append({"severity": "critical", "code": "page_error", "message": f"خطأ صفحة JS: {page_errors[0][:240]}"})

                tl_dur = page.evaluate(
                    "() => (window.__timelines && window.__timelines.root && typeof window.__timelines.root.duration === 'function') ? window.__timelines.root.duration() : 0"
                )
                meta["timeline_duration"] = round(float(tl_dur or 0), 2)
                if float(tl_dur or 0) <= 1.0:
                    issues.append({"severity": "critical", "code": "zero_timeline_duration", "message": "مدة التايملاين المسجلة صفر أو غير صالحة."})

                # فحص منتصف كل مشهد للتأكد من الظهور الفعلي وعدم وجود صور مكسورة
                blank_scenes: List[str] = []
                broken_imgs: List[str] = []
                for sc in scenes:
                    mid_t = float(sc.get("start_sec") or 0.0) + float(sc.get("duration") or 5.0) * 0.55
                    snap = page.evaluate(
                        """(t) => {
                          if (window.__timelines && window.__timelines.root) window.__timelines.root.time(t);
                          const root = document.getElementById('root');
                          if (!root) return { visibleTextLen: 0, brokenImgs: [] };
                          const imgs = Array.from(root.querySelectorAll('img'));
                          const broken = imgs.filter(im => !im.complete || im.naturalWidth === 0).map(im => im.getAttribute('src') || '');
                          let visLen = 0;
                          const sections = Array.from(root.children).filter(el => el.tagName !== 'AUDIO');
                          for (const el of sections) {
                            const cs = getComputedStyle(el);
                            if (parseFloat(cs.opacity || '1') > 0.15 && cs.display !== 'none' && cs.visibility !== 'hidden') {
                              visLen += (el.innerText || '').trim().length;
                            }
                          }
                          return { visibleTextLen: visLen, brokenImgs: broken };
                        }""",
                        mid_t,
                    )
                    if snap.get("brokenImgs"):
                        broken_imgs.extend(snap["brokenImgs"])
                    if int(snap.get("visibleTextLen") or 0) < 3:
                        blank_scenes.append(f"{sc.get('scene_id')}@{mid_t:.1f}s")
                if broken_imgs:
                    issues.append({"severity": "critical", "code": "broken_image", "message": f"صور لم تُحمّل في المتصفح: {', '.join(sorted(set(broken_imgs)))}"})
                if blank_scenes:
                    issues.append({"severity": "high", "code": "blank_scene_at_midpoint", "message": f"مشاهد بدت فارغة أو شفافة في منتصف وقتها: {', '.join(blank_scenes)}"})
                meta["blank_scenes"] = blank_scenes
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
    return True, issues, meta


def build_autofix_prompt(
    current_raw_html: str,
    audit_report: Dict[str, Any],
    brief: Dict[str, Any],
    storyboard: Dict[str, Any],
    assets_manifest: Dict[str, Any],
    width: int,
    height: int,
) -> str:
    issues_md = "\n".join(
        f"- [{x['severity'].upper()}] ({x['code']}): {x['message']}"
        for x in (audit_report.get("issues") or [])
    )
    allowed_assets = [t["path"] for t in (assets_manifest.get("textures") or [])] + [
        im["path"] for im in (assets_manifest.get("scene_images") or [])
    ]
    return (
        "You are performing the Automated Final QA Fix Pass (Step 5: مراجعة النسخة الكاملة وتعديلها) on a complete Arabic GSAP motion graphics HTML file.\n\n"
        f"Canvas: `{width}×{height}`, Total Duration: `{storyboard.get('total_duration')}s`, Style: `{brief.get('motion_style_ar')}`.\n"
        f"Valid local asset paths ONLY: {', '.join(allowed_assets) if allowed_assets else 'NONE (use inline SVG only)'}.\n\n"
        f"## Exact Issues Found by Automated Audit (FIX ALL OF THEM):\n{issues_md}\n\n"
        "Return the COMPLETE fixed HTML inside a single ```html ... ``` code block, keeping all scenes intact and ensuring `window.__timelines['root'] = tl;` runs cleanly with zero errors.\n\n"
        f"## Current HTML to Fix:\n```html\n{current_raw_html[:38000]}\n```"
    )


def encode_reference_images_for_openrouter(ref_entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """تحويل صور المرجع البصري المرفوعة إلى كتل image_url لتوجيه النموذج بصريًا."""
    blocks: List[Dict[str, Any]] = []
    for r in (ref_entries or [])[:2]:
        ap = Path(str(r.get("abs_path") or ""))
        if not ap.is_file():
            continue
        try:
            raw = ap.read_bytes()
            if len(raw) > 3 * 1024 * 1024:
                continue
            ext = ap.suffix.lower().lstrip(".")
            mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
            b64 = base64.b64encode(raw).decode("ascii")
            blocks.append({
                "type": "image_url",
                "image_url": {"url": f"data:{mime};base64,{b64}"},
            })
        except Exception:
            continue
    return blocks
