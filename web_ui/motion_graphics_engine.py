#!/usr/bin/env python3
"""
محرك الموشن جرافيك التعليمي المدمج في المغني (motion_graphics_engine.py) — v1.15.14
يحوّل أي إجابة بحثية موثّقة إلى:
1) عرض موشن جرافيك تفاعلي فوري بالعربية (HTML5 + SVG + محرك زمني حتمي) مع تعليق صوتي متزامن.
2) فيديو MP4 احترافي جاهز للنشر (16:9 للعرض واليوتيوب أو 9:16 للريلز والشورتس) عبر Playwright + FFmpeg.
"""

import html as _html
import json
import math
import os
import random
import re
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


THEMES: Dict[str, Dict[str, str]] = {
    "emerald_gold": {
        "name": "زمردي ذهبي تراثي",
        "bg1": "#041f1a",
        "bg2": "#0a362c",
        "surface": "rgba(11, 52, 43, 0.78)",
        "surface2": "rgba(6, 36, 30, 0.88)",
        "border": "rgba(212, 175, 55, 0.34)",
        "accent": "#e5be5c",
        "accent2": "#34d399",
        "branch_a": "#10b981",
        "branch_a_bg": "rgba(16, 185, 129, 0.14)",
        "branch_b": "#38bdf8",
        "branch_b_bg": "rgba(56, 189, 248, 0.14)",
        "text": "#f8faf8",
        "muted": "#b7d1c8",
        "pattern": "rgba(229, 190, 92, 0.065)",
    },
    "academic_navy": {
        "name": "أزرق أكاديمي حديث",
        "bg1": "#081226",
        "bg2": "#122346",
        "surface": "rgba(19, 36, 70, 0.82)",
        "surface2": "rgba(10, 22, 46, 0.90)",
        "border": "rgba(96, 165, 250, 0.35)",
        "accent": "#fbbf24",
        "accent2": "#60a5fa",
        "branch_a": "#34d399",
        "branch_a_bg": "rgba(52, 211, 153, 0.14)",
        "branch_b": "#a78bfa",
        "branch_b_bg": "rgba(167, 139, 250, 0.15)",
        "text": "#f8fafc",
        "muted": "#bfdbfe",
        "pattern": "rgba(147, 197, 253, 0.065)",
    },
    "parchment_light": {
        "name": "مخطوطة نهارية",
        "bg1": "#faf6ec",
        "bg2": "#f0e7d5",
        "surface": "rgba(255, 253, 248, 0.92)",
        "surface2": "rgba(247, 239, 223, 0.95)",
        "border": "rgba(146, 108, 43, 0.30)",
        "accent": "#9a6b1d",
        "accent2": "#0f766e",
        "branch_a": "#0f766e",
        "branch_a_bg": "rgba(15, 118, 110, 0.10)",
        "branch_b": "#9f1239",
        "branch_b_bg": "rgba(159, 18, 57, 0.09)",
        "text": "#1b2824",
        "muted": "#52635c",
        "pattern": "rgba(154, 107, 29, 0.06)",
    },
}


MOTION_SCRIPT_SYSTEM_PROMPT = """أنت مخرج موشن جرافيك تعليمي شرعي وعلمي محترف في «منظومة المغني».
مهمتك: تحويل نص الإجابة العلمية الموثّقة إلى سيناريو موشن جرافيك تعليمي بصري شديد الوضوح والجاذبية بصيغة JSON صالحة فقط.

القواعد الصارمة:
1. التزم التزامًا تامًا بالأحكام والأدلة والمعلومات الواردة في النص المُعطى فقط، ولا تخترع حكمًا أو دليلًا أو مصدرًا من خارج النص.
2. اجعل كل نص على الشاشة مختصرًا وبصريًا (عبارات قوية قصيرة من 3 إلى 12 كلمة لكل بطاقة)، واجعل الشرح الصوتي المفصّل في حقل `narration` (عربية فصحى سليمة قابلة للنطق المباشر بلا رموز أو أقواس أو نجوم).
3. أنتج من **5 إلى 7 مشاهد** متتابعة تستخدم الأنواع الستة القياسية حسب مقتضى المسألة:
   - `"title"`: المشهد الافتتاحي (`badge`, `heading`, `subtitle`, `tag`, `narration`, `duration`).
   - `"pillars"`: بطاقات الأسباب / الأركان / القواعد (2–4 بطاقات في `items: [{"icon":"1","title":"...","desc":"..."}]`).
   - `"decision_tree"`: مخطط تفرّع وقرار بصري بفرعين متقابلين — مثالي للمقارنات مثل (قبل السلام / بعد السلام) أو (الجمهور / الحنفية) أو (واجب / مستحب):
     `{"type":"decision_tree","heading":"...","root_label":"...","branch_a":{"label":"...","badge":"...","points":["...","..."]},"branch_b":{"label":"...","badge":"...","points":["...","..."]},"narration":"...","duration":9}`
   - `"steps"`: خطوات تطبيقية أو تسلسل زمني (3–4 خطوات في `steps: [{"step":"1","title":"...","desc":"..."}]`).
   - `"examples"`: أمثلة تطبيقية سريعة على شكل «الحالة ← الحكم» (3–4 أمثلة في `cases: [{"case":"...","ruling":"...","tag":"a|b|neutral"}]` حيث `a` يلوّن بلون الفرع الأول و`b` بلون الفرع الثاني).
   - `"quote_outro"`: خلاصة جامعة وتوثيق المراجع (`heading`, `quote`, `rule_summary`, `sources: ["..."]`, `narration`, `duration`).
4. يجب أن يبدأ السيناريو بمشهد `"title"`، ويضم مشهد `"decision_tree"` كلما وجدت المسألة فيها تفريع أو مقارنة بين حالتين/قولين، ويُختم بمشهد `"quote_outro"`.
5. قاعدة حتمية لا يُسمح بمخالفتها: يُمنع تمامًا كتابة «الفصل الأول/الثاني» أو «المشهد الأول» أو «المحور الأول» أو «الجزء ١» أو «الشريحة» أو أي ترقيم ميتا في `badge` أو `heading` أو `tag` أو أي عنصر مرئي؛ بل تكون العناوين والترويسات موضوعية حية من صلب المحتوى العلمي نفسه.
6. قدّر `duration` لكل مشهد بالثواني (بين 5 و12 ثانية) بما يوافق طول `narration` (نحو ثانية لكل 13 حرفًا).
7. أرجع **JSON صالحًا فقط** بهذا الهيكل دون أي كلام قبله أو بعده:
{
  "title": "عنوان الموشن جرافيك",
  "discipline": "الفقه / الحديث / الأصول / ...",
  "scenes": [ ... ]
}
"""


def extract_json_object(raw: str) -> Dict[str, Any]:
    s = str(raw or "").strip()
    m = re.search(r"```(?:json)?\s*(\{[\s\S]*\})\s*```", s, flags=re.I)
    if m:
        s = m.group(1).strip()
    start, end = s.find("{"), s.rfind("}")
    if start >= 0 and end > start:
        s = s[start:end + 1]
    return json.loads(s)


def validate_motion_script(data: Any, fallback_title: str = "شرح تعليمي مرئي") -> Dict[str, Any]:
    if not isinstance(data, dict):
        data = {}
    title = str(data.get("title") or fallback_title).strip()[:110]
    discipline = str(data.get("discipline") or "المغني التعليمي").strip()[:50]
    raw_scenes = data.get("scenes") if isinstance(data.get("scenes"), list) else []
    valid_types = {"title", "pillars", "decision_tree", "steps", "examples", "quote_outro"}
    scenes: List[Dict[str, Any]] = []

    for idx, sc in enumerate(raw_scenes[:9]):
        if not isinstance(sc, dict):
            continue
        stype = str(sc.get("type") or "").strip().lower()
        if stype not in valid_types:
            stype = "pillars" if sc.get("items") else ("steps" if sc.get("steps") else "title")
        narration = re.sub(r"[*#_>`\[\]]+", "", str(sc.get("narration") or "")).strip()
        try:
            dur = float(sc.get("duration") or 0)
        except (TypeError, ValueError):
            dur = 0.0
        if dur < 4.0:
            dur = max(5.0, min(12.0, round(len(narration) / 13.5, 1) if narration else 6.0))
        dur = max(4.0, min(22.0, dur))
        clean = dict(sc)
        clean["id"] = f"scene_{idx + 1}"
        clean["type"] = stype
        clean["heading"] = str(sc.get("heading") or title).strip()[:120]
        clean["narration"] = narration
        clean["duration"] = round(dur, 2)

        if stype == "pillars":
            items = sc.get("items") if isinstance(sc.get("items"), list) else []
            clean["items"] = [
                {
                    "icon": str(it.get("icon") or (i + 1))[:6],
                    "title": str(it.get("title") or "")[:65],
                    "desc": str(it.get("desc") or "")[:140],
                }
                for i, it in enumerate(items[:4]) if isinstance(it, dict)
            ]
        elif stype == "decision_tree":
            clean["root_label"] = str(sc.get("root_label") or clean["heading"])[:80]
            for bk, def_lbl in (("branch_a", "المسار الأول"), ("branch_b", "المسار الثاني")):
                br = sc.get(bk) if isinstance(sc.get(bk), dict) else {}
                pts = br.get("points") if isinstance(br.get("points"), list) else []
                clean[bk] = {
                    "label": str(br.get("label") or def_lbl)[:60],
                    "badge": str(br.get("badge") or "")[:40],
                    "points": [str(p).strip()[:115] for p in pts[:4] if str(p).strip()],
                }
        elif stype == "steps":
            steps = sc.get("steps") if isinstance(sc.get("steps"), list) else []
            clean["steps"] = [
                {
                    "step": str(st.get("step") or (i + 1))[:8],
                    "title": str(st.get("title") or "")[:70],
                    "desc": str(st.get("desc") or "")[:140],
                }
                for i, st in enumerate(steps[:4]) if isinstance(st, dict)
            ]
        elif stype == "examples":
            cases = sc.get("cases") if isinstance(sc.get("cases"), list) else []
            clean["cases"] = [
                {
                    "case": str(c.get("case") or "")[:95],
                    "ruling": str(c.get("ruling") or "")[:80],
                    "tag": str(c.get("tag") or "neutral").lower() if str(c.get("tag") or "").lower() in ("a", "b", "neutral") else "neutral",
                }
                for c in cases[:4] if isinstance(c, dict)
            ]
        elif stype == "quote_outro":
            srcs = sc.get("sources") if isinstance(sc.get("sources"), list) else []
            clean["quote"] = str(sc.get("quote") or "")[:240]
            clean["rule_summary"] = str(sc.get("rule_summary") or "")[:180]
            clean["sources"] = [str(x).strip()[:90] for x in srcs[:4] if str(x).strip()]

        scenes.append(clean)

    if not scenes:
        scenes = build_sujud_alsahw_demo_script()["scenes"]

    # حساب الأوقات التراكمية
    cursor = 0.0
    for sc in scenes:
        sc["start_sec"] = round(cursor, 2)
        cursor += float(sc["duration"])
        sc["end_sec"] = round(cursor, 2)

    return {
        "title": title,
        "discipline": discipline,
        "total_duration": round(cursor, 2),
        "scenes": scenes,
    }


