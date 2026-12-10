"""محرك MCP الموحد الخفيف — وحدة مستقلة معزولة عن server.py (v1.14.3).

تضم هذه الوحدة المستقلة:
1. الأدوات السبع العامة + التحميل الديناميكي لأداة الدوسيه التخصصية للفن (8 أدوات حادة فقط).
2. قوالب وسلال الفنون التسعة (أصول الفقه، الفقه المقارن، الحديث والعلل، العقيدة، التفسير،
   التاريخ والحوليات، القواعد والمقاصد، اللغة، النوازل).
3. مهندس الخطة والمراسي القبلية (`pre_research_blueprint`) عبر Gemini 4 Neon مع مسح
   فهارس الشاملة الجماعي (`search_toc_across_books`) قبل بدء التحرير.
4. التعقب العلمي الصامت قبل العرض (`silent_pre_display_critique`) + الإصلاح الموضعي
   بالدمج السريع (`Fast Patch & Merge`).
"""

from __future__ import annotations

import concurrent.futures
import json
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple


UNIFIED_MCP_CORE_TOOLS: List[str] = [
    "list_books",
    "search_library",
    "search_toc_across_books",
    "get_book_toc",
    "search_in_book",
    "read_pages_batch",
    "scan_books_exhaustive",
]

# مصادر حديثية وسيطة (جمع/أطراف/زوائد/متأخرون) يُحظر الاكتفاء بها في تخريج الأحاديث بدل الأصول المسندة (v1.15.28)
INDIRECT_HADITH_COMPILATIONS: Tuple[str, ...] = (
    "مشكاة المصابيح",
    "كنز العمال",
    "جامع الأصول",
    "إتحاف المهرة",
    "بلوغ المرام",
    "التلخيص الحبير",
    "مجمع الزوائد",
    "الجامع الصغير",
    "فيض القدير",
    "الترغيب والترهيب",
    "المطالب العالية",
    "الدر المنثور",
    "سبل السلام",
    "نيل الأوطار",
)


def _prose_word_count(html_text: str) -> int:
    """عدد كلمات المتن الخالص (باستبعاد وسوم HTML وذيل الحواشي <hr><ol>...</ol>) لضبط التزام العمق بدقة."""
    s = str(html_text or "")
    if not s:
        return 0
    m_ol = re.search(r"<hr\b[^>]*>\s*<ol\b[^>]*>[\s\S]*?</ol>", s, re.I)
    body = s[:m_ol.start()] if m_ol else s
    body = re.sub(r"<sup\b[^>]*>[\s\S]*?</sup>", " ", body, flags=re.I)
    plain = re.sub(r"<[^>]+>", " ", body)
    plain = re.sub(r"\s+", " ", plain).strip()
    return len(plain.split()) if plain else 0


UNIFIED_DISCIPLINE_PROFILES: Dict[str, Dict[str, Any]] = {
    "usul": {
        "key": "usul",
        "label": "أصول الفقه",
        "shamela_category": "أصول الفقه",
        "dossier_tool": "usul_dossier",
        "companion_dossier_tools": ["usul_furu_bridge", "interdisciplinary_radar"],
        "keywords": (
            "أصول الفقه", "الأصولي", "النسخ", "الأمر", "النهي", "العموم", "الخصوص",
            "المطلق", "المقيد", "المجمل", "المبين", "القياس", "الاستحسان", "الاستصحاب",
            "سد الذرائع", "الإجماع", "العلة", "المناسبة", "التعارض والترجيح",
            "التكليف", "الحكم الوضعي", "شرع من قبلنا", "قول الصحابي",
        ),
        "baskets": (
            "الحنفية: أصول السرخسي، أصول الجصاص، تقويم الأدلة للدبوسي، كشف الأسرار لعبد العزيز البخاري، تيسير التحرير، التقرير والتحبير لابن أمير حاج.\n"
            "المالكية: إحكام الفصول للباجي، نفائس الأصول وشرح تنقيح الفصول للقرافي، التحقيق والبيان للأبياري، شروح مختصر ابن الحاجب، الموافقات للشاطبي.\n"
            "الشافعية: البرهان والتلخيص للجويني، المستصفى للغزالي، المحصول للرازي، الإحكام للآمدي، البحر المحيط للزركشي، الإبهاج والتمهيد للإسنوي.\n"
            "الحنابلة: العدة لأبي يعلى، التمهيد في أصول الفقه لأبي الخطاب الكلوذاني، الواضح لابن عقيل، روضة الناظر لابن قدامة، شرح مختصر الروضة للطوفي، التحبير للمرداوي."
        ),
        "methodology": (
            "1. تحرير محل النزاع والاحترازات وتفكيك صور المسألة (على طريقة الآمدي في الإحكام والزركشي في البحر المحيط).\n"
            "2. استيعاب مذاهب الأصوليين من أمهات المدارس الأربع مباشرةً بلا واسطة (الحنفية، المالكية، الشافعية، الحنابلة) مع تمييز الخلاف داخل كل مذهب بدقة.\n"
            "3. بسط الأدلة النقلية والعقلية والإيرادات والاعتراضات والأجوبة (على طريقة أبي الخطاب في التمهيد والرازي والآمدي).\n"
            "4. تحرير ثمرة الخلاف الفقهية والأصولية والحديثية والعقدية (على طريقة الزركشي في البحر المحيط والإسنوي في التمهيد)، ثم الخاتمة الموحّدة المتسقة مع صلب البحث."
        ),
    },
    "fiqh": {
        "key": "fiqh",
        "label": "الفقه المقارن",
        "shamela_category": "الفقه",
        "dossier_tool": "fiqh_dossier",
        "companion_dossier_tools": ["madhhab_consensus_matrix", "usul_furu_bridge", "interdisciplinary_radar"],
        "keywords": (
            "فقه", "الفقه", "المذاهب الأربعة", "الحكم الشرعي", "حكم ", "الصلاة",
            "الزكاة", "الصيام", "الحج", "البيوع", "النكاح", "الطلاق", "الوقف",
            "المواريث", "الجنايات", "الحدود", "القضاء", "الطهارة", "التيمم",
        ),
        "baskets": (
            "الحنفية: المبسوط للسرخسي، بدائع الصنائع للكاساني، الهداية وفتح القدير، رد المحتار.\n"
            "المالكية: المدونة، التمهيد والاستذكار لابن عبد البر، مواهب الجليل، الشرح الكبير للدردير.\n"
            "الشافعية: الأم، الحاوي الكبير للماوردي، المجموع للنووي، روضة الطالبين، مغني المحتاج.\n"
            "الحنابلة: المغني لابن قدامة، الفروع لابن مفلح، الإنصاف للمرداوي، كشاف القناع؛ مع المحلى لابن حزم ومجموع الفتاوى."
        ),
        "methodology": (
            "1. تصوير المسألة وتحرير محل النزاع والاتفاق.\n"
            "2. حكاية الأقوال من معتمدات المذاهب الأربعة والظاهرية مباشرةً مع ضبط الروايات والأوجه.\n"
            "3. بسط أدلة كل قول ومناقشتها وتخريج الأحاديث المستدل بها من مصادرها الأصيلة.\n"
            "4. بيان منشأ الخلاف وثمرته الفقهية، ثم الترجيح المنضبط (إذا أذن العقد بالترجيح)."
        ),
    },
    "hadith": {
        "key": "hadith",
        "label": "الحديث وعلله",
        "shamela_category": "الحديث",
        "dossier_tool": "hadith_dossier",
        "companion_dossier_tools": ["hadith_sciences_dossier", "hadith_isnad_compass", "interdisciplinary_radar"],
        "keywords": (
            "حديث", "الحديث", "علل الحديث", "إسناد", "الإسناد", "تخريج",
            "روايات", "شواهد", "متابعات", "الجرح والتعديل", "الدارقطني",
            "صحيح البخاري", "صحيح مسلم", "التربة",
        ),
        "baskets": (
            "المصادر المسندة: الكتب الستة، الموطأ، مسند أحمد، مصنف عبد الرزاق، مصنف ابن أبي شيبة، السنن الكبرى للبيهقي، صحيح ابن خزيمة وابن حبان.\n"
            "كتب العلل والرجال: العلل للدارقطني، علل ابن أبي حاتم، علل أحمد، التاريخ الكبير للبخاري، الكامل لابن عدي، تهذيب الكمال؛ وشروح الحديث كفتح الباري وشرح النووي."
        ),
        "methodology": (
            "1. تحرير متن الحديث وألفاظه وفروق رواياته بين المصادر المسندة.\n"
            "2. جمع الطرق والمدار والمخارج وبيان التفرد والمتابعات والشواهد.\n"
            "3. نقل أحكام أئمة العلل المتقدمين بنصوصهم الدقيقة ومقارنتها.\n"
            "4. دراسة الأسانيد والعلل الظاهرة والخفية ثم الخلاصة الحديثية المحررة."
        ),
    },
    "aqeedah": {
        "key": "aqeedah",
        "label": "العقيدة والفرق",
        "shamela_category": "العقيدة",
        "dossier_tool": "aqeedah_dossier",
        "companion_dossier_tools": ["aqidah_trajectory_map", "interdisciplinary_radar"],
        "keywords": (
            "عقيدة", "العقيدة", "التوحيد", "الصفات", "القدر", "الإيمان", "الفرق",
            "الأشاعرة", "المعتزلة", "الماتريدية", "الجهمية", "الخوارج", "الشيعة",
            "درء تعارض", "الطحاوية",
        ),
        "baskets": (
            "أمهات السلف والردود: السنة لعبد الله بن أحمد، التوحيد لابن خزيمة، الشريعة للآجري، الإبانة لابن بطة، شرح أصول اعتقاد أهل السنة للالكائي، مجموع الفتاوى ودرء تعارض العقل والنقل لابن تيمية، شرح الطحاوية لابن أبي العز.\n"
            "كتب المقالات والفرق: مقالات الإسلاميين للأشعري، الملل والنحل للشهرستاني، الفصل لابن حزم، المواقف وشرحه، شرح المقاصد."
        ),
        "methodology": (
            "1. تحرير المصطلح ومحل النزاع وضبط الألفاظ المجملة.\n"
            "2. تقرير الدليل النقلي من الكتاب والسنة وآثار السلف الصالح.\n"
            "3. عرض أقوال المدارس والفرق من مصادرهم المعتمدة بأمانة علمية.\n"
            "4. المناقشة العقلية والنقلية وبيان أثر المسألة وثمرتها العقدية."
        ),
    },
    "tafsir": {
        "key": "tafsir",
        "label": "التفسير وعلوم القرآن",
        "shamela_category": "التفسير",
        "dossier_tool": "tafsir_dossier",
        "companion_dossier_tools": ["ayah_dossier", "ayah_sciences_panorama", "interdisciplinary_radar"],
        "keywords": (
            "تفسير", "التفسير", "الآية", "قوله تعالى", "سورة",
            "أسباب النزول", "القراءات", "إعراب القرآن", "أحكام القرآن",
        ),
        "baskets": (
            "أمهات التفسير بالمأثور واللغة والأحكام: جامع البيان للطبري، المحرر الوجيز لابن عطية، الجامع لأحكام القرآن للقرطبي، تفسير ابن كثير، الدر المنثور، البحر المحيط لأبي حيان، مفاتيح الغيب للرازي، التحرير والتنوير لابن عاشور."
        ),
        "methodology": (
            "1. سياق الآية ومناسبتها وأسباب النزول والقراءات المؤثرة في المعنى.\n"
            "2. استيعاب أقوال الصحابة والتابعين وأئمة المفسرين من أمهات التفسير.\n"
            "3. التحليل اللغوي والنحوي والبلاغي والفقهي للآية.\n"
            "4. الجمع أو الترجيح بين الأقوال على منهج الطبري وابن عطية."
        ),
    },
    "tarikh": {
        "key": "tarikh",
        "label": "التاريخ والحوليات والتراجم",
        "shamela_category": "التاريخ",
        "dossier_tool": "tarikh_dossier",
        "companion_dossier_tools": ["annals_event_triangulator", "interdisciplinary_radar"],
        "keywords": (
            "تاريخ", "التاريخ", "حوليات", "حوادث", "كسوف", "خسوف", "زلزال",
            "وباء", "طاعون", "غزوة", "خليفة", "تراجم", "السيرة", "القرن", "من سنة",
        ),
        "baskets": (
            "الحوليات الكبرى: تاريخ خليفة، تاريخ الطبري، المنتظم لابن الجوزي، الكامل لابن الأثير، مرآة الزمان، البداية والنهاية لابن كثير، العبر وتاريخ الإسلام للذهبي، السلوك للمقريزي، إنباء الغمر لابن حجر، النجوم الزاهرة، تاريخ الخلفاء للسيوطي، نيل الأمل، بدائع الزهور."
        ),
        "methodology": (
            "1. ضبط النطاق الزمني للمؤلفين وللحوادث بدقة حتمية.\n"
            "2. الجرد الاستقصائي الكرونولوجي عبر scan_books_exhaustive في الحوليات الكبرى.\n"
            "3. عرض جميع الوقائع المرصودة في جدول HTML زمني موحّد مرتّب بالسنوات بلا اختصار مخل.\n"
            "4. التحقيق النقدي ومقارنة الروايات وتمييز الشهادات المعاصرة عن المتأخرة."
        ),
    },
    "qawaid": {
        "key": "qawaid",
        "label": "القواعد الفقهية والمقاصد",
        "shamela_category": "القواعد الفقهية",
        "dossier_tool": "qawaid_dossier",
        "companion_dossier_tools": ["usul_furu_bridge", "madhhab_consensus_matrix", "interdisciplinary_radar"],
        "keywords": ("قاعدة", "القواعد الفقهية", "الأشباه والنظائر", "المقاصد", "الفروق", "الضوابط الفقهية"),
        "baskets": (
            "أمهات القواعد: الأشباه والنظائر للسيوطي، الأشباه والنظائر لابن نجيم، الفروق للقرافي، قواعد الأحكام للعز بن عبد السلام، القواعد لابن رجب، المنثور في القواعد للزركشي، الموافقات للشاطبي."
        ),
        "methodology": (
            "1. تحرير صيغة القاعدة وألفاظها عند المذاهب.\n"
            "2. التأصيل الشرعي من النصوص والأصول.\n"
            "3. الفروع والتطبيقات والمستثنيات والضوابط المقيدة لها.\n"
            "4. الفروق بينها وبين القواعد القريبة منها."
        ),
    },
    "lugha": {
        "key": "lugha",
        "label": "اللغة والأدب والشعر والمعلقات والنحو والبلاغة وتراجم الشعراء",
        "shamela_category": "اللغة والأدب",
        "dossier_tool": "lugha_dossier",
        "companion_dossier_tools": ["word_dossier", "bayt_panorama", "arabic_root_atlas", "interdisciplinary_radar"],
        "keywords": (
            "لغة", "معجم", "الجذر", "النحو", "الصرف", "البلاغة", "الاشتقاق", "دلالة لفظ", "لسان العرب",
            "الأدب", "أدب", "شعر", "الشعر", "بيت", "البيت", "معلقة", "المعلقات", "ديوان", "الدواوين",
            "الشاعر", "الشعراء", "طبقات الشعراء", "تراجم الشعراء", "طرفة", "امرؤ القيس", "زهير", "عنترة",
            "لبيد", "عمرو بن كلثوم", "الحارث بن حلزة", "الأعشى", "النابغة", "شواهد", "قافية", "خزانة الأدب",
        ),
        "baskets": (
            "المعاجم والأصول: العين، تهذيب اللغة، مقاييس اللغة لابن فارس، الصحاح، لسان العرب، تاج العروس، المفردات للراغب، النهاية لابن الأثير.\n"
            "الأدب والمعلقات والدواوين والشواهد: شرح المعلقات السبع للزوزني، شرح القصائد السبع الطوال لابن الأنباري، شرح القصائد العشر للتبريزي، شرح المعلقات التسع للشيباني، الدواوين (طرفة، امرؤ القيس، لبيد، جرير، ذو الرمة، الحارث بن حلزة)، المفضليات، الأصمعيات، جمهرة أشعار العرب، شرح الحماسة للمرزوقي والتبريزي، البيان والتبيين والحيوان للجاحظ، الكامل للمبرد، أدب الكاتب وعيون الأخبار لابن قتيبة، العقد الفريد، أمالي القالي، زهر الآداب، العمدة لابن رشيق، مجمع الأمثال، نهاية الأرب، خزانة الأدب للبغدادي، شرح شواهد المغني.\n"
            "تراجم الشعراء وطبقاتهم: طبقات فحول الشعراء لابن سلام، الشعر والشعراء لابن قتيبة، طبقات الشعراء لابن المعتز، المؤتلف والمختلف للآمدي، معجم الشعراء والموشح للمرزباني، يتيمة الدهر للثعالبي، معجم الأدباء لياقوت، رجال المعلقات العشر.\n"
            "النحو والبلاغة: كتاب سيبويه، الخصائص لابن جني، شرح المفصل، مغني اللبيب، شرح ابن عقيل، همع الهوامع، دلائل الإعجاز وأسرار البلاغة، مفتاح العلوم، الإيضاح للقزويني، الصناعتين والفروق اللغوية للعسكري، المثل السائر."
        ),
        "methodology": (
            "1. **التركيز التام على عين المطلوب:** إن كان السؤال بيتًا شعريًا أو شاهدًا أو معلقةً أو مسألةً لغوية/أدبية فليدُر البحث كله حوله ولا يُجرّ إلى استطرادات فقهية جانبية لا صلة لها به.\n"
            "2. **التعريف بالشاعر ومعلقته/قصيدته (وبخاصة في البحوث المطوّلة وعند تفعيل تراجم الشعراء وطبقاتهم):** نسب الشاعر وقبيلته، مولده، طبقته في الشعر، أهم الأحداث في حياته ومناسبات شعره، وسنة ومكان وفاته، ثم التعريف بالمعلقة أو القصيدة وموقع البيت وسياقه بين الأبيات السابقة واللاحقة.\n"
            "3. **تحقيق الرواية وضبط الألفاظ والشرح الإجمالي والتحليلي من شروح المعلقات والدواوين والمعاجم:** بيان روايات البيت واختلاف ألفاظه، وضبط الجذور والغريب، وتقديم الشرح الإجمالي والتحليلي للأبيات من شروح المعلقات (الزوزني، ابن الأنباري، التبريزي، الشيباني) والدواوين.\n"
            "4. **استقصاء الشواهد ومَن أورد البيت من الأدباء والمؤلفين والنحاة والعلماء والفقهاء:** تتبع مواضع الاستشهاد بالبيت نفسه في كتب الأدب واللغة والنحو والتفسير والحديث والفقه والأصول، وبيان وجه استشهاد كل فريق به.\n"
            "5. **الأبيات المقاربة والنظائر في اللفظ والمعنى والصورة الفنية، والتحليل النحوي والصرفي والبلاغي:** جمع النظائر الشعرية القريبة في اللفظ أو التشبيه أو المعنى والموازنة الأدبية والبلاغية بينها."
        ),
    },
    "nawazil": {
        "key": "nawazil",
        "label": "النوازل الفقهية",
        "shamela_category": "الفقه",
        "dossier_tool": "nawazil_dossier",
        "companion_dossier_tools": ["madhhab_consensus_matrix", "usul_furu_bridge", "interdisciplinary_radar"],
        "keywords": ("نازلة", "النوازل", "معاصرة", "المعاملات المالية المعاصرة", "البنوك", "التأمين", "العملات الرقمية", "الذكاء الاصطناعي"),
        "baskets": "أصول التكييف والتخريج في المذاهب الأربعة، القواعد الفقهية والمقاصد، والمجامع الفقهية.",
        "methodology": (
            "1. التصور الواقعي الدقيق للنازلة وبيان حقيقتها.\n"
            "2. التكييف الفقهي وتخريجها على أصول وقواعد المذاهب الأربعة.\n"
            "3. استعراض الأدلة والمآلات والمقاصد ثم الحكم المحرر."
        ),
    },
    "qiraat": {
        "key": "qiraat",
        "label": "القراءات والتجويد ورسم المصحف",
        "shamela_category": "التجويد والقراءات",
        "dossier_tool": "qiraat_dossier",
        "companion_dossier_tools": ["ayah_dossier", "ayah_sciences_panorama"],
        "keywords": ("قراءات", "القراءات", "القراءة", "الشاطبية", "الطيبة", "النشر", "التجويد", "الوقف والابتداء", "رسم المصحف", "القراءات الشاذة", "السبعة", "العشر"),
        "baskets": (
            "أمهات القراءات والتوجيه: النشر لابن الجزري، السبعة لابن مجاهد، التيسير للداني، الحجة للفارسي وابن خالويه وأبي زرعة، الكشف لمكي، إبراز المعاني، لطائف الإشارات، إتحاف فضلاء البشر، المحتسب لابن جني.\n"
            "التجويد والرسم والوقف: التمهيد لابن الجزري، المقنع والمحكم والبيان والمكتفى للداني، إيضاح ابن الأنباري، القطع والائتناف، منار الهدى."
        ),
        "methodology": (
            "1. تحرير أوجه القراءة وعزوها بدقة للأئمة والرواة والطرق (متواترة السبع والعشر مقابل الشواذ).\n"
            "2. توجيه القراءات لغويًا ونحويًا وتفسيريًا وفقهيًا من كتب الحجة والتوجيه.\n"
            "3. ضبط الرسم العثماني والوقف والابتداء والأثر المعنوي في الآية."
        ),
    },
    "buldan": {
        "key": "buldan",
        "label": "البلدان والأماكن والرحلات والخطط",
        "shamela_category": "البلدان والرحلات",
        "dossier_tool": "buldan_dossier",
        "keywords": ("بلدان", "البلدان", "معجم البلدان", "موضع", "المواضع", "الأماكن", "الخطط", "رحلة", "الرحلات", "جغرافية", "أخبار مكة", "تاريخ المدينة"),
        "baskets": (
            "معاجم البلدان والمسالك: معجم البلدان لياقوت، معجم ما استعجم للبكري، الروض المعطار، مراصد الاطلاع، الأماكن للحازمي، أحسن التقاسيم للمقدسي، نزهة المشتاق للإدريسي، المسالك والممالك.\n"
            "الخطط والرحلات: أخبار مكة للأزرقي والفاكهي، تاريخ المدينة لابن شبة، وفاء الوفاء للسمهودي، خطط المقريزي، الأنس الجليل، رحلتا ابن بطوطة وابن جبير."
        ),
        "methodology": (
            "1. ضبط اسم الموضع أو البلد لغةً وإعرابًا وتعيين موقعه الجغرافي التاريخي والمعاصر.\n"
            "2. تتبع أخباره وخططه ومعالمه في المصادر الجغرافية والتاريخية بالترتيب الزمني.\n"
            "3. مقارنة روايات الجغرافيين والرحالة وتمييز المشاهدة العيانية عن النقل."
        ),
    },
    "raqaiq": {
        "key": "raqaiq",
        "label": "الرقائق والزهد وأعمال القلوب والآداب",
        "shamela_category": "الرقائق والآداب والأذكار",
        "dossier_tool": "raqaiq_dossier",
        "companion_dossier_tools": ["hadith_dossier"],
        "keywords": ("رقائق", "الرقائق", "الزهد", "التزكية", "أعمال القلوب", "الآداب الشرعية", "الأخلاق", "الخشوع", "الإخلاص", "التوكل", "الصبر", "الشكر", "التوبة", "الذكر"),
        "baskets": (
            "الزهد والرقائق المسندة: الزهد لابن المبارك ووكيع وأحمد وهناد وأبي داود، مصنفات ابن أبي الدنيا، حلية الأولياء، صفة الصفوة، شعب الإيمان.\n"
            "التزكية والآداب: مدارج السالكين والداء والدواء لابن القيم، الاستقامة والتحفة العراقية لابن تيمية، لطائف المعارف وجامع العلوم والحكم لابن رجب، إحياء علوم الدين ومختصر منهاج القاصدين، الأدب المفرد، الآداب الشرعية لابن مفلح، أدب الدنيا والدين، الأذكار."
        ),
        "methodology": (
            "1. تأصيل المقام أو الخُلق من الكتاب والسنة الثابتة مع تخريج الأحاديث عبر hadith_dossier وتنقية الضعيف والموضوع.\n"
            "2. استعراض آثار السلف الصالح وتحريرات أئمة التزكية والآداب الشرعية.\n"
            "3. بيان الأسباب والآفات والمراتب والثمرات العملية والسلوكية."
        ),
    },
}


