#!/usr/bin/env python3
"""
استوديو الفيديو الشامل بالذكاء الاصطناعي (Omni All-in-One Video Studio — v1.16.27):
يعتمد على النماذج الشاملة مثل `google/gemini-omni-1.2-flash` و`black-forest-labs/flux-3-1-video`
التي تتلقى السيناريو وتُنتج الفيديو كاملًا (الكتابة العربية على الشاشة + التعليق الصوتي + خلفيات الفيديو المتحركة)
عبر تجزئة السيناريو إلى أجزاء مترابطة (≤15–20 ثانية لكل جزء)، إرسالها كلها دفعةً واحدة بالتوازي،
ثم تجميع المقاطع بـ FFmpeg في فيديو MP4 واحد متصل وجاهز للعرض والتنزيل فورًا.
"""

from __future__ import annotations

import html as _html
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import motion_director_pipeline as mdp
import motion_sfx_assets as msa


OMNI_VIDEO_MODELS: List[Dict[str, Any]] = [
    {
        "id": "google/gemini-omni-1.2-flash",
        "label": "Google Gemini Omni 1.2 Flash (فيديو شامل: صوت + كتابة + خلفية · حتى 15ث/مقطع — موصى به)",
        "max_clip_sec": 15,
        "default_clip_sec": 14,
        "supports_seed": True,
    },
    {
        "id": "black-forest-labs/flux-3-1-video",
        "label": "Flux 3.1 Video (سريع ~20ث · صوت + كتابة + خلفية · حتى 20ث/مقطع)",
        "max_clip_sec": 20,
        "default_clip_sec": 16,
        "supports_seed": False,
    },
    {
        "id": "google/gemini-omni-1.1-flash",
        "label": "Google Gemini Omni 1.1 Flash (شامل · حتى 10ث/مقطع)",
        "max_clip_sec": 10,
        "default_clip_sec": 10,
        "supports_seed": True,
    },
]

OMNI_MODELS_BY_ID: Dict[str, Dict[str, Any]] = {m["id"]: m for m in OMNI_VIDEO_MODELS}


MANDATORY_OMNI_BACK_VIEW_RULE = (
    "MANDATORY STRICT CAMERA RULE (ZERO EXCEPTIONS): "
    "ALL living beings (humans, people, travelers, riders, scholars, animals, birds, horses, camels, or any creature) "
    "MUST be filmed STRICTLY FROM BEHIND (rear back-view only / walking away / back silhouette). "
    "NEVER show any front view, face, eyes, profile face, or front-facing head of any human or living creature under ANY circumstance."
)


def resolve_omni_model_meta(model_id: Optional[str], live_rows: Optional[List[dict]] = None) -> Dict[str, Any]:
    """تحديد بيانات نموذج الفيديو الشامل وأقصى مدة مدعومة فعليًا للمقطع الواحد."""
    mid = str(model_id or "google/gemini-omni-1.2-flash").strip() or "google/gemini-omni-1.2-flash"
    base = dict(OMNI_MODELS_BY_ID.get(mid) or {
        "id": mid,
        "label": mid,
        "max_clip_sec": 15 if "omni" in mid.lower() else 20,
        "default_clip_sec": 14 if "omni" in mid.lower() else 15,
        "supports_seed": "omni" in mid.lower(),
    })
    if live_rows:
        for row in live_rows:
            if str(row.get("id") or "") == mid:
                durs = [int(d) for d in (row.get("supported_durations") or []) if isinstance(d, int) and d > 0]
                if durs:
                    base["supported_durations"] = sorted(set(durs))
                    base["max_clip_sec"] = min(20, max(durs))
                    base["default_clip_sec"] = min(base["max_clip_sec"], max(8, base["max_clip_sec"] - 1))
                res = [str(r) for r in (row.get("supported_resolutions") or []) if r]
                if res:
                    base["supported_resolutions"] = res
                asps = [str(a) for a in (row.get("supported_aspect_ratios") or []) if a]
                if asps:
                    base["supported_aspect_ratios"] = asps
                if "seed" in row:
                    base["supports_seed"] = bool(row.get("seed"))
                break
    return base


