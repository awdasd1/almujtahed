#!/usr/bin/env python3
"""
استوديو الموشن جرافيك الاحترافي المدمج في المغني (hyperframes_studio.py) — v1.15.16
يجمع بين:
1) محرك HyperFrames مفتوح المصدر (Apache 2.0) للتصيير المتوازي بـ GPU بدقة Full HD 1080p @ 30fps.
2) خط زمني سينمائي بـ GSAP 3 (ميزان فقهي مائل حركيًا، مخطط زمني بصري للعُقد والتنبيهات، مسارات بيزيه، تطبيقات بأسهم، وخاتمة).
3) مزج صوتي أصلي داخل HyperFrames: التعليق الصوتي العربي (Algieba) + المؤثرات الإنفوجرافية المتزامنة (sfx.wav).
4) مشغّل معاينة فوري تفاعلي داخل نافذة المحادثة بنفس خط GSAP تمامًا قبل تصدير MP4.
"""

import html as _html
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import motion_graphics_engine as mge
import motion_sfx_assets as msa


STUDIO_MOTION_PROMPT = """أنت مخرج استوديو موشن جرافيك تعليمي (HyperFrames + GSAP Motions Lab) في «منظومة المغني».
مهمتك: تحويل نص الإجابة العلمية الموثّقة إلى سيناريو استوديوي بصري حركي غنيّ بالرسوم التوضيحية والأيقونات والخرائط والفقاعات بصيغة JSON صالحة فقط.

القواعد الصارمة:
1. التزم التزامًا تامًا بالأحكام والأدلة والمعلومات الواردة في النص المُعطى فقط، ولا تخترع حكمًا أو دليلًا أو مرجعًا من خارج النص.
2. اجعل نصوص الشاشة مختصرة جدًا وقوية (3 إلى 11 كلمة لكل بطاقة)، واجعل الشرح الصوتي المفصّل في حقل `narration` بعربية فصحى سلسة قابلة للنطق المباشر بلا رموز أو أقواس.
3. استخدم من **5 إلى 6 مشاهد** متتابعة من الأنواع التالية:
   - `"title"`: الافتتاح السينمائي (`badge`, `heading`, `subtitle`, `tag`, `pill_a`, `pill_b`, `hero_image_prompt`, `narration`, `duration`). اجعل `hero_image_prompt` وصفًا فنيًا قصيرًا بالإنجليزية لخلفية تراثية/علمية بلا أي نص.
   - `"journey_map"`: **خريطة عالم جغرافية حقيقية للرحلات والفتوحات والمعارك والمعالم التاريخية** — يجب أن تكون المدن ومسار الخريطة وإحداثيات `lon` و`lat` **مطابقة تمامًا للسياق التاريخي أو الجغرافي للنص المُعطى فقط** (مثلًا في فتح عمورية: سامراء `43.88, 34.20` ➔ زبطرة `37.90, 38.08` ➔ طرسوس `34.90, 36.92` ➔ أنقرة `32.86, 39.93` ➔ عمورية `31.29, 39.02`؛ وفي الهجرة: مكة ➔ غار ثور ➔ قباء ➔ المدينة؛ وفي رحلة عالم: مدنه الحقيقية بترتيب رحلته)؛ **لا تنسخ أبدًا مسار مثالٍ آخر**:
     `{"type":"journey_map","heading":"...","subtitle":"...","stops":[{"city":"اسم المدينة أو الموضع الحقيقي","lon":31.29,"lat":39.02,"year":"٢٢٣هـ","role":"الحدث أو الدور التاريخي","icon":"city|kaaba|mosque|book|scroll|compass|shield","landmark_prompt":"English art prompt for this specific historic site, no text"}],"stats":["إحصاء ١","إحصاء ٢"],"narration":"...","duration":11}`
   - `"visual_timeline"`: مخطط مسار بصري تفاعلي من 3 إلى 5 محطات متسلسلة مع فقاعات تنبيه فوق المحطات المفتاحية وبطاقات أسباب/عناصر أسفل المسار:
     `{"type":"visual_timeline","heading":"...","subtitle":"...","nodes":[{"label":"١","caption":"...","alert":"","kind":"normal|warn|danger"}],"cards":[{"badge":"+","title":"...","desc":"...","tone":"coral|emerald|gold"}],"narration":"...","duration":8.5}`
   - `"pillars"`: بطاقات الأركان والأسباب بمسارات منحنية وأيقونات ساقطة احترافية (`items: [{"icon":"book|mosque|scale|compass|star|lightbulb|scroll|shield|city","title":"...","desc":"..."}]`).
   - `"decision_tree"`: **الميزان الفقهي المتحرّك** مع مسارَي بيزيه منحنيين وفرعين متقابلين:
     `{"type":"decision_tree","heading":"...","root_label":"...","branch_a":{"label":"...","badge":"...","points":["...","..."]},"branch_b":{"label":"...","badge":"...","points":["...","..."]},"narration":"...","duration":10}`
   - `"examples"`: تطبيقات عملية فورية بفقاعات حالات وأسهم وأختام أحكام (`cases: [{"case":"...","ruling":"...","tag":"a|b|neutral"}]`).
   - `"steps"`: خارطة طريق متموجة للخطوات العملية (`steps: [{"step":"١","icon":"compass|book|mosque|check|star","title":"...","desc":"..."}]`).
   - `"quote_outro"`: القاعدة الحافظة الختامية (`heading`, `quote`, `rule_a`, `rule_b`, `rule_summary`, `sources: ["..."]`, `narration`, `duration`).
4. يجب أن يبدأ بـ `"title"` ويُختم بـ `"quote_outro"`. استخدم `"journey_map"` فورًا كلما احتوى النص على رحلة علمية أو مدن وأمصار وتنقل جغرافي، و`"visual_timeline"` للمسارات الزمنية أو الفقهية، و`"decision_tree"` للمقارنات.
5. أرجع **JSON صالحًا فقط** دون أي نص خارج JSON:
{"title":"...","discipline":"...","scenes":[...]}
"""


# مكتبة الأيقونات المتجهة الاحترافية (Multi-layer Vector SVG Icons)
STUDIO_ICONS: Dict[str, str] = {
    "kaaba": '<svg viewBox="0 0 64 64" fill="none"><rect x="14" y="18" width="36" height="34" rx="3" fill="#0d1b18" stroke="#f0c969" stroke-width="3"/><rect x="14" y="25" width="36" height="6" fill="#f0c969"/><rect x="34" y="34" width="8" height="14" rx="1.5" fill="#f0c969"/><path d="M10 54 H54" stroke="#10b981" stroke-width="3" stroke-linecap="round"/></svg>',
    "mosque": '<svg viewBox="0 0 64 64" fill="none"><path d="M18 34 C18 22 32 16 32 12 C32 16 46 22 46 34 Z" fill="#10b981" stroke="#f0c969" stroke-width="2.5"/><rect x="14" y="34" width="36" height="18" rx="2" fill="#0a2e26" stroke="#f0c969" stroke-width="2.5"/><path d="M27 52 V41 C27 38 37 38 37 41 V52" fill="#f0c969"/><rect x="8" y="20" width="5" height="32" rx="1.5" fill="#f0c969"/><rect x="51" y="20" width="5" height="32" rx="1.5" fill="#f0c969"/><circle cx="32" cy="9" r="2.5" fill="#f0c969"/></svg>',
    "city": '<svg viewBox="0 0 64 64" fill="none"><path d="M20 30 C20 19 32 15 32 11 C32 15 44 19 44 30 Z" fill="#38bdf8" stroke="#f0c969" stroke-width="2.5"/><rect x="10" y="30" width="44" height="22" rx="3" fill="#0c2d3a" stroke="#f0c969" stroke-width="2.5"/><path d="M25 52 V39 C25 35 39 35 39 39 V52" fill="#f0c969"/><rect x="15" y="37" width="6" height="8" rx="3" fill="#38bdf8"/><rect x="43" y="37" width="6" height="8" rx="3" fill="#38bdf8"/></svg>',
    "book": '<svg viewBox="0 0 64 64" fill="none"><path d="M10 16 C18 14 26 16 32 21 C38 16 46 14 54 16 V48 C46 46 38 48 32 52 C26 48 18 46 10 48 Z" fill="#0a2e26" stroke="#f0c969" stroke-width="3" stroke-linejoin="round"/><line x1="32" y1="21" x2="32" y2="52" stroke="#f0c969" stroke-width="2.5"/><line x1="16" y1="26" x2="26" y2="28" stroke="#34d399" stroke-width="2.5" stroke-linecap="round"/><line x1="16" y1="34" x2="26" y2="36" stroke="#34d399" stroke-width="2.5" stroke-linecap="round"/><line x1="38" y1="28" x2="48" y2="26" stroke="#38bdf8" stroke-width="2.5" stroke-linecap="round"/><line x1="38" y1="36" x2="48" y2="34" stroke="#38bdf8" stroke-width="2.5" stroke-linecap="round"/></svg>',
    "scroll": '<svg viewBox="0 0 64 64" fill="none"><rect x="15" y="14" width="34" height="36" rx="5" fill="#0d2a23" stroke="#f0c969" stroke-width="3"/><circle cx="15" cy="18" r="5" fill="#f0c969"/><circle cx="49" cy="46" r="5" fill="#f0c969"/><line x1="23" y1="24" x2="42" y2="24" stroke="#34d399" stroke-width="2.8" stroke-linecap="round"/><line x1="23" y1="32" x2="42" y2="32" stroke="#f8faf8" stroke-width="2.5" stroke-linecap="round"/><line x1="23" y1="40" x2="36" y2="40" stroke="#38bdf8" stroke-width="2.5" stroke-linecap="round"/></svg>',
    "compass": '<svg viewBox="0 0 64 64" fill="none"><circle cx="32" cy="32" r="23" fill="#06221c" stroke="#f0c969" stroke-width="3"/><circle cx="32" cy="32" r="17" fill="none" stroke="#10b981" stroke-width="1.5" stroke-dasharray="4 4"/><polygon points="32,14 38,32 32,28 26,32" fill="#fb7185"/><polygon points="32,50 26,32 32,36 38,32" fill="#f0c969"/><circle cx="32" cy="32" r="3.5" fill="#f8faf8"/></svg>',
    "scale": '<svg viewBox="0 0 64 64" fill="none"><line x1="32" y1="12" x2="32" y2="52" stroke="#f0c969" stroke-width="3.5" stroke-linecap="round"/><line x1="18" y1="52" x2="46" y2="52" stroke="#f0c969" stroke-width="3.5" stroke-linecap="round"/><line x1="12" y1="22" x2="52" y2="22" stroke="#f0c969" stroke-width="3" stroke-linecap="round"/><path d="M12 22 L7 36 H17 Z" fill="#10b981" opacity="0.85"/><path d="M52 22 L47 36 H57 Z" fill="#38bdf8" opacity="0.85"/><circle cx="32" cy="14" r="4" fill="#f0c969"/></svg>',
    "star": '<svg viewBox="0 0 64 64" fill="none"><polygon points="32,8 39,23 55,25 43,36 46,53 32,45 18,53 21,36 9,25 25,23" fill="#f0c969" stroke="#34d399" stroke-width="2.5" stroke-linejoin="round"/></svg>',
    "lightbulb": '<svg viewBox="0 0 64 64" fill="none"><path d="M22 36 C17 31 17 20 24 15 C30 10 38 11 43 16 C48 22 47 31 42 36 C39 39 38 42 38 45 H26 C26 42 25 39 22 36 Z" fill="#f0c969" stroke="#f8faf8" stroke-width="2.5"/><rect x="26" y="48" width="12" height="5" rx="2" fill="#10b981"/></svg>',
    "shield": '<svg viewBox="0 0 64 64" fill="none"><path d="M32 10 L50 17 V32 C50 43 42 50 32 54 C22 50 14 43 14 32 V17 Z" fill="#0a2e26" stroke="#f0c969" stroke-width="3"/><path d="M24 32 L30 38 L42 25" stroke="#10b981" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "clock": '<svg viewBox="0 0 64 64" fill="none"><circle cx="32" cy="32" r="22" fill="#0a2e26" stroke="#f0c969" stroke-width="3"/><path d="M32 19 V32 L42 38" stroke="#38bdf8" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "check": '<svg viewBox="0 0 64 64" fill="none"><circle cx="32" cy="32" r="22" fill="#10b981"/><path d="M21 33 L29 41 L44 24" stroke="#031512" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "pin": '<svg viewBox="0 0 64 64" fill="none"><path d="M32 58 C32 58 14 39 14 25 C14 15 22 7 32 7 C42 7 50 15 50 25 C50 39 32 58 32 58 Z" fill="#fb7185" stroke="#f0c969" stroke-width="3"/><circle cx="32" cy="25" r="8" fill="#031512" stroke="#f8faf8" stroke-width="2.5"/></svg>',
}


def pick_studio_icon(text: str = "", hint: str = "") -> str:
    """اختيار الأيقونة المتجهة المناسبة تلقائيًا من التلميح أو النص العربي."""
    h = str(hint or "").strip().lower()
    if h in STUDIO_ICONS:
        return STUDIO_ICONS[h]
    s = f"{h} {text}".lower()
    if any(k in s for k in ("مكة", "الحرم", "الكعبة", "الحج", "makkah", "mecca")):
        return STUDIO_ICONS["kaaba"]
    if any(k in s for k in ("المدينة", "النبوي", "دمشق", "الأموي", "القدس", "مسجد", "صلاة", "madinah", "mosque")):
        return STUDIO_ICONS["mosque"]
    if any(k in s for k in ("بخارى", "سمرقند", "بغداد", "مرو", "نيسابور", "البصرة", "الكوفة", "مصر", "الفسطاط", "القاهرة", "قرطبة", "مدينة")):
        return STUDIO_ICONS["city"]
    if any(k in s for k in ("حديث", "صحيح", "كتاب", "تفسير", "مصنف", "علم", "قرآن", "شيوخ")):
        return STUDIO_ICONS["book"]
    if any(k in s for k in ("مخطوط", "سند", "إسناد", "رواية", "وثيقة", "صحيفة")):
        return STUDIO_ICONS["scroll"]
    if any(k in s for k in ("رحلة", "سفر", "خريطة", "مسار", "هجرة", "اتجاه")):
        return STUDIO_ICONS["compass"]
    if any(k in s for k in ("ميزان", "حكم", "فقه", "قضاء", "ترجيح", "عدل")):
        return STUDIO_ICONS["scale"]
    if any(k in s for k in ("وقت", "سنة", "عمر", "تاريخ", "عام", "قرن")):
        return STUDIO_ICONS["clock"]
    if any(k in s for k in ("قاعدة", "حفظ", "ثبات", "شرط", "وقاية")):
        return STUDIO_ICONS["shield"]
    return STUDIO_ICONS["star"]