def detect_discipline_profile(
    mcp_contract: Dict[str, Any],
    grp: Dict[str, Any],
    search_query: str,
) -> Optional[Dict[str, Any]]:
    """استنباط قالب الفن التخصصي المطابق للمشروع أو السؤال لتحميل سلاله وأداته الواحدة بدقة."""
    rt = str((mcp_contract or {}).get("research_type") or "").strip().lower()
    _rt_map = {
        "usul": "usul", "usul_fiqh": "usul", "أصول": "usul",
        "fiqh": "fiqh", "fiqh_comparative": "fiqh", "فقه": "fiqh",
        "hadith": "hadith", "hadith_ilal": "hadith", "حديث": "hadith",
        "aqeedah": "aqeedah", "creed": "aqeedah", "عقيدة": "aqeedah",
        "tafsir": "tafsir", "quran": "tafsir", "تفسير": "tafsir",
        "tarikh": "tarikh", "history": "tarikh", "siyar": "tarikh", "تاريخ": "tarikh",
        "qawaid": "qawaid", "maqasid": "qawaid", "قواعد": "qawaid",
        "lugha": "lugha", "arabic": "lugha", "لغة": "lugha",
        "nawazil": "nawazil", "نوازل": "nawazil",
        "qiraat": "qiraat", "tajweed": "qiraat", "قراءات": "qiraat", "تجويد": "qiraat",
        "buldan": "buldan", "geography": "buldan", "بلدان": "buldan", "أماكن": "buldan", "رحلات": "buldan",
        "raqaiq": "raqaiq", "tazkiyah": "raqaiq", "adab": "raqaiq", "رقائق": "raqaiq", "زهد": "raqaiq", "آداب": "raqaiq",
    }
    if rt in _rt_map:
        return UNIFIED_DISCIPLINE_PROFILES[_rt_map[rt]]

    hay = " ".join([
        str((mcp_contract or {}).get("title") or ""),
        str((grp or {}).get("name") or ""),
        str((grp or {}).get("desc") or ""),
        str(search_query or ""),
    ])
    best_k = None
    best_hits = 0
    for k, prof in UNIFIED_DISCIPLINE_PROFILES.items():
        hits = sum(1 for kw in prof.get("keywords", ()) if kw in hay)
        if hits > best_hits:
            best_hits = hits
            best_k = k
    return UNIFIED_DISCIPLINE_PROFILES.get(best_k) if best_k else None


def _format_benchmark_guidance(
    benchmark_plan: Optional[Dict[str, Any]],
    *,
    for_critic: bool = False,
) -> str:
    """تنسيق خريطة القدوة المرجعية (صامتة — لضبط الفروع والمراسي والأدلة دون ذكر مرجع القدوة)."""
    bp = benchmark_plan if isinstance(benchmark_plan, dict) else {}
    if not bp or str(bp.get("_mode") or "").strip().lower() == "none":
        return ""
    parts: List[str] = []
    outline = str(bp.get("plan_outline") or "").strip()
    subs = [str(x).strip() for x in (bp.get("sub_issues") or []) if str(x).strip()][:12]
    hadiths = [str(x).strip() for x in (bp.get("required_hadiths") or []) if str(x).strip()][:10]
    athars = [str(x).strip() for x in (bp.get("required_athars_salaf") or []) if str(x).strip()][:10]
    roots = [str(x).strip() for x in (bp.get("required_roots") or []) if str(x).strip()][:8]
    anchors = [str(x).strip() for x in (bp.get("classical_anchors") or []) if str(x).strip()][:10]
    if not (outline or subs or hadiths or athars or roots or anchors):
        return ""
    if outline and not for_critic:
        parts.append(f"- **هيكل الخطة المستخلص من القدوة:** {outline[:900]}")
    if subs:
        parts.append("- **الفروع والمسائل الفرعية المطلوب استيعابها:** " + " ؛ ".join(subs))
    if hadiths:
        parts.append("- **الأحاديث المحورية المطلوب تخريجها من الأصول (الصحيحين أولًا):** " + " ؛ ".join(hadiths))
    if athars:
        parts.append("- **آثار الصحابة والسلف المطلوب تتبعها:** " + " ؛ ".join(athars))
    if roots:
        parts.append("- **الجذور والمصطلحات اللغوية المطلوب ضبطها:** " + " ، ".join(roots))
    if anchors and not for_critic:
        parts.append("- **ألفاظ ومفاتيح بحث تراثية عند المتقدمين:** " + " ؛ ".join(anchors))
    if for_critic:
        return (
            "\n\n### 📐 معيار القدوة المرجعية للتحقق من الاستيعاب:\n"
            + "\n".join(parts)
            + "\n- تنبيه التحكيم: تحقّق من استيعاب هذه الفروع والأحاديث والآثار والجذور (داخل الحد الزمني المسموح)، ولا تطلب أبدًا ذكر اسم مرجع القدوة أو النقل منه."
        )
    return (
        "\n\n### 📐 خريطة القدوة المرجعية (صامتة — لضبط الاستيعاب والفروع والمراسي فقط):\n"
        + "\n".join(parts)
        + "\n- **ضابط الصمت الصارم:** هذه الخريطة مقياس للشمول وبناء الخطة فقط؛ يُمنع ذكر مرجع القدوة (كالموسوعة الكويتية أو غيرها) أو النقل منه في متن البحث أو حواشيه، وإنما تُستخرج جميع النصوص من أمهات الشاملة الأصلية داخل الحد الزمني."
    )


_STRUCTURAL_AGENT_ROLES = {
    "director",
    "tools_manager",
    "reference_benchmark_agent",
    "reference_benchmark",
    "critical_comparison_agent",
    "critical_comparison",
    "advisor",
}