def enforce_omni_back_view_rule(raw_prompt: str) -> str:
    """فرض قاعدة تصوير جميع الكائنات الحية من الخلف فقط حتميًا دون منع الكتابة العربية المطلوبة على الشاشة."""
    cleaned = str(raw_prompt or "").strip()
    front_patterns = (
        r"\b(?:facing\s+(?:the\s+)?camera|looking\s+at\s+(?:the\s+)?camera|front[\s-]*view|front[\s-]*facing|"
        r"close[\s-]*up\s+(?:of\s+)?(?:a\s+|the\s+)?face|portrait\s+(?:of\s+)?(?:a\s+|the\s+)?face|"
        r"facial\s+expression|eye\s+contact|looking\s+directly\s+at\s+viewer)\b"
    )
    cleaned = re.sub(front_patterns, "seen from behind", cleaned, flags=re.IGNORECASE)
    if "MANDATORY STRICT CAMERA RULE" not in cleaned.upper():
        cleaned = f"{cleaned.rstrip('. ')}. {MANDATORY_OMNI_BACK_VIEW_RULE}"
    return cleaned


def build_omni_scenario_system_prompt(
    *,
    aspect: str = "16:9",
    max_clip_sec: int = 15,
    motion_style_ar: str = "",
    target_parts: int = 4,
) -> str:
    is_v = str(aspect or "16:9").strip() == "9:16"
    dim_desc = "طولي عمودي 9:16 (Reels/Shorts)" if is_v else "عرضي أفقي 16:9 (YouTube/وثائقي)"
    max_c = max(8, min(20, int(max_clip_sec or 15)))
    min_c = max(8, min(max_c - 2, 10))
    max_words = max(18, int(max_c * 2.15))

    return (
        "أنت مخرج أفلام وثائقية وشروحات مرئية متكاملة لنماذج الفيديو الشاملة (مثل Gemini Omni 1.2 Flash وFlux 3.1 Video) "
        "التي تصنع الفيديو كاملًا في لقطة واحدة: الخلفية الفيديوية السينمائية + الكتابة العربية الواضحة على الشاشة + التعليق الصوتي العربي الفصيح + المؤثرات البيئية.\n"
        f"المقاس: {dim_desc} · الأسلوب البصري المرجعي: {motion_style_ar or 'وثائقي سينمائي حديث'}.\n"
        f"الحد الأقصى الصارم لكل جزء هو {max_c} ثانية (اختر بين {min_c} و{max_c} ثانية لكل جزء)، لذا يجب تجزئة السيناريو كاملًا إلى {target_parts} أجزاء مترابطة دراميًا (من 3 إلى 5 أجزاء حسب طول المادة) لتُرسل دفعةً واحدة بالتوازي ثم تُجمع في فيلم واحد متصل.\n\n"
        "أخرج كائن JSON صالحًا فقط بهذا البناء:\n"
        "{\n"
        '  "title": "عنوان رئيسي عربي موجز للعمل (3-7 كلمات)",\n'
        '  "discipline": "المجال العلمي (كلمتان)",\n'
        '  "style_bible": {\n'
        '    "narrator_voice_en": "Consistent deep warm authoritative Modern Standard Arabic male documentary narrator voice, calm measured pace, crystal-clear pronunciation",\n'
        '    "visual_palette_en": "Unified cinematic color grading, lighting mood, and atmosphere maintained across all parts",\n'
        '    "typography_style_en": "Clean high-contrast modern Arabic broadcast motion typography in warm ivory and amber gold with soft dark gradient scrim for instant legibility"\n'
        "  },\n"
        '  "parts": [\n'
        "    {\n"
        '      "part_index": 1,\n'
        '      "title_ar": "عنوان عربي موجز للجزء يظهر على الشاشة (3-6 كلمات)",\n'
        '      "onscreen_text_ar": "سطر عربي مكثّف أو نقطتان قصيرتان جدًا تظهران بوضوح على الشاشة (حتى 12 كلمة)",\n'
        f'      "narration_ar": "التعليق الصوتي العربي الفصيح السلس لهذا الجزء (لا يتجاوز {max_words} كلمة حتى ينطق كاملًا بأريحية قبل نهاية الجزء)",\n'
        '      "visual_scene_en": "Rich vivid cinematic English description of the moving background video tailored strictly to this exact context (e.g., if discussing magic/sorcery: dark curling smoke, knotted ancient ropes, barren arid desert, dimly lit shadowed places). Slow cinematic camera glide.",\n'
        '      "audio_ambience_en": "Subtle matching documentary ambient sound design (e.g., soft desert wind, low atmospheric drone, crisp gentle transition whoosh)",\n'
        f'      "duration_sec": {max_c}\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        "شروط حتمية لا يُسمح بمخالفتها:\n"
        "1. توجيه حتمي لازم في جميع الأجزاء دون استثناء: أي كائن حي (إنسان أو حيوان أو طائر أو مخلوق) يظهر في `visual_scene_en` يجب أن يُصوَّر من الخلف فقط (strictly from behind / rear back-view silhouette only)، ويُمنع تمامًا تصوير أي وجه أو كائن حي من الأمام!\n"
        "2. اجعل الخلفيات الفيديوية في `visual_scene_en` مطابقةً لسياق كل جزء بدقة وعمق (مثل أدخنة وحبال معقدة وصحراء قاحلة وأماكن مظلمة عند الحديث عن السحر).\n"
        "3. اجعل الأجزاء متصلة المعنى (مقدمة جاذبة ← تفصيل وأدلة ← خلاصة حاسمة) ووحّد الهوية البصرية ونبرة الصوت في `style_bible` حتى يبدو الفيديو بعد التجميع عملًا واحدًا متجانسًا.\n"
        f"4. يجب أن يكون نص `narration_ar` متوازنًا مع مدة الجزء ({min_c}-{max_c} ثانية) وألا يتجاوز {max_words} كلمة حتى لا ينقطع الصوت عند التجميع.\n"
        "5. قاعدة JSON صارمة: ممنوع استخدام علامات التنصيص الإنجليزية (\") داخل النصوص العربية؛ استخدم الأقواس العربية «...» بدلًا منها."
    )


