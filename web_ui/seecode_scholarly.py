# -*- coding: utf-8 -*-
"""
محرك SeeCode العربي للعلوم الشرعية (100% أوفلاين · صفر اعتماديات خارجية · RTL أصيل):
1. مشجّر الأسانيد ومدار الحديث (seecode-isnad-tree)
2. تشجير الخلاف الفقهي وتحرير النزاع (seecode-fiqh-dispute)

مستوحى من معمارية Aryanutkarsh/SeeCode (رخصة MIT):
- تخطيط شبكي طبقي (Layered DAG + Barycenter Crossing Minimization) يضبط المدار وتلاقي الطرق وتفرّع المذاهب.
- تتبّع المسار عند التمرير (Hover Trace) صعودًا ونزولًا مع نبضات متحركة على الأسهم.
- بطاقة تحقيق جانبية (Focus Panel) بجميع تفاصيل الراوي/القول والشيوخ والتلاميذ والتخريج.
- تشغيل تدريجي للمسارات خطوةً بخطوة (Route Journey) + عدسات فلترة دلالية (Lens) + بحث فوري + سحب وتكبير.
- تصدير أكاديمي مباشر بدقة الطباعة: SVG (للرسائل العلمية Word/LaTeX) وPNG عالي الدقة (2×).
"""

from __future__ import annotations

import html
import json
import re
from datetime import datetime
from typing import Any, Dict, Optional


SEECODE_ISNAD_ID = "seecode-isnad-tree"
SEECODE_FIQH_ID = "seecode-fiqh-dispute"
SEECODE_SIMA_IDS = {SEECODE_ISNAD_ID, SEECODE_FIQH_ID, "seecode-isnad", "seecode-fiqh"}


def is_seecode_sima(sima: Optional[Dict[str, Any]]) -> bool:
    if not isinstance(sima, dict):
        return False
    sid = str(sima.get("id") or sima.get("slug") or "").strip().lower()
    if sid in SEECODE_SIMA_IDS:
        return True
    tpl = str(sima.get("template_html") or "")
    return "id=\"seecode-spec\"" in tpl or "{{SEECODE_SPEC_JSON}}" in tpl


def is_seecode_isnad_sima(sima: Optional[Dict[str, Any]]) -> bool:
    if not isinstance(sima, dict):
        return False
    sid = str(sima.get("id") or sima.get("slug") or "").strip().lower()
    return sid in {SEECODE_ISNAD_ID, "seecode-isnad"}


def is_seecode_fiqh_sima(sima: Optional[Dict[str, Any]]) -> bool:
    if not isinstance(sima, dict):
        return False
    sid = str(sima.get("id") or sima.get("slug") or "").strip().lower()
    return sid in {SEECODE_FIQH_ID, "seecode-fiqh"}


# =============================================================================
# 1) نموذجان علميان محكّمان للمعاينة الفورية (حديث الأعمال بالنيات + زكاة الحلي)
# =============================================================================

ISNAD_DEMO_SAMPLE = json.dumps(
    {
        "mode": "isnad",
        "dir": "TB",
        "title": "مشجّر إسناد حديث «إنما الأعمال بالنيات» ومداره",
        "subtitle": "بيان التفرد في الطبقات الثلاث الأولى ثم الاستفاضة عن المدار المحوري يحيى بن سعيد الأنصاري",
        "hadith_text": "«إنما الأعمال بالنيات، وإنما لكل امرئ ما نوى، فمن كانت هجرته إلى دنيا يصيبها أو إلى امرأة ينكحها فهجرته إلى ما هاجر إليه»",
        "verdict_ar": "صحيح متفق عليه — غريب في أوله (فرد مطلق حتى يحيى بن سعيد)، ثم مشهور مستفيض عنه من عشرات الطرق.",
        "nodes": [
            {
                "id": "prophet",
                "label": "النبي ﷺ",
                "sub": "مصدر الحديث الشريف",
                "role": "prophet",
                "layer": 0,
                "grade": "النبي ﷺ",
                "detail_ar": "حديث عظيم قيل فيه إنه ثلث العلم أو ربعه، خطب به عمر بن الخطاب رضي الله عنه على المنبر بالمدينة.",
                "sources": ["صحيح البخاري (1)", "صحيح مسلم (1907)"],
            },
            {
                "id": "umar",
                "label": "عمر بن الخطاب",
                "sub": "رضي الله عنه · ت 23 هـ",
                "role": "sahabi",
                "layer": 1,
                "death": "23 هـ",
                "grade": "صحابي جليل",
                "detail_ar": "تفرد بروايته عن النبي ﷺ على الصحيح؛ وما روي عن غيره كأبي سعيد وعلي لا يصح إسناده.",
                "sources": ["العلل للدارقطني (2/102)"],
            },
            {
                "id": "alqamah",
                "label": "علقمة بن وقاص الليثي",
                "sub": "تابعي مدني · ثقة",
                "role": "thiqa",
                "layer": 2,
                "death": "نحو 80 هـ",
                "grade": "ثقة ثبت",
                "detail_ar": "تفرد بروايته عن عمر بن الخطاب رضي الله عنه؛ سمعه منه وهو يخطب على المنبر.",
                "sources": ["تقريب التهذيب (4703)"],
            },
            {
                "id": "muhammad_taymi",
                "label": "محمد بن إبراهيم التيمي",
                "sub": "تابعي صغير · ت 120 هـ",
                "role": "thiqa",
                "layer": 3,
                "death": "120 هـ",
                "grade": "ثقة له أفراد",
                "detail_ar": "تفرد بروايته عن علقمة بن وقاص، ولم يروه عنه إلا يحيى بن سعيد الأنصاري.",
                "sources": ["تهذيب الكمال (24/307)"],
            },
            {
                "id": "yahya_ansari",
                "label": "يحيى بن سعيد الأنصاري",
                "sub": "مدار الإسناد · ت 143 هـ",
                "role": "madar",
                "focal": True,
                "layer": 4,
                "death": "143 هـ",
                "tabaqah": "من الخامسة (تقريب: ت 7559)",
                "grade": "ثقة ثبت · مدار الحديث",
                "tahrir": "تحرير تقريب التهذيب (ج4 ص86 · ت 7559): يحيى بن سعيد بن قيس الأنصاري المدني، أبو سعيد القاضي: ثقة ثبت، من الخامسة، مات سنة أربع وأربعين أو بعدها. ع.",
                "kuttub": ["الجماعة (الكتب الستة)"],
                "jarh_quotes": [
                    {"critic": "أحمد بن حنبل", "quote": "أثبت الناس", "source": "تهذيب التهذيب"},
                    {"critic": "يحيى بن معين", "quote": "ثقة ثبت", "source": "الجرح والتعديل (ج9 ص152)"},
                ],
                "bio_sources": [
                    "الطبقات الكبرى لابن سعد (ج7 ص517 · ت 2064)",
                    "التاريخ الكبير للبخاري (ج4 ص108)",
                    "الجرح والتعديل لابن أبي حاتم (ج9 ص152 · ت 628)",
                    "تهذيب الكمال للمزي (ج31 ص346)",
                    "سير أعلام النبلاء للذهبي (ج5 ص468 · ت 213)",
                    "تحرير تقريب التهذيب (ج4 ص86 · ت 7559)",
                ],
                "detail_ar": "عليه مدار الحديث؛ تفرد به عن محمد بن إبراهيم التيمي، ثم اشتهر عنه ورواه عنه أكثر من مائتي راوٍ وقيل سبعمائة من الأئمة الحفاظ.",
                "sources": ["تحرير تقريب التهذيب (ج4 ص86 · ت 7559)", "سير أعلام النبلاء (ج5 ص468)", "فتح الباري (1/11)"],
            },
            {
                "id": "sufyan_uyaynah",
                "label": "سفيان بن عيينة",
                "sub": "ثقة حافظ إمام · ت 198 هـ",
                "role": "thiqa",
                "layer": 5,
                "death": "198 هـ",
                "tabaqah": "من رؤوس الطبقة الثامنة (تقريب: ت 2451)",
                "grade": "ثقة حافظ فقيه إمام حجة",
                "tahrir": "تحرير تقريب التهذيب (ت 2451): ثقة حافظ إمام حجة، وتعقّب المحققون قول من نسبه للتغيّر بأخرة وردّوا ذلك بكلام الذهبي.",
                "tadlis": "المرتبة الثانية (تعريف أهل التقديس ص32 · ت 52): كان لا يدلّس إلا عن ثقة.",
                "kuttub": ["الجماعة (الكتب الستة)"],
                "jarh_quotes": [
                    {"critic": "الشافعي", "quote": "مالك وسفيان قرينان", "source": "الجرح والتعديل (ج1 ص33)"},
                    {"critic": "علي بن المديني", "quote": "ما في أصحاب الزهري أتقن من سفيان بن عيينة", "source": "ميزان الاعتدال (ج2 ص170)"},
                ],
                "bio_sources": [
                    "الطبقات الكبرى لابن سعد (ج8 ص59 · ت 2468)",
                    "التاريخ الكبير للبخاري (ج5 ص108 · ت 4930)",
                    "الجرح والتعديل لابن أبي حاتم (ج1 ص33)",
                    "الكاشف للذهبي (ج1 ص449 · ت 2002)",
                    "تحرير تقريب التهذيب (ت 2451)",
                ],
                "detail_ar": "صرّح بالسماع من يحيى بن سعيد الأنصاري في رواية الحميدي عند البخاري، فانتفت شبهة تدليسه هنا.",
                "sources": ["صحيح البخاري (ح 1 · ج1 ص6)", "تحرير تقريب التهذيب (ت 2451)"],
            },
            {
                "id": "malik",
                "label": "الإمام مالك بن أنس",
                "sub": "إمام دار الهجرة · ت 179 هـ",
                "role": "thiqa",
                "layer": 5,
                "death": "179 هـ",
                "grade": "إمام حافظ ثبت",
                "detail_ar": "من أثبت أصحاب يحيى بن سعيد الأنصاري؛ روى عنه هذا الحديث في غير الموطأ وأخرجه مسلم من طريقه.",
                "sources": ["صحيح مسلم (1907)"],
            },
            {
                "id": "thawri",
                "label": "سفيان الثوري",
                "sub": "أمير المؤمنين في الحديث · ت 161 هـ",
                "role": "thiqa",
                "layer": 5,
                "death": "161 هـ",
                "grade": "ثقة حافظ فقيه إمام",
                "detail_ar": "روى الحديث عن يحيى بن سعيد، وتابعه عليه جمع غفير من الحفاظ.",
                "sources": ["سنن أبي داود (2201)"],
            },
            {
                "id": "ibn_mubarak",
                "label": "عبد الله بن المبارك",
                "sub": "ثقة ثبت عالم · ت 181 هـ",
                "role": "thiqa",
                "layer": 5,
                "death": "181 هـ",
                "grade": "ثقة ثبت فقيه مجاهد",
                "detail_ar": "متابعة تامة قوية عن يحيى بن سعيد الأنصاري، أخرجها النسائي وغيره.",
                "sources": ["سنن النسائي (75)"],
            },
            {
                "id": "weak_branch",
                "label": "طريق شاذ / منسوب لغير التيمي",
                "sub": "موضع إعلال ومخالفة",
                "role": "weak",
                "layer": 5,
                "grade": "معلّ / شاذ",
                "detail_ar": "نبّه الدارقطني وأئمة العلل على أن كل طريق يروى عن عمر من غير وجه علقمة ← التيمي ← يحيى بن سعيد فمعلول لا يصح.",
                "sources": ["العلل للدارقطني (2/105)"],
            },
            {
                "id": "humaydi",
                "label": "عبد الله بن الزبير الحميدي",
                "sub": "شيخ البخاري · ت 219 هـ",
                "role": "thiqa",
                "layer": 6,
                "death": "219 هـ",
                "grade": "ثقة حافظ فقيه",
                "detail_ar": "أول شيخ استفتح به الإمام البخاري صحيحه في باب «كيف كان بدء الوحي».",
                "sources": ["صحيح البخاري (1)"],
            },
            {
                "id": "bukhari",
                "label": "صحيح البخاري",
                "sub": "ح (1) · وكرّره في 7 مواضع",
                "role": "source",
                "layer": 7,
                "grade": "مخرّج أصل",
                "detail_ar": "أخرجه البخاري في 7 أبواب من صحيحه بأسانيد متعددة تلتقي كلها عند المدار يحيى بن سعيد الأنصاري.",
                "sources": ["صحيح البخاري: 1، 54، 2529، 3898، 5070، 6689، 6953"],
            },
            {
                "id": "muslim",
                "label": "صحيح مسلم",
                "sub": "ح (1907) · كتاب الإمارة",
                "role": "source",
                "layer": 7,
                "grade": "مخرّج أصل",
                "detail_ar": "أخرجه مسلم من طرق عدة عن مالك وسفيان وحماد بن زيد وعبد الوهاب الثقفي كلهم عن يحيى بن سعيد.",
                "sources": ["صحيح مسلم (1907)"],
            },
            {
                "id": "sunan",
                "label": "السنن الأربعة والمسند",
                "sub": "أبو داود · الترمذي · النسائي · ابن ماجه · أحمد",
                "role": "source",
                "layer": 7,
                "grade": "متابعات ومخارج",
                "detail_ar": "أخرجه أصحاب السنن الأربعة والإمام أحمد من طرق مستفيضة تدور جميعها على يحيى بن سعيد الأنصاري.",
                "sources": ["أبو داود (2201)", "الترمذي (1647)", "النسائي (75)", "ابن ماجه (4227)"],
            },
        ],
        "edges": [
            {"from": "prophet", "to": "umar", "label": "سمعتُ ﷺ", "kind": "connected"},
            {"from": "umar", "to": "alqamah", "label": "سمعتُ على المنبر", "kind": "connected"},
            {"from": "alqamah", "to": "muhammad_taymi", "label": "أخبرني", "kind": "connected"},
            {"from": "muhammad_taymi", "to": "yahya_ansari", "label": "أخبرني", "kind": "connected"},
            {"from": "yahya_ansari", "to": "sufyan_uyaynah", "label": "حدثنا", "kind": "connected"},
            {"from": "yahya_ansari", "to": "malik", "label": "عن", "kind": "mutabaa"},
            {"from": "yahya_ansari", "to": "thawri", "label": "حدثنا", "kind": "mutabaa"},
            {"from": "yahya_ansari", "to": "ibn_mubarak", "label": "أخبرنا", "kind": "mutabaa"},
            {"from": "umar", "to": "weak_branch", "label": "انقطاع / شذوذ", "kind": "defect"},
            {"from": "sufyan_uyaynah", "to": "humaydi", "label": "حدثنا", "kind": "connected"},
            {"from": "humaydi", "to": "bukhari", "label": "حدثنا", "kind": "connected"},
            {"from": "malik", "to": "muslim", "label": "عن", "kind": "connected"},
            {"from": "thawri", "to": "sunan", "label": "حدثنا", "kind": "mutabaa"},
            {"from": "ibn_mubarak", "to": "sunan", "label": "أخبرنا", "kind": "mutabaa"},
        ],
        "routes": [
            {
                "id": "bukhari_path",
                "label": "طريق البخاري (الحديث الأول)",
                "desc": "سلسلة الذهب من النبي ﷺ عبر المدار يحيى بن سعيد فابن عيينة فالحميدي إلى صحيح البخاري.",
                "nodes": ["prophet", "umar", "alqamah", "muhammad_taymi", "yahya_ansari", "sufyan_uyaynah", "humaydi", "bukhari"],
            },
            {
                "id": "muslim_path",
                "label": "طريق الإمام مالك عند مسلم",
                "desc": "متابعة الإمام مالك لابن عيينة عن المدار يحيى بن سعيد الأنصاري.",
                "nodes": ["prophet", "umar", "alqamah", "muhammad_taymi", "yahya_ansari", "malik", "muslim"],
            },
            {
                "id": "defect_path",
                "label": "بيان العلّة والطريق الشاذ",
                "desc": "مقارنة الطريق المنقطع/الشاذ المنسوب لغير علقمة والتيمي بالطريق المحفوظ المتصل.",
                "nodes": ["prophet", "umar", "weak_branch"],
            },
        ],
        "takhrij_locations": [
            {"famous": "البخاري", "title": "صحيح البخاري - ط السلطانية", "hadith_number": 1, "part": "1", "page": 6, "tier": "الصحيحان"},
            {"famous": "مسلم", "title": "صحيح مسلم - ط التركية", "hadith_number": 1907, "part": "6", "page": 48, "tier": "الصحيحان"},
            {"famous": "أبو داود", "title": "سنن أبي داود - ت الأرنؤوط", "hadith_number": 2201, "part": "3", "page": 526, "tier": "الكتب الستة"},
            {"famous": "الترمذي", "title": "سنن الترمذي - ط الرسالة", "hadith_number": 1647, "part": "3", "page": 457, "tier": "الكتب الستة"},
            {"famous": "النسائي", "title": "سنن النسائي - ط المصرية", "hadith_number": 75, "part": "1", "page": 58, "tier": "الكتب الستة"},
            {"famous": "ابن ماجه", "title": "سنن ابن ماجه - ت الأرنؤوط", "hadith_number": 4227, "part": "5", "page": 305, "tier": "الكتب الستة"},
            {"famous": "أحمد", "title": "مسند أحمد - ط الرسالة", "hadith_number": 168, "part": "1", "page": 303, "tier": "السنن والمسانيد"},
            {"famous": "ابن خزيمة", "title": "صحيح ابن خزيمة", "hadith_number": 142, "part": "1", "page": 73, "tier": "صحاح ما بعد الستة"},
            {"famous": "ابن حبان", "title": "صحيح ابن حبان: التقاسيم والأنواع", "hadith_number": 3570, "part": "4", "page": 359, "tier": "صحاح ما بعد الستة"},
            {"famous": "الدارقطني", "title": "سنن الدارقطني", "hadith_number": 131, "part": "1", "page": 76, "tier": "السنن والمسانيد"},
            {"famous": "البيهقي", "title": "السنن الكبرى للبيهقي - ت التركي", "hadith_number": 184, "part": "1", "page": 127, "tier": "السنن والمسانيد"},
        ],
    },
    ensure_ascii=False,
)