def build_sujud_alsahw_demo_script() -> Dict[str, Any]:
    """نموذج تعليمي معياري جاهز لتجربة محرك الموشن جرافيك على مسألة «سجود السهو»."""
    raw = {
        "title": "سجود السهو: متى يكون قبل السلام ومتى يكون بعده؟",
        "discipline": "الفقه المقارن · العبادات",
        "scenes": [
            {
                "type": "title",
                "badge": "برنامج تعليمي فقهي مرئي",
                "heading": "سجود السهو في الصلاة",
                "subtitle": "ضابط الحالات الموجبة للسجود قبل السلام أو بعده بأيسر صورة",
                "tag": "خلاصة محررة من أمهات الفقه والحديث",
                "narration": "سجود السهو من أعظم مظاهر التيسير في الشريعة الإسلامية لجبر الخلل العارض في الصلاة. في هذا العرض المرئي نتعرف بإيجاز منضبط على أسباب سجود السهو، والضابط الدقيق لموضعه قبل السلام أو بعده.",
                "duration": 6.5,
            },
            {
                "type": "pillars",
                "heading": "الأسباب الثلاثة لسجود السهو",
                "items": [
                    {"icon": "١", "title": "الزيادة في الصلاة", "desc": "كزيادة ركعة أو ركوع أو سجود أو سلام قبل إتمام الصلاة سهوًا"},
                    {"icon": "٢", "title": "النقص في الصلاة", "desc": "كترك واجب من واجبات الصلاة مثل التشهد الأول سهوًا"},
                    {"icon": "٣", "title": "الشك في عدد الركعات", "desc": "التردد بين الأقل والأكثر: هل صلى ثلاثًا أم أربعًا؟"},
                ],
                "narration": "ينحصر سجود السهو في ثلاثة أسباب رئيسة: الأول الزيادة في أفعال الصلاة سهوًا، والثاني النقص بترك واجب كالتشهد الأول، والثالث الشك في عدد الركعات.",
                "duration": 8.0,
            },
            {
                "type": "decision_tree",
                "heading": "الميزان الجامع: قبل السلام أم بعد السلام؟",
                "root_label": "تحديد موضع سجدتي السهو (على الراجح التفصيلي)",
                "branch_a": {
                    "label": "قبل السلام",
                    "badge": "جبرٌ للنقص",
                    "points": [
                        "عند النقص: مثل نسيان التشهد الأول (حديث عبد الله بن بحينة)",
                        "عند الشك بلا ترجيح: يبني على اليقين الأقل ثم يسجد قبل السلام",
                        "عند اجتماع زيادة ونقص في صلاة واحدة (تغليبًا للنقص)",
                    ],
                },
                "branch_b": {
                    "label": "بعد السلام",
                    "badge": "ترغيمٌ للزيادة",
                    "points": [
                        "عند الزيادة المحضة: كصلاة الظهر خمسًا (حديث ابن مسعود)",
                        "عند السلام قبل إتمام الصلاة ثم البناء عليها (حديث ذي اليدين)",
                        "عند الشك مع غلبة الظن (التحري): يعمل بالأغلب ويسجد بعد السلام",
                    ],
                },
                "narration": "القاعدة الجامعة لموضع سجود السهو واضحة جدًا: يكون قبل السلام في حالتين، عند النقص وعند الشك الذي يبني فيه المصلي على اليقين. ويكون بعد السلام في حالتين، عند الزيادة المحضة وعند الشك الذي يتحرى فيه المصلي ويغلب على ظنه الصواب.",
                "duration": 10.5,
            },
            {
                "type": "examples",
                "heading": "تطبيقات عملية سريعة",
                "cases": [
                    {"case": "قام للركعة الثالثة ونسي التشهد الأول", "ruling": "قبل السلام", "tag": "a"},
                    {"case": "صلى الظهر خمس ركعات سهوًا وتذكّر بعد السلام", "ruling": "بعد السلام", "tag": "b"},
                    {"case": "شك هل صلى ثلاثًا أم أربعًا ولم يغلب على ظنه شيء", "ruling": "يبني على ثلاث · قبل السلام", "tag": "a"},
                    {"case": "شك ثم غلب على ظنه أنها أربع فأتمّ صلاته", "ruling": "يعمل بالأغلب · بعد السلام", "tag": "b"},
                ],
                "narration": "لنتأمل أربعة أمثلة يومية: من نسي التشهد الأول يسجد قبل السلام، ومن زاد ركعة ساهيًا يسجد بعد السلام، ومن شك ولم يرجّح شيئًا بنى على الأقل وسجد قبل السلام، ومن ترجّح عنده أحد الأمرين عمل به وسجد بعد السلام.",
                "duration": 9.5,
            },
            {
                "type": "steps",
                "heading": "كيفية أداء سجدتي السهو عمليًا",
                "steps": [
                    {"step": "١", "title": "التكبير للسجدة الأولى", "desc": "يكبّر ويسجد كسجود الصلاة ويقول: سبحان ربي الأعلى"},
                    {"step": "٢", "title": "الرفع والجلوس بين السجدتين", "desc": "يكبّر ويرفع رأسه ويقول: رب اغفر لي"},
                    {"step": "٣", "title": "السجدة الثانية ثم الرفع", "desc": "يكبّر للسجدة الثانية ثم يرفع منها"},
                    {"step": "٤", "title": "التسليم الختامي", "desc": "يُسلّم بعدهما إن كان السجود قبل السلام أو بعده"},
                ],
                "narration": "أما صفة سجود السهو فهي سجدتان كسجود الصلاة، يكبر عند كل خفض ورفع، ويقول فيهما سبحان ربي الأعلى، ويجلس بينهما جلسة خفيفة، ثم يسلم التسليم الختامي.",
                "duration": 8.0,
            },
            {
                "type": "quote_outro",
                "heading": "القاعدة الحافظة",
                "quote": "«ما كان عن نقص أو بناء على اليقين فقبل السلام؛ وما كان عن زيادة أو تحرٍّ فبعد السلام»",
                "rule_summary": "وفي الأمر سعة عند أكثر العلماء؛ فمن سجد قبل السلام أو بعده أجزأه، والأكمل اتباع السنة في موضع كل سبب.",
                "sources": ["صحيح البخاري · كتاب السهو", "صحيح مسلم · باب السهو في الصلاة", "المغني لابن قدامة · مجموع الفتاوى لابن تيمية"],
                "narration": "احفظ هذه القاعدة اليسيرة: النقص والبناء على اليقين قبل السلام، والزيادة والتحري بعد السلام. وبذلك تجتمع أدلة السنة النبوية كلها في سلك واحد محكم.",
                "duration": 7.0,
            },
        ],
    }
    return validate_motion_script(raw)


def _esc(val: Any) -> str:
    return _html.escape(str(val or ""), quote=True)


def compute_sfx_cues(script: Dict[str, Any]) -> List[Tuple[float, str]]:
    """استخراج جدول زمني حتمي للمؤثرات الصوتية الإنفوجرافية المتزامنة مع المشاهد والفقاعات والأسهم."""
    cues: List[Tuple[float, str]] = []
    scenes = script.get("scenes") or []
    for idx, sc in enumerate(scenes):
        st = float(sc.get("start_sec") or 0.0)
        sc_type = str(sc.get("type") or "")
        # صوت انتقال هوائي ناعم عند بداية كل مشهد
        cues.append((round(st + 0.04, 3), "whoosh"))
        if sc_type == "title":
            cues.append((round(st + 0.16, 3), "pop"))
            cues.append((round(st + 0.55, 3), "arrow"))
            cues.append((round(st + 0.92, 3), "sparkle"))
        elif sc_type == "pillars":
            items = sc.get("items") or []
            for i in range(len(items)):
                cues.append((round(st + 0.30 + i * 0.45, 3), "pop"))
                if i > 0:
                    cues.append((round(st + 0.18 + i * 0.45, 3), "arrow"))
        elif sc_type == "decision_tree":
            cues.append((round(st + 0.25, 3), "pop"))
            cues.append((round(st + 0.62, 3), "arrow"))
            cues.append((round(st + 0.84, 3), "arrow"))
            cues.append((round(st + 1.00, 3), "stamp"))
            cues.append((round(st + 1.24, 3), "stamp"))
            pts_a = (sc.get("branch_a") or {}).get("points") or []
            pts_b = (sc.get("branch_b") or {}).get("points") or []
            for i in range(len(pts_a)):
                cues.append((round(st + 1.45 + i * 0.45, 3), "pop"))
            for i in range(len(pts_b)):
                cues.append((round(st + 2.30 + i * 0.45, 3), "pop"))
        elif sc_type == "examples":
            cases = sc.get("cases") or []
            for i in range(len(cases)):
                base = st + 0.32 + i * 0.58
                cues.append((round(base, 3), "pop"))
                cues.append((round(base + 0.20, 3), "arrow"))
                cues.append((round(base + 0.38, 3), "stamp"))
        elif sc_type == "steps":
            steps = sc.get("steps") or []
            cues.append((round(st + 0.22, 3), "arrow"))
            for i in range(len(steps)):
                cues.append((round(st + 0.35 + i * 0.52, 3), "pop"))
                if i > 0:
                    cues.append((round(st + 0.26 + i * 0.52, 3), "arrow"))
        else:
            cues.append((round(st + 0.26, 3), "sparkle"))
            srcs = sc.get("sources") or []
            for i in range(len(srcs)):
                cues.append((round(st + 1.00 + i * 0.22, 3), "pop"))
    cues.sort(key=lambda x: x[0])
    return cues