def validate_omni_scenario(
    raw: Dict[str, Any],
    *,
    fallback_title: str = "فيديو شامل بالذكاء الاصطناعي",
    max_clip_sec: int = 15,
    aspect: str = "16:9",
    omni_model: str = "google/gemini-omni-1.2-flash",
) -> Dict[str, Any]:
    max_c = max(8, min(20, int(max_clip_sec or 15)))
    min_c = max(6, min(max_c, 8))

    title = str(raw.get("title") or fallback_title).strip()[:100]
    discipline = str(raw.get("discipline") or "عرض معرفي سينمائي").strip()[:60]
    sb_raw = raw.get("style_bible") if isinstance(raw.get("style_bible"), dict) else {}
    style_bible = {
        "narrator_voice_en": str(
            sb_raw.get("narrator_voice_en")
            or "Consistent warm deep authoritative Modern Standard Arabic male documentary narrator voice, measured calm pacing, crystal-clear Arabic articulation"
        ).strip()[:300],
        "visual_palette_en": str(
            sb_raw.get("visual_palette_en")
            or "Cohesive atmospheric documentary film color grading, rich contrast, dramatic ambient lighting, subtle film grain"
        ).strip()[:300],
        "typography_style_en": str(
            sb_raw.get("typography_style_en")
            or "Clean bold modern Arabic RTL motion typography in crisp ivory white and warm amber gold accents over a subtle dark gradient vignette"
        ).strip()[:300],
    }

    raw_parts = raw.get("parts") if isinstance(raw.get("parts"), list) else (
        raw.get("scenes") if isinstance(raw.get("scenes"), list) else []
    )
    parts: List[Dict[str, Any]] = []
    cursor = 0.0

    for idx, p in enumerate(raw_parts[:6]):
        if not isinstance(p, dict):
            continue
        title_ar = str(p.get("title_ar") or p.get("headline") or f"الجزء {idx + 1}").strip()[:85]
        onscreen_ar = str(p.get("onscreen_text_ar") or p.get("subline") or p.get("highlight_phrase") or title_ar).strip()[:130]
        narration_ar = str(p.get("narration_ar") or p.get("narration") or f"{title_ar}. {onscreen_ar}").strip()[:420]
        visual_en = str(
            p.get("visual_scene_en")
            or p.get("video_bg_prompt")
            or p.get("visual_direction")
            or f"Atmospheric moody cinematic documentary background matching '{title_ar}', slow gliding camera, dramatic lighting"
        ).strip()[:650]
        visual_en = enforce_omni_back_view_rule(visual_en)
        ambience_en = str(
            p.get("audio_ambience_en")
            or "Subtle documentary atmospheric ambient soundscape and gentle cinematic whoosh"
        ).strip()[:220]

        word_count = len(re.findall(r"\S+", narration_ar))
        est_dur = max(min_c, min(max_c, int(round(word_count / 2.2 + 2.0))))
        try:
            req_dur = int(round(float(p.get("duration_sec") or p.get("duration") or est_dur)))
        except Exception:
            req_dur = est_dur
        dur = max(min_c, min(max_c, req_dur))

        parts.append({
            "part_index": idx + 1,
            "scene_id": f"part_{idx + 1}",
            "title_ar": title_ar,
            "headline": title_ar,
            "onscreen_text_ar": onscreen_ar,
            "narration_ar": narration_ar,
            "narration": narration_ar,
            "visual_scene_en": visual_en,
            "audio_ambience_en": ambience_en,
            "duration_sec": dur,
            "duration": float(dur),
            "start_sec": round(cursor, 2),
            "end_sec": round(cursor + dur, 2),
        })
        cursor += dur

    if not parts:
        parts = [{
            "part_index": 1,
            "scene_id": "part_1",
            "title_ar": title,
            "headline": title,
            "onscreen_text_ar": title,
            "narration_ar": title,
            "narration": title,
            "visual_scene_en": enforce_omni_back_view_rule(
                f"Atmospheric cinematic documentary background reflecting '{title}', moody lighting, slow gliding camera"
            ),
            "audio_ambience_en": "Subtle cinematic atmospheric soundscape",
            "duration_sec": max_c,
            "duration": float(max_c),
            "start_sec": 0.0,
            "end_sec": float(max_c),
        }]
        cursor = float(max_c)

    return {
        "title": title,
        "discipline": discipline,
        "aspect": "9:16" if aspect == "9:16" else "16:9",
        "omni_model": omni_model,
        "max_clip_sec": max_c,
        "style_bible": style_bible,
        "total_duration": round(cursor, 2),
        "parts": parts,
        "scenes": parts,
    }