# أطلس إحداثيات جغرافية حقيقية لأكثر من 160 مدينة وثغرًا ومعركة تاريخية وعالمية (lon, lat)
ISLAMIC_WORLD_CITIES: Dict[str, Tuple[float, float]] = {
    # العراق والجزيرة الفراتية
    "بغداد": (44.36, 33.31), "سامراء": (43.88, 34.20), "سر من رأى": (43.88, 34.20),
    "الكوفة": (44.40, 32.03), "البصرة": (47.78, 30.50), "واسط": (46.30, 32.19),
    "الموصل": (43.13, 36.34), "تكريت": (43.68, 34.61), "أربيل": (44.01, 36.19),
    "القادسية": (44.13, 31.58), "المدائن": (44.58, 33.10), "الحيرة": (44.46, 31.89),
    "الأنبار": (43.78, 33.36), "كربلاء": (44.02, 32.61), "النجف": (44.33, 32.00),
    "سنجار": (41.88, 36.32), "نصيبين": (41.21, 37.07), "آمد": (40.23, 37.91),
    "ديار بكر": (40.23, 37.91), "حران": (39.03, 36.86), "الرها": (38.79, 37.16),
    "الرقة": (39.01, 35.95), "منبج": (37.96, 36.53), "قرقيسيا": (40.42, 35.15),
    # الثغور الشامية والجزرية والأناضول (فتح عمورية، ملاذكرد، القسطنطينية...)
    "عمورية": (31.29, 39.02), "أنقرة": (32.86, 39.93), "أنقره": (32.86, 39.93),
    "زبطرة": (37.90, 38.08), "زبطره": (37.90, 38.08), "ملطية": (38.31, 38.35),
    "طرسوس": (34.90, 36.92), "المصيصة": (35.63, 36.96), "أذنة": (35.32, 37.00),
    "عين زربة": (35.90, 37.25), "مرعش": (36.93, 37.58), "الحدث": (37.45, 37.82),
    "سميساط": (38.52, 37.58), "أنطاكية": (36.16, 36.20), "قونية": (32.49, 37.87),
    "قيصرية": (35.48, 38.73), "سيواس": (37.02, 39.75), "ملاذكرد": (42.54, 39.14),
    "نيقية": (29.72, 40.43), "بورصة": (29.06, 40.19), "أدرنة": (26.56, 41.68),
    "إسطنبول": (28.98, 41.01), "القسطنطينية": (28.98, 41.01), "الأناضول": (34.00, 39.00),
    "بلاد الروم": (32.50, 39.50), "الثغور": (36.20, 37.20), "دربند": (48.29, 42.06),
    "طرابزون": (39.72, 41.00), "أرضروم": (41.27, 39.90), "أزمير": (27.14, 38.42),
    # بلاد الشام وفلسطين
    "دمشق": (36.29, 33.51), "الشام": (36.29, 33.51), "حلب": (37.16, 36.20),
    "حمص": (36.71, 34.73), "حماة": (36.75, 35.13), "اللاذقية": (35.79, 35.52),
    "طرابلس الشام": (35.84, 34.44), "بيروت": (35.50, 33.89), "صيدا": (35.37, 33.56),
    "صور": (35.20, 33.27), "بعلبك": (36.21, 34.01), "تدمر": (38.28, 34.56),
    "بصرى": (36.48, 32.52), "اليرموك": (35.95, 32.81), "أجنادين": (34.93, 31.68),
    "القدس": (35.21, 31.77), "بيت المقدس": (35.21, 31.77), "الخليل": (35.10, 31.53),
    "نابلس": (35.25, 32.22), "عكا": (35.07, 32.92), "حيفا": (34.99, 32.80),
    "يافا": (34.75, 32.05), "الرملة": (34.87, 31.93), "عسقلان": (34.57, 31.66),
    "غزة": (34.47, 31.50), "قيسارية": (34.89, 32.50), "طبريا": (35.53, 32.79),
    "حطين": (35.46, 32.80), "عين جالوت": (35.36, 32.56), "مؤتة": (35.70, 31.06),
    "الكرك": (35.70, 31.18), "عمان": (35.93, 31.95), "العقبة": (35.00, 29.53),
    "أيلة": (35.00, 29.53),
    # الجزيرة العربية والحجاز والسيرة النبوية
    "مكة": (39.82, 21.42), "مكة المكرمة": (39.82, 21.42), "الحرم المكي": (39.82, 21.42),
    "المدينة": (39.61, 24.47), "المدينة المنورة": (39.61, 24.47), "يثرب": (39.61, 24.47),
    "الحجاز": (39.70, 23.00), "بدر": (38.79, 23.78), "أحد": (39.61, 24.50),
    "الخندق": (39.60, 24.48), "الحديبية": (39.63, 21.44), "خيبر": (39.29, 25.70),
    "تبوك": (36.57, 28.38), "حنين": (40.15, 21.52), "الطائف": (40.41, 21.27),
    "جدة": (39.19, 21.49), "ينبع": (38.06, 24.09), "العلا": (37.92, 26.61),
    "تيماء": (38.54, 27.63), "دومة الجندل": (39.87, 29.81), "الرياض": (46.68, 24.71),
    "اليمامة": (47.34, 24.16), "نجد": (45.00, 24.80), "الأحساء": (49.59, 25.38),
    "هجر": (49.59, 25.38), "البحرين": (50.55, 26.22), "عمان مسقط": (58.54, 23.61),
    "مسقط": (58.54, 23.61), "صحار": (56.74, 24.36), "صنعاء": (44.21, 15.37),
    "اليمن": (44.21, 15.37), "عدن": (45.03, 12.78), "زبيد": (43.31, 14.20),
    "تعز": (44.02, 13.58), "مأرب": (45.33, 15.46), "حضرموت": (48.80, 15.93),
    "نجران": (44.13, 17.49),
    # فارس وخراسان وما وراء النهر والسند والهند
    "بخارى": (64.42, 39.77), "سمرقند": (66.97, 39.65), "خرتنك": (66.90, 39.78),
    "بلخ": (66.89, 36.75), "مرو": (62.18, 37.66), "هراة": (62.20, 34.35),
    "نيسابور": (58.79, 36.21), "طوس": (59.51, 36.49), "خراسان": (59.60, 36.30),
    "الري": (51.43, 35.59), "طهران": (51.39, 35.69), "قزوين": (50.00, 36.27),
    "همذان": (48.51, 34.79), "نهاوند": (48.37, 34.19), "أصبهان": (51.67, 32.65),
    "أصفهان": (51.67, 32.65), "شيراز": (52.53, 29.59), "كرمان": (57.08, 30.28),
    "تبريز": (46.29, 38.08), "أذربيجان": (46.29, 38.08), "مراغة": (46.24, 37.39),
    "أرمينية": (44.51, 40.18), "تفليس": (44.83, 41.72), "خوارزم": (60.36, 41.38),
    "طشقند": (69.24, 41.30), "فرغانة": (71.78, 40.38), "ترمذ": (67.28, 37.22),
    "غزنة": (68.42, 33.55), "كابل": (69.17, 34.53), "قندهار": (65.71, 31.63),
    "كاشغر": (75.99, 39.47), "السند": (68.37, 25.39), "ملتان": (71.52, 30.16),
    "لاهور": (74.35, 31.55), "دهلي": (77.21, 28.61), "دلهي": (77.21, 28.61),
    "أكرا": (78.01, 27.18), "الهند": (78.00, 22.00),
    # مصر وشمال أفريقيا والأندلس وأوروبا والعالم
    "مصر": (31.23, 30.04), "الفسطاط": (31.23, 30.04), "القاهرة": (31.23, 30.04),
    "الإسكندرية": (29.92, 31.20), "دمياط": (31.81, 31.42), "المنصورة": (31.38, 31.04),
    "رشيد": (30.42, 31.40), "العريش": (33.80, 31.13), "أسوان": (32.90, 24.09),
    "الخرطوم": (32.56, 15.50), "الحبشة": (38.75, 9.03), "برقة": (20.89, 32.50),
    "طرابلس الغرب": (13.19, 32.89), "القيروان": (10.10, 35.67), "المهدية": (11.06, 35.50),
    "تونس": (10.18, 36.80), "إفريقية": (10.10, 35.67), "قرطاج": (10.32, 36.85),
    "بجاية": (5.08, 36.75), "الجزائر": (3.06, 36.75), "تلمسان": (-1.32, 34.88),
    "فاس": (-5.00, 34.03), "مراكش": (-7.98, 31.63), "سجلماسة": (-4.28, 31.28),
    "طنجة": (-5.80, 35.76), "سبتة": (-5.31, 35.89), "جبل طارق": (-5.35, 36.14),
    "قرطبة": (-4.78, 37.88), "الأندلس": (-4.78, 37.88), "إشبيلية": (-5.98, 37.39),
    "غرناطة": (-3.60, 37.18), "طليطلة": (-4.02, 39.86), "سرقسطة": (-0.88, 41.65),
    "بلنسية": (-0.38, 39.47), "مالقة": (-4.42, 36.72), "الزلاقة": (-6.97, 38.88),
    "بلاط الشهداء": (0.34, 46.58), "بواتييه": (0.34, 46.58),
    "صقلية": (14.01, 37.59), "بلرم": (13.36, 38.12), "قبرص": (33.43, 35.13),
    "رودس": (28.22, 36.43), "إقريطش": (24.81, 35.24), "كريت": (24.81, 35.24),
    "روما": (12.50, 41.90), "أثينا": (23.73, 37.98), "البندقية": (12.32, 45.44),
    "فيينا": (16.37, 48.21), "باريس": (2.35, 48.86), "لندن": (-0.12, 51.51),
    "مدريد": (-3.70, 40.42), "لشبونة": (-9.14, 38.72), "موسكو": (37.62, 55.76),
    "بكين": (116.40, 39.90), "جاكرتا": (106.85, -6.21), "ملقا": (102.25, 2.19),
    "تمبكتو": (-3.01, 16.77), "زنجبار": (39.19, -6.16),
}

_AR_DIAC_RE = __import__("re").compile(r"[\u064B-\u065F\u0670\u0640]")


def _norm_place_name(s: str) -> str:
    """تطبيع اسم المدينة/الموضع العربي لإزالة التشكيل وتوحيد الهمزات والهاء/التاء المربوطة."""
    t = _AR_DIAC_RE.sub("", str(s or "").strip())
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    t = __import__("re").sub(r"[^\w\s\u0600-\u06FF]", " ", t)
    return " ".join(t.split()).lower()


_NORM_CITY_INDEX: Dict[str, Tuple[float, float]] = {}
for _k, _v in ISLAMIC_WORLD_CITIES.items():
    _nk = _norm_place_name(_k)
    _NORM_CITY_INDEX[_nk] = _v
    if _nk.startswith("ال") and len(_nk) > 4:
        _NORM_CITY_INDEX.setdefault(_nk[2:], _v)

# مسطحات مائية بارزة للعرض الخرائطي الحقيقي بالعربية
WORLD_WATER_LABELS: List[Tuple[str, float, float]] = [
    ("البحر المتوسط", 19.5, 34.8),
    ("البحر الأحمر", 38.2, 20.5),
    ("الخليج العربي", 51.3, 26.8),
    ("بحر العرب", 63.0, 16.5),
    ("بحر قزوين", 50.8, 41.6),
    ("البحر الأسود", 34.2, 43.2),
    ("المحيط الهندي", 74.0, 4.0),
    ("المحيط الأطلسي", -22.0, 30.0),
]

_WORLD_GEO_CACHE: Optional[List[Dict[str, Any]]] = None


def _load_world_countries_geo() -> List[Dict[str, Any]]:
    """تحميل بيانات خريطة العالم الحقيقية (Natural Earth 50m) محليًا بدون إنترنت."""
    global _WORLD_GEO_CACHE
    if _WORLD_GEO_CACHE is not None:
        return _WORLD_GEO_CACHE
    here = Path(__file__).resolve().parent
    candidates = [
        here / "static" / "vendor" / "world_countries_geo.json",
        Path("/Users/maa/almujtahed-v2/web_ui/static/vendor/world_countries_geo.json"),
        Path("/Users/maa/Library/Application Support/Almoghni/runtime/web_ui/static/vendor/world_countries_geo.json"),
        Path("/Applications/almoghni.app/Contents/Resources/source/web_ui/static/vendor/world_countries_geo.json"),
    ]
    for p in candidates:
        if p.is_file():
            try:
                _WORLD_GEO_CACHE = json.loads(p.read_text(encoding="utf-8"))
                return _WORLD_GEO_CACHE
            except Exception:
                pass
    _WORLD_GEO_CACHE = []
    return _WORLD_GEO_CACHE


def compute_geo_viewport(lons: List[float], lats: List[float], w: float, h: float) -> Tuple[float, float, float, float]:
    """حساب نافذة عرض جغرافية متناسقة حقيقيًا (True-aspect viewport) بلا مطّ أو تشويه للقارات."""
    import math
    if not lons or not lats:
        return (10.0, 82.0, 10.0, 48.0)
    min_lo, max_lo = min(lons), max(lons)
    min_la, max_la = min(lats), max(lats)
    # هامش واسع يظهر القارات والبحار الحقيقية حول مسار الرحلة
    span_lo = max(24.0, (max_lo - min_lo) * 1.48 + 14.0)
    span_la = max(16.0, (max_la - min_la) * 1.55 + 9.0)
    mid_lo = (min_lo + max_lo) / 2.0
    mid_la = (min_la + max_la) / 2.0
    cos_lat = max(0.35, math.cos(math.radians(mid_la)))
    target_ratio = w / max(1.0, h)
    # موازنة نسبة الطول للعرض وفق عامل cos(lat) الحقيقي
    geo_ratio = (span_lo * cos_lat) / max(1.0, span_la)
    if geo_ratio < target_ratio:
        span_lo = (span_la * target_ratio) / cos_lat
    else:
        span_la = (span_lo * cos_lat) / target_ratio
    lon_min = max(-180.0, mid_lo - span_lo / 2.0)
    lon_max = min(180.0, mid_lo + span_lo / 2.0)
    lat_min = max(-60.0, mid_la - span_la / 2.0)
    lat_max = min(78.0, mid_la + span_la / 2.0)
    return (round(lon_min, 2), round(lon_max, 2), round(lat_min, 2), round(lat_max, 2))


def project_geo_to_svg(lon: float, lat: float, lon_min: float = 10.0, lon_max: float = 82.0, lat_min: float = 10.0, lat_max: float = 48.0, w: float = 1660.0, h: float = 640.0, clamp: bool = True) -> Tuple[float, float]:
    """إسقاط جغرافي دقيق لإحداثيات العالم الحقيقي على لوحة SVG."""
    x = ((lon - lon_min) / max(0.5, lon_max - lon_min)) * w
    y = ((lat_max - lat) / max(0.5, lat_max - lat_min)) * h
    if clamp:
        x = max(72.0, min(w - 72.0, x))
        y = max(72.0, min(h - 64.0, y))
    return round(x, 1), round(y, 1)