def synthesize_sfx_wav(cues: List[Tuple[float, str]], total_duration: float, out_wav_path: str, sr: int = 44100) -> bool:
    """توليد مسار مؤثرات صوتية إنفوجرافية نقي (WAV 44.1kHz) ببايثون خالص متزامن بدقة مع حركة المشاهد."""
    dur = max(1.0, float(total_duration or 10.0))
    n_samples = int(round(dur * sr)) + sr // 2
    buf = [0.0] * n_samples
    rng = random.Random(2026)

    def _add_whoosh(t0: float):
        length = int(0.30 * sr)
        start = int(t0 * sr)
        lp = 0.0
        for i in range(length):
            idx = start + i
            if idx >= n_samples:
                break
            u = i / float(length)
            env = math.sin(math.pi * u) ** 1.6
            # ضوضاء ناعمة مفلترة + موجة هوائية خفيفة
            alpha = 0.04 + 0.14 * math.sin(math.pi * u)
            raw = rng.uniform(-1.0, 1.0)
            lp = lp + alpha * (raw - lp)
            tone = math.sin(2.0 * math.pi * (240.0 + 380.0 * u) * (i / sr)) * 0.16
            buf[idx] += (lp * 0.45 + tone) * env * 0.52

    def _add_pop(t0: float):
        length = int(0.11 * sr)
        start = int(t0 * sr)
        phase = 0.0
        for i in range(length):
            idx = start + i
            if idx >= n_samples:
                break
            u = i / float(length)
            env = (1.0 - u) ** 2.1 * min(1.0, u * 18.0)
            freq = 360.0 + 340.0 * math.exp(-u * 6.0)
            phase += 2.0 * math.pi * freq / sr
            buf[idx] += math.sin(phase) * env * 0.34

    def _add_arrow(t0: float):
        length = int(0.17 * sr)
        start = int(t0 * sr)
        phase = 0.0
        for i in range(length):
            idx = start + i
            if idx >= n_samples:
                break
            u = i / float(length)
            env = math.sin(math.pi * u) ** 1.2 * (1.0 - 0.35 * u)
            freq = 500.0 + 460.0 * (u ** 0.85)
            phase += 2.0 * math.pi * freq / sr
            buf[idx] += (math.sin(phase) * 0.7 + math.sin(phase * 2.0) * 0.18) * env * 0.22

    def _add_stamp(t0: float):
        # رنين تعليمي ثنائي النغمة (C5 + G5) لطيف وغير مزعج
        notes = [(523.25, 0.0), (783.99, 0.055)]
        for freq, off in notes:
            length = int(0.24 * sr)
            start = int((t0 + off) * sr)
            for i in range(length):
                idx = start + i
                if idx >= n_samples:
                    break
                u = i / float(length)
                env = math.exp(-u * 6.2) * min(1.0, u * 35.0)
                t = i / float(sr)
                s = math.sin(2.0 * math.pi * freq * t) + 0.25 * math.sin(4.0 * math.pi * freq * t)
                buf[idx] += s * env * 0.24

    def _add_sparkle(t0: float):
        notes = [(523.25, 0.0), (659.25, 0.07), (783.99, 0.14), (1046.50, 0.21)]
        for freq, off in notes:
            length = int(0.42 * sr)
            start = int((t0 + off) * sr)
            for i in range(length):
                idx = start + i
                if idx >= n_samples:
                    break
                u = i / float(length)
                env = math.exp(-u * 4.5) * min(1.0, u * 30.0)
                t = i / float(sr)
                s = math.sin(2.0 * math.pi * freq * t) + 0.22 * math.sin(4.0 * math.pi * freq * t)
                buf[idx] += s * env * 0.22

    for t_sec, kind in cues:
        if t_sec < 0 or t_sec > dur:
            continue
        if kind == "whoosh":
            _add_whoosh(t_sec)
        elif kind == "pop":
            _add_pop(t_sec)
        elif kind == "arrow":
            _add_arrow(t_sec)
        elif kind == "stamp":
            _add_stamp(t_sec)
        elif kind == "sparkle":
            _add_sparkle(t_sec)

    # تطبيع ناعم (soft clip) وحفظ WAV أحادي 16-bit
    pcm_bytes = bytearray(n_samples * 2)
    for i, v in enumerate(buf):
        v = math.tanh(v) * 0.88
        iv = max(-32767, min(32767, int(v * 32767.0)))
        struct.pack_into("<h", pcm_bytes, i * 2, iv)

    with wave.open(str(out_wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_bytes)
    return os.path.exists(out_wav_path)


def render_motion_html(
    script: Dict[str, Any],
    aspect: str = "16:9",
    theme: str = "emerald_gold",
    audio_url: str = "",
    headless_export: bool = False,
    with_sfx: bool = True,
    motion_style: str = "flat_kinetic_mix",
) -> str:
    """توليد صفحة موشن جرافيك إنفوجرافي تفاعلي (فقاعات + مسارات + أسهم متحركة + مؤثرات صوتية) جاهز للمعاينة وتصدير MP4."""
    th = THEMES.get(theme) or THEMES["emerald_gold"]
    is_vertical = str(aspect or "16:9").strip() == "9:16"
    w, h = (720, 1280) if is_vertical else (1280, 720)
    script_json = json.dumps(script, ensure_ascii=False).replace("</", "<\\/")
    sfx_cues = compute_sfx_cues(script)
    sfx_cues_json = json.dumps([{"t": t, "k": k} for t, k in sfx_cues], ensure_ascii=False)
    title_esc = _esc(script.get("title") or "موشن جرافيك تعليمي")
    controls_display = "none" if headless_export else "flex"
    style_extra_css = ""
    try:
        import motion_sfx_assets as _msa
        style_extra_css = _msa.build_motion_style_css(motion_style)
    except Exception:
        style_extra_css = ""

    # ── تضمين الخطوط العربية المحلية (Cairo/Amiri) داخل المعاينة وملف التصدير المستقل ──
    _mge_font_tag = '<link href="/static/css/local_fonts.css" rel="stylesheet" />'
    if headless_export:
        try:
            import motion_styles_studio as _mss_fonts
            _b64_css = _mss_fonts.build_base64_fonts_css(("Cairo", "Amiri", "Tajawal"))
            if _b64_css:
                _mge_font_tag = f'<style data-almoghni-local-fonts="1">{_b64_css}</style>'
        except Exception:
            pass

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title_esc}</title>
{_mge_font_tag}
<style>
  {style_extra_css}
  :root {{
    --bg1: {th['bg1']};
    --bg2: {th['bg2']};
    --surface: {th['surface']};
    --surface2: {th['surface2']};
    --border: {th['border']};
    --accent: {th['accent']};
    --accent2: {th['accent2']};
    --branch-a: {th['branch_a']};
    --branch-a-bg: {th['branch_a_bg']};
    --branch-b: {th['branch_b']};
    --branch-b-bg: {th['branch_b_bg']};
    --text: {th['text']};
    --muted: {th['muted']};
    --pattern: {th['pattern']};
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 100%; height: 100%; overflow: hidden;
    background: #020a08;
    font-family: "Cairo", "Tajawal", "Geeza Pro", "SF Arabic", -apple-system, BlinkMacSystemFont, Tahoma, Arial, sans-serif;
    color: var(--text);
    display: flex; flex-direction: column; align-items: stretch; justify-content: flex-start;
    padding: {"0" if headless_export else "6px"}; gap: {"0" if headless_export else "6px"};
    user-select: none;
  }}
  .stage-shell {{
    position: relative; flex: 1 1 auto; min-height: 0; width: 100%;
    display: flex; align-items: center; justify-content: center; overflow: hidden;
    border-radius: {"0" if headless_export else "6px"}; background: #03110e;
  }}
  #stage {{
    position: relative; width: {w}px; height: {h}px;
    background: radial-gradient(125% 105% at 82% 14%, var(--bg2) 0%, var(--bg1) 72%);
    overflow: hidden; transform-origin: center center;
    box-shadow: 0 24px 70px rgba(0,0,0,0.55);
  }}
  .geo-bg, .ambient-svg {{
    position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none;
  }}
  .geo-bg {{ opacity: 0.85; }}
  .ambient-svg {{ z-index: 3; }}
  .orb {{
    position: absolute; border-radius: 50%; filter: blur(95px); pointer-events: none; opacity: 0.32;
  }}
  .orb-1 {{ width: 480px; height: 480px; background: var(--accent); top: -150px; right: -110px; }}
  .orb-2 {{ width: 440px; height: 440px; background: var(--accent2); bottom: -170px; left: -110px; }}
  #transPulse {{
    position: absolute; left: 50%; top: 50%; width: 180px; height: 180px;
    margin-left: -90px; margin-top: -90px; border-radius: 50%;
    border: 3px solid var(--accent); pointer-events: none; z-index: 5; opacity: 0;
  }}

  /* شريط علوي دائم */
  .top-bar {{
    position: absolute; top: 0; left: 0; right: 0; z-index: 20;
    display: flex; align-items: center; justify-content: space-between;
    padding: {"24px 30px 10px" if is_vertical else "18px 42px 8px"};
  }}
  .brand-pill {{
    display: inline-flex; align-items: center; gap: 10px;
    padding: 7px 18px; border-radius: 999px;
    background: var(--surface); border: 1.5px solid var(--border);
    font-size: {"17px" if is_vertical else "15px"}; font-weight: 800; color: var(--accent);
    backdrop-filter: blur(8px); box-shadow: 0 8px 24px rgba(0,0,0,0.2);
  }}
  .brand-dot {{
    width: 10px; height: 10px; border-radius: 50%; background: var(--accent2);
    box-shadow: 0 0 12px var(--accent2);
  }}
  .scene-counter {{
    font-size: {"16px" if is_vertical else "14px"}; font-weight: 800;
    color: var(--muted); background: var(--surface); border: 1px solid var(--border);
    padding: 6px 14px; border-radius: 999px;
  }}
  .top-progress {{
    position: absolute; top: 0; right: 0; left: 0; height: 5px; background: rgba(255,255,255,0.08); z-index: 30;
  }}
  .top-progress-fill {{
    height: 100%; width: 0%; background: linear-gradient(90deg, var(--accent2), var(--accent));
    box-shadow: 0 0 14px var(--accent);
  }}

  /* حاوية المشاهد */
  #sceneRoot {{
    position: absolute;
    inset: {"86px 30px 88px" if is_vertical else "72px 46px 70px"};
    display: flex; flex-direction: column; justify-content: center;
    z-index: 10; transform-origin: center center;
  }}
  .scene-heading {{
    font-size: {"38px" if is_vertical else "36px"};
    font-weight: 900; line-height: 1.28; text-align: center;
    color: var(--text); margin-bottom: {"22px" if is_vertical else "16px"};
    text-shadow: 0 4px 24px rgba(0,0,0,0.25);
  }}
  .heading-underline {{
    display: block; width: 220px; height: 14px; margin: 6px auto 0; overflow: visible;
  }}

  /* تأثير اللمعة العابرة على البطاقات الإنفوجرافية */
  .sheen-card {{ position: relative; overflow: hidden; }}
  .sheen-card::after {{
    content: ""; position: absolute; top: -30%; bottom: -30%; width: 42%;
    right: calc(-55% + var(--sheen, 0) * 210%);
    background: linear-gradient(110deg, transparent, rgba(255,255,255,0.16), transparent);
    transform: skewX(-22deg); pointer-events: none;
  }}
  .active-glow {{
    box-shadow: 0 0 0 2.5px var(--accent), 0 18px 42px rgba(0,0,0,0.34) !important;
  }}

  /* فقاعة تنبيه / كلام إنفوجرافية بذيل */
  .speech-bubble {{
    position: relative; display: inline-flex; align-items: center; gap: 7px;
    padding: 6px 16px; border-radius: 999px;
    background: var(--surface2); border: 1.5px solid var(--accent);
    color: var(--accent); font-size: 15px; font-weight: 800;
    box-shadow: 0 8px 22px rgba(0,0,0,0.28);
  }}
  .speech-bubble::after {{
    content: ""; position: absolute; bottom: -8px; left: 50%; transform: translateX(-50%) rotate(45deg);
    width: 12px; height: 12px; background: var(--surface2);
    border-right: 1.5px solid var(--accent); border-bottom: 1.5px solid var(--accent);
  }}

  /* 1) Title Infographic Scene */
  .sc-title {{
    position: relative; text-align: center;
    display: flex; flex-direction: column; align-items: center; gap: {"20px" if is_vertical else "16px"};
    padding: 0 24px;
  }}
  .title-emblem {{
    position: relative; width: 112px; height: 112px;
    display: flex; align-items: center; justify-content: center;
  }}
  .title-emblem svg {{ position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }}
  .title-emblem-core {{
    width: 58px; height: 58px; border-radius: 50%;
    background: linear-gradient(135deg, var(--accent), var(--accent2));
    color: #041f1a; display: flex; align-items: center; justify-content: center;
    font-size: 28px; font-weight: 900; box-shadow: 0 0 28px rgba(229,190,92,0.45);
  }}
  .title-float-bubbles {{
    display: flex; gap: 14px; flex-wrap: wrap; justify-content: center; margin-top: 2px;
  }}
  .sc-title .badge {{
    display: inline-block; padding: 9px 24px; border-radius: 999px;
    background: var(--surface); border: 1.5px solid var(--accent);
    color: var(--accent); font-size: {"20px" if is_vertical else "19px"}; font-weight: 800;
  }}
  .sc-title h1 {{
    font-size: {"52px" if is_vertical else "56px"}; font-weight: 900; line-height: 1.24;
    max-width: 960px; color: var(--text);
  }}
  .sc-title p.sub {{
    font-size: {"24px" if is_vertical else "23px"}; line-height: 1.55;
    color: var(--muted); max-width: 820px; font-weight: 600;
  }}
  .sc-title .tag-pill {{
    padding: 9px 22px; border-radius: 999px;
    background: var(--surface2); border: 1.5px solid var(--accent2);
    font-size: {"18px" if is_vertical else "17px"}; color: var(--accent2); font-weight: 800;
  }}

  /* 2) Pillars Infographic with Connected Path & Speech Bubbles */
  .pillars-wrap {{ display: flex; flex-direction: column; width: 100%; gap: 12px; }}
  .pillars-track-svg {{ width: 100%; height: {"10px" if is_vertical else "52px"}; overflow: visible; display: {"none" if is_vertical else "block"}; }}
  .pillars-grid {{
    display: grid;
    grid-template-columns: {"1fr" if is_vertical else "repeat(auto-fit, minmax(260px, 1fr))"};
    gap: {"18px" if is_vertical else "24px"}; width: 100%;
  }}
  .pillar-col {{ display: flex; flex-direction: column; align-items: center; gap: 12px; }}
  .pillar-card {{
    width: 100%; flex: 1;
    background: var(--surface); border: 1.5px solid var(--border);
    border-radius: 24px; padding: {"20px 22px" if is_vertical else "24px 22px"};
    display: flex; flex-direction: {"row" if is_vertical else "column"};
    align-items: {"center" if is_vertical else "flex-start"}; gap: 14px;
    box-shadow: 0 14px 36px rgba(0,0,0,0.24);
  }}
  .pillar-ring-wrap {{
    position: relative; flex: 0 0 auto; width: 72px; height: 72px;
    display: flex; align-items: center; justify-content: center;
  }}
  .pillar-ring-wrap svg {{ position: absolute; inset: 0; width: 100%; height: 100%; transform: rotate(-90deg); }}
  .pillar-icon-core {{
    width: 52px; height: 52px; border-radius: 50%;
    background: linear-gradient(135deg, var(--accent), var(--accent2));
    color: #041f1a; font-size: 26px; font-weight: 900;
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 6px 18px rgba(0,0,0,0.28);
  }}
  .pillar-card h3 {{ font-size: {"24px" if is_vertical else "23px"}; font-weight: 900; color: var(--accent); margin-bottom: 6px; }}
  .pillar-card p {{ font-size: {"19px" if is_vertical else "18.5px"}; line-height: 1.55; color: var(--text); opacity: 0.95; }}

  /* 3) Decision Tree Infographic (مسارات منحنية متوهجة وفقاعات قرار) */
  .dt-wrap {{ display: flex; flex-direction: column; align-items: center; width: 100%; gap: 6px; }}
  .dt-root-wrap {{ position: relative; display: flex; align-items: center; justify-content: center; }}
  .dt-root {{
    position: relative; z-index: 2; padding: 12px 30px; border-radius: 999px;
    background: var(--surface2); border: 2px solid var(--accent);
    font-size: {"21px" if is_vertical else "21px"}; font-weight: 900; color: var(--accent);
    text-align: center; box-shadow: 0 0 28px rgba(229,190,92,0.24), 0 10px 28px rgba(0,0,0,0.28);
  }}
  .dt-svg {{ width: 100%; height: {"88px" if is_vertical else "94px"}; overflow: visible; }}
  .dt-branches {{
    display: grid; grid-template-columns: {"1fr" if is_vertical else "1fr 1fr"};
    gap: {"16px" if is_vertical else "26px"}; width: 100%;
  }}
  .dt-branch {{
    border-radius: 24px; padding: {"18px 20px" if is_vertical else "20px 24px"};
    border: 2px solid var(--border); background: var(--surface);
    box-shadow: 0 16px 36px rgba(0,0,0,0.26);
  }}
  .dt-branch.branch-a {{ border-color: var(--branch-a); background: linear-gradient(180deg, var(--branch-a-bg), var(--surface)); }}
  .dt-branch.branch-b {{ border-color: var(--branch-b); background: linear-gradient(180deg, var(--branch-b-bg), var(--surface)); }}
  .dt-branch-head {{
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    margin-bottom: 12px; padding-bottom: 10px; border-bottom: 1px dashed var(--border);
  }}
  .dt-branch-title {{ font-size: {"26px" if is_vertical else "26px"}; font-weight: 900; display: flex; align-items: center; gap: 8px; }}
  .branch-a .dt-branch-title {{ color: var(--branch-a); }}
  .branch-b .dt-branch-title {{ color: var(--branch-b); }}
  .dt-branch-badge {{
    padding: 5px 14px; border-radius: 999px; font-size: 15px; font-weight: 800;
    background: rgba(0,0,0,0.26); color: var(--text); border: 1px solid var(--border);
  }}
  .dt-point {{
    display: flex; align-items: flex-start; gap: 11px;
    font-size: {"19px" if is_vertical else "18.5px"}; line-height: 1.48; margin-bottom: 9px;
    color: var(--text); font-weight: 600;
    padding: 6px 10px; border-radius: 12px; transition: background 0.2s;
  }}
  .dt-dot {{
    flex: 0 0 auto; width: 26px; height: 26px; border-radius: 50%; margin-top: 2px;
    display: flex; align-items: center; justify-content: center;
  }}
  .branch-a .dt-dot {{ background: var(--branch-a); }}
  .branch-b .dt-dot {{ background: var(--branch-b); }}

  /* 4) Examples Infographic (فقاعة سؤال -> سهم SVG حي -> ختم حكم متوهج) */
  .cases-list {{ display: flex; flex-direction: column; gap: {"14px" if is_vertical else "13px"}; width: 100%; }}
  .case-row {{
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    flex-direction: {"column" if is_vertical else "row"};
    align-items: {"stretch" if is_vertical else "center"};
  }}
  .case-bubble {{
    position: relative; flex: 1;
    background: var(--surface); border: 1.5px solid var(--border);
    border-radius: 20px; padding: {"15px 20px" if is_vertical else "15px 24px"};
    box-shadow: 0 10px 26px rgba(0,0,0,0.22);
    display: flex; align-items: center; gap: 12px;
  }}
  .case-bubble::before {{
    content: ""; position: absolute; left: -9px; top: 50%; transform: translateY(-50%) rotate(45deg);
    width: 14px; height: 14px; background: var(--surface);
    border-left: 1.5px solid var(--border); border-bottom: 1.5px solid var(--border);
    display: {"none" if is_vertical else "block"};
  }}
  .case-idx {{
    flex: 0 0 auto; width: 32px; height: 32px; border-radius: 50%;
    background: var(--surface2); border: 1.5px solid var(--accent);
    color: var(--accent); font-size: 16px; font-weight: 900;
    display: flex; align-items: center; justify-content: center;
  }}
  .case-q {{ font-size: {"21px" if is_vertical else "20px"}; font-weight: 700; color: var(--text); line-height: 1.42; }}
  .case-arrow-svg {{ flex: 0 0 110px; width: 110px; height: 42px; overflow: visible; display: {"none" if is_vertical else "block"}; }}
  .case-ruling-wrap {{ position: relative; flex: 0 0 auto; }}
  .case-ruling {{
    padding: 11px 22px; border-radius: 999px; font-size: {"19px" if is_vertical else "18.5px"};
    font-weight: 900; text-align: center; white-space: nowrap;
    box-shadow: 0 8px 24px rgba(0,0,0,0.26);
  }}
  .case-ruling.tag-a {{ background: var(--branch-a-bg); color: var(--branch-a); border: 2px solid var(--branch-a); }}
  .case-ruling.tag-b {{ background: var(--branch-b-bg); color: var(--branch-b); border: 2px solid var(--branch-b); }}
  .case-ruling.tag-neutral {{ background: var(--surface2); color: var(--accent); border: 2px solid var(--accent); }}

  /* 5) Steps Infographic Roadmap (مسار متعرج متصل بفقاعات خطوات) */
  .roadmap-wrap {{ position: relative; width: 100%; display: flex; flex-direction: column; gap: 14px; }}
  .roadmap-svg {{ width: 100%; height: {"16px" if is_vertical else "86px"}; overflow: visible; display: {"none" if is_vertical else "block"}; }}
  .steps-grid {{
    display: grid;
    grid-template-columns: {"1fr" if is_vertical else "repeat(4, 1fr)"};
    gap: {"16px" if is_vertical else "18px"}; width: 100%;
  }}
  .step-card {{
    position: relative;
    background: var(--surface); border: 1.5px solid var(--border);
    border-radius: 22px; padding: {"18px 20px" if is_vertical else "22px 18px"};
    display: flex; flex-direction: {"row" if is_vertical else "column"};
    align-items: {"center" if is_vertical else "center"}; text-align: {"right" if is_vertical else "center"}; gap: 12px;
    box-shadow: 0 12px 28px rgba(0,0,0,0.24);
  }}
  .step-card::before {{
    content: ""; position: absolute; top: -10px; left: 50%; transform: translateX(-50%) rotate(45deg);
    width: 16px; height: 16px; background: var(--surface);
    border-top: 1.5px solid var(--border); border-left: 1.5px solid var(--border);
    display: {"none" if is_vertical else "block"};
  }}
  .step-num {{
    flex: 0 0 auto; width: 52px; height: 52px; border-radius: 50%;
    background: linear-gradient(135deg, var(--accent), var(--accent2));
    color: #041f1a; font-size: 24px; font-weight: 900;
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 0 22px rgba(229,190,92,0.35);
  }}
  .step-card h3 {{ font-size: {"21px" if is_vertical else "20px"}; font-weight: 900; color: var(--accent2); margin-bottom: 5px; }}
  .step-card p {{ font-size: {"18px" if is_vertical else "17px"}; line-height: 1.5; color: var(--text); }}

  /* 6) Quote & Outro Infographic */
  .outro-box {{
    position: relative;
    background: var(--surface); border: 2px solid var(--accent);
    border-radius: 30px; padding: {"32px 26px" if is_vertical else "34px 44px"};
    text-align: center; box-shadow: 0 0 42px rgba(229,190,92,0.18), 0 20px 50px rgba(0,0,0,0.34);
    display: flex; flex-direction: column; align-items: center; gap: 18px;
  }}
  .outro-badge {{
    padding: 7px 22px; border-radius: 999px;
    background: linear-gradient(90deg, var(--accent), var(--accent2));
    color: #041f1a; font-size: 17px; font-weight: 900;
  }}
  .outro-quote {{
    font-size: {"30px" if is_vertical else "32px"}; font-weight: 900; line-height: 1.55;
    color: var(--accent); max-width: 920px;
  }}
  .outro-summary {{
    font-size: {"21px" if is_vertical else "20px"}; line-height: 1.6;
    color: var(--text); max-width: 860px; font-weight: 600;
  }}
  .outro-sources {{ display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; margin-top: 4px; }}
  .source-chip {{
    padding: 7px 16px; border-radius: 999px; font-size: 15.5px; font-weight: 800;
    background: var(--surface2); border: 1.5px solid var(--border); color: var(--muted);
  }}

  /* شريط الترجمة السفلية */
  .caption-bar {{
    position: absolute; bottom: {"24px" if is_vertical else "16px"}; left: 40px; right: 40px; z-index: 15;
    text-align: center; pointer-events: none;
  }}
  .caption-pill {{
    display: inline-block; max-width: 96%; padding: 8px 22px; border-radius: 999px;
    background: rgba(2, 12, 10, 0.78); border: 1px solid var(--border);
    color: #f8fafc; font-size: {"18px" if is_vertical else "17px"}; line-height: 1.48; font-weight: 700;
    backdrop-filter: blur(8px);
  }}

  /* شريط التحكم التفاعلي (عرضي أسفل الفيديو بدون تراكب — انحناء 6px) */
  #playerControls {{
    flex: 0 0 auto; width: 100%;
    z-index: 99; display: {controls_display}; flex-direction: row; flex-wrap: nowrap; align-items: center; gap: 6px;
    background: rgba(5, 22, 18, 0.96); border: 1px solid rgba(229, 190, 92, 0.42);
    border-radius: 6px; padding: 6px 10px;
    box-shadow: 0 4px 16px rgba(0,0,0,0.35); overflow-x: auto; scrollbar-width: none;
  }}
  #playerControls::-webkit-scrollbar {{ display: none; }}
  #playerControls button {{
    flex: 0 0 auto; white-space: nowrap;
    border: 1px solid rgba(255,255,255,0.16); background: rgba(255,255,255,0.08);
    color: #f8fafc; border-radius: 6px; padding: 5px 12px; font-size: 12.5px; font-weight: 700;
    cursor: pointer; font-family: inherit; line-height: 1.25;
  }}
  #playerControls button:hover {{ background: rgba(229, 190, 92, 0.25); border-color: var(--accent); }}
  #playerControls button.active-pill {{ background: var(--accent); color: #041f1a; border-color: var(--accent); }}
  #timeLabel {{ flex: 0 0 auto; white-space: nowrap; font-size: 12px; color: #cbd5e1; font-variant-numeric: tabular-nums; min-width: 72px; text-align: center; }}
  #scrubber {{ flex: 1 1 auto; min-width: 90px; accent-color: var(--accent); cursor: pointer; height: 5px; }}
  #sceneJumpPills {{ display: inline-flex; align-items: center; gap: 4px; flex: 0 0 auto; }}
  #sceneJumpPills button {{ padding: 4px 9px; min-width: 28px; text-align: center; }}
