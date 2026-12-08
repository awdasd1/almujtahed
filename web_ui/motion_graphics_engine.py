#!/usr/bin/env python3
"""
محرك الموشن جرافيك التعليمي المدمج في المغني (motion_graphics_engine.py) — v1.15.14
يحوّل أي إجابة بحثية موثّقة إلى:
1) عرض موشن جرافيك تفاعلي فوري بالعربية (HTML5 + SVG + محرك زمني حتمي) مع تعليق صوتي متزامن.
2) فيديو MP4 احترافي جاهز للنشر (16:9 للعرض واليوتيوب أو 9:16 للريلز والشورتس) عبر Playwright + FFmpeg.
"""

import html as _html
import json
import os
import re
import shutil
import subprocess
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
5. قدّر `duration` لكل مشهد بالثواني (بين 5 و12 ثانية) بما يوافق طول `narration` (نحو ثانية لكل 13 حرفًا).
6. أرجع **JSON صالحًا فقط** بهذا الهيكل دون أي كلام قبله أو بعده:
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


def render_motion_html(
    script: Dict[str, Any],
    aspect: str = "16:9",
    theme: str = "emerald_gold",
    audio_url: str = "",
    headless_export: bool = False,
) -> str:
    """توليد صفحة HTML5/SVG مستقلة بمحرّك زمني حتمي للمعاينة الحية وتصدير MP4."""
    th = THEMES.get(theme) or THEMES["emerald_gold"]
    is_vertical = str(aspect or "16:9").strip() == "9:16"
    w, h = (720, 1280) if is_vertical else (1280, 720)
    script_json = json.dumps(script, ensure_ascii=False).replace("</", "<\\/")
    title_esc = _esc(script.get("title") or "موشن جرافيك تعليمي")
    controls_display = "none" if headless_export else "flex"

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title_esc}</title>
<style>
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
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    user-select: none;
  }}
  .stage-shell {{
    position: relative;
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
  }}
  #stage {{
    position: relative;
    width: {w}px;
    height: {h}px;
    background: radial-gradient(120% 100% at 80% 15%, var(--bg2) 0%, var(--bg1) 70%);
    overflow: hidden;
    transform-origin: center center;
    box-shadow: 0 24px 70px rgba(0,0,0,0.55);
  }}
  /* خلفية هندسية إسلامية خفيفة */
  .geo-bg {{
    position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; opacity: 0.9;
  }}
  .orb {{
    position: absolute; border-radius: 50%; filter: blur(90px); pointer-events: none; opacity: 0.28;
  }}
  .orb-1 {{ width: 460px; height: 460px; background: var(--accent); top: -140px; right: -100px; }}
  .orb-2 {{ width: 420px; height: 420px; background: var(--accent2); bottom: -160px; left: -110px; }}

  /* شريط علوي دائم بالهوية والتقدم */
  .top-bar {{
    position: absolute; top: 0; left: 0; right: 0; z-index: 20;
    display: flex; align-items: center; justify-content: space-between;
    padding: {"26px 34px 12px" if is_vertical else "20px 44px 10px"};
  }}
  .brand-pill {{
    display: inline-flex; align-items: center; gap: 10px;
    padding: 7px 16px; border-radius: 999px;
    background: var(--surface); border: 1px solid var(--border);
    font-size: {"17px" if is_vertical else "15px"}; font-weight: 700; color: var(--accent);
    backdrop-filter: blur(8px);
  }}
  .scene-counter {{
    font-size: {"16px" if is_vertical else "14px"}; font-weight: 700;
    color: var(--muted); background: var(--surface); border: 1px solid var(--border);
    padding: 6px 14px; border-radius: 999px;
  }}
  .top-progress {{
    position: absolute; top: 0; right: 0; left: 0; height: 5px; background: rgba(255,255,255,0.08); z-index: 30;
  }}
  .top-progress-fill {{
    height: 100%; width: 0%; background: linear-gradient(90deg, var(--accent2), var(--accent));
    border-radius: 0 0 0 4px;
  }}

  /* حاوية المشاهد */
  #sceneRoot {{
    position: absolute;
    inset: {"92px 34px 90px" if is_vertical else "78px 52px 72px"};
    display: flex; flex-direction: column; justify-content: center;
    z-index: 10;
  }}
  .scene-heading {{
    font-size: {"40px" if is_vertical else "38px"};
    font-weight: 900; line-height: 1.3; text-align: center;
    color: var(--text);
    margin-bottom: {"28px" if is_vertical else "22px"};
    text-shadow: 0 4px 24px rgba(0,0,0,0.22);
  }}
  .scene-heading .accent-line {{
    display: block; width: 110px; height: 4px; margin: 12px auto 0;
    border-radius: 4px; background: linear-gradient(90deg, transparent, var(--accent), transparent);
  }}

  /* 1) Title Scene */
  .sc-title {{
    text-align: center; display: flex; flex-direction: column; align-items: center; gap: {"24px" if is_vertical else "20px"};
    padding: 0 24px;
  }}
  .sc-title .badge {{
    display: inline-block; padding: 10px 26px; border-radius: 999px;
    background: var(--surface); border: 1.5px solid var(--accent);
    color: var(--accent); font-size: {"22px" if is_vertical else "20px"}; font-weight: 800;
  }}
  .sc-title h1 {{
    font-size: {"56px" if is_vertical else "60px"}; font-weight: 900; line-height: 1.25;
    max-width: 960px; color: var(--text);
  }}
  .sc-title p.sub {{
    font-size: {"26px" if is_vertical else "25px"}; line-height: 1.6;
    color: var(--muted); max-width: 840px; font-weight: 600;
  }}
  .sc-title .tag-pill {{
    margin-top: 8px; padding: 10px 24px; border-radius: 12px;
    background: var(--surface2); border: 1px solid var(--border);
    font-size: {"19px" if is_vertical else "18px"}; color: var(--accent2); font-weight: 700;
  }}

  /* 2) Pillars / Causes Scene */
  .pillars-grid {{
    display: grid;
    grid-template-columns: {"1fr" if is_vertical else "repeat(auto-fit, minmax(260px, 1fr))"};
    gap: {"20px" if is_vertical else "24px"};
    width: 100%;
  }}
  .pillar-card {{
    background: var(--surface); border: 1.5px solid var(--border);
    border-radius: 22px; padding: {"24px 24px" if is_vertical else "28px 24px"};
    display: flex; flex-direction: {"row" if is_vertical else "column"};
    align-items: {"center" if is_vertical else "flex-start"}; gap: 16px;
    box-shadow: 0 14px 36px rgba(0,0,0,0.22);
    position: relative; overflow: hidden;
  }}
  .pillar-card::before {{
    content: ""; position: absolute; top: 0; right: 0; left: 0; height: 4px;
    background: linear-gradient(90deg, var(--accent2), var(--accent));
  }}
  .pillar-icon {{
    flex: 0 0 auto; width: 60px; height: 60px; border-radius: 18px;
    background: linear-gradient(135deg, var(--accent), var(--accent2));
    color: #041f1a; font-size: 28px; font-weight: 900;
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 8px 20px rgba(0,0,0,0.25);
  }}
  .pillar-card h3 {{ font-size: {"25px" if is_vertical else "24px"}; font-weight: 900; color: var(--accent); margin-bottom: 6px; }}
  .pillar-card p {{ font-size: {"20px" if is_vertical else "19px"}; line-height: 1.55; color: var(--text); opacity: 0.94; }}

  /* 3) Decision Tree Scene (قبل السلام / بعد السلام) */
  .dt-wrap {{ display: flex; flex-direction: column; align-items: center; width: 100%; gap: {"14px" if is_vertical else "10px"}; }}
  .dt-root {{
    padding: 13px 30px; border-radius: 16px;
    background: var(--surface2); border: 2px solid var(--accent);
    font-size: {"22px" if is_vertical else "22px"}; font-weight: 800; color: var(--accent);
    text-align: center; box-shadow: 0 10px 28px rgba(0,0,0,0.24);
  }}
  .dt-svg {{ width: 100%; height: {"58px" if is_vertical else "56px"}; overflow: visible; }}
  .dt-branches {{
    display: grid;
    grid-template-columns: {"1fr" if is_vertical else "1fr 1fr"};
    gap: {"18px" if is_vertical else "28px"};
    width: 100%;
  }}
  .dt-branch {{
    border-radius: 22px; padding: {"20px 22px" if is_vertical else "22px 26px"};
    border: 2px solid var(--border); background: var(--surface);
    box-shadow: 0 16px 36px rgba(0,0,0,0.24);
  }}
  .dt-branch.branch-a {{ border-color: var(--branch-a); background: linear-gradient(180deg, var(--branch-a-bg), var(--surface)); }}
  .dt-branch.branch-b {{ border-color: var(--branch-b); background: linear-gradient(180deg, var(--branch-b-bg), var(--surface)); }}
  .dt-branch-head {{
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    margin-bottom: 14px; padding-bottom: 12px; border-bottom: 1px dashed var(--border);
  }}
  .dt-branch-title {{ font-size: {"28px" if is_vertical else "28px"}; font-weight: 900; }}
  .branch-a .dt-branch-title {{ color: var(--branch-a); }}
  .branch-b .dt-branch-title {{ color: var(--branch-b); }}
  .dt-branch-badge {{
    padding: 5px 14px; border-radius: 999px; font-size: 16px; font-weight: 800;
    background: rgba(0,0,0,0.22); color: var(--text); border: 1px solid var(--border);
  }}
  .dt-point {{
    display: flex; align-items: flex-start; gap: 12px;
    font-size: {"20px" if is_vertical else "19px"}; line-height: 1.5; margin-bottom: 11px;
    color: var(--text); font-weight: 600;
  }}
  .dt-dot {{
    flex: 0 0 auto; width: 26px; height: 26px; border-radius: 50%; margin-top: 3px;
    display: flex; align-items: center; justify-content: center;
    font-size: 14px; font-weight: 900; color: #041f1a;
  }}
  .branch-a .dt-dot {{ background: var(--branch-a); }}
  .branch-b .dt-dot {{ background: var(--branch-b); }}

  /* 4) Examples / Cases Scene */
  .cases-list {{ display: flex; flex-direction: column; gap: {"16px" if is_vertical else "14px"}; width: 100%; }}
  .case-row {{
    display: flex; align-items: center; justify-content: space-between; gap: 18px;
    flex-direction: {"column" if is_vertical else "row"};
    align-items: {"stretch" if is_vertical else "center"};
    background: var(--surface); border: 1.5px solid var(--border);
    border-radius: 18px; padding: {"18px 22px" if is_vertical else "18px 26px"};
    box-shadow: 0 10px 26px rgba(0,0,0,0.2);
  }}
  .case-q {{ font-size: {"22px" if is_vertical else "21px"}; font-weight: 700; color: var(--text); line-height: 1.45; }}
  .case-arrow {{ color: var(--accent); font-size: 24px; font-weight: 900; flex: 0 0 auto; display: {"none" if is_vertical else "inline"}; }}
  .case-ruling {{
    flex: 0 0 auto; padding: 9px 20px; border-radius: 12px; font-size: {"20px" if is_vertical else "19px"};
    font-weight: 900; text-align: center; white-space: nowrap;
  }}
  .case-ruling.tag-a {{ background: var(--branch-a-bg); color: var(--branch-a); border: 1.5px solid var(--branch-a); }}
  .case-ruling.tag-b {{ background: var(--branch-b-bg); color: var(--branch-b); border: 1.5px solid var(--branch-b); }}
  .case-ruling.tag-neutral {{ background: var(--surface2); color: var(--accent); border: 1.5px solid var(--accent); }}

  /* 5) Steps Scene */
  .steps-grid {{
    display: grid;
    grid-template-columns: {"1fr" if is_vertical else "repeat(4, 1fr)"};
    gap: {"18px" if is_vertical else "20px"};
    width: 100%;
  }}
  .step-card {{
    background: var(--surface); border: 1.5px solid var(--border);
    border-radius: 20px; padding: {"20px 22px" if is_vertical else "24px 20px"};
    display: flex; flex-direction: {"row" if is_vertical else "column"};
    align-items: {"center" if is_vertical else "flex-start"}; gap: 14px;
    box-shadow: 0 12px 28px rgba(0,0,0,0.22);
  }}
  .step-num {{
    flex: 0 0 auto; width: 52px; height: 52px; border-radius: 50%;
    background: var(--accent); color: #041f1a; font-size: 24px; font-weight: 900;
    display: flex; align-items: center; justify-content: center;
  }}
  .step-card h3 {{ font-size: {"22px" if is_vertical else "21px"}; font-weight: 900; color: var(--accent2); margin-bottom: 6px; }}
  .step-card p {{ font-size: {"19px" if is_vertical else "18px"}; line-height: 1.5; color: var(--text); }}

  /* 6) Quote & Outro Scene */
  .outro-box {{
    background: var(--surface); border: 2px solid var(--accent);
    border-radius: 28px; padding: {"34px 28px" if is_vertical else "38px 46px"};
    text-align: center; box-shadow: 0 20px 50px rgba(0,0,0,0.3);
    display: flex; flex-direction: column; align-items: center; gap: 20px;
  }}
  .outro-quote {{
    font-size: {"32px" if is_vertical else "34px"}; font-weight: 900; line-height: 1.55;
    color: var(--accent); max-width: 920px;
  }}
  .outro-summary {{
    font-size: {"22px" if is_vertical else "21px"}; line-height: 1.6;
    color: var(--text); max-width: 860px; font-weight: 600;
  }}
  .outro-sources {{
    display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; margin-top: 6px;
  }}
  .source-chip {{
    padding: 7px 16px; border-radius: 999px; font-size: 16px; font-weight: 700;
    background: var(--surface2); border: 1px solid var(--border); color: var(--muted);
  }}

  /* شريط الترجمة السفلية (Subtitle Bar) */
  .caption-bar {{
    position: absolute; bottom: {"26px" if is_vertical else "18px"}; left: 40px; right: 40px; z-index: 15;
    text-align: center; pointer-events: none;
  }}
  .caption-pill {{
    display: inline-block; max-width: 96%;
    padding: 8px 20px; border-radius: 12px;
    background: rgba(2, 12, 10, 0.72); border: 1px solid var(--border);
    color: #f8fafc; font-size: {"18px" if is_vertical else "17px"}; line-height: 1.5; font-weight: 600;
    backdrop-filter: blur(6px);
  }}

  /* شريط التحكم التفاعلي (يختفي في التصدير) */
  #playerControls {{
    position: fixed; bottom: 12px; left: 50%; transform: translateX(-50%);
    z-index: 99; display: {controls_display}; align-items: center; gap: 10px; flex-wrap: wrap;
    background: rgba(5, 18, 15, 0.88); border: 1px solid rgba(229, 190, 92, 0.4);
    border-radius: 999px; padding: 7px 16px; backdrop-filter: blur(10px);
    box-shadow: 0 10px 30px rgba(0,0,0,0.45);
    max-width: 96vw;
  }}
  #playerControls button {{
    border: 1px solid rgba(255,255,255,0.18); background: rgba(255,255,255,0.08);
    color: #f8fafc; border-radius: 999px; padding: 5px 12px; font-size: 13px; font-weight: 700;
    cursor: pointer; font-family: inherit;
  }}
  #playerControls button:hover {{ background: rgba(229, 190, 92, 0.25); border-color: var(--accent); }}
  #playerControls button.active-pill {{ background: var(--accent); color: #041f1a; border-color: var(--accent); }}
  #timeLabel {{ font-size: 12px; color: #cbd5e1; font-variant-numeric: tabular-nums; min-width: 78px; text-align: center; }}
  #scrubber {{ width: 150px; accent-color: var(--accent); cursor: pointer; }}
