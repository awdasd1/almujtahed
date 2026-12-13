#!/usr/bin/env python3
"""
استوديو أنماط الموشن جرافيك المستقل (v1.16.21) — 10 محركات إخراج مستقلة تمامًا عن النظام القديم:
كل نمط يبني مسرحه وهيكله HTML وطبقاته وحركته GSAP ومؤثراته الصوتية من الصفر دون قوالب بطاقات جامدة أو أشرطة HUD قديمة.

الأنماط العشرة:
  1. collage_cutout       — الكولاج والقصاصات (ورق كرافت مطوي، صور بولارويد بشريط لاصق، قصاصة جريدة ممزقة، طابع بريد، دائرة قلم أحمر تُرسم حيًا، وخط رقعة يدوي)
  2. whiteboard           — السبورة البيضاء (رسم حي بالقلم clip-path/stroke-dashoffset، تظليل فسفوري، أسهم مرسومة باليد)
  3. kinetic_typography   — التايبوجرافي الحركي (شاشة كاملة للكلمات الضخمة المتزامنة وتبديل ألوان البوستر دون بطاقات)
  4. flat_2d              — فلات ديزاين 2D (أشكال هندسية مسطّحة جريئة بلا تدرجات وحركة فيكتور مرنة)
  5. flat_kinetic_mix     — مزيج فلات + حركي (تقسيم شاشة عصري بين الكتلة الحركية والفيكتور المسطح)
  6. minimal              — المينيمال الهادئ (فراغ بصري واسع 70% وخطوط شعرية رفيعة وحركة ناعمة)
  7. animated_infographics— الإنفوجرافيك المتحرك (رسوم بيانية وأشرطة وحلقات نسب مئوية وعدادات أرقام متحركة)
  8. character_based      — أنيميشن الشخصيات (شخصية مقصوصة PNG أو مرسومة SVG في مقدمة المشهد مع فقاعة حوار ومشهد قصصي)
  9. motion_3d            — موشن ثلاثي الأبعاد (مسرح إضاءة حجمية ومنظور 3D حقيقي rotateX/Y/Z وألواح زجاجية وصور 3D)
 10. ui_saas              — واجهات وتطبيقات (نوافذ تطبيقات macOS/SaaS + مؤشر فأرة حقيقي يتحرك وينقر على الأزرار + إشعارات منبثقة)
"""

from __future__ import annotations

import base64
import html as _html
import json
import math
import os
import random
import re
import shutil
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import hyperframes_studio as hfs
import motion_graphics_engine as mge
import motion_sfx_assets as msa


def _esc(val: Any) -> str:
    return _html.escape(str(val or ""), quote=True)


# =============================================================================
# 1) موجه الإخراج الذكي المستقل لكل نمط (خارج قيود القالب القديم بالكامل)
# =============================================================================
def build_planner_prompt(motion_style: str, aspect: str = "16:9", asset_mode: str = "auto") -> str:
    st = msa.resolve_motion_style(motion_style)
    sid = st["id"]
    is_v = str(aspect or "16:9").strip() == "9:16"
    aspect_note = "طولي عمودي 9:16 (ريلز/شورتس)" if is_v else "عرضي أفقي 16:9 (يوتيوب/شاشة عريضة)"

    style_rules = {
        "collage_cutout": (
            "أنت مخرج أفلام كولاج وقصاصات وثائقية (Collage & Cutout Documentary). "
            "كل مشهد يُبنى على طاولة ورق كرافت: صورة فوتوغرافية تاريخية/تعبيرية مثبتة بشريط لاصق + قصاصة جريدة ورقية ممزقة الحواف بعنوان صحفي وتاريخ أو وسم + طابع بريد + دائرة حبر أحمر تُرسم حول العبارة المفتاحية + تعليق يدوي قصير بجانبها. "
            "اجعل `kicker` يشبه ترويسة جريدة أو وثيقة (مثل: «الجريدة العلمية» أو «وثيقة أرشيفية» أو «القاعدة الذهبية»)، "
            "و`highlight_phrase` جملة قصيرة محورية جدًا (2 إلى 5 كلمات) ستُحاط بدائرة قلم أحمر حيّة، "
            "و`annotation` ملاحظة يدوية خاطفة (2 إلى 3 كلمات مثل: «نقطة فاصلة!» أو «انتبه للدليل!»)، "
            "و`caption` تعليقًا قصيرًا تحت الصورة (3 إلى 5 كلمات)، "
            "و`image_prompt` وصفًا بالإنجليزية لصورة فوتوغرافية قديمة/وثائقية سينمائية بدرجات سيبيا أو أرشيفية بلا أي نص."
        ),
        "whiteboard": (
            "أنت مخرج شروحات سبورة بيضاء (Whiteboard Sketch Explainer). "
            "اجعل كل مشهد فكرة واضحة تُرسم بالقلم الأسود على سبورة بيضاء مع عبارة محورية تُظلّل بالهايلايتر الأصفر وملاحظة جانبية قصيرة وخطوات أو نقاط شديدة الإيجاز."
        ),
        "kinetic_typography": (
            "أنت مخرج تايبوجرافي حركي (Kinetic Typography). "
            "النص نفسه هو الصورة؛ اجعل `headline` قصيرًا جدًا وصادمًا (2 إلى 4 كلمات كحد أقصى)، "
            "و`highlight_phrase` كلمة أو كلمتين مفصليتين، و`bullets` عبارات خاطفة (2 إلى 4 كلمات لكل عبارة) ليُعرض كل سطر بملء الشاشة بإيقاع سريع."
        ),
        "ui_saas": (
            "أنت مخرج فيديو تعريفي بتقنية واجهات التطبيقات (UI / SaaS Product Showcase). "
            "صُغ كل مشهد وكأنه شاشة تطبيق تفاعلي: عنوان نافذة، زر إجرائي قصير في `annotation` سيضغطه مؤشر الفأرة الحي، وإشعار/نتيجة في `highlight_phrase`، وقيم رقمية في `stat_value` و`stat_label`."
        ),
        "animated_infographics": (
            "أنت مخرج إنفوجرافيك بيانات متحرك (Animated Data Story). "
            "أعطِ لكل مشهد رقمًا أو نسبة أو تاريخًا مميزًا في `stat_value` (مثل: 3 شروط، 100%، 85%، ٢٥٦ هـ) ووصفه في `stat_label` مع نقاط مقارنة واضحة في `bullets`."
        ),
        "character_based": (
            "أنت مخرج قصة تعليمية بالشخصيات (Character-Based Animation). "
            "اجعل `headline` جملة حوارية أو محطة قصصية، و`highlight_phrase` العبرة المركزية، و`image_prompt` وصفًا بالإنجليزية لشخصية تعليمية محتشمة مرسومة بأسلوب 2D Editorial معزولة تمامًا على خلفية بيضاء صافية بلا أي نص."
        ),
        "motion_3d": (
            "أنت مخرج موشن ثلاثي الأبعاد سينمائي (3D Motion Graphics). "
            "اجعل العناوين فخمة مركّزة و`image_prompt` وصفًا بالإنجليزية لمجسم 3D احترافي مضاء سينمائيًا بأسلوب Blender/Octane Render بلا أي نص."
        ),
        "minimal": (
            "أنت مخرج مينيمال فني رفيع (Swiss / Apple Minimal Motion). "
            "فكرة واحدة صافية في كل مشهد، كلمات قليلة جدًا متزنة بلا حشو."
        ),
        "flat_2d": (
            "أنت مخرج فلات ديزاين ثنائي الأبعاد (Flat 2D Vector Motion). "
            "مشاهد مرحة واضحة بأفكار متسلسلة وجمل قصيرة حيوية وأيقونات معبّرة."
        ),
        "flat_kinetic_mix": (
            "أنت مخرج موشن عصري يجمع بين الفلات 2D والتايبوجرافي الحركي (أسلوب ورشة الموشن الاحترافي). "
            "عناوين جريئة مختصرة جدًا + نقاط بصرية واضحة وإيقاع بصري سريع ومشوّق."
        ),
        "cinematic_video_bg": (
            "أنت مخرج وثائقي سينمائي بخلفية فيديوهات حية متحركة مولّدة بالذكاء الاصطناعي تحت الشرح العربي. "
            "اجعل `video_bg_prompt` في كل مشهد وصفًا إنجليزيًا سينمائيًا عميقًا ومطابقًا تمامًا لسياق الكلام في ذلك المشهد "
            "(فمثلًا إذا كان الكلام عن السحر فصف أدخنة داكنة متصاعدة وحبالًا معقدة وصحراء قاحلة وأماكن مظلمة موحشة، وإذا كان عن التاريخ فصف عمارة قديمة وضوء فوانيس، إلخ). "
            "توجيه حتمي لازم في جميع الفيديوهات دون أي استثناء: أي كائن حي (إنسان أو حيوان أو طائر أو مخلوق) يُذكر في `video_bg_prompt` يجب أن يُصوَّر من الخلف فقط (rear back-view from behind only) ولا يُصوَّر من الأمام أو يظهر وجهه أبدًا. "
            "واجعل نصوص الشاشة (`headline`، `highlight_phrase`، `bullets`) وجيزة وفخمة جدًا حتى يظل الفيديو المتحرك واضحًا وبارزًا في الخلفية."
        ),
    }

    vbg_field = (
        '      "video_bg_prompt": "Vivid English cinematic video background prompt matching the exact scene context; ANY living being MUST be filmed strictly from behind (rear back-view only, NEVER front view or face); NO text",\n'
        if sid == "cinematic_video_bg" or msa.resolve_asset_mode(asset_mode, sid) == "ai_video_bg"
        else ""
    )

    return f"""{style_rules.get(sid, style_rules["flat_kinetic_mix"])}

المهمة: حوّل النص العلمي/المعرفي المُعطى إلى سيناريو موشن جرافيك سينمائي عربي مترابط من 5 إلى 6 مشاهد متتابعة لمقاس {aspect_note}.
أخرج **كائن JSON فقط** بدون أي نص خارجه أو علامات markdown، بهذه البنية الدقيقة:
{{
  "title": "عنوان رئيسي جذاب (3 إلى 6 كلمات)",
  "discipline": "المجال العلمي (كلمتان)",
  "scenes": [
    {{
      "kicker": "وسم موضوعي حي من صلب المحتوى (2-4 كلمات، مثل: حقيقة المسألة / الدليل الشرعي — يُمنع تمامًا كتابة «الفصل» أو «المشهد» أو «المحور» أو «الجزء»!)",
      "headline": "عنوان موضوعي بارز (3 إلى 6 كلمات فقط — يُمنع الإطالة ويُمنع كتابة المشهد/الفصل)",
      "highlight_phrase": "العبارة المفتاحية التي ستُحاط بدائرة أو تُظلَّل أو يُوضع تحتها خط (2 إلى 6 كلمات)",
      "annotation": "ملاحظة هامشية خاطفة أو نص زر/ختم (2 إلى 3 كلمات، مثل: نقطة مفصلية!)",
      "caption": "تعليق قصير للصورة أو الشكل البصري (3 إلى 6 كلمات)",
      "stat_value": "قيمة رقمية أو تاريخية أو ختم قصير (مثل: 90% أو القاعدة ١ أو ٢٥٦ هـ)",
      "stat_label": "تسمية القيمة (2-3 كلمات)",
      "bullets": ["نقطة موجزة أولى (حتى 8 كلمات)", "نقطة موجزة ثانية (حتى 8 كلمات)", "نقطة موجزة ثالثة (حتى 8 كلمات)"],
      "icon": "book|scale|compass|star|lightbulb|shield|clock|scroll|mosque|check",
{vbg_field}      "image_prompt": "Vivid English art prompt tailored to the scene and {st['name_en']} style, strictly NO text, NO letters, NO Arabic writing, NO watermarks",
      "narration": "التعليق الصوتي العربي الفصيح السلس لهذا المشهد (جملتان واضحتان من 18 إلى 32 كلمة تشرح المشهد بروح شيّقة)",
      "duration": 9.0
    }}
  ]
}}

قواعد ذهبية إلزامية:
1. لا تضع فقرات طويلة على الشاشة أبدًا؛ الشاشة للبصر والحركة، والشرح المفصّل يكون في حقل `narration`.
2. {msa.NO_META_SCENE_LABELS_PROMPT_RULE}
3. التزم بدقة المعلومات الواردة في النص دون اختلاق مصادر أو أحكام.
4. نوّع `image_prompt` و`stat_value` و`highlight_phrase` في كل مشهد حتى لا تتكرر المشاهد بصريًا.
5. يجب أن يكون عدد المشاهد بين 5 و6 مشاهد متكاملة (افتتاح ← تفصيل/أدلة/أمثلة ← خلاصة حافظة).
"""


def validate_styles_script(raw: Dict[str, Any], fallback_title: str = "موشن جرافيك", motion_style: str = "flat_kinetic_mix") -> Dict[str, Any]:
    title = msa.strip_meta_scene_labels(str(raw.get("title") or fallback_title or "موشن جرافيك"), fallback=fallback_title or "موشن جرافيك")[:90]
    discipline = msa.strip_meta_scene_labels(str(raw.get("discipline") or "عرض معرفي"), fallback="عرض معرفي")[:45]
    raw_scenes = raw.get("scenes") if isinstance(raw.get("scenes"), list) else []
    scenes: List[Dict[str, Any]] = []
    cursor = 0.0

    for i, sc in enumerate(raw_scenes[:8]):
        if not isinstance(sc, dict):
            continue
        headline = msa.strip_meta_scene_labels(str(sc.get("headline") or sc.get("heading") or ""), fallback=title)[:80] or title[:80]
        kicker = msa.strip_meta_scene_labels(str(sc.get("kicker") or sc.get("badge") or ""), fallback="")[:48]
        highlight = msa.strip_meta_scene_labels(str(sc.get("highlight_phrase") or sc.get("subtitle") or ""), fallback="")[:64]
        annotation = msa.strip_meta_scene_labels(str(sc.get("annotation") or sc.get("tag") or "نقطة مهمة!"), fallback="نقطة مهمة!")[:36]
        caption = msa.strip_meta_scene_labels(str(sc.get("caption") or headline), fallback=headline)[:64]
        stat_value = str(sc.get("stat_value") or "").strip()[:22]
        stat_label = msa.strip_meta_scene_labels(str(sc.get("stat_label") or kicker or discipline), fallback=discipline)[:32]
        narration = str(sc.get("narration") or f"{headline}. {highlight}.").strip()
        raw_bullets = sc.get("bullets")
        bullets: List[str] = []
        if isinstance(raw_bullets, list):
            for b in raw_bullets[:4]:
                if isinstance(b, dict):
                    bt = f"{b.get('title') or ''} {b.get('desc') or ''}".strip()
                else:
                    bt = str(b or "").strip()
                if bt:
                    bullets.append(bt[:95])
        if not bullets:
            bullets = [highlight, caption]
        img_p = str(sc.get("image_prompt") or sc.get("hero_image_prompt") or sc.get("visual_prompt") or "").strip()[:500]
        vbg_p = str(sc.get("video_bg_prompt") or (sc.get("video_bg") or {}).get("prompt_en") if isinstance(sc.get("video_bg"), dict) else sc.get("video_bg_prompt") or "").strip()[:600]
        if not vbg_p and msa.resolve_motion_style(motion_style)["id"] == "cinematic_video_bg":
            vbg_p = img_p or f"Atmospheric moody cinematic documentary background matching '{headline}', slow camera glide, deep film shadows"
        if vbg_p:
            vbg_p = msa.enforce_video_bg_prompt_rules(vbg_p)
        icon = str(sc.get("icon") or "star").strip().lower()
        try:
            dur = max(5.5, min(22.0, float(sc.get("duration") or 8.5)))
        except Exception:
            dur = 8.5
        start_sec = round(cursor, 2)
        cursor += dur
        scenes.append({
            "index": i,
            "kicker": kicker,
            "headline": headline,
            "heading": headline,  # توافق مع مسارات المعاينة والصوت
            "highlight_phrase": highlight,
            "annotation": annotation,
            "caption": caption,
            "stat_value": stat_value,
            "stat_label": stat_label,
            "bullets": bullets,
            "icon": icon,
            "image_prompt": img_p,
            "video_bg_prompt": vbg_p,
            "narration": narration,
            "duration": round(dur, 2),
            "start_sec": start_sec,
            "end_sec": round(cursor, 2),
        })

    if not scenes:
        scenes = [{
            "index": 0,
            "kicker": "الجريدة العلمية",
            "headline": title,
            "heading": title,
            "highlight_phrase": title,
            "annotation": "خلاصة مركزة!",
            "caption": title,
            "stat_value": "01",
            "stat_label": discipline,
            "bullets": [title],
            "icon": "book",
            "image_prompt": "Editorial archival illustration of Islamic heritage books and architecture, warm light, no text",
            "narration": title,
            "duration": 8.0,
            "start_sec": 0.0,
            "end_sec": 8.0,
        }]
        cursor = 8.0

    return {
        "title": title,
        "discipline": discipline,
        "motion_style": msa.resolve_motion_style(motion_style)["id"],
        "total_duration": round(cursor, 2),
        "scenes": scenes,
    }


# =============================================================================
# 2) استخراج مهام الصور والقصاصات حسب النمط ونوع الأصول
# =============================================================================
def collect_style_video_bg_jobs(
    script: Dict[str, Any],
    motion_style: str = "cinematic_video_bg",
    asset_mode: str = "auto",
    aspect: str = "16:9",
) -> List[Dict[str, Any]]:
    """تجميع مهام توليد مقاطع الفيديو الخلفية لكل مشهد في الوضع السريع مع فرض قاعدة التصوير من الخلف حتميًا."""
    st_info = msa.resolve_motion_style(motion_style)
    sid = st_info["id"]
    resolved_mode = msa.resolve_asset_mode(asset_mode, sid)
    if sid != "cinematic_video_bg" and resolved_mode != "ai_video_bg":
        return []
    jobs: List[Dict[str, Any]] = []
    for idx, sc in enumerate((script.get("scenes") or [])[:6]):
        raw_p = str(sc.get("video_bg_prompt") or sc.get("image_prompt") or f"Atmospheric cinematic documentary background for {sc.get('headline') or script.get('title')}").strip()
        enforced = msa.enforce_video_bg_prompt_rules(raw_p)
        jobs.append({
            "key": f"scene_video_{idx}",
            "scene_id": f"scene_{idx + 1}",
            "filename": f"assets/scene_{idx + 1}_bg.mp4",
            "aspect": "9:16" if str(aspect or "16:9").strip() == "9:16" else "16:9",
            "duration": min(8, max(5, int(round(float(sc.get("duration") or 6.0))))),
            "start_sec": float(sc.get("start_sec") or 0.0),
            "scene_duration": float(sc.get("duration") or 6.0),
            "prompt": enforced,
            "description": raw_p[:240],
        })
    return jobs