FIQH_DEMO_SAMPLE = json.dumps(
    {
        "mode": "fiqh",
        "dir": "TB",
        "title": "تشجير الخلاف الفقهي في مسألة «زكاة الحلي المباح للنساء»",
        "subtitle": "تحرير محل النزاع · منشأ الخلاف · المذاهب الأربعة · الأدلة والمناقشة · الراجح وثمرة الخلاف",
        "verdict_ar": "محل النزاع في الحلي المباح المعدّ للاستعمال أو العارية البالغ نصابًا؛ والراجح عند المحققين فيه قولان قويان مع ترجيح الجمهور لعدم الوجوب لثبوت الآثار عن الصحابة، واحتياط القول بالوجوب للخروج من الخلاف.",
        "nodes": [
            {
                "id": "issue",
                "label": "مسألة: زكاة الحلي للنساء",
                "sub": "كتاب الزكاة · زكاة النقدين",
                "role": "issue",
                "layer": 0,
                "grade": "أصل المسألة",
                "detail_ar": "هل تجب الزكاة في حلي الذهب والفضة المملوك للمرأة إذا بلغ نصابًا وحال عليه الحول؟",
                "sources": ["المغني لابن قدامة (3/41)", "المجموع للنووي (6/35)"],
            },
            {
                "id": "consensus",
                "label": "محل الاتفاق (خارج النزاع)",
                "sub": "الحلي المحرّم والمعدّ للكنز/التجارة",
                "role": "consensus",
                "layer": 1,
                "grade": "اتفاق المذاهب",
                "detail_ar": "اتفق الفقهاء على وجوب الزكاة في الحلي المحرّم، والحلي المعدّ للتجارة أو الكنز والادخار لا للبس، وعلى عدم الوجوب فيما دون النصاب.",
                "sources": ["الإجماع لابن المنذر", "بداية المجتهد (2/19)"],
            },
            {
                "id": "cause",
                "label": "منشأ الخلاف وأصله",
                "sub": "محل النزاع: الحلي المباح المعدّ للاستعمال",
                "role": "cause",
                "focal": True,
                "layer": 1,
                "grade": "منشأ الخلاف",
                "detail_ar": "سبب الخلاف أمران: (1) هل يُلحق الحلي المعدّ للاستعمال بالنقدين لبقاء عينه وكونه أثمانًا، أم بالثياب والمقتنيات لسقوط وصف النماء عنه؟ (2) ثبوت أحاديث الإيجاب في السوارين وتعارضها مع آثار الصحابة (عائشة وابن عمر وجابر).",
                "sources": ["بداية المجتهد لابن رشد (2/19)"],
            },
            {
                "id": "op_jumhur",
                "label": "القول الأول: لا زكاة فيه",
                "sub": "المالكية · الشافعية · المشهور عند الحنابلة",
                "role": "rajih",
                "focal": True,
                "layer": 2,
                "grade": "الجمهور · الراجح",
                "detail_ar": "لا تجب الزكاة في الحلي المباح المعدّ للاستعمال أو العارية ما لم يُقصد به الكنز أو الفرار من الزكاة؛ وهو قول عائشة وابن عمر وجابر وأنس وأسماء رضي الله عنهم.",
                "sources": ["المدونة", "المجموع (6/35)", "المغني (3/41)"],
            },
            {
                "id": "op_hanafi",
                "label": "القول الثاني: تجب فيه الزكاة",
                "sub": "الحنفية · رواية عن أحمد · ابن حزم",
                "role": "madhhab",
                "layer": 2,
                "grade": "مذهب الحنفية",
                "detail_ar": "تجب الزكاة في الحلي مطلقًا إذا بلغ نصابًا وحال عليه الحول، سواء أُعدّ للبس أم لا؛ وهو مروي عن عمر وابن مسعود وابن عباس، واختاره جمع من المعاصرين.",
                "sources": ["بدائع الصنائع (2/17)", "المحلى (4/186)"],
            },
            {
                "id": "op_once",
                "label": "القول الثالث: يُزكّى مرة واحدة",
                "sub": "رواية عن أنس · قول للحسن · وجه للشافعية",
                "role": "madhhab",
                "layer": 2,
                "grade": "قول ثالث (عارية/مرة)",
                "detail_ar": "قول بأن زكاة الحلي عاريته، أو يزكّى في العمر مرة واحدة عند أول حول يمضي عليه.",
                "sources": ["المغني لابن قدامة (3/42)"],
            },
            {
                "id": "ev_jumhur",
                "label": "أدلة الجمهور ووجه الدلالة",
                "sub": "آثار الصحابة + انتفاء وصف النماء",
                "role": "evidence",
                "layer": 3,
                "grade": "أثر وقياس",
                "detail_ar": "1) صحّ عن عائشة وابن عمر وجابر أنهم لم يروا في الحلي زكاة ولم يثبت عن النبي ﷺ حديث صريح صحيح سالم من العلة في إيجابه. 2) بالصياغة والاستعمال خرج عن كونه مالًا ناميًا كالثياب والعوامل.",
                "sources": ["الموطأ (586)", "مصنف ابن أبي شيبة"],
            },
            {
                "id": "ev_hanafi",
                "label": "أدلة الحنفية ووجه الدلالة",
                "sub": "عموم النصوص + حديث المسكتين",
                "role": "evidence",
                "layer": 3,
                "grade": "عموم وخبر",
                "detail_ar": "1) عموم ﴿والذين يكنزون الذهب والفضة﴾ وعموم «ما من صاحب ذهب ولا فضة لا يؤدي منها حقها». 2) حديث عمرو بن شعيب عن أبيه عن جده في المرأة التي بيد ابنتها مسكتان من ذهب: «أيسرك أن يسورك الله بهما سوارين من نار».",
                "sources": ["سنن أبي داود (1563)", "سنن النسائي (2479)"],
            },
            {
                "id": "disc_crit",
                "label": "المناقشة والترجيح",
                "sub": "تضعيف أئمة العلل لأخبار الإيجاب + تخصيص العموم",
                "role": "discussion",
                "layer": 4,
                "grade": "تحرير وترجيح",
                "detail_ar": "نوقش حديث المسكتين بإعلاله بالإرسال والاضطراب (كما بيّنه الترمذي وابن حزم وأبو عبيد)، وبأن العمومات مخصوصة بالمال النامي كسائر المقتنيات؛ غير أن القول بالوجوب أحوط لمن أراد إبراء الذمة بيقين.",
                "sources": ["الأموال لأبي عبيد", "التلخيص الحبير (2/330)"],
            },
            {
                "id": "thamara",
                "label": "ثمرة الخلاف التطبيقية",
                "sub": "أثر القولين في زكاة حلي المرأة المعاصر",
                "role": "rajih",
                "layer": 5,
                "grade": "ثمرة الخلاف",
                "detail_ar": "تظهر الثمرة في الحلي المملوك للزينة المعتادة إذا تجاوز 85 غرامًا من الذهب الخالص: فعند الجمهور لا زكاة فيه، وعند الحنفية يخرج منه ربع العشر (2.5%) كل عام هجري.",
                "sources": ["قرارات المجامع الفقهية"],
            },
        ],
        "edges": [
            {"from": "issue", "to": "consensus", "label": "متفق عليه", "kind": "consensus"},
            {"from": "issue", "to": "cause", "label": "موضع النزاع", "kind": "rajih"},
            {"from": "cause", "to": "op_jumhur", "label": "القياس على المقتنيات", "kind": "rajih"},
            {"from": "cause", "to": "op_hanafi", "label": "بقاء الثمنية والعموم", "kind": "connected"},
            {"from": "cause", "to": "op_once", "label": "تخريج وسط", "kind": "defect"},
            {"from": "op_jumhur", "to": "ev_jumhur", "label": "يستدل بـ", "kind": "rajih"},
            {"from": "op_hanafi", "to": "ev_hanafi", "label": "يستدل بـ", "kind": "connected"},
            {"from": "ev_jumhur", "to": "disc_crit", "label": "يرجّحه", "kind": "rajih"},
            {"from": "ev_hanafi", "to": "disc_crit", "label": "مناقشة السند", "kind": "defect"},
            {"from": "disc_crit", "to": "thamara", "label": "المآل التطبيقي", "kind": "rajih"},
        ],
        "routes": [
            {
                "id": "rajih_route",
                "label": "مسار القول الراجح (الجمهور)",
                "desc": "تتبّع الاستدلال من منشأ الخلاف عبر مذهب الجمهور وأدلته حتى الترجيح والثمرة.",
                "nodes": ["issue", "cause", "op_jumhur", "ev_jumhur", "disc_crit", "thamara"],
            },
            {
                "id": "hanafi_route",
                "label": "مسار قول الحنفية ومناقشته",
                "desc": "تتبّع أدلة القول بالوجوب ووجه مناقشتها عند أئمة الحديث والفقه.",
                "nodes": ["issue", "cause", "op_hanafi", "ev_hanafi", "disc_crit", "thamara"],
            },
        ],
    },
    ensure_ascii=False,
)


# =============================================================================
# 2) القالب التفاعلي المستقل لمحرك SeeCode العربي (RTL · SVG · أوفلاين 100%)
# =============================================================================