</style>
</head>
<body>
<div class="stage-shell">
  <div id="stage">
    <svg class="geo-bg" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice">
      <defs>
        <pattern id="islamicStar" width="120" height="120" patternUnits="userSpaceOnUse">
          <path d="M60 8 L74 46 L112 60 L74 74 L60 112 L46 74 L8 60 L46 46 Z" fill="none" stroke="var(--pattern)" stroke-width="1.4"/>
          <circle cx="60" cy="60" r="18" fill="none" stroke="var(--pattern)" stroke-width="1"/>
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill="url(#islamicStar)" />
    </svg>
    <div class="orb orb-1" id="orb1"></div>
    <div class="orb orb-2" id="orb2"></div>
    <div class="top-progress"><div class="top-progress-fill" id="topProgressFill"></div></div>
    <div class="top-bar">
      <div class="brand-pill">✦ المغني التعليمي · <span id="discLabel"></span></div>
      <div class="scene-counter" id="sceneCounter">1 / 1</div>
    </div>
    <div id="sceneRoot"></div>
    <div class="caption-bar" id="captionBar"><span class="caption-pill" id="captionText"></span></div>
  </div>
</div>

{f'<audio id="narrationAudio" src="{_esc(audio_url)}" preload="auto"></audio>' if audio_url else ''}