def collect_style_image_jobs(
    script: Dict[str, Any],
    motion_style: str = "collage_cutout",
    asset_mode: str = "auto",
    aspect: str = "16:9",
) -> List[Dict[str, Any]]:
    resolved_mode = msa.resolve_asset_mode(asset_mode, motion_style)
    if resolved_mode in ("vector_svg", "icons_cards", "ai_video_bg"):
        return []

    st_info = msa.resolve_motion_style(motion_style)
    sid = st_info["id"]
    style_art = st_info.get("image_style_prompt") or "Editorial illustration"
    is_v = str(aspect or "16:9").strip() == "9:16"
    photo_size = "1024x1024" if sid == "collage_cutout" else ("1024x1536" if is_v else "1536x1024")
    no_text = "Strictly NO text, NO letters, NO Arabic writing, NO numbers, NO watermarks, NO labels."
    cutout_suffix = (
        "Single isolated centered subject with generous white margin on a 100% pure uniform solid #FFFFFF white background, "
        "crisp clean silhouette edges, no background scenery, ready for alpha PNG cutout. " + no_text
    )

    jobs: List[Dict[str, Any]] = []
    scenes = script.get("scenes") or []

    for idx, sc in enumerate(scenes[:6]):
        base_prompt = str(sc.get("image_prompt") or f"Editorial symbolic visual representing {sc.get('headline') or script.get('title')}").strip()
        if sid == "collage_cutout":
            # أسلوب Vox ثلاثي الطبقات: مقدمة ملونة مقصوصة + طبقة وسطى أبيض وأسود نقطية (Halftone) بظل أحمر مُزاح + صور أرشيفية
            if resolved_mode == "ai_cutout":
                if idx in (0, 3):
                    # طبقة المقدمة (Foreground) ملونة مع حد ورقي وظل دافئ
                    jobs.append({
                        "key": f"scene_fg_{idx}",
                        "filename": f"scene_fg_{idx}.png",
                        "size": "1024x1024",
                        "cutout": True,
                        "sticker_border": True,
                        "halftone": False,
                        "accent_stroke_color": (217, 119, 6),
                        "accent_offset": (12, 10),
                        "prompt": f"Iconic foreground landmark, structure, or focal symbolic object for: {base_prompt}. Rich warm editorial collage photography. {cutout_suffix}",
                    })
                    # الطبقة الوسطى (Midground) بنمط الطباعة النقطية أبيض وأسود + ظل أحمر حاد مُزاح خلف القصاصة
                    jobs.append({
                        "key": f"scene_mid_{idx}",
                        "filename": f"scene_mid_{idx}.png",
                        "size": "1024x1024",
                        "cutout": True,
                        "sticker_border": True,
                        "halftone": True,
                        "accent_stroke_color": (204, 34, 34),
                        "accent_offset": (-14, 12),
                        "prompt": f"Secondary historical symbol, artifact, or editorial silhouette representing: {base_prompt}. High-contrast documentary photography for newspaper halftone cutout. {cutout_suffix}",
                    })
                elif idx in (1, 4):
                    jobs.append({
                        "key": f"scene_cutout_{idx}",
                        "filename": f"scene_cutout_{idx}.png",
                        "size": "1024x1024",
                        "cutout": True,
                        "sticker_border": True,
                        "halftone": True,
                        "accent_stroke_color": (204, 34, 34),
                        "accent_offset": (-14, 12),
                        "prompt": f"Iconic isolated editorial prop or symbolic artifact for: {base_prompt}. High-contrast vintage magazine cutout style. {cutout_suffix}",
                    })
                else:
                    jobs.append({
                        "key": f"scene_photo_{idx}",
                        "filename": f"scene_photo_{idx}.png",
                        "size": "1024x1024",
                        "cutout": False,
                        "sticker_border": False,
                        "prompt": f"{base_prompt}. Authentic vintage archival editorial sepia/warm film photograph with natural soft lighting, classic documentary feel. {no_text}",
                    })
                    if idx == 2:
                        jobs.append({
                            "key": f"scene_cutout_{idx}",
                            "filename": f"scene_cutout_{idx}.png",
                            "size": "1024x1024",
                            "cutout": True,
                            "sticker_border": True,
                            "halftone": True,
                            "accent_stroke_color": (204, 34, 34),
                            "accent_offset": (-14, 12),
                            "prompt": f"Iconic isolated symbolic prop or historical object for: {base_prompt}. Vintage editorial collage art. {cutout_suffix}",
                        })
            else:
                jobs.append({
                    "key": f"scene_photo_{idx}",
                    "filename": f"scene_photo_{idx}.png",
                    "size": "1024x1024",
                    "cutout": False,
                    "sticker_border": False,
                    "prompt": f"{base_prompt}. Authentic vintage archival editorial photograph, warm sepia tone, rich historical detail. {no_text}",
                })
        elif resolved_mode == "ai_cutout":
            jobs.append({
                "key": f"scene_cutout_{idx}",
                "filename": f"scene_cutout_{idx}.png",
                "size": "1024x1024",
                "cutout": True,
                "sticker_border": (sid == "collage_cutout"),
                "prompt": f"{base_prompt}. Art style: {style_art}. {cutout_suffix}",
            })
        else:  # ai_realistic
            jobs.append({
                "key": f"scene_photo_{idx}",
                "filename": f"scene_photo_{idx}.png",
                "size": photo_size,
                "cutout": False,
                "sticker_border": False,
                "prompt": f"{base_prompt}. Art style: {style_art}. High-craft cinematic visual. {no_text}",
            })

    return jobs[:8]


# =============================================================================
# 3) توليد خامة ورق الكرافت المطوي الواقعية (مثل الفيديو المرجعي تمامًا!)
# =============================================================================
def generate_kraft_paper_texture(out_path: Path, width: int = 1280, height: int = 720) -> bool:
    """توليد نسيج ورق كرافت طبيعي مطوي (ألياف عضوية + طيّة قطرية ناعمة + إضاءة دافئة) عبر Pillow."""
    try:
        from PIL import Image, ImageDraw, ImageFilter

        w = max(320, min(1440, int(width)))
        h = max(320, min(1440, int(height)))
        rng = random.Random(42)

        # بناء طبقة حبيبات ورقية طبيعية بسرعة عالية على دقة متوسطة ثم تكبير ناعم
        bw, bh = w // 2, h // 2
        base = Image.new("RGB", (bw, bh), (213, 189, 148))
        px = base.load()
        for y in range(bh):
            # إضاءة خفيفة غير منتظمة تشبه الورق الحقيقي
            fy = y / float(max(1, bh - 1))
            for x in range(bw):
                fx = x / float(max(1, bw - 1))
                # موجة طيّة قطرية واقعية مثل frame_01 في الفيديو المرجعي
                crease_y = 0.56 - 0.24 * fx + 0.015 * math.sin(fx * 9.0)
                dist = fy - crease_y
                crease_shade = 0.0
                if -0.055 < dist < 0.0:
                    crease_shade = -18.0 * (1.0 - abs(dist) / 0.055) ** 1.6
                elif 0.0 <= dist < 0.065:
                    crease_shade = +14.0 * (1.0 - dist / 0.065) ** 1.6
                # تدرج إضاءة طبيعي دافئ من اليمين السفلي لليسار العلوي
                warm = (fx - 0.5) * 18.0 + (fy - 0.5) * 14.0
                # إظلام حواف ناعم جدًا (vignette)
                vx = (fx - 0.5) * 2.0
                vy = (fy - 0.5) * 2.0
                vig = -16.0 * min(1.0, (vx * vx + vy * vy) * 0.45)
                grain = rng.randint(-7, 7)
                delta = crease_shade + warm + vig + grain
                r = max(0, min(255, int(214 + delta)))
                g = max(0, min(255, int(190 + delta * 0.94)))
                b = max(0, min(255, int(149 + delta * 0.85)))
                px[x, y] = (r, g, b)

        im = base.resize((w, h), Image.Resampling.BICUBIC)
        draw = ImageDraw.Draw(im)
        # ألياف ونقاط ورق كرافت طبيعية دقيقة وناعمة (مطابقة لورق الكرافت الأرشيفي)
        for _ in range(int(w * h * 0.0011)):
            sx = rng.randint(0, w - 1)
            sy = rng.randint(0, h - 1)
            if rng.random() < 0.72:
                col = (rng.randint(148, 174), rng.randint(125, 150), rng.randint(92, 118))
            else:
                col = (rng.randint(224, 240), rng.randint(208, 226), rng.randint(178, 198))
            rad = 1 if rng.random() < 0.88 else 2
            draw.ellipse((sx, sy, sx + rad, sy + rad), fill=col)
        # ألياف خطية شديدة الدقة
        for _ in range(180):
            x0 = rng.randint(0, w - 1)
            y0 = rng.randint(0, h - 1)
            ang = rng.uniform(0, math.pi * 2)
            ln = rng.randint(4, 16)
            x1 = int(x0 + math.cos(ang) * ln)
            y1 = int(y0 + math.sin(ang) * ln)
            draw.line((x0, y0, x1, y1), fill=(176, 150, 112), width=1)

        im = im.filter(ImageFilter.GaussianBlur(radius=0.35))
        im.save(str(out_path), format="JPEG", quality=88)
        return True
    except Exception:
        return False


# =============================================================================
# 4) أشكال SVG فنية احتياطية عندما لا تُولّد صور AI (لكي يظل المشهد غنيًا بصريًا!)
# =============================================================================
def _vintage_archival_svg(seed: int = 0) -> str:
    """رسم أرشيفي سيبيا كلاسيكي (قبة وأقواس ومخطوطات) يظهر داخل إطار البولارويد عند غياب صورة AI."""
    palettes = [
        ("#e8dcc4", "#8c7250", "#4b3822", "#c8b08a"),
        ("#e6dac0", "#7c6848", "#3d2e1b", "#bca37d"),
        ("#ece1cb", "#917756", "#463420", "#cfb892"),
    ]
    sky, mid, dark, sand = palettes[seed % len(palettes)]
    return f"""<svg viewBox="0 0 640 440" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="xMidYMid slice">
      <defs>
        <linearGradient id="sepSky{seed}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="{sky}"/>
          <stop offset="100%" stop-color="{sand}"/>
        </linearGradient>
      </defs>
      <rect width="640" height="440" fill="url(#sepSky{seed})"/>
      <circle cx="490" cy="105" r="46" fill="#fff8e8" opacity="0.58"/>
      <path d="M0 320 Q160 295 320 315 T640 300 L640 440 L0 440 Z" fill="{mid}" opacity="0.45"/>
      <g fill="{dark}" opacity="0.82">
        <rect x="65" y="170" width="165" height="175" rx="3"/>
        <path d="M148 112 Q212 135 218 172 L78 172 Q84 135 148 112 Z"/>
        <rect x="255" y="130" width="175" height="215" rx="3"/>
        <path d="M342 74 Q412 104 420 132 L264 132 Q272 104 342 74 Z"/>
        <rect x="460" y="190" width="120" height="155" rx="3"/>
        <rect x="488" y="88" width="22" height="106"/>
        <polygon points="499,56 485,90 513,90"/>
      </g>
      <g fill="{sky}" opacity="0.65">
        <path d="M100 345 L100 245 Q122 215 144 245 L144 345 Z"/>
        <path d="M162 345 L162 245 Q184 215 206 245 L206 345 Z"/>
        <path d="M292 345 L292 225 Q342 182 392 225 L392 345 Z"/>
        <rect x="288" y="160" width="26" height="34" rx="13"/>
        <rect x="330" y="160" width="26" height="34" rx="13"/>
        <rect x="372" y="160" width="26" height="34" rx="13"/>
      </g>
      <rect y="340" width="640" height="100" fill="{dark}" opacity="0.30"/>
      <line x1="0" y1="342" x2="640" y2="342" stroke="{dark}" stroke-width="2" opacity="0.4"/>
    </svg>"""


def _postage_stamp_svg(label_top: str, label_bottom: str, variant: int = 0) -> str:
    """طابع بريد مسنّن الحواف مع ختم بريد متموّج (مطابق لطابع الفيديو المرجعي)."""
    colors = [
        ("#1d6f5f", "#c9a55c", "#0f3d34"),
        ("#8b2f2f", "#d4b06a", "#4a1717"),
        ("#224f78", "#cfa85b", "#132d45"),
    ]
    c_top, c_bot, c_ink = colors[variant % len(colors)]
    return f"""<svg class="stamp-svg" viewBox="0 0 210 250" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <mask id="stampPerf{variant}">
          <rect width="210" height="250" fill="white"/>
          {"".join(f'<circle cx="{x}" cy="0" r="6.5" fill="black"/><circle cx="{x}" cy="250" r="6.5" fill="black"/>' for x in range(10, 205, 19))}
          {"".join(f'<circle cx="0" cy="{y}" r="6.5" fill="black"/><circle cx="210" cy="{y}" r="6.5" fill="black"/>' for y in range(14, 244, 19))}
        </mask>
      </defs>
      <g mask="url(#stampPerf{variant})">
        <rect width="210" height="250" fill="#faf5e8"/>
        <rect x="16" y="16" width="178" height="148" fill="{c_top}"/>
        <rect x="16" y="164" width="178" height="70" fill="{c_bot}"/>
        <circle cx="152" cy="54" r="14" fill="#f7dc88"/>
        <polygon points="44,164 98,92 152,164" fill="#edd392"/>
        <polygon points="108,164 148,112 186,164" fill="#d9b66b"/>
        <text x="105" y="48" text-anchor="middle" fill="#faf5e8" font-family="Cairo, sans-serif" font-size="22" font-weight="800">{_esc(label_top[:14])}</text>
        <text x="105" y="210" text-anchor="middle" fill="#231a10" font-family="Cairo, sans-serif" font-size="22" font-weight="900">{_esc(label_bottom[:14])}</text>
      </g>
      <g stroke="{c_ink}" stroke-width="2.6" fill="none" opacity="0.65">
        <circle cx="96" cy="116" r="42"/>
        <path d="M132 96 Q155 86 176 96 T210 96"/>
        <path d="M135 110 Q158 100 179 110 T210 110"/>
        <path d="M132 124 Q155 114 176 124 T210 124"/>
      </g>
    </svg>"""


def _red_marker_circle_svg(cid: str) -> str:
    """دائرة قلم حبر أحمر مرسومة باليد تُرسم حيًا عبر stroke-dashoffset حول العبارة المفتاحية."""
    return f"""<svg class="red-circle-svg" viewBox="0 0 380 110" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
      <path id="{cid}_rc" d="M352 46 C348 16, 260 10, 178 13 C82 16, 16 28, 16 58 C16 88, 92 98, 194 96 C296 94, 366 78, 364 46 C362 24, 310 16, 255 16"
            fill="none" stroke="#b91c1c" stroke-width="7.5" stroke-linecap="round" stroke-linejoin="round"
            stroke-dasharray="980" stroke-dashoffset="980"/>
    </svg>"""


def _character_illustrator_svg(seed: int = 0) -> str:
    """شخصية توضيحية مرسومة بأسلوب Editorial 2D تظهر عند غياب صورة شخصية AI."""
    robes = [("#0f766e", "#f59e0b"), ("#1d4ed8", "#fbbf24"), ("#9a3412", "#facc15")]
    c1, c2 = robes[seed % len(robes)]
    return f"""<svg viewBox="0 0 320 380" xmlns="http://www.w3.org/2000/svg">
      <ellipse cx="160" cy="356" rx="108" ry="18" fill="rgba(15,23,42,0.14)"/>
      <path d="M74 345 C74 240, 108 198, 160 198 C212 198, 246 240, 246 345 Z" fill="{c1}"/>
      <path d="M132 204 L160 256 L188 204 Z" fill="#fef3c7"/>
      <circle cx="160" cy="128" r="56" fill="#f1c79c"/>
      <path d="M104 112 C108 66, 212 66, 216 112 C196 96, 124 96, 104 112 Z" fill="#fafaf9" stroke="{c2}" stroke-width="5"/>
      <circle cx="140" cy="128" r="5.5" fill="#1e293b"/>
      <circle cx="180" cy="128" r="5.5" fill="#1e293b"/>
      <path d="M144 152 Q160 166 176 152" fill="none" stroke="#1e293b" stroke-width="4.5" stroke-linecap="round"/>
      <rect x="208" y="232" width="76" height="58" rx="10" fill="{c2}" stroke="#1e293b" stroke-width="4" transform="rotate(-10 246 261)"/>
      <line x1="224" y1="250" x2="268" y2="244" stroke="#1e293b" stroke-width="3.5" stroke-linecap="round"/>
      <line x1="226" y1="264" x2="262" y2="260" stroke="#1e293b" stroke-width="3.5" stroke-linecap="round"/>
    </svg>"""


def _vox_halftone_svg(seed: int = 0) -> str:
    """قصاصة طبقة وسطى بنمط الطباعة الصحفية النقطية أبيض وأسود مع ظل أحمر مُزاح (بديل SVG عند غياب صورة AI)."""
    pat_id = f"voxHtPat{seed}"
    variants = [
        # قوس وقبة ومئذنة تراثية بنمط نقطي
        f"""<g filter="drop-shadow(-12px 10px 0px #cc2222)">
          <path d="M58 340 L58 178 Q170 46 282 178 L282 340 Z" fill="#fcf9f0" stroke="#fcf9f0" stroke-width="18" stroke-linejoin="round"/>
          <path d="M68 334 L68 182 Q170 60 272 182 L272 334 Z" fill="#ebe4d2" stroke="#1e1915" stroke-width="3.5"/>
          <path d="M68 334 L68 182 Q170 60 272 182 L272 334 Z" fill="url(#{pat_id})" opacity="0.88"/>
          <path d="M122 334 L122 224 Q170 174 218 224 L218 334 Z" fill="#1f1a16" opacity="0.85"/>
          <circle cx="170" cy="130" r="24" fill="#1f1a16" opacity="0.82"/>
        </g>""",
        # مخطوطة وريشة وميزان علمي بنمط نقطي
        f"""<g filter="drop-shadow(-12px 10px 0px #cc2222)">
          <rect x="64" y="68" width="212" height="264" rx="10" fill="#fcf9f0" stroke="#fcf9f0" stroke-width="18"/>
          <rect x="72" y="76" width="196" height="248" rx="6" fill="#ebe4d2" stroke="#1e1915" stroke-width="3.5"/>
          <rect x="72" y="76" width="196" height="248" rx="6" fill="url(#{pat_id})" opacity="0.82"/>
          <line x1="102" y1="126" x2="238" y2="126" stroke="#1e1915" stroke-width="8" stroke-linecap="round"/>
          <line x1="102" y1="162" x2="220" y2="162" stroke="#1e1915" stroke-width="6" stroke-linecap="round"/>
          <line x1="102" y1="194" x2="232" y2="194" stroke="#1e1915" stroke-width="6" stroke-linecap="round"/>
          <circle cx="170" cy="264" r="34" fill="#1e1915" opacity="0.88"/>
          <circle cx="170" cy="264" r="18" fill="#ebe4d2"/>
        </g>""",
        # كرة أرضية وبوصلة فكرية بنمط نقطي
        f"""<g filter="drop-shadow(-12px 10px 0px #cc2222)">
          <circle cx="170" cy="196" r="118" fill="#fcf9f0" stroke="#fcf9f0" stroke-width="18"/>
          <circle cx="170" cy="196" r="112" fill="#ebe4d2" stroke="#1e1915" stroke-width="3.5"/>
          <circle cx="170" cy="196" r="112" fill="url(#{pat_id})" opacity="0.86"/>
          <ellipse cx="170" cy="196" rx="54" ry="112" fill="none" stroke="#1e1915" stroke-width="3.5"/>
          <line x1="58" y1="196" x2="282" y2="196" stroke="#1e1915" stroke-width="3.5"/>
          <line x1="82" y1="138" x2="258" y2="138" stroke="#1e1915" stroke-width="2.5"/>
          <line x1="82" y1="254" x2="258" y2="254" stroke="#1e1915" stroke-width="2.5"/>
        </g>""",
    ]
    body = variants[seed % len(variants)]
    return f"""<svg viewBox="0 0 340 380" xmlns="http://www.w3.org/2000/svg" style="overflow:visible;">
      <defs>
        <pattern id="{pat_id}" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">
          <circle cx="3" cy="3" r="2.2" fill="#1e1915" opacity="0.72"/>
          <circle cx="7.5" cy="7.5" r="1.4" fill="#1e1915" opacity="0.48"/>
        </pattern>
      </defs>
      {body}
    </svg>"""


def _vox_foreground_svg(seed: int = 0) -> str:
    """قصاصة طبقة مقدمة ملونة دافئة بإطار ورقي أبيض (تبرز أمام الطبقة الوسطى النقطية لصناعة عمق 2.5D)."""
    palettes = [
        ("#1f5e53", "#d97706", "#f5ecd9"),
        ("#8b2635", "#d97706", "#f8f1e3"),
        ("#1e3a5f", "#c88a2e", "#f5ecd9"),
    ]
    c1, c2, c3 = palettes[seed % len(palettes)]
    return f"""<svg viewBox="0 0 460 360" xmlns="http://www.w3.org/2000/svg" style="overflow:visible;">
      <g filter="drop-shadow(10px 10px 0px rgba(217,119,6,0.92)) drop-shadow(0 18px 26px rgba(28,18,8,0.34))">
        <path d="M36 332 L36 176 L112 176 L112 118 Q230 32 348 118 L348 176 L424 176 L424 332 Z"
              fill="#fcf9f0" stroke="#fcf9f0" stroke-width="20" stroke-linejoin="round"/>
        <path d="M46 324 L46 184 L120 184 L120 124 Q230 46 340 124 L340 184 L414 184 L414 324 Z" fill="{c1}"/>
        <rect x="46" y="294" width="368" height="30" fill="{c2}"/>
        <path d="M188 324 L188 214 Q230 174 272 214 L272 324 Z" fill="{c3}"/>
        <path d="M90 324 L90 236 Q116 208 142 236 L142 324 Z" fill="{c3}" opacity="0.88"/>
        <path d="M318 324 L318 236 Q344 208 370 236 L370 324 Z" fill="{c3}" opacity="0.88"/>
        <circle cx="230" cy="118" r="22" fill="{c2}"/>
        <line x1="230" y1="54" x2="230" y2="86" stroke="{c2}" stroke-width="6" stroke-linecap="round"/>
      </g>
    </svg>"""