def build_omni_clip_prompt(
    part: Dict[str, Any],
    style_bible: Dict[str, Any],
    *,
    aspect: str = "16:9",
    total_parts: int = 1,
) -> str:
    """بناء البرومبت التنفيذي الكامل لكل جزء (خلفية فيديو + كتابة عربية على الشاشة + صوت عربي فصيح + قاعدة الخلف)."""
    idx = int(part.get("part_index") or 1)
    dur = int(part.get("duration_sec") or 14)
    orient = "Vertical 9:16 mobile reel" if aspect == "9:16" else "Widescreen 16:9 cinematic documentary"
    visual_safe = enforce_omni_back_view_rule(part.get("visual_scene_en") or "")

    prompt = (
        f"Create a complete, broadcast-grade Arabic documentary motion-graphics video segment "
        f"(Part {idx} of {total_parts}, exact duration {dur} seconds, {orient}) with synchronized Arabic narration, "
        f"ambient sound design, cinematic moving background footage, and crisp animated Arabic on-screen typography.\n\n"
        f"[VISUAL CONTINUITY & PALETTE]\n{style_bible.get('visual_palette_en', '')}\n\n"
        f"[MOVING BACKGROUND VIDEO SCENE]\n{visual_safe}\n\n"
        f"[ON-SCREEN ARABIC MOTION TYPOGRAPHY (RTL — CRISP, ACCURATE, LEGIBLE)]\n"
        f"Style: {style_bible.get('typography_style_en', '')}\n"
        f"Display cleanly animated Arabic RTL title text (accurate Arabic spelling and connected letters, generous safe margins, subtle dark vignette behind text for readability):\n"
        f"- Main Arabic Title: {part.get('title_ar', '')}\n"
        f"- Supporting Arabic Subtitle/Key Line: {part.get('onscreen_text_ar', '')}\n"
        f"Keep 60% of the moving cinematic background visibly breathing behind the clean Arabic titles.\n\n"
        f"[SPOKEN ARABIC VOICEOVER & SOUND DESIGN]\n"
        f"Narrator Voice: {style_bible.get('narrator_voice_en', '')}\n"
        f"Speak this exact Arabic script naturally and completely within the {dur}-second clip with a brief clean pause at the end:\n"
        f"«{part.get('narration_ar', '')}»\n"
        f"Ambient SFX: {part.get('audio_ambience_en', '')}. Keep voiceover clear and foregrounded above subtle ambient sound."
    )
    return enforce_omni_back_view_rule(prompt)


def _probe_has_audio(ffmpeg_exe: str, clip_path: Path) -> bool:
    try:
        proc = subprocess.run([ffmpeg_exe, "-i", str(clip_path)], capture_output=True, text=True, timeout=30)
        return "Audio:" in (proc.stderr or "")
    except Exception:
        return True