<div id="playerControls">
  <button id="btnPlay" type="button">⏸ إيقاف</button>
  <button id="btnRestart" type="button">↺ إعادة</button>
  <input id="scrubber" type="range" min="0" max="100" step="0.1" value="0" />
  <span id="timeLabel">0:00 / 0:00</span>
  <span id="sceneJumpPills" style="display:inline-flex;gap:4px;"></span>
</div>

<script>
const MOTION_SCRIPT = {script_json};
const HEADLESS = {"true" if headless_export else "false"};
const STAGE_W = {w};
const STAGE_H = {h};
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
const audioEl = document.getElementById('narrationAudio');
const scrubber = document.getElementById('scrubber');
const timeLabel = document.getElementById('timeLabel');
const btnPlay = document.getElementById('btnPlay');
const btnRestart = document.getElementById('btnRestart');
const jumpBox = document.getElementById('sceneJumpPills');

if (discEl) discEl.textContent = MOTION_SCRIPT.discipline || 'عرض علمي مرئي';
if (scrubber) scrubber.max = String(TOTAL_DUR);

function fitStage() {{
  if (HEADLESS) {{
    stageEl.style.transform = 'none';
    return;
  }}
  const pad = 8;
  const availW = Math.max(200, window.innerWidth - pad);
  const availH = Math.max(200, window.innerHeight - pad);
  const s = Math.min(availW / STAGE_W, availH / STAGE_H);
  stageEl.style.transform = `scale(${{s}})`;
}}
window.addEventListener('resize', fitStage);
fitStage();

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