def _vox_editorial_chart_svg(cid: str, seed: int = 0) -> str:
    """رسم بياني تحريري بأسلوب Vox يُرسم حيًا فوق ورق المربعات (أعمدة متصاعدة + منحنى أحمر + نقطة ذروة)."""
    bars_sets = [
        (78, 128, 186, 258),
        (96, 152, 134, 264),
        (68, 144, 212, 272),
    ]
    b0, b1, b2, b3 = bars_sets[seed % len(bars_sets)]
    y0, y1, y2, y3 = 310 - b0, 310 - b1, 310 - b2, 310 - b3
    return f"""<svg class="cl-chart-svg" viewBox="0 0 680 350" xmlns="http://www.w3.org/2000/svg">
      <g stroke="#cfc2a8" stroke-width="1.4" opacity="0.72">
        <line x1="36" y1="70" x2="644" y2="70"/>
        <line x1="36" y1="130" x2="644" y2="130"/>
        <line x1="36" y1="190" x2="644" y2="190"/>
        <line x1="36" y1="250" x2="644" y2="250"/>
        <line x1="36" y1="310" x2="644" y2="310" stroke="#3c3024" stroke-width="3"/>
      </g>
      <rect class="cl-cbar" id="{cid}_b0" x="88" y="{y0}" width="84" height="{b0}" rx="4" fill="#2c241b" opacity="0.82"/>
      <rect class="cl-cbar" id="{cid}_b1" x="228" y="{y1}" width="84" height="{b1}" rx="4" fill="#4a3c2d" opacity="0.86"/>
      <rect class="cl-cbar" id="{cid}_b2" x="368" y="{y2}" width="84" height="{b2}" rx="4" fill="#d97706" opacity="0.92"/>
      <rect class="cl-cbar" id="{cid}_b3" x="508" y="{y3}" width="84" height="{b3}" rx="4" fill="#cc2222"/>
      <path id="{cid}_cline" d="M 130 {y0 - 16} C 195 {y0 - 18}, 220 {y1 - 20}, 270 {y1 - 16} S 360 {y2 - 22}, 410 {y2 - 14} S 495 {y3 - 18}, 550 {y3 - 14}"
            fill="none" stroke="#cc2222" stroke-width="7.5" stroke-linecap="round" stroke-linejoin="round"
            stroke-dasharray="920" stroke-dashoffset="920"/>
      <circle id="{cid}_cpeak" cx="550" cy="{y3 - 14}" r="14" fill="#fcf9f0" stroke="#cc2222" stroke-width="6"/>
    </svg>"""


def _vox_editorial_map_svg(cid: str, seed: int = 0) -> str:
    """خريطة تحريرية كولاجية بمسار أحمر متقطّع يُرسم حيًا فوق ورق أرشيفي."""
    return f"""<svg class="cl-map-svg" viewBox="0 0 640 480" xmlns="http://www.w3.org/2000/svg">
      <rect width="640" height="480" fill="#efe6d1"/>
      <g stroke="#cbbfa5" stroke-width="1.3" fill="none" opacity="0.72">
        <line x1="0" y1="96" x2="640" y2="96"/>
        <line x1="0" y1="192" x2="640" y2="192"/>
        <line x1="0" y1="288" x2="640" y2="288"/>
        <line x1="0" y1="384" x2="640" y2="384"/>
        <line x1="128" y1="0" x2="128" y2="480"/>
        <line x1="256" y1="0" x2="256" y2="480"/>
        <line x1="384" y1="0" x2="384" y2="480"/>
        <line x1="512" y1="0" x2="512" y2="480"/>
      </g>
      <path d="M56 120 Q168 62 276 118 T488 94 L596 164 L548 318 Q420 356 306 310 T84 360 Z"
            fill="#dccaa6" stroke="#7c6848" stroke-width="2.5" opacity="0.78"/>
      <path d="M112 204 Q220 156 332 208 T526 220"
            fill="none" stroke="#8f7a58" stroke-width="2" stroke-dasharray="6 8" opacity="0.65"/>
      <path id="{cid}_route" d="M 118 326 C 185 245, 250 160, 344 198 S 465 268, 532 134"
            fill="none" stroke="#cc2222" stroke-width="7" stroke-linecap="round"
            stroke-dasharray="760" stroke-dashoffset="760"/>
      <g id="{cid}_pin1">
        <circle cx="118" cy="326" r="14" fill="#1f1914" stroke="#fcf9f0" stroke-width="4"/>
        <circle cx="118" cy="326" r="24" fill="none" stroke="#1f1914" stroke-width="2.5" opacity="0.45"/>
      </g>
      <g id="{cid}_pin2">
        <circle cx="344" cy="198" r="13" fill="#d97706" stroke="#fcf9f0" stroke-width="4"/>
      </g>
      <g id="{cid}_pin3">
        <circle cx="532" cy="134" r="16" fill="#cc2222" stroke="#fcf9f0" stroke-width="4.5"/>
        <circle cx="532" cy="134" r="30" fill="none" stroke="#cc2222" stroke-width="3" opacity="0.5"/>
      </g>
      <g transform="translate(566, 412)" stroke="#3c3024" stroke-width="2.4" fill="none" opacity="0.68">
        <circle cx="0" cy="0" r="32"/>
        <line x1="0" y1="-38" x2="0" y2="38"/>
        <line x1="-38" y1="0" x2="38" y2="0"/>
        <polygon points="0,-28 -7,-6 7,-6" fill="#cc2222" stroke="none"/>
      </g>
    </svg>"""