</style>
</head>
<body>
<div class="stage-shell">
  <div id="stage">
    <svg class="geo-bg" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice">
      <defs>
        <pattern id="islamicStar" width="120" height="120" patternUnits="userSpaceOnUse">
          <path d="M60 8 L74 46 L112 60 L74 74 L60 112 L46 74 L8 60 L46 46 Z" fill="none" stroke="var(--pattern)" stroke-width="1.3"/>
          <circle cx="60" cy="60" r="18" fill="none" stroke="var(--pattern)" stroke-width="1"/>
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill="url(#islamicStar)" />
    </svg>
    <!-- طبقة الفقاعات والجسيمات الإنفوجرافية الطافية (محركة حتميًا بالزمن) -->
    <svg class="ambient-svg" id="ambientSvg" viewBox="0 0 {w} {h}"></svg>
    <div class="orb orb-1" id="orb1"></div>
    <div class="orb orb-2" id="orb2"></div>
    <div id="transPulse"></div>
    <div class="top-progress"><div class="top-progress-fill" id="topProgressFill"></div></div>
    <div class="top-bar">
      <div class="brand-pill"><span class="brand-dot"></span> المغني الإنفوجرافي · <span id="discLabel"></span></div>
      <div class="scene-counter" id="sceneCounter">1 / 1</div>
    </div>
    <div id="sceneRoot"></div>
    <div class="caption-bar" id="captionBar"><span class="caption-pill" id="captionText"></span></div>
  </div>