def _select_specialist_workers(
    active_agents: List[Dict[str, Any]],
    grp: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """استخلاص الوكلاء التخصصيين المفعلين (المذاهب، الحديث، العلوم المساعدة، المسألة الخاصة) دون الأدوار الهيكلية."""
    pool = list(active_agents or [])
    if not pool and isinstance(grp, dict):
        pool = list(grp.get("agents") or [])
    out: List[Dict[str, Any]] = []
    seen: set = set()
    for ag in pool:
        if not isinstance(ag, dict):
            continue
        if ag.get("is_director"):
            continue
        if ag.get("enabled") is False or ag.get("active") is False:
            continue
        role = str(ag.get("role") or "").strip().lower()
        kind = str(ag.get("kind") or "").strip().lower()
        if role in _STRUCTURAL_AGENT_ROLES or kind in _STRUCTURAL_AGENT_ROLES:
            continue
        key = str(ag.get("id") or ag.get("name") or "").strip()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(ag)
    return out


def _format_grouped_shelf(workers: List[Dict[str, Any]], seed_books: List[str]) -> str:
    """بناء رفّ انطلاق متوازن موزّع على جميع الوكلاء التخصصيين بدل بتر أول 24 كتابًا فقط."""
    if workers:
        lines: List[str] = []
        per_ag_cap = 4 if len(workers) >= 6 else 6
        for ag in workers[:14]:
            nm = str(ag.get("name") or "وكيل").strip()
            bks = [str(b).strip() for b in (ag.get("booksScope") or ag.get("books") or []) if str(b).strip()]
            if bks:
                lines.append(f"  - **{nm}:** " + " ؛ ".join(bks[:per_ag_cap]))
        if lines:
            return "\n- **رفّ الانطلاق المتوازن الموزّع على تخصصات الفريق:**\n" + "\n".join(lines)
    if seed_books:
        return "\n- **رفّ الانطلاق المقترح للمشروع:**\n  " + " ؛ ".join(seed_books[:24])
    return ""


_EXCLUSIVE_DISCIPLINE_TOOLS: Tuple[str, ...] = (
    "madhhab_consensus_matrix",
    "ayah_sciences_panorama",
    "aqidah_trajectory_map",
    "usul_furu_bridge",
    "hadith_isnad_compass",
    "annals_event_triangulator",
    "bayt_panorama",
    "arabic_root_atlas",
    "interdisciplinary_radar",
)


def _worker_tools_for_agent(ag: Dict[str, Any], depth_norm: str) -> List[str]:
    """تحديد أدوات MCP الرشيقة المناسبة لاختصاص كل وكيل دون تضخيم السياق
    مع ربط حتمي بجميع أدوات المغني التسع الحصرية متى نصّ عليها توجيه الوكيل أو اختصاصه (v1.15.62)."""
    ag_name = str(ag.get("name") or "")
    ag_id = str(ag.get("id") or "").lower()
    ag_prompt = str(ag.get("system_prompt") or ag.get("systemPrompt") or ag.get("instructions") or "")
    ag_blob = f"{ag_name} {ag_id} {ag_prompt}".lower()
    want = ["search_library", "search_toc_across_books", "search_in_book", "get_book_toc", "read_pages_batch", "verify_batch"]

    # 1) أي أداة حصرية ورد اسمها صراحةً في توجيه الوكيل تُفعَّل فورًا
    for _ext in _EXCLUSIVE_DISCIPLINE_TOOLS:
        if _ext in ag_blob:
            want.append(_ext)

    # 2) مطابقة تخصصية احتياطية بحسب اسم الوكيل ومعرّفه
    is_inter = any(k in ag_blob for k in ("تقاطع", "بيني", "عابر للعلوم", "interdisciplinary", "نبات", "بلدان", "طب", "موسوعي"))
    is_adab_bayt = any(k in ag_name for k in ("أدب", "الأدب", "شعر", "الشعر", "معلقات", "بانوراما", "شواهد")) or "adab" in ag_id
    is_lex = any(k in ag_name for k in ("معاجم", "جذور", "أطلس", "غريب", "لغة", "اللغة")) or any(k in ag_id for k in ("lugha_main", "lexicon", "lang"))
    is_turuq = any(k in ag_name for k in ("طرق", "أطراف", "تخريج", "اعتبار", "متابعات", "حديث")) or any(k in ag_id for k in ("hadith", "turuq", "takhrij"))
    is_ilal_rijal = any(k in ag_name for k in ("علل", "تدليس", "رجال", "الجرح", "التعديل", "مصطلح")) or any(k in ag_id for k in ("ilal", "rijal", "mustalah"))
    is_fiqh = any(k in ag_name for k in ("فقه", "خلاف", "مذاهب", "نوازل", "فتاوى")) or any(k in ag_id for k in ("fiqh", "khilaf", "fatawa", "nawazil"))
    is_tafsir = any(k in ag_name for k in ("تفسير", "قرآن", "آية", "قراءات")) or any(k in ag_id for k in ("tafsir", "qiraat"))
    is_aqidah = any(k in ag_name for k in ("عقيدة", "فرق", "ملل", "سلف")) or any(k in ag_id for k in ("aqidah", "aqeedah"))
    is_usul = any(k in ag_name for k in ("أصول", "قواعد", "مقاصد")) or any(k in ag_id for k in ("usul", "qawaid"))
    is_annals = any(k in ag_name for k in ("حوليات", "الحوليات", "الوقائع", "تاريخ", "بلدان", "جغرافيا")) or "tarikh" in ag_id

    if is_inter:
        want.extend(["interdisciplinary_radar", "arabic_root_atlas"])
        return list(dict.fromkeys(want))
    if is_adab_bayt:
        want.extend(["bayt_panorama", "lugha_search"])
    if is_lex:
        want.extend(["arabic_root_atlas", "word_dossier", "lugha_search"])
    if is_turuq or is_ilal_rijal:
        want.extend(["hadith_isnad_compass", "hadith_loci", "trace_hadith"])
        if depth_norm == "detailed":
            want.append("hadith_dossier" if is_turuq else "hadith_sciences_dossier")
    if is_fiqh:
        want.append("madhhab_consensus_matrix")
    if is_tafsir:
        want.append("ayah_sciences_panorama")
    if is_aqidah:
        want.append("aqidah_trajectory_map")
    if is_usul:
        want.append("usul_furu_bridge")
    if is_annals:
        want.extend(["annals_event_triangulator", "scan_books_exhaustive"])
    return list(dict.fromkeys(want))


def _dispatch_parallel_mcp_workers(
    *,
    workers: List[Dict[str, Any]],
    question: str,
    depth_norm: str,
    api_key: str,
    request: Any,
    hooks: Dict[str, Any],
    death_min: Optional[int],
    death_max: Optional[int],
    tavily_key: str,
    benchmark_plan: Optional[Dict[str, Any]],
    blueprint_plan_text: str,
    tid: Optional[str],
) -> Tuple[str, List[Dict[str, Any]], List[Dict[str, Any]], float]:
    """تشغيل جميع الوكلاء التخصصيين المختارين بالتوازي لإعانة القائد (v1.15.26):
    كل وكيل يعمل بنموذجه وتوجيهه ونطاق كتبه عبر أدوات الشاملة (2 مختصر / 3 متوسط / 4 مطوّل)
    ويسلّم القائد بطاقات شواهده وتقريره التخصصي المحقق."""
    if not workers or not question or not api_key:
        return "", [], [], 0.0

    t0 = time.monotonic()
    normalize_model_id = hooks["normalize_model_id"]
    inmemory_tools = hooks["inmemory_almoghni_mcp_tools"]
    mcp_model_loop = hooks["mcp_model_loop"]
    trace_event = hooks["trace_event"]
    extract_book_ids = hooks.get("extract_agent_book_ids")

    worker_rounds = 4 if depth_norm == "detailed" else (3 if depth_norm == "medium" else 2)
    per_worker_char_cap = 13000 if depth_norm == "detailed" else (7000 if depth_norm == "medium" else 3500)
    total_dossiers_cap = 95000 if depth_norm == "detailed" else (55000 if depth_norm == "medium" else 26000)

    depth_worker_rule = {
        "brief": "السعة: **مختصر** (سقف جولتين) — أخرج بطاقات شواهد مركّزة وموجزة جدًا (400–700 كلمة) مع تفعيل `brief=True` في الأدوات واستيفاء أهم النصوص فقط بلا استطراد.",
        "medium": "السعة: **متوسط** (سقف 3 جولات) — أخرج تقريرًا تخصصيًا متوازنًا (900–1500 كلمة) يضم بطاقات الشواهد الحرفية بإحالاتها القياسية وتحريرًا منضبطًا لاختصاصك.",
        "detailed": "السعة: **مطوّل / موسّع** (سقف 4 جولات) — أخرج استقصاءً معمّقًا (1600–2800 كلمة) ببطاقات شواهد حرفية كاملة غير مبتورة وتفصيل طبقات المصنفين والأدلة وفتح الفصول الممتدة عبر `read_pages_batch`.",
    }.get(depth_norm, "")

    # بناء قائمة القراءة المسموحة لكامل المشروع حتى لا يُحجب تقليب صفحة أشارت إليها إحالة متبادلة
    all_project_read_ids: List[int] = []
    if callable(extract_book_ids):
        seen_pr: set = set()
        for ag in workers:
            ag_bks = [str(b).strip() for b in (ag.get("booksScope") or ag.get("books") or []) if str(b).strip()]
            for bid in (extract_book_ids(ag_bks, death_max=death_max) or []):
                if bid not in seen_pr:
                    seen_pr.add(bid)
                    all_project_read_ids.append(bid)

    bp = benchmark_plan if isinstance(benchmark_plan, dict) else {}
    bp_subs = [str(x).strip() for x in (bp.get("sub_issues") or []) if str(x).strip()][:10]
    bp_hadiths = [str(x).strip() for x in (bp.get("required_hadiths") or []) if str(x).strip()][:8]
    bp_athars = [str(x).strip() for x in (bp.get("required_athars_salaf") or []) if str(x).strip()][:8]
    bp_roots = [str(x).strip() for x in (bp.get("required_roots") or []) if str(x).strip()][:6]
    bp_anchors = [str(x).strip() for x in (bp.get("classical_anchors") or []) if str(x).strip()][:8]

    if tid:
        trace_event(
            tid, stage="workers", action="workers_dispatch_start",
            label=f"انطلاق {len(workers)} وكلاء تخصصيين بالتوازي لإعانة القائد (سقف {worker_rounds} جولات/وكيل)",
            detail="، ".join(str(w.get("name") or "") for w in workers[:8]),
        )
    print(
        f"👥 [Unified Parallel Workers] إطلاق {len(workers)} وكلاء بالتوازي "
        f"(سعة={depth_norm}، سقف={worker_rounds} جولات/وكيل)",
        flush=True,
    )

    def _run_one(idx_ag: Tuple[int, Dict[str, Any]]) -> Dict[str, Any]:
        idx, ag = idx_ag
        wt0 = time.monotonic()
        ag_name = str(ag.get("name") or f"وكيل {idx + 1}").strip()
        ag_id = str(ag.get("id") or f"w_{idx}").strip()
        ag_model = normalize_model_id(str(ag.get("model") or "google/gemini-3.8-flash").strip())
        ag_think = str(ag.get("thinking") or "low").strip().lower() or "low"
        if depth_norm == "brief":
            ag_think = "low"
        ag_books = [str(b).strip() for b in (ag.get("booksScope") or ag.get("books") or []) if str(b).strip()]
        _ag_custom_rnd = ag.get("user_max_rounds")
        ag_eff_rounds = max(1, min(int(_ag_custom_rnd), 9)) if (_ag_custom_rnd is not None and str(_ag_custom_rnd).strip().isdigit()) else worker_rounds
        scoped_ids = (extract_book_ids(ag_books, death_max=death_max) or []) if callable(extract_book_ids) else []
        want_tools = _worker_tools_for_agent(ag, depth_norm)
        w_tools, w_mapping = inmemory_tools(want_tools, include_web=bool(tavily_key))

        # توجيه تخصصي لكل وكيل مستمد من عقد المشروع + القدوة + الخطة القبلية
        base_sys = str(ag.get("system_prompt") or ag.get("systemPrompt") or "").strip()
        if not base_sys:
            base_sys = f"أنت {ag_name} التخصصي في مكتبة الشاملة. استخرج الشواهد الموثقة بدقة من نطاق كتبك."
        role_hints: List[str] = []
        ag_low = (ag_name + " " + ag_id).lower()
        if bp_anchors:
            role_hints.append("• ألفاظ تراثية ومفاتيح بحث مقترحة: " + " ؛ ".join(bp_anchors))
        if bp_subs:
            role_hints.append("• فروع المسألة الواجب فحصها في نطاقك: " + " ؛ ".join(bp_subs[:8]))
        if bp_hadiths and any(k in ag_low for k in ("حديث", "طرق", "تخريج", "علل", "hadith", "turuq", "takhrij")):
            role_hints.append("• أحاديث محورية يُلزم تخريجها من الأصول: " + " ؛ ".join(bp_hadiths))
        if any(k in ag_low for k in ("حديث", "طرق", "تخريج", "علل", "hadith", "turuq", "takhrij")):
            role_hints.append(
                "• **قاعدة التخريج الأصيل الإلزامية (حظر التخريج بالواسطة):** يُمنع منعًا باتًا الاكتفاء في تخريج أي حديث أو أثر بكتب الجمع والأطراف والزوائد والمتأخرين (مثل: مشكاة المصابيح، كنز العمال، جامع الأصول، إتحاف المهرة، بلوغ المرام، التلخيص الحبير، مجمع الزوائد، الجامع الصغير). "
                "افتح الديوان المسند الأصيل مباشرةً (صحيح البخاري، صحيح مسلم، سنن أبي داود، جامع الترمذي، سنن النسائي، سنن ابن ماجه، مسند أحمد، الموطأ، مصنف عبد الرزاق، مصنف ابن أبي شيبة، صحيح ابن حبان، صحيح ابن خزيمة، المستدرك، السنن الكبرى للبيهقي، المراسيل لأبي داود) واستخرج منه: اللفظ الحرفي، الكتاب والباب، رقم الحديث والجزء والصفحة، مع تمييز المتصل من المعلّق والمرسل والموقوف، ونقل حكم أئمة الحديث والنقاد عليه من كتب العلل والشروح."
            )
        if bp_athars and any(k in ag_low for k in ("سلف", "صحابة", "آثار", "مأثور", "salaf", "tafsir_mathur")):
            role_hints.append("• آثار الصحابة والسلف المطلوب تتبعها: " + " ؛ ".join(bp_athars))
        if bp_roots and any(k in ag_low for k in ("لغة", "غريب", "معاجم", "lugha")):
            role_hints.append("• جذور لغوية مطلوب ضبطها من المعاجم: " + " ، ".join(bp_roots))
        ext_target = int(ag.get("extract_count") or 0)
        if ext_target > 0:
            role_hints.append(f"• سعة الشواهد المستهدفة في نطاقك: حتى {ext_target} شاهدًا/مقطعًا بحسب ما يظهر من الأدوات.")

        books_hdr = ("• نطاق كتبك المعتمدة:\n  " + " ؛ ".join(ag_books[:20])) if ag_books else ""
        death_hdr = ""
        if death_min or death_max:
            death_hdr = f"• الحد الزمني الحتمي للوفاة: من {death_min or 'البداية'}هـ حتى {death_max or '∞'}هـ (مفروض على الأدوات)."

        worker_sys = (
            f"{base_sys}\n\n"
            f"### ضوابط مهمتك التوازية لإعانة القائد:\n"
            f"- {depth_worker_rule}\n"
            f"- **قاعدة حظر الاستكمال من الذاكرة على المقتطفات المبتورة (Snippet-Extrapolation Guard — إلزامية):** "
            f"مقتطفات `search_library` مبتورة الطرفين وقد تُسقط عنوان الباب أو رقم الطبقة أو بقية الأسماء والشروط؛ "
            f"لذلك **يُمنع منعًا باتًا** إكمال أي معلومة غير ظاهرة حرفيًا في المقتطف (مثل: ترتيب طبقة شاعر عند ابن سلام، أو أسماء أقرانه، أو سنة وفاة، أو قيد مذهب، أو شرط مسألة) من ذاكرتك! "
            f"افتح الصفحة كاملة فورًا عبر `read_pages_batch` وتثبّت من `heading_chain` والمتن الكامل قبل كتابة أي رقم طبقة أو اسم أو حكم.\n"
            f"{books_hdr}\n"
            f"{death_hdr}\n"
            + ("\n".join(role_hints) + "\n" if role_hints else "")
            + "- استعمل أدوات الشاملة المتاحة لك داخل نطاق كتبك، وافتح الصفحات المحورية بـ `read_pages_batch`.\n"
            "- التزم الصدق الحرفي المطلق: كل نقل يكون بصيغة «اسم الكتاب (الجزء-الصفحة) بأرقام لاتينية» ومن مخرجات الأدوات فقط؛ وما لم تجده في نطاقك فصرّح «لم أقف عليه في النطاق».\n"
            "- لا تكتب بحثًا كاملًا خارج تخصصك؛ قدّم للقائد بطاقات الشواهد الحرفية وخلاصة اختصاصك فقط."
        )
        worker_user = f"المسألة البحثية المطلوبة:\n{question[:2400]}"
        if blueprint_plan_text:
            worker_user += f"\n\nخطة ومراسي المشروع الإرشادية (التزم بما يخصّ تخصصك فيها):\n{blueprint_plan_text[:1800]}"

        if tid:
            trace_event(
                tid, stage="agent", action="unified_worker_start",
                label=f"انطلاق وكيل: {ag_name} ({len(ag_books)} كتابًا · {ag_eff_rounds} جولات)",
                model=ag_model,
            )
        try:
            w_out = mcp_model_loop(
                key=api_key,
                model=ag_model,
                request=request,
                messages=[{"role": "user", "content": worker_user}],
                tools=w_tools,
                mapping=w_mapping,
                thinking_level=ag_think,
                guidance=worker_sys,
                max_rounds=ag_eff_rounds,
                temperature=float(ag.get("temp") if ag.get("temp") is not None else 0.2),
                enforced_death_min=death_min,
                enforced_death_max=death_max,
                enforced_book_ids=scoped_ids or None,
                allowed_read_book_ids=all_project_read_ids or None,
                research_depth=depth_norm,
                tavily_key=tavily_key or None,
                collect_citations=True,
            )
            w_text = str(w_out.get("text") or "").strip()
            w_cits = list(w_out.get("citations") or [])
            w_rnds = int(w_out.get("rounds") or 0)
            w_sec = round(time.monotonic() - wt0, 1)
            if tid:
                trace_event(
                    tid, stage="agent", action="unified_worker_done",
                    label=f"اكتمل وكيل: {ag_name} في {w_sec}ث ({w_rnds} جولات · {len(w_cits)} شاهدًا)",
                    model=ag_model,
                    latency_ms=float(w_sec * 1000.0),
                )
            print(
                f"  ✅ [Worker] «{ag_name}» ({ag_model}) في {w_sec}ث — {w_rnds} جولات، {len(w_cits)} شاهدًا، {len(w_text)} حرفًا",
                flush=True,
            )
            return {
                "idx": idx,
                "ok": True,
                "name": ag_name,
                "model": ag_model,
                "rounds": w_rnds,
                "citations": w_cits,
                "text": w_text,
                "elapsed_sec": w_sec,
                "books_count": len(ag_books),
            }
        except Exception as _werr:
            w_sec = round(time.monotonic() - wt0, 1)
            print(f"  ⚠️ [Worker] تعذر «{ag_name}» في {w_sec}ث: {_werr}", flush=True)
            if tid:
                trace_event(
                    tid, stage="agent", action="unified_worker_error",
                    label=f"تعذر وكيل: {ag_name} ({str(_werr)[:100]})",
                    model=ag_model,
                )
            return {
                "idx": idx,
                "ok": False,
                "name": ag_name,
                "model": ag_model,
                "rounds": 0,
                "citations": [],
                "text": "",
                "elapsed_sec": w_sec,
                "books_count": len(ag_books),
                "error": str(_werr)[:200],
            }

    max_par = max(1, min(len(workers), 6))
    with_trace_fn = hooks.get("with_trace")
    _worker_entry = with_trace_fn(_run_one, tid) if (callable(with_trace_fn) and tid) else _run_one
    results: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_par) as ex:
        futs = [ex.submit(_worker_entry, (i, ag)) for i, ag in enumerate(workers)]
        for f in futs:
            try:
                results.append(f.result())
            except Exception as _fe:
                print(f"  ⚠️ [Worker Pool] خطأ غير متوقع: {_fe}", flush=True)

    results.sort(key=lambda r: r.get("idx", 0))
    merged_cits: List[Dict[str, Any]] = []
    seen_cits: set = set()
    subagents_meta: List[Dict[str, Any]] = []
    dossier_sections: List[str] = []
    used_chars = 0

    for r in results:
        cits = r.get("citations") or []
        for c in cits:
            if not isinstance(c, dict):
                continue
            ck = (
                c.get("book_id"),
                str(c.get("part_raw") if c.get("part_raw") not in (None, "") else (c.get("vol") or "")),
                str(c.get("page_num_raw") if c.get("page_num_raw") is not None else (c.get("page") or "")),
            )
            if ck not in seen_cits:
                seen_cits.add(ck)
                merged_cits.append(c)
        subagents_meta.append({
            "name": r["name"],
            "model": r["model"],
            "rounds": r["rounds"],
            "citations_count": len(cits),
            "books_count": r["books_count"],
            "elapsed_sec": r["elapsed_sec"],
            "ok": r["ok"],
            "report_preview": (r.get("text") or "")[:600],
        })
        body = (r.get("text") or "").strip()
        if body and used_chars < total_dossiers_cap:
            slice_txt = body[:per_worker_char_cap]
            sec = f"#### 📘 تقرير «{r['name']}» ({len(cits)} شاهدًا متحققًا · {r['rounds']} جولات):\n{slice_txt}"
            if used_chars + len(sec) <= total_dossiers_cap:
                dossier_sections.append(sec)
                used_chars += len(sec)

    total_sec = round(time.monotonic() - t0, 1)
    ok_cnt = sum(1 for r in results if r.get("ok") and (r.get("text") or r.get("citations")))
    print(
        f"👥 [Unified Parallel Workers Done] أنجز {ok_cnt}/{len(workers)} وكلاء بالتوازي في {total_sec}ث "
        f"(إجمالي الشواهد: {len(merged_cits)}، حجم الملفات للقائد: {used_chars} حرفًا)",
        flush=True,
    )
    if tid:
        trace_event(
            tid, stage="workers", action="workers_dispatch_done",
            label=f"اكتمل عمل {ok_cnt}/{len(workers)} وكلاء بالتوازي في {total_sec}ث ({len(merged_cits)} شاهدًا محققًا للقائد)",
            latency_ms=float(total_sec * 1000.0),
        )

    dossiers_block = ""
    if dossier_sections:
        dossiers_block = (
            "\n\n### 📋 تقارير وشواهد الوكلاء التخصصيين (أُنجزت بالتوازي من أمهات الشاملة داخل نطاق كل وكيل):\n"
            + "\n\n".join(dossier_sections)
        )
    return dossiers_block, merged_cits, subagents_meta, total_sec


def pre_research_blueprint(
    *,
    question: str,
    api_key: str,
    discipline: Optional[Dict[str, Any]],
    seed_books: List[str],
    hooks: Dict[str, Callable[..., Any]],
    model_id: str = "google/gemini-4-neon",
    death_min: Optional[int] = None,
    death_max: Optional[int] = None,
    event_year_min: Optional[Any] = None,
    event_year_max: Optional[Any] = None,
    allow_tarjih: bool = True,
    benchmark_plan: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """مهندس الخطة ومراسي البحث القبلية عبر Gemini 4 Neon + مسح فهارس الشاملة (<0.5ث)."""
    t0 = time.monotonic()
    q_str = str(question or "").strip()
    if len(q_str) < 8 or not api_key:
        return {"ok": False, "skipped": True}

    import shamela_local_mcp

    toc_anchors: List[Dict[str, Any]] = []
    if discipline and discipline.get("shamela_category"):
        try:
            _q_words = [w for w in re.split(r"[\s،,؟?؛:.()\[\]«»\"'—-]+", q_str) if len(w) >= 3]
            _toc_stop = {
                "بحث", "ابحث", "مسألة", "مساله", "تحقيق", "تحرير", "بيان", "حكم", "مقارن", "علمي", "شامل",
                "حول", "بين", "عند", "في", "من", "على", "عن", "هل", "وما", "كيف", "أريد", "اريد",
                "بالتفصيل", "تفصيل", "مفصل", "بالتحقيق", "مع", "ثمرة", "الخلاف", "المسألة", "المساله",
                "القول", "الأقوال", "دراسة", "تأصيلية", "تأصيل", "موسع", "موسعة", "عرض", "مناقشة",
            }
            _syn_map = {
                "الامتثال": "الفعل", "امتثال": "الفعل", "الاداء": "الفعل", "الأداء": "الفعل",
                "التمكن": "وقت", "تمكن": "وقت", "الوقوع": "الفعل",
            }
            _q_core: List[str] = []
            for w in _q_words:
                if w in _toc_stop:
                    continue
                w2 = _syn_map.get(w, w)
                if w2 not in _q_core:
                    _q_core.append(w2)
                if len(_q_core) >= 4:
                    break
            _toc_q = " ".join(_q_core) if _q_core else q_str[:60]
            _ts = shamela_local_mcp.search_toc_across_books(
                query=_toc_q,
                category=discipline["shamela_category"],
                death_min=death_min,
                death_max=death_max,
                max_hits=16,
                per_book_limit=2,
            )
            if _ts.get("status") == "ok":
                toc_anchors = list(_ts.get("results") or [])[:16]
            if not toc_anchors and len(_q_core) >= 2:
                _ts2 = shamela_local_mcp.search_toc_across_books(
                    query=" ".join(_q_core[:2]),
                    category=discipline["shamela_category"],
                    death_min=death_min,
                    death_max=death_max,
                    max_hits=16,
                    per_book_limit=2,
                )
                if _ts2.get("status") == "ok":
                    toc_anchors = list(_ts2.get("results") or [])[:16]
            if not toc_anchors and isinstance(benchmark_plan, dict):
                _b_ancs = [str(x).strip() for x in (benchmark_plan.get("classical_anchors") or []) if str(x).strip()]
                if _b_ancs:
                    _ts3 = shamela_local_mcp.search_toc_across_books(
                        query=_b_ancs[0][:60],
                        category=discipline["shamela_category"],
                        death_min=death_min,
                        death_max=death_max,
                        max_hits=16,
                        per_book_limit=2,
                    )
                    if _ts3.get("status") == "ok":
                        toc_anchors = list(_ts3.get("results") or [])[:16]
        except Exception as _te:
            print(f"🧭 [Pre-Blueprint TOC] تعذر المسح المبدئي: {_te}", flush=True)

    toc_lines = ""
    if toc_anchors:
        toc_lines = "\n### مظانّ حقيقية التُقطت لتوّها من فهارس الشاملة:\n" + "\n".join(
            f"- #{h['book_id']} {h['title']} ({h.get('author') or ''}) ← «{h['heading'][:75]}» | {h.get('citation') or ''}"
            for h in toc_anchors
        )

    disc_label = discipline["label"] if discipline else "بحث علمي شرعي وتراثي عام"
    disc_baskets = discipline.get("baskets") if discipline else ""
    disc_method = discipline.get("methodology") if discipline else ""
    constraints = []
    if death_min or death_max:
        constraints.append(
            f"نطاق وفيات المؤلفين المسموح: من {death_min or 'البداية'}هـ إلى {death_max or '∞'}هـ (ممنوع طلب أي مؤلف خارج هذا النطاق!)."
        )
    if event_year_min or event_year_max:
        constraints.append(f"نطاق سنوات الحوادث المطلوب: من {event_year_min or 'البداية'}هـ إلى {event_year_max or 'النهاية'}هـ.")
    constraints.append("الترجيح: " + ("مطلوب بدليل منضبط." if allow_tarjih else "ممنوع الترجيح الإلزامي — عرض محايد للأقوال."))

    sys_prompt = (
        "أنت «مهندس خطة ومراسي بحث» ومحكّم علمي رفيع المستوى في التراث الإسلامي.\n"
        "مهمتك قبل أن يبدأ النموذج الباحث عمله هي رسم **خطة تنفيذية مركّزة ومراسي إلزامية** "
        "تجعل المسودة الأولى تخرج رصينةً ومستوعبةً لجميع المدارس والأمهات بلا فجوات ولا تناقض.\n"
        "أخرج خطة موجزة ومنظمة بنقاط واضحة بالعربية (بحد أقصى 450 كلمة — بدون مقدمات إنشائية ولا كتابة للبحث نفسه) تضمّ هذه البنود الخمسة فقط:\n"
        "1. **تحرير محل النزاع والاحترازات:** (ما يدخل في المسألة وما يخرج عنها).\n"
        "2. **المدارس/المذاهب وسلة الأمهات الإلزامية:** (سمِّ المدارس الواجب تغطيتها وأهم الكتب من الشاملة — مع الاستفادة من مظانّ الفهارس المرفقة بأرقامها).\n"
        "3. **كلمات ومفاتيح القفز الفهرسي (`search_toc_across_books` / `search_library`):** (3–5 عبارات بحث دقيقة قصيرة).\n"
        "4. **الأدلة والمناقشات والمحاور الجوهرية الواجب استيفاؤها:** (مع التزام قالب الصياغة المنهجي للفن).\n"
        "5. **ثمرة الخلاف وضوابط الاتساق:** (تنبيهات مانعة لاضطراب النسبة بين صلب البحث والخلاصة)."
    )
    bench_guidance = _format_benchmark_guidance(benchmark_plan, for_critic=False)
    user_prompt = (
        f"سؤال الباحث:\n{q_str[:2500]}\n\n"
        f"الفن التخصصي: {disc_label}\n"
        f"قيود العقد:\n" + "\n".join(f"- {c}" for c in constraints) + "\n"
        + (f"\nسلال أمهات الفن المعتمدة:\n{disc_baskets}\n" if disc_baskets else "")
        + (f"\nقالب الصياغة المنهجي المعتمد لهذا الفن:\n{disc_method}\n" if disc_method else "")
        + (f"\nرفّ انطلاق المشروع:\n{' ؛ '.join(seed_books[:18])}\n" if seed_books else "")
        + bench_guidance
        + toc_lines
    )
    msgs = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_prompt},
    ]
    plan_text = ""
    normalize_model_id = hooks["normalize_model_id"]
    call_openrouter_raw = hooks["call_openrouter_raw"]
    resolve_max_out = hooks["resolve_model_max_output_tokens"]
    used_model = normalize_model_id(model_id or "google/gemini-4-neon")
    for cand_model in list(dict.fromkeys([used_model, "google/gemini-4-neon", "google/gemini-3.8-flash"])):
        try:
            plan_text = call_openrouter_raw(
                model_id=cand_model,
                messages=msgs,
                api_key=api_key,
                temperature=0.2,
                max_tokens=resolve_max_out(cand_model),
                timeout=90,
                thinking_level="low",
            ) or ""
            if plan_text.strip():
                used_model = cand_model
                break
        except Exception as exc:
            print(f"🧭 [Pre-Blueprint] تعذر {cand_model}: {exc}", flush=True)
            continue

    dt = round(time.monotonic() - t0, 1)
    if not plan_text.strip():
        return {"ok": False, "elapsed_sec": dt, "toc_anchors": toc_anchors}
    print(
        f"🧭 [Pre-Blueprint] {used_model} رسم خطة ومراسي البحث ({disc_label}) في {dt}ث "
        f"(مظانّ فهرسية: {len(toc_anchors)}، طول الخطة: {len(plan_text.split())} كلمة)",
        flush=True,
    )
    return {
        "ok": True,
        "model": used_model,
        "discipline": disc_label,
        "plan_text": plan_text.strip(),
        "toc_anchors": toc_anchors,
        "elapsed_sec": dt,
    }