# =============================================================================
# 5) المحركات العشرة المستقلة بالكامل (HTML + CSS + GSAP + SFX Cues)
# =============================================================================
def _render_collage_cutout(
    scenes: List[Dict[str, Any]],
    is_v: bool,
    assets: Dict[str, str],
    has_kraft: bool,
) -> Tuple[str, str, str, List[Tuple[float, str]]]:
    """
    النمط 1: الكولاج والقصاصات التحريري بأسلوب Vox:
    1) خلفية ورق كرافت موحّدة ثابتة طوال الفيلم (إحساس اللقطة الواحدة المتصلة).
    2) بنية 3 طبقات ذات عمق 2.5D (خلفية ثابتة + طبقة وسطى نقطية أبيض وأسود بظل أحمر مُزاح + مقدمة ملونة).
    3) تنويع حقيقي بين 5 تراكيب تحريرية (طبقات ثلاث / رسم بياني حي / أرشيف وصحافة / خريطة ومقارنة / خلاصة داكنة عالية التباين).
    4) تحريك متدرّج بفيزياء الزنبرك + منظومة المؤثرات الحركية والصوتية للكتابة.
    """
    bg_rule = 'background: url("./kraft_bg.jpg") center/cover no-repeat;' if has_kraft else (
        'background: radial-gradient(120% 100% at 50% 30%, #dfd0b1 0%, #c7b086 100%);'
    )
    css = f"""
  #root {{
    {bg_rule}
    font-family: "Cairo", "Amiri", sans-serif;
    color: #211912;
  }}
  #root::before {{
    content: "";
    position: absolute; inset: 0; pointer-events: none; z-index: 1;
    background-image:
      linear-gradient(rgba(60, 44, 24, 0.045) 1px, transparent 1px),
      linear-gradient(90deg, rgba(60, 44, 24, 0.045) 1px, transparent 1px);
    background-size: 64px 64px;
  }}
  .cl-scene {{
    position: absolute; inset: 0; opacity: 0; pointer-events: none; overflow: hidden; z-index: 2;
  }}
  /* --- طبقات Vox الثلاث (عمق 2.5D) --- */
  .cl-vox-stage {{
    position: absolute; pointer-events: none;
  }}
  .cl-vox-mid {{
    position: absolute; z-index: 6; transform-origin: center bottom;
  }}
  .cl-vox-mid img, .cl-vox-mid svg {{
    width: 100%; height: 100%; object-fit: contain; display: block;
    filter: drop-shadow(0 18px 26px rgba(28, 17, 7, 0.30));
  }}
  .cl-vox-fg {{
    position: absolute; z-index: 12; transform-origin: center bottom;
  }}
  .cl-vox-fg img, .cl-vox-fg svg {{
    width: 100%; height: 100%; object-fit: contain; display: block;
    filter: drop-shadow(0 24px 36px rgba(25, 15, 6, 0.36));
  }}
  /* --- قصاصة ورقية ممزّقة الحواف --- */
  .cl-paper-clipping {{
    position: absolute;
    background: #f5f0e2;
    padding: {"34px 32px 42px" if is_v else "40px 44px 48px"};
    filter: drop-shadow(0 24px 36px rgba(34, 21, 9, 0.30));
    clip-path: polygon(
      1% 2%, 9% 0%, 18% 2%, 28% 0.5%, 39% 2%, 51% 0.5%, 64% 2%, 75% 0%, 87% 1.8%, 99% 0.5%,
      99.5% 14%, 98.2% 28%, 99.6% 44%, 98.5% 60%, 99.5% 78%, 98.8% 98%,
      91% 99.5%, 80% 97.6%, 69% 99.4%, 56% 97.5%, 44% 99.6%, 32% 97.8%, 19% 99.5%, 8% 97.4%, 1% 99%,
      0.5% 84%, 1.8% 68%, 0.4% 52%, 1.6% 35%, 0.5% 18%
    );
    z-index: 14;
  }}
  .cl-verdict-banner {{
    position: absolute;
    background: #1c1713;
    color: #faf4e6;
    padding: {"44px 36px 52px" if is_v else "52px 62px 58px"};
    filter: drop-shadow(12px 14px 0px #cc2222) drop-shadow(0 28px 46px rgba(20, 12, 5, 0.42));
    clip-path: polygon(
      0.8% 2.2%, 12% 0.3%, 24% 2.1%, 38% 0.5%, 52% 2.2%, 67% 0.4%, 81% 1.9%, 99.2% 0.8%,
      99.6% 20%, 98.4% 46%, 99.5% 76%, 98.8% 98%,
      88% 99.5%, 72% 97.8%, 55% 99.4%, 38% 97.6%, 20% 99.5%, 1.2% 98.4%,
      0.4% 72%, 1.6% 44%, 0.5% 18%
    );
    z-index: 15;
  }}
  .cl-masthead {{
    font-family: "Amiri", "Cairo", serif;
    font-size: {"24px" if is_v else "26px"};
    font-weight: 700;
    color: #6b533b;
    padding-bottom: 10px;
    border-bottom: 2.5px solid #3c3024;
    margin-bottom: 16px;
    display: flex; justify-content: space-between; align-items: center;
  }}
  .cl-vox-ribbon {{
    display: inline-block;
    background: #cc2222;
    color: #fcf9f0;
    font-family: "Cairo", sans-serif;
    font-size: {"22px" if is_v else "24px"};
    font-weight: 900;
    padding: 6px 20px;
    transform: rotate(-1.5deg);
    box-shadow: 5px 5px 0 #1f1914;
    margin-bottom: 16px;
  }}
  .cl-headline {{
    font-family: "Cairo", "Amiri", sans-serif;
    font-size: {"46px" if is_v else "54px"};
    font-weight: 900;
    line-height: 1.24;
    color: #1c150e;
    margin-bottom: 16px;
  }}
  .cl-verdict-headline {{
    font-family: "Cairo", "Amiri", sans-serif;
    font-size: {"54px" if is_v else "66px"};
    font-weight: 900;
    line-height: 1.22;
    color: #faf4e6;
    margin-bottom: 22px;
  }}
  .cl-highlight-wrap {{
    position: relative;
    display: inline-block;
    padding: 10px 26px;
    margin: 6px 0 20px;
  }}
  .cl-highlight-text {{
    position: relative; z-index: 2;
    font-family: "Amiri", "Cairo", serif;
    font-size: {"30px" if is_v else "34px"};
    font-weight: 700;
    color: #2e2318;
  }}
  .red-circle-svg {{
    position: absolute; inset: -14px -22px; width: calc(100% + 44px); height: calc(100% + 28px);
    overflow: visible; pointer-events: none; z-index: 4;
  }}
  /* --- إطار الصورة الأرشيفية (للمشهد التحريري الأرشيفي فقط) --- */
  .cl-photo-frame {{
    position: absolute;
    background: #fcfaf4;
    padding: {"16px 16px 26px" if is_v else "20px 20px 28px"};
    box-shadow: 0 26px 56px rgba(34, 21, 9, 0.34), 0 4px 12px rgba(34, 21, 9, 0.18);
    transform-origin: center center;
    z-index: 10;
  }}
  .cl-photo-inner {{
    width: 100%; height: 100%; overflow: hidden; background: #dfd3ba; position: relative;
  }}
  .cl-photo-inner img, .cl-photo-inner svg {{
    width: 100%; height: 100%; object-fit: cover; display: block;
    filter: sepia(0.24) contrast(1.06);
  }}
  .cl-tape {{
    position: absolute; width: 130px; height: 34px;
    background: rgba(244, 236, 210, 0.78);
    box-shadow: 0 2px 6px rgba(40, 26, 10, 0.18);
    backdrop-filter: blur(1px);
    z-index: 18;
  }}
  .cl-tape-tl {{ top: -12px; left: -24px; transform: rotate(-36deg); }}
  .cl-tape-tr {{ top: -12px; right: -24px; transform: rotate(34deg); }}
  .cl-tape-br {{ bottom: -12px; right: -24px; transform: rotate(-34deg); }}
  .cl-hand-caption {{
    position: absolute;
    font-family: "Aref Ruqaa", "Amiri", serif;
    font-size: {"38px" if is_v else "44px"};
    color: #231910;
    line-height: 1.3;
    white-space: nowrap;
    text-shadow: 0 1px 0 rgba(255,255,255,0.35);
    z-index: 16;
  }}
  /* --- بطاقة الرسم البياني الحي بأسلوب Vox --- */
  .cl-vox-chart-card {{
    position: absolute;
    background: #f7f1e3;
    padding: {"28px 26px 32px" if is_v else "34px 40px 38px"};
    border: 3px solid #2b2218;
    box-shadow: 12px 12px 0 #1f1914, 0 26px 46px rgba(34, 21, 9, 0.28);
    z-index: 12;
  }}
  .cl-big-stat-row {{
    display: flex; align-items: baseline; justify-content: space-between; gap: 18px;
    border-bottom: 3px solid #cc2222; padding-bottom: 12px; margin-bottom: 18px;
  }}
  .cl-big-stat-val {{
    font-family: "Cairo", sans-serif;
    font-size: {"64px" if is_v else "78px"};
    font-weight: 900; color: #cc2222; line-height: 1.05;
  }}
  .cl-big-stat-lbl {{
    font-family: "Amiri", "Cairo", serif;
    font-size: {"28px" if is_v else "34px"};
    font-weight: 700; color: #2b2218;
  }}
  .cl-chart-svg, .cl-map-svg {{ width: 100%; height: auto; display: block; }}
  /* --- بطاقة الخريطة والمقارنة --- */
  .cl-vox-map-frame {{
    position: absolute;
    background: #f7f0df;
    padding: 16px;
    border: 3px solid #3c3024;
    box-shadow: -10px 10px 0 #cc2222, 0 22px 42px rgba(28, 18, 8, 0.30);
    z-index: 10;
  }}
  .cl-compare-card {{
    background: #f7f1e3;
    border-right: 10px solid #cc2222;
    padding: {"20px 24px" if is_v else "22px 28px"};
    box-shadow: 8px 8px 0 rgba(31, 25, 20, 0.88);
    font-size: {"26px" if is_v else "28px"};
    font-weight: 800; color: #1f1914; line-height: 1.45;
  }}
  .cl-compare-card.alt {{
    background: #1f1914; color: #faf4e6;
    border-right-color: #d97706;
    box-shadow: 8px 8px 0 #cc2222;
  }}
  .cl-bullets {{
    margin-top: 14px; display: flex; flex-direction: column; gap: 11px;
  }}
  .cl-bullet {{
    font-size: {"24px" if is_v else "26px"}; font-weight: 800; color: #2d2217;
    padding-right: 22px; position: relative; line-height: 1.45;
  }}
  .cl-bullet::before {{
    content: "▪"; position: absolute; right: 0; color: #cc2222; font-size: 1.15em;
  }}
  .cl-verdict-bullet {{
    font-size: {"26px" if is_v else "28px"}; font-weight: 700; color: #f1e6cf;
    padding-right: 22px; position: relative; line-height: 1.5;
  }}
  .cl-verdict-bullet::before {{
    content: "◆"; position: absolute; right: 0; color: #f59e0b;
  }}
  .cl-red-note {{
    position: absolute;
    font-family: "Aref Ruqaa", "Amiri", serif;
    font-size: {"38px" if is_v else "46px"};
    font-weight: 700;
    color: #cc2222;
    line-height: 1.25;
    z-index: 20;
    text-shadow: 0 2px 0 rgba(255,255,255,0.34);
  }}
  .cl-stamp-wrap {{
    position: absolute;
    width: {"184px" if is_v else "220px"};
    height: {"220px" if is_v else "262px"};
    filter: drop-shadow(0 16px 24px rgba(34, 21, 9, 0.30));
    z-index: 16;
  }}
  .stamp-svg {{ width: 100%; height: 100%; display: block; }}
  .cl-sticker-wrap {{
    position: absolute;
    width: {"240px" if is_v else "290px"};
    height: {"240px" if is_v else "290px"};
    z-index: 18;
    pointer-events: none;
  }}
  .cl-sticker-wrap img {{
    width: 100%; height: 100%; object-fit: contain;
    filter: drop-shadow(0 18px 24px rgba(34, 21, 9, 0.32));
  }}
"""
    html_parts: List[str] = []
    js_parts: List[str] = []
    cues: List[Tuple[float, str]] = []

    for idx, sc in enumerate(scenes):
        cid = f"cl{idx}"
        st = float(sc["start_sec"])
        dur = float(sc["duration"])
        is_last = idx == len(scenes) - 1
        exit_t = round(st + max(0.95, dur - 0.48), 2)
        archetype = idx % 5

        fg_fn = assets.get(f"scene_fg_{idx}") or assets.get(f"scene_cutout_{idx}")
        mid_fn = assets.get(f"scene_mid_{idx}") or assets.get(f"scene_cutout_{idx}")
        photo_fn = assets.get(f"scene_photo_{idx}")

        fg_inner = f'<img src="./{_esc(fg_fn)}" alt=""/>' if fg_fn else _vox_foreground_svg(idx)
        mid_inner = f'<img src="./{_esc(mid_fn)}" alt=""/>' if mid_fn else _vox_halftone_svg(idx)
        photo_inner = f'<img src="./{_esc(photo_fn)}" alt=""/>' if photo_fn else _vintage_archival_svg(idx)

        kicker_clean = msa.strip_meta_scene_labels(str(sc.get("kicker") or ""), fallback="")
        headline_clean = msa.strip_meta_scene_labels(str(sc.get("headline") or ""), fallback=str(sc.get("headline") or ""))
        hl_clean = msa.strip_meta_scene_labels(str(sc.get("highlight_phrase") or ""), fallback="")
        bullets_clean = [msa.strip_meta_scene_labels(str(b), fallback="") for b in (sc.get("bullets") or [])[:3]]
        bullets_clean = [b for b in bullets_clean if b]
        stat_val = str(sc.get("stat_value") or "").strip()
        stat_lbl = str(sc.get("stat_label") or "").strip()
        ann_clean = msa.strip_meta_scene_labels(str(sc.get("annotation") or ""), fallback="")
        cap_clean = msa.strip_meta_scene_labels(str(sc.get("caption") or ""), fallback="")

        k_hd_html = _kinetic_words_html(headline_clean, f"{cid}_hd", accent_color="#cc2222")
        emph_modes = ("circle", "highlighter", "underline")
        emph_mode = emph_modes[idx % 3]
        emph_html = _kinetic_emphasis_wrap(
            hl_clean,
            f"{cid}_em",
            mode=emph_mode,
            stroke_color="#f59e0b" if archetype == 4 else "#cc2222",
            sweep_bg="rgba(245, 196, 81, 0.42)" if archetype == 4 else "rgba(250, 204, 21, 0.56)",
        ) if hl_clean else ""

        exit_targets: List[str] = []

        if archetype == 0:
            # --- التركيب 1: مسرح Vox ثلاثي الطبقات (مقدمة ملونة + طبقة وسطى نقطية بظل أحمر + قصاصة ممزقة) ---
            if is_v:
                stage_pos = "left:44px;right:44px;top:92px;height:690px;"
                mid_pos = "right:34px;bottom:145px;width:450px;height:450px;transform:rotate(5deg);"
                fg_pos = "left:48px;bottom:18px;width:540px;height:440px;transform:rotate(-2deg);"
                clip_pos = "left:54px;right:54px;top:815px;transform:rotate(1.1deg);"
                note_pos = "left:76px;bottom:120px;transform:rotate(-4deg);"
            else:
                stage_pos = "left:56px;bottom:18px;width:820px;height:940px;"
                mid_pos = "left:36px;bottom:290px;width:460px;height:460px;transform:rotate(-6deg);"
                fg_pos = "left:190px;bottom:28px;width:590px;height:490px;transform:rotate(1.8deg);"
                clip_pos = "right:74px;top:116px;width:920px;transform:rotate(-1.3deg);"
                note_pos = "right:108px;bottom:84px;transform:rotate(-3.5deg);"

            b_html = "".join(f'<div class="cl-bullet" id="{cid}_b{bi}">{_esc(b)}</div>' for bi, b in enumerate(bullets_clean))
            html_parts.append(f"""
  <section class="cl-scene" id="{cid}" data-vox-archetype="vox_three_layer">
    <div class="cl-vox-stage" style="{stage_pos}">
      <div class="cl-vox-mid" id="{cid}_mid" style="{mid_pos}">{mid_inner}</div>
      <div class="cl-vox-fg" id="{cid}_fg" style="{fg_pos}">{fg_inner}</div>
    </div>
    <div class="cl-paper-clipping" id="{cid}_clip" style="{clip_pos}">
      {f'<div class="cl-vox-ribbon" id="{cid}_rib">{_esc(kicker_clean)}</div>' if kicker_clean else ''}
      <div class="cl-headline" id="{cid}_hd">{k_hd_html}</div>
      {f'<div class="cl-highlight-wrap"><span class="cl-highlight-text">{_esc(hl_clean)}</span>{_red_marker_circle_svg(cid)}</div>' if hl_clean else ''}
      <div class="cl-bullets">{b_html}</div>
    </div>
    {f'<div class="cl-red-note" id="{cid}_note" style="{note_pos}">{_esc(ann_clean)}</div>' if ann_clean else ''}
  </section>""")

            # فيزياء الزنبرك المتدرّج (المقدمة أولًا ثم الطبقة الوسطى النقطية خلفها ثم القصاصة والدائرة الحمراء)
            t_fg = st + 0.14
            t_mid = st + min(0.58, dur * 0.10)
            t_clip = st + min(0.95, dur * 0.16)
            t_hd = t_clip + 0.28
            t_circ = st + min(2.35, dur * 0.40)
            t_bul = st + min(3.15, dur * 0.54)

            js_parts.extend([
                f'tl.set("#{cid}", {{ opacity: 1 }}, {st:.2f});',
                f'tl.from("#{cid}_fg", {{ y: 290, scale: 0.84, rotation: -8, opacity: 0, duration: 0.72, ease: "back.out(1.55)" }}, {t_fg:.2f});',
                f'tl.from("#{cid}_mid", {{ y: 240, x: -75, scale: 0.72, rotation: -16, opacity: 0, duration: 0.76, ease: "back.out(1.75)" }}, {t_mid:.2f});',
                f'tl.from("#{cid}_clip", {{ x: 160, y: -50, rotation: 7, opacity: 0, duration: 0.68, ease: "back.out(1.35)" }}, {t_clip:.2f});',
            ])
            cues.extend([(t_fg, "pop"), (t_mid, "paper"), (t_clip, "paper")])
            _append_kinetic_headline_js(js_parts, cues, f"{cid}_hd", t_hd, idx)
            if hl_clean:
                js_parts.append(f'tl.to("#{cid}_rc", {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 0.86, ease: "power2.inOut" }}, {t_circ:.2f});')
                cues.append((t_circ, "pen"))
            if bullets_clean:
                js_parts.append(f'tl.from("#{cid} .cl-bullet", {{ x: 46, opacity: 0, stagger: 0.22, duration: 0.45, ease: "power3.out" }}, {t_bul:.2f});')
                cues.append((t_bul, "tick"))
            if ann_clean:
                js_parts.append(f'tl.from("#{cid}_note", {{ scale: 0.55, rotation: -14, opacity: 0, duration: 0.48, ease: "back.out(2.0)" }}, {t_bul + 0.35:.2f});')
                cues.append((t_bul + 0.35, "marker"))
            exit_targets = [f"#{cid}_fg", f"#{cid}_mid", f"#{cid}_clip"] + ([f"#{cid}_note"] if ann_clean else [])

        elif archetype == 1:
            # --- التركيب 2: رسم بياني حي ورقم ضخم بأسلوب Vox فوق ورق الكرافت ---
            if is_v:
                hd_pos = "left:54px;right:54px;top:92px;"
                chart_pos = "left:54px;right:54px;top:430px;"
                side_pos = "left:54px;right:54px;top:1210px;"
                mid_pos = "left:54px;bottom:84px;width:360px;height:360px;transform:rotate(-5deg);"
            else:
                hd_pos = "right:80px;left:80px;top:64px;"
                chart_pos = "right:80px;top:276px;width:1050px;"
                side_pos = "left:80px;top:292px;width:650px;"
                mid_pos = "left:150px;bottom:44px;width:430px;height:430px;transform:rotate(-6deg);"

            b_html = "".join(f'<div class="cl-bullet" id="{cid}_b{bi}">{_esc(b)}</div>' for bi, b in enumerate(bullets_clean))
            html_parts.append(f"""
  <section class="cl-scene" id="{cid}" data-vox-archetype="vox_data_chart">
    <div id="{cid}_hdr" style="position:absolute;{hd_pos}z-index:15;">
      {f'<div class="cl-vox-ribbon">{_esc(kicker_clean)}</div>' if kicker_clean else ''}
      <div class="cl-headline" id="{cid}_hd" style="margin-bottom:8px;">{k_hd_html}</div>
      {f'<div style="margin-top:4px;font-size:{"30px" if is_v else "34px"};font-weight:800;">{emph_html}</div>' if emph_html else ''}
    </div>
    <div class="cl-vox-chart-card" id="{cid}_chart" style="{chart_pos}">
      <div class="cl-tape cl-tape-tl"></div>
      <div class="cl-tape cl-tape-tr"></div>
      <div class="cl-big-stat-row">
        <span class="cl-big-stat-val" id="{cid}_sval">{_esc(stat_val or "١٠٠٪")}</span>
        <span class="cl-big-stat-lbl">{_esc(stat_lbl or hl_clean or headline_clean[:28])}</span>
      </div>
      {_vox_editorial_chart_svg(cid, idx)}
    </div>
    <div class="cl-paper-clipping" id="{cid}_side" style="{side_pos}padding:28px 30px 34px;transform:rotate(1.6deg);">
      <div class="cl-bullets" style="margin-top:0;">{b_html}</div>
    </div>
    <div class="cl-vox-mid" id="{cid}_mid" style="{mid_pos}">{mid_inner}</div>
  </section>""")

            t_hd = st + 0.16
            t_chart = st + min(0.65, dur * 0.12)
            t_bars = t_chart + 0.42
            t_line = t_bars + 0.38
            t_mid = st + min(1.85, dur * 0.34)
            t_side = st + min(2.35, dur * 0.44)

            js_parts.extend([
                f'tl.set("#{cid}", {{ opacity: 1 }}, {st:.2f});',
                f'tl.from("#{cid}_chart", {{ y: 140, rotation: 3, opacity: 0, duration: 0.68, ease: "back.out(1.4)" }}, {t_chart:.2f});',
                f'tl.from("#{cid}_sval", {{ scale: 0.45, opacity: 0, duration: 0.55, ease: "back.out(2.1)" }}, {t_chart + 0.22:.2f});',
                f'tl.from("#{cid} .cl-cbar", {{ scaleY: 0, transformOrigin: "center bottom", stagger: 0.14, duration: 0.52, ease: "back.out(1.5)" }}, {t_bars:.2f});',
                f'tl.to("#{cid}_cline", {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 0.95, ease: "power2.inOut" }}, {t_line:.2f});',
                f'tl.from("#{cid}_cpeak", {{ scale: 0, transformOrigin: "center center", duration: 0.38, ease: "back.out(2.4)" }}, {t_line + 0.82:.2f});',
                f'tl.from("#{cid}_mid", {{ y: 220, rotation: -16, opacity: 0, duration: 0.72, ease: "back.out(1.65)" }}, {t_mid:.2f});',
                f'tl.from("#{cid}_side", {{ x: -120, opacity: 0, duration: 0.58, ease: "back.out(1.3)" }}, {t_side:.2f});',
            ])
            cues.extend([(t_chart, "paper"), (t_bars, "tick"), (t_line, "pen"), (t_line + 0.82, "chime"), (t_mid, "pop")])
            _append_kinetic_headline_js(js_parts, cues, f"{cid}_hd", t_hd, idx)
            if emph_html:
                _append_kinetic_emphasis_js(js_parts, cues, f"{cid}_em", emph_mode, t_hd + 0.65)
            exit_targets = [f"#{cid}_hdr", f"#{cid}_chart", f"#{cid}_side", f"#{cid}_mid"]

        elif archetype == 2:
            # --- التركيب 3: انتشار أرشيفي صحفي (بولارويد بشريط لاصق + قصاصة جريدة + طابع + قصاصة نقطية) ---
            if is_v:
                photo_pos = "left:62px;top:92px;width:860px;height:600px;transform:rotate(-2.0deg);"
                cap_pos = "left:88px;top:716px;transform:rotate(-1.2deg);"
                clip_pos = "right:52px;top:815px;width:960px;transform:rotate(1.6deg);"
                stamp_pos = "left:72px;bottom:150px;transform:rotate(-7deg);"
                note_pos = "right:82px;bottom:210px;transform:rotate(-4deg);"
                sticker_pos = "right:34px;top:510px;transform:rotate(7deg);"
            else:
                photo_pos = "left:86px;top:168px;width:950px;height:640px;transform:rotate(-2.1deg);"
                cap_pos = "left:130px;top:836px;transform:rotate(-1.3deg);"
                clip_pos = "right:92px;top:88px;width:780px;transform:rotate(2.6deg);"
                stamp_pos = "left:96px;bottom:48px;transform:rotate(-7deg);"
                note_pos = "right:92px;bottom:84px;transform:rotate(-4deg);"
                sticker_pos = "right:36px;bottom:42px;transform:rotate(6deg);"

            b_html = "".join(f'<div class="cl-bullet">{_esc(b)}</div>' for b in bullets_clean)
            sticker_html = f'<div class="cl-sticker-wrap" id="{cid}_stk" style="{sticker_pos}">{mid_inner}</div>'
            html_parts.append(f"""
  <section class="cl-scene" id="{cid}" data-vox-archetype="vox_editorial_spread">
    <div class="cl-photo-frame" id="{cid}_ph" style="{photo_pos}">
      <div class="cl-tape cl-tape-tl"></div>
      <div class="cl-tape cl-tape-br"></div>
      <div class="cl-photo-inner">{photo_inner}</div>
    </div>
    {f'<div class="cl-hand-caption" id="{cid}_cap" style="{cap_pos}">{_esc(cap_clean)}</div>' if cap_clean else ''}
    <div class="cl-paper-clipping" id="{cid}_clip" style="{clip_pos}">
      {f'<div class="cl-masthead"><span>{_esc(kicker_clean)}</span></div>' if kicker_clean else ''}
      <div class="cl-headline" id="{cid}_hd">{k_hd_html}</div>
      {f'<div class="cl-highlight-wrap"><span class="cl-highlight-text">{_esc(hl_clean)}</span>{_red_marker_circle_svg(cid)}</div>' if hl_clean else ''}
      <div class="cl-bullets">{b_html}</div>
    </div>
    <div class="cl-stamp-wrap" id="{cid}_stmp" style="{stamp_pos}">
      {_postage_stamp_svg(stat_lbl or kicker_clean[:12], stat_val or hl_clean[:12], idx)}
    </div>
    {f'<div class="cl-red-note" id="{cid}_note" style="{note_pos}">{_esc(ann_clean)}</div>' if ann_clean else ''}
    {sticker_html}
  </section>""")

            t_ph = st + 0.18
            t_cap = st + min(0.85, dur * 0.14)
            t_clip = st + min(1.15, dur * 0.20)
            t_stmp = st + min(2.45, dur * 0.42)
            t_circ = st + min(2.95, dur * 0.52)
            t_note = st + min(3.65, dur * 0.64)

            js_parts.extend([
                f'tl.set("#{cid}", {{ opacity: 1 }}, {st:.2f});',
                f'tl.from("#{cid}_ph", {{ y: -110, scale: 1.08, rotation: -9, opacity: 0, duration: 0.72, ease: "back.out(1.3)" }}, {t_ph:.2f});',
                f'tl.from("#{cid}_clip", {{ x: 160, y: -55, rotation: 10, opacity: 0, duration: 0.70, ease: "back.out(1.35)" }}, {t_clip:.2f});',
                f'tl.from("#{cid}_stmp", {{ scale: 1.9, rotation: -24, opacity: 0, duration: 0.42, ease: "back.out(1.9)" }}, {t_stmp:.2f});',
                f'tl.from("#{cid}_stk", {{ scale: 0.35, y: 120, rotation: 18, opacity: 0, duration: 0.62, ease: "back.out(2.0)" }}, {t_clip + 0.45:.2f});',
            ])
            cues.extend([(t_ph, "paper"), (t_clip, "paper"), (t_stmp, "stamp")])
            if cap_clean:
                js_parts.append(f'tl.from("#{cid}_cap", {{ clipPath: "inset(0 0 0 100%)", opacity: 0, duration: 0.68, ease: "power2.out" }}, {t_cap:.2f});')
                cues.append((t_cap, "pen"))
            _append_kinetic_headline_js(js_parts, cues, f"{cid}_hd", t_clip + 0.28, idx)
            if hl_clean:
                js_parts.append(f'tl.to("#{cid}_rc", {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 0.88, ease: "power2.inOut" }}, {t_circ:.2f});')
                cues.append((t_circ, "pen"))
            if ann_clean:
                js_parts.append(f'tl.from("#{cid}_note", {{ scale: 0.6, y: 20, opacity: 0, duration: 0.45, ease: "back.out(1.8)" }}, {t_note:.2f});')
            exit_targets = [f"#{cid}_ph", f"#{cid}_clip", f"#{cid}_stmp", f"#{cid}_stk"] + ([f"#{cid}_cap"] if cap_clean else []) + ([f"#{cid}_note"] if ann_clean else [])

        elif archetype == 3:
            # --- التركيب 4: خريطة مسارات تحريرية + بطاقات مقارنة مقصوصة بأسلوب Vox ---
            if is_v:
                hd_pos = "left:54px;right:54px;top:90px;"
                map_pos = "left:54px;right:54px;top:410px;"
                cmp_pos = "left:54px;right:54px;top:1140px;"
                fg_pos = "left:54px;bottom:56px;width:360px;height:310px;"
            else:
                hd_pos = "right:76px;top:92px;width:860px;"
                map_pos = "left:76px;top:138px;width:830px;"
                cmp_pos = "right:76px;top:445px;width:860px;"
                fg_pos = "left:620px;bottom:48px;width:350px;height:300px;"

            c_cards = []
            for bi, b in enumerate((bullets_clean or [hl_clean or headline_clean])[:3]):
                alt_cls = " alt" if bi % 2 == 1 else ""
                c_cards.append(f'<div class="cl-compare-card{alt_cls}" id="{cid}_cc{bi}">{_esc(b)}</div>')
            html_parts.append(f"""
  <section class="cl-scene" id="{cid}" data-vox-archetype="vox_map_compare">
    <div id="{cid}_hdr" style="position:absolute;{hd_pos}z-index:15;">
      {f'<div class="cl-vox-ribbon">{_esc(kicker_clean)}</div>' if kicker_clean else ''}
      <div class="cl-headline" id="{cid}_hd">{k_hd_html}</div>
      {f'<div style="font-size:{"30px" if is_v else "34px"};font-weight:800;margin-top:8px;">{emph_html}</div>' if emph_html else ''}
    </div>
    <div class="cl-vox-map-frame" id="{cid}_map" style="{map_pos}">
      <div class="cl-tape cl-tape-tl"></div>
      <div class="cl-tape cl-tape-br"></div>
      {_vox_editorial_map_svg(cid, idx)}
    </div>
    <div id="{cid}_cmp" style="position:absolute;{cmp_pos}z-index:16;display:flex;flex-direction:column;gap:18px;">
      {"".join(c_cards)}
    </div>
    <div class="cl-vox-fg" id="{cid}_fg" style="{fg_pos}">{fg_inner}</div>
  </section>""")

            t_map = st + 0.16
            t_hd = st + 0.28
            t_route = t_map + 0.55
            t_cmp = st + min(1.55, dur * 0.28)
            t_fg = st + min(2.45, dur * 0.44)

            js_parts.extend([
                f'tl.set("#{cid}", {{ opacity: 1 }}, {st:.2f});',
                f'tl.from("#{cid}_map", {{ y: 120, rotation: -3, opacity: 0, duration: 0.68, ease: "back.out(1.4)" }}, {t_map:.2f});',
                f'tl.to("#{cid}_route", {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 1.05, ease: "power2.inOut" }}, {t_route:.2f});',
                f'tl.from("#{cid}_pin1, #{cid}_pin2, #{cid}_pin3", {{ scale: 0, transformOrigin: "center center", stagger: 0.22, duration: 0.42, ease: "back.out(2.2)" }}, {t_route + 0.15:.2f});',
                f'tl.from("#{cid} .cl-compare-card", {{ x: 110, opacity: 0, stagger: 0.24, duration: 0.54, ease: "back.out(1.45)" }}, {t_cmp:.2f});',
                f'tl.from("#{cid}_fg", {{ y: 180, scale: 0.72, rotation: -8, opacity: 0, duration: 0.66, ease: "back.out(1.7)" }}, {t_fg:.2f});',
            ])
            cues.extend([(t_map, "paper"), (t_route, "pen"), (t_cmp, "pop"), (t_fg, "stamp")])
            _append_kinetic_headline_js(js_parts, cues, f"{cid}_hd", t_hd, idx)
            if emph_html:
                _append_kinetic_emphasis_js(js_parts, cues, f"{cid}_em", emph_mode, t_hd + 0.65)
            exit_targets = [f"#{cid}_hdr", f"#{cid}_map", f"#{cid}_cmp", f"#{cid}_fg"]

        else:
            # --- التركيب 5: ذروة وحُكم تحريري على شريط فحمي ممزّق عالي التباين ---
            if is_v:
                ban_pos = "left:54px;right:54px;top:250px;"
                mid_pos = "left:64px;bottom:86px;width:420px;height:420px;transform:rotate(-5deg);"
                fg_pos = "right:64px;bottom:76px;width:440px;height:380px;transform:rotate(3deg);"
            else:
                ban_pos = "left:150px;right:150px;top:156px;"
                mid_pos = "left:76px;bottom:34px;width:400px;height:400px;transform:rotate(-6deg);"
                fg_pos = "right:88px;bottom:34px;width:420px;height:360px;transform:rotate(4deg);"

            vb_html = "".join(f'<div class="cl-verdict-bullet">{_esc(b)}</div>' for b in bullets_clean)
            k_vhd_html = _kinetic_words_html(headline_clean, f"{cid}_hd", accent_color="#f59e0b")
            html_parts.append(f"""
  <section class="cl-scene" id="{cid}" data-vox-archetype="vox_verdict_climax">
    <div class="cl-vox-mid" id="{cid}_mid" style="{mid_pos}">{mid_inner}</div>
    <div class="cl-vox-fg" id="{cid}_fg" style="{fg_pos}">{fg_inner}</div>
    <div class="cl-verdict-banner" id="{cid}_ban" style="{ban_pos}">
      {f'<div class="cl-vox-ribbon" style="background:#d97706;color:#1c1713;">{_esc(kicker_clean)}</div>' if kicker_clean else ''}
      <div class="cl-verdict-headline" id="{cid}_hd">{k_vhd_html}</div>
      {f'<div style="font-size:{"34px" if is_v else "40px"};font-weight:900;margin:8px 0 22px;">{emph_html}</div>' if emph_html else ''}
      <div class="cl-bullets">{vb_html}</div>
    </div>
  </section>""")

            t_ban = st + 0.14
            t_hd = t_ban + 0.25
            t_mid = st + min(1.45, dur * 0.26)
            t_fg = st + min(1.85, dur * 0.34)
            t_bul = st + min(2.35, dur * 0.44)

            js_parts.extend([
                f'tl.set("#{cid}", {{ opacity: 1 }}, {st:.2f});',
                f'tl.from("#{cid}_ban", {{ y: -120, scale: 0.92, rotation: -2.5, opacity: 0, duration: 0.68, ease: "back.out(1.45)" }}, {t_ban:.2f});',
                f'tl.from("#{cid}_mid", {{ y: 220, rotation: -14, opacity: 0, duration: 0.70, ease: "back.out(1.65)" }}, {t_mid:.2f});',
                f'tl.from("#{cid}_fg", {{ y: 220, rotation: 14, opacity: 0, duration: 0.68, ease: "back.out(1.55)" }}, {t_fg:.2f});',
            ])
            cues.extend([(t_ban, "boom"), (t_mid, "paper"), (t_fg, "pop")])
            _append_kinetic_headline_js(js_parts, cues, f"{cid}_hd", t_hd, idx)
            if emph_html:
                _append_kinetic_emphasis_js(js_parts, cues, f"{cid}_em", emph_mode, t_hd + 0.68)
            if bullets_clean:
                js_parts.append(f'tl.from("#{cid} .cl-verdict-bullet", {{ x: 48, opacity: 0, stagger: 0.20, duration: 0.44, ease: "power3.out" }}, {t_bul:.2f});')
                cues.append((t_bul, "tick"))
            exit_targets = [f"#{cid}_ban", f"#{cid}_mid", f"#{cid}_fg"]

        # خروج العناصر بسلاسة مع بقاء الخلفية الورقية ثابتة طوال الفيلم (إحساس اللقطة الواحدة المتصلة!)
        if not is_last:
            sel = ", ".join(exit_targets)
            js_parts.append(f'tl.to("{sel}", {{ y: 110, opacity: 0, stagger: 0.04, duration: 0.42, ease: "power2.in" }}, {exit_t:.2f});')
            js_parts.append(f'tl.set("#{cid}", {{ opacity: 0 }}, {exit_t + 0.44:.2f});')

    return css, "\n".join(html_parts), "\n".join(js_parts), cues