def _probe_duration(ffmpeg_exe: str, clip_path: Path) -> float:
    try:
        proc = subprocess.run([ffmpeg_exe, "-i", str(clip_path)], capture_output=True, text=True, timeout=30)
        m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", proc.stderr or "")
        if m:
            return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    except Exception:
        pass
    return 0.0


def concat_mp4_clips(
    clip_paths: List[Path],
    out_mp4: Path,
    ffmpeg_exe: str,
    *,
    width: int = 1280,
    height: int = 720,
) -> Tuple[bool, float, List[float], str]:
    """تجميع مقاطع الفيديو المتتالية في ملف MP4 واحد متجانس الصوت والصورة عبر FFmpeg."""
    valid = [p for p in clip_paths if p and p.is_file() and p.stat().st_size > 1024]
    if not valid:
        return False, 0.0, [], "لا توجد مقاطع فيديو صالحة للتجميع"
    if not ffmpeg_exe:
        return False, 0.0, [], "محرك FFmpeg غير متوفر لتجميع المقاطع"

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    part_durs = [_probe_duration(ffmpeg_exe, p) for p in valid]

    if len(valid) == 1:
        try:
            import shutil
            shutil.copy2(valid[0], out_mp4)
            return True, part_durs[0] or _probe_duration(ffmpeg_exe, out_mp4), part_durs, ""
        except Exception as exc:
            return False, 0.0, part_durs, str(exc)

    cmd: List[str] = [ffmpeg_exe, "-y"]
    filter_parts: List[str] = []
    concat_inputs: List[str] = []

    for i, p in enumerate(valid):
        cmd.extend(["-i", str(p)])
        has_aud = _probe_has_audio(ffmpeg_exe, p)
        dur_i = part_durs[i] if part_durs[i] > 0.2 else 10.0
        filter_parts.append(
            f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps=30,format=yuv420p,setsar=1[v{i}]"
        )
        if has_aud:
            filter_parts.append(
                f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,aresample=async=1:first_pts=0[a{i}]"
            )
        else:
            filter_parts.append(
                f"anullsrc=r=48000:cl=stereo,atrim=0:{dur_i:.3f},asetpts=PTS-STARTPTS[a{i}]"
            )
        concat_inputs.append(f"[v{i}][a{i}]")

    n = len(valid)
    filter_complex = ";".join(filter_parts) + f";{''.join(concat_inputs)}concat=n={n}:v=1:a=1[outv][outa]"
    cmd.extend([
        "-filter_complex", filter_complex,
        "-map", "[outv]",
        "-map", "[outa]",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        str(out_mp4),
    ])

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if proc.returncode != 0 or not out_mp4.is_file() or out_mp4.stat().st_size < 1024:
            return False, 0.0, part_durs, (proc.stderr or "فشل تجميع المقاطع بـ FFmpeg")[-400:]
        total_dur = _probe_duration(ffmpeg_exe, out_mp4) or sum(part_durs)
        return True, round(total_dur, 2), [round(d, 2) for d in part_durs], ""
    except Exception as exc:
        return False, 0.0, part_durs, str(exc)[:300]


def build_omni_preview_html(
    project_dir: Path,
    scenario: Dict[str, Any],
    video_url: str,
    part_durations: List[float],
    aspect: str = "16:9",
) -> Path:
    """توليد صفحة معاينة تفاعلية RTL للفيديو الشامل المجمّع مع فصول القفز المباشر والسيناريو المتزامن."""
    parts = scenario.get("parts") or []
    chapters: List[Dict[str, Any]] = []
    cursor = 0.0
    for idx, p in enumerate(parts):
        d = part_durations[idx] if idx < len(part_durations) and part_durations[idx] > 0 else float(p.get("duration_sec") or 12.0)
        chapters.append({
            "idx": idx + 1,
            "start": round(cursor, 2),
            "end": round(cursor + d, 2),
            "title": str(p.get("title_ar") or f"الجزء {idx + 1}"),
            "onscreen": str(p.get("onscreen_text_ar") or ""),
            "narration": str(p.get("narration_ar") or ""),
        })
        cursor += d

    title_esc = _html.escape(str(scenario.get("title") or "فيديو شامل بالذكاء الاصطناعي"))
    model_esc = _html.escape(str(scenario.get("omni_model") or "google/gemini-omni-1.2-flash"))
    vid_esc = _html.escape(str(video_url))
    chapters_json = json.dumps(chapters, ensure_ascii=False)
    is_v = aspect == "9:16"

    html_doc = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title_esc}</title>