def silent_pre_display_critique(
    *,
    question: str,
    draft_text: str,
    api_key: str,
    hooks: Dict[str, Callable[..., Any]],
    model_id: str = "google/gemini-4-neon",
    death_min: Optional[int] = None,
    death_max: Optional[int] = None,
    event_year_min: Optional[Any] = None,
    event_year_max: Optional[Any] = None,
    allow_tarjih: bool = True,
    benchmark_plan: Optional[Dict[str, Any]] = None,
    depth_norm: str = "medium",
    aux_sciences: Optional[List[str]] = None,
    prose_words: Optional[int] = None,
    output_format: str = "footnotes",
) -> Dict[str, Any]:
    """تعقّب علمي صامت قبل عرض البحث عبر Gemini 4 Neon (حتى 160 ألف حرف بلا بتر)."""
    t0 = time.monotonic()
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", str(draft_text or ""))).strip()[:160000]
    if len(plain) < 400 or not api_key:
        return {"parsed_ok": False, "needs_revision": False, "skipped": True}

    _pw = int(prose_words) if prose_words is not None else _prose_word_count(draft_text)
    _aux_list = [str(x).strip() for x in (aux_sciences or []) if str(x).strip()]
    _want_takhrij = any(k in _aux_list for k in ("takhrij_grading", "takhrij", "hadith"))

    constraints = []
    if death_min or death_max:
        constraints.append(f"نطاق وفيات المؤلفين المسموح: من {death_min or 'البداية'}هـ إلى {death_max or '∞'}هـ (لا تطلب مؤلفًا خارج هذا النطاق!).")
    if event_year_min or event_year_max:
        constraints.append(f"نطاق سنوات الحوادث المطلوب: من {event_year_min or 'البداية'}هـ إلى {event_year_max or 'النهاية'}هـ.")
    constraints.append("الموقف النقدي: " + ("الترجيح المنضبط مطلوب عند الاقتضاء." if allow_tarjih else "عرض الأقوال بلا ترجيح إلزامي."))
    _depth_targets = {
        "brief": ("مختصر (1000–2000 كلمة)", 850),
        "medium": ("متوسط (2500–4500 كلمة)", 2200),
        "detailed": ("مطوّل استقصائي محكّم (6000–9000 كلمة)", 4800),
    }
    _dt_lbl, _dt_floor = _depth_targets.get(str(depth_norm or "medium"), _depth_targets["medium"])
    constraints.append(f"العمق المطلوب في العقد: {_dt_lbl} — عدد كلمات متن المسودة الفعلي الآن: {_pw} كلمة.")
    if _want_takhrij:
        constraints.append(
            "التخريج والحكم على الأحاديث (مُفعّل إلزاميًا في العقد): يُلزم تخريج كل حديث وأثر من دواوين السنة المسندة الأصيلة مباشرةً (البخاري، مسلم، أبي داود، الترمذي، النسائي، ابن ماجه، مسند أحمد، الموطأ، المصنفات، صحيح ابن حبان...) مع بيان درجة الحديث وعلته وتمييز المتصل من المعلّق والمرسل. يُعدّ الاكتفاء بكتب الجمع والواسطة (مشكاة المصابيح، كنز العمال، جامع الأصول، إتحاف المهرة، بلوغ المرام، التلخيص الحبير) خللًا منهجيًا يستوجب الإصلاح فورًا."
        )
    if str(output_format or "").strip().lower() == "academic_refereed":
        constraints.append(
            "أسلوب الإخراج: **مشروع بحثي أكاديمي محكّم (`academic_refereed`)** — يُلزم التحقق من وجود: (1) القسم المنهجي الافتتاحي (عنوان + 3 بدائل + إشكالية وتساؤلات + جدول الخارطة الهيكلية)، (2) جداول HTML مقارنة (`<table>`) منظّمة، (3) خاتمة مصنّفة وتوصيات، (4) ثبت المصادر والمراجع بوفيات المؤلفين هجريًا قبل الحواشي."
        )
    constraints.append(
        "حظر الفقرات الاستنباطية العارية من الذاكرة: أي فقرة تسوق معلومات علمية أو نباتية أو طبية أو جغرافية أو تاريخية أو ثقافية/أنثروبولوجية دون إحالات موثّقة من الشاملة (ولو تذرّعت بعبارات مثل «وبالنظر الاستنباطي الجامع…») تُعدّ خللًا توثيقيًا جسيمًا يجب رصده في attribution_notes وإلزام توثيقه من الشاملة أو حذفه."
    )
    cons_txt = "\n".join(f"- {c}" for c in constraints)

    sys_prompt = (
        "أنت ناقد ومحكّم علمي رفيع المستوى في جميع فنون التراث الإسلامي "
        "(الفقه وأصوله، الحديث وعلله، العقيدة، التفسير، التاريخ والحوليات، التراجم، واللغة).\n"
        "مهمتك الآن مراجعة «مسودة أولى» لبحث قبل عرضه على الباحث لتقويته وإغلاق فجواته الحقيقية "
        "(دون إعادة كتابة البحث).\n"
        "أخرج JSON صالحًا فقط بلا أي نص خارجه بهذه المفاتيح بالضبط:\n"
        "{\n"
        '  "scientific_score": رقم من 0 إلى 100 يقيّم العمق والاكتمال ودقة التخريج الأصيل والتمييز بين المنقول والتحرير,\n'
        '  "needs_revision": true إذا وجدت فجوة علمية حقيقية أو تقصير واضح في العمق المطلوب أو تخريج بالواسطة أو شرح مرسل بلا عزو أو خلل نسبة أو إغفال مذهب/مصدر أصيل، وfalse فقط إذا كان البحث محكمًا مستوفيًا بحق,\n'
        '  "verdict": "حكم علمي صارم وموجز في جملتين",\n'
        '  "gaps": ["فجوة حقيقية محددة: تقصير عن العمق المطوّل، أو حديث خُرّج بالواسطة (مثل مشكاة المصابيح/كنز العمال/جامع الأصول/إتحاف المهرة/بلوغ المرام) بدل أصله المسند، أو غياب الحكم على الحديث، أو مذهب/مصدر أصيل غاب", ...],\n'
        '  "attribution_notes": ["فقرة تحليلية أو وجه استدلال أو قاعدة بلا عزو لا يُعلم أهي منقولة أم من إنشاء النموذج، أو تعليقٌ في البخاري عُزي خطأً بلفظ «روى البخاري»، أو اضطراب في نسبة قول، أو إحالة غير مطابقة للكتاب/الصفحة", ...],\n'
        '  "strengths": ["نقطة قوة بارزة يجب الحفاظ عليها كما هي عند المراجعة", ...],\n'
        '  "actionable_steps": ["خطوة إصلاح محددة ومباشرة باسم المصدر الأصيل في الشاملة لاستبدال الإحالة الوسيطة أو سد الفجوة أو توثيق الفقرة العارية", ...]\n'
        "}\n"
        "قواعد صارمة:\n"
        "1. لا تختلق فجوة وهمية، ولا تطلب مؤلفًا خارج نطاق الوفاة المحدد في العقد.\n"
        "2. تحقّق بصرامة من أربعة معايير حاكمة: (أ) استيفاء العمق المطلوب في العقد (فبحثٌ مطوّلٌ تقلّ كلماته عن 4800 كلمة قاصرٌ حتمًا ولا يجوز منحه أكثر من 65/100)، (ب) تخريج الأحاديث من أصولها المسندة مباشرةً لا بالواسطة مع بيان درجة الحديث، (ج) التمييز الصريح بين المنقول عن الأئمة والتحرير الاستنباطي بحيث لا توجد شروح عارية بلا عزو، (د) دقة الإحالات للصحيحين وغيرها (تمييز المعلّق عن الموصول).\n"
        "3. ركّز على أهم 3–5 إصلاحات عالية الأثر، واجعل needs_revision = true متى وُجد تخريج بالواسطة أو قصور واضح في العمق أو شروح بلا عزو.\n"
        "4. لا تجعل needs_revision = false إلا إذا بلغت المسودة 88/100 فأعلى واستوفت العمق والتخريج الأصيل والتوثيق."
    )
    bench_critic_txt = _format_benchmark_guidance(benchmark_plan, for_critic=True)
    user_prompt = (
        f"سؤال الباحث:\n{(question or '(غير متوفر)')[:2000]}\n\n"
        f"قيود عقد المشروع:\n{cons_txt}"
        f"{bench_critic_txt}\n\n"
        f"مسودة البحث المراد تدقيقها صامتًا قبل العرض:\n{plain}"
    )
    msgs = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_prompt},
    ]
    raw = ""
    normalize_model_id = hooks["normalize_model_id"]
    call_openrouter_raw = hooks["call_openrouter_raw"]
    resolve_max_out = hooks["resolve_model_max_output_tokens"]
    parse_critique_json = hooks["parse_audit_critique_json"]
    used_model = normalize_model_id(model_id or "google/gemini-4-neon")
    for cand_model in list(dict.fromkeys([used_model, "google/gemini-4-neon", "google/gemini-3.8-flash"])):
        try:
            raw = call_openrouter_raw(
                model_id=cand_model,
                messages=msgs,
                api_key=api_key,
                temperature=0.2,
                max_tokens=resolve_max_out(cand_model),
                timeout=120,
                thinking_level="low",
            ) or ""
            if raw.strip():
                used_model = cand_model
                break
        except Exception as exc:
            print(f"🛡️ [Silent Critic] تعذر {cand_model}: {exc}", flush=True)
            continue

    parsed = parse_critique_json(raw or "")
    needs_rev = False
    if parsed.get("parsed_ok"):
        _sc_val = int(parsed.get("scientific_score") or 0)
        _gaps_n = len([x for x in (parsed.get("gaps") or []) if str(x).strip()])
        _attr_n = len([x for x in (parsed.get("attribution_notes") or []) if str(x).strip()])
        _steps_n = len([x for x in (parsed.get("actionable_steps") or []) if str(x).strip()])
        try:
            _m_nr = re.search(r'"needs_revision"\s*:\s*(true|false)', raw or "", re.I)
            if _m_nr:
                needs_rev = (_m_nr.group(1).lower() == "true")
            else:
                needs_rev = (_sc_val < 88)
        except Exception:
            needs_rev = (_sc_val < 88)
        has_actionable = bool(_gaps_n or _attr_n or _steps_n)
        # عتبة ذكية (1.15.4): لا تُهدر دقيقتان على إصلاح صامت لمسودة قوية (>= 88/100) ما لم تتعدد فجواتها الجوهرية
        if not has_actionable:
            needs_rev = False
        elif _sc_val >= 88 and (_gaps_n + _attr_n) < 3:
            needs_rev = False
    parsed["needs_revision"] = bool(needs_rev)
    parsed["model"] = used_model
    parsed["elapsed_sec"] = round(time.monotonic() - t0, 1)
    return parsed


def _extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    """استخراج أول كائن JSON صالح من نص قد يحوي أسوار ```json ... ``` أو حاشية قبلية/بعدية."""
    txt = (raw_text or "").strip()
    if not txt:
        return None
    m_fence = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", txt, re.I)
    candidates = []
    if m_fence:
        candidates.append(m_fence.group(1))
    first_b = txt.find("{")
    last_b = txt.rfind("}")
    if first_b != -1 and last_b > first_b:
        candidates.append(txt[first_b : last_b + 1])
    for cand in candidates:
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict):
                return obj
        except Exception:
            continue
    return None


def _find_span_flexible(text: str, needle: str) -> Optional[Tuple[int, int]]:
    """البحث عن عبارة داخل النص بمطابقة حرفية أولًا ثم بمطابقة مرنة للمسافات والأسطر."""
    n = (needle or "").strip()
    if len(n) < 8:
        return None
    idx = text.find(n)
    if idx != -1:
        return (idx, idx + len(n))
    parts = [re.escape(tok) for tok in re.split(r"\s+", n) if tok]
    if not parts:
        return None
    pat = r"\s+".join(parts)
    m = re.search(pat, text)
    if m:
        return (m.start(), m.end())
    return None


def _advance_past_closing_tag(text: str, pos: int) -> int:
    """إذا وقع الموضع داخل وسم HTML كـ <h3> أو <p>، نتقدم إلى ما بعد وسم الإغلاق حتى لا يُشق الوسم."""
    tail = text[pos : pos + 600]
    m = re.search(r"</(?:h[1-6]|p|li|blockquote|div|section)\s*>", tail, re.I)
    if m:
        # تأكد أنه لا يسبقه وسم فتح جديد من النوع نفسه قبل الإغلاق
        open_before = re.search(r"<(?:h[1-6]|p|li|blockquote|div|section)\b", tail[: m.start()], re.I)
        if not open_before:
            return pos + m.end()
    nl = text.find("\n", pos)
    return (nl + 1) if nl != -1 else pos


def _find_safe_append_point(text: str) -> int:
    """موضع آمن لإدراج استدراك قبل الخاتمة أو قبل قسم الحواشي حتى لا تتبعثر الهوامش."""
    for pat in (
        r"<h[2-4][^>]*>[^<]*(?:الخاتمة|الخلاصة)[^<]*</h[2-4]>",
        r"\n##+\s*[^\n]*(?:الخاتمة|الخلاصة)",
        r"<(?:section|div|footer)[^>]+class=[\"'][^\"']*footnote",
        r"<hr\b[^>]*>\s*(?:<h[2-4][^>]*>)?\s*(?:الهوامش|الحواشي|المراجع|المصادر)",
        r"\n\s*(?:##+\s*)?(?:الهوامش|الحواشي|المصادر والمراجع)\s*\n",
        r"\n\[\^1\]:",
    ):
        m = re.search(pat, text, re.I)
        if m:
            return m.start()
    return len(text)


def apply_surgical_patch(draft: str, patch_raw: str) -> Tuple[str, int]:
    """تطبيق حزمة تعديلات JSON جراحية موضعيًا في بايثون خلال <10ms بلا إعادة كتابة كاملة للمقال (v1.15.28):
    يدعم replacements وinsertions وحقن حواشٍ مرقّمة جديدة `footnotes` داخل ذيل `<ol>` بدل الإحالات القوسية العارية في المتن."""
    obj = _extract_json_object(patch_raw)
    if not obj:
        return draft, 0
    repls = obj.get("replacements") if isinstance(obj.get("replacements"), list) else []
    ins_list = obj.get("insertions") if isinstance(obj.get("insertions"), list) else []
    new_fns = obj.get("footnotes") if isinstance(obj.get("footnotes"), list) else []
    if not repls and not ins_list and not new_fns:
        return draft, 0

    out = draft
    applied = 0
    _ar_d = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

    # تحديد أكبر رقم حاشية قائم لإضافة الحواشي الجديدة بتسلسل صحيح
    _existing_fn_nums = [int(n) for n in re.findall(r'id=["\']fn(\d+)["\']', out, re.I)]
    next_fn = (max(_existing_fn_nums) + 1) if _existing_fn_nums else 1
    fn_key_to_num: Dict[str, int] = {}
    appended_li_html: List[str] = []

    for f_item in new_fns[:16]:
        if not isinstance(f_item, dict):
            continue
        f_key = str(f_item.get("key") or f_item.get("id") or "").strip()
        f_txt = str(f_item.get("text") or f_item.get("html") or "").strip()
        if not f_txt or len(f_txt) < 6:
            continue
        f_num = next_fn
        next_fn += 1
        if f_key:
            fn_key_to_num[f_key] = f_num
        ar_num = str(f_num).translate(_ar_d)
        f_txt_clean = re.sub(r"^<li\b[^>]*>|</li>$", "", f_txt, flags=re.I).strip()
        f_txt_clean = re.sub(r"^<sup>\s*<small>\s*\([0-9٠-٩]+\)\s*</small>\s*</sup>\s*", "", f_txt_clean, flags=re.I).strip()
        appended_li_html.append(f'<li id="fn{f_num}"><sup><small>({ar_num})</small></sup> {f_txt_clean}</li>')

    def _subst_fn_tokens(s: str) -> str:
        if not fn_key_to_num or "{{" not in s:
            return s
        def _rep(m):
            k = m.group(1).strip()
            num = fn_key_to_num.get(k)
            if not num:
                return ""
            return f"<sup><small>({str(num).translate(_ar_d)})</small></sup>"
        return re.sub(r"\{\{\s*FN\s*:\s*([^}]+)\}\}", _rep, s)

    for item in repls[:14]:
        if not isinstance(item, dict):
            continue
        find_s = str(item.get("find") or "").strip()
        rep_s = _subst_fn_tokens(str(item.get("replace") or "").strip())
        if len(find_s) < 10 or not rep_s or find_s == rep_s:
            continue
        span = _find_span_flexible(out, find_s)
        if span:
            out = out[: span[0]] + rep_s + out[span[1] :]
            applied += 1

    for item in ins_list[:10]:
        if not isinstance(item, dict):
            continue
        anchor_s = str(item.get("anchor") or item.get("after_heading") or "").strip()
        block_s = _subst_fn_tokens(str(item.get("html") or item.get("content") or "").strip())
        if len(block_s) < 25:
            continue
        ins_pos = None
        if anchor_s:
            span = _find_span_flexible(out, anchor_s)
            if span:
                ins_pos = _advance_past_closing_tag(out, span[1])
        if ins_pos is None:
            ins_pos = _find_safe_append_point(out)
        out = out[:ins_pos].rstrip() + "\n\n" + block_s + "\n\n" + out[ins_pos:].lstrip()
        applied += 1

    if appended_li_html:
        li_blob = "\n".join(appended_li_html)
        m_close_ol = re.search(r"</ol>\s*$", out, re.I)
        if m_close_ol:
            out = out[: m_close_ol.start()].rstrip() + "\n" + li_blob + "\n" + out[m_close_ol.start() :]
        else:
            out = out.rstrip() + "\n<hr>\n<ol>\n" + li_blob + "\n</ol>"
        applied += len(appended_li_html)

    return out, applied