def _render_whiteboard(
    scenes: List[Dict[str, Any]],
    is_v: bool,
    assets: Dict[str, str],
) -> Tuple[str, str, str, List[Tuple[float, str]]]:
    """النمط 2: السبورة البيضاء — رسم حي بالقلم الأسود وتظليل فسفوري أصفر وأسهم مرسومة باليد."""
    css = f"""
  #root {{
    background:
      radial-gradient(#cbd5e1 1.4px, transparent 1.4px) 0 0 / 32px 32px,
      radial-gradient(110% 100% at 50% 45%, #ffffff 0%, #f1f5f9 100%);
    font-family: "Cairo", "Aref Ruqaa", sans-serif;
    color: #0f172a;
  }}
  .wb-scene {{
    position: absolute; inset: 0; opacity: 0; pointer-events: none;
    padding: {"110px 64px" if is_v else "86px 110px"};
    display: flex; flex-direction: column; justify-content: center; gap: 36px;
  }}
  .wb-top-row {{ display: flex; align-items: center; justify-content: space-between; gap: 24px; }}
  .wb-kicker {{
    font-family: "Aref Ruqaa", serif; font-size: {"34px" if is_v else "38px"};
    color: #0f766e; border-bottom: 3px solid #0f766e; padding-bottom: 4px;
  }}
  .wb-num-badge {{
    font-family: "Aref Ruqaa", serif; font-size: {"44px" if is_v else "52px"};
    color: #dc2626; transform: rotate(-6deg);
  }}
  .wb-headline-wrap {{ position: relative; display: inline-block; align-self: flex-start; }}
  .wb-hl-bar {{
    position: absolute; left: -12px; right: -12px; bottom: 6px; height: 42%;
    background: rgba(250, 204, 21, 0.58); border-radius: 6px; transform-origin: right center; z-index: 0;
  }}
  .wb-headline {{
    position: relative; z-index: 2;
    font-size: {"56px" if is_v else "72px"}; font-weight: 900; line-height: 1.22; color: #0f172a;
  }}
  .wb-body {{
    display: grid; grid-template-columns: {"1fr" if is_v else "1.25fr 0.75fr"};
    gap: 44px; align-items: center;
  }}
  .wb-sketch-box {{
    position: relative; background: #ffffff;
    border: 4px solid #0f172a; border-radius: 26px 18px 28px 16px;
    padding: {"36px 34px" if is_v else "42px 44px"};
    box-shadow: 10px 10px 0 rgba(15, 23, 42, 0.14);
  }}
  .wb-key {{
    font-family: "Aref Ruqaa", serif; font-size: {"38px" if is_v else "44px"};
    color: #b91c1c; margin-bottom: 22px; display: inline-block;
  }}
  .wb-bullets {{ display: flex; flex-direction: column; gap: 20px; }}
  .wb-bullet {{
    display: flex; align-items: flex-start; gap: 16px;
    font-size: {"30px" if is_v else "34px"}; font-weight: 700; line-height: 1.48; color: #1e293b;
  }}
  .wb-check {{
    flex: 0 0 42px; height: 42px; border-radius: 50%; border: 3.5px solid #0f766e;
    color: #0f766e; font-weight: 900; display: flex; align-items: center; justify-content: center; font-size: 24px;
  }}
  .wb-art-col {{
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 18px;
  }}
  .wb-art-frame {{
    width: {"480px" if is_v else "520px"}; height: {"360px" if is_v else "420px"};
    border: 4px dashed #334155; border-radius: 24px; background: #ffffff;
    display: flex; align-items: center; justify-content: center; overflow: hidden; padding: 18px;
  }}
  .wb-art-frame img {{ width: 100%; height: 100%; object-fit: contain; }}
  .wb-art-frame svg {{ width: 78%; height: 78%; }}
  .wb-note {{
    font-family: "Aref Ruqaa", serif; font-size: {"36px" if is_v else "40px"};
    color: #0f766e; transform: rotate(-3deg);
  }}
"""
    html_parts, js_parts, cues = [], [], []
    for idx, sc in enumerate(scenes):
        cid = f"wb{idx}"
        st, dur = float(sc["start_sec"]), float(sc["duration"])
        is_last = idx == len(scenes) - 1
        exit_t = round(st + max(0.9, dur - 0.4), 2)
        img_fn = assets.get(f"scene_cutout_{idx}") or assets.get(f"scene_photo_{idx}")
        art_inner = f'<img src="./{_esc(img_fn)}" alt=""/>' if img_fn else hfs.pick_studio_icon(sc["headline"], sc["icon"])
        b_html = "".join(
            f'<div class="wb-bullet" id="{cid}_b{bi}"><span class="wb-check">✓</span><span>{_esc(b)}</span></div>'
            for bi, b in enumerate((sc.get("bullets") or [])[:3])
        )
        wb_mode = ("circle", "underline", "highlighter")[idx % 3]
        wb_emph = _kinetic_emphasis_wrap(sc["highlight_phrase"], f"{cid}_em", wb_mode, stroke_color="#dc2626", sweep_bg="rgba(250, 204, 21, 0.48)")
        wb_kicker = f'<div class="wb-kicker" id="{cid}_k">{_esc(sc["kicker"])}</div>' if sc.get("kicker") else '<div></div>'
        wb_stat = f'<div class="wb-num-badge" id="{cid}_n">{_esc(sc["stat_value"])}</div>' if sc.get("stat_value") else ''
        html_parts.append(f"""
  <section class="wb-scene" id="{cid}">
    <div class="wb-top-row">
      {wb_kicker}
      {wb_stat}
    </div>
    <div class="wb-headline-wrap">
      <div class="wb-hl-bar" id="{cid}_hl"></div>
      <h1 class="wb-headline" id="{cid}_h">{_kinetic_words_html(sc["headline"], f"{cid}_hw", accent_color="#b91c1c")}</h1>
    </div>
    <div class="wb-body">
      <div class="wb-sketch-box" id="{cid}_box">
        <div class="wb-key" id="{cid}_key">✎ {wb_emph}</div>
        <div class="wb-bullets">{b_html}</div>
      </div>
      <div class="wb-art-col" id="{cid}_art">
        <div class="wb-art-frame">{art_inner}</div>
        <div class="wb-note">← {_esc(sc["annotation"])}</div>
      </div>
    </div>
  </section>""")
        js_parts.extend([
            f'tl.set("#{cid}", {{ opacity: 1 }}, {st:.2f});',
            f'tl.from("#{cid}_hl", {{ scaleX: 0, duration: 0.50, ease: "power2.out" }}, {st + 0.58:.2f});',
            f'tl.from("#{cid}_box", {{ clipPath: "inset(0 0 100% 0)", duration: 0.62, ease: "power2.out" }}, {st + 0.95:.2f});',
            f'tl.from("#{cid} .wb-bullet", {{ clipPath: "inset(0 0 0 100%)", duration: 0.48, stagger: 0.45, ease: "power2.out" }}, {st + 1.55:.2f});',
            f'tl.from("#{cid}_art", {{ scale: 0.75, opacity: 0, rotation: -5, duration: 0.62, ease: "back.out(1.6)" }}, {st + 1.30:.2f});',
        ])
        _append_kinetic_headline_js(js_parts, cues, f"{cid}_hw", st + 0.14, idx)
        _append_kinetic_emphasis_js(js_parts, cues, f"{cid}_em", wb_mode, st + 1.05)
        if not is_last:
            js_parts.append(f'tl.to("#{cid}", {{ opacity: 0, y: -24, duration: 0.36 }}, {exit_t:.2f});')
        cues.extend([(st + 0.58, "marker"), (st + 0.95, "paper"), (st + 1.55, "pen")])
    return css, "\n".join(html_parts), "\n".join(js_parts), cues


def _render_kinetic_typography(
    scenes: List[Dict[str, Any]],
    is_v: bool,
    assets: Dict[str, str],
) -> Tuple[str, str, str, List[Tuple[float, str]]]:
    """النمط 3: التايبوجرافي الحركي — شاشة كاملة للكلمات الضخمة وتبديل جريء لألوان البوستر بلا بطاقات."""
    palettes = [
        ("#09090b", "#facc15", "#ffffff", "#27272a"),
        ("#facc15", "#09090b", "#18181b", "#eab308"),
        ("#be123c", "#fef08a", "#ffffff", "#9f1239"),
        ("#0f172a", "#38bdf8", "#f8fafc", "#1e293b"),
        ("#fafaf9", "#09090b", "#18181b", "#e7e5e4"),
    ]
    css = f"""
  #root {{ background: #09090b; font-family: "Lalezar", "Cairo", sans-serif; }}
  .kt-scene {{
    position: absolute; inset: 0; opacity: 0; pointer-events: none; overflow: hidden;
    display: flex; flex-direction: column; justify-content: center; align-items: center;
    padding: {"120px 64px" if is_v else "90px 120px"}; text-align: center;
  }}
  .kt-bg-num {{
    position: absolute; font-family: "Cairo", sans-serif; font-weight: 900;
    font-size: {"420px" if is_v else "560px"}; line-height: 1; opacity: 0.08;
    right: -20px; bottom: -60px; pointer-events: none;
  }}
  .kt-kicker {{
    font-family: "Cairo", sans-serif; font-size: {"28px" if is_v else "32px"};
    font-weight: 900; padding: 10px 30px; border-radius: 6px; margin-bottom: 28px;
    letter-spacing: 0.03em;
  }}
  .kt-words {{
    display: flex; flex-wrap: wrap; justify-content: center; gap: 18px 26px;
    max-width: {"940px" if is_v else "1620px"};
  }}
  .kt-word {{
    font-size: {"96px" if is_v else "134px"}; line-height: 1.08; font-weight: 900;
    display: inline-block;
  }}
  .kt-slash-bar {{
    width: {"780px" if is_v else "1120px"}; height: 10px; margin: 38px 0 32px;
    transform-origin: center center;
  }}
  .kt-highlight {{
    font-family: "Cairo", sans-serif; font-size: {"48px" if is_v else "62px"};
    font-weight: 900; padding: 14px 40px; transform: skewX(-6deg);
  }}
  .kt-strip {{
    margin-top: 38px; display: flex; flex-wrap: wrap; justify-content: center; gap: 18px;
  }}
  .kt-chip {{
    font-family: "Cairo", sans-serif; font-size: {"28px" if is_v else "32px"};
    font-weight: 800; padding: 10px 24px; border: 3px solid currentColor;
  }}
"""
    html_parts, js_parts, cues = [], [], []
    for idx, sc in enumerate(scenes):
        cid = f"kt{idx}"
        st, dur = float(sc["start_sec"]), float(sc["duration"])
        is_last = idx == len(scenes) - 1
        exit_t = round(st + max(0.9, dur - 0.36), 2)
        bg, accent, fg, sub = palettes[idx % len(palettes)]
        words = [w for w in sc["headline"].split() if w][:7]
        words_html = "".join(f'<span class="kt-word {cid}_kw" style="color:{accent if wi % 3 == 0 else fg};">{_esc(w)}</span>' for wi, w in enumerate(words))
        chips = "".join(f'<span class="kt-chip" style="color:{fg};">{_esc(b)}</span>' for b in (sc.get("bullets") or [])[:3])
        kt_mode = ("underline", "circle", "highlighter")[idx % 3]
        kt_emph = _kinetic_emphasis_wrap(sc["highlight_phrase"], f"{cid}_em", kt_mode, stroke_color=accent, sweep_bg=accent)
        kicker_html = f'<div class="kt-kicker" id="{cid}_k" style="background:{accent};color:{bg};">{_esc(sc["kicker"])}</div>' if sc.get("kicker") else ""
        html_parts.append(f"""
  <section class="kt-scene" id="{cid}" style="background:{bg};color:{fg};">
    <div class="kt-bg-num" style="color:{fg};">0{idx + 1}</div>
    {kicker_html}
    <div class="kt-words" id="{cid}_w">{words_html}</div>
    <div class="kt-slash-bar" id="{cid}_bar" style="background:{accent};"></div>
    <div class="kt-highlight" id="{cid}_hl" style="color:{bg if kt_mode == 'highlighter' else fg};">{kt_emph}</div>
    <div class="kt-strip" id="{cid}_st">{chips}</div>
  </section>""")
        js_parts.extend([
            f'tl.set("#{cid}", {{ opacity: 1 }}, {st:.2f});',
            f'tl.from("#{cid}", {{ clipPath: "inset(0 100% 0 0)", duration: 0.38, ease: "expo.out" }}, {st:.2f});',
            f'tl.from("#{cid}_w .kt-word", {{ y: -96, scale: 1.38, skewX: -8, opacity: 0, duration: 0.42, stagger: 0.10, ease: "bounce.out" }}, {st + 0.28:.2f});',
            f'tl.to("#{cid}_w", {{ keyframes: [{{ x: -8, rotation: -1.2, duration: 0.05 }}, {{ x: 8, rotation: 1.2, duration: 0.05 }}, {{ x: -4, duration: 0.04 }}, {{ x: 0, rotation: 0, duration: 0.05 }}] }}, {st + 0.72:.2f});',
            f'tl.from("#{cid}_bar", {{ scaleX: 0, duration: 0.36, ease: "expo.out" }}, {st + 1.05:.2f});',
            f'tl.from("#{cid}_st .kt-chip", {{ x: 70, opacity: 0, duration: 0.32, stagger: 0.16, ease: "power3.out" }}, {st + 1.95:.2f});',
        ])
        if kicker_html:
            js_parts.append(f'tl.from("#{cid}_k", {{ y: -40, opacity: 0, duration: 0.30, ease: "expo.out" }}, {st + 0.14:.2f});')
        _append_kinetic_emphasis_js(js_parts, cues, f"{cid}_em", kt_mode, st + 1.32)
        if not is_last:
            js_parts.append(f'tl.to("#{cid}", {{ clipPath: "inset(0 0 0 100%)", duration: 0.34, ease: "expo.in" }}, {exit_t:.2f});')
        cues.extend([(st, "whoosh"), (st + 0.28, "boom"), (st + 0.72, "hit"), (st + 1.95, "tick")])
    return css, "\n".join(html_parts), "\n".join(js_parts), cues