<link href="/static/css/local_fonts.css" rel="stylesheet" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 100%; height: 100%; background: #090b10; color: #f8fafc;
    font-family: "Cairo", "IBM Plex Sans Arabic", sans-serif;
    display: flex; flex-direction: column; overflow: hidden;
  }}
  .top-bar {{
    flex: 0 0 auto; padding: 8px 14px; background: rgba(17,20,28,0.96);
    border-bottom: 1px solid rgba(255,255,255,0.1);
    display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
  }}
  .top-title {{ font-size: 14px; font-weight: 800; color: #fde68a; }}
  .top-meta {{ font-size: 11.5px; color: #94a3b8; }}
  .stage {{
    flex: 1 1 auto; min-height: 0; display: flex; align-items: center; justify-content: center;
    padding: 8px; background: #05070b;
  }}
  video {{
    max-width: 100%; max-height: 100%;
    {"height: 100%; width: auto;" if is_v else "width: 100%; height: auto;"}
    border-radius: 10px; box-shadow: 0 16px 48px rgba(0,0,0,0.65); background: #000;
  }}
  .chapters-bar {{
    flex: 0 0 auto; padding: 8px 12px; background: rgba(17,20,28,0.96);
    border-top: 1px solid rgba(255,255,255,0.1);
    display: flex; flex-direction: column; gap: 6px;
  }}
  .ch-btns {{ display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }}
  .ch-btn {{
    border: 1px solid rgba(255,255,255,0.16); background: rgba(255,255,255,0.07);
    color: #e2e8f0; border-radius: 7px; padding: 4px 10px; font-size: 12px; font-weight: 700;
    cursor: pointer; font-family: inherit;
  }}
  .ch-btn:hover {{ background: rgba(245,185,66,0.2); border-color: #f5b942; }}
  .ch-btn.active {{ background: #f5b942; color: #090b10; border-color: #f5b942; }}
  .ch-caption {{ font-size: 12px; color: #cbd5e1; line-height: 1.5; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .dl-link {{
    margin-inline-start: auto; text-decoration: none;
    background: #10b981; color: #042f2e; font-weight: 800; font-size: 12px;
    padding: 4px 12px; border-radius: 7px;
  }}
</style>
</head>
<body>
  <div class="top-bar">
    <div class="top-title">🎬 {title_esc}</div>
    <div class="top-meta">🤖 {model_esc} · {len(chapters)} أجزاء مجمّعة · {round(cursor, 1)}ث</div>
  </div>
  <div class="stage">
    <video id="omniPlayer" src="{vid_esc}" controls playsinline preload="metadata"></video>
  </div>
  <div class="chapters-bar">
    <div class="ch-btns" id="chBtns">
      <a class="dl-link" href="{vid_esc}" download="فيديو-شامل-المغني.mp4">⬇️ تنزيل MP4</a>
    </div>
    <div class="ch-caption" id="chCaption"></div>
  </div>
<script>
const CHAPTERS = {chapters_json};
const vid = document.getElementById("omniPlayer");
const chBtns = document.getElementById("chBtns");
const chCap = document.getElementById("chCaption");
const dlEl = chBtns.querySelector(".dl-link");
const btns = CHAPTERS.map((ch) => {{
  const b = document.createElement("button");
  b.type = "button"; b.className = "ch-btn";
  b.textContent = `${{ch.idx}}. ${{ch.title}}`;
  b.onclick = () => {{ vid.currentTime = ch.start + 0.02; vid.play().catch(() => {{}}); }};
  chBtns.insertBefore(b, dlEl);
  return b;
}});
function syncCh() {{
  const t = vid.currentTime || 0;
  let active = 0;
  for (let i = 0; i < CHAPTERS.length; i++) {{
    if (t >= CHAPTERS[i].start - 0.05) active = i;
  }}
  btns.forEach((b, i) => b.classList.toggle("active", i === active));
  const c = CHAPTERS[active];
  if (c) chCap.textContent = `${{c.title}} — ${{c.narration}}`;
}}
vid.addEventListener("timeupdate", syncCh);
syncCh();
</script>
</body>
</html>"""

    out_html = project_dir / "preview.html"
    out_html.write_text(html_doc, encoding="utf-8")
    return out_html
