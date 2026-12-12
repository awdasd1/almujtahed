#!/usr/bin/env python3
"""
استوديو الفيديو المتوازي الصامت مع الشرح العربي (Omni Parallel Silent Video Studio — v1.16.28):
يُجزّئ السيناريو إلى أجزاء مترابطة (≤15ث لـ `google/gemini-omni-1.2-flash` و≤20ث لـ `black-forest-labs/flux-3-1-video`)،
ويرسل جميع أجزاء الفيديو دفعةً واحدة بالتوازي لإنتاج **مقاطع فيديو صامتة نقية تمامًا**
(بلا موسيقى، بلا كلام، بلا كتابة مشوَّهة، ومع تصوير جميع الكائنات الحية من الخلف حتمًا دون استثناء)،
بينما تُركَّب **الكتابة العربية الواضحة** و**التعليق الصوتي العربي الفصيح (Algieba)** فوقها بدقة متزامنة كما كان سابقًا.
"""

from __future__ import annotations

import html as _html
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import motion_sfx_assets as msa


OMNI_VIDEO_MODELS: List[Dict[str, Any]] = [
    {
        "id": "google/gemini-omni-1.2-flash",
        "label": "Google Gemini Omni 1.2 Flash (فيديو صامت نقي حتى 15ث/مقطع + كتابة وتعليق Algieba — موصى به)",
        "max_clip_sec": 15,
        "default_clip_sec": 14,
        "supports_seed": True,
    },
    {
        "id": "black-forest-labs/flux-3-1-video",
        "label": "Flux 3.1 Video (سريع ~20ث · فيديو صامت حتى 20ث/مقطع + كتابة وتعليق Algieba)",
        "max_clip_sec": 20,
        "default_clip_sec": 16,
        "supports_seed": False,
    },
    {
        "id": "google/gemini-omni-1.1-flash",
        "label": "Google Gemini Omni 1.1 Flash (فيديو صامت حتى 10ث/مقطع + كتابة وتعليق Algieba)",
        "max_clip_sec": 10,
        "default_clip_sec": 10,
        "supports_seed": True,
    },
]

OMNI_MODELS_BY_ID: Dict[str, Dict[str, Any]] = {m["id"]: m for m in OMNI_VIDEO_MODELS}


MANDATORY_OMNI_BACK_VIEW_RULE = (
    "MANDATORY STRICT CAMERA, SILENCE & NO-TEXT RULES (ZERO EXCEPTIONS): "
    "1) ALL living beings (humans, people, travelers, riders, scholars, animals, birds, horses, camels, or any creature) "
    "MUST be filmed STRICTLY FROM BEHIND (rear back-view only / walking away / back silhouette). "
    "NEVER show any front view, face, eyes, profile face, or front-facing head of any human or living creature under ANY circumstance. "
    "2) COMPLETELY SILENT VIDEO ONLY: NO background music, NO soundtrack, NO singing, NO speech, NO sound effects, NO audio. "
    "3) STRICTLY ZERO ON-SCREEN TEXT: NO Arabic or English text, NO letters, NO words, NO titles, NO captions, NO subtitles, NO numbers, NO logos, NO watermarks anywhere in the video frame."
)