let currentSceneIdx = -1;
let animItems = [];

function buildSceneDOM(sc) {{
  let html = '';
  const hd = `<div class="scene-heading" data-anim="0" data-delay="0.05">${{escHtml(sc.heading)}}<span class="accent-line"></span></div>`;
  if (sc.type === 'title') {{
    html = `
      <div class="sc-title">
        ${{sc.badge ? `<div class="badge" data-anim="pop" data-delay="0.1">${{escHtml(sc.badge)}}</div>` : ''}}
        <h1 data-anim="up" data-delay="0.3">${{escHtml(sc.heading)}}</h1>
        ${{sc.subtitle ? `<p class="sub" data-anim="up" data-delay="0.58">${{escHtml(sc.subtitle)}}</p>` : ''}}
        ${{sc.tag ? `<div class="tag-pill" data-anim="pop" data-delay="0.9">${{escHtml(sc.tag)}}</div>` : ''}}
      </div>`;
  }} else if (sc.type === 'pillars') {{
    const items = (sc.items || []).map((it, i) => `
      <div class="pillar-card" data-anim="pop" data-delay="${{(0.3 + i * 0.45).toFixed(2)}}">
        <div class="pillar-icon">${{escHtml(it.icon || (i + 1))}}</div>
        <div>
          <h3>${{escHtml(it.title)}}</h3>
          <p>${{escHtml(it.desc)}}</p>
        </div>
      </div>`).join('');
    html = `${{hd}}<div class="pillars-grid">${{items}}</div>`;
  }} else if (sc.type === 'decision_tree') {{
    const ba = sc.branch_a || {{}};
    const bb = sc.branch_b || {{}};
    const ptsA = (ba.points || []).map((p, i) => `
      <div class="dt-point" data-anim="slideR" data-delay="${{(1.35 + i * 0.45).toFixed(2)}}">
        <span class="dt-dot">✓</span><span>${{escHtml(p)}}</span>
      </div>`).join('');
    const ptsB = (bb.points || []).map((p, i) => `
      <div class="dt-point" data-anim="slideL" data-delay="${{(2.2 + i * 0.45).toFixed(2)}}">
        <span class="dt-dot">✓</span><span>${{escHtml(p)}}</span>
      </div>`).join('');
    html = `${{hd}}
      <div class="dt-wrap">
        <div class="dt-root" data-anim="pop" data-delay="0.25">${{escHtml(sc.root_label || sc.heading)}}</div>
        <svg class="dt-svg" viewBox="0 0 1000 58" preserveAspectRatio="none">
          <path data-draw="1" data-delay="0.65" d="M500 2 L500 28 L750 28 L750 56" fill="none" stroke="var(--branch-a)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="360" stroke-dashoffset="360"/>
          <path data-draw="1" data-delay="0.80" d="M500 2 L500 28 L250 28 L250 56" fill="none" stroke="var(--branch-b)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="360" stroke-dashoffset="360"/>
        </svg>
        <div class="dt-branches">
          <div class="dt-branch branch-a" data-anim="pop" data-delay="0.95">
            <div class="dt-branch-head">
              <div class="dt-branch-title">${{escHtml(ba.label)}}</div>
              ${{ba.badge ? `<span class="dt-branch-badge">${{escHtml(ba.badge)}}</span>` : ''}}
            </div>
            ${{ptsA}}
          </div>
          <div class="dt-branch branch-b" data-anim="pop" data-delay="1.20">
            <div class="dt-branch-head">
              <div class="dt-branch-title">${{escHtml(bb.label)}}</div>
              ${{bb.badge ? `<span class="dt-branch-badge">${{escHtml(bb.badge)}}</span>` : ''}}
            </div>
            ${{ptsB}}
          </div>
        </div>
      </div>`;
  }} else if (sc.type === 'examples') {{
    const rows = (sc.cases || []).map((c, i) => `
      <div class="case-row" data-anim="up" data-delay="${{(0.35 + i * 0.55).toFixed(2)}}">
        <div class="case-q">• ${{escHtml(c.case)}}</div>
        <span class="case-arrow">←</span>
        <div class="case-ruling tag-${{escHtml(c.tag || 'neutral')}}">${{escHtml(c.ruling)}}</div>
      </div>`).join('');
    html = `${{hd}}<div class="cases-list">${{rows}}</div>`;
  }} else if (sc.type === 'steps') {{
    const cards = (sc.steps || []).map((st, i) => `
      <div class="step-card" data-anim="pop" data-delay="${{(0.3 + i * 0.48).toFixed(2)}}">
        <div class="step-num">${{escHtml(st.step || (i + 1))}}</div>
        <div>
          <h3>${{escHtml(st.title)}}</h3>
          <p>${{escHtml(st.desc)}}</p>
        </div>
      </div>`).join('');
    html = `${{hd}}<div class="steps-grid">${{cards}}</div>`;
  }} else {{
    const srcs = (sc.sources || []).map((s, i) => `<span class="source-chip" data-anim="pop" data-delay="${{(1.0 + i * 0.2).toFixed(2)}}">📚 ${{escHtml(s)}}</span>`).join('');
    html = `${{hd}}
      <div class="outro-box" data-anim="pop" data-delay="0.2">
        ${{sc.quote ? `<div class="outro-quote" data-anim="up" data-delay="0.45">${{escHtml(sc.quote)}}</div>` : ''}}
        ${{sc.rule_summary ? `<div class="outro-summary" data-anim="up" data-delay="0.75">${{escHtml(sc.rule_summary)}}</div>` : ''}}
        ${{srcs ? `<div class="outro-sources">${{srcs}}</div>` : ''}}
      </div>`;
  }}
  rootEl.innerHTML = html;
  animItems = [...rootEl.querySelectorAll('[data-anim], [data-draw]')];
}}