def build_real_world_map_svg_layers(
    lon_min: float, lon_max: float, lat_min: float, lat_max: float, w: float, h: float
) -> str:
    """بناء طبقات خريطة العالم الحقيقية (سواحل وحدود Natural Earth 50m + شبكة خطوط طول/عرض + أسماء البحار)."""
    countries = _load_world_countries_geo()
    parts: List[str] = []

    # 1) شبكة خطوط الطول والعرض الحقيقية كل 10 درجات
    grid_lines: List[str] = []
    lo_start = int(lon_min // 10) * 10
    for lo in range(lo_start, int(lon_max) + 11, 10):
        gx, _ = project_geo_to_svg(lo, lat_min, lon_min, lon_max, lat_min, lat_max, w, h, clamp=False)
        if 0 <= gx <= w:
            grid_lines.append(f'<line x1="{gx}" y1="0" x2="{gx}" y2="{int(h)}"/>')
    la_start = int(lat_min // 10) * 10
    for la in range(la_start, int(lat_max) + 11, 10):
        _, gy = project_geo_to_svg(lon_min, la, lon_min, lon_max, lat_min, lat_max, w, h, clamp=False)
        if 0 <= gy <= h:
            grid_lines.append(f'<line x1="0" y1="{gy}" x2="{int(w)}" y2="{gy}"/>')
    parts.append(f'<g opacity="0.14" stroke="#f0c969" stroke-width="1" stroke-dasharray="5 6">{"".join(grid_lines)}</g>')

    # 2) مسارات القارات والدول الحقيقية (Natural Earth 50m) داخل نافذة العرض
    pad_lo, pad_la = 4.0, 4.0
    country_paths: List[str] = []
    for c in countries:
        d_segs: List[str] = []
        for ring in c.get("r") or []:
            xs = [pt[0] for pt in ring]
            ys = [pt[1] for pt in ring]
            if max(xs) < lon_min - pad_lo or min(xs) > lon_max + pad_lo or max(ys) < lat_min - pad_la or min(ys) > lat_max + pad_la:
                continue
            pts_str = []
            for idx_p, pt in enumerate(ring):
                px, py = project_geo_to_svg(pt[0], pt[1], lon_min, lon_max, lat_min, lat_max, w, h, clamp=False)
                pts_str.append(f"{'M' if idx_p == 0 else 'L'}{px},{py}")
            if len(pts_str) >= 3:
                d_segs.append(" ".join(pts_str) + " Z")
        if d_segs:
            country_paths.append(f'<path d="{" ".join(d_segs)}"/>')

    if country_paths:
        # ظل ساحلي عميق + طبقة اليابسة الزمردية بحدود ذهبية حقيقية للدول والسواحل
        parts.append(
            '<g fill="rgba(19, 76, 58, 0.84)" stroke="rgba(240, 201, 105, 0.38)" stroke-width="1.4" stroke-linejoin="round">'
            + "".join(country_paths)
            + "</g>"
        )

    # 3) تسميات البحار والمحيطات الواقعة داخل النافذة بخط خرائطي لطيف
    water_els: List[str] = []
    for label_ar, wlo, wla in WORLD_WATER_LABELS:
        if lon_min + 2.0 <= wlo <= lon_max - 2.0 and lat_min + 1.5 <= wla <= lat_max - 1.5:
            wx, wy = project_geo_to_svg(wlo, wla, lon_min, lon_max, lat_min, lat_max, w, h, clamp=False)
            water_els.append(
                f'<text x="{wx}" y="{wy}" text-anchor="middle" fill="rgba(125, 211, 252, 0.44)" font-size="16" font-weight="800" letter-spacing="1">{_esc(label_ar)}</text>'
            )
    if water_els:
        parts.append(f'<g>{"".join(water_els)}</g>')

    return "\n        ".join(parts)


def resolve_city_coords(city_name: str, lon: Optional[float] = None, lat: Optional[float] = None, fallback_idx: int = 0) -> Tuple[Optional[float], Optional[float]]:
    """إرجاع (lon, lat) الجغرافية الحقيقية للمدينة/الموضع التاريخي من الأطلس الشامل أو من النموذج، بلا مسار ثابت."""
    # 1) فحص الإحداثيات القادمة من النموذج إن كانت صالحة
    model_coords: Optional[Tuple[float, float]] = None
    if lon is not None and lat is not None:
        try:
            lo_f, la_f = float(lon), float(lat)
            if -180.0 <= lo_f <= 180.0 and -60.0 <= la_f <= 78.0 and not (abs(lo_f) < 0.01 and abs(la_f) < 0.01):
                model_coords = (round(lo_f, 3), round(la_f, 3))
        except Exception:
            model_coords = None

    # 2) مطابقة ذكية ضد الأطلس التاريخي الموسّع (أولوية عالية لضمان دقة المواقع التاريخية)
    raw_name = str(city_name or "").strip()
    norm = _norm_place_name(raw_name)
    if norm:
        # أ) تطابق مباشر كامل
        if norm in _NORM_CITY_INDEX:
            return _NORM_CITY_INDEX[norm]
        # ب) إزالة البادئات التاريخية الشائعة (فتح، معركة، غزوة، حصن، مدينة، ثغر، قلعة، إقليم...)
        prefixes = ("فتح ", "معركه ", "غزوه ", "حصن ", "مدينه ", "ثغر ", "قلعه ", "اقليم ", "بلاد ", "جبل ", "موقعه ", "وقعه ")
        stripped = norm
        for pf in prefixes:
            if stripped.startswith(pf):
                stripped = stripped[len(pf):].strip()
        if stripped in _NORM_CITY_INDEX:
            return _NORM_CITY_INDEX[stripped]
        if stripped.startswith("ال") and stripped[2:] in _NORM_CITY_INDEX:
            return _NORM_CITY_INDEX[stripped[2:]]
        # ج) مطابقة كلمات كاملة داخل الاسم (بأطول مفتاح مطابق لمنع التباس الكلمات القصيرة)
        tokens = set(stripped.split())
        best_match: Optional[Tuple[int, Tuple[float, float]]] = None
        for k_norm, coords in _NORM_CITY_INDEX.items():
            if len(k_norm) < 3:
                continue
            if k_norm in tokens or (f" {k_norm} " in f" {stripped} "):
                score = len(k_norm)
                if best_match is None or score > best_match[0]:
                    best_match = (score, coords)
        if best_match is not None:
            return best_match[1]

    # 3) إن لم يكن في الأطلس نعتمد إحداثيات النموذج الحقيقية إن وجدت
    if model_coords is not None:
        return model_coords

    # 4) لا نُعيد أبدًا مسارًا ثابتًا (كالبخاري أو مكة)! نعيد (None, None) لتُعالج سياقيًا
    return (None, None)


def _esc(s: Any) -> str:
    return _html.escape(str(s or ""), quote=True)


def find_hyperframes_cli() -> Optional[str]:
    """العثور على أداة hyperframes CLI المثبّتة محليًا أو عالميًا."""
    here = Path(__file__).resolve().parent
    candidates = [
        here / "hyperframes_runtime" / "node_modules" / ".bin" / "hyperframes",
        Path("/Users/maa/almujtahed-v2/web_ui/hyperframes_runtime/node_modules/.bin/hyperframes"),
        Path("/Users/maa/Library/Application Support/Almoghni/runtime/web_ui/hyperframes_runtime/node_modules/.bin/hyperframes"),
        Path("/Applications/almoghni.app/Contents/Resources/source/web_ui/hyperframes_runtime/node_modules/.bin/hyperframes"),
    ]
    for p in candidates:
        if p.is_file() and os.access(str(p), os.X_OK):
            return str(p)
    found = shutil.which("hyperframes")
    return found


def find_gsap_js() -> Optional[str]:
    """العثور على ملف gsap.min.js المحلي."""
    here = Path(__file__).resolve().parent
    candidates = [
        here / "static" / "vendor" / "gsap.min.js",
        here / "hyperframes_runtime" / "node_modules" / "gsap" / "dist" / "gsap.min.js",
        Path("/Users/maa/almujtahed-v2/web_ui/static/vendor/gsap.min.js"),
        Path("/Users/maa/Library/Application Support/Almoghni/runtime/web_ui/static/vendor/gsap.min.js"),
    ]
    for p in candidates:
        if p.is_file():
            return str(p)
    return None


def validate_studio_script(data: Any, fallback_title: str = "عرض تعليمي استوديوي") -> Dict[str, Any]:
    """التحقق من سيناريو الاستوديو مع دعم نوع visual_timeline الإضافي وضبط التوقيت التراكمي."""
    if not isinstance(data, dict):
        data = {}
    title = str(data.get("title") or fallback_title).strip()[:110]
    discipline = str(data.get("discipline") or "المغني الإنفوجرافي").strip()[:55]
    raw_scenes = data.get("scenes") if isinstance(data.get("scenes"), list) else []
    valid_types = {"title", "journey_map", "visual_timeline", "pillars", "decision_tree", "examples", "steps", "quote_outro"}
    scenes: List[Dict[str, Any]] = []

    for idx, sc in enumerate(raw_scenes[:8]):
        if not isinstance(sc, dict):
            continue
        sc_type = str(sc.get("type") or "").strip().lower()
        if sc_type not in valid_types:
            sc_type = "title" if idx == 0 else "pillars"
        narration = str(sc.get("narration") or "").strip()[:520]
        est_dur = max(4.2, min(14.0, round(len(narration) / 13.0 + 1.4, 1))) if narration else 5.5
        try:
            dur = float(sc.get("duration") or est_dur)
        except Exception:
            dur = est_dur
        dur = max(3.8, min(16.0, round(dur, 2)))

        clean: Dict[str, Any] = {
            "type": sc_type,
            "heading": str(sc.get("heading") or title).strip()[:100],
            "narration": narration,
            "duration": dur,
        }

        if sc_type == "title":
            clean["badge"] = str(sc.get("badge") or "برنامج تعليمي مرئي · استوديو المغني").strip()[:60]
            clean["subtitle"] = str(sc.get("subtitle") or "").strip()[:150]
            clean["tag"] = str(sc.get("tag") or "خلاصة محرّرة وموثّقة").strip()[:70]
            clean["pill_a"] = str(sc.get("pill_a") or "").strip()[:48]
            clean["pill_b"] = str(sc.get("pill_b") or "").strip()[:48]
            clean["hero_image_prompt"] = str(sc.get("hero_image_prompt") or "").strip()[:240]
        elif sc_type == "journey_map":
            clean["subtitle"] = str(sc.get("subtitle") or "").strip()[:130]
            clean["map_image_prompt"] = str(sc.get("map_image_prompt") or "").strip()[:240]
            stops = []
            for si, stp in enumerate((sc.get("stops") or [])[:6]):
                if not isinstance(stp, dict):
                    continue
                cname = str(stp.get("city") or "").strip()[:36]
                if not cname:
                    continue
                lon, lat = resolve_city_coords(cname, stp.get("lon"), stp.get("lat"), si)
                stops.append({
                    "city": cname,
                    "year": str(stp.get("year") or "").strip()[:22],
                    "role": str(stp.get("role") or "").strip()[:64],
                    "icon": str(stp.get("icon") or "").strip()[:20],
                    "landmark_prompt": str(stp.get("landmark_prompt") or "").strip()[:220],
                    "lon": lon,
                    "lat": lat,
                })
            known = [(s["lon"], s["lat"]) for s in stops if s.get("lon") is not None and s.get("lat") is not None]
            if stops and known:
                # أي محطة نادرة بلا إحداثيات تُستقطب سياقيًا بجوار أقرب محطة معروفة في نفس الرحلة لا في مدينة أخرى!
                for si, s in enumerate(stops):
                    if s.get("lon") is None or s.get("lat") is None:
                        prev_k = next(((stops[j]["lon"], stops[j]["lat"]) for j in range(si - 1, -1, -1) if stops[j].get("lon") is not None), None)
                        next_k = next(((stops[j]["lon"], stops[j]["lat"]) for j in range(si + 1, len(stops)) if stops[j].get("lon") is not None), None)
                        if prev_k and next_k:
                            s["lon"] = round((prev_k[0] + next_k[0]) / 2.0, 2)
                            s["lat"] = round((prev_k[1] + next_k[1]) / 2.0, 2)
                        else:
                            ref = prev_k or next_k or known[0]
                            s["lon"] = round(ref[0] + 1.2 * (1 if si % 2 == 0 else -1), 2)
                            s["lat"] = round(ref[1] + 0.8, 2)
                clean["stops"] = stops
                clean["stats"] = [str(s).strip()[:40] for s in (sc.get("stats") or [])[:4] if str(s).strip()]
            else:
                # إن لم تتوفر محطات جغرافية حقيقية للموضوع، نحول المشهد لمسار زمني بدل مسار خاطئ!
                clean["type"] = "visual_timeline"
                clean["nodes"] = [
                    {"label": str(i + 1), "caption": (stp.get("city") or f"محطة {i + 1}")[:36], "alert": (stp.get("year") or "")[:36], "kind": "gold" if i == len(stops) - 1 else "normal"}
                    for i, stp in enumerate(stops[:5])
                ] or [
                    {"label": "١", "caption": "البداية", "alert": "", "kind": "normal"},
                    {"label": "٢", "caption": "المحور الرئيس", "alert": "", "kind": "gold"},
                    {"label": "٣", "caption": "النتيجة", "alert": "", "kind": "normal"},
                ]
                clean["cards"] = [
                    {"badge": str(i + 1), "title": (stp.get("city") or "")[:44], "desc": (stp.get("role") or "")[:110], "tone": ("emerald", "gold", "coral")[i % 3]}
                    for i, stp in enumerate(stops[:3])
                ]
        elif sc_type == "visual_timeline":
            clean["subtitle"] = str(sc.get("subtitle") or "").strip()[:120]
            nodes = []
            for ni, nd in enumerate((sc.get("nodes") or [])[:6]):
                if not isinstance(nd, dict):
                    continue
                kind = str(nd.get("kind") or "normal").strip().lower()
                if kind not in ("normal", "warn", "danger", "gold"):
                    kind = "normal"
                nodes.append({
                    "label": str(nd.get("label") or (ni + 1)).strip()[:10],
                    "caption": str(nd.get("caption") or "").strip()[:40],
                    "alert": str(nd.get("alert") or "").strip()[:42],
                    "kind": kind,
                })
            cards = []
            for ci, cd in enumerate((sc.get("cards") or [])[:4]):
                if not isinstance(cd, dict):
                    continue
                tone = str(cd.get("tone") or ("coral" if ci == 0 else ("emerald" if ci == 1 else "gold"))).strip().lower()
                if tone not in ("coral", "emerald", "gold", "sky"):
                    tone = "gold"
                cards.append({
                    "badge": str(cd.get("badge") or (ci + 1)).strip()[:4],
                    "title": str(cd.get("title") or "").strip()[:48],
                    "desc": str(cd.get("desc") or "").strip()[:115],
                    "tone": tone,
                })
            clean["nodes"] = nodes or [
                {"label": "١", "caption": "المحطة الأولى", "alert": "", "kind": "normal"},
                {"label": "٢", "caption": "المحطة الثانية", "alert": "نقطة الانتباه", "kind": "warn"},
                {"label": "٣", "caption": "النتيجة", "alert": "", "kind": "gold"},
            ]
            clean["cards"] = cards
        elif sc_type == "pillars":
            items = []
            for ii, it in enumerate((sc.get("items") or [])[:4]):
                if not isinstance(it, dict):
                    continue
                items.append({
                    "icon": str(it.get("icon") or (ii + 1)).strip()[:6],
                    "title": str(it.get("title") or "").strip()[:55],
                    "desc": str(it.get("desc") or "").strip()[:125],
                })
            clean["items"] = items or [{"icon": "١", "title": clean["heading"], "desc": narration[:110]}]
        elif sc_type == "decision_tree":
            clean["root_label"] = str(sc.get("root_label") or clean["heading"]).strip()[:85]
            for key, def_lbl in (("branch_a", "المسار الأول"), ("branch_b", "المسار الثاني")):
                br = sc.get(key) if isinstance(sc.get(key), dict) else {}
                pts = [str(p).strip()[:125] for p in (br.get("points") or [])[:4] if str(p).strip()]
                clean[key] = {
                    "label": str(br.get("label") or def_lbl).strip()[:50],
                    "badge": str(br.get("badge") or "").strip()[:38],
                    "points": pts or ["تفصيل المسار"],
                }
        elif sc_type == "examples":
            cases = []
            for cs in (sc.get("cases") or [])[:4]:
                if not isinstance(cs, dict):
                    continue
                tag = str(cs.get("tag") or "neutral").strip().lower()
                if tag not in ("a", "b", "neutral"):
                    tag = "neutral"
                cases.append({
                    "case": str(cs.get("case") or "").strip()[:115],
                    "ruling": str(cs.get("ruling") or "").strip()[:55],
                    "tag": tag,
                })
            clean["cases"] = cases or [{"case": clean["heading"], "ruling": "الحكم المقرر", "tag": "a"}]
        elif sc_type == "steps":
            steps = []
            for si, st in enumerate((sc.get("steps") or [])[:4]):
                if not isinstance(st, dict):
                    continue
                steps.append({
                    "step": str(st.get("step") or (si + 1)).strip()[:6],
                    "title": str(st.get("title") or "").strip()[:52],
                    "desc": str(st.get("desc") or "").strip()[:115],
                })
            clean["steps"] = steps or [{"step": "١", "title": clean["heading"], "desc": narration[:100]}]
        elif sc_type == "quote_outro":
            clean["quote"] = str(sc.get("quote") or "").strip()[:180]
            clean["rule_a"] = str(sc.get("rule_a") or "").strip()[:95]
            clean["rule_b"] = str(sc.get("rule_b") or "").strip()[:95]
            clean["rule_summary"] = str(sc.get("rule_summary") or "").strip()[:200]
            clean["sources"] = [str(s).strip()[:75] for s in (sc.get("sources") or [])[:4] if str(s).strip()]

        scenes.append(clean)

    if not scenes:
        return build_sujud_studio_script()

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


def build_sujud_studio_script() -> Dict[str, Any]:
    """نموذج استوديوي مدمج لبرنامج «سجود السهو: قبل السلام وبعده» بمخطط الركعات والميزان الفقهي."""
    raw = {
        "title": "سجود السهو في الصلاة: قبل السلام وبعده",
        "discipline": "الفقه المقارن · العبادات",
        "scenes": [
            {
                "type": "title",
                "badge": "برنامج تعليمي فقهي مرئي · Motions Lab",
                "heading": "سجود السهو في الصلاة",
                "subtitle": "خريطة بصرية حركية لضابط الحالات الموجبة للسجود قبل السلام أو بعده",
                "tag": "خلاصة محرّرة من أمهات الفقه والحديث",
                "pill_a": "✓ قبل السلام · جبرٌ للنقص",
                "pill_b": "✓ بعد السلام · ترغيمٌ للزيادة",
                "narration": "في هذا العرض المرئي نضبط حالات سجود السهو في الصلاة بأيسر خريطة: متى يكون قبل السلام ومتى يكون بعده.",
                "duration": 4.8,
            },
            {
                "type": "visual_timeline",
                "heading": "كيف يقع السهو داخل ركعات الصلاة؟",
                "subtitle": "رسم حركي حيّ للأسباب الثلاثة الموجبة لسجود السهو",
                "nodes": [
                    {"label": "١", "caption": "الركعة الأولى", "alert": "", "kind": "normal"},
                    {"label": "٢", "caption": "الركعة الثانية", "alert": "نسيان التشهد الأول (−)", "kind": "warn"},
                    {"label": "٣", "caption": "الركعة الثالثة", "alert": "شك: ٣ أم ٤ ؟", "kind": "gold"},
                    {"label": "٤", "caption": "الركعة الرابعة", "alert": "", "kind": "normal"},
                    {"label": "٥!", "caption": "ركعة زائدة (+)", "alert": "زيادة ركعة سهوًا (+)", "kind": "danger"},
                ],
                "cards": [
                    {"badge": "+", "title": "١. الزيادة", "desc": "زيادة ركعة أو ركوع أو سجود أو سلام قبل التمام سهوًا", "tone": "coral"},
                    {"badge": "−", "title": "٢. النقص", "desc": "ترك واجب من واجبات الصلاة كالتشهد الأول نسيانًا", "tone": "emerald"},
                    {"badge": "؟", "title": "٣. الشك", "desc": "التردد بين الأقل والأكثر: هل صلى ثلاثًا أم أربعًا؟", "tone": "gold"},
                ],
                "narration": "تأمل مسار الصلاة: يقع السهو لأحد ثلاثة أسباب: زيادة ركعة أو فعل سهوًا، أو نقص بترك واجب كالتشهد الأول، أو الشك في عدد الركعات.",
                "duration": 6.8,
            },
            {
                "type": "decision_tree",
                "heading": "الميزان الجامع: قبل السلام أم بعد السلام؟",
                "root_label": "تحديد موضع سجدتي السهو على الراجح التفصيلي",
                "branch_a": {
                    "label": "قبل السلام",
                    "badge": "جبرٌ للنقص",
                    "points": [
                        "النقص: كنسيان التشهد الأول (حديث ابن بحينة)",
                        "الشك بلا ترجيح: يبني على الأقل ثم يسجد قبل السلام",
                        "اجتماع زيادة ونقص في صلاة واحدة (تغليبًا للنقص)",
                    ],
                },
                "branch_b": {
                    "label": "بعد السلام",
                    "badge": "ترغيمٌ للزيادة",
                    "points": [
                        "الزيادة المحضة: كصلاة الظهر خمسًا (حديث ابن مسعود)",
                        "السلام قبل إتمام الصلاة ثم البناء عليها (حديث ذي اليدين)",
                        "الشك مع غلبة الظن (التحري): يعمل بالأغلب ويسجد بعد السلام",
                    ],
                },
                "narration": "الميزان الجامع واضح جدًا: يكون قبل السلام عند النقص والشك بلا ترجيح جبرًا للنقص، ويكون بعد السلام عند الزيادة المحضة والشك مع غلبة الظن ترغيمًا للشيطان.",
                "duration": 8.2,
            },
            {
                "type": "examples",
                "heading": "تطبيقات عملية فورية",
                "cases": [
                    {"case": "قام للركعة الثالثة ونسي التشهد الأول", "ruling": "✓ قبل السلام", "tag": "a"},
                    {"case": "صلى الظهر خمس ركعات سهوًا وتذكّر بعد السلام", "ruling": "✓ بعد السلام", "tag": "b"},
                    {"case": "شك هل صلى ثلاثًا أم أربعًا ولم يغلب على ظنه شيء", "ruling": "✓ يبني على ٣ · قبل السلام", "tag": "a"},
                    {"case": "شك ثم غلب على ظنه أنها أربع فأتمّ صلاته", "ruling": "✓ يعمل بالأغلب · بعد السلام", "tag": "b"},
                ],
                "narration": "وهذه أربع حالات يومية: نسيان التشهد الأول قبل السلام، وزيادة ركعة بعد السلام، والشك بلا ترجيح يبني على الأقل قبل السلام، والشك مع غلبة الظن يعمل بالأغلب بعد السلام.",
                "duration": 6.4,
            },
            {
                "type": "quote_outro",
                "heading": "القاعدة الحافظة لسجود السهو",
                "quote": "«ما كان عن نقص أو بناء على اليقين فقبل السلام؛ وما كان عن زيادة أو تحرٍّ فبعد السلام»",
                "rule_a": "النقصُ والبناءُ على اليقين ⬅ قبل السلام",
                "rule_b": "والزيادةُ والتحرّي (غلبة الظن) ⬅ بعد السلام",
                "rule_summary": "وفي الأمر سعة عند أكثر العلماء، والأكمل اتباع السنة النبوية في موضع كل سبب.",
                "sources": ["صحيح البخاري · كتاب السهو", "صحيح مسلم · باب السهو", "المغني لابن قدامة"],
                "narration": "احفظ القاعدة بجملتين: النقص والبناء على اليقين قبل السلام، والزيادة والتحري بعد السلام.",
                "duration": 4.8,
            },
        ],
    }
    return validate_studio_script(raw)


def build_bukhari_journey_script() -> Dict[str, Any]:
    """نموذج استوديوي متكامل لـ «رحلة الإمام البخاري في طلب الحديث» بخارطة العالم الإسلامي وسقوط الدبابيس ومعالم المدن."""
    raw = {
        "title": "رحلة الإمام البخاري في طلب الحديث",
        "discipline": "التراجم والحديث · رحلات العلماء",
        "scenes": [
            {
                "type": "title",
                "badge": "وثائقي إنفوجرافي حركي · Motions Lab",
                "heading": "رحلة الإمام البخاري في طلب الحديث",
                "subtitle": "ستة عشر عامًا بين بخارى والحرمين والعراق والشام ومصر في جمع السنة النبوية",
                "tag": "أمير المؤمنين في الحديث (١٩٤ – ٢٥٦ هـ)",
                "pill_a": "🧭 ٦ أقاليم تاريخية كبرى",
                "pill_b": "📚 ١٠٨٠ شيخًا و٦٠٠ ألف حديث",
                "hero_image_prompt": "Atmospheric editorial illustration of ancient Silk Road Islamic scholarly library with glowing brass astrolabe, illuminated parchment scrolls, distant Bukhara turquoise domes at dusk, deep emerald and warm gold palette, no text, no letters",
                "narration": "انطلق الإمام محمد بن إسماعيل البخاري من بخارى وهو ابن ست عشرة سنة في رحلة علمية مهيبة جاب فيها حواضر العالم الإسلامي لجمع السنة النبوية وتمحيص أسانيدها.",
                "duration": 5.0,
            },
            {
                "type": "journey_map",
                "heading": "خارطة الرحلة العلمية عبر حواضر الإسلام",
                "subtitle": "تتبّع مسار الإمام البخاري وسقوط دبابيس المدن والمعالم التي زارها",
                "stops": [
                    {
                        "city": "بخارى", "year": "١٩٤هـ", "role": "النشأة وحفظ الحديث صبيًا", "icon": "city",
                        "landmark_prompt": "Editorial architectural miniature illustration of historic Bukhara turquoise tile dome and Kalon minaret at golden sunset, warm gold and deep emerald tones, no text",
                    },
                    {
                        "city": "نيسابور", "year": "٢٠٩هـ", "role": "السماع من إسحاق بن راهويه", "icon": "scroll",
                        "landmark_prompt": "Editorial illustration of medieval Khorasan Nishapur madrasa courtyard arches with lanterns, deep teal and gold palette, no text",
                    },
                    {
                        "city": "بغداد", "year": "٢١٨هـ", "role": "لقاء الإمام أحمد بن حنبل", "icon": "book",
                        "landmark_prompt": "Editorial illustration of Abbasid Baghdad House of Wisdom grand archway overlooking the Tigris river at twilight, emerald and gold, no text",
                    },
                    {
                        "city": "دمشق", "year": "٢٢٠هـ", "role": "الرواية عن محدّثي الشام", "icon": "mosque",
                        "landmark_prompt": "Editorial illustration of the historic Umayyad Mosque in Damascus courtyard and minarets with warm golden glow, no text",
                    },
                    {
                        "city": "مكة المكرمة", "year": "٢١٠هـ", "role": "بداية الرحلة ومجاورة الحرم", "icon": "kaaba",
                        "landmark_prompt": "Editorial dignified artistic illustration of historic Masjid al-Haram and the Kaaba in warm gold and deep emerald moonlight, no text",
                    },
                    {
                        "city": "مصر", "year": "٢٢٢هـ", "role": "السماع من أعلام الفسطاط", "icon": "compass",
                        "landmark_prompt": "Editorial illustration of historic Fustat Cairo mosque domes beside the Nile river at dusk, gold and teal aesthetic, no text",
                    },
                ],
                "stats": ["🧭 ١٦ عامًا في الرحلة", "🏙️ أكثر من ١٠ حواضر", "🎓 ١٠٨٠ شيخًا", "📖 ٦٠٠ ألف حديث"],
                "narration": "بدأت الرحلة من بخارى نحو الحجاز ومكة والمدينة، حيث ألّف التاريخ الكبير عند قبر النبي صلى الله عليه وسلم، ثم طاف بالبصرة والكوفة وبغداد والشام ومصر ونيسابور.",
                "duration": 10.5,
            },
            {
                "type": "pillars",
                "heading": "أبرز محطات التأليف ومنهجه الدقيق",
                "items": [
                    {"icon": "mosque", "title": "التاريخ الكبير بالمدينة", "desc": "صنّفه في الليالي المقمرة عند الروضة الشريفة وهو ابن ثمان عشرة سنة"},
                    {"icon": "book", "title": "تأليف الجامع الصحيح", "desc": "انتقاه في ست عشرة سنة ولم يضع فيه حديثًا إلا اغتسل وصلّى ركعتين"},
                    {"icon": "shield", "title": "دقة الجرح والتعديل", "desc": "اشترط المعاصرة وثبوت اللُّقيا في الإسناد فصار أصحّ كتاب بعد كتاب الله"},
                ],
                "narration": "تميّز الإمام البخاري بمنهج نقدي فريد: ألّف التاريخ الكبير في المدينة، وصنّف الجامع الصحيح في ست عشرة سنة بشرط ثبوت اللقاء بين الراوي وشيخه.",
                "duration": 6.2,
            },
            {
                "type": "quote_outro",
                "heading": "أثر الرحلة الخالد",
                "quote": "«ما وضعتُ في كتابي الصحيح حديثًا إلا اغتسلتُ قبل ذلك وصلّيتُ ركعتين»",
                "rule_a": "رحلة ١٦ عامًا عبر الأقاليم ⬅ أصحّ كتاب بعد كتاب الله",
                "rule_b": "عنايةٌ بالإسناد والرحلة ⬅ حفظُ السنة النبوية للأمة",
                "rule_summary": "توفي الإمام البخاري ليلة عيد الفطر سنة ٢٥٦هـ بقرية خرتنك قرب سمرقند، وبقي أثر رحلته منارةً للعلم.",
                "sources": ["سير أعلام النبلاء للذهبي", "هدي الساري لابن حجر", "تاريخ بغداد للخطيب"],
                "narration": "وبهذه الهمة العالية والرحلة المباركة، حفظ الله للإمام البخاري أثره فبقي صحيحه منارةً خالدة للسنة النبوية.",
                "duration": 4.8,
            },
        ],
    }
    return validate_studio_script(raw)


def collect_image_jobs(
    script: Dict[str, Any],
    motion_style: str = "flat_kinetic_mix",
    asset_mode: str = "auto",
    aspect: str = "16:9",
) -> List[Dict[str, Any]]:
    """
    استخراج قائمة مهام توليد الصور/القصاصات عبر نماذج توليد الصور في OpenRouter حسب نوع الموشن ونوع الأصول:
    - vector_svg / icons_cards: لا حاجة لتوليد صور نقطية (يُعتمد على الفيكتور والأيقونات).
    - ai_cutout: توليد عناصر/شخصيات/معالم معزولة على خلفية صافية لقصّها تلقائيًا إلى PNG شفافة (وكولاج ورقي).
    - ai_realistic: توليد خلفيات ومشاهد حقيقية أو ثلاثية الأبعاد متوافقة مع مقاس الشاشة (عرضي/طولي).
    """
    resolved_mode = msa.resolve_asset_mode(asset_mode, motion_style)
    if resolved_mode in ("vector_svg", "icons_cards"):
        return []

    st_info = msa.resolve_motion_style(motion_style)
    style_art = st_info.get("image_style_prompt") or "Editorial painterly-vector Islamic heritage illustration"
    is_vertical = str(aspect or "16:9").strip() == "9:16"
    bg_size = "1024x1536" if is_vertical else "1536x1024"
    is_cutout = resolved_mode == "ai_cutout"
    is_collage = str(motion_style or "").strip().lower() == "collage_cutout"

    no_text_guard = (
        "Strictly NO text, NO letters, NO Arabic writing, NO numbers, NO labels, NO watermarks. "
        f"Art direction: {style_art}."
    )
    cutout_guard = (
        "Isolated single subject centered cleanly with generous margin on a 100% pure uniform solid #FFFFFF white background, "
        "crisp silhouette edges, no floor shadow, no frame, ready for alpha background cutout. "
        f"{no_text_guard}"
    )

    jobs: List[Dict[str, Any]] = []
    scenes = script.get("scenes") or []
    content_art_count = 0

    for s_idx, sc in enumerate(scenes):
        sc_type = sc.get("type") or ""
        heading = str(sc.get("heading") or script.get("title") or "Islamic scholarship").strip()
        if sc_type == "title":
            base_p = sc.get("hero_image_prompt") or f"Symbolic iconic visual representing {heading}"
            if is_cutout:
                jobs.append({
                    "key": f"scene_cutout_{s_idx}",
                    "filename": f"scene_cutout_{s_idx}.png",
                    "size": "1024x1024",
                    "cutout": True,
                    "sticker_border": is_collage,
                    "prompt": f"{base_p}. {cutout_guard}",
                })
            else:
                jobs.append({
                    "key": "hero_bg",
                    "filename": "hero_bg.png",
                    "size": bg_size,
                    "cutout": False,
                    "sticker_border": False,
                    "prompt": f"{base_p}. Cinematic composition with calm darker center area for clean Arabic typography overlay. {no_text_guard}",
                })
        elif sc_type == "journey_map":
            for st_idx, stp in enumerate((sc.get("stops") or [])[:5]):
                city_en = stp.get("landmark_prompt") or f"Iconic historic landmark architecture of {stp.get('city', 'historic city')}"
                jobs.append({
                    "key": f"map_{s_idx}_stop_{st_idx}",
                    "filename": f"map_{s_idx}_stop_{st_idx}.png",
                    "size": "1024x1024",
                    "cutout": is_cutout,
                    "sticker_border": is_collage,
                    "prompt": f"{city_en}. {cutout_guard if is_cutout else 'Clean centered square iconic landmark vignette portrait, rich details. ' + no_text_guard}",
                })
        elif content_art_count < 3 and sc_type in ("pillars", "visual_timeline", "steps", "examples", "decision_tree", "quote_outro"):
            content_art_count += 1
            sc_hint = str(sc.get("visual_prompt") or sc.get("subtitle") or heading).strip()
            if is_cutout:
                jobs.append({
                    "key": f"scene_cutout_{s_idx}",
                    "filename": f"scene_cutout_{s_idx}.png",
                    "size": "1024x1024",
                    "cutout": True,
                    "sticker_border": is_collage,
                    "prompt": f"Clean symbolic object or illustrated character representing: {sc_hint}. {cutout_guard}",
                })
            else:
                jobs.append({
                    "key": f"scene_art_{s_idx}",
                    "filename": f"scene_art_{s_idx}.png",
                    "size": "1024x1024",
                    "cutout": False,
                    "sticker_border": False,
                    "prompt": f"High-craft visual scene representing: {sc_hint}. {no_text_guard}",
                })
    return jobs[:7]


def _compute_studio_sfx_cues(script: Dict[str, Any]) -> List[Tuple[float, str]]:
    """استخراج جدول زمني دقيق للمؤثرات الصوتية متزامن مع كل حركة GSAP في الاستوديو."""
    cues: List[Tuple[float, str]] = []
    for sc in script.get("scenes") or []:
        st = float(sc.get("start_sec") or 0.0)
        sc_type = str(sc.get("type") or "")
        cues.append((round(st + 0.05, 3), "whoosh"))
        if sc_type == "title":
            cues.extend([(round(st + 0.42, 3), "pop"), (round(st + 0.72, 3), "sparkle"), (round(st + 1.15, 3), "arrow")])
        elif sc_type == "journey_map":
            stops = sc.get("stops") or []
            n = max(1, len(stops))
            step_t = min(1.35, max(0.85, (float(sc.get("duration") or 9.0) - 1.6) / n))
            for i in range(n):
                base = st + 0.65 + i * step_t
                if i > 0:
                    cues.append((round(base - 0.35, 3), "arrow"))
                cues.append((round(base, 3), "stamp"))  # صوت سقوط الدبوس والارتداد!
                cues.append((round(base + 0.22, 3), "pop"))  # صوت ظهور بطاقة المعلم!
        elif sc_type == "visual_timeline":
            cues.append((round(st + 0.55, 3), "arrow"))
            for i in range(len(sc.get("nodes") or [])):
                cues.append((round(st + 0.90 + i * 0.45, 3), "pop"))
            for i in range(len(sc.get("cards") or [])):
                cues.append((round(st + 1.80 + i * 0.55, 3), "stamp"))
        elif sc_type == "decision_tree":
            cues.extend([
                (round(st + 0.55, 3), "arrow"), (round(st + 1.10, 3), "stamp"),
                (round(st + 2.40, 3), "arrow"), (round(st + 2.95, 3), "stamp"),
            ])
        elif sc_type == "examples":
            for i in range(len(sc.get("cases") or [])):
                b = st + 0.35 + i * 0.78
                cues.extend([(round(b, 3), "pop"), (round(b + 0.20, 3), "arrow"), (round(b + 0.38, 3), "stamp")])
        elif sc_type == "steps":
            cues.append((round(st + 0.35, 3), "arrow"))
            for i in range(len(sc.get("steps") or [])):
                cues.append((round(st + 0.50 + i * 0.52, 3), "pop"))
        elif sc_type == "pillars":
            for i in range(len(sc.get("items") or [])):
                cues.append((round(st + 0.45 + i * 0.48, 3), "pop"))
        else:
            cues.extend([(round(st + 0.30, 3), "sparkle"), (round(st + 0.75, 3), "stamp"), (round(st + 1.15, 3), "stamp")])
    cues.sort(key=lambda x: x[0])
    return cues


def _render_scene_html_and_gsap(
    idx: int,
    sc: Dict[str, Any],
    total_scenes: int,
    is_vertical: bool,
    assets_map: Optional[Dict[str, str]] = None,
    motion_style: str = "flat_kinetic_mix",
) -> Tuple[str, str]:
    """توليد HTML وخط GSAP حتمي كامل لكل فصل داخل تركيبة HyperFrames مع الأيقونات والخرائط والصور وحركة النمط المختار."""
    assets_map = assets_map or {}
    anim = msa.get_style_gsap_profile(motion_style)
    cid = f"ch{idx + 1}"
    st = float(sc.get("start_sec") or 0.0)
    dur = float(sc.get("duration") or 5.0)
    sc_type = sc.get("type") or "pillars"
    is_last = (idx == total_scenes - 1)
    exit_t = round(st + max(0.8, dur - 0.38), 3)

    js: List[str] = []
    if idx > 0:
        js.append(f'pulseTransition({st:.2f}, {"true" if idx == 1 else "false"});')
        js.append(f'switchHud({idx}, {idx + 1}, {st:.2f});')
        js.append(f'tl.fromTo("#{cid}", {{ opacity: 0, scale: 0.94 }}, {{ opacity: 1, scale: 1, duration: 0.46, ease: "power3.out" }}, {st:.2f});')
    else:
        js.append(f'tl.set("#{cid}", {{ opacity: 1 }}, 0);')

    html = ""
    if sc_type == "title":
        pill_a = sc.get("pill_a") or ""
        pill_b = sc.get("pill_b") or ""
        html = f"""
  <section class="clip clip-title" id="{cid}" data-start="{st}" data-duration="{dur}">
    <div class="c1-wrap" style="position:relative;z-index:2;">
      <div class="seal-wrap" id="{cid}_seal">
        <svg class="seal-svg" viewBox="0 0 220 220">
          <circle id="{cid}_so" cx="110" cy="110" r="100" fill="none" stroke="var(--gold)" stroke-width="3.5" stroke-dasharray="14 10" opacity="0.85"/>
          <circle id="{cid}_si" cx="110" cy="110" r="78" fill="none" stroke="var(--emerald)" stroke-width="3" stroke-dasharray="28 12" opacity="0.8"/>
        </svg>
        <div class="seal-core">{pick_studio_icon(sc.get("heading", ""), "compass" if "رحل" in str(sc.get("heading", "")) else "star")}</div>
      </div>
      <div class="c1-kicker" id="{cid}_k">{_esc(sc.get("badge") or "برنامج تعليمي مرئي")}</div>
      <div class="mask-line"><h1 class="c1-title" id="{cid}_t">{_esc(sc.get("heading"))}</h1></div>
      <svg width="380" height="18" viewBox="0 0 380 18" style="overflow:visible;">
        <path id="{cid}_rib" d="M16 9 Q190 20 364 9" fill="none" stroke="var(--gold)" stroke-width="5" stroke-linecap="round" stroke-dasharray="380" stroke-dashoffset="380"/>
      </svg>
      {f'<p class="c1-sub" id="{cid}_sub">{_esc(sc.get("subtitle"))}</p>' if sc.get("subtitle") else ''}
      <div class="c1-pills" id="{cid}_pills">
        {f'<div class="c1-pill">{_esc(pill_a)}</div>' if pill_a else f'<div class="c1-pill">✦ {_esc(sc.get("tag") or "عرض علمي موثّق")}</div>'}
        {f'<div class="c1-pill sky">{_esc(pill_b)}</div>' if pill_b else ''}
      </div>
    </div>
  </section>"""
        js.extend([
            f'tl.from("#{cid}_seal", {{ scale: 0.3, opacity: 0, duration: 0.72, ease: "back.out(1.8)" }}, {st + 0.08:.2f});',
            f'tl.to("#{cid}_so", {{ rotation: 160, svgOrigin: "110 110", duration: {dur:.2f}, ease: "none" }}, {st:.2f});',
            f'tl.to("#{cid}_si", {{ rotation: -210, svgOrigin: "110 110", duration: {dur:.2f}, ease: "none" }}, {st:.2f});',
            f'tl.from("#{cid}_k", {{ y: 24, opacity: 0, duration: 0.45, ease: "power3.out" }}, {st + 0.40:.2f});',
            f'tl.from("#{cid}_t", {{ y: 90, opacity: 0, duration: 0.68, ease: "expo.out" }}, {st + 0.66:.2f});',
            f'tl.to("#{cid}_rib", {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 0.65, ease: "power2.out" }}, {st + 1.05:.2f});',
            f'if (document.getElementById("{cid}_sub")) tl.from("#{cid}_sub", {{ y: 24, opacity: 0, duration: 0.5, ease: "power3.out" }}, {st + 1.32:.2f});',
            f'tl.from("#{cid}_pills .c1-pill", {{ scale: 0.75, opacity: 0, y: 18, duration: 0.48, stagger: 0.22, ease: "back.out(1.7)" }}, {st + 1.72:.2f});',
        ])

    elif sc_type == "journey_map":
        stops = sc.get("stops") or []
        n = max(1, len(stops))
        lons = [float(s.get("lon", 45.0)) for s in stops]
        lats = [float(s.get("lat", 30.0)) for s in stops]
        mw, mh = 1760.0, 560.0
        lon_min, lon_max, lat_min, lat_max = compute_geo_viewport(lons, lats, mw, mh)

        pts = [project_geo_to_svg(float(s.get("lon", 45.0)), float(s.get("lat", 30.0)), lon_min, lon_max, lat_min, lat_max, mw, mh) for s in stops]
        world_map_layers = build_real_world_map_svg_layers(lon_min, lon_max, lat_min, lat_max, mw, mh)

        # مسارات الرحلة المنحنية بين المدن + الدبابيس الساقطة + حلقات الصدمة + منع تداخل أسماء المدن المتقاربة
        route_paths_svg: List[str] = []
        pins_svg: List[str] = []
        cards_html: List[str] = []
        placed_labels: List[Tuple[float, float]] = []
        step_t = min(1.38, max(0.85, (dur - 1.65) / n))

        for si, stp in enumerate(stops):
            px, py = pts[si]
            t_drop = st + 0.65 + si * step_t
            # اختيار موضع ذكي لبطاقة اسم المدينة (تحت الدبوس افتراضيًا، أو فوقه/أبعد إذا اقتربت من مدينة سابقة)
            lbl_dy = 26.0
            for lx, ly in placed_labels:
                if abs(px - lx) < 152.0 and abs((py + lbl_dy) - ly) < 38.0:
                    lbl_dy = -84.0 if (py - 84.0) > 26.0 else 58.0
            placed_labels.append((px, py + lbl_dy))

            if si > 0:
                px0, py0 = pts[si - 1]
                mx, my = (px0 + px) / 2.0, min(py0, py) - 44.0
                seg_d = f"M{px0} {py0} Q{mx:.1f} {my:.1f} {px} {py}"
                route_paths_svg.append(
                    f'<path id="{cid}_rt{si}" d="{seg_d}" fill="none" stroke="var(--gold)" stroke-width="5.2" stroke-linecap="round" stroke-dasharray="12 8" stroke-dashoffset="950"/>'
                    f'<path id="{cid}_rtg{si}" d="{seg_d}" fill="none" stroke="rgba(240,201,105,0.28)" stroke-width="14" stroke-linecap="round" stroke-dasharray="950" stroke-dashoffset="950"/>'
                )
                js.append(f'tl.to(["#{cid}_rt{si}", "#{cid}_rtg{si}"], {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 0.55, ease: "power2.inOut" }}, {t_drop - 0.42:.2f});')

            # دبوس خريطة ثلاثي الأبعاد يسقط بفيزياء ارتدادية + موجتا صدمة على الأرض!
            pin_col = "#fb7185" if si == 0 else ("#f0c969" if si == n - 1 else "#10b981")
            pins_svg.append(f"""
        <g transform="translate({px},{py})">
          <circle id="{cid}_rip1_{si}" cx="0" cy="0" r="18" fill="none" stroke="{pin_col}" stroke-width="4" opacity="0"/>
          <circle id="{cid}_rip2_{si}" cx="0" cy="0" r="18" fill="none" stroke="var(--gold)" stroke-width="2.5" opacity="0"/>
          <ellipse id="{cid}_sh_{si}" cx="0" cy="4" rx="18" ry="7" fill="rgba(0,0,0,0.55)" opacity="0"/>
          <g id="{cid}_pin_{si}" opacity="0">
            <path d="M0 0 C0 0 -20 -22 -20 -38 C-20 -50 -11 -58 0 -58 C11 -58 20 -50 20 -38 C20 -22 0 0 0 0 Z" fill="{pin_col}" stroke="#f8faf8" stroke-width="3"/>
            <circle cx="0" cy="-38" r="9.5" fill="#031512" stroke="#f0c969" stroke-width="2.5"/>
            <text y="-33" text-anchor="middle" fill="#f8faf8" font-size="14" font-weight="900">{si + 1}</text>
          </g>
          <g id="{cid}_lbl_{si}" opacity="0" transform="translate(0, {lbl_dy:.1f})">
            <rect x="-74" y="-16" width="148" height="32" rx="16" fill="rgba(3,21,18,0.92)" stroke="{pin_col}" stroke-width="2"/>
            <text y="6" text-anchor="middle" fill="#f8faf8" font-size="18" font-weight="900">{_esc(stp.get("city"))}</text>
          </g>
        </g>""")

            # فيزياء سقوط الدبوس + ارتداد bounce.out + موجتا الصدمة
            js.extend([
                f'tl.fromTo("#{cid}_pin_{si}", {{ y: -150, scale: 1.35, opacity: 0 }}, {{ y: 0, scale: 1, opacity: 1, duration: 0.62, ease: "bounce.out" }}, {t_drop:.2f});',
                f'tl.to("#{cid}_sh_{si}", {{ opacity: 0.85, duration: 0.25 }}, {t_drop + 0.16:.2f});',
                f'tl.fromTo("#{cid}_rip1_{si}", {{ scale: 0.3, opacity: 0.95, svgOrigin: "0 0" }}, {{ scale: 3.1, opacity: 0, duration: 0.75, ease: "power2.out" }}, {t_drop + 0.18:.2f});',
                f'tl.fromTo("#{cid}_rip2_{si}", {{ scale: 0.3, opacity: 0.85, svgOrigin: "0 0" }}, {{ scale: 4.0, opacity: 0, duration: 0.90, ease: "power2.out" }}, {t_drop + 0.30:.2f});',
                f'tl.fromTo("#{cid}_lbl_{si}", {{ y: {lbl_dy + 12.0:.1f}, opacity: 0 }}, {{ y: {lbl_dy:.1f}, opacity: 1, duration: 0.35, ease: "back.out(1.6)" }}, {t_drop + 0.22:.2f});',
            ])

            # بطاقة معلم المدينة (بصورة OpenRouter AI إن وُجدت أو أيقونة معمارية متجهة احترافية)
            img_file = assets_map.get(f"map_{idx}_stop_{si}") or ""
            if img_file:
                thumb = f'<img class="lm-photo" src="./{_esc(img_file)}" alt="" />'
            else:
                thumb = f'<div class="lm-ico">{pick_studio_icon(stp.get("city", "") + " " + stp.get("role", ""), stp.get("icon", ""))}</div>'
            cards_html.append(f"""
        <div class="lm-card" id="{cid}_lm_{si}">
          {thumb}
          <div class="lm-body">
            <div class="lm-top"><strong>{_esc(stp.get("city"))}</strong>{f'<span class="lm-yr">{_esc(stp.get("year"))}</span>' if stp.get("year") else ''}</div>
            <div class="lm-role">{_esc(stp.get("role"))}</div>
          </div>
        </div>""")
            js.append(f'tl.from("#{cid}_lm_{si}", {{ y: -44, scale: 0.82, opacity: 0, duration: 0.48, ease: "back.out(1.7)" }}, {t_drop + 0.20:.2f});')

        stats_html = "".join(f'<span class="map-stat">{_esc(s)}</span>' for s in (sc.get("stats") or []))
        html = f"""
  <section class="clip clip-map" id="{cid}" data-start="{st}" data-duration="{dur}">
    <div class="sec-hd sec-hd-top" id="{cid}_hd">
      <h2>{_esc(sc.get("heading"))}</h2>
      {f'<p>{_esc(sc.get("subtitle"))}</p>' if sc.get("subtitle") else ''}
    </div>
    <div class="map-stage" id="{cid}_map">
      <svg class="map-svg" viewBox="0 0 {int(mw)} {int(mh)}">
        <defs>
          <radialGradient id="{cid}_ocean" cx="50%" cy="48%" r="68%">
            <stop offset="0%" stop-color="#0a2e38"/>
            <stop offset="100%" stop-color="#031217"/>
          </radialGradient>
          <clipPath id="{cid}_mclip"><rect width="{int(mw)}" height="{int(mh)}" rx="24"/></clipPath>
        </defs>
        <g clip-path="url(#{cid}_mclip)">
          <rect width="{int(mw)}" height="{int(mh)}" fill="url(#{cid}_ocean)"/>
          {world_map_layers}
        </g>
        <rect width="{int(mw)}" height="{int(mh)}" rx="24" fill="none" stroke="var(--gold-dim)" stroke-width="2.5"/>
        <!-- بوصلة خرائطية دوّارة في الزاوية -->
        <g transform="translate({int(mw) - 78}, 74)">
          <circle r="42" fill="rgba(3,18,22,0.84)" stroke="var(--gold)" stroke-width="2" stroke-dasharray="6 5"/>
          <g id="{cid}_comp">
            <polygon points="0,-30 7,0 0,-6 -7,0" fill="#fb7185"/>
            <polygon points="0,30 -7,0 0,6 7,0" fill="#f0c969"/>
            <polygon points="30,0 0,7 6,0 0,-7" fill="#10b981"/>
            <polygon points="-30,0 0,-7 -6,0 0,7" fill="#38bdf8"/>
          </g>
          <circle r="4.5" fill="#f8faf8"/>
        </g>
        {"".join(route_paths_svg)}
        {"".join(pins_svg)}
      </svg>
    </div>
    <div class="lm-strip" style="grid-template-columns:repeat({min(6, max(2, n))}, 1fr);">{"".join(cards_html)}</div>
    {f'<div class="map-stats-bar" id="{cid}_sts">{stats_html}</div>' if stats_html else ''}
  </section>"""
        js.insert(1, f'tl.from("#{cid}_hd", {{ y: -20, opacity: 0, duration: 0.4 }}, {st + 0.10:.2f});')
        js.insert(2, f'tl.fromTo("#{cid}_map", {{ scale: 1.04, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.6, ease: "power2.out" }}, {st + 0.16:.2f});')
        js.append(f'tl.to("#{cid}_comp", {{ rotation: 360, svgOrigin: "0 0", duration: {dur:.2f}, ease: "none" }}, {st:.2f});')
        if stats_html:
            js.append(f'tl.from("#{cid}_sts .map-stat", {{ y: 18, opacity: 0, duration: 0.35, stagger: 0.12 }}, {st + dur - 1.9:.2f});')

    elif sc_type == "visual_timeline":
        nodes = sc.get("nodes") or []
        cards = sc.get("cards") or []
        n = max(1, len(nodes))
        svg_nodes = []
        x_start, x_end = (1420, 140) if not is_vertical else (820, 140)
        xs = [x_start - (i * (x_start - x_end) / max(1, n - 1)) for i in range(n)]
        rail_len = abs(x_start - x_end)
        for ni, nd in enumerate(nodes):
            cx = round(xs[ni], 1)
            kind = nd.get("kind") or "normal"
            col = "#fb7185" if kind == "danger" else ("#f0c969" if kind == "gold" else "#10b981")
            fill_c = "rgba(251,113,133,0.24)" if kind == "danger" else ("rgba(240,201,105,0.20)" if kind == "gold" else "#082923")
            dash = ' stroke-dasharray="8 6"' if kind == "warn" else ""
            svg_nodes.append(f"""
        <g id="{cid}_nd{ni}" transform="translate({cx},148)" opacity="0">
          <circle r="36" fill="{fill_c}" stroke="{col}" stroke-width="4.5"{dash}/>
          <text y="11" text-anchor="middle" fill="#f8faf8" font-size="27" font-weight="900">{_esc(nd.get("label"))}</text>
          <text y="72" text-anchor="middle" fill="#b5d1c8" font-size="22" font-weight="800">{_esc(nd.get("caption"))}</text>
        </g>""")
            if nd.get("alert"):
                bx = max(12, min(1290, cx - 132))
                svg_nodes.append(f"""
        <g id="{cid}_al{ni}" opacity="0">
          <rect x="{bx:.1f}" y="18" width="264" height="54" rx="27" fill="rgba(4,24,20,0.92)" stroke="{col}" stroke-width="3"/>
          <text x="{bx + 132:.1f}" y="53" text-anchor="middle" fill="{col}" font-size="22" font-weight="900">{_esc(nd.get("alert"))}</text>
          <line x1="{cx}" y1="72" x2="{cx}" y2="108" stroke="{col}" stroke-width="3.5" stroke-dasharray="6 5"/>
        </g>""")

        cards_html = "".join(f"""
      <div class="cause-card c-{_esc(cd.get("tone") or "gold")}" id="{cid}_cd{ci}">
        <div class="cause-badge">{_esc(cd.get("badge") or (ci + 1))}</div>
        <div><h3>{_esc(cd.get("title"))}</h3><p>{_esc(cd.get("desc"))}</p></div>
      </div>""" for ci, cd in enumerate(cards))

        html = f"""
  <section class="clip" id="{cid}" data-start="{st}" data-duration="{dur}">
    <div class="sec-hd" id="{cid}_hd">
      <h2>{_esc(sc.get("heading"))}</h2>
      {f'<p>{_esc(sc.get("subtitle"))}</p>' if sc.get("subtitle") else ''}
    </div>
    <div class="prayer-stage" id="{cid}_stg">
      <svg class="prayer-track-svg" viewBox="0 0 1560 250">
        <line x1="{x_start}" y1="148" x2="{x_end}" y2="148" stroke="rgba(240,201,105,0.22)" stroke-width="10" stroke-linecap="round"/>
        <path id="{cid}_rail" d="M{x_start} 148 L{x_end} 148" fill="none" stroke="var(--emerald)" stroke-width="8" stroke-linecap="round" stroke-dasharray="{rail_len:.0f}" stroke-dashoffset="{rail_len:.0f}"/>
        {"".join(svg_nodes)}
      </svg>
    </div>
    {f'<div class="causes-cards">{cards_html}</div>' if cards_html else ''}
  </section>"""
        js.extend([
            f'tl.from("#{cid}_hd", {{ y: -22, opacity: 0, duration: 0.42 }}, {st + 0.12:.2f});',
            f'tl.from("#{cid}_stg", {{ y: 26, opacity: 0, duration: 0.48, ease: "power3.out" }}, {st + 0.28:.2f});',
            f'tl.to("#{cid}_rail", {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 1.45, ease: "power2.inOut" }}, {st + 0.55:.2f});',
        ])
        for ni, nd in enumerate(nodes):
            t_n = st + 0.65 + ni * 0.36
            js.append(f'tl.to("#{cid}_nd{ni}", {{ opacity: 1, duration: 0.35, ease: "back.out(1.8)" }}, {t_n:.2f});')
            if nd.get("alert"):
                js.append(f'tl.to("#{cid}_al{ni}", {{ opacity: 1, duration: 0.40, ease: "back.out(1.6)" }}, {t_n + 0.22:.2f});')
        for ci in range(len(cards)):
            js.append(f'tl.from("#{cid}_cd{ci}", {{ y: 34, opacity: 0, scale: 0.92, duration: 0.46, ease: "back.out(1.5)" }}, {st + 1.65 + ci * 0.52:.2f});')

    elif sc_type == "decision_tree":
        ba = sc.get("branch_a") or {}
        bb = sc.get("branch_b") or {}
        pts_a = "".join(f'<div class="dt-item" id="{cid}_pa{i}"><span class="dt-check">✓</span><span>{_esc(p)}</span></div>' for i, p in enumerate(ba.get("points") or []))
        pts_b = "".join(f'<div class="dt-item" id="{cid}_pb{i}"><span class="dt-check">✓</span><span>{_esc(p)}</span></div>' for i, p in enumerate(bb.get("points") or []))
        pill_a = _esc(ba.get("badge") or ba.get("label") or "المسار الأول")
        pill_b = _esc(bb.get("badge") or bb.get("label") or "المسار الثاني")
        html = f"""
  <section class="clip" id="{cid}" data-start="{st}" data-duration="{dur}">
    <div class="sec-hd" id="{cid}_hd" style="margin-bottom:14px;"><h2>{_esc(sc.get("heading"))}</h2></div>
    <div class="balance-wrap">
      <svg class="balance-svg" viewBox="0 0 1700 220">
        <g transform="translate(850, 40)">
          <line x1="0" y1="0" x2="0" y2="54" stroke="var(--gold)" stroke-width="5" stroke-linecap="round"/>
          <circle cx="0" cy="0" r="11" fill="var(--gold)"/>
          <g id="{cid}_beam">
            <line x1="-150" y1="12" x2="150" y2="12" stroke="var(--gold)" stroke-width="6" stroke-linecap="round"/>
            <circle cx="150" cy="12" r="13" fill="var(--emerald)"/>
            <circle cx="-150" cy="12" r="13" fill="var(--sky)"/>
          </g>
        </g>
        <path id="{cid}_pA" d="M850 94 C850 168, 1275 116, 1275 202" fill="none" stroke="var(--emerald)" stroke-width="7" stroke-linecap="round" stroke-dasharray="560" stroke-dashoffset="560"/>
        <polygon id="{cid}_aA" points="1275,218 1258,192 1292,192" fill="var(--emerald)" opacity="0"/>
        <path id="{cid}_pB" d="M850 94 C850 168, 425 116, 425 202" fill="none" stroke="var(--sky)" stroke-width="7" stroke-linecap="round" stroke-dasharray="560" stroke-dashoffset="560"/>
        <polygon id="{cid}_aB" points="425,218 408,192 442,192" fill="var(--sky)" opacity="0"/>
        <g id="{cid}_plA" opacity="0">
          <rect x="1025" y="112" width="260" height="50" rx="25" fill="var(--card-dark)" stroke="var(--emerald)" stroke-width="3"/>
          <text x="1155" y="145" text-anchor="middle" fill="#34d399" font-size="24" font-weight="900">✦ {pill_a} ✦</text>
        </g>
        <g id="{cid}_plB" opacity="0">
          <rect x="415" y="112" width="260" height="50" rx="25" fill="var(--card-dark)" stroke="var(--sky)" stroke-width="3"/>
          <text x="545" y="145" text-anchor="middle" fill="#7dd3fc" font-size="24" font-weight="900">✦ {pill_b} ✦</text>
        </g>
      </svg>
      <div class="dt-grid">
        <div class="dt-panel p-before" id="{cid}_brA">
          <div class="dt-head"><div class="dt-title">✦ {_esc(ba.get("label"))}</div><span class="dt-tag">{len(ba.get("points") or [])} نقاط</span></div>
          {pts_a}
        </div>
        <div class="dt-panel p-after" id="{cid}_brB">
          <div class="dt-head"><div class="dt-title">✦ {_esc(bb.get("label"))}</div><span class="dt-tag">{len(bb.get("points") or [])} نقاط</span></div>
          {pts_b}
        </div>
      </div>
    </div>
  </section>"""
        js.extend([
            f'tl.from("#{cid}_hd", {{ y: -22, opacity: 0, duration: 0.42 }}, {st + 0.12:.2f});',
            f'tl.to("#{cid}_beam", {{ rotation: 8, svgOrigin: "0 12", duration: 0.65, ease: "power2.inOut" }}, {st + 0.45:.2f});',
            f'tl.to("#{cid}_pA", {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 0.72, ease: "power2.out" }}, {st + 0.55:.2f});',
            f'tl.to("#{cid}_aA", {{ opacity: 1, duration: 0.22 }}, {st + 1.15:.2f});',
            f'tl.to("#{cid}_plA", {{ opacity: 1, duration: 0.38, ease: "back.out(1.7)" }}, {st + 1.00:.2f});',
            f'tl.from("#{cid}_brA", {{ y: 36, scale: 0.93, opacity: 0, duration: 0.52, ease: "back.out(1.5)" }}, {st + 1.20:.2f});',
            f'tl.from("#{cid}_brA .dt-item", {{ x: 34, opacity: 0, duration: 0.40, stagger: 0.26, ease: "power3.out" }}, {st + 1.48:.2f});',
            f'tl.to("#{cid}_beam", {{ rotation: -8, svgOrigin: "0 12", duration: 0.70, ease: "power2.inOut" }}, {st + 2.35:.2f});',
            f'tl.to("#{cid}_pB", {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 0.72, ease: "power2.out" }}, {st + 2.48:.2f});',
            f'tl.to("#{cid}_aB", {{ opacity: 1, duration: 0.22 }}, {st + 3.08:.2f});',
            f'tl.to("#{cid}_plB", {{ opacity: 1, duration: 0.38, ease: "back.out(1.7)" }}, {st + 2.95:.2f});',
            f'tl.from("#{cid}_brB", {{ y: 36, scale: 0.93, opacity: 0, duration: 0.52, ease: "back.out(1.5)" }}, {st + 3.15:.2f});',
            f'tl.from("#{cid}_brB .dt-item", {{ x: -34, opacity: 0, duration: 0.40, stagger: 0.26, ease: "power3.out" }}, {st + 3.42:.2f});',
            f'tl.to("#{cid}_beam", {{ rotation: 0, svgOrigin: "0 12", duration: 0.55, ease: "elastic.out(1, 0.5)" }}, {st + 4.55:.2f});',
        ])

    elif sc_type == "examples":
        rows_html = []
        for ci, c in enumerate(sc.get("cases") or []):
            tag = c.get("tag") or "neutral"
            col = "var(--emerald)" if tag == "a" else ("var(--sky)" if tag == "b" else "var(--gold)")
            st_cls = "st-a" if tag == "a" else ("st-b" if tag == "b" else "st-n")
            rows_html.append(f"""
      <div class="quiz-row" id="{cid}_r{ci}">
        <div class="quiz-bubble"><span class="quiz-num">{ci + 1}</span><div class="quiz-text">{_esc(c.get("case"))}</div></div>
        <svg class="quiz-arrow" viewBox="0 0 160 54">
          <path id="{cid}_ap{ci}" d="M152 27 L22 27" stroke="{col}" stroke-width="5.5" stroke-linecap="round" stroke-dasharray="140" stroke-dashoffset="140"/>
          <polygon id="{cid}_ah{ci}" points="6,27 30,14 30,40" fill="{col}" opacity="0"/>
        </svg>
        <div class="quiz-stamp {st_cls}" id="{cid}_st{ci}">{_esc(c.get("ruling"))}</div>
      </div>""")
            base = st + 0.35 + ci * 0.78
            js.extend([
                f'tl.from("#{cid}_r{ci} .quiz-bubble", {{ x: 56, opacity: 0, duration: 0.36, ease: "power3.out" }}, {base:.2f});',
                f'tl.to("#{cid}_ap{ci}", {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 0.32, ease: "power2.out" }}, {base + 0.18:.2f});',
                f'tl.to("#{cid}_ah{ci}", {{ opacity: 1, duration: 0.18 }}, {base + 0.38:.2f});',
                f'tl.from("#{cid}_st{ci}", {{ scale: 0.68, opacity: 0, duration: 0.40, ease: "back.out(2)" }}, {base + 0.36:.2f});',
            ])
        html = f"""
  <section class="clip" id="{cid}" data-start="{st}" data-duration="{dur}">
    <div class="sec-hd" id="{cid}_hd"><h2>{_esc(sc.get("heading"))}</h2></div>
    <div class="quiz-list">{"".join(rows_html)}</div>
  </section>"""
        js.insert(1, f'tl.from("#{cid}_hd", {{ y: -22, opacity: 0, duration: 0.4 }}, {st + 0.1:.2f});')

    elif sc_type in ("pillars", "steps"):
        items = sc.get("items") if sc_type == "pillars" else sc.get("steps")
        items = items or []
        cards_html = "".join(f"""
      <div class="pillar-st-card" id="{cid}_it{i}">
        <div class="pillar-st-ico" id="{cid}_ic{i}">{pick_studio_icon(str(it.get("title", "")) + " " + str(it.get("desc", "")), str(it.get("icon", "")))}</div>
        <h3>{_esc(it.get("title"))}</h3>
        <p>{_esc(it.get("desc"))}</p>
      </div>""" for i, it in enumerate(items))
        html = f"""
  <section class="clip" id="{cid}" data-start="{st}" data-duration="{dur}">
    <div class="sec-hd" id="{cid}_hd"><h2>{_esc(sc.get("heading"))}</h2></div>
    <svg class="studio-wave-svg" viewBox="0 0 1600 90">
      <path id="{cid}_wv" d="M1480 56 C1200 10, 1000 84, 800 44 C600 6, 400 84, 120 44" fill="none" stroke="var(--gold)" stroke-width="5.5" stroke-linecap="round" stroke-dasharray="1550" stroke-dashoffset="1550"/>
    </svg>
    <div class="pillar-st-grid" style="grid-template-columns:repeat({max(1, min(4, len(items)))}, 1fr);">{cards_html}</div>
  </section>"""
        js.extend([
            f'tl.from("#{cid}_hd", {{ y: -22, opacity: 0, duration: 0.42 }}, {st + 0.12:.2f});',
            f'tl.to("#{cid}_wv", {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 1.2, ease: "power2.out" }}, {st + 0.25:.2f});',
            f'tl.from("#{cid} .pillar-st-card", {{ y: 40, scale: 0.9, opacity: 0, duration: 0.48, stagger: 0.42, ease: "back.out(1.6)" }}, {st + 0.42:.2f});',
            f'tl.from("#{cid} .pillar-st-ico", {{ y: -65, scale: 1.25, rotation: -12, opacity: 0, duration: 0.62, stagger: 0.42, ease: "bounce.out" }}, {st + 0.56:.2f});',
        ])

    else:  # quote_outro
        srcs = "".join(f'<span class="src-chip">📚 {_esc(s)}</span>' for s in (sc.get("sources") or []))
        rule_a = sc.get("rule_a") or ""
        rule_b = sc.get("rule_b") or ""
        rules_block = ""
        if rule_a or rule_b:
            rules_block = f"""
      <div class="outro-rules">
        {f'<div class="rule-line r-a" id="{cid}_ra">{_esc(rule_a)}</div>' if rule_a else ''}
        {f'<div class="rule-line r-b" id="{cid}_rb">{_esc(rule_b)}</div>' if rule_b else ''}
      </div>"""
        elif sc.get("quote"):
            rules_block = f'<div class="outro-quote" id="{cid}_ra">{_esc(sc.get("quote"))}</div>'
        html = f"""
  <section class="clip" id="{cid}" data-start="{st}" data-duration="{dur}">
    <div class="outro-card" id="{cid}_box">
      <div class="outro-pill" id="{cid}_pl">✦ {_esc(sc.get("heading") or "الخلاصة الحافظة")} ✦</div>
      {rules_block}
      {f'<div class="outro-sum" id="{cid}_sm">{_esc(sc.get("rule_summary"))}</div>' if sc.get("rule_summary") else ''}
      {f'<div class="outro-srcs" id="{cid}_sr">{srcs}</div>' if srcs else ''}
    </div>
  </section>"""
        js.extend([
            f'tl.from("#{cid}_pl", {{ y: -22, opacity: 0, duration: 0.42 }}, {st + 0.20:.2f});',
            f'if (document.getElementById("{cid}_ra")) tl.from("#{cid}_ra", {{ x: 60, opacity: 0, duration: 0.5, ease: "back.out(1.4)" }}, {st + 0.45:.2f});',
            f'if (document.getElementById("{cid}_rb")) tl.from("#{cid}_rb", {{ x: -60, opacity: 0, duration: 0.5, ease: "back.out(1.4)" }}, {st + 0.80:.2f});',
            f'if (document.getElementById("{cid}_sm")) tl.from("#{cid}_sm", {{ y: 20, opacity: 0, duration: 0.45 }}, {st + 1.05:.2f});',
            f'tl.from("#{cid}_sr .src-chip", {{ scale: 0.75, opacity: 0, duration: 0.38, stagger: 0.16, ease: "back.out(1.7)" }}, {st + 1.25:.2f});',
        ])

    # إدراج الصورة المقصوصة الشفافة (Cutout PNG) أو الصورة الواقعية/3D بوضوح داخل التدفق البصري للمشهد
    cutout_fn = assets_map.get(f"scene_cutout_{idx}") or ""
    art_fn = assets_map.get(f"scene_art_{idx}") or ""
    if cutout_fn:
        img_cls = "scene-cutout-hero" if sc_type == "title" else "scene-cutout-badge"
        cut_block = f'\n    <div class="scene-hero-media" id="{cid}_cut"><img class="{img_cls}" src="./{_esc(cutout_fn)}" alt="" /></div>'
        if sc_type == "title" and '<div class="c1-pills"' in html:
            html = html.replace('<div class="c1-pills"', cut_block + '\n      <div class="c1-pills"', 1)
        elif '</div>' in html and f'id="{cid}_hd"' in html:
            marker = f'id="{cid}_hd">'
            pos_hd = html.find(marker)
            pos_end = html.find('</div>', pos_hd)
            if pos_end > 0:
                html = html[:pos_end + 6] + cut_block + html[pos_end + 6:]
        elif "</section>" in html:
            html = html.replace("</section>", cut_block + "\n  </section>", 1)
        js.append(f'tl.from("#{cid}_cut", {{ scale: 0.45, y: 45, rotation: {(-9 if idx % 2 == 0 else 9)}, opacity: 0, duration: 0.68, ease: "back.out(1.9)" }}, {st + 0.30:.2f});')
        js.append(f'tl.to("#{cid}_cut", {{ y: -10, rotation: {(2.2 if idx % 2 == 0 else -2.2)}, duration: {max(1.2, dur - 0.9):.2f}, ease: "sine.inOut" }}, {st + 0.85:.2f});')
    elif art_fn:
        art_block = f'\n    <div class="scene-hero-media" id="{cid}_art"><div class="scene-realistic-banner"><img src="./{_esc(art_fn)}" alt="" /></div></div>'
        if '</div>' in html and f'id="{cid}_hd"' in html:
            marker = f'id="{cid}_hd">'
            pos_hd = html.find(marker)
            pos_end = html.find('</div>', pos_hd)
            if pos_end > 0:
                html = html[:pos_end + 6] + art_block + html[pos_end + 6:]
        elif "</section>" in html:
            html = html.replace("</section>", art_block + "\n  </section>", 1)
        js.append(f'tl.from("#{cid}_art", {{ scale: 0.84, y: 32, opacity: 0, duration: 0.62, ease: "power3.out" }}, {st + 0.28:.2f});')

    # تطبيق ملف حركة GSAP الخاص بنمط الموشن المختار على البطاقات والعنوان
    if motion_style and motion_style != "flat_kinetic_mix":
        js.append(f'if (document.querySelector("#{cid} .sec-hd h2, #{cid} .c1-title")) tl.from("#{cid} .sec-hd h2, #{cid} .c1-title", {anim["title_from"]}, {st + 0.10:.2f});')
        js.append(f'if (document.querySelector("#{cid} .pillar-st-card, #{cid} .cause-card, #{cid} .dt-panel, #{cid} .outro-card")) tl.from("#{cid} .pillar-st-card, #{cid} .cause-card, #{cid} .dt-panel, #{cid} .outro-card", {anim["card_from"]}, {st + 0.26:.2f});')

    if not is_last:
        js.append(f'tl.to("#{cid}", {anim["exit_to"]}, {exit_t:.2f});')

    return html, "\n".join(js)


def build_hyperframes_project(
    script: Dict[str, Any],
    project_dir: Path,
    aspect: str = "16:9",
    theme: str = "emerald_gold",
    narration_audio_path: str = "",
    with_sfx: bool = True,
    assets_map: Optional[Dict[str, str]] = None,
    motion_style: str = "flat_kinetic_mix",
    asset_mode: str = "auto",
    user_sfx_dir: Optional[Path] = None,
    custom_sfx_folder: str = "",
) -> Dict[str, Any]:
    """إنشاء مجلد مشروع HyperFrames كامل (index.html + preview.html + gsap.min.js + sfx.wav من مجلد الأصوات + صور AI/Cutout + audio)."""
    assets_map = assets_map or {}
    project_dir.mkdir(parents=True, exist_ok=True)
    th = mge.THEMES.get(theme) or mge.THEMES["emerald_gold"]
    is_vertical = str(aspect or "16:9").strip() == "9:16"
    w, h = (1080, 1920) if is_vertical else (1920, 1080)
    scenes = script.get("scenes") or []
    total_dur = max(3.0, float(script.get("total_duration") or 20.0))
    resolved_style = msa.resolve_motion_style(motion_style)["id"]
    resolved_asset_mode = msa.resolve_asset_mode(asset_mode, resolved_style)

    # 1) نسخ gsap.min.js المحلي
    gsap_src = find_gsap_js()
    if gsap_src:
        shutil.copy2(gsap_src, project_dir / "gsap.min.js")

    # 2) مزج مسار المؤثرات الصوتية مباشرةً من مجلد الأصوات المخصّص للحركة (مع بديل تلقائي)
    sfx_cues = _compute_studio_sfx_cues(script)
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

    # 3) نسخ مسار التعليق الصوتي العربي (إن وُجد)
    has_narration = False
    narr_filename = ""
    if narration_audio_path and os.path.exists(narration_audio_path):
        ext = Path(narration_audio_path).suffix or ".mp3"
        narr_filename = f"narration{ext}"
        shutil.copy2(narration_audio_path, project_dir / narr_filename)
        has_narration = True

    # 4) بناء المشاهد وخط GSAP الموحّد
    sections_html: List[str] = []
    scenes_js: List[str] = []
    hud_chapters: List[str] = []
    sub_pills: List[str] = []
    for idx, sc in enumerate(scenes):
        sh, sj = _render_scene_html_and_gsap(idx, sc, len(scenes), is_vertical, assets_map, motion_style=resolved_style)
        sections_html.append(sh)
        scenes_js.append(sj)
        op = "" if idx == 0 else "opacity:0;"
        short_hd = (sc.get("heading") or f"مشهد {idx + 1}")
        if len(short_hd) > 26:
            short_hd = short_hd[:26].rsplit(" ", 1)[0] + "…"
        hud_chapters.append(f'<div class="hud-chapter" id="hc{idx + 1}" style="position:absolute;left:0;top:0;white-space:nowrap;{op}">{idx + 1} / {len(scenes)} · {_esc(short_hd)}</div>')
        narr_txt = (sc.get("narration") or sc.get("heading") or "").strip()
        if len(narr_txt) > 185:
            narr_txt = narr_txt[:185].rsplit(" ", 1)[0].rstrip("،.؛:") + "…"
        sub_pills.append(f'<div class="sub-pill" id="sub{idx + 1}" style="position:absolute;left:50%;bottom:0;transform:translateX(-50%);{op}">{_esc(narr_txt)}</div>')

    # طبقة صورة الخلفية السينمائية الدائمة (ترافق الموشن من البداية إلى النهاية بحركة Ken Burns متصلة!)
    global_bg_file = assets_map.get("hero_bg") or ""
    global_bg_html = ""
    global_bg_js = ""
    if global_bg_file:
        global_bg_html = f"""
  <div class="global-ai-bg-wrap" id="globalBgWrap">
    <img id="globalAiBg" class="global-ai-bg" src="./{_esc(global_bg_file)}" alt="" />
    <div class="global-ai-vignette" id="globalBgVig"></div>
  </div>"""
        first_dur = float(scenes[0].get("duration") or 5.0) if scenes else 5.0
        last_start = float(scenes[-1].get("start_sec") or max(0.0, total_dur - 4.8)) if len(scenes) > 1 else total_dur
        global_bg_js = "\n".join([
            f'tl.fromTo("#globalAiBg", {{ scale: 1.04, x: 0, y: 0, opacity: 0.08 }}, {{ opacity: 0.44, duration: 0.9, ease: "power2.out" }}, 0);',
            f'tl.to("#globalAiBg", {{ scale: 1.18, x: -34, y: -18, rotation: 0.6, duration: {total_dur:.2f}, ease: "sine.inOut" }}, 0);',
            f'tl.to("#globalAiBg", {{ opacity: 0.25, duration: 0.75, ease: "power2.inOut" }}, {max(0.5, first_dur - 0.35):.2f});',
            f'tl.to("#globalAiBg", {{ opacity: 0.34, duration: 0.75, ease: "power2.inOut" }}, {max(0.8, last_start):.2f});',
        ])

    audio_tags = []
    if has_narration:
        audio_tags.append(f'<audio id="narrationTrack" src="./{narr_filename}" data-start="0" data-duration="{total_dur:.2f}" data-volume="1.0"></audio>')
    if has_sfx:
        sfx_vol = "0.26" if has_narration else "0.86"
        audio_tags.append(f'<audio id="sfxTrack" src="./sfx.wav" data-start="0" data-duration="{total_dur:.2f}" data-volume="{sfx_vol}"></audio>')

    title_esc = _esc(script.get("title") or "موشن جرافيك استوديوي")
    disc_esc = _esc(script.get("discipline") or "المغني الإنفوجرافي")
    gsap_tag = '<script src="./gsap.min.js"></script>' if gsap_src else '<script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>'

    style_extra_css = msa.build_motion_style_css(resolved_style)
    shared_css = f"""
  :root {{
    --bg-deep: {th['bg1']};
    --bg-mid: {th['bg2']};
    --card: {th['surface']};
    --card-dark: {th['surface2']};
    --gold: {th['accent']};
    --gold-dim: {th['border']};
    --emerald: {th['branch_a']};
    --emerald-soft: {th['branch_a_bg']};
    --sky: {th['branch_b']};
    --sky-soft: {th['branch_b_bg']};
    --coral: #fb7185;
    --coral-soft: rgba(251, 113, 133, 0.18);
    --text: {th['text']};
    --muted: {th['muted']};
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {w}px; height: {h}px; overflow: hidden;
    background: var(--bg-deep);
    font-family: "Cairo", sans-serif;
    color: var(--text);
  }}
  #root {{
    position: relative; width: {w}px; height: {h}px; overflow: hidden;
    background: radial-gradient(120% 105% at 80% 14%, var(--bg-mid) 0%, var(--bg-deep) 74%);
  }}
  .global-ai-bg-wrap {{ position: absolute; inset: 0; overflow: hidden; pointer-events: none; z-index: 1; }}
  .global-ai-bg {{ position: absolute; inset: -4%; width: 108%; height: 108%; object-fit: cover; opacity: 0; filter: saturate(1.10) contrast(1.04); transform-origin: center center; }}
  .global-ai-vignette {{ position: absolute; inset: 0; background: radial-gradient(95% 88% at 50% 48%, rgba(3, 18, 15, 0.28) 0%, rgba(2, 12, 10, 0.72) 100%); }}
  .bg-layer {{ position: absolute; inset: 0; pointer-events: none; z-index: 2; }}
  .bg-grid {{
    opacity: 0.22;
    background-image: linear-gradient(var(--gold-dim) 1px, transparent 1px), linear-gradient(90deg, var(--gold-dim) 1px, transparent 1px);
    background-size: 80px 80px;
  }}
  .orb {{ position: absolute; border-radius: 50%; filter: blur(130px); opacity: 0.26; pointer-events: none; z-index: 2; }}
  .orb-gold {{ width: 700px; height: 700px; background: var(--gold); top: -210px; right: -160px; }}
  .orb-teal {{ width: 660px; height: 660px; background: var(--emerald); bottom: -240px; left: -170px; }}
  .hud-top {{ position: absolute; top: 18px; left: 48px; right: 48px; z-index: 40; display: flex; align-items: center; justify-content: space-between; }}
  .hud-brand {{ display: inline-flex; align-items: center; gap: 10px; padding: 7px 20px; border-radius: 999px; background: var(--card-dark); border: 1.5px solid var(--gold-dim); font-size: 18px; font-weight: 800; color: var(--gold); backdrop-filter: blur(8px); }}
  .hud-dot {{ width: 10px; height: 10px; border-radius: 50%; background: var(--emerald); box-shadow: 0 0 12px var(--emerald); }}
  .hud-chapter {{ padding: 6px 18px; border-radius: 999px; background: var(--card-dark); border: 1.5px solid var(--gold-dim); font-size: 17px; font-weight: 800; color: var(--muted); backdrop-filter: blur(8px); }}
  .progress-rail {{ position: absolute; top: 0; right: 0; left: 0; height: 6px; background: rgba(255,255,255,0.08); z-index: 50; }}
  .progress-fill {{ height: 100%; width: 0%; background: linear-gradient(90deg, var(--sky), var(--emerald), var(--gold)); }}
  .clip {{ position: absolute; inset: 0; width: {w}px; height: {h}px; z-index: 10; display: flex; flex-direction: column; align-items: center; justify-content: flex-start; padding: {"96px 40px 142px" if is_vertical else "72px 72px 128px"}; opacity: 0; pointer-events: none; }}
  .clip-title {{ justify-content: flex-start; padding-top: {"140px" if is_vertical else "96px"}; }}
  .clip-map {{ padding: {"88px 36px 136px" if is_vertical else "64px 56px 118px"}; }}
  .c1-wrap {{ display: flex; flex-direction: column; align-items: center; text-align: center; gap: 18px; }}
  .seal-wrap {{ position: relative; width: 148px; height: 148px; display: flex; align-items: center; justify-content: center; }}
  .seal-svg {{ position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }}
  .seal-core {{ width: 72px; height: 72px; border-radius: 50%; background: linear-gradient(135deg, var(--gold), var(--emerald)); color: #031512; font-size: 36px; font-weight: 900; display: flex; align-items: center; justify-content: center; padding: 10px; }}
  .c1-kicker {{ padding: 8px 26px; border-radius: 999px; background: var(--card); border: 2px solid var(--gold); color: var(--gold); font-size: 22px; font-weight: 800; }}
  .mask-line {{ overflow: hidden; padding: 4px 10px; }}
  .c1-title {{ font-size: {"60px" if is_vertical else "72px"}; font-weight: 900; line-height: 1.16; max-width: 1520px; text-shadow: 0 8px 26px rgba(0,0,0,0.45); }}
  .c1-sub {{ font-size: {"32px" if is_vertical else "38px"}; font-weight: 800; color: var(--text); max-width: 1360px; line-height: 1.52; text-shadow: 0 4px 18px rgba(0,0,0,0.22); }}
  .c1-pills {{ display: flex; gap: 18px; flex-wrap: wrap; justify-content: center; margin-top: 6px; }}
  .c1-pill {{ padding: 12px 28px; border-radius: 999px; font-size: 24px; font-weight: 800; background: var(--card-dark); border: 2px solid var(--emerald); color: var(--emerald); }}
  .c1-pill.sky {{ border-color: var(--sky); color: var(--sky); }}
  .sec-hd {{ text-align: center; margin-bottom: 18px; width: 100%; }}
  .sec-hd-top {{ margin-bottom: 10px; }}
  .sec-hd h2 {{ font-size: {"36px" if is_vertical else "38px"}; font-weight: 900; color: var(--gold); letter-spacing: -0.2px; text-shadow: 0 4px 18px rgba(0,0,0,0.42); }}
  .sec-hd p {{ font-size: 21px; font-weight: 700; color: var(--muted); margin-top: 3px; }}
  .prayer-stage {{ width: {"980px" if is_vertical else "1720px"}; background: var(--card-dark); border: 2px solid var(--gold-dim); border-radius: 30px; padding: 36px 38px 32px; }}
  .prayer-track-svg {{ width: 100%; height: 235px; overflow: visible; display: block; }}
  .causes-cards {{ display: grid; grid-template-columns: {"1fr" if is_vertical else "repeat(3, 1fr)"}; gap: 24px; margin-top: 22px; width: {"980px" if is_vertical else "1720px"}; }}
  .cause-card {{ border-radius: 26px; padding: 26px 28px; background: var(--card); border: 2px solid var(--gold-dim); display: flex; align-items: center; gap: 20px; backdrop-filter: blur(8px); }}
  .cause-card.c-coral {{ border-color: var(--coral); background: linear-gradient(135deg, var(--coral-soft), var(--card)); }}
  .cause-card.c-emerald {{ border-color: var(--emerald); background: linear-gradient(135deg, var(--emerald-soft), var(--card)); }}
  .cause-card.c-gold {{ border-color: var(--gold); }}
  .cause-badge {{ flex: 0 0 76px; height: 76px; border-radius: 22px; display: flex; align-items: center; justify-content: center; font-size: 38px; font-weight: 900; color: #031512; background: var(--gold); }}
  .c-coral .cause-badge {{ background: var(--coral); }}
  .c-emerald .cause-badge {{ background: var(--emerald); }}
  .cause-card h3 {{ font-size: 30px; font-weight: 900; color: var(--gold); margin-bottom: 6px; }}
  .c-coral h3 {{ color: var(--coral); }}
  .c-emerald h3 {{ color: var(--emerald); }}
  .cause-card p {{ font-size: 25px; line-height: 1.5; font-weight: 700; color: var(--text); }}
  .balance-wrap {{ width: {"980px" if is_vertical else "1740px"}; display: flex; flex-direction: column; align-items: center; }}
  .balance-svg {{ width: 100%; height: {"150px" if is_vertical else "195px"}; overflow: visible; display: block; }}
  .dt-grid {{ display: grid; grid-template-columns: {"1fr" if is_vertical else "1fr 1fr"}; gap: {"22px" if is_vertical else "36px"}; width: 100%; }}
  .dt-panel {{ border-radius: 30px; padding: 28px 34px; background: var(--card); border: 2.5px solid var(--gold-dim); backdrop-filter: blur(8px); }}
  .dt-panel.p-before {{ border-color: var(--emerald); background: linear-gradient(180deg, var(--emerald-soft), var(--card)); }}
  .dt-panel.p-after {{ border-color: var(--sky); background: linear-gradient(180deg, var(--sky-soft), var(--card)); }}
  .dt-head {{ display: flex; align-items: center; justify-content: space-between; padding-bottom: 14px; margin-bottom: 16px; border-bottom: 1.5px dashed rgba(255,255,255,0.18); }}
  .dt-title {{ font-size: 36px; font-weight: 900; }}
  .p-before .dt-title {{ color: var(--emerald); }}
  .p-after .dt-title {{ color: var(--sky); }}
  .dt-tag {{ padding: 7px 18px; border-radius: 999px; font-size: 20px; font-weight: 800; background: rgba(0,0,0,0.34); }}
  .dt-item {{ display: flex; align-items: flex-start; gap: 16px; padding: 14px 18px; border-radius: 16px; margin-bottom: 12px; background: rgba(2,16,13,0.48); font-size: 27px; font-weight: 700; line-height: 1.48; }}
  .dt-check {{ flex: 0 0 36px; height: 36px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 900; color: #031512; }}
  .p-before .dt-check {{ background: var(--emerald); }}
  .p-after .dt-check {{ background: var(--sky); }}
  .quiz-list {{ width: {"980px" if is_vertical else "1720px"}; display: flex; flex-direction: column; gap: 18px; margin-top: 8px; }}
  .quiz-row {{ display: flex; align-items: center; justify-content: space-between; gap: 18px; flex-direction: {"column" if is_vertical else "row"}; align-items: {"stretch" if is_vertical else "center"}; }}
  .quiz-bubble {{ position: relative; flex: 1; background: var(--card); border: 2px solid var(--gold-dim); border-radius: 24px; padding: 22px 28px; display: flex; align-items: center; gap: 18px; backdrop-filter: blur(8px); }}
  .quiz-num {{ flex: 0 0 50px; height: 50px; border-radius: 50%; background: var(--card-dark); border: 2px solid var(--gold); color: var(--gold); font-size: 25px; font-weight: 900; display: flex; align-items: center; justify-content: center; }}
  .quiz-text {{ font-size: 30px; font-weight: 800; }}
  .quiz-arrow {{ flex: 0 0 140px; width: 140px; height: 48px; overflow: visible; display: {"none" if is_vertical else "block"}; }}
  .quiz-stamp {{ flex: 0 0 {"auto" if is_vertical else "380px"}; padding: 20px 26px; border-radius: 999px; font-size: 27px; font-weight: 900; text-align: center; }}
  .quiz-stamp.st-a {{ background: var(--emerald-soft); color: var(--emerald); border: 2.5px solid var(--emerald); }}
  .quiz-stamp.st-b {{ background: var(--sky-soft); color: var(--sky); border: 2.5px solid var(--sky); }}
  .quiz-stamp.st-n {{ background: var(--card-dark); color: var(--gold); border: 2.5px solid var(--gold); }}
  .studio-wave-svg {{ width: {"980px" if is_vertical else "1660px"}; height: 64px; overflow: visible; margin-bottom: 12px; display: {"none" if is_vertical else "block"}; }}
  .pillar-st-grid {{ display: grid; gap: 28px; width: {"980px" if is_vertical else "1720px"}; margin-top: 8px; }}
  .pillar-st-card {{ background: var(--card); border: 2px solid var(--gold-dim); border-radius: 30px; padding: 36px 32px; text-align: center; display: flex; flex-direction: column; align-items: center; gap: 18px; backdrop-filter: blur(10px); box-shadow: 0 18px 46px rgba(0,0,0,0.24); }}
  .pillar-st-num {{ width: 72px; height: 72px; border-radius: 50%; background: linear-gradient(135deg, var(--gold), var(--emerald)); color: #031512; font-size: 34px; font-weight: 900; display: flex; align-items: center; justify-content: center; }}
  .pillar-st-ico {{ width: 92px; height: 92px; border-radius: 24px; background: var(--card-dark); border: 2px solid var(--gold); padding: 13px; display: flex; align-items: center; justify-content: center; box-shadow: 0 12px 30px rgba(0,0,0,0.26); }}
  .pillar-st-ico svg, .seal-core svg {{ width: 100%; height: 100%; display: block; }}
  .pillar-st-card h3 {{ font-size: 32px; font-weight: 900; color: var(--gold); }}
  .pillar-st-card p {{ font-size: 27px; line-height: 1.56; font-weight: 700; color: var(--text); }}
  .map-stage {{ width: {"990px" if is_vertical else "1760px"}; border-radius: 26px; overflow: hidden; box-shadow: 0 24px 64px rgba(0,0,0,0.42); }}
  .map-svg {{ width: 100%; height: {"420px" if is_vertical else "472px"}; display: block; }}
  .lm-strip {{ display: grid; gap: 12px; width: {"990px" if is_vertical else "1760px"}; margin-top: 12px; }}
  .lm-card {{ background: var(--card); border: 1.8px solid var(--gold-dim); border-radius: 16px; padding: 10px 12px; display: flex; align-items: center; gap: 10px; box-shadow: 0 14px 30px rgba(0,0,0,0.28); backdrop-filter: blur(8px); }}
  .lm-photo {{ flex: 0 0 64px; width: 64px; height: 64px; border-radius: 14px; object-fit: cover; border: 2px solid var(--gold); }}
  .lm-ico {{ flex: 0 0 56px; width: 56px; height: 56px; border-radius: 14px; background: var(--card-dark); border: 1.8px solid var(--gold); padding: 6px; display: flex; align-items: center; justify-content: center; }}
  .lm-ico svg {{ width: 100%; height: 100%; display: block; }}
  .lm-body {{ min-width: 0; flex: 1; text-align: right; }}
  .lm-top {{ display: flex; align-items: center; justify-content: space-between; gap: 6px; font-size: 20px; font-weight: 900; color: var(--gold); }}
  .lm-yr {{ font-size: 14px; font-weight: 800; padding: 2px 8px; border-radius: 999px; background: var(--emerald-soft); color: var(--emerald); white-space: nowrap; }}
  .lm-role {{ font-size: 16.5px; font-weight: 700; color: var(--text); line-height: 1.32; margin-top: 3px; }}
  .map-stats-bar {{ display: flex; gap: 12px; flex-wrap: wrap; justify-content: center; margin-top: 10px; }}
  .map-stat {{ padding: 5px 18px; border-radius: 999px; background: var(--card-dark); border: 1.5px solid var(--gold); color: var(--gold); font-size: 18px; font-weight: 800; }}
  .outro-card {{ width: {"980px" if is_vertical else "1640px"}; border-radius: 38px; padding: 42px 58px; margin-top: 22px; background: var(--card); border: 3px solid var(--gold); text-align: center; display: flex; flex-direction: column; align-items: center; gap: 24px; backdrop-filter: blur(10px); }}
  .outro-pill {{ padding: 9px 32px; border-radius: 999px; background: linear-gradient(90deg, var(--gold), var(--emerald)); color: #031512; font-size: 25px; font-weight: 900; }}
  .outro-rules {{ display: flex; flex-direction: column; gap: 16px; width: 100%; }}
  .rule-line {{ padding: 20px 32px; border-radius: 22px; font-size: {"32px" if is_vertical else "40px"}; font-weight: 900; color: var(--text); }}
  .rule-line.r-a {{ background: var(--emerald-soft); border: 2px solid var(--emerald); }}
  .rule-line.r-b {{ background: var(--sky-soft); border: 2px solid var(--sky); }}
  .outro-quote {{ font-size: 38px; font-weight: 900; color: var(--gold); line-height: 1.5; }}
  .outro-sum {{ font-size: 29px; color: var(--text); font-weight: 700; max-width: 1320px; line-height: 1.5; }}
  .outro-srcs {{ display: flex; gap: 14px; flex-wrap: wrap; justify-content: center; }}
  .src-chip {{ padding: 9px 22px; border-radius: 999px; font-size: 22px; font-weight: 800; background: var(--card-dark); border: 1.5px solid var(--gold-dim); color: var(--muted); }}
  .sub-bar {{ position: absolute; bottom: 16px; left: 48px; right: 48px; z-index: 45; height: 96px; text-align: center; pointer-events: none; }}
  .sub-pill {{ width: max-content; max-width: 96%; padding: 12px 32px; border-radius: 24px; background: rgba(2, 13, 11, 0.90); border: 1.8px solid rgba(240, 201, 105, 0.45); font-size: {"23px" if is_vertical else "27px"}; font-weight: 800; line-height: 1.46; color: #ffffff; box-shadow: 0 12px 34px rgba(0,0,0,0.45); backdrop-filter: blur(10px); }}
  #wipeRing {{ position: absolute; left: 50%; top: 50%; width: 220px; height: 220px; margin: -110px 0 0 -110px; border-radius: 50%; border: 4px solid var(--gold); opacity: 0; pointer-events: none; z-index: 35; }}
{style_extra_css}
"""

    style_meta_obj = msa.resolve_motion_style(resolved_style)
    style_hud_badge = _esc(f"{style_meta_obj.get('icon', '')} {style_meta_obj.get('name_ar', '')}".strip())
    composition_body = f"""
<div id="root" class="style-{_esc(resolved_style)}" data-composition-id="root" data-motion-style="{_esc(resolved_style)}" data-asset-mode="{_esc(resolved_asset_mode)}" data-width="{w}" data-height="{h}" data-fps="30" data-start="0" data-duration="{total_dur:.2f}">
  {"".join(audio_tags)}
  {global_bg_html}
  <div class="bg-layer bg-grid"></div>
  <svg class="bg-layer bg-star-pat" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice">
    <defs>
      <pattern id="starPat" width="160" height="160" patternUnits="userSpaceOnUse">
        <path d="M80 12 L98 62 L148 80 L98 98 L80 148 L62 98 L12 80 L62 62 Z" fill="none" stroke="rgba(240,201,105,0.06)" stroke-width="1.5"/>
      </pattern>
    </defs>
    <rect width="{w}" height="{h}" fill="url(#starPat)" />
    <g id="floatBubbles">
      <circle class="fb" cx="220" cy="920" r="34" fill="rgba(240,201,105,0.10)" />
      <circle class="fb" cx="540" cy="240" r="22" fill="none" stroke="rgba(16,185,129,0.22)" stroke-width="2.5" />
      <circle class="fb" cx="1640" cy="840" r="42" fill="rgba(56,189,248,0.10)" />
      <circle class="fb" cx="1420" cy="190" r="28" fill="none" stroke="rgba(240,201,105,0.20)" stroke-width="2.5" />
    </g>
  </svg>
  <div class="orb orb-gold" id="orbGold"></div>
  <div class="orb orb-teal" id="orbTeal"></div>
  <div id="wipeRing"></div>
  <div class="progress-rail"><div class="progress-fill" id="progFill"></div></div>
  <div class="hud-top">
    <div class="hud-brand"><span class="hud-dot"></span> {style_hud_badge} · {disc_esc}</div>
    <div style="position:relative;min-width:300px;height:44px;">{"".join(hud_chapters)}</div>
  </div>
  {"".join(sections_html)}
  <div class="sub-bar">{"".join(sub_pills)}</div>
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
tl.to("#progFill", {{ width: "100%", duration: {total_dur:.2f}, ease: "none" }}, 0);
tl.to("#orbGold", {{ x: -70, y: 42, duration: {total_dur:.2f}, ease: "sine.inOut" }}, 0);
tl.to("#orbTeal", {{ x: 80, y: -50, duration: {total_dur:.2f}, ease: "sine.inOut" }}, 0);
tl.to(".fb", {{ y: -140, duration: {total_dur:.2f}, stagger: 0.35, ease: "none" }}, 0);
{global_bg_js}
function pulseTransition(t, isFirst) {{
  tl.fromTo("#wipeRing", {{ scale: 0.35, opacity: 0.55 }}, {{ scale: 6.2, opacity: 0, duration: 0.65, ease: "power2.out", immediateRender: !!isFirst }}, t);
}}
function switchHud(prevN, nextN, t) {{
  tl.to(`#hc${{prevN}}`, {{ opacity: 0, duration: 0.2 }}, Math.max(0, t - 0.1));
  tl.to(`#hc${{nextN}}`, {{ opacity: 1, duration: 0.25 }}, t);
  tl.to(`#sub${{prevN}}`, {{ opacity: 0, duration: 0.2 }}, Math.max(0, t - 0.1));
  tl.to(`#sub${{nextN}}`, {{ opacity: 1, duration: 0.25 }}, t);
}}
{chr(10).join(scenes_js)}
window.__timelines = window.__timelines || {{}};
window.__timelines["root"] = tl;
</script>"""

    # ملف index.html الخالص لمحرك HyperFrames CLI (0 lint errors)
    _local_fonts_dir = (Path(__file__).resolve().parent / "static" / "fonts" / "google")
    _local_fonts_css_path = (Path(__file__).resolve().parent / "static" / "css" / "local_fonts.css")
    _cairo_file_css = ""
    if _local_fonts_css_path.exists():
        try:
            _raw_lcss = _local_fonts_css_path.read_text(encoding="utf-8")
            _cairo_blocks = re.findall(r"/\*\s*Cairo[^*]*\*/\s*@font-face\s*\{[^}]+\}", _raw_lcss, flags=re.I)
            if _cairo_blocks:
                _cairo_file_css = "\n".join(_cairo_blocks).replace("/static/fonts/google/", _local_fonts_dir.as_uri() + "/")
        except Exception:
            _cairo_file_css = ""
    _cairo_style_tag = f"<style>{_cairo_file_css}</style>" if _cairo_file_css else ""

    index_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title_esc}</title>
{_cairo_style_tag}
{gsap_tag}
<style>{shared_css}</style>
</head>
<body>
{composition_body}
</body>
</html>"""

    # ملف preview.html التفاعلي داخل نافذة المحادثة (نفس الخط الزمني GSAP + شريط تشغيل + مزامنة الصوت والمؤثرات!)
    scene_starts_json = json.dumps([{"t": sc["start_sec"], "h": sc.get("heading", "")} for sc in scenes], ensure_ascii=False)
    preview_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title_esc}</title>
<link href="/static/css/local_fonts.css" rel="stylesheet" />
{gsap_tag}
<style>
{shared_css}
  html, body {{
    width: 100%; height: 100%; margin: 0; padding: 6px;
    background: #020a08; display: flex; flex-direction: column; gap: 6px; overflow: hidden;
  }}
  #stageWrap {{
    position: relative; flex: 1 1 auto; min-height: 0; width: 100%;
    display: flex; align-items: center; justify-content: center;
    overflow: hidden; border-radius: 6px; background: #03110e;
  }}
  #root {{ transform-origin: center center; box-shadow: 0 18px 48px rgba(0,0,0,0.55); flex-shrink: 0; }}
  #playerBar {{
    flex: 0 0 auto; width: 100%; z-index: 99;
    display: flex; flex-direction: row; flex-wrap: nowrap; align-items: center; gap: 6px;
    background: rgba(5, 22, 18, 0.96); border: 1px solid rgba(240, 201, 105, 0.42);
    border-radius: 6px; padding: 6px 10px; box-shadow: 0 4px 16px rgba(0,0,0,0.35);
    overflow-x: auto; scrollbar-width: none;
  }}
  #playerBar::-webkit-scrollbar {{ display: none; }}
  .pb-group {{ display: inline-flex; align-items: center; gap: 5px; flex: 0 0 auto; }}
  #playerBar button {{
    flex: 0 0 auto; white-space: nowrap;
    border: 1px solid rgba(255,255,255,0.16); background: rgba(255,255,255,0.08);
    color: #f8fafc; border-radius: 6px; padding: 5px 12px; font-size: 12.5px; font-weight: 700;
    cursor: pointer; font-family: inherit; line-height: 1.25; transition: background .15s, border-color .15s;
  }}
  #playerBar button:hover {{ background: rgba(240, 201, 105, 0.22); border-color: var(--gold); }}
  #playerBar button.on {{ background: var(--gold); color: #031512; border-color: var(--gold); }}
  #pScrub {{ flex: 1 1 auto; min-width: 90px; accent-color: var(--gold); cursor: pointer; height: 5px; }}
  #pTime {{ flex: 0 0 auto; white-space: nowrap; font-size: 12px; color: #cbd5e1; min-width: 72px; text-align: center; font-variant-numeric: tabular-nums; }}
  #pJumps {{ display: inline-flex; align-items: center; gap: 4px; flex: 0 0 auto; }}
  #pJumps button {{ padding: 4px 9px; min-width: 28px; text-align: center; }}
</style>
</head>
<body>
<div id="stageWrap">
{composition_body}
</div>
<div id="playerBar">
  <div class="pb-group">
    <button id="pPlay" type="button">⏸ إيقاف</button>
    <button id="pRestart" type="button" style="display:inline-flex;align-items:center;gap:5px;"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg><span>إعادة</span></button>
    <button id="pSfx" type="button" class="on">🔔 مؤثرات</button>
  </div>
  <input id="pScrub" type="range" min="0" max="{total_dur:.2f}" step="0.05" value="0" />
  <span id="pTime">0:00 / 0:00</span>
  <span id="pJumps"></span>
</div>
<script>
const TOTAL = {total_dur:.2f};
const W = {w}, H = {h};
const JUMPS = {scene_starts_json};
const stageWrapEl = document.getElementById("stageWrap");
const rootEl = document.getElementById("root");
const narrEl = document.getElementById("narrationTrack");
const sfxEl = document.getElementById("sfxTrack");
const pPlay = document.getElementById("pPlay");
const pRestart = document.getElementById("pRestart");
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
if (sfxEl) sfxEl.volume = narrEl ? 0.62 : 0.92;
function fmt(s) {{ s = Math.max(0, Math.floor(s)); return `${{Math.floor(s/60)}}:${{(s%60)<10?'0':''}}${{s%60}}`; }}

JUMPS.forEach((j, i) => {{
  const b = document.createElement("button");
  b.type = "button"; b.textContent = String(i + 1); b.title = j.h;
  b.onclick = () => seek(j.t + 0.02);
  pJumps.appendChild(b);
}});

let playing = true, curT = 0, lastTs = null;
function syncMedia(playNow) {{
  if (narrEl) {{
    try {{ narrEl.currentTime = Math.min(curT, narrEl.duration || curT); }} catch (e) {{}}
    if (playNow) narrEl.play().catch(() => {{}}); else narrEl.pause();
  }}
  if (sfxEl) {{
    sfxEl.muted = !sfxOn;
    try {{ sfxEl.currentTime = Math.min(curT, sfxEl.duration || curT); }} catch (e) {{}}
    if (playNow && sfxOn) sfxEl.play().catch(() => {{}}); else sfxEl.pause();
  }}
}}
function seek(t) {{
  curT = Math.max(0, Math.min(TOTAL, t));
  tl.time(curT);
  syncMedia(playing);
  pScrub.value = String(curT);
  pTime.textContent = `${{fmt(curT)}} / ${{fmt(TOTAL)}}`;
}}
pPlay.onclick = () => {{
  playing = !playing;
  if (playing && curT >= TOTAL - 0.05) curT = 0;
  pPlay.textContent = playing ? "⏸ إيقاف" : "▶ تشغيل";
  syncMedia(playing);
  lastTs = null;
}};
pRestart.onclick = () => {{ playing = true; pPlay.textContent = "⏸ إيقاف"; seek(0); lastTs = null; }};
pSfx.onclick = () => {{
  sfxOn = !sfxOn;
  pSfx.classList.toggle("on", sfxOn);
  pSfx.textContent = sfxOn ? "🔔 مؤثرات" : "🔕 صامت";
  if (sfxEl) {{ sfxEl.muted = !sfxOn; if (playing && sfxOn) sfxEl.play().catch(() => {{}}); else sfxEl.pause(); }}
}};
pScrub.oninput = () => seek(parseFloat(pScrub.value || "0"));

function tick(ts) {{
  if (playing) {{
    if (narrEl && !narrEl.paused && !narrEl.ended && narrEl.currentTime > 0) curT = narrEl.currentTime;
    else if (lastTs !== null) curT += (ts - lastTs) / 1000;
    lastTs = ts;
    if (curT >= TOTAL) {{ curT = TOTAL; playing = false; pPlay.textContent = "▶ إعادة"; syncMedia(false); }}
    tl.time(curT);
    if (document.activeElement !== pScrub) pScrub.value = String(curT);
    pTime.textContent = `${{fmt(curT)}} / ${{fmt(TOTAL)}}`;
  }} else {{ lastTs = null; }}
  requestAnimationFrame(tick);
}}
tl.time(0);
syncMedia(true);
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
    }


def render_hyperframes_project_to_mp4(
    project_dir: str,
    out_mp4_path: str,
    fps: int = 30,
    quality: str = "looks",
    workers: int = 4,
) -> Dict[str, Any]:
    """تصيير مشروع HyperFrames إلى فيديو MP4 (Full HD 1080p) بالتوازي عبر GPU + FFmpeg."""
    cli = find_hyperframes_cli()
    if not cli:
        raise RuntimeError("محرك HyperFrames CLI غير مثبّت في web_ui/hyperframes_runtime")

    fps = max(24, min(60, int(fps or 30)))
    workers = max(1, min(8, int(workers or 4)))
    q = quality if quality in ("draft", "looks", "delivery", "standard", "high") else "looks"
    env = os.environ.copy()
    env["PATH"] = f"/opt/homebrew/bin:/usr/local/bin:{env.get('PATH', '')}"

    t0 = time.time()
    cmd = [
        cli, "render",
        "--quality", q,
        "--fps", str(fps),
        "-w", str(workers),
        "-o", str(out_mp4_path),
    ]
    proc = subprocess.run(cmd, cwd=str(project_dir), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
    elapsed = round(time.time() - t0, 2)
    if proc.returncode != 0 or not os.path.exists(out_mp4_path):
        tail = ((proc.stderr or b"") + b"\n" + (proc.stdout or b"")).decode("utf-8", "ignore")[-600:]
        raise RuntimeError(f"فشل تصيير HyperFrames: {tail}")

    return {
        "mp4_path": str(out_mp4_path),
        "size_bytes": os.path.getsize(out_mp4_path),
        "fps": fps,
        "quality": q,
        "render_sec": elapsed,
        "engine": "hyperframes",
    }