SEECODE_SCHOLARLY_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl" data-theme="parchment">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{TITLE}} — المغني (SeeCode)</title>
<style>
  :root, [data-theme="parchment"] {
    --bg: #f6f2e8;
    --bg-grid: rgba(120, 96, 66, 0.08);
    --surface: rgba(255, 253, 248, 0.94);
    --surface-solid: #fffdf8;
    --ink: #1e2420;
    --muted: #5f6860;
    --border: rgba(54, 46, 34, 0.14);
    --accent: #9f2d20;
    --accent-soft: rgba(159, 45, 32, 0.10);
    --emerald: #0f6e56;
    --gold: #b57c16;
    --blue: #1e5799;
    --danger: #c0392b;
    --shadow: 0 10px 30px rgba(38, 30, 18, 0.10);
    --edge-default: #7b847e;
    --edge-active: #9f2d20;
    --font-ui: "Almarai", "Cairo", "SF Arabic", "Geeza Pro", "Segoe UI", Tahoma, sans-serif;
    --font-serif: "Amiri", "Traditional Arabic", "Geeza Pro", serif;
  }
  [data-theme="editorial"] {
    --bg: #f3f5f8;
    --bg-grid: rgba(30, 41, 59, 0.06);
    --surface: rgba(255, 255, 255, 0.95);
    --surface-solid: #ffffff;
    --ink: #0f172a;
    --muted: #64748b;
    --border: rgba(15, 23, 42, 0.12);
    --accent: #0f6e56;
    --accent-soft: rgba(15, 110, 86, 0.10);
    --edge-default: #94a3b8;
    --edge-active: #0f6e56;
  }
  [data-theme="night"] {
    --bg: #11161b;
    --bg-grid: rgba(148, 163, 184, 0.08);
    --surface: rgba(21, 28, 36, 0.94);
    --surface-solid: #182029;
    --ink: #edf2f7;
    --muted: #94a3b8;
    --border: rgba(148, 163, 184, 0.18);
    --accent: #e89b44;
    --accent-soft: rgba(232, 155, 68, 0.14);
    --emerald: #34d399;
    --gold: #f5b942;
    --blue: #60a5fa;
    --danger: #f87171;
    --edge-default: #64748b;
    --edge-active: #f5b942;
    --shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 100%; height: 100%; overflow: hidden;
    font-family: var(--font-ui); background: var(--bg); color: var(--ink);
  }
  .sc-app {
    display: flex; flex-direction: column; width: 100%; height: 100%;
    background-image:
      radial-gradient(var(--bg-grid) 1px, transparent 1px);
    background-size: 22px 22px;
  }
  /* --- الشريط العلوي التحريري --- */
  .sc-header {
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    padding: 8px 14px; background: var(--surface); border-bottom: 1px solid var(--border);
    backdrop-filter: blur(10px); z-index: 20; flex-wrap: wrap;
  }
  .sc-brand { display: flex; align-items: center; gap: 10px; min-width: 0; }
  .sc-badge {
    background: var(--accent); color: #fff; font-size: 10.5px; font-weight: 800;
    padding: 3px 9px; border-radius: 999px; white-space: nowrap;
  }
  .sc-title-wrap { min-width: 0; }
  .sc-title {
    font-family: var(--font-serif); font-size: 17px; font-weight: 700;
    line-height: 1.25; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 480px;
  }
  .sc-sub { font-size: 11px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 520px; }
  .sc-tools { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
  .sc-search {
    border: 1px solid var(--border); background: var(--surface-solid); color: var(--ink);
    border-radius: 8px; padding: 5px 9px; font-family: inherit; font-size: 11.5px; width: 155px;
    outline: none;
  }
  .sc-search:focus { border-color: var(--accent); }
  .sc-btn {
    border: 1px solid var(--border); background: var(--surface-solid); color: var(--ink);
    font-family: inherit; font-size: 11px; font-weight: 700;
    padding: 5px 9px; border-radius: 8px; cursor: pointer;
    display: inline-flex; align-items: center; gap: 4px; transition: all 0.15s;
  }
  .sc-btn:hover { border-color: var(--accent); color: var(--accent); }
  .sc-btn.active { background: var(--accent); color: #fff; border-color: var(--accent); }

  /* --- شريط العدسات والمسارات (Lens + Route Bar) --- */
  .sc-subbar {
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    padding: 6px 14px; background: var(--surface); border-bottom: 1px solid var(--border);
    z-index: 18; flex-wrap: wrap; font-size: 11px;
  }
  .sc-lenses, .sc-routes { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
  .sc-chip {
    border: 1px solid var(--border); background: var(--surface-solid); color: var(--ink);
    padding: 3px 9px; border-radius: 999px; font-family: inherit; font-size: 11px; font-weight: 700;
    cursor: pointer; transition: all 0.15s;
  }
  .sc-chip:hover { border-color: var(--accent); }
  .sc-chip.active { background: var(--accent); color: #fff; border-color: var(--accent); }
  .sc-stat-pill {
    font-size: 10.5px; color: var(--muted); background: var(--accent-soft);
    padding: 3px 9px; border-radius: 999px; font-weight: 700;
  }

  /* --- مساحة الرسم التفاعلية --- */
  .sc-main { position: relative; flex: 1; min-height: 0; overflow: hidden; }
  #scViewport { width: 100%; height: 100%; cursor: grab; user-select: none; }
  #scViewport:active { cursor: grabbing; }
  #scSvg { width: 100%; height: 100%; display: block; }

  /* عناصر SVG */
  .sc-node { cursor: pointer; transition: opacity 0.22s ease, filter 0.22s ease; }
  .sc-node.dimmed { opacity: 0.15; }
  .sc-node.highlighted .sc-node-box { stroke-width: 2.6; filter: drop-shadow(0 6px 14px rgba(159, 45, 32, 0.22)); }
  .sc-node.selected .sc-node-box { stroke-width: 3; stroke: var(--accent) !important; }
  .sc-edge-group { transition: opacity 0.22s ease; }
  .sc-edge-group.dimmed { opacity: 0.12; }
  .sc-edge-path { fill: none; stroke-linecap: round; transition: stroke 0.2s, stroke-width 0.2s; }
  .sc-edge-group.highlighted .sc-edge-path { stroke-width: 2.8 !important; }
  .sc-edge-flow {
    fill: none; stroke-dasharray: 8 10; stroke-linecap: round;
    animation: scDashFlow 1.15s linear infinite; pointer-events: none;
  }
  @keyframes scDashFlow { from { stroke-dashoffset: 36; } to { stroke-dashoffset: 0; } }

  /* --- بطاقة نص الحديث / خلاصة الحكم العلوية --- */
  .sc-verdict-banner {
    position: absolute; top: 10px; right: 12px; max-width: 440px; z-index: 12;
    background: var(--surface); border: 1px solid var(--border); border-right: 4px solid var(--accent);
    border-radius: 10px; padding: 8px 11px; box-shadow: var(--shadow); font-size: 11.5px; line-height: 1.55;
  }
  .sc-verdict-hadith {
    font-family: var(--font-serif); font-size: 13.5px; font-weight: 700; color: var(--ink); margin-bottom: 3px;
  }
  .sc-verdict-txt { color: var(--muted); font-size: 11px; }

  /* --- بطاقة التحقيق الجانبية (Focus Panel) --- */
  .sc-inspector {
    position: absolute; top: 10px; left: 12px; bottom: 54px; width: 295px; z-index: 15;
    background: var(--surface); border: 1px solid var(--border); border-radius: 13px;
    box-shadow: var(--shadow); backdrop-filter: blur(12px);
    display: flex; flex-direction: column; overflow: hidden;
    transform: translateX(-330px); opacity: 0; pointer-events: none;
    transition: transform 0.22s ease, opacity 0.2s ease;
  }
  .sc-inspector.open { transform: translateX(0); opacity: 1; pointer-events: auto; }
  .sc-insp-head {
    padding: 11px 13px; border-bottom: 1px solid var(--border);
    display: flex; align-items: flex-start; justify-content: space-between; gap: 8px;
  }
  .sc-insp-title { font-family: var(--font-serif); font-size: 17px; font-weight: 700; line-height: 1.25; }
  .sc-insp-sub { font-size: 11px; color: var(--muted); margin-top: 2px; }
  .sc-insp-close {
    border: 1px solid var(--border); background: var(--surface-solid); color: var(--ink);
    width: 24px; height: 24px; border-radius: 6px; cursor: pointer; font-weight: 800; flex-shrink: 0;
  }
  .sc-insp-body { padding: 11px 13px; overflow-y: auto; flex: 1; display: flex; flex-direction: column; gap: 10px; font-size: 12px; line-height: 1.65; }
  .sc-insp-tags { display: flex; flex-wrap: wrap; gap: 5px; }
  .sc-tag {
    font-size: 10.5px; font-weight: 800; padding: 2px 8px; border-radius: 999px;
    background: var(--accent-soft); color: var(--accent);
  }
  .sc-insp-sec-title { font-size: 10.5px; font-weight: 800; color: var(--muted); margin-bottom: 4px; }
  .sc-jump-list { display: flex; flex-wrap: wrap; gap: 5px; }
  .sc-jump-btn {
    border: 1px solid var(--border); background: var(--surface-solid); color: var(--ink);
    border-radius: 7px; padding: 3px 8px; font-family: inherit; font-size: 11px; font-weight: 700; cursor: pointer;
  }
  .sc-jump-btn:hover { border-color: var(--accent); color: var(--accent); }
  .sc-src-item {
    font-size: 11px; color: var(--muted); padding: 4px 8px;
    background: rgba(128, 128, 128, 0.07); border-radius: 6px; margin-bottom: 4px;
  }
  .sc-rawi-box {
    background: var(--accent-soft); border: 1px solid var(--border); border-right: 3px solid var(--accent);
    border-radius: 8px; padding: 7px 9px; font-size: 11.3px; line-height: 1.6;
  }
  .sc-rawi-quote {
    border: 1px solid var(--border); background: var(--surface-solid);
    border-radius: 7px; padding: 5px 8px; margin-bottom: 5px; font-size: 11px; line-height: 1.55;
  }
  .sc-rawi-quote strong { color: var(--accent); }
  .sc-rawi-quote small { display: block; color: var(--muted); font-size: 10px; margin-top: 2px; }
  .sc-live-btn {
    width: 100%; justify-content: center; padding: 7px 10px; font-size: 11.5px;
    background: var(--emerald); color: #fff; border-color: var(--emerald);
  }
  .sc-live-btn:hover { opacity: 0.92; color: #fff; border-color: var(--emerald); }
  .sc-live-btn:disabled { opacity: 0.6; cursor: wait; }
  /* --- لوحة مواضع الحديث (الكتاب · رقم الحديث · الجزء · الصفحة) --- */
  .sc-modal-backdrop {
    position: absolute; inset: 0; z-index: 30; background: rgba(15, 20, 18, 0.42);
    display: none; align-items: center; justify-content: center; padding: 18px;
    backdrop-filter: blur(4px);
  }
  .sc-modal-backdrop.open { display: flex; }
  .sc-modal-card {
    width: min(760px, 100%); max-height: 84%; background: var(--surface-solid);
    border: 1px solid var(--border); border-radius: 14px; box-shadow: var(--shadow);
    display: flex; flex-direction: column; overflow: hidden;
  }
  .sc-modal-head {
    padding: 11px 14px; border-bottom: 1px solid var(--border);
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
  }
  .sc-modal-body { padding: 12px 14px; overflow-y: auto; flex: 1; display: flex; flex-direction: column; gap: 8px; }
  .sc-loc-row {
    border: 1px solid var(--border); border-right: 3px solid var(--emerald);
    border-radius: 9px; padding: 8px 10px; background: var(--surface);
    display: flex; flex-direction: column; gap: 4px; font-size: 11.5px;
  }
  .sc-loc-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
  .sc-loc-badges { display: flex; gap: 5px; flex-wrap: wrap; }
  .sc-loc-excerpt { font-size: 11px; color: var(--muted); line-height: 1.6; border-top: 1px dashed var(--border); padding-top: 5px; margin-top: 3px; }

  /* --- شريط التشغيل التدريجي السفلي + المفتاح اللوني --- */
  .sc-footer {
    position: absolute; left: 12px; right: 12px; bottom: 10px; z-index: 14;
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    pointer-events: none; flex-wrap: wrap;
  }
  .sc-step-bar, .sc-legend, .sc-related-bar {
    pointer-events: auto; background: var(--surface); border: 1px solid var(--border);
    border-radius: 10px; padding: 5px 10px; box-shadow: var(--shadow);
    display: flex; align-items: center; gap: 7px; font-size: 11px; flex-wrap: wrap;
  }
  .sc-related-bar {
    border-right: 3px solid var(--gold); background: rgba(254, 247, 224, 0.94);
  }
  body[data-theme="dark"] .sc-related-bar { background: rgba(34, 42, 56, 0.95); }
  .sc-related-lbl { font-size: 10.5px; font-weight: 800; color: var(--gold); }
  .sc-related-btn {
    border: 1px solid var(--gold); background: var(--surface); color: var(--ink);
    border-radius: 999px; padding: 4px 10px; font-size: 11px; font-weight: 700;
    cursor: pointer; font-family: inherit; display: inline-flex; align-items: center; gap: 5px;
    transition: all 0.14s ease;
  }
  .sc-related-btn:hover { background: var(--gold); color: #fff; }
  .sc-related-badge {
    font-size: 9.5px; padding: 1px 6px; border-radius: 999px;
    background: rgba(181,124,22,0.14); color: var(--gold); font-weight: 800;
  }
  .sc-related-btn:hover .sc-related-badge { background: rgba(255,255,255,0.25); color: #fff; }
  .sc-step-caption { max-width: 340px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--ink); font-weight: 700; }
  .sc-leg-item { display: inline-flex; align-items: center; gap: 4px; font-size: 10.5px; color: var(--muted); font-weight: 700; }
  .sc-leg-dot { width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }
  @media (max-width: 780px) {
    .sc-verdict-banner { display: none; }
    .sc-inspector { width: calc(100% - 24px); }
    .sc-legend { display: none; }
  }
</style>
</head>
<body>
<div class="sc-app">
  <header class="sc-header">
    <div class="sc-brand">
      <span class="sc-badge" id="scModeBadge">SeeCode الشرعي</span>
      <div class="sc-title-wrap">
        <div class="sc-title" id="scTitle">{{TITLE}}</div>
        <div class="sc-sub" id="scSub">{{SUBTITLE}}</div>
      </div>
    </div>
    <div class="sc-tools">
      <input type="search" id="scSearch" class="sc-search" placeholder="🔎 ابحث عن راوٍ أو قول...">
      <button type="button" class="sc-btn" id="btnTakhrij" style="display:none;" title="عرض مواضع رواية الحديث: الكتاب، رقم الحديث، الجزء، والصفحة">📚 مواضع الحديث</button>
      <button type="button" class="sc-btn" id="btnDir" title="تبديل اتجاه التشجير (عمودي / أفقي يمين-ليسار)">⇅ اتجاه الشجرة</button>
      <button type="button" class="sc-btn" id="btnTheme" title="تبديل السمة اللونية">🎨 السمة</button>
      <button type="button" class="sc-btn" id="btnFit">⌖ توسيط</button>
      <button type="button" class="sc-btn" id="btnExportSvg" title="حفظ ملف SVG متجهي للرسائل العلمية والطباعة">⬇ SVG</button>
      <button type="button" class="sc-btn" id="btnExportPng" title="حفظ صورة PNG عالية الدقة">🖼 PNG</button>
    </div>
  </header>

  <div class="sc-subbar">
    <div class="sc-lenses" id="scLenses"></div>
    <div class="sc-routes" id="scRoutes"></div>
    <span class="sc-stat-pill" id="scStats"></span>
  </div>

  <main class="sc-main">
    <div class="sc-verdict-banner" id="scBanner" style="display:none;">
      <div class="sc-verdict-hadith" id="scHadith"></div>
      <div class="sc-verdict-txt" id="scVerdict"></div>
    </div>

    <aside class="sc-inspector" id="scInspector">
      <div class="sc-insp-head">
        <div>
          <div class="sc-insp-title" id="inspTitle"></div>
          <div class="sc-insp-sub" id="inspSub"></div>
        </div>
        <button type="button" class="sc-insp-close" id="inspClose" title="إغلاق">×</button>
      </div>
      <div class="sc-insp-body" id="inspBody"></div>
    </aside>

    <div id="scViewport">
      <svg id="scSvg" xmlns="http://www.w3.org/2000/svg"></svg>
    </div>

    <div class="sc-modal-backdrop" id="scTakhrijModal">
      <div class="sc-modal-card">
        <div class="sc-modal-head">
          <div>
            <div class="sc-insp-title" style="font-size:15.5px;">📚 مواضع رواية الحديث في كتب السنة (الكتاب · الرقم · الجزء · الصفحة)</div>
            <div class="sc-insp-sub" id="scTakhrijSub">موثّق مباشرة من مكتبة الشاملة</div>
          </div>
          <div style="display:flex;gap:6px;align-items:center;">
            <button type="button" class="sc-btn" id="btnRefreshTakhrij">🔄 تحديث حي من الشاملة</button>
            <button type="button" class="sc-insp-close" id="takhrijClose" title="إغلاق">×</button>
          </div>
        </div>
        <div class="sc-modal-body" id="scTakhrijBody"></div>
      </div>
    </div>

    <div class="sc-footer">
      <div class="sc-related-bar" id="scRelatedWordings" style="display:none;"></div>
      <div class="sc-step-bar">
        <button type="button" class="sc-btn active" id="btnPlayStep">▶ تشغيل المسار</button>
        <button type="button" class="sc-btn" id="btnPrevStep">السابق</button>
        <button type="button" class="sc-btn" id="btnNextStep">التالي</button>
        <span class="sc-step-caption" id="stepCaption">مرّر المؤشر على أي عقدة لتتبّع المسار أو انقر للتحقيق</span>
      </div>
      <div class="sc-legend" id="scLegend"></div>
    </div>
  </main>
</div>

<script type="application/json" id="seecode-spec">{{SEECODE_SPEC_JSON}}</script>
<script>
(function(){
  var spec = {};
  try {
    spec = JSON.parse((document.getElementById('seecode-spec') || {}).textContent || '{}');
  } catch (e) { spec = {}; }

  var mode = (spec.mode === 'fiqh') ? 'fiqh' : 'isnad';
  var dir = (spec.dir === 'RL' || spec.dir === 'LR') ? 'RL' : 'TB';
  var nodes = Array.isArray(spec.nodes) ? spec.nodes.slice() : [];
  var edges = Array.isArray(spec.edges) ? spec.edges.slice() : [];
  var routes = Array.isArray(spec.routes) ? spec.routes.slice() : [];

  // ترويسة الصفحة وبطاقة الحكم/المتن
  document.getElementById('scModeBadge').textContent = (mode === 'fiqh') ? 'تشجير الخلاف الفقهي · SeeCode' : 'مشجّر الأسانيد والمدار · SeeCode';
  if (spec.title) document.getElementById('scTitle').textContent = spec.title;
  if (spec.subtitle) document.getElementById('scSub').textContent = spec.subtitle;
  if (spec.hadith_text || spec.verdict_ar) {
    document.getElementById('scBanner').style.display = '';
    document.getElementById('scHadith').textContent = spec.hadith_text || '';
    document.getElementById('scVerdict').textContent = spec.verdict_ar || '';
  }

  // خرائط الألوان والأدوار العلمية لكل فن
  var ROLE_STYLES = {
    // أدوار الأسانيد
    prophet:    { fill: '#fef7e0', stroke: '#b57c16', badge: '#b57c16', label: 'النبي ﷺ' },
    sahabi:     { fill: '#e8f7f1', stroke: '#0f6e56', badge: '#0f6e56', label: 'صحابي' },
    madar:      { fill: '#fdf0ed', stroke: '#9f2d20', badge: '#9f2d20', label: 'مدار الإسناد' },
    thiqa:      { fill: '#edf7f2', stroke: '#1d7a5f', badge: '#1d7a5f', label: 'ثقة / ثبت' },
    saduq:      { fill: '#eef5fc', stroke: '#1e5799', badge: '#1e5799', label: 'صدوق / حسن' },
    weak:       { fill: '#fef2f2', stroke: '#c0392b', badge: '#c0392b', label: 'ضعيف / معلّ / مدلّس' },
    source:     { fill: '#f1f3f5', stroke: '#374151', badge: '#374151', label: 'مصنّف / مخرّج' },
    // أدوار الخلاف الفقهي
    issue:      { fill: '#fef7e0', stroke: '#b57c16', badge: '#b57c16', label: 'أصل المسألة' },
    consensus:  { fill: '#edf7f2', stroke: '#0f6e56', badge: '#0f6e56', label: 'محل الاتفاق' },
    cause:      { fill: '#fdf0ed', stroke: '#9f2d20', badge: '#9f2d20', label: 'منشأ الخلاف' },
    madhhab:    { fill: '#eef5fc', stroke: '#1e5799', badge: '#1e5799', label: 'قول ومذهب' },
    rajih:      { fill: '#e6f6ee', stroke: '#0d7a4e', badge: '#0d7a4e', label: 'القول الراجح / الثمرة' },
    evidence:   { fill: '#f7f4ec', stroke: '#7c5d2b', badge: '#7c5d2b', label: 'دليل وتعليل' },
    discussion: { fill: '#f4effa', stroke: '#6b3fa0', badge: '#6b3fa0', label: 'مناقشة وترجيح' }
  };

  function roleStyle(r) {
    return ROLE_STYLES[r] || { fill: '#ffffff', stroke: '#475569', badge: '#475569', label: r || 'عقدة' };
  }

  // بناء الفهارس والدرجات واكتشاف المدار تلقائيًا
  var nodeById = {};
  var outEdges = {}, inEdges = {};
  nodes.forEach(function(n, idx){
    if (!n.id) n.id = 'n_' + idx;
    nodeById[n.id] = n;
    outEdges[n.id] = [];
    inEdges[n.id] = [];
  });
  edges = edges.filter(function(e){ return e && nodeById[e.from] && nodeById[e.to] && e.from !== e.to; });
  edges.forEach(function(e, i){
    e._idx = i;
    outEdges[e.from].push(e);
    inEdges[e.to].push(e);
  });

  // حساب المدار تلقائيًا في الأسانيد (العقدة التي يلتقي/يتفرع منها >= 3 طرق غير المصادر والنبي)
  var madarCount = 0;
  nodes.forEach(function(n){
    n._inDeg = inEdges[n.id].length;
    n._outDeg = outEdges[n.id].length;
    if (mode === 'isnad' && (n.role === 'madar' || n.focal || (n._outDeg >= 3 && n.role !== 'prophet' && n.role !== 'source'))) {
      n._isMadar = true;
      madarCount++;
    } else if (mode === 'fiqh' && (n.role === 'cause' || n.role === 'rajih' || n.focal)) {
      n._isMadar = true;
    }
  });

  // حساب الطبقات الطوبولوجية تلقائيًا عند غيابها
  function assignLayers() {
    var hasAllExplicit = nodes.length > 0 && nodes.every(function(n){ return typeof n.layer === 'number'; });
    if (hasAllExplicit) {
      nodes.forEach(function(n){ n._layer = Math.max(0, Math.round(n.layer)); });
      return;
    }
    var memo = {};
    var visiting = {};
    function depthOf(id) {
      if (typeof nodeById[id].layer === 'number') return Math.max(0, Math.round(nodeById[id].layer));
      if (memo[id] != null) return memo[id];
      if (visiting[id]) return 0;
      visiting[id] = true;
      var best = 0;
      inEdges[id].forEach(function(e){
        best = Math.max(best, depthOf(e.from) + 1);
      });
      visiting[id] = false;
      memo[id] = best;
      return best;
    }
    nodes.forEach(function(n){ n._layer = depthOf(n.id); });
  }
  assignLayers();

  // قياس عرض النص العربي بأمان (مع تجاهل التشكيل)
  var measCanvas = document.createElement('canvas');
  var measCtx = measCanvas.getContext('2d');
  function measureAr(str, px, bold) {
    var clean = String(str || '').replace(/[\u064B-\u065F\u0670]/g, '');
    if (measCtx) {
      measCtx.font = (bold ? '700 ' : '500 ') + px + 'px "Almarai","Cairo","Geeza Pro",sans-serif';
      return measCtx.measureText(clean).width;
    }
    return clean.length * px * 0.56;
  }

  // تخطيط Sugiyama طبقي مع تقليل تقاطعات الأسهم (Barycenter 4 passes)
  var layoutW = 1200, layoutH = 800;
  function computeLayout() {
    var byLayer = {};
    var maxLayer = 0;
    nodes.forEach(function(n){
      var L = n._layer || 0;
      if (!byLayer[L]) byLayer[L] = [];
      byLayer[L].push(n);
      if (L > maxLayer) maxLayer = L;
      var w1 = measureAr(n.label || '', 14, true);
      var w2 = measureAr(n.sub || '', 11, false);
      n._w = Math.max(158, Math.min(258, Math.ceil(Math.max(w1, w2) + 42)));
      n._h = n.sub ? 66 : 50;
    });

    // تقليل التقاطعات بتوسط مواضع الآباء والأبناء
    for (var pass = 0; pass < 4; pass++) {
      for (var L = 1; L <= maxLayer; L++) {
        var row = byLayer[L] || [];
        var prev = byLayer[L - 1] || [];
        var prevPos = {};
        prev.forEach(function(pn, pi){ prevPos[pn.id] = pi; });
        row.forEach(function(rn, ri){
          var sum = 0, cnt = 0;
          inEdges[rn.id].forEach(function(e){
            if (prevPos[e.from] != null) { sum += prevPos[e.from]; cnt++; }
          });
          rn._bary = cnt ? (sum / cnt) : ri;
        });
        row.sort(function(a, b){ return a._bary - b._bary; });
      }
      for (var L2 = maxLayer - 1; L2 >= 0; L2--) {
        var row2 = byLayer[L2] || [];
        var nxt = byLayer[L2 + 1] || [];
        var nxtPos = {};
        nxt.forEach(function(nn, ni){ nxtPos[nn.id] = ni; });
        row2.forEach(function(rn, ri){
          var sum = 0, cnt = 0;
          outEdges[rn.id].forEach(function(e){
            if (nxtPos[e.to] != null) { sum += nxtPos[e.to]; cnt++; }
          });
          rn._bary = cnt ? (sum / cnt) : ri;
        });
        row2.sort(function(a, b){ return a._bary - b._bary; });
      }
    }

    var padX = 56, padY = 34;
    var gapSibling = 28;
    var gapLayer = (dir === 'TB') ? 56 : 86;

    if (dir === 'TB') {
      var rowWidths = [];
      var maxRowW = 0;
      for (var L3 = 0; L3 <= maxLayer; L3++) {
        var arr = byLayer[L3] || [];
        var rw = arr.reduce(function(acc, n){ return acc + n._w; }, 0) + Math.max(0, arr.length - 1) * gapSibling;
        rowWidths[L3] = rw;
        if (rw > maxRowW) maxRowW = rw;
      }
      var curY = padY;
      for (var L4 = 0; L4 <= maxLayer; L4++) {
        var arr2 = byLayer[L4] || [];
        var maxH = 66;
        var curX = padX + (maxRowW - rowWidths[L4]) / 2;
        arr2.forEach(function(n){
          n._x = curX;
          n._y = curY;
          curX += n._w + gapSibling;
          if (n._h > maxH) maxH = n._h;
        });
        curY += maxH + gapLayer;
      }
      layoutW = Math.max(820, maxRowW + padX * 2);
      layoutH = Math.max(580, curY + padY - gapLayer);
    } else {
      // تخطيط أفقي يمين-ليسار (RL): الجذر على اليمين والفروع تتجه يسارًا بترتيب عربي طبيعي
      var colHeights = [];
      var maxColH = 0;
      var colMaxW = [];
      for (var c = 0; c <= maxLayer; c++) {
        var carr = byLayer[c] || [];
        var ch = carr.reduce(function(acc, n){ return acc + n._h; }, 0) + Math.max(0, carr.length - 1) * 28;
        colHeights[c] = ch;
        if (ch > maxColH) maxColH = ch;
        colMaxW[c] = carr.reduce(function(m, n){ return Math.max(m, n._w); }, 180);
      }
      var totalW = colMaxW.reduce(function(a, b){ return a + b; }, 0) + maxLayer * gapLayer;
      var curRight = padX + totalW;
      for (var c2 = 0; c2 <= maxLayer; c2++) {
        var carr2 = byLayer[c2] || [];
        var colW = colMaxW[c2] || 180;
        var curY2 = padY + (maxColH - colHeights[c2]) / 2;
        carr2.forEach(function(n){
          n._x = curRight - n._w;
          n._y = curY2;
          curY2 += n._h + 28;
        });
        curRight -= (colW + gapLayer);
      }
      layoutW = Math.max(900, totalW + padX * 2);
      layoutH = Math.max(580, maxColH + padY * 2);
    }
  }

  // عناصر الرسم SVG
  var svg = document.getElementById('scSvg');
  var SVG_NS = 'http://www.w3.org/2000/svg';
  function elSvg(tag, attrs, parent) {
    var el = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function(k){ el.setAttribute(k, String(attrs[k])); });
    }
    if (parent) parent.appendChild(el);
    return el;
  }

  var rootG = null;
  var nodeEls = {}, edgeEls = {};
  var panX = 0, panY = 0, zoom = 1;
  var activeLens = 'all';
  var activeRoute = null;
  var selectedId = null;
  var hoveredId = null;
  var stepTimer = null;
  var stepIndex = -1;

  function applyTransform() {
    if (rootG) rootG.setAttribute('transform', 'translate(' + panX.toFixed(1) + ',' + panY.toFixed(1) + ') scale(' + zoom.toFixed(3) + ')');
  }

  function fitToView() {
    var vp = document.getElementById('scViewport');
    var vw = vp.clientWidth || 1000, vh = vp.clientHeight || 640;
    var padTop = 18;
    var padBot = 54;
    var availH = Math.max(240, vh - padTop - padBot);
    var availW = Math.max(320, vw - 48);
    zoom = Math.min(1.18, Math.max(0.42, Math.min(availW / layoutW, availH / layoutH)));
    panX = (vw - layoutW * zoom) / 2;
    panY = padTop + (availH - layoutH * zoom) / 2;
    applyTransform();
  }

  function renderDiagram() {
    computeLayout();
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    nodeEls = {}; edgeEls = {};

    var defs = elSvg('defs', null, svg);
    function addArrow(id, color) {
      var mk = elSvg('marker', {
        id: id, viewBox: '0 0 10 10', refX: '8.5', refY: '5',
        markerWidth: '7', markerHeight: '7', orient: 'auto-start-reverse'
      }, defs);
      elSvg('path', { d: 'M 0 1.2 L 9 5 L 0 8.8 z', fill: color }, mk);
    }
    addArrow('arr-default', '#7b847e');
    addArrow('arr-rajih', '#0f6e56');
    addArrow('arr-defect', '#c0392b');
    addArrow('arr-active', '#9f2d20');

    rootG = elSvg('g', { id: 'scRootG' }, svg);
    var edgesLayer = elSvg('g', { id: 'scEdgesLayer' }, rootG);
    var nodesLayer = elSvg('g', { id: 'scNodesLayer' }, rootG);

    // رسم الأسهم مع تسميات صيغ الأداء والعلاقات
    edges.forEach(function(e){
      var a = nodeById[e.from], b = nodeById[e.to];
      if (!a || !b) return;
      var x1, y1, x2, y2, dStr, lx, ly;
      if (dir === 'TB') {
        x1 = a._x + a._w / 2; y1 = a._y + a._h;
        x2 = b._x + b._w / 2; y2 = b._y;
        var dy = Math.max(28, Math.abs(y2 - y1) * 0.46);
        dStr = 'M ' + x1 + ' ' + y1 + ' C ' + x1 + ' ' + (y1 + dy) + ', ' + x2 + ' ' + (y2 - dy) + ', ' + x2 + ' ' + (y2 - 3);
        lx = (x1 + x2) / 2; ly = (y1 + y2) / 2;
      } else {
        x1 = a._x; y1 = a._y + a._h / 2;
        x2 = b._x + b._w; y2 = b._y + b._h / 2;
        var dx = Math.max(30, Math.abs(x1 - x2) * 0.46);
        dStr = 'M ' + x1 + ' ' + y1 + ' C ' + (x1 - dx) + ' ' + y1 + ', ' + (x2 + dx) + ' ' + y2 + ', ' + (x2 + 3) + ' ' + y2;
        lx = (x1 + x2) / 2; ly = (y1 + y2) / 2 - 6;
      }

      var isDefect = (e.kind === 'defect');
      var isRajih = (e.kind === 'rajih' || e.kind === 'consensus');
      var strokeCol = isDefect ? '#c0392b' : (isRajih ? '#0f6e56' : '#7b847e');
      var arrRef = isDefect ? 'url(#arr-defect)' : (isRajih ? 'url(#arr-rajih)' : 'url(#arr-default)');

      var eg = elSvg('g', { class: 'sc-edge-group', 'data-idx': e._idx }, edgesLayer);
      var pAttrs = {
        class: 'sc-edge-path',
        d: dStr,
        stroke: strokeCol,
        'stroke-width': isRajih ? '2.2' : '1.7',
        'marker-end': arrRef
      };
      if (isDefect) pAttrs['stroke-dasharray'] = '6 4';
      else if (e.kind === 'mutabaa') pAttrs['stroke-dasharray'] = '10 3';
      elSvg('path', pAttrs, eg);

      var flowPath = elSvg('path', {
        class: 'sc-edge-flow',
        d: dStr,
        stroke: isDefect ? '#ef4444' : '#d97706',
        'stroke-width': '2.4',
        opacity: '0'
      }, eg);

      if (e.label) {
        var lw = Math.max(46, Math.ceil(measureAr(e.label, 10, true) + 14));
        elSvg('rect', {
          x: lx - lw / 2, y: ly - 10, width: lw, height: 19, rx: 9,
          fill: 'var(--surface-solid)', stroke: strokeCol, 'stroke-width': '1', 'fill-opacity': '0.95'
        }, eg);
        var lt = elSvg('text', {
          x: lx, y: ly + 3, 'text-anchor': 'middle',
          fill: strokeCol, 'font-size': '10', 'font-weight': '700'
        }, eg);
        lt.textContent = e.label;
      }
      edgeEls[e._idx] = { g: eg, flow: flowPath, edge: e };
    });

    // رسم العقد (الرواة / المذاهب والأدلة)
    nodes.forEach(function(n){
      var st = roleStyle(n.role);
      var ng = elSvg('g', {
        class: 'sc-node',
        'data-id': n.id,
        transform: 'translate(' + n._x.toFixed(1) + ',' + n._y.toFixed(1) + ')'
      }, nodesLayer);

      // إطار العقدة مع شريط لوني جانبي يمين
      elSvg('rect', {
        class: 'sc-node-box',
        x: 0, y: 0, width: n._w, height: n._h, rx: 11,
        fill: st.fill, stroke: st.stroke, 'stroke-width': (n.focal || n._isMadar) ? '2.3' : '1.4'
      }, ng);
      elSvg('rect', {
        x: n._w - 6, y: 1, width: 5, height: n._h - 2, rx: 3, fill: st.badge
      }, ng);

      // شارة المدار أو الراجح العلوية
      if (n._isMadar || n.role === 'rajih' || n.role === 'madar' || n.role === 'weak') {
        var bTxt = (n.role === 'madar' || (mode === 'isnad' && n._isMadar))
          ? ('★ مدار · ' + (n._outDeg + n._inDeg) + ' صلات')
          : (n.role === 'rajih' ? '✓ الراجح' : (n.role === 'weak' ? '⚠ علّة' : '◆ محوري'));
        var bw = Math.max(54, Math.ceil(measureAr(bTxt, 9.5, true) + 14));
        elSvg('rect', {
          x: 8, y: -11, width: bw, height: 18, rx: 9, fill: st.badge
        }, ng);
        var bt = elSvg('text', {
          x: 8 + bw / 2, y: 1.5, 'text-anchor': 'middle',
          fill: '#ffffff', 'font-size': '9.5', 'font-weight': '800'
        }, ng);
        bt.textContent = bTxt;
      }

      var tMain = elSvg('text', {
        x: n._w / 2 - 2, y: n.sub ? 28 : (n._h / 2 + 5),
        'text-anchor': 'middle', fill: '#1b221e',
        'font-size': '13.5', 'font-weight': '800'
      }, ng);
      tMain.textContent = n.label || n.id;

      if (n.sub) {
        var tSub = elSvg('text', {
          x: n._w / 2 - 2, y: 48,
          'text-anchor': 'middle', fill: '#55605a',
          'font-size': '10.5', 'font-weight': '600'
        }, ng);
        tSub.textContent = n.sub;
      }

      ng.addEventListener('mouseenter', function(){ hoveredId = n.id; refreshHighlight(); });
      ng.addEventListener('mouseleave', function(){ hoveredId = null; refreshHighlight(); });
      ng.addEventListener('click', function(ev){
        ev.stopPropagation();
        selectNode(n.id);
      });
      nodeEls[n.id] = ng;
    });

    fitToView();
    refreshHighlight();
  }

  // خوارزمية BFS لتتبّع كامل المسار الصاعد والنازل من عقدة (Hover Trace)
  function traceSubgraph(startId) {
    var hitNodes = {}, hitEdges = {};
    if (!startId || !nodeById[startId]) return { nodes: hitNodes, edges: hitEdges };
    hitNodes[startId] = true;
    var qUp = [startId];
    while (qUp.length) {
      var cur = qUp.shift();
      (inEdges[cur] || []).forEach(function(e){
        hitEdges[e._idx] = true;
        if (!hitNodes[e.from]) { hitNodes[e.from] = true; qUp.push(e.from); }
      });
    }
    var qDn = [startId];
    while (qDn.length) {
      var cur2 = qDn.shift();
      (outEdges[cur2] || []).forEach(function(e){
        hitEdges[e._idx] = true;
        if (!hitNodes[e.to]) { hitNodes[e.to] = true; qDn.push(e.to); }
      });
    }
    return { nodes: hitNodes, edges: hitEdges };
  }

  function lensMatchesNode(n) {
    if (activeLens === 'all') return true;
    if (mode === 'isnad') {
      if (activeLens === 'madar') return n.role === 'prophet' || n.role === 'sahabi' || n.role === 'madar' || n.role === 'thiqa' || n.role === 'source' || n._isMadar;
      if (activeLens === 'defects') return n.role === 'weak' || (inEdges[n.id] || []).some(function(e){ return e.kind === 'defect'; }) || (outEdges[n.id] || []).some(function(e){ return e.kind === 'defect'; });
      if (activeLens === 'mutabaa') return (inEdges[n.id] || []).some(function(e){ return e.kind === 'mutabaa'; }) || (outEdges[n.id] || []).some(function(e){ return e.kind === 'mutabaa'; }) || n._isMadar;
    } else {
      if (activeLens === 'rajih') return n.role === 'issue' || n.role === 'cause' || n.role === 'rajih' || n.role === 'discussion' || n.role === 'evidence';
      if (activeLens === 'cause') return n.role === 'issue' || n.role === 'consensus' || n.role === 'cause';
      if (activeLens === 'evidence') return n.role === 'evidence' || n.role === 'discussion' || n.role === 'madhhab' || n.role === 'rajih';
    }
    return true;
  }

  function refreshHighlight() {
    var searchQ = (document.getElementById('scSearch').value || '').trim().toLowerCase();
    var focusNodes = null, focusEdges = null;

    if (hoveredId) {
      var tr = traceSubgraph(hoveredId);
      focusNodes = tr.nodes; focusEdges = tr.edges;
    } else if (activeRoute && Array.isArray(activeRoute.nodes)) {
      var lim = (stepIndex >= 0) ? Math.min(activeRoute.nodes.length, stepIndex + 1) : activeRoute.nodes.length;
      focusNodes = {}; focusEdges = {};
      for (var i = 0; i < lim; i++) focusNodes[activeRoute.nodes[i]] = true;
      edges.forEach(function(e){
        if (focusNodes[e.from] && focusNodes[e.to]) focusEdges[e._idx] = true;
      });
    } else if (selectedId) {
      var tr2 = traceSubgraph(selectedId);
      focusNodes = tr2.nodes; focusEdges = tr2.edges;
    } else if (searchQ) {
      focusNodes = {}; focusEdges = {};
      nodes.forEach(function(n){
        var hay = ((n.label || '') + ' ' + (n.sub || '') + ' ' + (n.detail_ar || '') + ' ' + (n.grade || '')).toLowerCase();
        if (hay.indexOf(searchQ) >= 0) focusNodes[n.id] = true;
      });
      edges.forEach(function(e){
        if (focusNodes[e.from] || focusNodes[e.to]) focusEdges[e._idx] = true;
      });
    } else if (activeLens !== 'all') {
      focusNodes = {}; focusEdges = {};
      nodes.forEach(function(n){ if (lensMatchesNode(n)) focusNodes[n.id] = true; });
      edges.forEach(function(e){
        if (focusNodes[e.from] && focusNodes[e.to]) focusEdges[e._idx] = true;
      });
    }

    nodes.forEach(function(n){
      var el = nodeEls[n.id];
      if (!el) return;
      var inFocus = !focusNodes || !!focusNodes[n.id];
      el.classList.toggle('dimmed', !inFocus);
      el.classList.toggle('highlighted', !!focusNodes && inFocus);
      el.classList.toggle('selected', selectedId === n.id);
    });

    edges.forEach(function(e){
      var obj = edgeEls[e._idx];
      if (!obj) return;
      var inFocus = !focusEdges || !!focusEdges[e._idx];
      obj.g.classList.toggle('dimmed', !inFocus);
      obj.g.classList.toggle('highlighted', !!focusEdges && inFocus);
      obj.flow.setAttribute('opacity', (!!focusEdges && inFocus) ? '0.92' : '0');
    });
  }

  // بطاقة التحقيق الجانبية (Focus Panel) + الربط الحي بأداة «ملف الراوي» ومواضع الرواية
  var liveRawiCache = {};
  var takhrijLocations = Array.isArray(spec.takhrij_locations) ? spec.takhrij_locations.slice() : [];

  function resolveApiBase() {
    try {
      if (window.location && /^https?:/.test(window.location.protocol)) {
        return window.location.origin;
      }
      if (document.referrer && /^https?:\/\//.test(document.referrer)) {
        return new URL(document.referrer).origin;
      }
    } catch (e) {}
    return '';
  }

  function cleanPrimaryHadithQuery(txt) {
    var s = String(txt || '').replace(/\s+/g, ' ').trim();
    if (!s) return '';
    // قصّ أي لفظ ثانٍ مضاف بعد "وفي لفظ:" أو "وبلفظ:" أو "وفي رواية:"
    s = s.split(/\s+(?:و)?(?:في\s+لفظ|بلفظ|في\s+رواية|أو\s+بلفظ)\s*[:«"]?/)[0].trim();
    var m = s.match(/«([^»]{6,220})»/);
    if (m && m[1]) s = m[1].trim();
    return s.replace(/^[«»"'\(\)\[\]،؛:\.\s]+|[«»"'\(\)\[\]،؛:\.\s]+$/g, '').trim();
  }

  var primaryHadithQuery = cleanPrimaryHadithQuery(spec.exact_hadith_query || spec.hadith_text || spec.title || '');
  var activeModalQuery = primaryHadithQuery;
  var activeModalTitle = '';
  var activeModalNote = '';
  var activeModalIsRelated = false;

  function renderTakhrijModal(locsOverride, headingOverride, noteOverride, isRelated) {
    var box = document.getElementById('scTakhrijBody');
    var sub = document.getElementById('scTakhrijSub');
    if (!box) return;
    var locs = Array.isArray(locsOverride) ? locsOverride : takhrijLocations;
    activeModalIsRelated = !!isRelated;
    activeModalTitle = headingOverride || primaryHadithQuery || spec.hadith_text || spec.title || 'مواضع الحديث';
    activeModalNote = noteOverride || '';
    box.innerHTML = '';
    if (sub) {
      sub.textContent = '«' + activeModalTitle + '» — ' + locs.length + ' مخرّجًا بهذا اللفظ';
    }
    if (activeModalNote) {
      var noteEl = document.createElement('div');
      noteEl.className = 'sc-rawi-box';
      noteEl.textContent = activeModalNote;
      box.appendChild(noteEl);
    }
    if (activeModalIsRelated && activeModalQuery) {
      var actRow = document.createElement('div');
      actRow.style.cssText = 'display:flex;gap:8px;align-items:center;flex-wrap:wrap;';
      var btnTree = document.createElement('button');
      btnTree.type = 'button';
      btnTree.className = 'sc-btn active';
      btnTree.textContent = '🌿 رسم مشجّر إسناد مستقل للفظ «' + activeModalQuery + '»';
      btnTree.addEventListener('click', function(){
        var promptTxt = 'ارسم طرق حديث («' + activeModalQuery + '») بهذا اللفظ بعينه';
        try {
          const hostFrame = (typeof parent !== 'undefined' && parent && parent !== window) ? parent : null;
          if (hostFrame && typeof hostFrame.postMessage === 'function') {
            hostFrame.postMessage({ type: 'almoghni-seecode-prompt', prompt: promptTxt }, '*');
          }
        } catch (e) {}
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(promptTxt).catch(function(){});
        }
        btnTree.textContent = '✓ تم إرسال/نسخ أمر تشجير هذا اللفظ';
      });
      actRow.appendChild(btnTree);
      box.appendChild(actRow);
    }
    if (!locs.length) {
      var emptyDiv = document.createElement('div');
      emptyDiv.className = 'sc-src-item';
      emptyDiv.textContent = 'لا توجد مواضع محفوظة بعد لهذا اللفظ — اضغط «🔄 تحديث حي من الشاملة» لجلب مواضع الرواية بأرقام الأحاديث والأجزاء والصفحات.';
      box.appendChild(emptyDiv);
      return;
    }
    locs.forEach(function(loc){
      var row = document.createElement('div');
      row.className = 'sc-loc-row';
      var top = document.createElement('div');
      top.className = 'sc-loc-top';
      var titleEl = document.createElement('strong');
      titleEl.textContent = (loc.famous ? loc.famous + ' — ' : '') + (loc.title || loc.work || '');
      top.appendChild(titleEl);
      var badges = document.createElement('div');
      badges.className = 'sc-loc-badges';
      function addB(txt, bg, col) {
        if (!txt) return;
        var sp = document.createElement('span');
        sp.className = 'sc-tag';
        sp.textContent = txt;
        if (bg) sp.style.background = bg;
        if (col) sp.style.color = col;
        badges.appendChild(sp);
      }
      if (loc.hadith_number != null && String(loc.hadith_number).trim()) addB('ح: ' + loc.hadith_number, '#edf7f2', '#0f6e56');
      if (loc.part && String(loc.part).toLowerCase() !== 'null') addB('ج ' + loc.part, '#eef5fc', '#1e5799');
      if (loc.page != null && String(loc.page).trim()) addB('ص ' + loc.page, '#fef7e0', '#b57c16');
      if (loc.tier) addB(loc.tier);
      top.appendChild(badges);
      row.appendChild(top);
      if (loc.isnad_excerpt) {
        var ex = document.createElement('div');
        ex.className = 'sc-loc-excerpt';
        ex.textContent = loc.isnad_excerpt;
        row.appendChild(ex);
      }
      box.appendChild(row);
    });
  }

  function fetchTakhrijLive(qHadith, onDone) {
    var apiBase = resolveApiBase();
    var btnRefTk = document.getElementById('btnRefreshTakhrij');
    var sub = document.getElementById('scTakhrijSub');
    if (!apiBase || !qHadith) {
      if (sub) sub.textContent = 'التحديث الحي متاح عند فتح المشجّر داخل تطبيق «المغني».';
      if (onDone) onDone([]);
      return;
    }
    if (btnRefTk) {
      btnRefTk.disabled = true;
      btnRefTk.textContent = '⏳ جارٍ الجلب من الشاملة...';
    }
    fetch(apiBase + '/api/hadith-isnad-dossier?hadith=' + encodeURIComponent(qHadith) + '&max_books=14&max_narrators=4')
      .then(function(r){ return r.json(); })
      .then(function(data){
        var locs = (data && Array.isArray(data.takhrij_locations)) ? data.takhrij_locations : [];
        if (onDone) onDone(locs);
      })
      .catch(function(){ if (onDone) onDone([]); })
      .finally(function(){
        if (btnRefTk) {
          btnRefTk.disabled = false;
          btnRefTk.textContent = '🔄 تحديث حي من الشاملة';
        }
      });
  }

  if (mode === 'isnad') {
    var btnTk = document.getElementById('btnTakhrij');
    var tkModal = document.getElementById('scTakhrijModal');
    if (btnTk && tkModal) {
      btnTk.style.display = '';
      btnTk.addEventListener('click', function(){
        activeModalQuery = primaryHadithQuery;
        renderTakhrijModal(takhrijLocations, primaryHadithQuery, '', false);
        tkModal.classList.add('open');
      });
      document.getElementById('takhrijClose').addEventListener('click', function(){ tkModal.classList.remove('open'); });
      tkModal.addEventListener('click', function(ev){ if (ev.target === tkModal) tkModal.classList.remove('open'); });
      var btnRefTk = document.getElementById('btnRefreshTakhrij');
      if (btnRefTk) {
        btnRefTk.addEventListener('click', function(){
          var qNow = cleanPrimaryHadithQuery(activeModalQuery || primaryHadithQuery);
          fetchTakhrijLive(qNow, function(locs){
            if (!activeModalIsRelated && locs.length) {
              takhrijLocations = locs;
            }
            renderTakhrijModal(locs, activeModalTitle || qNow, activeModalNote, activeModalIsRelated);
          });
        });
      }
    }

    // أزرار الألفاظ البديلة / أصول المعنى في الصحيحين (أسفل المشجّر)
    var relList = Array.isArray(spec.related_wordings) ? spec.related_wordings.slice() : [];
    // استخلاص تلقائي احتياطي إن ورد في verdict_ar أو hadith_text لفظ ثانٍ داخل «...» ولم يُفصل في related_wordings
    if (!relList.length) {
      var comb = String(spec.hadith_text || '') + ' ' + String(spec.verdict_ar || '');
      var reAlt = /(?:بلفظ|في\s+لفظ)\s*[:]*\s*«([^»]{8,120})»/g;
      var mAlt;
      while ((mAlt = reAlt.exec(comb)) !== null) {
        var altQ = cleanPrimaryHadithQuery(mAlt[1]);
        if (altQ && altQ !== primaryHadithQuery && !relList.some(function(x){ return x.hadith_query === altQ; })) {
          relList.push({
            title: altQ,
            badge: (comb.indexOf('الصحيحين') >= 0 ? 'أصل معناه في الصحيحين' : 'لفظ مغاير'),
            hadith_query: altQ,
            note: 'لفظٌ مستقلّ عن اللفظ المشجَّر أعلاه؛ اضغط لاستعراض مواضع روايته وإسناده المستقل في الشاملة.'
          });
        }
      }
    }
    var relBar = document.getElementById('scRelatedWordings');
    if (relBar && relList.length) {
      relBar.style.display = 'flex';
      var lbl = document.createElement('span');
      lbl.className = 'sc-related-lbl';
      lbl.textContent = '🔀 ألفاظ أخرى بمعناه:';
      relBar.appendChild(lbl);
      relList.slice(0, 4).forEach(function(rw){
        var qAlt = cleanPrimaryHadithQuery(rw.hadith_query || rw.title || '');
        if (!qAlt) return;
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'sc-related-btn';
        b.innerHTML = '<span>حديث «' + qAlt.replace(/</g, '&lt;') + '»</span>' +
          (rw.badge ? '<span class="sc-related-badge">' + String(rw.badge).replace(/</g, '&lt;') + '</span>' : '');
        b.addEventListener('click', function(){
          activeModalQuery = qAlt;
          var cachedLocs = Array.isArray(rw.locations) ? rw.locations : [];
          renderTakhrijModal(cachedLocs, qAlt, rw.note || '', true);
          if (tkModal) tkModal.classList.add('open');
          if (!cachedLocs.length) {
            fetchTakhrijLive(qAlt, function(locs){
              rw.locations = locs;
              renderTakhrijModal(locs, qAlt, rw.note || '', true);
            });
          }
        });
        relBar.appendChild(b);
      });
    }
  }

  function renderLiveRawiSection(container, prof) {
    if (!prof || !prof.found) {
      var empty = document.createElement('div');
      empty.className = 'sc-src-item';
      empty.textContent = 'لم يُعثر على ترجمة مرقّمة مطابقة بدقة لهذا الاسم في الأمهات الممسوحة.';
      container.appendChild(empty);
      return;
    }
    var c = prof.card || {};
    var box = document.createElement('div');
    box.className = 'sc-rawi-box';
    var lines = [];
    if (c.full_name) lines.push('الاسم الكامل: ' + c.full_name);
    if (c.tabaqah) lines.push('الطبقة: ' + c.tabaqah + (c.taqrib_number ? ' (تقريب: ت ' + c.taqrib_number + ')' : ''));
    if (c.death_text) lines.push('الوفاة: ' + c.death_text);
    if (c.taqrib_summary) lines.push('خلاصة التقريب: ' + c.taqrib_summary);
    if (c.tahrir_verdict) lines.push('تحرير التقريب (بشار وشعيب): ' + c.tahrir_verdict);
    if (c.tadlis_info) lines.push('التدليس: ' + c.tadlis_info);
    if (Array.isArray(c.kuttub_names) && c.kuttub_names.length) lines.push('من أخرج له: ' + c.kuttub_names.join(' · '));
    box.innerHTML = lines.map(function(l){ return '<div>' + l.replace(/</g, '&lt;') + '</div>'; }).join('');
    container.appendChild(box);

    if (Array.isArray(prof.jarh_tadil_quotes) && prof.jarh_tadil_quotes.length) {
      var secQ = document.createElement('div');
      secQ.innerHTML = '<div class="sc-insp-sec-title">أقوال أئمة الجرح والتعديل (مرتّبة بالوفاة):</div>';
      prof.jarh_tadil_quotes.slice(0, 6).forEach(function(q){
        var qd = document.createElement('div');
        qd.className = 'sc-rawi-quote';
        qd.innerHTML = '<strong>' + (q.critic || '') + (q.critic_death && q.critic_death < 999 ? ' (ت ' + q.critic_death + 'هـ)' : '') + ':</strong> «' + (q.quote || '').replace(/</g, '&lt;') + '»<small>📚 ' + (q.source || '').replace(/</g, '&lt;') + '</small>';
        secQ.appendChild(qd);
      });
      container.appendChild(secQ);
    }

    if (Array.isArray(prof.bio_sources) && prof.bio_sources.length) {
      var secB = document.createElement('div');
      secB.innerHTML = '<div class="sc-insp-sec-title">مصادر ترجمة الراوي في أمهات كتب الرجال (' + prof.bio_sources.length + '):</div>';
      prof.bio_sources.forEach(function(bs){
        var det = document.createElement('details');
        det.className = 'sc-src-item';
        det.style.cursor = 'pointer';
        var sum = document.createElement('summary');
        sum.style.fontWeight = '700';
        sum.textContent = '📖 ' + (bs.citation || bs.book_title || '');
        det.appendChild(sum);
        if (bs.excerpt) {
          var pEx = document.createElement('div');
          pEx.style.marginTop = '5px';
          pEx.style.lineHeight = '1.65';
          pEx.style.color = 'var(--ink)';
          pEx.textContent = bs.excerpt;
          det.appendChild(pEx);
        }
        secB.appendChild(det);
      });
      container.appendChild(secB);
    }
  }

  function selectNode(id) {
    selectedId = id;
    var n = nodeById[id];
    var insp = document.getElementById('scInspector');
    if (!n) { insp.classList.remove('open'); refreshHighlight(); return; }
    var st = roleStyle(n.role);
    document.getElementById('inspTitle').textContent = n.label || n.id;
    document.getElementById('inspSub').textContent = n.sub || st.label;

    var body = document.getElementById('inspBody');
    body.innerHTML = '';

    var tags = document.createElement('div');
    tags.className = 'sc-insp-tags';
    function addTag(txt, bg, col) {
      if (!txt) return;
      var sp = document.createElement('span');
      sp.className = 'sc-tag';
      sp.textContent = txt;
      if (bg) sp.style.background = bg;
      if (col) sp.style.color = col;
      tags.appendChild(sp);
    }
    addTag(n.grade || st.label, st.fill, st.stroke);
    if (n.tabaqah) addTag(n.tabaqah, '#eef5fc', '#1e5799');
    if (n.death) addTag('الوفاة: ' + n.death);
    if (n._isMadar && mode === 'isnad') addTag('★ مدار الإسناد (' + (n._inDeg + n._outDeg) + ' صلات)');
    if (Array.isArray(n.kuttub) && n.kuttub.length) addTag('أخرج له: ' + n.kuttub.join('، '), '#edf7f2', '#0f6e56');
    addTag('طبقة ' + ((n._layer || 0) + 1));
    body.appendChild(tags);

    if (n.tahrir || n.tadlis) {
      var rbox = document.createElement('div');
      rbox.className = 'sc-rawi-box';
      if (n.tahrir) {
        var d1 = document.createElement('div');
        d1.textContent = n.tahrir;
        rbox.appendChild(d1);
      }
      if (n.tadlis) {
        var d2 = document.createElement('div');
        d2.style.marginTop = '4px';
        d2.textContent = '⚠ التدليس: ' + n.tadlis;
        rbox.appendChild(d2);
      }
      body.appendChild(rbox);
    }

    if (n.detail_ar) {
      var p = document.createElement('p');
      p.textContent = n.detail_ar;
      body.appendChild(p);
    }

    // زر الجلب الحي لملف الراوي الكامل من مكتبة الشاملة (في وضع الأسانيد لعقد الرواة)
    if (mode === 'isnad' && n.role !== 'prophet' && n.role !== 'source') {
      var liveWrap = document.createElement('div');
      liveWrap.style.display = 'flex';
      liveWrap.style.flexDirection = 'column';
      liveWrap.style.gap = '7px';
      var btnLive = document.createElement('button');
      btnLive.type = 'button';
      btnLive.id = 'btnFetchRawi';
      btnLive.className = 'sc-btn sc-live-btn';
      btnLive.textContent = '🔍 فتح ملف الراوي الكامل من أمهات كتب الرجال';
      liveWrap.appendChild(btnLive);
      var liveOut = document.createElement('div');
      liveOut.style.display = 'flex';
      liveOut.style.flexDirection = 'column';
      liveOut.style.gap = '7px';
      liveWrap.appendChild(liveOut);
      body.appendChild(liveWrap);

      if (liveRawiCache[n.label]) {
        btnLive.textContent = '✓ ملف الراوي الموثّق من الشاملة (محدَّث)';
        renderLiveRawiSection(liveOut, liveRawiCache[n.label]);
      }
      btnLive.addEventListener('click', function(){
        var apiBase = resolveApiBase();
        if (!apiBase) {
          liveOut.innerHTML = '<div class="sc-src-item">هذه النسخة مفتوحة كملف HTML مستقل خارج التطبيق — افتحها داخل «المغني» لجلب كامل نصوص التراجم حيًّا من الشاملة.</div>';
          return;
        }
        btnLive.disabled = true;
        btnLive.textContent = '⏳ جارٍ فحص أمهات كتب الرجال...';
        liveOut.innerHTML = '';
        fetch(apiBase + '/api/rawi-profile?name=' + encodeURIComponent(n.label || '') + '&include_full_bios=true&max_sources=10')
          .then(function(r){ return r.json(); })
          .then(function(prof){
            liveRawiCache[n.label] = prof;
            renderLiveRawiSection(liveOut, prof);
            btnLive.textContent = '✓ تم جلب ملف الراوي (' + (prof.sources_count || 0) + ' مصدرًا · ' + (prof.elapsed_sec || 0) + 'ث)';
          })
          .catch(function(){
            liveOut.innerHTML = '<div class="sc-src-item">تعذر الاتصال بخادم المغني المحلي لجلب ملف الراوي.</div>';
            btnLive.textContent = '🔍 فتح ملف الراوي الكامل من أمهات كتب الرجال';
          })
          .finally(function(){ btnLive.disabled = false; });
      });
    }

    // مواضع الرواية المطابقة لعقدة المخرّج (مثل صحيح البخاري / مسلم / السنن الأربعة)
    if (mode === 'isnad' && n.role === 'source' && takhrijLocations.length) {
      var lbl = (n.label || '');
      var matchedLocs = takhrijLocations.filter(function(loc){
        var fam = loc.famous || '';
        return (fam && lbl.indexOf(fam) >= 0) || (lbl.indexOf('السنن') >= 0 && loc.tier === 'الكتب الستة') || (lbl.indexOf('المسند') >= 0 && fam === 'أحمد');
      });
      if (!matchedLocs.length) matchedLocs = takhrijLocations.slice(0, 4);
      var secLoc = document.createElement('div');
      secLoc.innerHTML = '<div class="sc-insp-sec-title">📖 مواضع الرواية (الكتاب · رقم الحديث · الجزء · الصفحة):</div>';
      matchedLocs.forEach(function(loc){
        var d = document.createElement('div');
        d.className = 'sc-rawi-quote';
        d.innerHTML = '<strong>' + (loc.title || loc.famous || '') + '</strong>'
          + '<small>' + (loc.hadith_number != null ? 'رقم الحديث: ' + loc.hadith_number + ' · ' : '')
          + (loc.part ? 'الجزء: ' + loc.part + ' · ' : '')
          + (loc.page != null ? 'الصفحة: ' + loc.page : '') + '</small>';
        secLoc.appendChild(d);
      });
      body.appendChild(secLoc);
    }

    if (Array.isArray(n.jarh_quotes) && n.jarh_quotes.length) {
      var secJQ = document.createElement('div');
      secJQ.innerHTML = '<div class="sc-insp-sec-title">أقوال أئمة الجرح والتعديل:</div>';
      n.jarh_quotes.forEach(function(q){
        var qd = document.createElement('div');
        qd.className = 'sc-rawi-quote';
        qd.innerHTML = '<strong>' + (q.critic || '') + ':</strong> «' + (q.quote || '').replace(/</g, '&lt;') + '»' + (q.source ? '<small>📚 ' + q.source.replace(/</g, '&lt;') + '</small>' : '');
        secJQ.appendChild(qd);
      });
      body.appendChild(secJQ);
    }

    var parents = (inEdges[id] || []).map(function(e){ return { node: nodeById[e.from], label: e.label }; }).filter(function(x){ return x.node; });
    if (parents.length) {
      var secP = document.createElement('div');
      secP.innerHTML = '<div class="sc-insp-sec-title">' + (mode === 'isnad' ? 'الشيوخ / الرواة الأعلى:' : 'الأصل / المتفرّع عنه:') + '</div>';
      var listP = document.createElement('div'); listP.className = 'sc-jump-list';
      parents.forEach(function(item){
        var b = document.createElement('button');
        b.type = 'button'; b.className = 'sc-jump-btn';
        b.textContent = item.node.label + (item.label ? ' (' + item.label + ')' : '');
        b.addEventListener('click', function(){ selectNode(item.node.id); });
        listP.appendChild(b);
      });
      secP.appendChild(listP);
      body.appendChild(secP);
    }

    var children = (outEdges[id] || []).map(function(e){ return { node: nodeById[e.to], label: e.label }; }).filter(function(x){ return x.node; });
    if (children.length) {
      var secC = document.createElement('div');
      secC.innerHTML = '<div class="sc-insp-sec-title">' + (mode === 'isnad' ? 'التلاميذ / المخارج الأدنى:' : 'الفروع / الأدلة والمآلات:') + '</div>';
      var listC = document.createElement('div'); listC.className = 'sc-jump-list';
      children.forEach(function(item){
        var b = document.createElement('button');
        b.type = 'button'; b.className = 'sc-jump-btn';
        b.textContent = item.node.label + (item.label ? ' (' + item.label + ')' : '');
        b.addEventListener('click', function(){ selectNode(item.node.id); });
        listC.appendChild(b);
      });
      secC.appendChild(listC);
      body.appendChild(secC);
    }

    if (Array.isArray(n.bio_sources) && n.bio_sources.length) {
      var secBS = document.createElement('div');
      secBS.innerHTML = '<div class="sc-insp-sec-title">مصادر الترجمة في أمهات كتب الرجال:</div>';
      n.bio_sources.forEach(function(src){
        var d = document.createElement('div');
        d.className = 'sc-src-item';
        d.textContent = '📖 ' + src;
        secBS.appendChild(d);
      });
      body.appendChild(secBS);
    }

    if (Array.isArray(n.sources) && n.sources.length) {
      var secS = document.createElement('div');
      secS.innerHTML = '<div class="sc-insp-sec-title">التوثيق والمصادر:</div>';
      n.sources.forEach(function(src){
        var d = document.createElement('div');
        d.className = 'sc-src-item';
        d.textContent = '📚 ' + src;
        secS.appendChild(d);
      });
      body.appendChild(secS);
    }

    insp.classList.add('open');
    refreshHighlight();
  }

  document.getElementById('inspClose').addEventListener('click', function(){
    selectedId = null;
    document.getElementById('scInspector').classList.remove('open');
    refreshHighlight();
  });

  // بناء شريط العدسات (Lenses)
  var lensDefs = (mode === 'isnad')
    ? [
        { id: 'all', label: 'الكل' },
        { id: 'madar', label: '★ المدار والطرق المتصلة' },
        { id: 'mutabaa', label: 'المتابعات والشواهد' },
        { id: 'defects', label: '⚠ مواضع العلل والانقطاع' }
      ]
    : [
        { id: 'all', label: 'الكل' },
        { id: 'rajih', label: '✓ مسار القول الراجح' },
        { id: 'cause', label: '◆ محل الاتفاق ومنشأ الخلاف' },
        { id: 'evidence', label: 'الأدلة والمناقشات' }
      ];
  var lensesEl = document.getElementById('scLenses');
  lensDefs.forEach(function(ld){
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'sc-chip' + (ld.id === 'all' ? ' active' : '');
    b.textContent = ld.label;
    b.addEventListener('click', function(){
      stopStepPlayback();
      activeRoute = null;
      activeLens = ld.id;
      lensesEl.querySelectorAll('.sc-chip').forEach(function(x){ x.classList.toggle('active', x === b); });
      document.getElementById('scRoutes').querySelectorAll('.sc-chip').forEach(function(x){ x.classList.remove('active'); });
      refreshHighlight();
    });
    lensesEl.appendChild(b);
  });

  // بناء أزرار المسارات المحفوظة (Route Journeys)
  if (!routes.length && nodes.length) {
    routes.push({
      id: 'auto_all',
      label: mode === 'isnad' ? 'تتبّع طبقات السند' : 'تتبّع تشجير المسألة',
      desc: 'عرض تدريجي للعقد حسب الطبقات.',
      nodes: nodes.slice().sort(function(a, b){ return (a._layer || 0) - (b._layer || 0); }).map(function(n){ return n.id; })
    });
  }
  var routesEl = document.getElementById('scRoutes');
  routes.forEach(function(rt){
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'sc-chip';
    b.textContent = '▶ ' + (rt.label || rt.id);
    b.addEventListener('click', function(){
      stopStepPlayback();
      activeRoute = rt;
      stepIndex = rt.nodes.length - 1;
      routesEl.querySelectorAll('.sc-chip').forEach(function(x){ x.classList.toggle('active', x === b); });
      document.getElementById('stepCaption').textContent = (rt.label || '') + (rt.desc ? ' — ' + rt.desc : '');
      refreshHighlight();
    });
    routesEl.appendChild(b);
  });

  // إحصاءات ومفتاح لوني
  document.getElementById('scStats').textContent =
    nodes.length + (mode === 'isnad' ? ' راوٍ/مخرج' : ' عقدة فقهية') + ' · ' + edges.length + ' صلة' +
    (mode === 'isnad' && madarCount ? (' · ' + madarCount + ' مدار') : '');

  var legendKeys = (mode === 'isnad')
    ? ['prophet', 'sahabi', 'madar', 'thiqa', 'weak', 'source']
    : ['issue', 'consensus', 'cause', 'madhhab', 'rajih', 'evidence'];
  var legendEl = document.getElementById('scLegend');
  legendKeys.forEach(function(k){
    var st = roleStyle(k);
    var sp = document.createElement('span');
    sp.className = 'sc-leg-item';
    sp.innerHTML = '<span class="sc-leg-dot" style="background:' + st.badge + '"></span><span>' + st.label + '</span>';
    legendEl.appendChild(sp);
  });

  // التشغيل التدريجي خطوةً بخطوة (Step Playback)
  function stopStepPlayback() {
    if (stepTimer) { clearInterval(stepTimer); stepTimer = null; }
    document.getElementById('btnPlayStep').textContent = '▶ تشغيل المسار';
  }
  function updateStepView() {
    if (!activeRoute) activeRoute = routes[0];
    if (!activeRoute || !activeRoute.nodes.length) return;
    stepIndex = Math.max(0, Math.min(activeRoute.nodes.length - 1, stepIndex));
    var curNode = nodeById[activeRoute.nodes[stepIndex]];
    document.getElementById('stepCaption').textContent =
      'خطوة ' + (stepIndex + 1) + '/' + activeRoute.nodes.length + ': ' + (curNode ? curNode.label : '');
    refreshHighlight();
  }
  document.getElementById('btnPlayStep').addEventListener('click', function(){
    if (stepTimer) { stopStepPlayback(); return; }
    if (!activeRoute) activeRoute = routes[0];
    if (!activeRoute || !activeRoute.nodes.length) return;
    stepIndex = 0;
    updateStepView();
    document.getElementById('btnPlayStep').textContent = '⏸ إيقاف';
    stepTimer = setInterval(function(){
      stepIndex++;
      if (stepIndex >= activeRoute.nodes.length) {
        stopStepPlayback();
        return;
      }
      updateStepView();
    }, 1050);
  });
  document.getElementById('btnNextStep').addEventListener('click', function(){
    stopStepPlayback();
    if (!activeRoute) activeRoute = routes[0];
    stepIndex = (stepIndex < 0) ? 0 : Math.min(activeRoute.nodes.length - 1, stepIndex + 1);
    updateStepView();
  });
  document.getElementById('btnPrevStep').addEventListener('click', function(){
    stopStepPlayback();
    if (!activeRoute) activeRoute = routes[0];
    stepIndex = Math.max(0, stepIndex - 1);
    updateStepView();
  });

  // السحب والتكبير (Pan & Zoom)
  var vpEl = document.getElementById('scViewport');
  var dragging = false, sx = 0, sy = 0;
  vpEl.addEventListener('pointerdown', function(ev){
    if (ev.target && ev.target.closest && ev.target.closest('.sc-node')) return;
    dragging = true; sx = ev.clientX - panX; sy = ev.clientY - panY;
  });
  window.addEventListener('pointermove', function(ev){
    if (!dragging) return;
    panX = ev.clientX - sx; panY = ev.clientY - sy;
    applyTransform();
  });
  window.addEventListener('pointerup', function(){ dragging = false; });
  vpEl.addEventListener('wheel', function(ev){
    ev.preventDefault();
    var rect = vpEl.getBoundingClientRect();
    var mx = ev.clientX - rect.left, my = ev.clientY - rect.top;
    var factor = ev.deltaY < 0 ? 1.12 : 0.89;
    var nextZ = Math.max(0.25, Math.min(2.6, zoom * factor));
    panX = mx - (mx - panX) * (nextZ / zoom);
    panY = my - (my - panY) * (nextZ / zoom);
    zoom = nextZ;
    applyTransform();
  }, { passive: false });
  vpEl.addEventListener('click', function(){
    if (selectedId) {
      selectedId = null;
      document.getElementById('scInspector').classList.remove('open');
      refreshHighlight();
    }
  });

  // أدوات الشريط العلوي
  document.getElementById('scSearch').addEventListener('input', function(){ refreshHighlight(); });
  document.getElementById('btnFit').addEventListener('click', fitToView);
  document.getElementById('btnDir').addEventListener('click', function(){
    dir = (dir === 'TB') ? 'RL' : 'TB';
    renderDiagram();
  });
  var themes = ['parchment', 'editorial', 'night'];
  var themeIdx = 0;
  document.getElementById('btnTheme').addEventListener('click', function(){
    themeIdx = (themeIdx + 1) % themes.length;
    document.documentElement.setAttribute('data-theme', themes[themeIdx]);
  });

  // تصدير SVG أكاديمي مستقل للطباعة وWord/LaTeX + تصدير PNG عالي الدقة
  function buildStandaloneSvgString() {
    var clone = svg.cloneNode(true);
    clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    clone.setAttribute('width', String(Math.ceil(layoutW)));
    clone.setAttribute('height', String(Math.ceil(layoutH)));
    clone.setAttribute('viewBox', '0 0 ' + Math.ceil(layoutW) + ' ' + Math.ceil(layoutH));
    var g = clone.querySelector('#scRootG');
    if (g) g.setAttribute('transform', 'translate(0,0) scale(1)');
    var bgRect = document.createElementNS(SVG_NS, 'rect');
    bgRect.setAttribute('x', '0'); bgRect.setAttribute('y', '0');
    bgRect.setAttribute('width', String(Math.ceil(layoutW)));
    bgRect.setAttribute('height', String(Math.ceil(layoutH)));
    bgRect.setAttribute('fill', getComputedStyle(document.documentElement).getPropertyValue('--bg').trim() || '#f6f2e8');
    clone.insertBefore(bgRect, clone.firstChild);
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(clone);
  }
  document.getElementById('btnExportSvg').addEventListener('click', function(){
    var blob = new Blob([buildStandaloneSvgString()], { type: 'image/svg+xml;charset=utf-8' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = (mode === 'fiqh' ? 'fiqh-tree' : 'isnad-tree') + '.svg';
    a.click();
  });
  document.getElementById('btnExportPng').addEventListener('click', function(){
    var svgStr = buildStandaloneSvgString();
    var img = new Image();
    img.onload = function(){
      var c = document.createElement('canvas');
      c.width = Math.ceil(layoutW * 2); c.height = Math.ceil(layoutH * 2);
      var ctx = c.getContext('2d');
      ctx.scale(2, 2);
      ctx.drawImage(img, 0, 0);
      var a = document.createElement('a');
      a.href = c.toDataURL('image/png');
      a.download = (mode === 'fiqh' ? 'fiqh-tree' : 'isnad-tree') + '.png';
      a.click();
    };
    img.src = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(svgStr)));
  });

  window.addEventListener('resize', fitToView);
  renderDiagram();
  window.__SEECODE_READY__ = true;
  window.__SEECODE_INFO__ = function(){
    return { mode: mode, dir: dir, nodes: nodes.length, edges: edges.length, routes: routes.length, madarCount: madarCount };
  };
})();
</script>
</body>
</html>
"""


def _strip_injected_citation_spans(text: str) -> str:
    """إزالة أي وسوم <span class="cit-src"...> متسرّبة داخل JSON إلى نصّها الصافي (حماية مزدوجة)."""
    if "cit-src" not in text:
        return text
    return re.sub(
        r'<span\b[^>]*class=["\'][^"\']*cit-src[^"\']*["\'][^>]*>([\s\S]*?)</span>',
        r"\1",
        text,
        flags=re.IGNORECASE,
    )


def _escape_raw_newlines_in_json_strings(s: str) -> str:
    """تحويل فواصل الأسطر الحرفية داخل السلاسل النصية لـ JSON إلى \\n حتى لا يفشل json.loads."""
    out: List[str] = []
    in_str = False
    esc = False
    for ch in s:
        if esc:
            out.append(ch)
            esc = False
            continue
        if ch == "\\" and in_str:
            out.append(ch)
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            out.append(ch)
            continue
        if in_str and ch == "\n":
            out.append("\\n")
            continue
        if in_str and ch == "\r":
            continue
        if in_str and ch == "\t":
            out.append("\\t")
            continue
        out.append(ch)
    return "".join(out)


def _close_truncated_json(s: str) -> str:
    """إغلاق JSON مبتور عند بلوغ سقف الرموز (بقصّ آخر خاصية ناقصة ثم إغلاق الأقواس المفتوحة)."""
    s = s.strip()
    if not s.startswith("{"):
        return s
    # تتبّع الأقواس المفتوحة خارج السلاسل النصية
    stack: List[str] = []
    in_str = False
    esc = False
    last_good_pos = -1
    for idx, ch in enumerate(s):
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
        if ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]":
            if stack and stack[-1] == ch:
                stack.pop()
                last_good_pos = idx
                if not stack:
                    return s[: idx + 1]
    if not stack:
        return s
    # إذا انقطع داخل سلسلة أو خاصية ناقصة، نرجع إلى آخر قوس مغلق سليم أو آخر فاصلة خارج السلسلة
    cut = s
    if in_str and last_good_pos > 0:
        cut = s[: last_good_pos + 1]
    elif last_good_pos > 0 and s[last_good_pos + 1 :].strip().startswith(","):
        cut = s[: last_good_pos + 1]
    # إعادة حساب المكدس بعد القصّ
    stack2: List[str] = []
    in_s2 = False
    esc2 = False
    for ch in cut:
        if esc2:
            esc2 = False
            continue
        if ch == "\\" and in_s2:
            esc2 = True
            continue
        if ch == '"':
            in_s2 = not in_s2
            continue
        if in_s2:
            continue
        if ch in "{[":
            stack2.append("}" if ch == "{" else "]")
        elif ch in "}]" and stack2 and stack2[-1] == ch:
            stack2.pop()
    cut = re.sub(r",\s*$", "", cut.rstrip())
    return cut + "".join(reversed(stack2))


def extract_seecode_spec_json(
    content: str,
    fallback_sima: Optional[Dict[str, Any]] = None,
    *,
    allow_demo_fallback: bool = True,
) -> str:
    """استخلاص والتحقق الآمن والمرن من JSON مواصفات SeeCode للأسانيد والخلاف الفقهي.
    عند `allow_demo_fallback=False` (في الطلبات الحية للمستخدم) لا يُستبدل البحث أبدًا بنموذج «إنما الأعمال بالنيات»
    إذا تعذّر تحليل JSON، بل يُرجع سلسلة فارغة ليتصرف الخادم بأمانة."""
    raw = _strip_injected_citation_spans(str(content or "").strip())
    m_fence = re.search(r"```(?:json|js|javascript)?\s*\n(.*?)(?:\n```|$)", raw, flags=re.DOTALL | re.IGNORECASE)
    if m_fence and '"nodes"' in m_fence.group(1):
        raw = m_fence.group(1).strip()
    m_script = re.search(
        r"<script[^>]*id=['\"]seecode-spec['\"][^>]*>(.*?)</script>",
        raw,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if m_script:
        raw = m_script.group(1).strip()

    candidates: List[str] = [raw]
    i0 = raw.find("{")
    i1 = raw.rfind("}")
    if i0 != -1 and i1 > i0:
        candidates.append(raw[i0 : i1 + 1])
    if i0 != -1:
        # في حال البتر التام قبل آخر } خارجي
        candidates.append(raw[i0:])

    def _try_parse_spec(txt: str) -> Optional[Dict[str, Any]]:
        for variant in (
            txt,
            re.sub(r",\s*([}\]])", r"\1", txt),
            re.sub(r",\s*([}\]])", r"\1", _escape_raw_newlines_in_json_strings(txt)),
            re.sub(r",\s*([}\]])", r"\1", _close_truncated_json(_escape_raw_newlines_in_json_strings(txt))),
        ):
            try:
                obj = json.loads(variant)
                if isinstance(obj, dict) and isinstance(obj.get("nodes"), list) and len(obj["nodes"]) >= 2:
                    return obj
            except Exception:
                continue
        return None

    parsed: Optional[Dict[str, Any]] = None
    for cand in candidates:
        parsed = _try_parse_spec(cand)
        if parsed is not None:
            break

    if parsed is None:
        if not allow_demo_fallback:
            return ""
        if fallback_sima and fallback_sima.get("demo_sample"):
            return extract_seecode_spec_json(str(fallback_sima["demo_sample"]), fallback_sima=None, allow_demo_fallback=True)
        return FIQH_DEMO_SAMPLE if is_seecode_fiqh_sima(fallback_sima) else ISNAD_DEMO_SAMPLE

    # ضبط النمط الافتراضي حسب السمة إن لم يحدّده النموذج
    if not parsed.get("mode"):
        parsed["mode"] = "fiqh" if is_seecode_fiqh_sima(fallback_sima) else "isnad"
    if not isinstance(parsed.get("edges"), list):
        parsed["edges"] = []
    if not isinstance(parsed.get("routes"), list):
        parsed["routes"] = []
    return json.dumps(parsed, ensure_ascii=False).replace("</", "<\\/")


def render_seecode_html(
    sima: Dict[str, Any],
    content: str,
    *,
    title: str = "",
    subtitle: str = "",
) -> str:
    """تصيير صفحة HTML مستقلة 100% أوفلاين لمشجّر الأسانيد أو الخلاف الفقهي (SeeCode)."""
    tpl = str((sima or {}).get("template_html") or "").strip() or SEECODE_SCHOLARLY_TEMPLATE
    spec_json = extract_seecode_spec_json(content, fallback_sima=sima)
    safe_title = html.escape(str(title or (sima or {}).get("name") or "مشجّر SeeCode الشرعي").strip())
    safe_sub = html.escape(str(subtitle or (sima or {}).get("description") or "").strip())
    today = datetime.now().strftime("%Y-%m-%d")
    return (
        tpl.replace("{{TITLE}}", safe_title)
        .replace("{{SUBTITLE}}", safe_sub)
        .replace("{{DATE}}", today)
        .replace("{{SEECODE_SPEC_JSON}}", spec_json)
    )