def resolve_omni_model_meta(model_id: Optional[str], live_rows: Optional[List[dict]] = None) -> Dict[str, Any]:
    """تحديد بيانات نموذج الفيديو المتوازي وأقصى مدة مدعومة فعليًا للمقطع الواحد."""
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
    """فرض القواعد الحتمية على كل برومبت فيديو صامت: التصوير من الخلف فقط + صامت تمامًا بلا موسيقى + بلا أي نص داخل الفيديو."""
    cleaned = str(raw_prompt or "").strip()
    front_patterns = (
        r"\b(?:facing\s+(?:the\s+)?camera|looking\s+at\s+(?:the\s+)?camera|front[\s-]*view|front[\s-]*facing|"
        r"close[\s-]*up\s+(?:of\s+)?(?:a\s+|the\s+)?face|portrait\s+(?:of\s+)?(?:a\s+|the\s+)?face|"
        r"facial\s+expression|eye\s+contact|looking\s+directly\s+at\s+viewer)\b"
    )
    cleaned = re.sub(front_patterns, "seen from behind", cleaned, flags=re.IGNORECASE)
    if not cleaned:
        cleaned = "Atmospheric moody cinematic documentary scenery with slow gliding camera and dramatic lighting"
    if "MANDATORY STRICT CAMERA" not in cleaned.upper():
        cleaned = f"{cleaned[:950].rstrip('. ')}. {MANDATORY_OMNI_BACK_VIEW_RULE}"
    return cleaned[:1700]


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
    min_c = max(7, min(max_c - 2, 9))
    max_words = max(18, int(max_c * 2.1))

    return (
        "أنت مخرج سيناريو وثائقي عربي لإنتاج فيديو احترافي بمقاطع خلفية سينمائية **صامتة تمامًا** مولَّدة بالتوازي "
        "(بلا موسيقى وبلا أي نص داخل الفيديو)، بينما تُعرَض **الكتابة العربية الواضحة** وتُقرأ **التعليقات الصوتية العربية الفصيحة** "
        "بمحرك النصوص والصوت المستقل فوق تلك المقاطع.\n"
        f"المقاس: {dim_desc} · الأسلوب البصري المرجعي: {motion_style_ar or 'وثائقي سينمائي حديث'}.\n"
        f"الحد الأقصى لكل مقطع فيديو هو {max_c} ثانية (اختر بين {min_c} و{max_c} ثانية لكل جزء)، لذا جزّئ المحتوى إلى {target_parts} أجزاء مترابطة دراميًا (من 3 إلى 5 أجزاء) لتُرسل جميع مقاطع الفيديو دفعةً واحدة بالتوازي ثم تُركَّب تحت الشرح العربي والصوت الفصيح.\n\n"
        "أخرج كائن JSON صالحًا فقط بهذا البناء:\n"
        "{\n"
        '  "title": "عنوان رئيسي عربي موجز للعمل (3-7 كلمات)",\n'
        '  "discipline": "المجال العلمي (كلمتان)",\n'
        '  "style_bible": {\n'
        '    "visual_palette_en": "Unified cinematic color grading, moody lighting atmosphere, and film texture maintained seamlessly across all silent video clips"\n'
        "  },\n"
        '  "parts": [\n'
        "    {\n"
        '      "part_index": 1,\n'
        '      "kicker_ar": "وسم موضوعي حي من صلب المحتوى (2-4 كلمات مثل: حقيقة السحر / الدليل الشرعي — يُمنع تمامًا كتابة «الفصل» أو «المشهد» أو «المحور» أو «الجزء»!)",\n'
        '      "title_ar": "عنوان موضوعي رصين ومكتمل المعنى يُركَّب حرًا على الشاشة (3-8 كلمات — بلا كلمة الفصل/المشهد/الجزء)",\n'
        '      "onscreen_text_ar": "فكرة محورية مركّزة ومختلفة عن العنوان لتُبرز بالتظليل أو الخط أو الدائرة (5-12 كلمة بلا تكرار للعنوان)",\n'
        '      "bullets_ar": ["نقطة علمية مكتملة 1 (5-12 كلمة)", "نقطة علمية مكتملة 2 (5-12 كلمة)", "نقطة علمية مكتملة 3 (5-12 كلمة)"],\n'
        '      "stat_value": "قيمة رقمية أو مفهوم مفتاحي اختياري قصير (مثل: 3 شروط أو 100%) وإلا فارغ",\n'
        '      "stat_label": "تفسير موجز للرقم إن وُجد (2-5 كلمات) وإلا فارغ",\n'
        f'      "narration_ar": "التعليق الصوتي العربي الفصيح المشكول السلس الكامل لهذا الجزء (لا يتجاوز {max_words} كلمة حتى يناسب مدة المقطع بأريحية)",\n'
        '      "visual_scene_en": "Rich vivid cinematic English description of a PURE SILENT moving background video tailored strictly to this exact context (e.g., if discussing magic/sorcery: thick dark curling smoke, knotted ancient ropes, barren arid desert, dimly lit shadowed places). Slow cinematic camera glide. NO text, NO letters, NO music.",\n'
        f'      "duration_sec": {max_c}\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        "شروط حتمية لا يُسمح بمخالفتها:\n"
        "1. توجيه حتمي لازم في جميع المقاطع دون استثناء: أي كائن حي (إنسان أو حيوان أو طائر أو مخلوق) يظهر في `visual_scene_en` يجب أن يُصوَّر من الخلف فقط (strictly from behind / rear back-view silhouette only)، ويُمنع تمامًا تصوير أي وجه أو كائن حي من الأمام!\n"
        "2. يجب أن يكون `visual_scene_en` وصفًا لمشهد بصري صامت فقط بلا أي نص أو حروف أو موسيقى أو صوت داخله؛ لأن الكتابة العربية والصوت يُركَّبان بدقة من حقول `title_ar` و`onscreen_text_ar` و`bullets_ar` و`narration_ar`.\n"
        f"3. {msa.NO_META_SCENE_LABELS_PROMPT_RULE}\n"
        "4. اجعل الخلفيات الفيديوية في `visual_scene_en` مطابقةً لسياق كل جزء بدقة وعمق (مثل أدخنة وحبال معقدة وصحراء قاحلة وأماكن مظلمة عند الحديث عن السحر).\n"
        "5. اجعل الأجزاء متصلة المعنى (افتتاح ← تفصيل وأدلة ← خلاصة حاسمة) ووحّد الهوية البصرية في `style_bible`.\n"
        "6. قاعدة JSON صارمة: ممنوع استخدام علامات التنصيص الإنجليزية (\") داخل النصوص العربية؛ استخدم الأقواس العربية «...» بدلًا منها."
    )