</div>

{f'<audio id="narrationAudio" src="{_esc(audio_url)}" preload="auto"></audio>' if audio_url else ''}

<div id="playerControls">
  <button id="btnPlay" type="button">⏸ إيقاف</button>
  <button id="btnRestart" type="button" style="display:inline-flex;align-items:center;gap:5px;"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg><span>إعادة</span></button>
  <button id="btnSfx" type="button" class="active-pill" title="تفعيل أو كتم المؤثرات الصوتية الإنفوجرافية">🔔 مؤثرات</button>
  <input id="scrubber" type="range" min="0" max="100" step="0.1" value="0" />
  <span id="timeLabel">0:00 / 0:00</span>
  <span id="sceneJumpPills" style="display:inline-flex;gap:4px;"></span>
</div>

<script>
const MOTION_SCRIPT = {script_json};
const SFX_CUES = {sfx_cues_json};
const HEADLESS = {"true" if headless_export else "false"};
const DEFAULT_SFX = {"true" if with_sfx else "false"};
const STAGE_W = {w};
const STAGE_H = {h};
const IS_VERT = {"true" if is_vertical else "false"};
const TOTAL_DUR = Math.max(1, Number(MOTION_SCRIPT.total_duration || 30));
const SCENES = Array.isArray(MOTION_SCRIPT.scenes) ? MOTION_SCRIPT.scenes : [];

const stageEl = document.getElementById('stage');
const rootEl = document.getElementById('sceneRoot');
const fillEl = document.getElementById('topProgressFill');
const counterEl = document.getElementById('sceneCounter');
const discEl = document.getElementById('discLabel');
const captionBar = document.getElementById('captionBar');
const captionText = document.getElementById('captionText');
const orb1 = document.getElementById('orb1');
const orb2 = document.getElementById('orb2');
const transPulse = document.getElementById('transPulse');
const ambientSvg = document.getElementById('ambientSvg');
const audioEl = document.getElementById('narrationAudio');
const scrubber = document.getElementById('scrubber');
const timeLabel = document.getElementById('timeLabel');
const btnPlay = document.getElementById('btnPlay');
const btnRestart = document.getElementById('btnRestart');
const btnSfx = document.getElementById('btnSfx');
const jumpBox = document.getElementById('sceneJumpPills');

if (discEl) discEl.textContent = MOTION_SCRIPT.discipline || 'شرح إنفوجرافي مرئي';
if (scrubber) scrubber.max = String(TOTAL_DUR);

// ===== 1. طبقة الفقاعات والنجوم الطافية الحتمية (SVG Ambient Bubbles) =====
const BUBBLES = [];
for (let i = 0; i < 18; i++) {{
  const seed = (i + 1) * 9301 + 49297;
  const rx = ((seed * 37) % 1000) / 1000;
  const ry = ((seed * 73) % 1000) / 1000;
  const r = 8 + (i % 5) * 9;
  const speed = 14 + (i % 4) * 9;
  const isRing = i % 3 === 0;
  const isStar = i % 5 === 0;
  const el = document.createElementNS('http://www.w3.org/2000/svg', isStar ? 'path' : 'circle');
  if (isStar) {{
    el.setAttribute('d', 'M0,-10 L2.6,-2.6 L10,0 L2.6,2.6 L0,10 L-2.6,2.6 L-10,0 L-2.6,-2.6 Z');
    el.setAttribute('fill', i % 2 === 0 ? 'var(--accent)' : 'var(--accent2)');
    el.setAttribute('opacity', '0.28');
  }} else {{
    el.setAttribute('r', String(r));
    if (isRing) {{
      el.setAttribute('fill', 'none');
      el.setAttribute('stroke', i % 2 === 0 ? 'var(--accent)' : 'var(--accent2)');
      el.setAttribute('stroke-width', '1.8');
      el.setAttribute('opacity', '0.20');
    }} else {{
      el.setAttribute('fill', i % 2 === 0 ? 'var(--accent)' : 'var(--accent2)');
      el.setAttribute('opacity', '0.10');
    }}
  }}
  ambientSvg.appendChild(el);
  BUBBLES.push({{ el, bx: rx * STAGE_W, by: ry * STAGE_H, r, speed, phase: i * 1.1, isStar }});
}}

// ===== 2. محرك المؤثرات الصوتية الإنفوجرافية الحي (Web Audio API) =====
let sfxEnabled = DEFAULT_SFX && !HEADLESS;
let audioCtx = null;
function ensureAudioCtx() {{
  if (HEADLESS || !sfxEnabled) return null;
  try {{
    if (!audioCtx) {{
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (Ctx) audioCtx = new Ctx();
    }}
    if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume().catch(() => {{}});
    return audioCtx;
  }} catch (e) {{ return null; }}
}}
function playSfx(kind) {{
  const ctx = ensureAudioCtx();
  if (!ctx || ctx.state !== 'running') return;
  const now = ctx.currentTime;
  const gainMaster = audioEl && !audioEl.paused ? 0.24 : 0.45;
  try {{
    if (kind === 'whoosh') {{
      const dur = 0.28;
      const buf = ctx.createBuffer(1, Math.floor(ctx.sampleRate * dur), ctx.sampleRate);
      const data = buf.getChannelData(0);
      for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
      const src = ctx.createBufferSource(); src.buffer = buf;
      const flt = ctx.createBiquadFilter(); flt.type = 'bandpass'; flt.Q.value = 1.6;
      flt.frequency.setValueAtTime(280, now);
      flt.frequency.exponentialRampToValueAtTime(1150, now + dur * 0.5);
      flt.frequency.exponentialRampToValueAtTime(340, now + dur);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.001, now);
      g.gain.linearRampToValueAtTime(0.28 * gainMaster, now + dur * 0.45);
      g.gain.exponentialRampToValueAtTime(0.001, now + dur);
      src.connect(flt); flt.connect(g); g.connect(ctx.destination);
      src.start(now); src.stop(now + dur);
    }} else if (kind === 'pop') {{
      const osc = ctx.createOscillator(); const g = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(340, now);
      osc.frequency.exponentialRampToValueAtTime(680, now + 0.045);
      osc.frequency.exponentialRampToValueAtTime(420, now + 0.095);
      g.gain.setValueAtTime(0.001, now);
      g.gain.linearRampToValueAtTime(0.32 * gainMaster, now + 0.015);
      g.gain.exponentialRampToValueAtTime(0.001, now + 0.10);
      osc.connect(g); g.connect(ctx.destination);
      osc.start(now); osc.stop(now + 0.11);
    }} else if (kind === 'arrow') {{
      const osc = ctx.createOscillator(); const g = ctx.createGain();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(480, now);
      osc.frequency.exponentialRampToValueAtTime(920, now + 0.14);
      g.gain.setValueAtTime(0.001, now);
      g.gain.linearRampToValueAtTime(0.20 * gainMaster, now + 0.04);
      g.gain.exponentialRampToValueAtTime(0.001, now + 0.16);
      osc.connect(g); g.connect(ctx.destination);
      osc.start(now); osc.stop(now + 0.17);
    }} else if (kind === 'stamp') {{
      [523.25, 783.99].forEach((f, i) => {{
        const osc = ctx.createOscillator(); const g = ctx.createGain();
        osc.type = 'sine'; osc.frequency.setValueAtTime(f, now + i * 0.055);
        g.gain.setValueAtTime(0.001, now + i * 0.055);
        g.gain.linearRampToValueAtTime(0.26 * gainMaster, now + i * 0.055 + 0.015);
        g.gain.exponentialRampToValueAtTime(0.001, now + i * 0.055 + 0.22);
        osc.connect(g); g.connect(ctx.destination);
        osc.start(now + i * 0.055); osc.stop(now + i * 0.055 + 0.24);
      }});
    }} else if (kind === 'sparkle') {{
      [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {{
        const osc = ctx.createOscillator(); const g = ctx.createGain();
        osc.type = 'sine'; osc.frequency.setValueAtTime(f, now + i * 0.065);
        g.gain.setValueAtTime(0.001, now + i * 0.065);
        g.gain.linearRampToValueAtTime(0.22 * gainMaster, now + i * 0.065 + 0.02);
        g.gain.exponentialRampToValueAtTime(0.001, now + i * 0.065 + 0.36);
        osc.connect(g); g.connect(ctx.destination);
        osc.start(now + i * 0.065); osc.stop(now + i * 0.065 + 0.38);
      }});
    }}
  }} catch (e) {{}}
}}
if (btnSfx) {{
  const syncSfxBtn = () => {{
    btnSfx.classList.toggle('active-pill', sfxEnabled);
    btnSfx.textContent = sfxEnabled ? '🔔 مؤثرات' : '🔕 صامت';
  }};
  syncSfxBtn();
  btnSfx.addEventListener('click', () => {{
    sfxEnabled = !sfxEnabled;
    syncSfxBtn();
    if (sfxEnabled) {{ ensureAudioCtx(); playSfx('pop'); }}
  }});
}}
document.addEventListener('pointerdown', () => {{ ensureAudioCtx(); }}, {{ passive: true }});