def run_unified_mcp_research(
    *,
    req: Any,
    request: Any,
    search_query: str,
    mcp_contract: Dict[str, Any],
    group_director: Optional[Dict[str, Any]],
    active_agents: List[Dict[str, Any]],
    api_key: str,
    hooks: Dict[str, Any],
) -> Dict[str, Any]:
    """منفّذ محرك MCP الموحد المعزول (v1.15.23):
    سقف جولات منضبط (3 مختصر / 6 متوسط / 9 مطوّل) + ضغط مخرجات الأدوات القديمة + خطة ومراسي قبلية
    + تحميل ديناميكي لـ 8 أدوات حادة + تعقب صامت قبل العرض مع دمج موضعي سريع."""
    t0 = time.monotonic()
    normalize_model_id = hooks["normalize_model_id"]
    parse_death_year = hooks["parse_death_year"]
    normalize_depth = hooks["normalize_research_depth"]
    resolve_tavily = hooks["resolve_tavily_key_for_req"]
    inmemory_tools = hooks["inmemory_almoghni_mcp_tools"]
    current_trace_id = hooks["current_trace_id"]
    trace_event = hooks["trace_event"]
    mcp_model_loop = hooks["mcp_model_loop"]
    strip_meta = hooks["strip_procedural_meta_sections"]
    print_finalize = hooks["mcp_print_finalize"]
    build_audit = hooks["build_research_audit"]
    call_openrouter_raw = hooks["call_openrouter_raw"]
    resolve_max_out = hooks["resolve_model_max_output_tokens"]
    mcp_print_rule = str(hooks.get("mcp_print_rule") or "")
    amendment_rule = str(hooks.get("amendment_critical_verify_rule") or "")

    tid = current_trace_id()
    grp = req.agent_group if isinstance(req.agent_group, dict) else {}
    group_name = str(grp.get("name") or mcp_contract.get("title") or "⚡ محرك MCP الموحد").strip()

    leader_model = normalize_model_id(
        (group_director or {}).get("model")
        or mcp_contract.get("engineer_model")
        or req.model
        or "~anthropic/claude-sonnet-latest"
    )
    leader_thinking = str(
        (group_director or {}).get("thinking")
        or req.thinking_level
        or "medium"
    ).strip() or "medium"

    death_min = parse_death_year(getattr(req, "death_min", None) or mcp_contract.get("death_min") or grp.get("death_min"))
    death_max = parse_death_year(req.death_max or mcp_contract.get("death_max") or grp.get("death_max"))
    ev_min = getattr(req, "event_year_min", None) or mcp_contract.get("event_year_min") or grp.get("event_year_min")
    ev_max = getattr(req, "event_year_max", None) or mcp_contract.get("event_year_max") or grp.get("event_year_max")
    depth_norm = normalize_depth(req.research_depth or mcp_contract.get("depth") or "medium") or "medium"
    allow_tarjih = bool(mcp_contract.get("allow_tarjih", True))
    output_format = str(mcp_contract.get("output_format") or ("footnotes" if req.print_format else "narrative")).strip().lower()
    is_academic_refereed = (output_format == "academic_refereed")
    want_print = (output_format != "narrative")
    # v1.15.72: إيقاف المحكّم القاسي قبل العرض (الاكتفاء بالناقد الصامت + الحقن الجراحي الموضعي)،
    # والاعتماد على تبويب «⚔️ التحقق والتحكيم» المستقل بعد العرض لفحص الحواشي النهائية بـ 3 جولات MCP حيّة
    # منعًا لتضييع +6 دقائق وإعادة الكتابة العمياء التي تُدخل إحالات جديدة غير مفحوصة.
    want_harsh_referee = False

    _sc_flag = mcp_contract.get("silent_pre_critic")
    if _sc_flag is None:
        _sc_flag = grp.get("silent_pre_critic")
    want_silent_critic = (bool(_sc_flag) if _sc_flag is not None else (depth_norm != "brief"))
    _pp_flag = mcp_contract.get("pre_research_plan")
    if _pp_flag is None:
        _pp_flag = grp.get("pre_research_plan")
    want_pre_plan = (bool(_pp_flag) if _pp_flag is not None else (depth_norm != "brief"))
    silent_critic_model = normalize_model_id(
        str(mcp_contract.get("silent_critic_model") or "google/gemini-4-neon").strip()
    )
    silent_repair_model = normalize_model_id(
        str(mcp_contract.get("silent_repair_model") or "google/gemini-4-neon").strip()
    )

    discipline_prof = detect_discipline_profile(mcp_contract, grp, search_query)
    active_tool_names = list(UNIFIED_MCP_CORE_TOOLS)
    if discipline_prof and discipline_prof.get("dossier_tool"):
        _dt_name = discipline_prof["dossier_tool"]
        if _dt_name not in active_tool_names:
            active_tool_names.append(_dt_name)
        for _comp in (discipline_prof.get("companion_dossier_tools") or []):
            if _comp and _comp not in active_tool_names:
                active_tool_names.append(_comp)

    seed_books: List[str] = []
    seen_sb = set()
    for _ag in ([group_director] if group_director else []) + list(active_agents or []):
        for _b in ((_ag or {}).get("booksScope") or (_ag or {}).get("books") or []):
            bs = str(_b or "").strip()
            if bs and bs not in seen_sb:
                seen_sb.add(bs)
                seed_books.append(bs)

    want_web = bool(getattr(req, "web_search", False))
    tavily_key = resolve_tavily(req, request) if want_web else ""
    tools, mapping = inmemory_tools(active_tool_names, include_web=bool(want_web and tavily_key))

    if tid:
        trace_event(
            tid, stage="server", action="unified_mcp_start",
            label=f"انطلاق محرك MCP الموحد ({leader_model} · {len(tools)} أدوات" + (f" · فن: {discipline_prof['label']}" if discipline_prof else "") + ")",
            model=leader_model,
            detail=f"عمق: {depth_norm} | وفاة: {death_min or '∞'}–{death_max or '∞'}هـ | خطة قبلية: {'نعم' if want_pre_plan else 'لا'} | تعقب صامت: {'نعم' if want_silent_critic else 'لا'}",
        )

    dialog_msgs = [{"role": m.role, "content": m.content} for m in req.messages
                   if m.role in ("user", "assistant") and (m.content or "").strip()]
    if dialog_msgs and dialog_msgs[-1]["role"] == "user" and len(dialog_msgs[-1]["content"].strip().split()) <= 3 and search_query:
        dialog_msgs[-1] = {"role": "user", "content": search_query}
    _effective_q = search_query or (dialog_msgs[-1]["content"] if dialog_msgs else "")

    # ── القدوة المرجعية (Reference Benchmark) قبل الخطة والبحث (v1.15.24) ──
    benchmark_plan: Dict[str, Any] = {}
    benchmark_meta: Optional[Dict[str, Any]] = None
    benchmark_directive = ""
    build_benchmark_fn = hooks.get("build_pre_research_benchmark")
    split_comps_fn = hooks.get("split_mcp_contract_comparisons")
    enrich_bench_fn = hooks.get("enrich_benchmark_with_mcp_contract")
    owner_id_fn = hooks.get("current_owner_id")
    load_keys_fn = hooks.get("load_provider_keys")
    if callable(build_benchmark_fn) and _effective_q and not getattr(req, "is_amendment", False):
        try:
            ref_bench_spec: Dict[str, Any] = {}
            if callable(split_comps_fn) and isinstance(mcp_contract, dict):
                ref_bench_spec, _ = split_comps_fn(mcp_contract)
            elif isinstance(mcp_contract.get("reference_benchmark"), dict):
                ref_bench_spec = mcp_contract.get("reference_benchmark") or {}
            elif isinstance(grp.get("reference_benchmark"), dict):
                ref_bench_spec = grp.get("reference_benchmark") or {}
            rb_mode = str(ref_bench_spec.get("mode") or "auto").strip().lower()
            has_custom_bench = bool(
                (ref_bench_spec.get("internal_shamela") or [])
                or (ref_bench_spec.get("external_tavily") or [])
                or (ref_bench_spec.get("user_docs") or [])
            )
            should_run_bench = (
                rb_mode != "none"
                and (has_custom_bench or (rb_mode == "auto" and depth_norm != "brief"))
            )
            if should_run_bench:
                _t_bm0 = time.monotonic()
                _owner_id = owner_id_fn(request) if callable(owner_id_fn) else "admin"
                _bm_tavily = tavily_key
                if not _bm_tavily and callable(load_keys_fn):
                    try:
                        _bm_tavily = str((load_keys_fn(_owner_id) or {}).get("tavily") or "").strip()
                    except Exception:
                        _bm_tavily = ""
                _rb_agent_cfg = (
                    (mcp_contract.get("comparison_agents") or {}).get("reference_benchmark_agent")
                    if isinstance(mcp_contract.get("comparison_agents"), dict) else None
                )
                if not isinstance(_rb_agent_cfg, dict):
                    _rb_agent_cfg = next(
                        (
                            a for a in (list(active_agents or []) + list(grp.get("agents") or []))
                            if isinstance(a, dict) and str(a.get("role") or a.get("kind") or "").strip().lower() in ("reference_benchmark_agent", "reference_benchmark")
                        ),
                        None,
                    )
                _bm_model = normalize_model_id(
                    str((_rb_agent_cfg or {}).get("model") or silent_critic_model or "google/gemini-4-neon").strip()
                )
                _bm_rtype = str(
                    mcp_contract.get("research_type")
                    or (discipline_prof.get("key") if discipline_prof else "")
                    or ""
                ).strip().lower()
                if tid:
                    trace_event(
                        tid, stage="benchmark", action="benchmark_start",
                        label=f"استخلاص خريطة القدوة المرجعية ({'مخصّصة' if has_custom_bench else 'تلقائية حسب الفن'} · {_bm_model})",
                        model=_bm_model,
                    )
                benchmark_plan = build_benchmark_fn(
                    _effective_q,
                    api_key,
                    model_id=_bm_model,
                    death_max=death_max,
                    research_type=_bm_rtype,
                    reference_benchmark=ref_bench_spec,
                    owner_id=_owner_id,
                    tavily_key=_bm_tavily,
                    benchmark_agent=_rb_agent_cfg if isinstance(_rb_agent_cfg, dict) else None,
                ) or {}
                if callable(enrich_bench_fn) and isinstance(mcp_contract, dict) and mcp_contract:
                    benchmark_plan, benchmark_directive = enrich_bench_fn(
                        benchmark_plan,
                        mcp_contract,
                        _effective_q,
                        owner_id=_owner_id,
                        tavily_key=_bm_tavily,
                        death_max=death_max,
                    )
                _bm_sec = round(time.monotonic() - _t_bm0, 1)
                if isinstance(benchmark_plan, dict) and str(benchmark_plan.get("_mode") or "").lower() != "none":
                    _subs_n = len(benchmark_plan.get("sub_issues") or [])
                    _had_n = len(benchmark_plan.get("required_hadiths") or [])
                    _ath_n = len(benchmark_plan.get("required_athars_salaf") or [])
                    _rt_n = len(benchmark_plan.get("required_roots") or [])
                    _anc_n = len(benchmark_plan.get("classical_anchors") or [])
                    if _subs_n or _had_n or _ath_n or _rt_n or _anc_n or benchmark_plan.get("plan_outline"):
                        benchmark_meta = {
                            "mode": "custom" if benchmark_plan.get("_custom_bench") else str(benchmark_plan.get("_mode") or rb_mode or "auto"),
                            "model": str(benchmark_plan.get("_bench_agent_model") or _bm_model),
                            "sources": list(benchmark_plan.get("_bench_sources") or []),
                            "sub_issues_count": _subs_n,
                            "hadiths_count": _had_n,
                            "athars_count": _ath_n,
                            "roots_count": _rt_n,
                            "anchors_count": _anc_n,
                            "elapsed_sec": _bm_sec,
                        }
                        print(
                            f"📐 [Unified Benchmark] اكتملت القدوة المرجعية ({benchmark_meta['mode']}) في {_bm_sec}ث: "
                            f"{_subs_n} فرعًا، {_had_n} أحاديث، {_ath_n} آثار، {_rt_n} جذور، {_anc_n} مراسٍ",
                            flush=True,
                        )
                        if tid:
                            trace_event(
                                tid, stage="benchmark", action="benchmark_done",
                                label=f"اكتملت القدوة المرجعية في {_bm_sec}ث ({_subs_n} فرعًا · {_had_n} حديثًا · {_anc_n} مرساة)",
                                model=benchmark_meta["model"],
                            )
        except Exception as _bme:
            print(f"📐 [Unified Benchmark] تعذرت القدوة المرجعية ({_bme}) — متابعة مباشرة", flush=True)

    blueprint_meta: Optional[Dict[str, Any]] = None
    blueprint_block = ""
    if want_pre_plan and _effective_q and not getattr(req, "is_amendment", False):
        try:
            if tid:
                trace_event(
                    tid, stage="plan", action="pre_blueprint_start",
                    label=f"رسم خطة ومراسي البحث قبليًا ({silent_critic_model}" + (f" · {discipline_prof['label']}" if discipline_prof else "") + ")",
                    model=silent_critic_model,
                )
            bp = pre_research_blueprint(
                question=_effective_q,
                api_key=api_key,
                discipline=discipline_prof,
                seed_books=seed_books,
                hooks=hooks,
                model_id=silent_critic_model,
                death_min=death_min,
                death_max=death_max,
                event_year_min=ev_min,
                event_year_max=ev_max,
                allow_tarjih=allow_tarjih,
                benchmark_plan=benchmark_plan,
            )
            if bp.get("ok") and bp.get("plan_text"):
                blueprint_meta = {
                    "model": bp.get("model") or silent_critic_model,
                    "discipline": bp.get("discipline") or "",
                    "toc_anchors_count": len(bp.get("toc_anchors") or []),
                    "elapsed_sec": bp.get("elapsed_sec") or 0.0,
                }
                _toc_hints = ""
                if bp.get("toc_anchors"):
                    _toc_hints = "\n\n#### مظانّ فهرسية مؤكدة التُقطت لتوّها من الشاملة (افتح أهمها مباشرةً بـ `read_pages_batch`):\n" + "\n".join(
                        f"- #{h['book_id']} {h['title']} ← «{h['heading'][:70]}» | {h.get('citation') or ''}"
                        for h in (bp.get("toc_anchors") or [])[:14]
                    )
                blueprint_block = (
                    "\n\n### 🧭 خطة ومراسي البحث الإلزامية (التزم بجميع محاورها ومدارسها من الجولة الأولى):\n"
                    + bp["plan_text"]
                    + _toc_hints
                )
                if tid:
                    trace_event(
                        tid, stage="plan", action="pre_blueprint_done",
                        label=f"اكتملت الخطة والمراسي القبلية في {bp.get('elapsed_sec', 0)}ث ({len(bp.get('toc_anchors') or [])} مظنّة فهرسية)",
                        model=bp.get("model") or silent_critic_model,
                    )
        except Exception as _bpe:
            print(f"🧭 [Pre-Blueprint] تعذر رسم الخطة القبلية ({_bpe}) — متابعة مباشرة", flush=True)

    # ── تشغيل الوكلاء التخصصيين المختارين بالتوازي لإعانة القائد (v1.15.26) ──
    specialist_workers = _select_specialist_workers(active_agents, grp)
    workers_dossiers_block = ""
    worker_seed_cits: List[Dict[str, Any]] = []
    subagents_meta: List[Dict[str, Any]] = []
    workers_elapsed_sec = 0.0
    if specialist_workers and _effective_q and not getattr(req, "is_amendment", False):
        _w_tav = tavily_key
        if not _w_tav and callable(load_keys_fn) and getattr(req, "web_search", False):
            try:
                _w_oid = owner_id_fn(request) if callable(owner_id_fn) else "admin"
                _w_tav = str((load_keys_fn(_w_oid) or {}).get("tavily") or "").strip()
            except Exception:
                _w_tav = ""
        workers_dossiers_block, worker_seed_cits, subagents_meta, workers_elapsed_sec = _dispatch_parallel_mcp_workers(
            workers=specialist_workers,
            question=_effective_q,
            depth_norm=depth_norm,
            api_key=api_key,
            request=request,
            hooks=hooks,
            death_min=death_min,
            death_max=death_max,
            tavily_key=_w_tav,
            benchmark_plan=benchmark_plan,
            blueprint_plan_text=(blueprint_block[:2000] if blueprint_block else ""),
            tid=tid,
        )

    time_line = ""
    if death_min or death_max:
        time_line = (
            f"\n- **الحد الزمني للمؤلفين (مفروض حتميًا على الأدوات):** "
            + (f"من سنة {death_min}هـ " if death_min else "")
            + (f"حتى سنة {death_max}هـ" if death_max else "")
            + " — لا تستشهد بأي مؤلف خارج هذا النطاق."
        )
    ev_line = ""
    if ev_min or ev_max:
        ev_line = f"\n- **نطاق سنوات الحوادث المطلوب:** من سنة {ev_min or 'البداية'}هـ إلى سنة {ev_max or 'النهاية'}هـ."
    books_line = _format_grouped_shelf(specialist_workers, seed_books)
    contract_scope_lines: List[str] = []
    _dom_opts = [str(x).strip() for x in (mcp_contract.get("domain_options") or []) if str(x).strip()]
    if _dom_opts:
        contract_scope_lines.append("- **التصنيف الذكي/الفروع المختارة في العقد:** " + "، ".join(_dom_opts))
    _aux_opts = [str(x).strip() for x in (mcp_contract.get("aux_sciences") or []) if str(x).strip() and str(x).strip() != "none"]
    if _aux_opts:
        contract_scope_lines.append("- **العلوم المساعدة الإلزامية المختارة:** " + "، ".join(_aux_opts))
    contract_scope_txt = ("\n" + "\n".join(contract_scope_lines)) if contract_scope_lines else ""
    disc_block = ""
    if discipline_prof:
        _comp_list = [c for c in (discipline_prof.get("companion_dossier_tools") or []) if c]
        _comp_hint = (f" + الأداة المرافقة: {', '.join(f'`{c}`' for c in _comp_list)}") if _comp_list else ""
        disc_block = (
            f"\n\n### قالب الفن التخصصي ({discipline_prof['label']}):\n"
            f"- **الأداة التخصصية المتاحة لك:** `{discipline_prof['dossier_tool']}`{_comp_hint} (تجلب أمهات المدارس والمحاور في ضربة واحدة) + `search_toc_across_books` (مسح فهارس الأمهات في أقل من ثانية).\n"
            f"- **سلال أمهات الفن المعتمدة:**\n{discipline_prof['baskets']}\n"
            f"- **منهجية التحرير والصياغة المطلوبة:**\n{discipline_prof['methodology']}"
        )
    tarjih_line = (
        "- **الموقف النقدي:** بيّن الأقوال أو الروايات ومستند كل منها، ثم رجّح بدليل علمي منضبط عند الاقتضاء."
        if allow_tarjih else
        "- **الموقف النقدي:** اعرض الأقوال والروايات بأمانة وتوثيق كامل دون ترجيح إلزامي (التزامًا برغبة الباحث)."
    )
    depth_line = {
        "brief": "- **العمق:** مختصر مركز ومحكم (1000–2000 كلمة) مباشر في صلب المطلوب.",
        "medium": "- **العمق:** متوسط متوازن ومستوعب (2500–4500 كلمة) يجمع الشمول والإحكام دون إطناب ولا اختصار مخل.",
        "detailed": (
            "- **العمق الإلزامي (بحث أكاديمي محكّم مطوّل — 6000 إلى 9000 كلمة من المتن الخالص غير الحواشي):**\n"
            "  • يُحظر الإيجاز التلخيصي أو الاكتفاء بجوابٍ مختصرٍ (1500–2500 كلمة)؛ بل يجب بسط كل مبحث بسطًا علميًا أكاديميًا محكّمًا يستوعب: (1) تحرير المصطلح ومحل النزاع والتقسيمات الدقيقة، (2) استقصاء أقوال العلماء والمذاهب والروايات داخل كل مذهب بنقول حرفية موثّقة «...»، (3) بسط الأدلة النقلية والعقلية ومناقشتها والإيرادات والاعتراضات والأجوبة، (4) تخريج كل حديث وأثر من أصوله المسندة والحكم عليه، (5) الفروع والضوابط والقواعد الحاكمة وثمرة الخلاف، (6) الخاتمة الموحّدة.\n"
            "  • لا حشو ولا تكرار؛ بل كثافة علمية حقيقية مستمدة من عشرات الشواهد التي جمعها الفريق وأدوات الشاملة."
        ),
    }.get(depth_norm, "")

    _want_takhrij_strict = any(k in _aux_opts for k in ("takhrij_grading", "takhrij", "hadith")) or (
        bool(discipline_prof) and discipline_prof.get("key") == "hadith"
    )
    takhrij_mandate = (
        "\n4. **قاعدة التخريج الأصيل والحكم على الأحاديث (حظر التخريج بالواسطة حظرًا قاطعًا):**\n"
        "   - **ممنوع منعًا باتًا** الاكتفاء في تخريج أي حديث أو أثر بكتب الجمع والأطراف والزوائد والمتأخرين "
        "(مثل: «مشكاة المصابيح»، «كنز العمال»، «جامع الأصول»، «إتحاف المهرة»، «بلوغ المرام»، «التلخيص الحبير»، «مجمع الزوائد»، «الجامع الصغير»، «الترغيب والترهيب»، «الدر المنثور»).\n"
        "   - افتح **الديوان المسند الأصيل** مباشرةً في الشاملة (صحيح البخاري، صحيح مسلم، سنن أبي داود، جامع الترمذي، سنن النسائي، سنن ابن ماجه، مسند أحمد، موطأ مالك، مصنف عبد الرزاق، مصنف ابن أبي شيبة، صحيح ابن حبان، صحيح ابن خزيمة، المستدرك، السنن الكبرى للبيهقي، المراسيل لأبي داود) وتحقق بنفسك من: اللفظ الحرفي، الكتاب والباب، رقم الحديث والجزء والصفحة في الطبعة نفسها.\n"
        "   - **الدقة في العزو للصحيحين وغيرهما:** ميّز تمييزًا صارمًا بين **الموصول المسند** و**المعلّق** و**المرسل** و**الموقوف**؛ فلا يُقال أبدًا «روى البخاري في الصحيح» فيما علّقه البخاري في التراجم، بل يُقال «علّقه البخاري في صحيحه بصيغة الجزم/التمريض (كتاب ...، باب ...) ووصله فلان...».\n"
        + (
            "   - **الحكم على الأحاديث وعللها (مطلوب إلزاميًا في عقد هذا المشروع):** عقب تخريج كل حديثٍ أو أثرٍ محوريٍّ من أصله المسند، اذكر بإيجازٍ علميٍّ محرّر **درجة الحديث ومداره وعلته** (إن وُجدت) مع عزو الحكم إلى أئمة النقد والشراح المعتمدين (البخاري، أحمد، أبو حاتم، الدارقطني، ابن حبان، ابن حجر، الذهبي...) من كتبهم المحققة في الشاملة.\n"
            if _want_takhrij_strict else ""
        )
    )
    attribution_mandate = (
        "5. **قاعدة التمييز الصارم بين المنقول والتحرير وحظر الاستنباط المرسَل من الذاكرة (منع الشرح العاري المبهم):**\n"
        "   - **كل قولٍ أو تعريفٍ أو تقسيمٍ أو وجه استدلالٍ أو معلومة نباتية/طبية/جغرافية/تاريخية/حضارية أو قاعدةٍ أو توجيهٍ لأثر** يجب نسبته صراحةً إلى صاحبه بحاشيةٍ فوريةٍ موثّقة من الشاملة (نقل حرفي بين «...» أو نقل بالمعنى مع عزو مباشر: ينظر: ...).\n"
        "   - **يُمنع منعًا باتًا** سرد فقراتٍ أو أبعادٍ بينيةٍ (مثل علم النبات والبيئة، أو الطب والصيدلة، أو البلدان، أو أنثروبولوجيا الحليّ والعادات، أو وجوه ردٍّ وقواعدَ أصولية/عقدية) من الذاكرة العامة بلا عزوٍ موثّقٍ من الشاملة! ولا يجوز أبدًا التستّر على المعلومات المرسَلة من الذاكرة بعبارات مموّهة مثل «وبالنظر الاستنباطي الجامع…».\n"
        "   - إن أردت تحرير مبحث بينيّ (نبات، طب، بلدان، فقه، حديث، حليّ) ولم تسعفك بطاقات الفريق، فاستدعِ فورًا `interdisciplinary_radar` و`search_library` و`read_pages_batch` لجلب النصوص التراثية الأصيلة (كـ*كتاب النبات* للدينوري، و*الحاوي* للرازي، و*معجم البلدان* لياقوت، و*المخصص* لابن سيده، و*أخبار مكة* للفاكهي...)؛ فإن لم يثبت شاهد تراثي لمعنى بعينه فاحذفه ولا تختلق فقرة من الذاكرة!\n"
        "   - وما كان من **جمعٍ أو تحريرٍ أو موازنةٍ استنباطية خالصة من الباحث** بعد إيراد النصوص، فليقتصر على الموازنة والتحليل لما سبق توثيقه حرفيًا دون إقحام أي معلومة خارجية جديدة بلا حاشية، مع تجنب ضمير المتكلم المفرد «يظهر لي» في البحث الأكاديمي المحكّم.\n"
        "   - **توحيد صيغة الحواشي:** كل إحالة مصدرية تكون داخل حاشيةٍ مرقّمة في ذيل البحث (`<sup><small>(١)</small></sup>` ← `<li id=\"fn1\">...</li>`)؛ ويُمنع إدراج إحالات قوسية عارية مثل `(فتح الباري 10/195)` داخل فقرات المتن.\n"
    )

    is_exhaustive_discipline = bool(discipline_prof and discipline_prof.get("key") == "tarikh")
    scan_rule = (
        "   - **للمسح التاريخي والاستقصائي عبر الحوليات:** استدعِ `scan_books_exhaustive` مع `book_ids` ونمط عربي مرن و`exclude_pattern`."
        if is_exhaustive_discipline else
        "   - **قاعدة انضباط السرعة:** لا تستدعِ `scan_books_exhaustive` في أبحاث الأصول والفقه والعقيدة والحديث المعتادة إلا عند طلب جرد استقصائي شامل لعشرات الكتب؛ واكتفِ بالأداة التخصصية (`usul_dossier`/`fiqh_dossier`...) + `search_toc_across_books` + `read_pages_batch` في جولات مركّزة ثم ابدأ التحرير مباشرةً."
    )

    benchmark_block = _format_benchmark_guidance(benchmark_plan, for_critic=False)
    if benchmark_directive:
        benchmark_block += "\n\n" + benchmark_directive[:4000]

    leader_team_note = (
        "0. **استثمار تقارير وشواهد الوكلاء التخصصيين (المرفقة أدناه):**\n"
        "   - لقد انطلق الوكلاء التخصصيون المختارون بالتوازي داخل نطاق كتب كل وكيل وسلموك تقاريرهم وشواهدهم المحققة أدناه.\n"
        "   - اعتمد على ما حققوه من نصوص حرفية وإحالات، واستدعِ أدوات الشاملة المتاحة لك للاستيثاق من أي نص مشكوك أو سدّ أي فجوة لم تكتمل أو استبدال أي تخريج حديثي وسيط بالأصل المسند مباشرةً.\n"
        "   - **منع كشف البنية الداخلية:** لا تذكر أبدًا في متن البحث عبارات مثل «وكيل الحنفية» أو «تقارير الفريق» أو «البطاقات»، بل اصهر المادة العلمية كلها في تحرير بحثي أكاديمي واحد متماسك.\n"
        if workers_dossiers_block else ""
    )

    unified_guidance = (
        f"أنت باحث محقق وقائد تحرير رفيع المستوى تقود مكتبة الشاملة عبر {len(tools)} أدوات MCP عالية الدقة"
        + (f" ويُعينك {len(subagents_meta)} وكيلًا تخصصيًا أنجزوا البحث الأولي بالتوازي." if workers_dossiers_block else ".")
        + "\n\n### منهجك البحثي المنضبط (دقة علمية عالية وتوثيق أصيل بلا واسطة):\n"
        f"{leader_team_note}"
        "1. **القفز المباشر عبر الدوسيه والفهارس (`usul_dossier`/`fiqh_dossier`... + `search_toc_across_books`):**\n"
        "   - استكمل أي محور لم يستوفِه الفريق عبر الأداة التخصصية للفن أو فتح المظانّ الفهرسية بـ `read_pages_batch`.\n"
        "2. **التثبّت المركّز (`read_pages_batch`, `search_library`, `search_in_book`):**\n"
        "   - استدعِ `read_pages_batch` لفتح الصفحات المحورية بسياقها الكامل (`prev_pages=1, next_pages=1`) واعتمد حقل `heading_chain`.\n"
        f"{scan_rule}\n"
        "3. **التحرير العلمي المحكم والانضباط الحجمي والصدق الحرفي المطلق:**\n"
        "   - ادخل في البحث مباشرةً بلا مقدمات إجرائية أو ذكر أسماء الأدوات أو الخطة أو الوكلاء.\n"
        "   - اجعل البحث محكمًا وكثيفًا علميًا بلا حشو إنشائي ولا تكرار للنصوص نفسها، والتزم التزامًا صارمًا بنطاق الكلمات المحدد في العقد.\n"
        "   - **قاعدة الصدق التوثيقي وصرامة الإحالة المباشرة:** لا تنقل نصًا ولا رقم جزء أو صفحة ولا سنة لم ترد في مخرجات الأدوات أو شواهد الفريق المحققة؛ وكل إحالة تكون بالصيغة القياسية الحرفية المفردة `(ج-ص)` للكتب متعددة الأجزاء أو `ص (ص)` للكتب ذات المجلد الواحد (تجنّب دمج صفحتين كـ `(6-424-426)` أو `(319-321)` لئلا يختلّ رقم الجزء أو يسقط الختم). وإذا ذكرت أثرًا أو قولًا من أمهات كتب أصول العقيدة كـ«شرح أصول اعتقاد أهل السنة والجماعة» للالكائي (#3276) و«التوحيد» لابن خزيمة (#4769) و«السنة» لعبد الله بن أحمد و«الإبانة الكبرى» لابن بطة، فارجع إلى الأصل مباشرةً وافتح صفحته بـ `read_pages_batch` ولا تنقل عنه بالواسطة من كتاب متأخر. واحرص على الاتساق التام بين صلب البحث والخلاصة.\n"
        "   - **ضوابط الوقاية العلمية الأربع قبل التسليم (ملزمة — v1.15.71):**\n"
        "     ١) **قفل الاقتباس الحرفي (`Verbatim Quote Lock`):** كل نص يُوضع بين علامتَي تنصيص «…» يُنسخ حرفيًا من مخرج `read_pages_batch` للكتاب المحال عليه وحده؛ ويُمنع منعًا باتًا تلفيق روايتين من كتابين مختلفين داخل اقتباس واحد (مثل خلط نسب طرفة بين *الشعر والشعراء* لابن قتيبة و*طبقات* ابن سلام).\n"
        "     ٢) **حارس تطابق الوعود وثبت المصادر (`Promise-to-Citation Guard`):** لا تذكر كتابًا (مثل *الكتاب لسيبويه*) أو خلافًا (كخلاف البصريين والكوفيين) في الإشكالية أو الخارطة الهيكلية أو ثبت المصادر ما لم تنقل عنه فعليًا في المتن بحاشية موثقة من الشاملة.\n"
        "     ٣) **ضبط الأحاديث والروايات التاريخية في أبحاث الأدب والتفسير:** متى استشهدتَ بحديث نبوي (كحديث في *مسند أحمد* أو *سنن الترمذي*) فتثبّت من لفظ كل كتاب على حدة وبَيِّن حال إسناده (كالانقطاع إن وُجد) ولا تخلط لفظَي مصدرين في سياق واحد.\n"
        "     ٤) **استدعاء `interdisciplinary_radar` للمفردات الطبيعية والطبية والمادية:** متى اشتمل الموضوع على نبات أو دواء أو حُليّ أو موضع جغرافي فاستدعِ `interdisciplinary_radar` لتوثيقه من أمهات التراث (كـ*النبات* للدينوري و*القانون* لابن سينا و*الجامع* لابن البيطار و*معجم البلدان* لياقوت) بدل الإغفال أو الإرسال من الذاكرة."
        f"{takhrij_mandate}"
        f"{attribution_mandate}"
        f"\n### عقد هذا المشروع:\n"
        f"- **المشروع:** {group_name}"
        f"{time_line}{ev_line}{contract_scope_txt}{books_line}\n"
        f"{tarjih_line}\n"
        f"{depth_line}"
        f"{disc_block}"
        f"{benchmark_block}"
        f"{blueprint_block}"
        f"{workers_dossiers_block}"
    )
    if is_academic_refereed:
        unified_guidance += (
            "\n\n══ ضبط الإخراج الأكاديمي المحكّم الموسوعي مع الحواشي المختومة (`academic_refereed` — ملزم بحروفه) ══\n"
            "أخرج البحث جاهزًا للنشر في مجلة علمية محكّمة بوسوم HTML نظيفة:\n"
            "١- **القسم الأول — البناء المنهجي والهيكلي الافتتاحي (إلزامي):** ابدأ بعنوان بحثي رئيس + **3 عناوين بديلة محكّمة**، ثم: إشكالية البحث وتساؤلاته، الأهمية والأهداف والمنهج، الدراسات السابقة والفجوة العلمية، ثم **جدول HTML للخارطة الهيكلية** (`<table class=\"academic-table\"><thead><tr><th>المبحث</th><th>محوره</th><th>أبرز المصادر التراثية</th></tr></thead><tbody>...</tbody></table>`).\n"
            "٢- **القسم الثاني — المباحث التحليلية الكثيفة والجداول المقارنة (إلزامي):** حرّر المباحث بفقرات HTML (`<p style=\"text-indent:30px\">...`) مرتّبة بوفيات المؤلفين، وأدرج **جداول HTML مقارنة منظّمة** (`<table class=\"academic-table\">`) حيثما اقتضى المقام (التقطيع العروضي وموسيقى البيت، فروق الروايات، التدرج المعجمي بوفيات اللغويين، مصفوفة المذاهب والأدلة، أو مقارنة طرق الحديث وفروق ألفاظه). يُسمح بوسم `<table>` هنا ويُطلب صراحةً.\n"
            "٣- **الحواشي المرقّمة المختومة في الذيل (ملزم لربط بطاقات الشاملة):** استعمل `<sup><small>(١)</small></sup>` في المتن بعد كل نقل أو معلومة نباتية أو تاريخية أو لغوية أو فقهية، وضع قائمة الحواشي في ختام الجواب تمامًا بعد `<hr><ol><li id=\"fn1\"><sup><small>(١)</small></sup> انظر: اسم الكتاب - الطبعة (الجزء-الصفحة).</li></ol>` بأرقام لاتينية `(ج-ص)` أو `ص (ص)`.\n"
            "٤- **الخاتمة المصنّفة والتوصيات + ثبت المصادر والمراجع (إلزامي):** اختم بنتائج مرقّمة مصنّفة بالمحاور وتوصيات بحثية، ثم أدرج قبل `<hr><ol>` قسم **`<b>ثبت المصادر والمراجع</b>`** مرتّبًا بوفيات المؤلفين أو ألفبائيًا مع **إثبات سنة الوفاة الهجرية (`ت ... هـ`) لكل مؤلف** للمصادر التي استُقي منها فعلًا في الحواشي فقط.\n"
            "٥- **حظر مطلق للفقرات غير الموثّقة:** لا تكتب أي فقرة (بينية أو نباتية أو طبية أو جغرافية أو أنثروبولوجية أو تاريخية) من الذاكرة بلا إحالة لشاهدٍ حقيقيٍّ من الشاملة!"
        )
    elif want_print and mcp_print_rule:
        unified_guidance += "\n\n" + mcp_print_rule
    if getattr(req, "is_amendment", False) and amendment_rule:
        unified_guidance += "\n\n" + amendment_rule

    # سقف جولات منضبط يمنع تضخم السياق إلى ملايين التوكنات (3 مختصر / 6 متوسط / 9 مطوّل)
    max_rnds = 9 if depth_norm == "detailed" else (6 if depth_norm == "medium" else 3)
    out = mcp_model_loop(
        key=api_key,
        model=leader_model,
        request=request,
        messages=dialog_msgs,
        tools=tools,
        mapping=mapping,
        thinking_level=leader_thinking,
        guidance=unified_guidance,
        max_rounds=max_rnds,
        temperature=float(req.temperature if req.temperature is not None else 0.2),
        enforced_death_min=death_min,
        enforced_death_max=death_max,
        research_depth=depth_norm,
        tavily_key=tavily_key or None,
        collect_citations=True,
        seed_citations=worker_seed_cits or None,
    )

    reply_text = strip_meta(out.get("text") or "")
    combined_round_log = list(out.get("round_log") or [])
    cits_collected = list(out.get("citations") or [])
    stages_used = ["محرك MCP الموحد", depth_norm]
    pre_critic_meta: Optional[Dict[str, Any]] = None

    # ── بوابة استيفاء العمق الأكاديمي (v1.15.28): منع خروج بحث «مطوّل» (6000–9000 كلمة) مختصرًا في ~1500 كلمة ──
    _min_prose_floor = 4200 if depth_norm == "detailed" else (1700 if depth_norm == "medium" else 0)
    _draft_prose_words = _prose_word_count(reply_text)
    if (
        _min_prose_floor > 0
        and reply_text
        and 300 <= _draft_prose_words < _min_prose_floor
        and not getattr(req, "is_amendment", False)
    ):
        _target_range_lbl = "6000–9000 كلمة" if depth_norm == "detailed" else "2500–4500 كلمة"
        try:
            if tid:
                trace_event(
                    tid, stage="leader", action="depth_expand_start",
                    label=f"توسيع أكاديمي لاستيفاء العمق المطلوب ({_draft_prose_words} كلمة → {_target_range_lbl})",
                    model=leader_model,
                )
            print(
                f"📏 [Depth Gate] مسودة القائد ({_draft_prose_words} كلمة) دون حد العمق «{depth_norm}» "
                f"({_min_prose_floor}+ كلمة) — إطلاق جولة استيفاء وبسط علمي محكم",
                flush=True,
            )
            _expand_prompt = (
                f"مسودتك السابقة بلغت ({_draft_prose_words}) كلمة فقط من المتن، وهذا إيجاز شديد لا يفي بعقد البحث «{depth_norm}» المطلوب ({_target_range_lbl} من المتن الخالص غير الحواشي).\n"
                "أعِد تحرير البحث كاملًا الآن بعمقٍ أكاديميٍّ محكّمٍ يستوعب كامل المسألة بلا حشو ولا تكرار، ملتزمًا بصرامة بما يلي:\n"
                f"1. **الاستيعاب الحجمي والعلمي ({_target_range_lbl}):** ابسط كل مبحث بسطًا علميًا وافيًا: تحرير المصطلح ومحل النزاع والتقسيمات، عرض جميع الأقوال والمذاهب والروايات داخل كل مذهب بنقول حرفية موثقة «...»، بسط الأدلة النقلية والعقلية ومناقشة كل دليل وإيراد الاعتراضات والأجوبة، الضوابط والقواعد والفروع والتطبيقات، وثمرة الخلاف، ثم الخاتمة الموحّدة.\n"
                "2. **تخريج الأحاديث من أصولها المسندة مباشرةً (حظر الواسطة):** استبدل فورًا أي إحالة حديثية من كتب الجمع والأطراف (مشكاة المصابيح، كنز العمال، جامع الأصول، إتحاف المهرة، بلوغ المرام، التلخيص الحبير) بفتح الديوان المسند الأصيل عبر أدوات الشاملة (البخاري، مسلم، أبي داود، الترمذي، النسائي، ابن ماجه، مسند أحمد، المصنفات، صحيح ابن حبان، السنن الكبرى...) مع بيان درجة الحديث وعلته وتمييز المعلّق عن الموصول.\n"
                "3. **التمييز الصارم بين المنقول والتحرير:** لا تترك أي فقرةٍ تحليليةٍ أو وجهِ استدلالٍ أو قاعدةٍ بلا عزوٍ موثّقٍ بحاشيةٍ مرقّمة في ذيل البحث (`<sup><small>(١)</small></sup>` ← `<li id=\"fn1\">...</li>`)؛ وما كان من جمعٍ استنباطي منك فصرّح بارتباطه بالنقول المذكورة بلا ضمير متكلم مفرد.\n"
                "4. استعمل أدوات الشاملة المتاحة لك الآن (حتى 3 جولات) لسدّ أي ثغرة أو استخراج النصوص الأصلية ثم أخرج البحث الكامل الموحّد بصيغة HTML الأكاديمية وبحواشٍ مرقّمة في ذيله."
            )
            _exp_msgs = list(dialog_msgs) + [
                {"role": "assistant", "content": reply_text},
                {"role": "user", "content": _expand_prompt},
            ]
            _exp_out = mcp_model_loop(
                key=api_key,
                model=leader_model,
                request=request,
                messages=_exp_msgs,
                tools=tools,
                mapping=mapping,
                thinking_level=leader_thinking,
                guidance=unified_guidance,
                max_rounds=4,
                temperature=float(req.temperature if req.temperature is not None else 0.2),
                enforced_death_min=death_min,
                enforced_death_max=death_max,
                research_depth=depth_norm,
                tavily_key=tavily_key or None,
                collect_citations=True,
                seed_citations=cits_collected,
            )
            _exp_txt = strip_meta(_exp_out.get("text") or "")
            _exp_words = _prose_word_count(_exp_txt)
            if _exp_txt and _exp_words > int(_draft_prose_words * 1.25):
                reply_text = _exp_txt
                cits_collected = list(_exp_out.get("citations") or cits_collected)
                _base_er = len(combined_round_log)
                for _rr in (_exp_out.get("round_log") or []):
                    _rc = dict(_rr)
                    _rc["round"] = _base_er + int(_rr.get("round") or 1)
                    _rc["tools"] = [f"استيفاء العمق: {t}" if t == "كتابة الجواب" else t for t in (_rr.get("tools") or [])]
                    combined_round_log.append(_rc)
                stages_used.append(f"استيفاء العمق ({_draft_prose_words} ← {_exp_words} كلمة)")
                print(f"📏 [Depth Gate] تم التوسيع الأكاديمي بنجاح: {_draft_prose_words} ← {_exp_words} كلمة", flush=True)
                if tid:
                    trace_event(
                        tid, stage="leader", action="depth_expand_done",
                        label=f"اكتمل التوسيع الأكاديمي ({_draft_prose_words} ← {_exp_words} كلمة)",
                        model=leader_model,
                    )
        except Exception as _dexc:
            print(f"📏 [Depth Gate] تعذر التوسيع ({_dexc}) — استمرار بالمسودة", flush=True)

    # ── التعقب العلمي الصامت قبل العرض (Gemini 4 Neon) + الدمج الموضعي السريع ──
    if (
        want_silent_critic
        and reply_text
        and len(reply_text) >= 600
        and not getattr(req, "is_amendment", False)
    ):
        try:
            if tid:
                trace_event(
                    tid, stage="critic", action="silent_critic_start",
                    label=f"التعقب العلمي الصامت قبل العرض ({silent_critic_model})",
                    model=silent_critic_model,
                )
            crit = silent_pre_display_critique(
                question=_effective_q,
                draft_text=reply_text,
                api_key=api_key,
                hooks=hooks,
                model_id=silent_critic_model,
                death_min=death_min,
                death_max=death_max,
                event_year_min=ev_min,
                event_year_max=ev_max,
                allow_tarjih=allow_tarjih,
                benchmark_plan=benchmark_plan,
                depth_norm=depth_norm,
                aux_sciences=_aux_opts,
                prose_words=_prose_word_count(reply_text),
                output_format=output_format,
            )
            if crit.get("parsed_ok"):
                _c_score = int(crit.get("scientific_score") or 0)
                _gaps = [str(x).strip() for x in (crit.get("gaps") or []) if str(x).strip()][:5]
                _attr = [str(x).strip() for x in (crit.get("attribution_notes") or []) if str(x).strip()][:5]
                _steps = [str(x).strip() for x in (crit.get("actionable_steps") or []) if str(x).strip()][:5]
                _total_notes = len(_gaps) + len(_attr) + len(_steps)
                pre_critic_meta = {
                    "model": crit.get("model") or silent_critic_model,
                    "draft_score": _c_score,
                    "verdict": str(crit.get("verdict") or "").strip(),
                    "gaps_count": len(_gaps),
                    "attribution_notes_count": len(_attr),
                    "actionable_steps_count": len(_steps),
                    "gaps": _gaps,
                    "attribution_notes": _attr,
                    "actionable_steps": _steps,
                    "critic_sec": crit.get("elapsed_sec") or 0.0,
                    "repaired": False,
                    "repair_sec": 0.0,
                }
                print(
                    f"🛡️ [Silent Pre-Critic] {pre_critic_meta['model']} قيّم المسودة بـ {_c_score}/100 "
                    f"في {pre_critic_meta['critic_sec']}ث (فجوات={len(_gaps)}، نسب={len(_attr)}، إصلاح={bool(crit.get('needs_revision'))})",
                    flush=True,
                )
                if crit.get("needs_revision") and _total_notes > 0:
                    if tid:
                        trace_event(
                            tid, stage="critic", action="silent_repair_start",
                            label=f"إصلاح صامت موضعي سريع ({silent_repair_model} · مسودة {_c_score}/100 · {_total_notes} ملاحظة)",
                            model=silent_repair_model,
                            detail=pre_critic_meta["verdict"][:180],
                        )
                    _lines_dir = [
                        f"وصلتك مراجعة تحكيمية صامتة قبل عرض البحث (تقييم المسودة الأولى: {_c_score}/100).",
                        "مهمتك السريعة الآن (حقن جراحي موضعي فائق السرعة بلا إعادة كتابة البحث كله!):",
                        "1. استعمل أدوات الشاملة المتاحة لك لجلب النصوص الأصلية الناقصة والتحقق من أرقام صفحاتها حرفيًا (ممنوع اختراع أي نص أو صفحة، وممنوع التخريج بالواسطة من مشكاة المصابيح أو كنز العمال أو جامع الأصول أو بلوغ المرام؛ افتح الدواوين المسندة الأصيلة مباشرةً!).",
                        "2. أخرج **كائن JSON صالحًا فقط** (بلا أي مقدمة أو إعادة كتابة للبحث) بهذه البنية بالضبط لكي تُحقَن التعديلات آليًا في المسودة خلال أجزاء من الثانية:",
                        "```json",
                        "{",
                        '  "replacements": [',
                        '    {"find": "عبارة حرفية مطابقة من المسودة أو سطر حاشية وسيطة <li id=\\"fn4\\">...</li> (10 أحرف فأكثر)", "replace": "العبارة المصوّبة الموثّقة مع استخدام {{FN:k1}} عند الحاجة لحاشية جديدة — أو استبدال سطر <li id=\\"fn4\\">...</li> بالمصدر الأصيل مباشرة"}',
                        "  ],",
                        '  "insertions": [',
                        '    {"anchor": "عنوان مبحث أو جملة حرفية من المسودة يُدرج الاستدراك بعدها مباشرة", "html": "<p>فقرة استدراكية محررة بلغة البحث وتُحال إلى حاشيتها عبر الرمز {{FN:k1}} — ممنوع وضع إحالات قوسية عارية مثل (فتح الباري 10/195) داخل المتن!</p>"}',
                        "  ],",
                        '  "footnotes": [',
                        '    {"key": "k1", "text": "انظر: اسم الكتاب الأصيل للمؤلف (الجزء-الصفحة)."}',
                        "  ]",
                        "}",
                        "```",
                    ]
                    if _gaps:
                        _lines_dir.append("\n### فجوات علمية يلزم سدّها من الشاملة:")
                        _lines_dir.extend(f"- {g}" for g in _gaps)
                    if _attr:
                        _lines_dir.append("\n### ملاحظات دقة النسبة والاتساق الداخلي:")
                        _lines_dir.extend(f"- {a}" for a in _attr)
                    if _steps:
                        _lines_dir.append("\n### خطوات الاستدراك المطلوبة:")
                        _lines_dir.extend(f"- {s}" for s in _steps)
                    _lines_dir.append(
                        "\nمهم جدًا للسرعة: لا تُعد كتابة البحث كاملًا! أخرج JSON التعديلات الجراحية أعلاه فقط (ولا تُشِر فيه إلى وجود مراجعة أو مسودة)."
                    )
                    repair_msgs = list(dialog_msgs) + [
                        {"role": "assistant", "content": reply_text},
                        {"role": "user", "content": "\n".join(_lines_dir)},
                    ]
                    t_rep0 = time.monotonic()
                    rep_out = mcp_model_loop(
                        key=api_key,
                        model=silent_repair_model,
                        request=request,
                        messages=repair_msgs,
                        tools=tools,
                        mapping=mapping,
                        thinking_level="low",
                        guidance=unified_guidance,
                        max_rounds=4,
                        temperature=float(req.temperature if req.temperature is not None else 0.2),
                        enforced_death_min=death_min,
                        enforced_death_max=death_max,
                        research_depth=depth_norm,
                        tavily_key=tavily_key or None,
                        collect_citations=True,
                        seed_citations=cits_collected,
                    )
                    patch_text = strip_meta(rep_out.get("text") or "")
                    revised_text = ""
                    _surgical_applied = 0
                    if patch_text:
                        _surg_out, _surgical_applied = apply_surgical_patch(reply_text, patch_text)
                        if _surgical_applied > 0 and len(_surg_out) >= int(len(reply_text) * 0.85):
                            revised_text = _surg_out
                            if tid:
                                trace_event(
                                    tid, stage="critic", action="silent_surgical_patch",
                                    label=f"حقن موضعي فوري لـ {_surgical_applied} تعديلات بلا إعادة كتابة (0.01ث)",
                                    model=silent_repair_model,
                                )
                            print(f"⚡ [Surgical Patch] حُقنت {_surgical_applied} تعديلات موضعية في المسودة مباشرةً في 0.01ث بلا إعادة كتابة!", flush=True)
                    if not revised_text and patch_text and len(patch_text) >= int(len(reply_text) * 0.80):
                        revised_text = patch_text
                    elif not revised_text and patch_text and len(patch_text) >= 180:
                        if tid:
                            trace_event(
                                tid, stage="critic", action="silent_fast_merge",
                                label="دمج احتياطي للاستدراكات الموضعية في البحث النهائي",
                                model="google/gemini-4-neon",
                            )
                        _merge_sys = (
                            "أنت محرر دمج علمي فائق الدقة. لديك (1) مسودة بحث كاملة موثّقة، و(2) حزمة تعديلات واستدراكات موضعية موثقة من الشاملة.\n"
                            "مهمتك إخراج **البحث النهائي الكامل الموحّد** بتنسيق HTML الأكاديمي نفسه:\n"
                            "- حافظ على كامل نص المسودة الأصلية وجميع فقراتها ونقولها الصحيحة وحواشيها دون أي اختصار أو حذف!\n"
                            "- نفّذ كل تصويب لفظي أو علمي في موضعه بدقة (في صلب البحث والخلاصة معًا).\n"
                            "- أدرج الفقرات الاستدراكية الجديدة في مباحثها المناسبة وأضف حواشيها الموثقة مع ضبط تسلسل أرقام الحواشي.\n"
                            "- لا تُشِر أبدًا في النص إلى وجود مراجعة أو استدراك أو مسودة سابقة."
                        )
                        _merge_user = (
                            f"### المسودة الأصلية الكاملة:\n{reply_text}\n\n"
                            f"### حزمة التصويبات والاستدراكات الموضعية:\n{patch_text}"
                        )
                        for _m_cand in ("google/gemini-4-neon", "google/gemini-3.8-flash"):
                            try:
                                _merged = call_openrouter_raw(
                                    model_id=_m_cand,
                                    messages=[
                                        {"role": "system", "content": _merge_sys},
                                        {"role": "user", "content": _merge_user},
                                    ],
                                    api_key=api_key,
                                    temperature=0.1,
                                    max_tokens=resolve_max_out(_m_cand),
                                    timeout=120,
                                    thinking_level="minimal",
                                ) or ""
                                _merged = strip_meta(_merged)
                                if _merged and len(_merged) >= int(len(reply_text) * 0.85):
                                    revised_text = _merged
                                    print(f"⚡ [Fast Patch Merge] دُمجت الاستدراكات عبر {_m_cand} ({len(revised_text.split())} كلمة)", flush=True)
                                    break
                            except Exception as _me:
                                print(f"⚡ [Fast Patch Merge] تعذر {_m_cand}: {_me}", flush=True)
                    rep_sec = round(time.monotonic() - t_rep0, 1)
                    if revised_text and len(revised_text) >= int(len(reply_text) * 0.80):
                        reply_text = revised_text
                        cits_collected = list(rep_out.get("citations") or cits_collected)
                        _base_rnd = len(combined_round_log)
                        for _rr in (rep_out.get("round_log") or []):
                            _rr_copy = dict(_rr)
                            _rr_copy["round"] = _base_rnd + int(_rr.get("round") or 1)
                            _rr_copy["tools"] = [f"استدراك صامت: {t}" if t == "كتابة الجواب" else t for t in (_rr.get("tools") or [])]
                            combined_round_log.append(_rr_copy)
                        pre_critic_meta["repaired"] = True
                        pre_critic_meta["repair_model"] = silent_repair_model
                        pre_critic_meta["repair_sec"] = rep_sec
                        pre_critic_meta["repair_rounds"] = int(rep_out.get("rounds") or 0)
                        print(
                            f"⚡ [Silent Pre-Repair] {silent_repair_model} أنجز الاستدراك في {rep_sec}ث "
                            f"({pre_critic_meta['repair_rounds']} جولات)",
                            flush=True,
                        )
                        stages_used.append(f"تعقب صامت قبل العرض ({pre_critic_meta['model']})")
                    else:
                        print(f"🛡️ [Silent Pre-Repair] أُبقيت المسودة الأصلية أمانًا", flush=True)
                else:
                    stages_used.append(f"اجتياز التعقب الصامت ({_c_score}/100)")
        except Exception as exc:
            print(f"🛡️ [Silent Pre-Critic] تعذر التعقب الصامت ({exc}) — استمرار بالمسودة الأصلية", flush=True)

    # ── ⚔️ بوابة «المحكّم الأكاديمي القاسي قبل التسليم» داخل المحرك الموحد (v1.15.62) ──
    # تفحص أضعف 3 حلقات + محاكمة المسودة أمام شواهد الشاملة الكاملة + كشف الفقرات العارية غير الموثّقة
    # (كالاستنباطات النباتية/التاريخية/الأنثروبولوجية المرسَلة بلا مرجع) + استيفاء أركان الإخراج الأكاديمي المحكّم،
    # ثم تمكّن القائد من استدعاء أدوات الشاملة (حتى 3 جولات) لتوثيق كل دعوى أو حذف ما لا شاهد له قبل التسليم.
    harsh_referee_meta: Optional[Dict[str, Any]] = None
    if (
        want_harsh_referee
        and reply_text
        and len(reply_text) >= 800
        and not getattr(req, "is_amendment", False)
    ):
        try:
            _t_hr0 = time.monotonic()
            _hr_model = normalize_model_id(str(silent_critic_model or "google/gemini-4-neon").strip())
            if tid:
                trace_event(
                    tid, stage="critic", action="harsh_referee_start",
                    label=f"⚔️ المحكّم القاسي يفحص أضعف 3 حلقات والفقرات غير الموثّقة أمام نصوص الشاملة ({_hr_model})",
                    model=_hr_model,
                )
            # إثراء شواهد المحكّم القاسي بنص الصفحة الكامل وheading_chain عبر read_pages_batch
            # لمنع هلوسة «الاستكمال من الذاكرة على المقتطفات المبتورة» (مثل: الطبقة الثانية بدل الرابعة في طبقات فحول الشعراء — v1.15.63)
            _hydrated_pages: Dict[Tuple[int, str, str], Dict[str, Any]] = {}
            try:
                import shamela_local_mcp as _slm_hr
                _req_items: List[Dict[str, Any]] = []
                _seen_hp: set = set()
                for _w in (cits_collected or [])[:28]:
                    if not isinstance(_w, dict):
                        continue
                    _bid = _w.get("book_id")
                    _wp = str(_w.get("part") or _w.get("vol") or "").strip()
                    _wpg = str(_w.get("page") or _w.get("page_num") or "").strip()
                    if _bid and _wpg.isdigit():
                        _k = (int(_bid), _wp, _wpg)
                        if _k not in _seen_hp:
                            _seen_hp.add(_k)
                            _it: Dict[str, Any] = {"book": int(_bid), "page_num": int(_wpg)}
                            if _wp:
                                _it["part"] = _wp
                            _req_items.append(_it)
                if _req_items:
                    _hp_res = _slm_hr.read_pages_batch(items=_req_items[:28]) or {}
                    for _hit in (_hp_res.get("items") or []):
                        if isinstance(_hit, dict) and _hit.get("status") == "ok":
                            _hb = (_hit.get("book") or {}).get("book_id")
                            _hp = str(_hit.get("part") or "").strip()
                            _hpg = str(_hit.get("page_num") or "").strip()
                            if _hb and _hpg:
                                _hydrated_pages[(int(_hb), _hp, _hpg)] = _hit
                                _hydrated_pages[(int(_hb), "", _hpg)] = _hit
            except Exception:
                pass
            _wit_lines: List[str] = []
            for _wi, _w in enumerate((cits_collected or [])[:28], 1):
                if not isinstance(_w, dict):
                    continue
                _wt = str(_w.get("title") or _w.get("book_title") or "مصدر").strip()
                _wp = str(_w.get("part") or _w.get("vol") or "").strip()
                _wpg = str(_w.get("page") or _w.get("page_num") or "").strip()
                _bid = _w.get("book_id")
                _full_hit = (
                    _hydrated_pages.get((int(_bid), _wp, _wpg))
                    or _hydrated_pages.get((int(_bid), "", _wpg))
                ) if (_bid and _wpg) else None
                if _full_hit:
                    _hc = " > ".join(str(x) for x in (_full_hit.get("heading_chain") or []) if str(x).strip())
                    _wsn = str(_full_hit.get("body") or "").strip()[:950]
                    _hc_pfx = f"[العنوان الفهرسي: {_hc}] " if _hc else ""
                    if _wsn:
                        _wit_lines.append(f"[{_wi}] {_wt} ({_wp}-{_wpg}): {_hc_pfx}{_wsn}")
                        continue
                _wsn = str(_w.get("snippet") or _w.get("quote") or _w.get("body") or _w.get("text") or "").strip()[:650]
                if _wsn:
                    _wit_lines.append(f"[{_wi}] {_wt} ({_wp}-{_wpg}): {_wsn}")
            _wit_blob = "\n".join(_wit_lines) or "لا توجد شواهد إضافية مرفقة."
            _hr_sys = (
                "أنت «المحكّم الأكاديمي القاسي» (Oxford Adversarial Referee). مهمتك هدم نقاط الضعف في مسودة البحث لا مجاملتها.\n"
                "افحص المسودة أمام نصوص الشاملة الكاملة المرفقة وعناوين أبوابها (`العنوان الفهرسي`) وأجب في نقاط حادة ومحددة عن أربع مراحل إلزامية:\n"
                "1) **أضعف 3 حلقات استدلالية:** أين ينهار الاستدلال أو يقفز الترجيح أو يرد على أضعف قول للمخالف بدل أقواه؟\n"
                "2) **محاكمة المسودة أمام نصوص الشاملة الكاملة وعناوين أبوابها:** في أي موضع خالفت المسودة النص الكامل أو `العنوان الفهرسي` للصفحة (مثل خطأ رقم طبقة شاعر أو خلط أسماء أقرانه أو رقم مسألة أو سنة)، أو اقتُطع كلام إمام من سياقه، أو نُسب إليه قول حكاه عن مخالف أو أُهمل قيد/استثناء؟\n"
                "3) **الفقرات العارية والمعلومات المرسَلة من الذاكرة (تشديد حاسم):** حدّد بالاقتباس الحرفي كل فقرة أو جملة ساقت معلومات نباتية أو طبية أو جغرافية أو تاريخية أو حضارية/أنثروبولوجية أو لغوية بلا حاشية موثّقة من الشاملة (خاصة ما يتستّر بعبارات مثل «وبالنظر الاستنباطي الجامع…» أو «علم النبات / أنثروبولوجيا الحليّ») واذكر هل يلزم توثيقها فورًا من أمهات الشاملة أو حذفها تمامًا!\n"
                "4) **الافتراضات المستترة واستيفاء الإخراج:** ما الافتراضات الضمنية غير المبرَّرة؟"
                + (
                    " وهل استوفى البحث أركان «الإخراج الأكاديمي المحكّم» (القسم المنهجي الافتتاحي بالبدائل والتساؤلات وجدول الخارطة الهيكلية، والجداول التحليلية HTML `<table>`، والخاتمة المصنّفة، وثبت المصادر بوفيات المؤلفين هجريًا)؟"
                    if is_academic_refereed else ""
                )
                + "\nكن موجزًا وحاسمًا ومحددًا بالمواضع دون إنشائيات."
            )
            _hr_report = call_openrouter_raw(
                model_id=_hr_model,
                messages=[
                    {"role": "system", "content": _hr_sys},
                    {"role": "user", "content": f"موضوع البحث: {_effective_q}\n\n=== مسودة البحث ===\n{reply_text[:140000]}\n\n=== نصوص الشاملة المعتمدة ===\n{_wit_blob[:32000]}"},
                ],
                api_key=api_key,
                temperature=0.15,
                max_tokens=16384,
                timeout=135,
                thinking_level="medium",
            ) or ""
            _hr_report = _hr_report.strip()
            if len(_hr_report) < 120:
                # إعادة محاولة تلقائية بتفكير low كي لا تبتلع توكنات التفكير الناتج على المسودات الطويلة (v1.15.71)
                _hr_report = (call_openrouter_raw(
                    model_id=_hr_model,
                    messages=[
                        {"role": "system", "content": _hr_sys},
                        {"role": "user", "content": f"موضوع البحث: {_effective_q}\n\n=== مسودة البحث ===\n{reply_text[:140000]}\n\n=== نصوص الشاملة المعتمدة ===\n{_wit_blob[:32000]}"},
                    ],
                    api_key=api_key,
                    temperature=0.15,
                    max_tokens=16384,
                    timeout=120,
                    thinking_level="low",
                ) or "").strip()
            if len(_hr_report) >= 120:
                if tid:
                    trace_event(
                        tid, stage="critic", action="harsh_referee_fortify_start",
                        label=f"🛡️ القائد يُحصّن البحث ويوثّق الفقرات العارية عبر الشاملة ({leader_model})",
                        model=leader_model,
                        detail=_hr_report[:180],
                    )
                _hr_fortify_prompt = (
                    "وصلتك ملاحظات «المحكّم الأكاديمي القاسي» (Adversarial Referee) على مسودتك السابقة.\n"
                    "أعِد إخراج **النسخة النهائية الكاملة المحصَّنة من البحث** الآن بعد تنفيذ ما يلي بصرامة مطلقة:\n"
                    "1. **عالج كل فقرة عارية أو معلومة مرسَلة من الذاكرة كشفها المحكّم:** استعمل أدوات الشاملة المتاحة لك الآن (`interdisciplinary_radar`, `bayt_panorama`, `arabic_root_atlas`, `search_library`, `read_pages_batch`...) حتى 3 جولات لجلب النصوص الأصلية من الشاملة وتوثيق كل معلومة بحاشية قياسية مختومة؛ وما لم تجد له شاهدًا حقيقيًا في الشاملة **فاحذفه تمامًا ولا تبقِ أي فقرة عارية بلا مرجع!**\n"
                    "2. **أغلق أضعف 3 حلقات استدلالية** وصحّح أي اقتطاع أو تبسيط لسياق أقوال الأئمة.\n"
                    "3. **حافظ على كامل العمق والحواشي الصحيحة**، "
                    + (
                        "واستوفِ جميع أركان الإخراج الأكاديمي المحكّم (`academic_refereed`: القسم المنهجي الافتتاحي ببدائل العنوان والتساؤلات وجدول الخارطة الهيكلية `<table class=\"academic-table\">`، والجداول التحليلية المقارنة في المباحث، والخاتمة المصنّفة والتوصيات، وثبت المصادر بوفيات المؤلفين `ت ... هـ` قبل `<hr><ol>` للحواشي).\n"
                        if is_academic_refereed else
                        "والتزم ببنية HTML الأكاديمية والحواشي المرقّمة `<hr><ol><li id=\"fn1\">...</li></ol>`.\n"
                    )
                    + "4. **يُمنع ذكر المحكّم أو المسودة أو أي كلام إجرائي** في النص النهائي.\n\n"
                    f"=== تقرير المحكّم القاسي ===\n{_hr_report[:9000]}"
                )
                _hr_msgs = list(dialog_msgs) + [
                    {"role": "assistant", "content": reply_text},
                    {"role": "user", "content": _hr_fortify_prompt},
                ]
                _hr_out = mcp_model_loop(
                    key=api_key,
                    model=leader_model,
                    request=request,
                    messages=_hr_msgs,
                    tools=tools,
                    mapping=mapping,
                    thinking_level="medium",
                    guidance=unified_guidance,
                    max_rounds=3,
                    temperature=0.15,
                    enforced_death_min=death_min,
                    enforced_death_max=death_max,
                    research_depth=depth_norm,
                    tavily_key=tavily_key or None,
                    collect_citations=True,
                    seed_citations=cits_collected,
                )
                _hr_fixed = strip_meta(_hr_out.get("text") or "")
                _hr_sec = round(time.monotonic() - _t_hr0, 1)
                if _hr_fixed and len(_hr_fixed) >= int(len(reply_text) * 0.72):
                    reply_text = _hr_fixed
                    cits_collected = list(_hr_out.get("citations") or cits_collected)
                    _base_hr = len(combined_round_log)
                    for _rr in (_hr_out.get("round_log") or []):
                        _rc = dict(_rr)
                        _rc["round"] = _base_hr + int(_rr.get("round") or 1)
                        _rc["tools"] = [f"تحصين المحكّم القاسي: {t}" if t == "كتابة الجواب" else t for t in (_rr.get("tools") or [])]
                        combined_round_log.append(_rc)
                    harsh_referee_meta = {
                        "enabled": True,
                        "fortified": True,
                        "model": _hr_model,
                        "elapsed_sec": _hr_sec,
                        "rounds": int(_hr_out.get("rounds") or 0),
                        "report_excerpt": _hr_report[:500],
                    }
                    stages_used.append(f"تحصين المحكّم القاسي ({_hr_sec}ث)")
                    if tid:
                        trace_event(
                            tid, stage="critic", action="harsh_referee_done",
                            label=f"⚔️ اكتمل تحصين المحكّم القاسي في {_hr_sec}ث ({harsh_referee_meta['rounds']} جولات شاملة)",
                            model=leader_model,
                        )
                    print(f"⚔️ [Unified Harsh Referee] اكتمل التحصين بنجاح في {_hr_sec}ث ({harsh_referee_meta['rounds']} جولات)", flush=True)
                else:
                    harsh_referee_meta = {"enabled": True, "fortified": False, "model": _hr_model, "elapsed_sec": _hr_sec}
                    print(f"⚔️ [Unified Harsh Referee] أُبقيت المسودة أمانًا لقصر النص المحصَّن", flush=True)
        except Exception as _hr_err:
            print(f"⚔️ [Unified Harsh Referee] تعذر التحكيم القاسي ({_hr_err}) — استمرار بالمسودة", flush=True)

    _unres, _pstats = 0, {}
    if want_print and reply_text:
        try:
            try:
                reply_text, _unres, _pstats = print_finalize(reply_text, api_key, death_max=death_max, allow_tables=is_academic_refereed)
            except TypeError:
                try:
                    reply_text, _unres, _pstats = print_finalize(reply_text, api_key, death_max=death_max)
                except TypeError:
                    reply_text, _unres, _pstats = print_finalize(reply_text, api_key)
            print(
                f"🖨 [Unified MCP Print] {group_name}: {_pstats.get('defs', 0)} حاشية، "
                f"{_pstats.get('with_icon', 0)} مختومة بزر تصفح، {_unres} لم تُحلّ",
                flush=True,
            )
        except Exception as exc:
            print(f"🖨 [Unified MCP Print] تعذرت الطباعة ({exc}) — أُبقي الأصل", flush=True)

    # ── المقارنة النقدية التلقائية بعد اكتمال البحث (v1.15.25) ──
    cc_res: Optional[Dict[str, Any]] = None
    run_crit_comp_fn = hooks.get("run_critical_comparison_sync")
    if (
        callable(run_crit_comp_fn)
        and reply_text
        and not getattr(req, "is_amendment", False)
    ):
        try:
            crit_comp_spec: Dict[str, Any] = {}
            if callable(split_comps_fn) and isinstance(mcp_contract, dict):
                _, crit_comp_spec = split_comps_fn(mcp_contract)
            elif isinstance(mcp_contract.get("critical_comparison"), dict):
                crit_comp_spec = mcp_contract.get("critical_comparison") or {}
            elif isinstance(grp.get("critical_comparison"), dict):
                crit_comp_spec = grp.get("critical_comparison") or {}
            has_crit_sources = bool(
                (crit_comp_spec.get("internal_shamela") or [])
                or (crit_comp_spec.get("external_tavily") or [])
                or (crit_comp_spec.get("user_docs") or [])
            )
            if has_crit_sources and not crit_comp_spec.get("none"):
                _cc_owner = owner_id_fn(request) if callable(owner_id_fn) else "admin"
                _cc_tav = tavily_key
                if not _cc_tav and callable(load_keys_fn):
                    try:
                        _cc_tav = str((load_keys_fn(_cc_owner) or {}).get("tavily") or "").strip()
                    except Exception:
                        _cc_tav = ""
                _cc_agent_cfg = (
                    (mcp_contract.get("comparison_agents") or {}).get("critical_comparison_agent")
                    if isinstance(mcp_contract.get("comparison_agents"), dict) else None
                )
                if not isinstance(_cc_agent_cfg, dict):
                    _cc_agent_cfg = next(
                        (
                            a for a in (list(active_agents or []) + list(grp.get("agents") or []))
                            if isinstance(a, dict) and str(a.get("role") or a.get("kind") or "").strip().lower() in ("critical_comparison_agent", "critical_comparison")
                        ),
                        None,
                    )
                _cc_brief = mcp_contract.get("issue_briefing") if isinstance(mcp_contract.get("issue_briefing"), dict) else {}
                _cc_anchors = list(dict.fromkeys(
                    [str(x).strip() for x in (_cc_brief.get("classical_anchors") or []) if str(x).strip()]
                    + [str(x).strip() for x in ((benchmark_plan or {}).get("classical_anchors") or []) if str(x).strip()]
                ))
                _cc_q = str(mcp_contract.get("issue_title") or mcp_contract.get("title") or _effective_q or "").strip()
                _cc_model_lbl = normalize_model_id(
                    str((_cc_agent_cfg or {}).get("model") or "google/gemini-4-neon").strip()
                )
                _cc_src_cnt = (
                    len(crit_comp_spec.get("internal_shamela") or [])
                    + len(crit_comp_spec.get("external_tavily") or [])
                    + len(crit_comp_spec.get("user_docs") or [])
                )
                if tid:
                    trace_event(
                        tid, stage="critical_comparison", action="critical_compare_start",
                        label=f"بدء المقارنة النقدية التلقائية بعد البحث ({_cc_src_cnt} مصدرًا · {_cc_model_lbl})",
                        model=_cc_model_lbl,
                    )
                print(
                    f"⚖️ [Unified Critical Comparison] بدء المقارنة النقدية التلقائية "
                    f"(شاملة={len(crit_comp_spec.get('internal_shamela') or [])}، "
                    f"تافيلي={len(crit_comp_spec.get('external_tavily') or [])}، "
                    f"مرفوع={len(crit_comp_spec.get('user_docs') or [])})",
                    flush=True,
                )
                _raw_cc = run_crit_comp_fn(
                    question=_cc_q,
                    research_html=reply_text,
                    critical_spec=crit_comp_spec,
                    api_key=api_key,
                    owner_id=_cc_owner,
                    tavily_key=_cc_tav,
                    anchors=_cc_anchors,
                    critic_agent=_cc_agent_cfg if isinstance(_cc_agent_cfg, dict) else None,
                )
                if isinstance(_raw_cc, dict) and _raw_cc.get("status") == "ok":
                    cc_res = _raw_cc
                    stages_used.append("مقارنة نقدية تلقائية")
                    _load_pkg_fn = hooks.get("load_research_package")
                    _save_pkg_fn = hooks.get("save_research_package")
                    if getattr(req, "chat_id", None) and callable(_load_pkg_fn) and callable(_save_pkg_fn):
                        try:
                            _pkg_cc = _load_pkg_fn(_cc_owner, req.chat_id)
                            if isinstance(_pkg_cc, dict):
                                _pkg_cc["critical_comparison"] = cc_res
                                _save_pkg_fn(_cc_owner, req.chat_id, _pkg_cc)
                        except Exception:
                            pass
                    print(
                        f"⚖️ [Unified Critical Comparison] اكتملت المقارنة النقدية في {cc_res.get('elapsed_sec')}ث "
                        f"({len(cc_res.get('sources_compared') or [])} مصدرًا)",
                        flush=True,
                    )
                    if tid:
                        trace_event(
                            tid, stage="critical_comparison", action="critical_compare_done",
                            label=f"اكتملت المقارنة النقدية في {cc_res.get('elapsed_sec')}ث ({len(cc_res.get('sources_compared') or [])} مصدرًا)",
                            model=str(cc_res.get("model") or _cc_model_lbl),
                        )
        except Exception as _cc_err:
            print(f"⚖️ [Unified Critical Comparison] تعذرت المقارنة النقدية التلقائية ({_cc_err})", flush=True)

    if subagents_meta:
        stages_used.insert(1 if benchmark_meta else 0, f"فريق وكلاء متوازٍ ({len(subagents_meta)})")
    if benchmark_meta:
        stages_used.insert(0, "قدوة مرجعية صامتة")
    dur_ms = int((time.monotonic() - t0) * 1000)
    audit_obj = build_audit(
        reply_text,
        round_log=combined_round_log,
        print_stats=_pstats,
        unresolved=_unres,
        duration_sec=round(dur_ms / 1000.0, 1),
        model=leader_model,
        stages=stages_used,
        requested_depth=depth_norm,
        aux_sciences=_aux_opts,
        scientific_score=(pre_critic_meta.get("draft_score") if isinstance(pre_critic_meta, dict) and not pre_critic_meta.get("repaired") else None),
        allow_tables=is_academic_refereed,
    )
    if harsh_referee_meta:
        audit_obj["harsh_referee"] = harsh_referee_meta
        if harsh_referee_meta.get("fortified"):
            audit_obj.setdefault("successes", []).insert(0, {
                "title": f"تحصين «المحكّم القاسي قبل التسليم» ({harsh_referee_meta['elapsed_sec']}ث · {harsh_referee_meta.get('rounds', 0)} جولات شاملة)",
                "detail": "فحص المحكّم القاسي أضعف 3 حلقات استدلالية والفقرات غير الموثّقة وسياق نصوص الشاملة، وحصّن القائد المسودة قبل العرض النهائي.",
            })
    if subagents_meta:
        audit_obj["parallel_workers"] = {
            "count": len(subagents_meta),
            "succeeded": sum(1 for w in subagents_meta if w.get("ok")),
            "citations_count": len(worker_seed_cits),
            "elapsed_sec": workers_elapsed_sec,
            "workers": [
                {"name": w["name"], "model": w["model"], "rounds": w["rounds"], "citations": w["citations_count"], "sec": w["elapsed_sec"]}
                for w in subagents_meta
            ],
        }
        audit_obj.setdefault("successes", []).insert(0, {
            "title": f"تشغيل الوكلاء التخصصيين بالتوازي ({len(subagents_meta)} وكيلًا · {len(worker_seed_cits)} شاهدًا)",
            "detail": (
                f"انطلق {len(subagents_meta)} وكلاء تخصصيين بالتوازي داخل نطاق كتبهم في {workers_elapsed_sec}ث "
                f"وسلّموا القائد {len(worker_seed_cits)} شاهدًا محققًا من الشاملة: "
                + "، ".join(f"{w['name']} ({w['citations_count']})" for w in subagents_meta[:8])
                + "."
            ),
        })
    if cc_res:
        audit_obj["critical_comparison"] = cc_res
        _cc_srcs = [str(s.get("title") or s) if isinstance(s, dict) else str(s) for s in (cc_res.get("sources_compared") or [])][:4]
        audit_obj.setdefault("successes", []).insert(0, {
            "title": f"مقارنة نقدية تلقائية بعد البحث ({len(cc_res.get('sources_compared') or [])} مصدرًا · {cc_res.get('model') or 'Gemini 4 Neon'})",
            "detail": (
                f"أُنجزت المقارنة النقدية التلقائية بعد اكتمال البحث في {cc_res.get('elapsed_sec') or 0}ث"
                + (f" مع: {'، '.join(_cc_srcs)}." if _cc_srcs else ".")
            ),
        })
    if benchmark_meta:
        audit_obj["reference_benchmark"] = benchmark_meta
        _src_txt = (" — المصادر: " + "، ".join(benchmark_meta["sources"][:4])) if benchmark_meta.get("sources") else ""
        audit_obj.setdefault("successes", []).insert(0, {
            "title": f"قدوة مرجعية صامتة ({'مخصّصة' if benchmark_meta['mode'] == 'custom' else 'تلقائية حسب الفن'} · {benchmark_meta['model']})",
            "detail": (
                f"ضبطت القدوة المرجعية الخطة والاستيعاب في {benchmark_meta['elapsed_sec']}ث "
                f"({benchmark_meta['sub_issues_count']} فرعًا، {benchmark_meta['hadiths_count']} حديثًا، "
                f"{benchmark_meta['athars_count']} أثرًا، {benchmark_meta['roots_count']} جذرًا، "
                f"{benchmark_meta['anchors_count']} مرساة تراثية){_src_txt}."
            ),
        })
    if blueprint_meta:
        audit_obj["pre_research_blueprint"] = blueprint_meta
        audit_obj.setdefault("successes", []).insert(0, {
            "title": f"خطة ومراسي بحث قبلية ({blueprint_meta['discipline'] or 'متخصص'} · {blueprint_meta['model']})",
            "detail": (
                f"رسم {blueprint_meta['model']} خطة البحث ومراسيه قبل الانطلاق في {blueprint_meta['elapsed_sec']}ث "
                f"استنادًا إلى {blueprint_meta['toc_anchors_count']} مظنّة فهرسية حقيقية من الشاملة وقالب الفن المنهجي."
            ),
        })
    if pre_critic_meta:
        audit_obj["pre_display_critique"] = pre_critic_meta
        if pre_critic_meta.get("repaired"):
            audit_obj.setdefault("successes", []).insert(0, {
                "title": f"تعقب علمي صامت قبل العرض وإصلاح موضعي سريع ({pre_critic_meta['model']})",
                "detail": (
                    f"دقّق {pre_critic_meta['model']} المسودة الأولى صامتًا ({pre_critic_meta['draft_score']}/100) "
                    f"واستدرك {pre_critic_meta.get('repair_model') or silent_repair_model} {pre_critic_meta['gaps_count'] + pre_critic_meta['attribution_notes_count']} ملاحظة مباشرة من الشاملة "
                    f"قبل عرض البحث ({pre_critic_meta['critic_sec']}ث نقد + {pre_critic_meta['repair_sec']}ث إصلاح). "
                    "ويمكنك تشغيل «التعقب العلمي» مرة أخرى بعد العرض للتحقق المستقل."
                ),
            })
        else:
            audit_obj.setdefault("successes", []).insert(0, {
                "title": f"اجتياز التعقب العلمي الصامت قبل العرض ({pre_critic_meta['draft_score']}/100)",
                "detail": (
                    f"راجع {pre_critic_meta['model']} البحث صامتًا قبل العرض في {pre_critic_meta['critic_sec']}ث "
                    f"ولم يرصد فجوات جوهرية تستدعي تعديلًا ({pre_critic_meta['verdict'][:140]})."
                ),
            })
    if tid:
        trace_event(
            tid, stage="done", action="completed",
            label=f"اكتمل البحث بالمحرك الموحد في {round(dur_ms / 1000.0, 1)}ث ({len(combined_round_log)} جولات، {len(cits_collected)} شاهدًا)",
            model=leader_model,
            latency_ms=float(dur_ms),
        )
    print(
        f"⚡ [Unified MCP Done] «{group_name}» ({leader_model}) في {round(dur_ms / 1000.0, 1)}ث — "
        f"{len(combined_round_log)} جولات، {len(cits_collected)} شاهدًا، {len(reply_text.split())} كلمة",
        flush=True,
    )
    _trace_snap_fn = hooks.get("trace_snapshot")
    _ret_obj: Dict[str, Any] = {
        "reply": reply_text,
        "model": leader_model,
        "provider": req.provider or "openrouter",
        "thinking_level": leader_thinking,
        "agent_group": group_name,
        "witnesses": cits_collected[:80],
        "citations": cits_collected[:80],
        "subagents": subagents_meta,
        "subagent_count": len(subagents_meta),
        "mcp_rounds": len(combined_round_log),
        "tool_trace": out.get("trace") or [],
        "round_log": combined_round_log,
        "research_audit": audit_obj,
        "duration_ms": dur_ms,
        "unified_mcp": True,
        "request_trace": _trace_snap_fn(tid) if (tid and callable(_trace_snap_fn)) else None,
    }
    if cc_res:
        _ret_obj["critical_comparison"] = cc_res
    return _ret_obj