def validate_omni_scenario(
    raw: Dict[str, Any],
    *,
    fallback_title: str = "فيديو سينمائي صامت مع الشرح العربي",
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
        "visual_palette_en": str(
            sb_raw.get("visual_palette_en")
            or "Cohesive atmospheric documentary film color grading, rich contrast, dramatic ambient lighting, subtle film grain"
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
        kicker_ar = msa.strip_meta_scene_labels(str(p.get("kicker_ar") or p.get("kicker") or ""), fallback="")[:56]
        title_ar = msa.strip_meta_scene_labels(str(p.get("title_ar") or p.get("headline") or ""), fallback=title)[:96] or title[:96]
        onscreen_ar = msa.strip_meta_scene_labels(str(p.get("onscreen_text_ar") or p.get("subline") or p.get("highlight_phrase") or ""), fallback="")[:160]
        if onscreen_ar and re.sub(r"\s+", " ", onscreen_ar) == re.sub(r"\s+", " ", title_ar):
            onscreen_ar = ""
        raw_bullets = p.get("bullets_ar") if isinstance(p.get("bullets_ar"), list) else (p.get("bullets") if isinstance(p.get("bullets"), list) else [])
        bullets_ar = [
            msa.strip_meta_scene_labels(str(b), fallback="")[:120]
            for b in raw_bullets
            if msa.strip_meta_scene_labels(str(b), fallback="")
        ][:4]
        stat_value = str(p.get("stat_value") or "").strip()[:28]
        stat_label = msa.strip_meta_scene_labels(str(p.get("stat_label") or ""), fallback="")[:56]
        narration_ar = str(p.get("narration_ar") or p.get("narration") or f"{title_ar}. {onscreen_ar}").strip()[:480]
        visual_en = str(
            p.get("visual_scene_en")
            or p.get("video_bg_prompt")
            or p.get("visual_direction")
            or f"Atmospheric moody cinematic documentary background matching '{title_ar}', slow gliding camera, dramatic lighting"
        ).strip()[:650]
        visual_en = enforce_omni_back_view_rule(visual_en)

        word_count = len(re.findall(r"\S+", narration_ar))
        est_dur = max(min_c, min(max_c, int(round(word_count / 2.2 + 1.8))))
        try:
            req_dur = int(round(float(p.get("duration_sec") or p.get("duration") or est_dur)))
        except Exception:
            req_dur = est_dur
        dur = max(min_c, min(max_c, req_dur))

        parts.append({
            "part_index": idx + 1,
            "scene_id": f"part_{idx + 1}",
            "kicker": kicker_ar,
            "title_ar": title_ar,
            "headline": title_ar,
            "heading": title_ar,
            "onscreen_text_ar": onscreen_ar,
            "highlight_phrase": onscreen_ar,
            "bullets": bullets_ar,
            "stat_value": stat_value,
            "stat_label": stat_label,
            "narration_ar": narration_ar,
            "narration": narration_ar,
            "visual_scene_en": visual_en,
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
            "kicker": "",
            "title_ar": title,
            "headline": title,
            "heading": title,
            "onscreen_text_ar": title,
            "highlight_phrase": title,
            "bullets": [],
            "narration_ar": title,
            "narration": title,
            "visual_scene_en": enforce_omni_back_view_rule(
                f"Atmospheric cinematic documentary background reflecting '{title}', moody lighting, slow gliding camera"
            ),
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
    """بناء برومبت فيديو صامت نقي تمامًا لكل جزء: بلا موسيقى، بلا كلام، بلا أي نص داخل الإطار، وتصوير الكائنات الحية من الخلف فقط."""
    idx = int(part.get("part_index") or 1)
    dur = int(part.get("duration_sec") or 14)
    orient = "Vertical 9:16 portrait frame" if aspect == "9:16" else "Widescreen 16:9 cinematic frame"
    visual_safe = enforce_omni_back_view_rule(part.get("visual_scene_en") or "")

    prompt = (
        f"Create a PURE SILENT cinematic atmospheric documentary background video clip "
        f"(Segment {idx} of {total_parts}, duration {dur} seconds, {orient}) designed to sit cleanly behind Arabic typography and an external Arabic narrator.\n\n"
        f"[UNIFIED VISUAL PALETTE & LIGHTING]\n{style_bible.get('visual_palette_en', '')}\n\n"
        f"[SILENT CINEMATIC VISUAL SCENE]\n{visual_safe}\n\n"
        f"[COMPOSITION GUIDANCE]\n"
        f"Smooth, slow, hypnotic cinematic camera glide with rich depth and atmospheric negative space so overlaid Arabic text remains effortless to read. "
        f"Generate PURE VISUALS ONLY — strictly NO text, NO letters, NO subtitles, NO music, NO audio."
    )
    return enforce_omni_back_view_rule(prompt)


def strip_video_audio_track(mp4_path: Path, ffmpeg_exe: str) -> bool:
    """إزالة المسار الصوتي والموسيقى نهائيًا من مقطع الفيديو (-c:v copy -an) لضمان فيديو صامت 100% بلا أي تسرب موسيقي."""
    if not mp4_path or not mp4_path.is_file() or not ffmpeg_exe:
        return False
    tmp_silent = mp4_path.with_suffix(".silent.mp4")
    try:
        proc = subprocess.run(
            [
                ffmpeg_exe, "-y",
                "-i", str(mp4_path),
                "-c:v", "copy",
                "-an",
                "-movflags", "+faststart",
                str(tmp_silent),
            ],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if proc.returncode == 0 and tmp_silent.is_file() and tmp_silent.stat().st_size > 1024:
            tmp_silent.replace(mp4_path)
            return True
    except Exception:
        pass
    finally:
        if tmp_silent.exists():
            try:
                tmp_silent.unlink()
            except Exception:
                pass
    return False


def _probe_has_audio(ffmpeg_exe: str, clip_path: Path) -> bool:
    try:
        proc = subprocess.run([ffmpeg_exe, "-i", str(clip_path)], capture_output=True, text=True, timeout=30)
        return "Audio:" in (proc.stderr or "")
    except Exception:
        return False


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
    silent: bool = True,
) -> Tuple[bool, float, List[float], str]:
    """تجميع مقاطع الفيديو المتتالية في ملف MP4 واحد متصل عبر FFmpeg (صامت تمامًا افتراضيًا عند silent=True)."""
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
            if silent:
                strip_video_audio_track(out_mp4, ffmpeg_exe)
            return True, part_durs[0] or _probe_duration(ffmpeg_exe, out_mp4), part_durs, ""
        except Exception as exc:
            return False, 0.0, part_durs, str(exc)

    cmd: List[str] = [ffmpeg_exe, "-y"]
    filter_parts: List[str] = []
    concat_inputs: List[str] = []

    for i, p in enumerate(valid):
        cmd.extend(["-i", str(p)])
        filter_parts.append(
            f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps=30,format=yuv420p,setsar=1[v{i}]"
        )
        if silent:
            concat_inputs.append(f"[v{i}]")
        else:
            has_aud = _probe_has_audio(ffmpeg_exe, p)
            dur_i = part_durs[i] if part_durs[i] > 0.2 else 10.0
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
    if silent:
        filter_complex = ";".join(filter_parts) + f";{''.join(concat_inputs)}concat=n={n}:v=1:a=0[outv]"
        cmd.extend([
            "-filter_complex", filter_complex,
            "-map", "[outv]",
            "-an",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(out_mp4),
        ])
    else:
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