def _render_ui_saas(
    scenes: List[Dict[str, Any]],
    is_v: bool,
    assets: Dict[str, str],
) -> Tuple[str, str, str, List[Tuple[float, str]]]:
    """النمط 10: واجهات وتطبيقات UI/SaaS — نوافذ تطبيق حديثة ومؤشر فأرة يتحرك وينقر على الزر حيًا مع إشعار منبثق."""
    css = f"""
  #root {{
    background: radial-gradient(120% 90% at 20% 10%, #e0e7ff 0%, #f1f5f9 55%, #dbeafe 100%);
    font-family: "IBM Plex Sans Arabic", "Cairo", sans-serif;
    color: #0f172a;
  }}
  .ui-scene {{
    position: absolute; inset: 0; opacity: 0; pointer-events: none;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    padding: {"88px 44px" if is_v else "64px 96px"};
  }}
  .ui-window {{
    width: {"980px" if is_v else "1580px"};
    background: #ffffff; border-radius: 26px;
    border: 1.5px solid rgba(148, 163, 184, 0.35);
    box-shadow: 0 40px 90px rgba(15, 23, 42, 0.18), 0 8px 24px rgba(15, 23, 42, 0.08);
    overflow: hidden; position: relative;
  }}
  .ui-titlebar {{
    height: 62px; background: #f8fafc; border-bottom: 1.5px solid #e2e8f0;
    padding: 0 28px; display: flex; align-items: center; justify-content: space-between;
  }}
  .ui-dots {{ display: flex; gap: 10px; }}
  .ui-dot {{ width: 15px; height: 15px; border-radius: 50%; }}
  .ui-url {{
    background: #ffffff; border: 1px solid #cbd5e1; border-radius: 999px;
    padding: 6px 26px; font-size: 20px; font-weight: 700; color: #475569;
  }}
  .ui-body {{
    padding: {"36px 32px" if is_v else "46px 52px"};
    display: grid; grid-template-columns: {"1fr" if is_v else "1.35fr 0.65fr"}; gap: 36px; align-items: center;
  }}
  .ui-badge {{
    display: inline-flex; align-items: center; gap: 8px; padding: 8px 20px;
    border-radius: 999px; background: #eff6ff; color: #1d4ed8; font-size: 22px; font-weight: 800; margin-bottom: 18px;
  }}
  .ui-h1 {{ font-size: {"46px" if is_v else "56px"}; font-weight: 900; line-height: 1.2; color: #0f172a; margin-bottom: 22px; }}
  .ui-list {{ display: flex; flex-direction: column; gap: 14px; margin-bottom: 28px; }}
  .ui-row {{
    display: flex; align-items: center; gap: 14px; padding: 16px 22px;
    border-radius: 16px; background: #f8fafc; border: 1.5px solid #e2e8f0;
    font-size: {"25px" if is_v else "27px"}; font-weight: 700; color: #1e293b;
  }}
  .ui-row-dot {{ width: 14px; height: 14px; border-radius: 50%; background: #2563eb; flex-shrink: 0; }}
  .ui-cta-wrap {{ position: relative; display: inline-flex; align-items: center; gap: 18px; }}
  .ui-cta {{
    padding: 18px 38px; border-radius: 16px; background: linear-gradient(135deg, #2563eb, #4f46e5);
    color: #ffffff; font-size: 26px; font-weight: 800; box-shadow: 0 14px 30px rgba(37, 99, 235, 0.34);
  }}
  .ui-ripple {{
    position: absolute; left: 50%; top: 50%; width: 30px; height: 30px; margin: -15px 0 0 -15px;
    border-radius: 50%; border: 4px solid #60a5fa; opacity: 0; pointer-events: none;
  }}
  .ui-side {{
    background: #0f172a; color: #f8fafc; border-radius: 22px; padding: 30px;
    display: flex; flex-direction: column; gap: 18px;
  }}
  .ui-metric-val {{ font-size: {"56px" if is_v else "68px"}; font-weight: 900; color: #38bdf8; line-height: 1.1; }}
  .ui-metric-lbl {{ font-size: 22px; color: #cbd5e1; font-weight: 700; }}
  .ui-toast {{
    position: absolute; bottom: 26px; left: 26px;
    background: #064e3b; color: #ecfdf5; border: 1.5px solid #10b981;
    padding: 16px 26px; border-radius: 16px; font-size: 24px; font-weight: 800;
    box-shadow: 0 16px 40px rgba(6, 78, 59, 0.35); z-index: 25;
  }}
  .ui-cursor {{
    position: absolute; width: 42px; height: 42px; z-index: 30; pointer-events: none;
    filter: drop-shadow(0 6px 10px rgba(0,0,0,0.32));
  }}
"""
    html_parts, js_parts, cues = [], [], []
    for idx, sc in enumerate(scenes):
        cid = f"ui{idx}"
        st, dur = float(sc["start_sec"]), float(sc["duration"])
        is_last = idx == len(scenes) - 1
        exit_t = round(st + max(0.9, dur - 0.4), 2)
        rows = "".join(f'<div class="ui-row"><span class="ui-row-dot"></span><span>{_esc(b)}</span></div>' for b in (sc.get("bullets") or [])[:3])
        img_fn = assets.get(f"scene_photo_{idx}") or assets.get(f"scene_cutout_{idx}")
        side_media = f'<img src="./{_esc(img_fn)}" style="width:100%;height:200px;object-fit:cover;border-radius:14px;" alt=""/>' if img_fn else ""
        ui_mode = ("underline", "highlighter", "circle")[idx % 3]
        ui_badge = f'<div class="ui-badge">✦ {_esc(sc["kicker"])}</div>' if sc.get("kicker") else ""
        html_parts.append(f"""
  <section class="ui-scene" id="{cid}">
    <div class="ui-window" id="{cid}_win">
      <div class="ui-titlebar">
        <div class="ui-dots"><span class="ui-dot" style="background:#ef4444"></span><span class="ui-dot" style="background:#f59e0b"></span><span class="ui-dot" style="background:#10b981"></span></div>
        <div class="ui-url">app.almoghni.ai / {_esc(sc["kicker"] or sc["headline"][:24])}</div>
        <div style="font-size:20px;font-weight:800;color:#94a3b8;">0{idx + 1}</div>
      </div>
      <div class="ui-body">
        <div>
          {ui_badge}
          <h1 class="ui-h1">{_kinetic_words_html(sc["headline"], f"{cid}_hw", accent_color="#2563eb")}</h1>
          <div class="ui-list">{rows}</div>
          <div class="ui-cta-wrap">
            <div class="ui-cta" id="{cid}_btn">{_esc(sc["annotation"])} ↗</div>
            <div class="ui-ripple" id="{cid}_rip"></div>
          </div>
        </div>
        <div class="ui-side" id="{cid}_side">
          {side_media}
          <div class="ui-metric-val">{_esc(sc["stat_value"])}</div>
          <div class="ui-metric-lbl">{_esc(sc["stat_label"])}</div>
          <div style="font-size:22px;color:#94a3b8;line-height:1.5;">{_esc(sc["caption"])}</div>
        </div>
      </div>
      <div class="ui-toast" id="{cid}_toast">✓ {_kinetic_emphasis_wrap(sc["highlight_phrase"], f"{cid}_em", ui_mode, stroke_color="#34d399", sweep_bg="rgba(52, 211, 153, 0.28)")}</div>
      <svg class="ui-cursor" id="{cid}_cur" style="right:140px;bottom:80px;" viewBox="0 0 36 36">
        <path d="M5 3 L30 16 L18 19 L14 31 Z" fill="#0f172a" stroke="#ffffff" stroke-width="2.5" stroke-linejoin="round"/>
      </svg>
    </div>
  </section>""")
        t_click = st + min(2.35, dur * 0.40)
        js_parts.extend([
            f'tl.set("#{cid}", {{ opacity: 1 }}, {st:.2f});',
            f'tl.from("#{cid}_win", {{ y: 70, scale: 0.92, opacity: 0, duration: 0.56, ease: "power4.out" }}, {st + 0.08:.2f});',
            f'tl.from("#{cid} .ui-row", {{ x: 40, opacity: 0, duration: 0.36, stagger: 0.24, ease: "power3.out" }}, {st + 0.65:.2f});',
            f'tl.from("#{cid}_side", {{ scale: 0.9, opacity: 0, duration: 0.48, ease: "power3.out" }}, {st + 0.90:.2f});',
            f'tl.fromTo("#{cid}_cur", {{ x: -240, y: 120, opacity: 0 }}, {{ x: 10, y: -42, opacity: 1, duration: 0.85, ease: "power2.inOut" }}, {t_click - 0.85:.2f});',
            f'tl.to("#{cid}_btn", {{ scale: 0.94, duration: 0.12 }}, {t_click:.2f});',
            f'tl.to("#{cid}_btn", {{ scale: 1, duration: 0.18, ease: "back.out(2)" }}, {t_click + 0.12:.2f});',
            f'tl.fromTo("#{cid}_rip", {{ scale: 0.5, opacity: 0.95 }}, {{ scale: 4.5, opacity: 0, duration: 0.55, ease: "power2.out" }}, {t_click + 0.05:.2f});',
            f'tl.from("#{cid}_toast", {{ y: 40, opacity: 0, scale: 0.9, duration: 0.42, ease: "back.out(1.7)" }}, {t_click + 0.28:.2f});',
        ])
        _append_kinetic_headline_js(js_parts, cues, f"{cid}_hw", st + 0.24, idx)
        _append_kinetic_emphasis_js(js_parts, cues, f"{cid}_em", ui_mode, t_click + 0.35)
        if not is_last:
            js_parts.append(f'tl.to("#{cid}_win", {{ y: -40, scale: 0.95, opacity: 0, duration: 0.36 }}, {exit_t:.2f});')
        cues.extend([(st + 0.1, "whoosh"), (t_click, "click"), (t_click + 0.28, "notify")])
    return css, "\n".join(html_parts), "\n".join(js_parts), cues


def _render_generic_bespoke_style(
    motion_style: str,
    scenes: List[Dict[str, Any]],
    is_v: bool,
    assets: Dict[str, str],
) -> Tuple[str, str, str, List[Tuple[float, str]]]:
    """
    محركات مخصّصة متباينة للأنماط الستة الباقية:
      flat_2d | flat_kinetic_mix | minimal | animated_infographics | character_based | motion_3d
    بلا أي أشرطة HUD قديمة أو قوالب بطاقات مكررة!
    """
    st = str(motion_style or "flat_kinetic_mix").strip().lower()
    is_minimal = st == "minimal"
    is_3d = st == "motion_3d"
    is_char = st == "character_based"
    is_info = st == "animated_infographics"
    is_flat = st == "flat_2d"

    if is_minimal:
        bg_css = "background: #f8f8f5; color: #111111; font-family: 'IBM Plex Sans Arabic', 'Cairo', sans-serif;"
        accent, card_bg, fg, muted = "#111111", "#ffffff", "#111111", "#52525b"
    elif is_3d:
        bg_css = "background: radial-gradient(110% 90% at 75% 15%, #312e81 0%, #090d1f 58%, #020617 100%); color: #f8fafc; font-family: 'El Messiri', 'Cairo', sans-serif; perspective: 1400px;"
        accent, card_bg, fg, muted = "#f59e0b", "linear-gradient(145deg, rgba(255,255,255,0.14), rgba(15,23,42,0.72))", "#f8fafc", "#cbd5e1"
    elif is_char:
        bg_css = "background: linear-gradient(180deg, #fff7ed 0%, #ffedd5 68%, #fed7aa 100%); color: #292524; font-family: 'Lemonada', 'Cairo', sans-serif;"
        accent, card_bg, fg, muted = "#ea580c", "#ffffff", "#292524", "#57534e"
    elif is_info:
        bg_css = "background: radial-gradient(120% 90% at 50% 10%, #0c2d48 0%, #061826 78%); color: #f0f9ff; font-family: 'IBM Plex Sans Arabic', 'Cairo', sans-serif;"
        accent, card_bg, fg, muted = "#00d4ff", "rgba(12, 45, 72, 0.88)", "#f0f9ff", "#93c5fd"
    elif is_flat:
        bg_css = "background: #1d4ed8; color: #ffffff; font-family: 'Rubik', 'Cairo', sans-serif;"
        accent, card_bg, fg, muted = "#facc15", "#ffffff", "#0f172a", "#334155"
    else:  # flat_kinetic_mix
        bg_css = "background: #0f172a; color: #f8fafc; font-family: 'Rubik', 'Cairo', sans-serif;"
        accent, card_bg, fg, muted = "#10b981", "#1e293b", "#f8fafc", "#cbd5e1"

    css = f"""
  #root {{ {bg_css} }}
  .bs-scene {{
    position: absolute; inset: 0; opacity: 0; pointer-events: none; overflow: hidden;
    display: grid;
    grid-template-columns: {"1fr" if is_v else ("1.15fr 0.85fr" if not is_minimal else "1fr")};
    align-items: center; gap: {"40px" if is_v else "64px"};
    padding: {"110px 64px" if is_v else ("100px 140px" if is_minimal else "80px 110px")};
  }}
  .bs-copy {{ display: flex; flex-direction: column; gap: 22px; z-index: 5; {"max-width: 1180px; margin: 0 auto; text-align: center; align-items: center;" if is_minimal else ""} }}
  .bs-kicker {{
    display: inline-block; align-self: {"center" if is_minimal else "flex-start"};
    font-size: {"24px" if is_v else "26px"}; font-weight: 800;
    padding: {"6px 0" if is_minimal else "8px 24px"};
    border-radius: {"0" if is_minimal else ("999px" if is_char else "10px")};
    background: {"transparent" if is_minimal else accent};
    color: {accent if is_minimal else ("#09090b" if accent in ("#facc15", "#00d4ff", "#f59e0b", "#10b981") else "#ffffff")};
    {"border-bottom: 2px solid #111111;" if is_minimal else ""}
  }}
  .bs-h1 {{
    font-size: {"58px" if is_v else ("76px" if is_minimal else "68px")};
    font-weight: 900; line-height: 1.18;
    color: {"#fef08a" if is_flat else ("#ffffff" if st in ("motion_3d", "animated_infographics", "flat_kinetic_mix") else fg)};
    {"text-shadow: 6px 6px 0 #0f172a;" if is_flat else ""}
  }}
  .bs-hairline {{
    width: {"320px" if is_minimal else "180px"}; height: {"2px" if is_minimal else "6px"};
    background: {accent}; transform-origin: right center;
  }}
  .bs-hl {{
    font-size: {"32px" if is_v else "38px"}; font-weight: 800; line-height: 1.4;
    padding: {"16px 0" if is_minimal else "18px 28px"};
    border-radius: {"0" if is_minimal else ("28px" if is_char else "16px")};
    background: {"transparent" if is_minimal else card_bg};
    color: {fg};
    {"border: 4px solid #0f172a; box-shadow: 10px 10px 0 #0f172a;" if is_flat else ""}
    {"border: 3px solid #ea580c; box-shadow: 0 10px 0 rgba(234,88,12,0.2);" if is_char else ""}
    {"border: 1.5px solid rgba(255,255,255,0.22); box-shadow: 0 30px 70px rgba(0,0,0,0.55); transform-style: preserve-3d;" if is_3d else ""}
    {"border-right: 6px solid #00d4ff;" if is_info else ""}
  }}
  .bs-bullets {{ display: flex; flex-direction: column; gap: 14px; width: 100%; }}
  .bs-b {{
    font-size: {"26px" if is_v else "28px"}; font-weight: 700; line-height: 1.45;
    padding: {"12px 0" if is_minimal else "16px 24px"};
    border-radius: {"0" if is_minimal else ("22px" if is_char else "14px")};
    background: {"transparent" if is_minimal else card_bg};
    color: {fg};
    {"border-bottom: 1px solid #d4d4d8;" if is_minimal else ""}
    {"border: 3px solid #0f172a; box-shadow: 7px 7px 0 #0f172a;" if is_flat else ""}
    {"border: 2.5px solid #fdba74;" if is_char else ""}
    {"border: 1px solid rgba(255,255,255,0.16);" if is_3d else ""}
    {"border: 1px solid rgba(0,212,255,0.32);" if is_info else ""}
  }}
  .bs-visual {{
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 20px; position: relative;
  }}
  .bs-media-stage {{
    width: {"620px" if is_v else "660px"}; height: {"460px" if is_v else "560px"};
    border-radius: {"36px" if is_char else ("28px" if is_3d else "22px")};
    display: flex; align-items: center; justify-content: center; overflow: hidden; position: relative;
    {"background: #ffffff; border: 4px solid #0f172a; box-shadow: 14px 14px 0 #0f172a;" if is_flat else ""}
    {"background: rgba(255,255,255,0.08); border: 1.5px solid rgba(255,255,255,0.25); box-shadow: 0 36px 80px rgba(0,0,0,0.62); transform-style: preserve-3d;" if is_3d else ""}
    {"background: rgba(0,212,255,0.08); border: 2px solid rgba(0,212,255,0.35);" if is_info else ""}
  }}
  .bs-media-stage img {{ width: 100%; height: 100%; object-fit: {"contain" if is_char else "cover"}; }}
  .bs-stat-ring {{ width: 320px; height: 320px; }}
  .bs-stat-big {{ font-size: 68px; font-weight: 900; color: {accent}; }}
"""
    html_parts, js_parts, cues = [], [], []
    for idx, sc in enumerate(scenes):
        cid = f"bs{idx}"
        st_t, dur = float(sc["start_sec"]), float(sc["duration"])
        is_last = idx == len(scenes) - 1
        exit_t = round(st_t + max(0.9, dur - 0.38), 2)
        img_fn = assets.get(f"scene_cutout_{idx}") or assets.get(f"scene_photo_{idx}")

        if img_fn:
            visual_inner = f'<img src="./{_esc(img_fn)}" alt=""/>'
        elif is_char:
            visual_inner = _character_illustrator_svg(idx)
        elif is_info:
            pct = 62 + ((idx * 11) % 34)
            dash = round(565 * (1 - pct / 100.0), 1)
            visual_inner = f"""<div style="display:flex;flex-direction:column;align-items:center;gap:14px;">
              <svg class="bs-stat-ring" viewBox="0 0 220 220">
                <circle cx="110" cy="110" r="90" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="18"/>
                <circle id="{cid}_rg" cx="110" cy="110" r="90" fill="none" stroke="{accent}" stroke-width="18" stroke-linecap="round"
                        transform="rotate(-90 110 110)" stroke-dasharray="565" stroke-dashoffset="565" data-target="{dash}"/>
                <text x="110" y="118" text-anchor="middle" fill="#ffffff" font-size="38" font-weight="900">{_esc(sc["stat_value"])}</text>
              </svg>
              <div style="font-size:28px;font-weight:800;color:{accent};">{_esc(sc["stat_label"])}</div>
            </div>"""
        else:
            visual_inner = f'<div style="width:240px;height:240px;">{hfs.pick_studio_icon(sc["headline"], sc["icon"])}</div>'

        bullets_html = "".join(f'<div class="bs-b">{_esc(b)}</div>' for b in (sc.get("bullets") or [])[:3])
        visual_block = "" if is_minimal and not img_fn else f"""
    <div class="bs-visual" id="{cid}_vis">
      <div class="bs-media-stage">{visual_inner}</div>
      <div style="font-size:24px;font-weight:800;opacity:0.85;">{_esc(sc["caption"])}</div>
    </div>"""

        bs_mode = ("highlighter", "underline", "circle")[idx % 3]
        bs_emph = _kinetic_emphasis_wrap(
            sc["highlight_phrase"],
            f"{cid}_em",
            bs_mode,
            stroke_color=accent,
            sweep_bg="rgba(250, 204, 21, 0.32)" if accent != "#111111" else "rgba(250, 204, 21, 0.45)",
        )
        kicker_blk = f'<div class="bs-kicker" id="{cid}_k">{_esc(sc["kicker"])}</div>' if sc.get("kicker") else ""
        html_parts.append(f"""
  <section class="bs-scene" id="{cid}">
    <div class="bs-copy">
      {kicker_blk}
      <h1 class="bs-h1" id="{cid}_h">{_kinetic_words_html(sc["headline"], f"{cid}_hw", accent_color=accent if not is_flat else "#ffffff")}</h1>
      <div class="bs-hairline" id="{cid}_ln"></div>
      <div class="bs-hl" id="{cid}_hl">{bs_emph}</div>
      <div class="bs-bullets" id="{cid}_bl">{bullets_html}</div>
    </div>
    {visual_block}
  </section>""")

        anim = msa.get_style_gsap_profile(st)
        js_parts.extend([
            f'tl.set("#{cid}", {{ opacity: 1 }}, {st_t:.2f});',
            f'tl.from("#{cid}_ln", {{ scaleX: 0, duration: 0.48, ease: "power2.out" }}, {st_t + 0.45:.2f});',
            f'tl.from("#{cid}_bl .bs-b", {{ y: 30, opacity: 0, duration: 0.38, stagger: 0.24, ease: "power3.out" }}, {st_t + 1.20:.2f});',
        ])
        if kicker_blk:
            js_parts.append(f'tl.from("#{cid}_k", {{ y: -24, opacity: 0, duration: 0.32, ease: "power3.out" }}, {st_t + 0.06:.2f});')
        _append_kinetic_headline_js(js_parts, cues, f"{cid}_hw", st_t + 0.14, idx)
        _append_kinetic_emphasis_js(js_parts, cues, f"{cid}_em", bs_mode, st_t + 0.68)
        if visual_block:
            if is_3d:
                js_parts.append(f'tl.from("#{cid}_vis", {{ rotationY: -26, rotationX: 16, z: -180, opacity: 0, transformPerspective: 1200, duration: 0.85, ease: "power3.out" }}, {st_t + 0.40:.2f});')
            elif is_char:
                js_parts.append(f'tl.from("#{cid}_vis", {{ y: 90, scale: 0.72, opacity: 0, duration: 0.72, ease: "back.out(2.0)" }}, {st_t + 0.35:.2f});')
                js_parts.append(f'tl.to("#{cid}_vis", {{ y: -14, duration: {max(1.2, dur - 1.2):.2f}, ease: "sine.inOut" }}, {st_t + 1.05:.2f});')
            else:
                js_parts.append(f'tl.from("#{cid}_vis", {{ scale: 0.82, opacity: 0, duration: 0.65, ease: "back.out(1.6)" }}, {st_t + 0.40:.2f});')
            if is_info and not img_fn:
                pct = 62 + ((idx * 11) % 34)
                dash = round(565 * (1 - pct / 100.0), 1)
                js_parts.append(f'tl.to("#{cid}_rg", {{ attr: {{ "stroke-dashoffset": {dash} }}, duration: 1.1, ease: "power2.out" }}, {st_t + 0.75:.2f});')
        if not is_last:
            js_parts.append(f'tl.to("#{cid}", {anim["exit_to"]}, {exit_t:.2f});')
        cues.extend([(st_t + 0.10, "whoosh"), (st_t + 0.65, "pop"), (st_t + 1.15, "sparkle")])

    return css, "\n".join(html_parts), "\n".join(js_parts), cues


def _split_narration_captions(narration: str, max_words: int = 12) -> List[str]:
    """تقسيم التعليق الصوتي العربي إلى شرائح ترجمة متوازنة ومضبوطة الطول لتتزامن مع الصوت أسفل الشاشة."""
    txt = re.sub(r"\s+", " ", str(narration or "")).strip()
    if not txt:
        return []
    raw_clauses = [c.strip() for c in re.split(r"(?<=[.،؛؟!:…])\s+", txt) if c.strip()]
    chunks: List[str] = []
    cur_words: List[str] = []
    for clause in raw_clauses:
        words = clause.split()
        if not words:
            continue
        if len(words) > max_words:
            if cur_words:
                chunks.append(" ".join(cur_words))
                cur_words = []
            step = max(6, max_words)
            for i in range(0, len(words), step):
                part = words[i : i + step]
                if len(part) <= 3 and chunks:
                    chunks[-1] = f"{chunks[-1]} {' '.join(part)}"
                else:
                    chunks.append(" ".join(part))
        elif len(cur_words) + len(words) <= max_words:
            cur_words.extend(words)
        else:
            if cur_words:
                chunks.append(" ".join(cur_words))
            cur_words = list(words)
    if cur_words:
        if len(cur_words) <= 3 and chunks:
            chunks[-1] = f"{chunks[-1]} {' '.join(cur_words)}"
        else:
            chunks.append(" ".join(cur_words))
    return chunks[:6]