function fitStage() {{
  if (HEADLESS) {{ stageEl.style.transform = 'none'; return; }}
  const shell = document.querySelector('.stage-shell');
  const cw = Math.max(120, (shell ? shell.clientWidth : window.innerWidth) - 4);
  const ch = Math.max(90, (shell ? shell.clientHeight : window.innerHeight - 54) - 4);
  const s = Math.min(cw / STAGE_W, ch / STAGE_H);
  stageEl.style.transform = `scale(${{s}})`;
}}
window.addEventListener('resize', fitStage);
fitStage(); setTimeout(fitStage, 60);

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function easeOutCubic(x) {{ x = clamp(x, 0, 1); return 1 - Math.pow(1 - x, 3); }}
function easeOutBack(x) {{
  x = clamp(x, 0, 1);
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
}}
function escHtml(s) {{
  return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}}
function fmtTime(sec) {{
  sec = Math.max(0, Math.floor(sec));
  const m = Math.floor(sec / 60), s = sec % 60;
  return `${{m}}:${{s < 10 ? '0' : ''}}${{s}}`;
}}

// تقييم نقطة على منحنى بيزيه ثلاثي لتحريك نقاط الضوء المتوهجة على المسارات والأسهم!
function cubicBezierPt(p0, p1, p2, p3, u) {{
  const m = 1 - u;
  return {{
    x: m*m*m*p0.x + 3*m*m*u*p1.x + 3*m*u*u*p2.x + u*u*u*p3.x,
    y: m*m*m*p0.y + 3*m*m*u*p1.y + 3*m*u*u*p2.y + u*u*u*p3.y,
  }};
}}

let currentSceneIdx = -1;
let animItems = [];
let flowParticles = [];
let seqHighlights = [];
let rotators = [];

function buildSceneDOM(sc) {{
  let html = '';
  const hd = `
    <div class="scene-heading" data-anim="up" data-delay="0.04">
      ${{escHtml(sc.heading)}}
      <svg class="heading-underline" viewBox="0 0 220 14">
        <path data-draw="230" data-delay="0.14" d="M12 7 Q110 15 208 7" fill="none" stroke="var(--accent)" stroke-width="4" stroke-linecap="round" stroke-dasharray="230" stroke-dashoffset="230"/>
        <circle data-anim="pop" data-delay="0.34" cx="110" cy="10" r="4.5" fill="var(--accent2)"/>
      </svg>
    </div>`;

  if (sc.type === 'title') {{
    html = `
      <div class="sc-title">
        <div class="title-emblem" data-anim="pop" data-delay="0.06">
          <svg viewBox="0 0 112 112">
            <circle data-rot="22" cx="56" cy="56" r="50" fill="none" stroke="var(--accent)" stroke-width="2" stroke-dasharray="8 7" opacity="0.72"/>
            <circle data-rot="-30" cx="56" cy="56" r="39" fill="none" stroke="var(--accent2)" stroke-width="2" stroke-dasharray="16 8" opacity="0.65"/>
          </svg>
          <div class="title-emblem-core">✦</div>
        </div>
        ${{sc.badge ? `<div class="badge" data-anim="pop" data-delay="0.18">${{escHtml(sc.badge)}}</div>` : ''}}
        <h1 data-anim="up" data-delay="0.32">${{escHtml(sc.heading)}}</h1>
        <svg style="width:280px;height:16px;overflow:visible;" viewBox="0 0 280 16">
          <path data-draw="270" data-delay="0.50" d="M10 8 Q140 16 270 8" fill="none" stroke="var(--accent)" stroke-width="4" stroke-linecap="round" stroke-dasharray="270" stroke-dashoffset="270"/>
        </svg>
        ${{sc.subtitle ? `<p class="sub" data-anim="up" data-delay="0.62">${{escHtml(sc.subtitle)}}</p>` : ''}}
        <div class="title-float-bubbles">
          ${{sc.tag ? `<div class="tag-pill" data-anim="pop" data-delay="0.88">💡 ${{escHtml(sc.tag)}}</div>` : ''}}
          <div class="speech-bubble" data-anim="pop" data-delay="1.08" style="border-color:var(--accent2);color:var(--accent2);">🧭 مسار إنفوجرافي تفاعلي</div>
        </div>
      </div>`;

  }} else if (sc.type === 'pillars') {{
    const items = sc.items || [];
    const n = Math.max(1, items.length);
    const cols = items.map((it, i) => `
      <div class="pillar-col">
        <div class="speech-bubble" data-anim="pop" data-delay="${{(0.22 + i * 0.45).toFixed(2)}}">المسار ${{i + 1}}</div>
        <div class="pillar-card sheen-card" data-anim="pop" data-sheen="1" data-seq="${{i}}" data-delay="${{(0.30 + i * 0.45).toFixed(2)}}">
          <div class="pillar-ring-wrap">
            <svg viewBox="0 0 72 72">
              <circle cx="36" cy="36" r="32" fill="none" stroke="var(--border)" stroke-width="3"/>
              <circle data-draw="202" data-delay="${{(0.42 + i * 0.45).toFixed(2)}}" cx="36" cy="36" r="32" fill="none" stroke="var(--accent)" stroke-width="3.5" stroke-linecap="round" stroke-dasharray="202" stroke-dashoffset="202"/>
            </svg>
            <div class="pillar-icon-core">${{escHtml(it.icon || (i + 1))}}</div>
          </div>
          <div>
            <h3>${{escHtml(it.title)}}</h3>
            <p>${{escHtml(it.desc)}}</p>
          </div>
        </div>
      </div>`).join('');

    // أسهم ومسارات منحنية علوية تصل بين المحاور من اليمين لليسار
    let connSvg = '';
    if (!IS_VERT && n >= 2) {{
      const segs = [];
      for (let i = 0; i < n - 1; i++) {{
        const x1 = 1000 - ((i + 0.5) / n) * 1000;
        const x2 = 1000 - ((i + 1.5) / n) * 1000;
        const xm = (x1 + x2) / 2;
        const dly = (0.58 + i * 0.45).toFixed(2);
        segs.push(`
          <path data-draw="420" data-delay="${{dly}}" d="M${{x1}} 42 Q${{xm}} 4 ${{x2 + 12}} 42" fill="none" stroke="var(--accent2)" stroke-width="3.2" stroke-dasharray="420" stroke-dashoffset="420" stroke-linecap="round"/>
          <polygon data-anim="pop" data-delay="${{(parseFloat(dly) + 0.32).toFixed(2)}}" points="${{x2}},42 ${{x2+16}},34 ${{x2+13}},49" fill="var(--accent)"/>
          <circle data-flow="q" data-p0="${{x1}},42" data-p1="${{xm}},4" data-p2="${{x2+12}},42" data-delay="${{dly}}" r="5.5" fill="var(--accent)" opacity="0"/>
        `);
      }}
      connSvg = `<svg class="pillars-track-svg" viewBox="0 0 1000 52" preserveAspectRatio="none">${{segs.join('')}}</svg>`;
    }}
    html = `${{hd}}<div class="pillars-wrap">${{connSvg}}<div class="pillars-grid">${{cols}}</div></div>`;

  }} else if (sc.type === 'decision_tree') {{
    const ba = sc.branch_a || {{}};
    const bb = sc.branch_b || {{}};
    const ptsA = (ba.points || []).map((p, i) => `
      <div class="dt-point" data-anim="slideR" data-seq="${{i}}" data-delay="${{(1.45 + i * 0.45).toFixed(2)}}">
        <span class="dt-dot">
          <svg width="16" height="16" viewBox="0 0 20 20"><path data-draw="26" data-delay="${{(1.55 + i * 0.45).toFixed(2)}}" d="M4 10 L8.5 14.5 L16 6" fill="none" stroke="#041f1a" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="26" stroke-dashoffset="26"/></svg>
        </span>
        <span>${{escHtml(p)}}</span>
      </div>`).join('');
    const ptsB = (bb.points || []).map((p, i) => `
      <div class="dt-point" data-anim="slideL" data-seq="${{i + (ba.points || []).length}}" data-delay="${{(2.30 + i * 0.45).toFixed(2)}}">
        <span class="dt-dot">
          <svg width="16" height="16" viewBox="0 0 20 20"><path data-draw="26" data-delay="${{(2.40 + i * 0.45).toFixed(2)}}" d="M4 10 L8.5 14.5 L16 6" fill="none" stroke="#041f1a" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="26" stroke-dashoffset="26"/></svg>
        </span>
        <span>${{escHtml(p)}}</span>
      </div>`).join('');
    const pillA = escHtml(ba.badge || ba.label || 'المسار الأول');
    const pillB = escHtml(bb.badge || bb.label || 'المسار الثاني');
    html = `${{hd}}
      <div class="dt-wrap">
        <div class="dt-root-wrap">
          <div class="dt-root sheen-card" data-anim="pop" data-sheen="1" data-delay="0.22">⚖️ ${{escHtml(sc.root_label || sc.heading)}}</div>
        </div>
        <svg class="dt-svg" viewBox="0 0 1000 94" preserveAspectRatio="none">
          <!-- مسار الفرع الأول (يمين - منحنى بيزيه متوهج) -->
          <path data-draw="420" data-delay="0.60" d="M500 2 C500 54, 755 24, 755 82" fill="none" stroke="var(--branch-a)" stroke-width="4.5" stroke-linecap="round" stroke-dasharray="420" stroke-dashoffset="420"/>
          <polygon data-anim="pop" data-delay="0.92" points="755,92 745,76 765,76" fill="var(--branch-a)"/>
          <circle data-flow="c" data-p0="500,2" data-p1="500,54" data-p2="755,24" data-p3="755,82" data-delay="0.62" r="6.5" fill="var(--branch-a)" opacity="0"/>
          <!-- فقاعة مسار الفرع الأول -->
          <g data-anim="pop" data-delay="0.88">
            <rect x="610" y="18" width="166" height="32" rx="16" fill="var(--surface2)" stroke="var(--branch-a)" stroke-width="1.8"/>
            <text x="693" y="39" text-anchor="middle" fill="var(--branch-a)" font-size="14" font-weight="800">${{pillA}}</text>
          </g>
          <!-- مسار الفرع الثاني (يسار - منحنى بيزيه متوهج) -->
          <path data-draw="420" data-delay="0.80" d="M500 2 C500 54, 245 24, 245 82" fill="none" stroke="var(--branch-b)" stroke-width="4.5" stroke-linecap="round" stroke-dasharray="420" stroke-dashoffset="420"/>
          <polygon data-anim="pop" data-delay="1.12" points="245,92 235,76 255,76" fill="var(--branch-b)"/>
          <circle data-flow="c" data-p0="500,2" data-p1="500,54" data-p2="245,24" data-p3="245,82" data-delay="0.82" r="6.5" fill="var(--branch-b)" opacity="0"/>
          <!-- فقاعة مسار الفرع الثاني -->
          <g data-anim="pop" data-delay="1.08">
            <rect x="224" y="18" width="166" height="32" rx="16" fill="var(--surface2)" stroke="var(--branch-b)" stroke-width="1.8"/>
            <text x="307" y="39" text-anchor="middle" fill="var(--branch-b)" font-size="14" font-weight="800">${{pillB}}</text>
          </g>
        </svg>
        <div class="dt-branches">
          <div class="dt-branch branch-a sheen-card" data-anim="pop" data-sheen="1" data-delay="0.98">
            <div class="dt-branch-head">
              <div class="dt-branch-title">✦ ${{escHtml(ba.label)}}</div>
              ${{ba.badge ? `<span class="dt-branch-badge">${{escHtml(ba.badge)}}</span>` : ''}}
            </div>
            ${{ptsA}}
          </div>
          <div class="dt-branch branch-b sheen-card" data-anim="pop" data-sheen="1" data-delay="1.22">
            <div class="dt-branch-head">
              <div class="dt-branch-title">✦ ${{escHtml(bb.label)}}</div>
              ${{bb.badge ? `<span class="dt-branch-badge">${{escHtml(bb.badge)}}</span>` : ''}}
            </div>
            ${{ptsB}}
          </div>
        </div>
      </div>`;

  }} else if (sc.type === 'examples') {{
    const rows = (sc.cases || []).map((c, i) => {{
      const d = 0.30 + i * 0.58;
      const strokeCol = c.tag === 'a' ? 'var(--branch-a)' : (c.tag === 'b' ? 'var(--branch-b)' : 'var(--accent)');
      return `
      <div class="case-row">
        <div class="case-bubble sheen-card" data-anim="slideR" data-sheen="1" data-seq="${{i}}" data-delay="${{d.toFixed(2)}}">
          <span class="case-idx">${{i + 1}}</span>
          <div class="case-q">${{escHtml(c.case)}}</div>
        </div>
        <svg class="case-arrow-svg" viewBox="0 0 110 42">
          <path data-draw="100" data-delay="${{(d + 0.16).toFixed(2)}}" d="M104 21 L14 21" fill="none" stroke="${{strokeCol}}" stroke-width="3.5" stroke-linecap="round" stroke-dasharray="100" stroke-dashoffset="100"/>
          <polygon data-anim="pop" data-delay="${{(d + 0.34).toFixed(2)}}" points="4,21 20,12 20,30" fill="${{strokeCol}}"/>
          <circle data-flow="q" data-p0="104,21" data-p1="59,21" data-p2="14,21" data-delay="${{(d + 0.18).toFixed(2)}}" r="5" fill="var(--accent)" opacity="0"/>
        </svg>
        <div class="case-ruling-wrap" data-anim="pop" data-delay="${{(d + 0.36).toFixed(2)}}">
          <div class="case-ruling tag-${{escHtml(c.tag || 'neutral')}}">${{escHtml(c.ruling)}}</div>
        </div>
      </div>`;
    }}).join('');
    html = `${{hd}}<div class="cases-list">${{rows}}</div>`;

  }} else if (sc.type === 'steps') {{
    const steps = sc.steps || [];
    const n = Math.max(1, steps.length);
    let trackSvg = '';
    if (!IS_VERT) {{
      const pts = [];
      const nodes = [];
      for (let i = 0; i < n; i++) {{
        const cx = 1000 - ((i + 0.5) / n) * 1000;
        const cy = i % 2 === 0 ? 54 : 30;
        pts.push({{ cx, cy }});
        nodes.push(`
          <circle data-anim="pop" data-delay="${{(0.26 + i * 0.50).toFixed(2)}}" cx="${{cx}}" cy="${{cy}}" r="16" fill="var(--surface2)" stroke="var(--accent)" stroke-width="3.5"/>
          <circle data-anim="pop" data-delay="${{(0.30 + i * 0.50).toFixed(2)}}" cx="${{cx}}" cy="${{cy}}" r="7" fill="var(--accent2)"/>
        `);
      }}
      let pathD = `M${{pts[0].cx}} ${{pts[0].cy}}`;
      for (let i = 1; i < pts.length; i++) {{
        const prev = pts[i - 1], cur = pts[i];
        const xm = (prev.cx + cur.cx) / 2;
        pathD += ` C${{xm}} ${{prev.cy}}, ${{xm}} ${{cur.cy}}, ${{cur.cx}} ${{cur.cy}}`;
      }}
      trackSvg = `
        <svg class="roadmap-svg" viewBox="0 0 1000 86" preserveAspectRatio="none">
          <path d="${{pathD}}" fill="none" stroke="var(--border)" stroke-width="6" stroke-dasharray="10 8" stroke-linecap="round"/>
          <path data-draw="1100" data-delay="0.18" d="${{pathD}}" fill="none" stroke="var(--accent)" stroke-width="4.5" stroke-linecap="round" stroke-dasharray="1100" stroke-dashoffset="1100"/>
          ${{nodes.join('')}}
        </svg>`;
    }}
    const cards = steps.map((st, i) => `
      <div class="step-card sheen-card" data-anim="pop" data-sheen="1" data-seq="${{i}}" data-delay="${{(0.34 + i * 0.52).toFixed(2)}}">
        <div class="step-num">${{escHtml(st.step || (i + 1))}}</div>
        <div>
          <h3>${{escHtml(st.title)}}</h3>
          <p>${{escHtml(st.desc)}}</p>
        </div>
      </div>`).join('');
    html = `${{hd}}<div class="roadmap-wrap">${{trackSvg}}<div class="steps-grid">${{cards}}</div></div>`;

  }} else {{
    const srcs = (sc.sources || []).map((s, i) => `<span class="source-chip" data-anim="pop" data-delay="${{(0.98 + i * 0.22).toFixed(2)}}">📚 ${{escHtml(s)}}</span>`).join('');
    html = `${{hd}}
      <div class="outro-box sheen-card" data-anim="pop" data-sheen="1" data-delay="0.18">
        <div class="outro-badge" data-anim="pop" data-delay="0.32">✦ الخلاصة الحافظة ✦</div>
        ${{sc.quote ? `<div class="outro-quote" data-anim="up" data-delay="0.46">${{escHtml(sc.quote)}}</div>` : ''}}
        ${{sc.rule_summary ? `<div class="outro-summary" data-anim="up" data-delay="0.72">${{escHtml(sc.rule_summary)}}</div>` : ''}}
        ${{srcs ? `<div class="outro-sources">${{srcs}}</div>` : ''}}
      </div>`;
  }}

  rootEl.innerHTML = html;
  animItems = [...rootEl.querySelectorAll('[data-anim], [data-draw]')];
  flowParticles = [...rootEl.querySelectorAll('[data-flow]')];
  seqHighlights = [...rootEl.querySelectorAll('[data-seq]')];
  rotators = [...rootEl.querySelectorAll('[data-rot]')];
}}