function applyTime(globalSec) {{
  const t = clamp(Number(globalSec) || 0, 0, TOTAL_DUR);
  fillEl.style.width = `${{(t / TOTAL_DUR) * 100}}%`;
  // حركة خفيفة هادئة للضوء الخلفي
  orb1.style.transform = `translate(${{Math.sin(t * 0.5) * 28}}px, ${{Math.cos(t * 0.4) * 22}}px)`;
  orb2.style.transform = `translate(${{Math.cos(t * 0.45) * 26}}px, ${{Math.sin(t * 0.35) * 24}}px)`;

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
  const fadeOut = remT < 0.35 && idx < SCENES.length - 1 ? clamp(remT / 0.35, 0, 1) : 1;
  rootEl.style.opacity = String(fadeOut);

  for (const el of animItems) {{
    const delay = parseFloat(el.dataset.delay || '0');
    const p = clamp((localT - delay) / 0.52, 0, 1);
    if (el.dataset.draw) {{
      el.setAttribute('stroke-dashoffset', String(360 * (1 - easeOutCubic(p))));
      continue;
    }}
    const kind = el.dataset.anim;
    el.style.opacity = String(easeOutCubic(p));
    if (kind === 'pop') {{
      const s = 0.86 + 0.14 * easeOutBack(p);
      el.style.transform = `translateY(${{(1 - easeOutCubic(p)) * 18}}px) scale(${{s}})`;
    }} else if (kind === 'slideR') {{
      el.style.transform = `translateX(${{(1 - easeOutCubic(p)) * 28}}px)`;
    }} else if (kind === 'slideL') {{
      el.style.transform = `translateX(${{-(1 - easeOutCubic(p)) * 28}}px)`;
    }} else {{
      el.style.transform = `translateY(${{(1 - easeOutCubic(p)) * 22}}px)`;
    }}
  }}

  // عرض شريحة مناسبة من النص الصوتي في شريط الترجمة السفلي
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

// واجهة حتمية لالتقاط الإطارات في التصدير إلى MP4
window.__setMotionTime = function(sec) {{
  applyTime(sec);
}};

// أزرار التنقل بين المشاهد
if (jumpBox && !HEADLESS) {{
  SCENES.forEach((sc, i) => {{
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = String(i + 1);
    b.title = sc.heading || `مشهد ${{i + 1}}`;
    b.addEventListener('click', () => seekTo(sc.start_sec + 0.01));
    jumpBox.appendChild(b);
  }});
}}

let playing = !HEADLESS;
let playTime = 0;
let lastFrameTs = null;

function seekTo(sec) {{
  playTime = clamp(sec, 0, TOTAL_DUR);
  if (audioEl && !isNaN(audioEl.duration)) {{
    try {{ audioEl.currentTime = Math.min(playTime, Math.max(0, audioEl.duration - 0.05)); }} catch(e) {{}}
  }}
  applyTime(playTime);
}}

if (btnPlay) {{
  btnPlay.addEventListener('click', () => {{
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
    applyTime(playTime);
  }} else {{
    lastFrameTs = null;
  }}
  if (!HEADLESS) requestAnimationFrame(tick);
}}

applyTime(0);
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
) -> Dict[str, Any]:
    """تصدير موشن جرافيك حتمي الإطارات إلى فيديو MP4 (H.264 + AAC) عبر Playwright + FFmpeg."""
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if not ffmpeg:
        raise RuntimeError("أداة ffmpeg غير مثبّتة على النظام لتصدير الفيديو")

    from playwright.sync_api import sync_playwright

    is_vertical = str(aspect or "16:9").strip() == "9:16"
    w, h = (720, 1280) if is_vertical else (1280, 720)
    fps = max(15, min(30, int(fps or 24)))
    dur = max(2.0, min(180.0, float(total_duration or 20.0)))
    total_frames = int(round(dur * fps))

    ff_cmd = [
        ffmpeg, "-y",
        "-f", "image2pipe", "-vcodec", "png", "-r", str(fps), "-i", "-",
    ]
    has_audio = bool(audio_path and os.path.exists(audio_path))
    if has_audio:
        ff_cmd += ["-i", str(audio_path), "-c:a", "aac", "-b:a", "192k", "-shortest"]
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
    }