# =============================================================================
# 4.5) مجموعة المؤثرات الحركية والصوتية الموحدة للكتابة (لجميع أنواع الموشن)
#      السقوط والارتداد · الاهتزاز · سرعة الظهور · تكبير الخط · التظليل الحي · الخط السفلي · الدائرة الحية
# =============================================================================
_KINETIC_EMPHASIS_CSS = """
  .kfx-word { display: inline-block; margin-inline: 0.14em; will-change: transform, opacity; }
  .kfx-word-pop { color: #f5c451; }
  .kfx-emph-wrap { position: relative; display: inline-block; padding: 6px 18px; }
  .kfx-emph-txt { position: relative; z-index: 2; }
  .kfx-hl-sweep {
    position: absolute; inset: 4px -6px; z-index: 1; border-radius: 8px;
    transform-origin: right center; pointer-events: none;
  }
  .kfx-ul-svg {
    position: absolute; left: -6px; right: -6px; bottom: -10px;
    width: calc(100% + 12px); height: 22px; overflow: visible;
    pointer-events: none; z-index: 3;
  }
  .kfx-circ-svg {
    position: absolute; inset: -16px -26px;
    width: calc(100% + 52px); height: calc(100% + 32px);
    overflow: visible; pointer-events: none; z-index: 3;
  }
"""


def _kinetic_words_html(text: str, cls_prefix: str, accent_color: str = "") -> str:
    """تقسيم العنوان إلى كلمات مستقلة للحركة الحية (سقوط/سرعة ظهور/تكبير الكلمة الجوهرية)."""
    words = [w for w in str(text or "").split() if w]
    if not words:
        return ""
    # اختيار الكلمة المحورية (الأطول في النصف الثاني أو الأخيرة) لتكبيرها حركيًا
    focal_i = max(range(len(words)), key=lambda i: (len(words[i]), i))
    parts: List[str] = []
    for wi, w in enumerate(words):
        extra_cls = f" {cls_prefix}-focal" if wi == focal_i else ""
        style_attr = f' style="color:{accent_color};"' if (wi == focal_i and accent_color) else ""
        parts.append(f'<span class="kfx-word {cls_prefix}-w{extra_cls}"{style_attr}>{_esc(w)}</span>')
    return " ".join(parts)


def _kinetic_emphasis_wrap(
    text: str,
    uid: str,
    mode: str,
    stroke_color: str = "#f5c451",
    sweep_bg: str = "rgba(245, 196, 81, 0.34)",
) -> str:
    """
    تغليف العبارة المفتاحية بمؤثر إبراز حي واحد من ثلاثة (بلا صندوق جامد):
      - 'highlighter' : شريط تظليل ماركر حي يمتد خلف الكلمة
      - 'underline'   : خط SVG يدوي يُرسم حيًا تحت الكلمة
      - 'circle'      : دائرة SVG يدوية تُرسم حيًا حول الكلمة
    """
    esc_t = _esc(text)
    if mode == "highlighter":
        fx = f'<span class="kfx-hl-sweep" id="{uid}_fx" style="background:{sweep_bg};"></span>'
    elif mode == "underline":
        fx = (
            f'<svg class="kfx-ul-svg" viewBox="0 0 360 24" preserveAspectRatio="none">'
            f'<path id="{uid}_fx" d="M 352 14 C 270 6, 170 20, 8 11" '
            f'fill="none" stroke="{stroke_color}" stroke-width="6.5" stroke-linecap="round" '
            f'stroke-dasharray="420" stroke-dashoffset="420"/>'
            f'</svg>'
        )
    else:  # circle
        fx = (
            f'<svg class="kfx-circ-svg" viewBox="0 0 420 120" preserveAspectRatio="none">'
            f'<path id="{uid}_fx" d="M 386 24 C 312 4, 102 6, 32 30 C -4 44, -2 86, 48 102 '
            f'C 138 118, 322 116, 386 90 C 424 74, 420 34, 358 18" '
            f'fill="none" stroke="{stroke_color}" stroke-width="5.5" stroke-linecap="round" '
            f'stroke-dasharray="1160" stroke-dashoffset="1160"/>'
            f'</svg>'
        )
    return f'<span class="kfx-emph-wrap" id="{uid}_wrap">{fx}<span class="kfx-emph-txt">{esc_t}</span></span>'


def _append_kinetic_headline_js(
    js_lines: List[str],
    cues: List[Tuple[float, str]],
    cls_prefix: str,
    t0: float,
    variant_idx: int,
) -> None:
    """
    توليد حركة GSAP + مؤثرات صوتية متزامنة لكلمات العنوان:
      0: سقوط مع ارتداد (Gravity Drop & Slam Bounce + boom) + اهتزاز خفيف
      1: سرعة ظهور متتابع خاطفة (Snappy Rapid Pop + tick) + تكبير الكلمة المحورية (chime)
      2: سقوط حاد مع اهتزاز وتكبير الكلمة المحورية (Slam + Shake + Scale Punch + hit/sparkle)
    """
    v = variant_idx % 3
    if v == 0:
        js_lines.append(
            f'tl.fromTo(".{cls_prefix}-w", {{ y: -88, scale: 1.24, opacity: 0 }}, '
            f'{{ y: 0, scale: 1, opacity: 1, duration: 0.48, stagger: 0.09, ease: "bounce.out" }}, {t0:.2f});'
        )
        js_lines.append(
            f'tl.to(".{cls_prefix}-w", {{ keyframes: [{{ x: -6, rotation: -1.1, duration: 0.05 }}, '
            f'{{ x: 6, rotation: 1.1, duration: 0.05 }}, {{ x: -3, rotation: -0.5, duration: 0.04 }}, '
            f'{{ x: 0, rotation: 0, duration: 0.05 }}] }}, {t0 + 0.44:.2f});'
        )
        cues.extend([(t0, "boom"), (t0 + 0.44, "hit")])
    elif v == 1:
        js_lines.append(
            f'tl.fromTo(".{cls_prefix}-w", {{ y: 34, scale: 0.72, opacity: 0 }}, '
            f'{{ y: 0, scale: 1, opacity: 1, duration: 0.24, stagger: 0.08, ease: "power4.out" }}, {t0:.2f});'
        )
        js_lines.append(
            f'tl.to(".{cls_prefix}-focal", {{ keyframes: [{{ scale: 1.18, duration: 0.16, ease: "back.out(2.2)" }}, '
            f'{{ scale: 1.05, duration: 0.18, ease: "power2.out" }}] }}, {t0 + 0.52:.2f});'
        )
        cues.extend([(t0, "tick"), (t0 + 0.24, "pop"), (t0 + 0.52, "chime")])
    else:
        js_lines.append(
            f'tl.fromTo(".{cls_prefix}-w", {{ y: -62, scale: 1.32, opacity: 0 }}, '
            f'{{ y: 0, scale: 1, opacity: 1, duration: 0.34, stagger: 0.08, ease: "back.out(1.7)" }}, {t0:.2f});'
        )
        js_lines.append(
            f'tl.to(".{cls_prefix}-focal", {{ keyframes: [{{ scale: 1.22, x: -5, duration: 0.10 }}, '
            f'{{ scale: 1.16, x: 5, duration: 0.08 }}, {{ scale: 1.06, x: 0, duration: 0.14 }}] }}, {t0 + 0.48:.2f});'
        )
        cues.extend([(t0, "hit"), (t0 + 0.48, "sparkle")])


def _append_kinetic_emphasis_js(
    js_lines: List[str],
    cues: List[Tuple[float, str]],
    uid: str,
    mode: str,
    t0: float,
) -> None:
    """توليد حركة التظليل الحي أو رسم الخط السفلي أو رسم الدائرة حول الكلمة المهمة مع الصوت المطابق."""
    js_lines.append(
        f'tl.fromTo("#{uid}_wrap", {{ y: 20, scale: 0.92, opacity: 0 }}, '
        f'{{ y: 0, scale: 1, opacity: 1, duration: 0.36, ease: "back.out(1.5)" }}, {t0:.2f});'
    )
    if mode == "highlighter":
        js_lines.append(
            f'tl.fromTo("#{uid}_fx", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.46, ease: "power3.out" }}, {t0 + 0.22:.2f});'
        )
        cues.append((t0 + 0.20, "marker"))
    elif mode == "underline":
        js_lines.append(
            f'tl.to("#{uid}_fx", {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 0.56, ease: "power2.inOut" }}, {t0 + 0.22:.2f});'
        )
        cues.append((t0 + 0.20, "pen"))
    else:  # circle
        js_lines.append(
            f'tl.to("#{uid}_fx", {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 0.72, ease: "power2.inOut" }}, {t0 + 0.24:.2f});'
        )
        js_lines.append(
            f'tl.to("#{uid}_wrap", {{ keyframes: [{{ scale: 1.08, duration: 0.14 }}, {{ scale: 1.0, duration: 0.18 }}] }}, {t0 + 0.88:.2f});'
        )
        cues.extend([(t0 + 0.24, "marker"), (t0 + 0.88, "sparkle")])


def _render_cinematic_video_bg(
    scenes: List[Dict[str, Any]],
    is_v: bool,
    assets_map: Dict[str, str],
    *,
    project_title: str = "",
    discipline: str = "",
) -> Tuple[str, str, str, List[Tuple[float, str]]]:
    """
    محرك إخراج وثائقي سينمائي بخلفية فيديوهات صامتة مع **كتابة عربية حرة تمامًا بلا أي حاويات أو خلفيات بطاقات**،
    مصحوبة بكامل المؤثرات الحركية والصوتية للكتابة (سقوط وارتداد، اهتزاز، سرعة ظهور، تكبير، تظليل حي، خط سفلي، دائرة حية)
    وترجمة عربية حرة متزامنة أسفل الشاشة — وبلا أي تسمية لـ«الفصل/المشهد/المحور».
    """
    total_dur = max(4.0, float(scenes[-1]["end_sec"]) if scenes else 8.0)
    emph_modes = ("underline", "highlighter", "circle")

    css = f"""
  {_KINETIC_EMPHASIS_CSS}
  .cvb-progress-rail {{
    position: absolute; top: 0; left: 0; right: 0; height: 4px;
    background: rgba(255,255,255,0.10); z-index: 60; pointer-events: none;
  }}
  .cvb-progress-fill {{
    height: 100%; width: 0%;
    background: linear-gradient(90deg, #f5c451, #fbbf24, #38bdf8);
    box-shadow: 0 0 12px rgba(245,196,81,0.75);
  }}
  .cvb-scene {{
    position: absolute; inset: 0; overflow: hidden; opacity: 0;
    background: #060911; color: #ffffff; direction: rtl;
    font-family: "Cairo", "IBM Plex Sans Arabic", sans-serif;
  }}
  .cvb-video {{
    position: absolute; inset: 0; width: 100%; height: 100%;
    object-fit: cover; pointer-events: none; z-index: 0;
    filter: contrast(1.06) saturate(0.97) brightness(0.90);
  }}
  .cvb-fallback-bg {{
    position: absolute; inset: 0; z-index: 0;
    background: radial-gradient(circle at 28% 30%, #1f2937 0%, #0b0f19 52%, #05070c 100%);
  }}
  /* تدرّج سينمائي ناعم جدًا فقط لوضوح الحروف الحرة مع إبقاء الفيديو الصامت واضحًا بكامل الإطار */
  .cvb-scrim {{
    position: absolute; inset: 0; z-index: 1; pointer-events: none;
  }}
  .cvb-scrim-hero {{
    background: radial-gradient(ellipse at 50% 48%, rgba(4,7,14,0.34) 0%, rgba(4,7,14,0.72) 100%);
  }}
  .cvb-scrim-side {{
    background: linear-gradient(270deg, rgba(4,7,14,0.72) 0%, rgba(4,7,14,0.36) 52%, rgba(4,7,14,0.10) 100%);
  }}
  .cvb-scrim-dock {{
    background: linear-gradient(180deg, rgba(4,7,14,0.10) 0%, rgba(4,7,14,0.22) 45%, rgba(4,7,14,0.78) 100%);
  }}

  .cvb-stage {{
    position: relative; z-index: 2; width: 100%; height: 100%;
    padding: {"96px 54px 156px" if is_v else "76px 86px 138px"};
    display: flex; flex-direction: column; direction: rtl;
  }}
  .cvb-stage-hero {{ justify-content: center; align-items: center; text-align: center; }}
  .cvb-stage-side {{ justify-content: center; align-items: flex-start; text-align: right; }}
  .cvb-stage-dock {{ justify-content: flex-end; align-items: flex-start; text-align: right; }}

  /* كتابة حرة تمامًا فوق الفيديو بلا أي حاوية أو خلفية أو حدود! */
  .cvb-free {{
    position: relative; direction: rtl;
    background: none; border: none; box-shadow: none; padding: 0;
    display: flex; flex-direction: column; gap: {"20px" if is_v else "20px"};
  }}
  .cvb-free-hero {{
    width: {"100%" if is_v else "min(1380px, 86%)"};
    align-items: center; text-align: center;
  }}
  .cvb-free-side {{
    width: {"100%" if is_v else "min(1060px, 60%)"};
    align-items: flex-start; text-align: right;
  }}
  .cvb-free-dock {{
    width: {"100%" if is_v else "min(1680px, 94%)"};
    display: grid;
    grid-template-columns: {"1fr" if is_v else "1.12fr 0.88fr"};
    gap: {"20px" if is_v else "48px"};
    align-items: end;
    text-align: right;
  }}
  .cvb-dock-col {{
    display: flex; flex-direction: column; align-items: flex-start; gap: 16px;
  }}

  .cvb-kicker {{
    font-family: "Cairo", "IBM Plex Sans Arabic", sans-serif;
    font-size: {"28px" if is_v else "27px"}; font-weight: 900;
    color: #f5c451; letter-spacing: 0.02em;
    text-shadow: 0 4px 18px rgba(0,0,0,0.95), 0 1px 4px rgba(0,0,0,1);
  }}
  .cvb-accent-rule {{
    width: {"130px" if is_v else "140px"}; height: 4px; border-radius: 99px;
    background: linear-gradient(90deg, #f5c451, #fb923c);
    box-shadow: 0 0 18px rgba(245,196,81,0.75);
    transform-origin: right center;
  }}
  .cvb-free-hero .cvb-accent-rule {{ transform-origin: center; }}

  .cvb-headline {{
    font-family: "Amiri", "Cairo", serif;
    font-size: {"66px" if is_v else "76px"}; font-weight: 700; line-height: 1.24;
    color: #fffdf8;
    text-shadow: 0 8px 34px rgba(0,0,0,0.94), 0 3px 10px rgba(0,0,0,0.98), 0 0 2px rgba(0,0,0,1);
  }}
  .cvb-free-dock .cvb-headline {{
    font-size: {"56px" if is_v else "62px"};
  }}

  .cvb-highlight {{
    font-family: "Cairo", "IBM Plex Sans Arabic", sans-serif;
    font-size: {"34px" if is_v else "36px"}; font-weight: 900; line-height: 1.48;
    color: #fef08a;
    text-shadow: 0 5px 24px rgba(0,0,0,0.95), 0 2px 6px rgba(0,0,0,1);
  }}

  .cvb-bullets {{
    list-style: none; width: 100%;
    display: flex; flex-direction: column; gap: {"14px" if is_v else "14px"};
    margin-top: 4px;
  }}
  .cvb-free-hero .cvb-bullets {{
    display: flex; flex-direction: row; flex-wrap: wrap; justify-content: center;
    gap: {"14px 28px" if is_v else "16px 40px"};
  }}
  .cvb-bullets li {{
    display: inline-flex; align-items: baseline; gap: 12px;
    background: none; border: none; padding: 0;
    font-size: {"29px" if is_v else "30px"}; font-weight: 800; line-height: 1.45;
    color: #f8fafc;
    text-shadow: 0 4px 22px rgba(0,0,0,0.96), 0 2px 5px rgba(0,0,0,1);
  }}
  .cvb-dash {{
    color: #f5c451; font-weight: 900; font-size: {"30px" if is_v else "32px"};
    text-shadow: 0 0 14px rgba(245,196,81,0.75);
    flex: 0 0 auto;
  }}

  .cvb-stat {{
    display: inline-flex; align-items: baseline; gap: 14px;
    background: none; border: none; padding: 0;
  }}
  .cvb-stat-val {{
    font-size: {"54px" if is_v else "60px"}; font-weight: 900; color: #f5c451;
    text-shadow: 0 6px 26px rgba(0,0,0,0.95), 0 0 22px rgba(245,196,81,0.45);
  }}
  .cvb-stat-lbl {{
    font-size: {"26px" if is_v else "26px"}; font-weight: 800; color: #f1f5f9;
    text-shadow: 0 4px 18px rgba(0,0,0,0.96);
  }}

  /* ترجمة عربية حرة متزامنة أسفل الشاشة بلا أي صندوق أو خلفية ثقيلة */
  .cvb-caption-dock {{
    position: absolute; bottom: {"26px" if is_v else "20px"}; left: {"36px" if is_v else "72px"}; right: {"36px" if is_v else "72px"};
    z-index: 55; height: {"96px" if is_v else "84px"};
    display: flex; align-items: center; justify-content: center;
    pointer-events: none; direction: rtl;
  }}
  .cvb-caption-pill {{
    position: absolute; opacity: 0;
    max-width: 96%; padding: 4px 12px;
    background: none; border: none; box-shadow: none;
    font-family: "Cairo", "IBM Plex Sans Arabic", sans-serif;
    font-size: {"28px" if is_v else "30px"}; font-weight: 900; line-height: 1.45;
    color: #ffffff; text-align: center;
    text-shadow: 0 4px 18px rgba(0,0,0,0.98), 0 2px 5px rgba(0,0,0,1), 0 0 28px rgba(0,0,0,0.88);
  }}
"""
    sections: List[str] = []
    sub_pills: List[str] = []
    js_lines: List[str] = [
        f'tl.to("#cvbProgFill", {{ width: "100%", duration: {total_dur:.2f}, ease: "none" }}, 0);'
    ]
    cues: List[Tuple[float, str]] = []
    sub_counter = 0

    for idx, sc in enumerate(scenes):
        st = float(sc.get("start_sec") or 0.0)
        dur = max(4.0, float(sc.get("duration") or 8.0))
        is_first = idx == 0
        is_last = idx == len(scenes) - 1

        if is_first or is_last:
            comp = "hero"
        elif idx % 2 == 1:
            comp = "side"
        else:
            comp = "dock"

        vid_src = assets_map.get(f"scene_video_{idx}") or assets_map.get("scene_video_0") or ""
        if vid_src:
            bg_html = (
                f'<video class="cvb-video" src="./{_esc(vid_src)}" '
                f'data-start="{st:.2f}" data-duration="{dur:.2f}" '
                f'muted playsinline loop preload="auto"></video>'
            )
        else:
            bg_html = '<div class="cvb-fallback-bg"></div>'

        # تنظيف كامل لأي تسمية ميتا («الفصل/المشهد/المحور/الجزء») — نعرض فقط وسمًا موضوعيًا حقيقيًا إن وُجد!
        kicker_txt = msa.strip_meta_scene_labels(str(sc.get("kicker") or ""), fallback="")
        headline_txt = msa.strip_meta_scene_labels(
            str(sc.get("headline") or sc.get("title_ar") or sc.get("heading") or ""),
            fallback=project_title,
        )
        highlight_txt = msa.strip_meta_scene_labels(
            str(sc.get("highlight_phrase") or sc.get("onscreen_text_ar") or sc.get("subline") or ""),
            fallback="",
        )
        if highlight_txt and headline_txt and re.sub(r"\s+", " ", highlight_txt) == re.sub(r"\s+", " ", headline_txt):
            highlight_txt = ""

        raw_bullets = [
            msa.strip_meta_scene_labels(str(b), fallback="")
            for b in (sc.get("bullets") or [])
        ]
        raw_bullets = [b for b in raw_bullets if b][:4]
        bullets_li = "".join(
            f'<li class="cvb-b-{idx}"><span class="cvb-dash">◆</span><span>{_esc(b)}</span></li>'
            for b in raw_bullets
        )
        bullets_block = f'<ul class="cvb-bullets">{bullets_li}</ul>' if bullets_li else ""

        stat_html = ""
        if sc.get("stat_value"):
            stat_lbl_clean = msa.strip_meta_scene_labels(str(sc.get("stat_label") or ""), fallback="")
            stat_html = (
                f'<div class="cvb-stat cvb-s-{idx}">'
                f'<span class="cvb-stat-val">{_esc(sc.get("stat_value"))}</span>'
                f'<span class="cvb-stat-lbl">{_esc(stat_lbl_clean)}</span>'
                f'</div>'
            )

        emph_mode = emph_modes[idx % len(emph_modes)]
        emph_uid = f"cvbEm_{idx}"
        kicker_block = f'<div class="cvb-kicker cvb-k-{idx}">{_esc(kicker_txt)}</div>' if kicker_txt else ""
        words_html = _kinetic_words_html(headline_txt, f"cvbH_{idx}", accent_color="#f5c451")
        highlight_block = (
            f'<div class="cvb-highlight">{_kinetic_emphasis_wrap(highlight_txt, emph_uid, emph_mode, stroke_color="#f5c451", sweep_bg="rgba(245, 196, 81, 0.34)")}</div>'
            if highlight_txt else ""
        )
        header_block = (
            f'{kicker_block}'
            f'<div class="cvb-accent-rule cvb-r-{idx}"></div>'
            f'<h1 class="cvb-headline">{words_html}</h1>'
            f'{highlight_block}'
        )

        if comp == "dock" and bullets_block:
            free_inner = (
                f'<div class="cvb-dock-col">{header_block}</div>'
                f'<div class="cvb-dock-col">{bullets_block}{stat_html}</div>'
            )
        else:
            free_inner = f"{header_block}{bullets_block}{stat_html}"

        sections.append(f"""
<section class="cvb-scene" id="sc_{idx}">
  {bg_html}
  <div class="cvb-scrim cvb-scrim-{comp}"></div>
  <div class="cvb-stage cvb-stage-{comp}">
    <div class="cvb-free cvb-free-{comp}">
      {free_inner}
    </div>
  </div>
</section>""")

        # شرائح الترجمة الحرة المتزامنة من التعليق الصوتي الكامل لكل مشهد
        narr_txt = str(sc.get("narration") or sc.get("narration_ar") or "").strip()
        cap_chunks = _split_narration_captions(narr_txt, max_words=11 if is_v else 14)
        if cap_chunks:
            weights = [max(4, len(c.split())) for c in cap_chunks]
            w_sum = float(sum(weights)) or 1.0
            usable_dur = max(1.8, dur - 0.35)
            c_cursor = st + 0.12
            for ci, c_txt in enumerate(cap_chunks):
                c_dur = max(1.2, usable_dur * (weights[ci] / w_sum))
                c_end = min(st + dur - 0.12, c_cursor + c_dur)
                sid = f"cvbCap_{sub_counter}"
                sub_counter += 1
                sub_pills.append(f'<div class="cvb-caption-pill" id="{sid}">{_esc(c_txt)}</div>')
                js_lines.append(
                    f'tl.fromTo("#{sid}", {{ y: 12, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.22, ease: "power2.out" }}, {c_cursor:.2f});'
                )
                js_lines.append(
                    f'tl.to("#{sid}", {{ opacity: 0, duration: 0.18, ease: "power1.in" }}, {max(c_cursor + 0.35, c_end - 0.18):.2f});'
                )
                c_cursor = c_end

        n_b = len(raw_bullets)
        b_stagger = min(1.25, max(0.32, (dur - 2.4) / max(1, n_b))) if n_b > 1 else 0.32

        js_lines.append(f'tl.set("#sc_{idx}", {{ opacity: 1, zIndex: {10 + idx} }}, {st:.2f});')
        js_lines.append(f'tl.fromTo("#sc_{idx}", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.45, ease: "power2.out" }}, {st:.2f});')
        if kicker_txt:
            js_lines.append(
                f'tl.fromTo(".cvb-k-{idx}", {{ y: -22, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.30, ease: "power3.out" }}, {st + 0.10:.2f});'
            )
        js_lines.append(
            f'tl.fromTo(".cvb-r-{idx}", {{ scaleX: 0, opacity: 0 }}, {{ scaleX: 1, opacity: 1, duration: 0.40, ease: "expo.out" }}, {st + 0.16:.2f});'
        )
        # المؤثرات الحركية والصوتية للعنوان: سقوط وارتداد / اهتزاز / سرعة ظهور / تكبير الكلمة المحورية
        _append_kinetic_headline_js(js_lines, cues, f"cvbH_{idx}", st + 0.22, idx)
        # المؤثر الحي للعبارة المفتاحية: خط سفلي حي / تظليل ماركر حي / دائرة يدوية حية
        if highlight_txt:
            _append_kinetic_emphasis_js(js_lines, cues, emph_uid, emph_mode, st + 0.78)
        if bullets_li:
            js_lines.append(
                f'tl.fromTo(".cvb-b-{idx}", {{ x: 32, y: 12, opacity: 0 }}, '
                f'{{ x: 0, y: 0, opacity: 1, duration: 0.34, stagger: {b_stagger:.2f}, ease: "power3.out" }}, {st + 1.18:.2f});'
            )
            cues.append((st + 1.18, "pop"))
        if stat_html:
            js_lines.append(
                f'tl.fromTo(".cvb-s-{idx}", {{ scale: 1.55, opacity: 0 }}, '
                f'{{ scale: 1, opacity: 1, duration: 0.44, ease: "back.out(1.8)" }}, {st + 1.48:.2f});'
            )
            cues.append((st + 1.48, "chime"))
        if not is_last:
            out_t = max(st + 1.0, st + dur - 0.38)
            js_lines.append(f'tl.to("#sc_{idx}", {{ opacity: 0, duration: 0.38, ease: "power2.inOut" }}, {out_t:.2f});\n')

    chrome_html = (
        '<div class="cvb-progress-rail"><div class="cvb-progress-fill" id="cvbProgFill"></div></div>'
        + "\n".join(sections)
        + (f'<div class="cvb-caption-dock">{"".join(sub_pills)}</div>' if sub_pills else "")
    )
    js_lines.append(f'tl.to({{}}, {{ duration: 0.01 }}, {total_dur:.2f});\n')
    return css, chrome_html, "\n".join(js_lines), cues