let lastCueCursorT = -1;

function triggerSfxBetween(prevT, curT) {{
  if (HEADLESS || !sfxEnabled || curT <= prevT || curT - prevT > 0.6) return;
  for (const c of SFX_CUES) {{
    if (c.t > prevT && c.t <= curT) playSfx(c.k);
  }}
}}

function applyTime(globalSec, isLivePlayback = false) {{
  const t = clamp(Number(globalSec) || 0, 0, TOTAL_DUR);
  if (isLivePlayback && lastCueCursorT >= 0) {{
    triggerSfxBetween(lastCueCursorT, t);
  }}
  lastCueCursorT = t;

  fillEl.style.width = `${{(t / TOTAL_DUR) * 100}}%`;
  orb1.style.transform = `translate(${{Math.sin(t * 0.55) * 34}}px, ${{Math.cos(t * 0.42) * 26}}px)`;
  orb2.style.transform = `translate(${{Math.cos(t * 0.48) * 32}}px, ${{Math.sin(t * 0.38) * 28}}px)`;

  // تحريك الفقاعات والنجوم الطافية حتميًا بالزمن
  for (const b of BUBBLES) {{
    const y = ((b.by - t * b.speed) % (STAGE_H + 80) + (STAGE_H + 80)) % (STAGE_H + 80) - 40;
    const x = b.bx + Math.sin(t * 0.9 + b.phase) * 22;
    if (b.isStar) {{
      const rot = (t * 24 + b.phase * 40) % 360;
      const sc = 0.8 + 0.35 * Math.sin(t * 2.2 + b.phase);
      b.el.setAttribute('transform', `translate(${{x.toFixed(1)}},${{y.toFixed(1)}}) rotate(${{rot.toFixed(1)}}) scale(${{sc.toFixed(2)}})`);
    }} else {{
      b.el.setAttribute('cx', x.toFixed(1));
      b.el.setAttribute('cy', y.toFixed(1));
    }}
  }}

  let idx = SCENES.length - 1;
  for (let i = 0; i < SCENES.length; i++) {{
    if (t < SCENES[i].end_sec) {{ idx = i; break; }}
  }}
  const sc = SCENES[idx] || SCENES[0];
  if (!sc) return;

  if (idx !== currentSceneIdx) {{
    currentSceneIdx = idx;
    buildSceneDOM(sc);
    counterEl.textContent = `${{idx + 1}} / ${{SCENES.length}}`;
    if (jumpBox) {{
      [...jumpBox.children].forEach((b, bi) => b.classList.toggle('active-pill', bi === idx));
    }}
  }}

  const localT = Math.max(0, t - sc.start_sec);
  const remT = Math.max(0, sc.end_sec - t);
  const fadeOut = remT < 0.32 && idx < SCENES.length - 1 ? clamp(remT / 0.32, 0, 1) : 1;
  const enterZoom = 1 + (1 - easeOutCubic(clamp(localT / 0.42, 0, 1))) * 0.035;
  rootEl.style.opacity = String(fadeOut);
  rootEl.style.transform = `scale(${{enterZoom.toFixed(4)}})`;

  // حلقة نبض انتقال سينمائي في بداية كل مشهد
  const pulseP = clamp(localT / 0.55, 0, 1);
  if (pulseP < 1) {{
    transPulse.style.opacity = String(((1 - pulseP) * 0.42).toFixed(3));
    transPulse.style.transform = `scale(${{(0.4 + pulseP * 4.8).toFixed(3)}})`;
  }} else {{
    transPulse.style.opacity = '0';
  }}

  // تدوير الحلقات الزخرفية
  for (const rEl of rotators) {{
    const spd = parseFloat(rEl.dataset.rot || '20');
    rEl.setAttribute('transform', `rotate(${{(t * spd).toFixed(1)}} 56 56)`);
  }}

  for (const el of animItems) {{
    const delay = parseFloat(el.dataset.delay || '0');
    const p = clamp((localT - delay) / 0.48, 0, 1);
    if (el.dataset.draw) {{
      const totalLen = parseFloat(el.dataset.draw || '360');
      el.setAttribute('stroke-dashoffset', String((totalLen * (1 - easeOutCubic(p))).toFixed(2)));
      continue;
    }}
    const kind = el.dataset.anim;
    el.style.opacity = String(easeOutCubic(p));
    if (kind === 'pop') {{
      const s = 0.80 + 0.20 * easeOutBack(p);
      el.style.transform = `translateY(${{((1 - easeOutCubic(p)) * 18).toFixed(2)}}px) scale(${{s.toFixed(4)}})`;
    }} else if (kind === 'slideR') {{
      el.style.transform = `translateX(${{((1 - easeOutCubic(p)) * 34).toFixed(2)}}px)`;
    }} else if (kind === 'slideL') {{
      el.style.transform = `translateX(${{(-(1 - easeOutCubic(p)) * 34).toFixed(2)}}px)`;
    }} else {{
      el.style.transform = `translateY(${{((1 - easeOutCubic(p)) * 22).toFixed(2)}}px)`;
    }}
    if (el.dataset.sheen) {{
      const sp = clamp((localT - delay - 0.30) / 0.70, 0, 1);
      el.style.setProperty('--sheen', sp.toFixed(3));
    }}
  }}

  // تحريك نقاط الضوء المتوهجة المستمرة على المسارات والأسهم
  for (const dot of flowParticles) {{
    const delay = parseFloat(dot.dataset.delay || '0');
    if (localT < delay + 0.25) {{
      dot.setAttribute('opacity', '0');
      continue;
    }}
    const u = ((localT - delay - 0.25) * 0.72) % 1.0;
    const parsePt = (s) => {{ const a = (s || '0,0').split(','); return {{ x: parseFloat(a[0]), y: parseFloat(a[1]) }}; }};
    let pt;
    if (dot.dataset.flow === 'c') {{
      pt = cubicBezierPt(parsePt(dot.dataset.p0), parsePt(dot.dataset.p1), parsePt(dot.dataset.p2), parsePt(dot.dataset.p3), u);
    }} else {{
      const p0 = parsePt(dot.dataset.p0), p1 = parsePt(dot.dataset.p1), p2 = parsePt(dot.dataset.p2);
      const m = 1 - u;
      pt = {{ x: m*m*p0.x + 2*m*u*p1.x + u*u*p2.x, y: m*m*p0.y + 2*m*u*p1.y + u*u*p2.y }};
    }}
    dot.setAttribute('cx', pt.x.toFixed(1));
    dot.setAttribute('cy', pt.y.toFixed(1));
    dot.setAttribute('opacity', String((Math.sin(Math.PI * u) * 0.95).toFixed(2)));
  }}

  // إبراز تسلسلي ناعم للعنصر المشروح حاليًا
  if (seqHighlights.length > 0 && localT > 1.2) {{
    const activeWindow = Math.max(0.5, sc.duration - 1.4);
    const activeIdx = Math.min(seqHighlights.length - 1, Math.floor(((localT - 1.2) / activeWindow) * seqHighlights.length));
    seqHighlights.forEach((el, i) => el.classList.toggle('active-glow', i === activeIdx));
  }}

  // شريط الترجمة السفلية المتزامن
  const narr = String(sc.narration || '').trim();
  if (narr) {{
    captionBar.style.display = 'block';
    const sentences = narr.split(/(?<=[.؟!،:])\\s+/).filter(Boolean);
    const sIdx = Math.min(sentences.length - 1, Math.floor((localT / Math.max(0.5, sc.duration)) * sentences.length));
    captionText.textContent = sentences[sIdx] || narr;
  }} else {{
    captionBar.style.display = 'none';
  }}

  if (scrubber && document.activeElement !== scrubber) scrubber.value = String(t);
  if (timeLabel) timeLabel.textContent = `${{fmtTime(t)}} / ${{fmtTime(TOTAL_DUR)}}`;
}}

window.__setMotionTime = function(sec) {{
  applyTime(sec, false);
}};

if (jumpBox && !HEADLESS) {{
  SCENES.forEach((sc, i) => {{
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = String(i + 1);
    b.title = sc.heading || `مشهد ${{i + 1}}`;
    b.addEventListener('click', () => {{ ensureAudioCtx(); seekTo(sc.start_sec + 0.01); }});
    jumpBox.appendChild(b);
  }});
}}

let playing = !HEADLESS;
let playTime = 0;
let lastFrameTs = null;

function seekTo(sec) {{
  playTime = clamp(sec, 0, TOTAL_DUR);
  lastCueCursorT = playTime;
  if (audioEl && !isNaN(audioEl.duration)) {{
    try {{ audioEl.currentTime = Math.min(playTime, Math.max(0, audioEl.duration - 0.05)); }} catch(e) {{}}
  }}
  applyTime(playTime, false);
}}

if (btnPlay) {{
  btnPlay.addEventListener('click', () => {{
    ensureAudioCtx();
    playing = !playing;
    if (playing && playTime >= TOTAL_DUR - 0.05) seekTo(0);
    btnPlay.textContent = playing ? '⏸ إيقاف' : '▶ تشغيل';
    if (audioEl) {{
      if (playing) audioEl.play().catch(() => {{}});
      else audioEl.pause();
    }}
    lastFrameTs = null;
  }});
}}
if (btnRestart) {{
  btnRestart.addEventListener('click', () => {{
    ensureAudioCtx();
    seekTo(0);
    playing = true;
    if (btnPlay) btnPlay.textContent = '⏸ إيقاف';
    if (audioEl) audioEl.play().catch(() => {{}});
    lastFrameTs = null;
  }});
}}
if (scrubber) {{
  scrubber.addEventListener('input', () => seekTo(parseFloat(scrubber.value || '0')));
}}

function tick(ts) {{
  if (playing) {{
    if (audioEl && !audioEl.paused && !audioEl.ended && audioEl.currentTime > 0) {{
      playTime = audioEl.currentTime;
    }} else if (lastFrameTs !== null) {{
      playTime += (ts - lastFrameTs) / 1000;
    }}
    lastFrameTs = ts;
    if (playTime >= TOTAL_DUR) {{
      playTime = TOTAL_DUR;
      playing = false;
      if (btnPlay) btnPlay.textContent = '▶ إعادة';
      if (audioEl) audioEl.pause();
    }}
    applyTime(playTime, true);
  }} else {{
    lastFrameTs = null;
  }}
  if (!HEADLESS) requestAnimationFrame(tick);
}}

applyTime(0, false);
if (!HEADLESS) {{
  if (audioEl) audioEl.play().catch(() => {{}});
  requestAnimationFrame(tick);
}}
</script>
</body>
</html>"""


def probe_audio_duration(audio_path: str) -> float:
    """قياس المدة الدقيقة لملف صوتي عبر ffprobe بالثواني."""
    ffprobe = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
    if not ffprobe or not os.path.exists(audio_path):
        return 0.0
    try:
        out = subprocess.check_output(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)],
            stderr=subprocess.DEVNULL, timeout=15,
        ).decode("utf-8", "ignore").strip()
        return max(0.0, float(out))
    except Exception:
        return 0.0


def concat_scene_audios(audio_files: List[str], out_mp3_path: str, gap_sec: float = 0.35) -> Tuple[bool, List[float]]:
    """دمج المقاطع الصوتية للمشاهد بالتتابع مع وقفة طبيعية خفيفة وإرجاع المدة الدقيقة لكل مشهد."""
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if not ffmpeg or not audio_files:
        return False, []
    durations = [probe_audio_duration(p) for p in audio_files]
    cmd = [ffmpeg, "-y"]
    for p in audio_files:
        cmd += ["-i", p]
    # إضافة صمت قصير بين المشاهد وإخراج MP3 موحد
    n = len(audio_files)
    filter_parts = []
    concat_inputs = []
    for i in range(n):
        filter_parts.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=mono,apad=pad_dur={gap_sec}[a{i}]")
        concat_inputs.append(f"[a{i}]")
    filter_complex = ";".join(filter_parts) + f";{''.join(concat_inputs)}concat=n={n}:v=0:a=1[outa]"
    cmd += ["-filter_complex", filter_complex, "-map", "[outa]", "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3_path)]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    if proc.returncode != 0:
        return False, durations
    return True, [round(d + gap_sec, 2) for d in durations]


def export_motion_to_mp4(
    html_path: str,
    out_mp4_path: str,
    total_duration: float,
    aspect: str = "16:9",
    audio_path: Optional[str] = None,
    fps: int = 24,
    script: Optional[Dict[str, Any]] = None,
    with_sfx: bool = True,
    motion_style: str = "flat_kinetic_mix",
    user_sfx_dir: Optional[Path] = None,
    custom_sfx_folder: str = "",
) -> Dict[str, Any]:
    """تصدير موشن جرافيك حتمي الإطارات إلى فيديو MP4 (H.264 + AAC) مع دمج التعليق الصوتي والمؤثرات الصوتية من مجلد الأصوات."""
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if not ffmpeg:
        raise RuntimeError("أداة ffmpeg غير مثبّتة على النظام لتصدير الفيديو")

    from playwright.sync_api import sync_playwright

    is_vertical = str(aspect or "16:9").strip() == "9:16"
    w, h = (720, 1280) if is_vertical else (1280, 720)
    fps = max(15, min(30, int(fps or 24)))
    dur = max(2.0, min(180.0, float(total_duration or 20.0)))
    total_frames = int(round(dur * fps))

    has_narration = bool(audio_path and os.path.exists(audio_path))
    tmp_sfx_wav = ""
    has_sfx = False
    if with_sfx and isinstance(script, dict) and script.get("scenes"):
        try:
            fd, tmp_sfx_wav = tempfile.mkstemp(prefix="mg_sfx_", suffix=".wav")
            os.close(fd)
            cues = compute_sfx_cues(script)
            try:
                import motion_sfx_assets as _msa
                mix_res = _msa.mix_sfx_from_folder(
                    cues,
                    dur,
                    tmp_sfx_wav,
                    user_sfx_dir=user_sfx_dir,
                    custom_folder=custom_sfx_folder,
                    motion_style=motion_style,
                )
                has_sfx = bool(mix_res.get("ok"))
            except Exception:
                has_sfx = False
            if not has_sfx:
                has_sfx = synthesize_sfx_wav(cues, dur, tmp_sfx_wav)
        except Exception:
            has_sfx = False

    ff_cmd = [
        ffmpeg, "-y",
        "-f", "image2pipe", "-vcodec", "png", "-r", str(fps), "-i", "-",
    ]
    if has_narration and has_sfx:
        # مزج التعليق الصوتي (100%) مع المؤثرات الإنفوجرافية الخفيفة (28%)
        ff_cmd += [
            "-i", str(audio_path),
            "-i", str(tmp_sfx_wav),
            "-filter_complex", "[1:a]volume=1.0[narr];[2:a]volume=0.28[sfx];[narr][sfx]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]",
            "-map", "0:v:0", "-map", "[aout]",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
        ]
    elif has_narration:
        ff_cmd += ["-i", str(audio_path), "-c:a", "aac", "-b:a", "192k", "-shortest"]
    elif has_sfx:
        ff_cmd += [
            "-i", str(tmp_sfx_wav),
            "-filter_complex", "[1:a]volume=0.80[aout]",
            "-map", "0:v:0", "-map", "[aout]",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
        ]

    ff_cmd += [
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_mp4_path),
    ]

    ff_proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    url = Path(html_path).resolve().as_uri()

    try:
        with sync_playwright() as p:
            launch_kwargs: Dict[str, Any] = {"headless": True}
            if os.path.exists("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
                launch_kwargs["executable_path"] = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
            try:
                browser = p.chromium.launch(**launch_kwargs)
            except Exception:
                browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            page.goto(url, wait_until="load")
            page.wait_for_timeout(150)

            for frame_idx in range(total_frames):
                t = frame_idx / float(fps)
                page.evaluate("t => window.__setMotionTime(t)", t)
                png_bytes = page.screenshot(type="png")
                if ff_proc.stdin:
                    ff_proc.stdin.write(png_bytes)

            browser.close()
    finally:
        if ff_proc.stdin:
            try:
                ff_proc.stdin.close()
            except Exception:
                pass
        _, stderr_data = ff_proc.communicate(timeout=180)
        if tmp_sfx_wav and os.path.exists(tmp_sfx_wav):
            try:
                os.remove(tmp_sfx_wav)
            except Exception:
                pass

    if ff_proc.returncode != 0 or not os.path.exists(out_mp4_path):
        err_msg = (stderr_data or b"").decode("utf-8", "ignore")[-500:]
        raise RuntimeError(f"فشل ترميز الفيديو عبر FFmpeg: {err_msg}")

    return {
        "mp4_path": str(out_mp4_path),
        "size_bytes": os.path.getsize(out_mp4_path),
        "duration": round(dur, 2),
        "fps": fps,
        "width": w,
        "height": h,
        "frames": total_frames,
        "with_sfx": has_sfx,
        "with_narration": has_narration,
    }