# =============================================================================
# 6) بناء المشروع الكامل (index.html + preview.html + sfx.wav + gsap.min.js)
# =============================================================================
_CORE_STUDIO_FONTS: Tuple[str, ...] = (
    "Cairo", "Amiri", "Aref Ruqaa", "Lalezar",
    "Rubik", "IBM Plex Sans Arabic", "Lemonada", "El Messiri",
)
_ALL_LOCAL_FONT_FAMILIES: Tuple[str, ...] = (
    "Amiri", "Amiri Quran", "Noto Naskh Arabic", "Noto Sans Arabic", "Noto Kufi Arabic",
    "Scheherazade New", "Lateef", "Markazi Text", "Aref Ruqaa", "Mirza", "Cairo",
    "Tajawal", "Almarai", "IBM Plex Sans Arabic", "Readex Pro", "El Messiri",
    "Changa", "Mada", "Harmattan", "Kufam", "Reem Kufi", "Lemonada", "Rubik",
    "Lalezar", "Rakkas", "Katibeh", "Inter",
)


def _select_font_families(html_hint: str = "", extra_families: Optional[Iterable[str]] = None) -> List[str]:
    """تحديد عائلات الخطوط المحلية المستخدمة فعليًا في المشروع مع إبقاء Cairo وAmiri دائمًا."""
    selected: List[str] = []
    seen = set()

    def _add(name: str) -> None:
        key = name.strip().lower()
        if key and key not in seen:
            seen.add(key)
            selected.append(name.strip())

    for core in ("Cairo", "Amiri"):
        _add(core)
    if extra_families:
        for f in extra_families:
            if f:
                _add(str(f))

    hint_low = (html_hint or "").lower()
    if hint_low:
        for fam in _ALL_LOCAL_FONT_FAMILIES:
            if fam.lower() in hint_low:
                _add(fam)
    else:
        for fam in _CORE_STUDIO_FONTS:
            _add(fam)
    return selected


def stage_project_local_fonts(
    project_dir: Path,
    html_hint: str = "",
    extra_families: Optional[Iterable[str]] = None,
) -> str:
    """
    نسخ ملفات الخطوط العربية (.woff2) الفعلية إلى `project_dir/assets/fonts/` وإرجاع قواعد `@font-face`
    بمسار نسبي (`./assets/fonts/...`) + `font-display: block` حتى يلتقطها محرك HyperFrames CLI ويضمّنها
    كـ data URI داخل تصدير MP4 دون أن يحجبها Chromium (على عكس `file://` المحجوب أمنيًا).
    """
    fonts_src_dir = Path(__file__).resolve().parent / "static" / "fonts" / "google"
    css_path = Path(__file__).resolve().parent / "static" / "css" / "local_fonts.css"
    if not css_path.exists() or not fonts_src_dir.is_dir():
        return ""

    families = _select_font_families(html_hint, extra_families)
    try:
        raw = css_path.read_text(encoding="utf-8")
        pat = r"/\*\s*(?:" + "|".join(re.escape(w) for w in families) + r")\s*\([^)]*\)\s*\*/\s*@font-face\s*\{[^}]+\}"
        blocks = re.findall(pat, raw, flags=re.I)
        if not blocks:
            pat_fb = r"/\*\s*(?:" + "|".join(re.escape(w) for w in families) + r")[^*]*\*/\s*@font-face\s*\{[^}]+\}"
            blocks = re.findall(pat_fb, raw, flags=re.I)
        if not blocks:
            return ""

        dst_dir = Path(project_dir) / "assets" / "fonts"
        dst_dir.mkdir(parents=True, exist_ok=True)
        joined = "\n".join(blocks)
        for fn in set(re.findall(r"/static/fonts/google/([A-Za-z0-9._-]+\.woff2)", joined)):
            src_f = fonts_src_dir / fn
            dst_f = dst_dir / fn
            if src_f.is_file():
                if not dst_f.is_file() or dst_f.stat().st_size != src_f.stat().st_size:
                    shutil.copy2(src_f, dst_f)

        css_out = re.sub(
            r"url\(['\"]?/static/fonts/google/([A-Za-z0-9._-]+\.woff2)['\"]?\)",
            r'url("./assets/fonts/\1")',
            joined,
        )
        css_out = re.sub(r"font-display\s*:\s*swap\s*;", "font-display: block;", css_out, flags=re.I)
        return css_out
    except Exception:
        return ""


def build_base64_fonts_css(families: Iterable[str] = ("Cairo", "Amiri")) -> str:
    """توليد قواعد `@font-face` مدمجة بـ base64 للملفات المفردة المستقلة (مثل `_export.html`)."""
    fonts_src_dir = Path(__file__).resolve().parent / "static" / "fonts" / "google"
    css_path = Path(__file__).resolve().parent / "static" / "css" / "local_fonts.css"
    if not css_path.exists() or not fonts_src_dir.is_dir():
        return ""
    fams = [str(f).strip() for f in families if str(f).strip()] or ["Cairo", "Amiri"]
    try:
        raw = css_path.read_text(encoding="utf-8")
        pat = r"/\*\s*(?:" + "|".join(re.escape(w) for w in fams) + r")\s*\([^)]*\)\s*\*/\s*@font-face\s*\{[^}]+\}"
        blocks = re.findall(pat, raw, flags=re.I)
        if not blocks:
            return ""
        joined = "\n".join(blocks)
        cache: Dict[str, str] = {}

        def _repl(m: re.Match) -> str:
            fn = m.group(1)
            if fn not in cache:
                src_f = fonts_src_dir / fn
                if not src_f.is_file():
                    return m.group(0)
                b64 = base64.b64encode(src_f.read_bytes()).decode("ascii")
                cache[fn] = f'url("data:font/woff2;base64,{b64}")'
            return cache[fn]

        css_out = re.sub(r"url\(['\"]?/static/fonts/google/([A-Za-z0-9._-]+\.woff2)['\"]?\)", _repl, joined)
        css_out = re.sub(r"font-display\s*:\s*swap\s*;", "font-display: block;", css_out, flags=re.I)
        return css_out
    except Exception:
        return ""


def ensure_project_local_fonts_for_export(project_dir: Path) -> bool:
    """
    ترقية/إصلاح ملف `index.html` في أي مشروع HyperFrames قبل التصدير إلى MP4:
    يزيل أي روابط `file://` أو `/static/fonts/google/` المحجوبة داخل Chromium، وينسخ ملفات `.woff2`
    إلى `project_dir/assets/fonts/` بمسارات نسبية `./assets/fonts/...` يلتقطها HyperFrames حتميًا.
    """
    pdir = Path(project_dir)
    idx_path = pdir / "index.html"
    if not idx_path.is_file():
        return False
    try:
        html_txt = idx_path.read_text(encoding="utf-8")
    except Exception:
        return False

    needs_fix = (
        "file://" in html_txt
        or "/static/fonts/google/" in html_txt
        or "/static/css/local_fonts.css" in html_txt
        or 'data-almoghni-local-fonts="1"' not in html_txt
    )
    if not needs_fix:
        # تأكد فقط من وجود ملفات .woff2 المشار إليها فعليًا
        referenced = re.findall(r"\./assets/fonts/([A-Za-z0-9._-]+\.woff2)", html_txt)
        if referenced and all((pdir / "assets" / "fonts" / fn).is_file() for fn in referenced):
            return False

    staged_css = stage_project_local_fonts(pdir, html_hint=html_txt)
    if not staged_css:
        return False

    # إزالة كتل <style> القديمة التي تحتوي file:// أو /static/fonts/google/ أو data-almoghni-local-fonts
    def _strip_old_font_style(m: re.Match) -> str:
        full = m.group(0)
        if (
            "data-almoghni-local-fonts" in full
            or ("@font-face" in full and ("file://" in full or "/static/fonts/google/" in full))
        ):
            return ""
        return full

    cleaned = re.sub(r"<style[^>]*>[\s\S]*?</style>", _strip_old_font_style, html_txt, flags=re.I)
    cleaned = re.sub(r'<link[^>]+local_fonts\.css[^>]*>\s*', "", cleaned, flags=re.I)

    font_style_tag = f'<style data-almoghni-local-fonts="1">\n{staged_css}\n</style>\n'
    if re.search(r"</head>", cleaned, flags=re.I):
        updated = re.sub(r"</head>", lambda _m: font_style_tag + "</head>", cleaned, count=1, flags=re.I)
    else:
        updated = font_style_tag + cleaned

    idx_path.write_text(updated, encoding="utf-8")
    return True


def _build_local_fonts_inline_css(
    project_dir: Optional[Path] = None,
    html_hint: str = "",
    extra_families: Optional[Iterable[str]] = None,
) -> str:
    """بناء CSS للخطوط المحلية: ينسخ ملفات `.woff2` إلى `project_dir/assets/fonts/` بمسار نسبي آمن لـ HyperFrames."""
    if project_dir is not None:
        return stage_project_local_fonts(Path(project_dir), html_hint=html_hint, extra_families=extra_families)
    return build_base64_fonts_css(_select_font_families(html_hint, extra_families))


def build_styles_motion_project(
    script: Dict[str, Any],
    project_dir: Path,
    *,
    motion_style: str = "collage_cutout",
    aspect: str = "16:9",
    asset_mode: str = "auto",
    narration_audio_path: str = "",
    with_sfx: bool = True,
    assets_map: Optional[Dict[str, str]] = None,
    user_sfx_dir: Optional[Path] = None,
    custom_sfx_folder: str = "",
) -> Dict[str, Any]:
    """بناء مشروع موشن مستقل تمامًا عن النظام القديم بنمط من الأنماط العشرة + مجلد الأصوات + تصدير MP4."""
    assets_map = assets_map or {}
    project_dir.mkdir(parents=True, exist_ok=True)
    st_meta = msa.resolve_motion_style(motion_style)
    resolved_style = st_meta["id"]
    resolved_asset_mode = msa.resolve_asset_mode(asset_mode, resolved_style)
    is_v = str(aspect or "16:9").strip() == "9:16"
    w, h = (1080, 1920) if is_v else (1920, 1080)
    scenes = script.get("scenes") or []
    total_dur = max(4.0, float(script.get("total_duration") or 20.0))

    # 1) نسخ GSAP المحلي
    gsap_src = hfs.find_gsap_js()
    if gsap_src:
        shutil.copy2(gsap_src, project_dir / "gsap.min.js")

    # 2) خامة ورق الكرافت الواقعية لنمط الكولاج
    has_kraft = False
    if resolved_style == "collage_cutout":
        has_kraft = generate_kraft_paper_texture(project_dir / "kraft_bg.jpg", w // 2, h // 2)

    # 3) استدعاء محرك النمط المستقل المختار
    if resolved_style == "cinematic_video_bg" or resolved_asset_mode == "ai_video_bg":
        style_css, sections_html, scenes_js, sfx_cues = _render_cinematic_video_bg(
            scenes,
            is_v,
            assets_map,
            project_title=str(script.get("title") or ""),
            discipline=str(script.get("discipline") or ""),
        )
    elif resolved_style == "collage_cutout":
        style_css, sections_html, scenes_js, sfx_cues = _render_collage_cutout(scenes, is_v, assets_map, has_kraft)
    elif resolved_style == "whiteboard":
        style_css, sections_html, scenes_js, sfx_cues = _render_whiteboard(scenes, is_v, assets_map)
    elif resolved_style == "kinetic_typography":
        style_css, sections_html, scenes_js, sfx_cues = _render_kinetic_typography(scenes, is_v, assets_map)
    elif resolved_style == "ui_saas":
        style_css, sections_html, scenes_js, sfx_cues = _render_ui_saas(scenes, is_v, assets_map)
    else:
        style_css, sections_html, scenes_js, sfx_cues = _render_generic_bespoke_style(resolved_style, scenes, is_v, assets_map)

    # 4) مزج الأصوات الفعلية من مجلد الأصوات المخصّص للحركة
    has_sfx = False
    sfx_info: Dict[str, Any] = {"ok": False, "used_files": [], "folder_files_count": 0}
    if with_sfx:
        sfx_info = msa.mix_sfx_from_folder(
            sfx_cues,
            total_dur,
            str(project_dir / "sfx.wav"),
            user_sfx_dir=user_sfx_dir,
            custom_folder=custom_sfx_folder,
            motion_style=resolved_style,
        )
        has_sfx = bool(sfx_info.get("ok"))
        if not has_sfx:
            has_sfx = mge.synthesize_sfx_wav(sfx_cues, total_dur, str(project_dir / "sfx.wav"))

    # 5) نسخ التعليق الصوتي إن وُجد
    has_narration = False
    narr_filename = ""
    if narration_audio_path and os.path.exists(narration_audio_path):
        ext = Path(narration_audio_path).suffix.lower() or ".mp3"
        narr_filename = f"narration{ext}"
        shutil.copy2(narration_audio_path, project_dir / narr_filename)
        has_narration = True

    audio_tags: List[str] = []
    if has_narration:
        audio_tags.append(f'<audio id="narrAudio" src="./{narr_filename}" data-start="0" data-duration="{total_dur:.2f}" preload="auto"></audio>')
    if has_sfx:
        audio_tags.append(f'<audio id="sfxAudio" src="./sfx.wav" data-start="0" data-duration="{total_dur:.2f}" preload="auto"></audio>')

    title_esc = _esc(script.get("title") or st_meta["name_ar"])
    gsap_tag = '<script src="./gsap.min.js"></script>' if (project_dir / "gsap.min.js").exists() else ""

    base_css = f"""
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: {w}px; height: {h}px; overflow: hidden; }}
  #root {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; }}
  {_KINETIC_EMPHASIS_CSS}
  {style_css}
"""

    composition_body = f"""
<div id="root" class="ms-style-{_esc(resolved_style)}" data-composition-id="root" data-engine="motion_styles_studio" data-motion-style="{_esc(resolved_style)}" data-asset-mode="{_esc(resolved_asset_mode)}" data-width="{w}" data-height="{h}" data-fps="30" data-start="0" data-duration="{total_dur:.2f}">
  {"".join(audio_tags)}
  {sections_html}
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{scenes_js}
window.__timelines = window.__timelines || {{}};
window.__timelines["root"] = tl;
</script>"""

    inline_fonts = stage_project_local_fonts(project_dir, html_hint=base_css + "\n" + composition_body)
    index_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title_esc}</title>
{f'<style data-almoghni-local-fonts="1">{inline_fonts}</style>' if inline_fonts else ""}
{gsap_tag}
<style>{base_css}</style>
</head>
<body>
{composition_body}
</body>
</html>"""

    scene_starts_json = json.dumps([{"t": sc["start_sec"], "h": sc.get("headline", "")} for sc in scenes], ensure_ascii=False)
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
const W = {w}, H = {h}, TOTAL = {total_dur:.2f}, JUMPS = {scene_starts_json};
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
  tl.time(curT);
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
    tl.time(curT);
    syncBgVideos(playing, false);
    if (document.activeElement !== pScrub) pScrub.value = String(curT);
    pTime.textContent = `${{fmt(curT)}} / ${{fmt(TOTAL)}}`;
  }} else {{ lastTs = null; }}
  requestAnimationFrame(tick);
}}
tl.time(0);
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
        "width": w,
        "height": h,
        "duration": total_dur,
        "has_sfx": has_sfx,
        "has_narration": has_narration,
        "motion_style": resolved_style,
        "asset_mode": resolved_asset_mode,
        "sfx_info": sfx_info,
        "engine": "motion_styles_studio",
    }
