# -*- coding: utf-8 -*-
"""محرك «ملف الراوي وضبط الأسانيد ومواضع الرواية» — أداة متخصصة لسمة مشجّر الأسانيد (SeeCode) ولمنظومة MCP.

يستخرج بدقة عالية من أمهات كتب الرجال وكتب السنة في مكتبة الشاملة (محليًا وسحابيًا):
1) ملف الراوي الموثّق (rawi_profile):
   - الاسم الكامل والنسب والكنية ورقم الترجمة في تقريب التهذيب
   - الطبقة، سنة الوفاة، رموز من أخرج له مع فكّها لأسماء الكتب
   - الخلاصة المحرّرة: حكم ابن حجر في التقريب + تعقيب بشار وشعيب في «تحرير تقريب التهذيب» + خلاصة الذهبي في «الكاشف»
   - مرتبة التدليس من «طبقات المدلسين = تعريف أهل التقديس» لابن حجر (إن وُجد)
   - أقوال أئمة الجرح والتعديل بألفاظها مرتَّبةً زمنيًا بوفيات الأئمة ومنسوبةً لمصادرها
   - مصادر ترجمة الراوي في أمهات كتب الرجال مرتَّبةً بالوفاة (الكتاب، الجزء، الصفحة، رقم الترجمة، ونص الترجمة المقصوص بدقة حول الرأس)
2) موسوعة تخريج الحديث وضبط أسانيده (hadith_isnad_dossier):
   - مسح متوازٍ لجميع طبقات كتب السنة (الصحيحان، السنن الأربعة، المسانيد، الصحاح، المصنفات، المعاجم)
   - لكل موضع رواية: اسم الكتاب والطبعة، رقم الحديث الدقيق، الجزء، الصفحة، ومقطع السند والمتن من الصفحة الفعلية
   - استخلاص الرواة ومدار الإسناد تلقائيًا وإرفاق بطاقة rawi_profile لكل راوٍ.
"""

from __future__ import annotations

import concurrent.futures
import os
import re
import sys
import time
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

_DIAC = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_FOLD_MAP = str.maketrans({"إ": "ا", "أ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})

# أمهات كتب الرجال المعتمدة مرتّبة بوفيات أصحابها (معرّفات ثابتة في الشاملة مع خط رجعة بحثي بالعنوان)
# كل عنصر: (book_id_hint, title_hint, short_label, author, death_hijri, kind)
RIJAL_CORE_BOOKS: List[Tuple[int, str, str, str, int, str]] = [
    (8246, "تحرير تقريب التهذيب", "تحرير تقريب التهذيب", "بشار عواد معروف وشعيب الأرنؤوط", 1417, "tahrir"),
    (3076, "تقريب التهذيب", "تقريب التهذيب", "ابن حجر العسقلاني", 852, "taqrib"),
    (1616, "الكاشف في معرفة من له رواية في الكتب الستة", "الكاشف", "شمس الدين الذهبي", 748, "kashif"),
    (1087, "طبقات المدلسين", "تعريف أهل التقديس (طبقات المدلسين)", "ابن حجر العسقلاني", 852, "tadlis"),
    (137, "الطبقات الكبرى - ط الخانجي", "الطبقات الكبرى", "ابن سعد", 230, "bio"),
    (108, "التاريخ الكبير للبخاري", "التاريخ الكبير", "الإمام البخاري", 256, "bio"),
    (4797, "الضعفاء الكبير للعقيلي", "الضعفاء الكبير", "العقيلي", 322, "bio"),
    (1615, "الجرح والتعديل - ابن أبي حاتم", "الجرح والتعديل", "ابن أبي حاتم", 327, "bio"),
    (1976, "الثقات لابن حبان", "الثقات", "ابن حبان", 354, "bio"),
    (1985, "المجروحين لابن حبان", "المجروحين", "ابن حبان", 354, "bio"),
    (4609, "الكامل في ضعفاء الرجال", "الكامل في ضعفاء الرجال", "ابن عدي", 365, "bio"),
    (1341, "الاستيعاب في معرفة الأصحاب", "الاستيعاب في معرفة الأصحاب", "ابن عبد البر", 463, "sahabi"),
    (1021, "أسد الغابة في معرفة الصحابة", "أسد الغابة", "ابن الأثير", 630, "sahabi"),
    (1716, "تهذيب الكمال في أسماء الرجال", "تهذيب الكمال", "جمال الدين المزي", 742, "bio"),
    (1465, "ميزان الاعتدال", "ميزان الاعتدال", "شمس الدين الذهبي", 748, "bio"),
    (3974, "سير أعلام النبلاء - ط الرسالة", "سير أعلام النبلاء", "شمس الدين الذهبي", 748, "bio"),
    (1163, "تهذيب التهذيب - ط دبي", "تهذيب التهذيب", "ابن حجر العسقلاني", 852, "bio"),
    (7289, "لسان الميزان", "لسان الميزان", "ابن حجر العسقلاني", 852, "bio"),
    (3506, "الإصابة في تمييز الصحابة", "الإصابة في تمييز الصحابة", "ابن حجر العسقلاني", 852, "sahabi"),
]

# رموز المخرجين في تقريب التهذيب والكاشف وتهذيب الكمال
KUTTUB_SYMBOL_MAP: Dict[str, str] = {
    "ع": "الجماعة (الكتب الستة)",
    "خ": "صحيح البخاري",
    "خت": "البخاري تعليقًا",
    "بخ": "الأدب المفرد للبخاري",
    "عخ": "خلق أفعال العباد للبخاري",
    "ز": "جزء القراءة خلف الإمام للبخاري",
    "ي": "جزء رفع اليدين للبخاري",
    "م": "صحيح مسلم",
    "مق": "مقدمة صحيح مسلم",
    "د": "سنن أبي داود",
    "مد": "مراسيل أبي داود",
    "خد": "الناسخ والمنسوخ لأبي داود",
    "ت": "سنن الترمذي",
    "تم": "الشمائل للترمذي",
    "س": "سنن النسائي",
    "عس": "مسند علي للنسائي",
    "سي": "عمل اليوم والليلة للنسائي",
    "ص": "خصائص علي للنسائي",
    "ق": "سنن ابن ماجه",
    "فق": "تفسير ابن ماجه",
    "4": "السنن الأربعة (د ت س ق)",
    "٤": "السنن الأربعة (د ت س ق)",
    "تمييز": "ذُكر للتمييز (لا رواية له في الستة)",
}

# أئمة النقد المشهورون لالتقاط أقوالهم ووفياتهم للترتيب الزمني
CRITIC_DEATH_YEAR: Dict[str, int] = {
    "شعبة": 160,
    "مالك": 179,
    "ابن المبارك": 181,
    "سفيان بن عيينة": 198,
    "يحيى بن سعيد القطان": 198,
    "القطان": 198,
    "عبد الرحمن بن مهدي": 198,
    "ابن مهدي": 198,
    "الشافعي": 204,
    "أبو داود الطيالسي": 204,
    "ابن سعد": 230,
    "يحيى بن معين": 233,
    "ابن معين": 233,
    "علي بن المديني": 234,
    "ابن المديني": 234,
    "أحمد بن حنبل": 241,
    "أحمد": 241,
    "عمرو بن علي الفلاس": 249,
    "الفلاس": 249,
    "البخاري": 256,
    "مسلم": 261,
    "العجلي": 261,
    "أبو زرعة": 264,
    "يعقوب بن شيبة": 262,
    "الجوزجاني": 259,
    "أبو داود": 275,
    "أبو حاتم": 277,
    "يعقوب بن سفيان": 277,
    "الفسوي": 277,
    "الترمذي": 279,
    "البزار": 292,
    "النسائي": 303,
    "الدولابي": 310,
    "ابن خزيمة": 311,
    "العقيلي": 322,
    "ابن أبي حاتم": 327,
    "ابن حبان": 354,
    "ابن عدي": 365,
    "الدارقطني": 385,
    "الحاكم": 405,
    "الخليلي": 446,
    "الخطيب": 463,
    "ابن عبد البر": 463,
    "ابن حزم": 456,
    "المزي": 742,
    "الذهبي": 748,
    "ابن حجر": 852,
}

# كاش خفيف لمعرّفات كتب الرجال ونتائج الراوي لتسريع استدعاءات البطاقة الجانبية
_RESOLVED_RIJAL_CACHE: Optional[List[Dict[str, Any]]] = None
_RAWI_PROFILE_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_RAWI_CACHE_TTL_SEC = 900.0


def _strip_diac(text: str) -> str:
    return _DIAC.sub("", str(text or ""))


def _fold(text: str) -> str:
    s = re.sub(r"<[^>]+>", " ", str(text or ""))
    s = _DIAC.sub("", s)
    s = s.translate(_AR_DIGITS)
    s = re.sub(r"[^\w\s]", " ", s)
    s = s.translate(_FOLD_MAP)
    return " ".join(s.split())


def _normalize_ibn(text: str) -> str:
    """توحيد (ابن) و(بن) داخل الأسماء المركّبة لمطابقة طبعات الشاملة المختلفة."""
    s = _fold(text)
    s = re.sub(r"\bابن\b", "بن", s)
    return " ".join(s.split())


def _name_tokens(name: str) -> List[str]:
    norm = _normalize_ibn(name)
    stop = {"بن", "ابو", "ابي", "الامام", "الحافظ", "الشيخ", "القاضي", "الفقيه", "رضي", "الله", "عنه", "عنها"}
    toks = [t for t in norm.split() if len(t) >= 2 and t not in stop]
    return toks


def _clean_narrator_query(name: str) -> str:
    s = _strip_diac(name)
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]|«[^»]*»", " ", s)
    s = re.sub(r"\b(الإمام|الحافظ|الشيخ|القاضي|رضي الله عنه|رضي الله عنها|رحمه الله|ت\s*\d+\s*هـ?)\b", " ", s)
    s = re.sub(r"[·•\-–—,:،؛]+", " ", s)
    return " ".join(s.split()).strip()


_NOISE_BOOK_PREFIXES = ("مختصر", "ملخص", "شذرات", "مصباح", "زوائد", "ذيل", "تكمله", "حاشيه", "تعليقات", "شرح", "نكت", "فهرس")


def _title_match_score(actual_title: str, title_hint: str, short_label: str) -> int:
    """التحقق الصارم من أن عنوان الكتاب الفعلي في الشاملة يطابق كتاب الرجال المطلوب (وليس مختصرًا أو كتابًا مختلفًا)."""
    act = _fold(actual_title)
    if not act:
        return 0
    # تجاهل الاختصارات والطبعات الثانوية في short_label (مثل ما بعد القوس أو الشرطة)
    core_short = _fold(re.split(r"[\(\-–—]", short_label)[0])
    core_hint = _fold(re.split(r"[\(\-–—]", title_hint)[0])
    # إن لم يكن المطلوب نفسه "تحرير"، نرفض أن يطابق "تحرير تقريب التهذيب" طلب "تقريب التهذيب"
    if "تحرير" not in core_short and "تحرير" in act:
        return 0
    # رفض الشروح والمختصرات والشذرات إذا لم تكن جزءًا من عنوان الكتاب المطلوب
    for bad in _NOISE_BOOK_PREFIXES:
        if bad in act and bad not in core_short and bad not in core_hint:
            return 0
    # كل كلمات short_label الأساسية (بطول >= 3) يجب أن ترد في العنوان الفعلي
    req_toks = [t for t in core_short.split() if len(t) >= 3 and t not in ("في", "من", "علي", "عن", "ابن", "ابي", "ط")]
    if not req_toks:
        return 0
    if not all(t in act for t in req_toks):
        return 0
    score = 100
    if act == core_short or act == core_hint:
        score += 120
    elif act.startswith(core_short):
        score += 80
    elif core_hint and core_hint in act:
        score += 55
    # تفضيل العنوان الأقصر والأصفى (مثل "تقريب التهذيب" على "إتحاف الأريب بتقريب التهذيب")
    score -= min(50, max(0, len(act) - len(core_short)))
    return score


def _resolve_rijal_books() -> List[Dict[str, Any]]:
    """حلّ معرّفات أمهات كتب الرجال في مكتبة الشاملة النشطة بدقة عالية (مع التحقق من العنوان لتوافق جميع نسخ الشاملة)."""
    global _RESOLVED_RIJAL_CACHE
    if _RESOLVED_RIJAL_CACHE is not None:
        return _RESOLVED_RIJAL_CACHE
    resolved: List[Dict[str, Any]] = []
    try:
        import shamela_local_mcp as sm
    except Exception:
        sm = None
    if sm is None:
        return []

    for bid_hint, title_hint, short_label, author, death, kind in RIJAL_CORE_BOOKS:
        chosen_bid = 0
        chosen_title = title_hint

        # (١) فحص المعرّف المقترح أولًا مع التحقق الإلزامي من مطابقة العنوان الفعلي
        try:
            pg = sm.get_page(bid_hint, page_num=1)
            if pg and pg.get("status") == "ok":
                act_title = str((pg.get("book") or {}).get("title") or "")
                if _title_match_score(act_title, title_hint, short_label) >= 90:
                    chosen_bid = bid_hint
                    chosen_title = act_title
        except Exception:
            pass

        # (٢) البحث الموثّق بالعنوان في فهرس الشاملة النشطة (للتوافق التام مع الشاملة الأصلية على ماك وويندوز والسحابة)
        if not chosen_bid:
            search_terms = [short_label]
            clean_hint = re.split(r"[\-–—]", title_hint)[0].strip()
            if clean_hint and clean_hint not in search_terms:
                search_terms.append(clean_hint)
            best_sc = 0
            best_cand = None
            for q_term in search_terms:
                try:
                    lb = sm.list_books(query=q_term, limit=20)
                    bks = lb.get("books") or []
                except Exception:
                    bks = []
                for bk in bks:
                    act_t = str(bk.get("title") or "")
                    sc = _title_match_score(act_t, title_hint, short_label)
                    if sc > best_sc:
                        best_sc = sc
                        best_cand = (int(bk["book_id"]), act_t)
                if best_sc >= 160:
                    break
            if best_cand and best_sc >= 80:
                chosen_bid, chosen_title = best_cand

        if chosen_bid:
            resolved.append({
                "book_id": chosen_bid,
                "title": chosen_title,
                "short_label": short_label,
                "author": author,
                "death_hijri": death,
                "kind": kind,
            })
    _RESOLVED_RIJAL_CACHE = resolved
    return resolved


def _get_page_body(book_id: int, part: Any, page_num: Any) -> str:
    try:
        import shamela_local_mcp as sm
        pg = sm.get_page(int(book_id), part=str(part or ""), page_num=page_num)
        if pg and pg.get("status") == "ok":
            return str((pg.get("page") or {}).get("body") or "")
    except Exception:
        pass
    return ""


def _get_search():
    import hadith_takhrij as ht
    return ht._search()


# نمط بداية ترجمة مرقّمة في كتب الرجال (مثل: "٧٥٥٩ - يحيى..." أو "(٥٢) ع سفيان..." أو "[٤٥٤٠] سعيد...")
_ENTRY_START_RE = re.compile(
    r"(?:^|[\r\n])\s*(?:[\[\(]?\s*([٠-٩\d]{1,5})\s*[\]\)]?\s*[-–—\.\):]?\s*|°\s*-\s*)",
    re.MULTILINE,
)


def _format_part_str(part: Any) -> str:
    p = str(part or "").strip()
    if not p or p.lower() in ("0", "null", "none"):
        return ""
    return f"ج{p} "


def _extract_canonical_search_name(full_name: str, fallback_name: str) -> str:
    """استخلاص الاسم النسبي المميّز (حتى الجدّ) من ترجمة التقريب لتمييز المتفق والمفترق في أمهات الرجال."""
    fn = _strip_diac(full_name or "").strip()
    if not fn:
        return fallback_name
    # إزالة أرقام الترجمة والرموز والوصف بعد الفاصلة
    fn = re.sub(r"^[\d٠-٩]+\s*[-–—\.\)]?\s*", "", fn)
    fn = fn.split("،", 1)[0].split(",", 1)[0].strip()
    # إزالة الجمل الاعتراضية مثل "بفتح الفاء..."
    fn = re.sub(r"\bب(?:فتح|ضم|كسر|تشديد|سكون|مهملة|معجمة|التصغير)[^،:]*", "", fn).strip()
    words = fn.split()
    if len(words) >= 4:
        return " ".join(words[:6])
    return fn or fallback_name


def _score_headword_match(
    head_text: str,
    raw_name: str,
    canonical_name: str = "",
) -> Tuple[int, str]:
    """حساب دقة مطابقة رأس الترجمة للراوي مع عقاب صارم لورود الاسم بعد (عن / أخو / والد / مولى / جد) وللمتفق والمفترق."""
    head_clean = _strip_diac(head_text).strip()
    # الرأس الحقيقي هو ما قبل النقطتين أو الجملة التعريفية الأولى (بحد أقصى 165 حرفًا)
    head_segment = head_clean.split(":", 1)[0][:165]
    head_norm = _normalize_ibn(head_segment)
    q_norm = _normalize_ibn(raw_name)
    q_toks = _name_tokens(raw_name)
    if not q_toks or not head_norm:
        return 0, ""

    # عقاب فوري إذا جاء اسم الراوي بعد أدوات النسبة لغيره في نفس الرأس
    # مثل: "إبراهيم بن صرمة الأنصاري، عن يحيى بن سعيد الأنصاري" أو "سعد بن سعيد أخو يحيى بن سعيد"
    first_tok = q_toks[0]
    pos = head_norm.find(first_tok)
    if pos < 0:
        return 0, ""
    prefix = head_norm[:pos].strip()
    # إزالة رموز المخرجين أو الرقم في أول السطر (مثل "ع سفيان" أو "52 ع سفيان" أو "ت س يحيى")
    prefix_no_syms = re.sub(r"^(?:[\d]+|ع|خ|م|د|ت|س|ق|خت|بخ|مد|عس|تمييز|صح|ز|ي|ص|فق|\s)+$", "", prefix).strip()
    if prefix_no_syms:
        # إذا سبقه اسم شخص آخر أو (عن / أخو / والد / جد / ابن / بنت / مولى / باب) فهذه ليست ترجمة الراوي نفسه!
        if re.search(r"\b(عن|اخو|اخت|والد|ابو|ام|جد|جده|ابن|بنت|مولي|خادم|تلميذ|شيخ|باب|ذكر|حفظ|كلام|معرفه|جلاله)\b", prefix_no_syms):
            return 0, ""
        # سماح محدود جدًا ببادئة مثل "أبو عبد الله" قبل الاسم
        if len(prefix_no_syms.split()) > 2:
            return 0, ""

    # حساب كم رمز من اسم الراوي طابق داخل رأس الترجمة (وبالترتيب)
    score = 0
    if q_norm in head_norm:
        score += 120
    matched = 0
    last_idx = -1
    ordered_bonus = 0
    for tk in q_toks:
        idx = head_norm.find(tk)
        if idx >= 0:
            matched += 1
            if idx >= last_idx:
                ordered_bonus += 12
                last_idx = idx
    if matched == 0:
        return 0, ""
    ratio = matched / len(q_toks)
    if len(q_toks) >= 2 and ratio < 0.65:
        return 0, ""
    if len(q_toks) >= 3 and matched < 2:
        return 0, ""
    score += int(ratio * 80) + ordered_bonus
    # مكافأة كبرى لبدء الرأس فعليًا بأول اسم للراوي
    if pos <= 18:
        score += 45

    # ضبط المتفق والمفترق: إذا حدّد السائل نسبةً أو شهرةً أخيرةً (مثل: الأنصاري، القطان، العطار، الثوري، المكي)
    # ولم ترد في رأس الترجمة (ولا في الاسم الكامل للترجمة)، نخصم بشدة لمنع الخلط بين متشابهَي الأسماء!
    if len(q_toks) >= 3:
        disambig = q_toks[-1]
        full_head_norm = _normalize_ibn(head_clean[:260])
        if disambig in head_norm:
            score += 48
        elif disambig in full_head_norm:
            score += 24
        else:
            # مثال: السائل طلب "يحيى بن سعيد الأنصاري"، والترجمة هي "يحيى بن سعيد بن العاص الأموي"
            score -= 95
    elif len(q_toks) >= 2 and q_toks[-1] in head_norm:
        score += 35

    # مكافأة إضافية قوية عند مطابقة اسم الجد المميز المستخلص من التقريب (مثل "قيس" في "يحيى بن سعيد بن قيس")
    if canonical_name:
        c_toks = [t for t in _name_tokens(canonical_name) if t not in q_toks]
        if c_toks:
            full_head_norm = _normalize_ibn(head_clean[:260])
            c_hits = sum(1 for t in c_toks[:3] if t in full_head_norm)
            if c_hits > 0:
                score += c_hits * 38
            elif len(q_toks) >= 2 and re.search(r"\b(العطار|القطان|الانصاري|الاموي|التميمي|القداح|المطوعي|العاص|سالم|فروخ|ابان|دينار)\b", full_head_norm):
                # إذا حملت الترجمة لقبًا/نسبًا مناقضًا لا وجود له في الاسم الأصلي ولا في الاسم المعياري
                c_all = _normalize_ibn(canonical_name)
                for clash in ("العطار", "القطان", "الانصاري", "الاموي", "التميمي", "القداح", "المطوعي", "العاص", "سالم", "فروخ", "ابان", "دينار"):
                    if clash in full_head_norm and clash not in q_norm and clash not in c_all:
                        score -= 110
                        break

    # خصم صارم لـ (تمييز) إلا إذا طابق لقبه الخاص في استعلام المستخدم
    if re.search(r"(?:^|[\s\(\.\[])تمييز(?:$|[\s\)\.\•])", head_clean[:240]):
        score -= 85
    return score, head_segment


def _slice_numbered_entry(
    page_body: str,
    next_page_body: str,
    raw_name: str,
    book_kind: str = "bio",
    canonical_name: str = "",
) -> Optional[Dict[str, Any]]:
    """استخلاص الترجمة المرقّمة الخاصة بالراوي وحده من نص الصفحة (مع إكمالها من الصفحة التالية عند الامتداد)."""
    if not page_body:
        return None
    text = page_body.replace("\r\n", "\n").replace("\r", "\n")
    # تقسيم الصفحة عند بدايات التراجم المرقّمة
    starts: List[Tuple[int, str]] = []
    for m in _ENTRY_START_RE.finditer(text):
        num = (m.group(1) or "").translate(_AR_DIGITS)
        # نتحقق أن ما بعد الرقم مباشرة نص عربي (وليس مجرد رقم صفحة أو سطر فارغ)
        tail = text[m.end(): m.end() + 40].lstrip()
        if re.match(r"^[\u0621-\u064A\(\[«]", tail):
            starts.append((m.start(), num))

    best: Optional[Dict[str, Any]] = None
    best_score = 0

    for i, (st, entry_num) in enumerate(starts):
        en = starts[i + 1][0] if i + 1 < len(starts) else len(text)
        chunk = text[st:en].strip()
        if len(chunk) < 12:
            continue
        is_cross_ref = chunk.lstrip().startswith("°") or "يأتي." in chunk[:120] or "في الكنى" in chunk[:120]
        sc, head_seg = _score_headword_match(chunk[:280], raw_name, canonical_name=canonical_name)
        if sc <= 0:
            continue
        # الترجمة المرقّمة الأصلية مقدَّمة بقوة على إحالات "° -" المختصرة أو المبهمات أو (تمييز)
        if entry_num and not is_cross_ref:
            sc += 55
        if is_cross_ref:
            sc -= 120
        # ترجيح الراوي المشهور (ع = الجماعة، خ، م) على المتشابه الهامشي الموسوم بـ "تمييز"
        chunk_clean = _strip_diac(chunk)
        if re.search(r"(?:^|[\.\s\(\[])تمييز(?:[\.\s•\)\]\r\n]|$)", chunk_clean[:360]):
            sc -= 95
        elif re.search(r"(?:^|[\.\s\(\[])ع(?:[\.\s•\)\]\r\n]|$)", chunk_clean[:360]):
            sc += 55
        elif re.search(r"(?:^|[\.\s\(\[])[خم](?:[\.\s•\)\]\r\n]|$)", chunk_clean[:360]):
            sc += 24
        if sc > best_score:
            # إذا كانت هذه آخر ترجمة في الصفحة وامتدت للصفحة التالية (مثل تعقيب "• بل:" في تحرير التقريب أو ترجمة مطوّلة)
            full_chunk = chunk
            if i == len(starts) - 1 and next_page_body:
                nxt = next_page_body.replace("\r\n", "\n").replace("\r", "\n")
                m_nxt = _ENTRY_START_RE.search(nxt)
                cont = nxt[: m_nxt.start()].strip() if m_nxt else nxt[:1100].strip()
                if cont:
                    full_chunk = (chunk + "\n" + cont).strip()
            best_score = sc
            best = {
                "score": sc,
                "entry_number": entry_num,
                "headword": head_seg,
                "text": full_chunk[:2800],
                "is_cross_ref": is_cross_ref,
            }

    # خط رجعة للكتب ذات التراجم الطويلة (سير أعلام النبلاء، تهذيب الكمال، تهذيب التهذيب) التي قد لا يبدأ الرأس برقم في نفس الصفحة
    if best is None and book_kind in ("bio", "sahabi"):
        lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
        for idx_ln, ln in enumerate(lines):
            sc, head_seg = _score_headword_match(ln[:220], raw_name, canonical_name=canonical_name)
            if sc >= 145:
                excerpt = "\n".join(lines[idx_ln: idx_ln + 12])[:2000]
                return {
                    "score": sc,
                    "entry_number": "",
                    "headword": head_seg,
                    "text": excerpt,
                }
    if best and best_score >= 120:
        return best
    return None


def _decode_kuttub_symbols(raw_tail: str) -> Tuple[List[str], List[str]]:
    """استخراج رموز المخرجين في آخر ترجمة التقريب/الكاشف وفكّها إلى أسماء كتب واضحة."""
    clean = _strip_diac(raw_tail).translate(_AR_DIGITS)
    # آخر جملة قصيرة قبل النقطة الأخيرة أو تعقيب "•"
    seg = clean.split("•", 1)[0].strip()
    # نلتقط الرموز في آخر 55 حرفًا من نص ابن حجر
    tail = seg[-55:]
    # إن سبقها نقطة (مثل: "مات سنة أربع وأربعين. ع.") نأخذ ما بعد آخر نقطة
    parts = [p.strip() for p in re.split(r"[\.،]", tail) if p.strip()]
    cand_str = parts[-1] if parts else tail
    # دعم طبعة التقريب (3076) التي تضع الرموز في آخر السطر بدون نقطة فاصلة مثل: "مات سنة أربع وأربعين أو بعدها ع"
    # أو "مات سنة ثمان وتسعين [ومائة] بخ م"
    non_sym = re.sub(r"(?:تمييز|خت|بخ|عخ|مق|مد|خد|تم|عس|سي|فق|[عخمدتسقزيبص4\s\.\-\(\)\[\]])", "", cand_str)
    if len(non_sym) > 5:
        # نلتقط فقط سلسلة الرموز المنفصلة في نهاية النص بعد آخر كلمة نثرية طويلة
        m_end = re.search(
            r"(?:^|\s)((?:(?:تمييز|خت|بخ|عخ|مق|مد|خد|تم|عس|سي|فق|[عخمدتسقزيبص4])(?:\s+|$)){1,7})$",
            cand_str.strip(),
        )
        if not m_end:
            return [], []
        cand_str = m_end.group(1).strip()
    tokens = re.findall(r"تمييز|خت|بخ|عخ|مق|مد|خد|تم|عس|سي|فق|[عخمدتسقزيبص4]", cand_str)
    syms: List[str] = []
    names: List[str] = []
    for t in tokens:
        if t in KUTTUB_SYMBOL_MAP and t not in syms:
            syms.append(t)
            names.append(KUTTUB_SYMBOL_MAP[t])
    return syms, names


_TAQRIB_VERDICT_SPLIT_RE = re.compile(
    r"\s+(?=(?:ثقة|ثبت|صدوق|ضعيف|مقبول|مستور|مجهول|متروك|كذاب|متهم|لين|صالح|صحابي|له صحبة|مخضرم|لا بأس به|ليس به بأس|مختلف فيه|إمام|حافظ|أحد الأئمة|فقيه)\b)"
)


def _parse_taqrib_entry(entry_text: str) -> Dict[str, Any]:
    """تحليل بنيوي دقيق لترجمة «تحرير تقريب التهذيب» أو «تقريب التهذيب» لاستخراج الطبقة والوفاة والخلاصة والرموز."""
    out: Dict[str, Any] = {
        "full_name": "",
        "tabaqah": "",
        "death_text": "",
        "taqrib_summary": "",
        "tahrir_verdict": "",
        "kuttub_symbols": [],
        "kuttub_names": [],
    }
    if not entry_text:
        return out
    clean = _strip_diac(entry_text).strip()
    # فصل نص ابن حجر عن تعقيب المحققين بشار وشعيب ("• ...")
    main_part = clean
    tahrir_part = ""
    if "•" in clean:
        main_part, tahrir_part = clean.split("•", 1)
        out["tahrir_verdict"] = " ".join(tahrir_part.split())[:650]

    # فصل الاسم (قبل النقطتين، أو قبل أول لفظ جرح/تعديل في طبعة التقريب 3076 الخالية من النقطتين)
    body = main_part
    if ":" in main_part:
        head, body = main_part.split(":", 1)
        head = re.sub(r"^[\d٠-٩]+\s*[-–—\.\)]?\s*", "", head).strip()
        out["full_name"] = " ".join(head.split())[:180]
    else:
        stripped_main = re.sub(r"^[\d٠-٩]+\s*[-–—\.\)]?\s*", "", main_part).strip()
        m_v = _TAQRIB_VERDICT_SPLIT_RE.search(stripped_main)
        if m_v and m_v.start() >= 6:
            out["full_name"] = " ".join(stripped_main[: m_v.start()].split())[:180]
            body = stripped_main[m_v.start():].strip()
        else:
            out["full_name"] = " ".join(stripped_main.split()[:12])
            body = stripped_main

    body_norm = " ".join(body.split())
    # استخراج الطبقة بدقة (مثل: "من الخامسة"، "من كبار التاسعة"، "من رؤوس الطبقة الثامنة"، "صحابي")
    m_tab = re.search(
        r"(من\s+(?:رؤوس\s+|كبار\s+|صغار\s+|أوساط\s+|أهل\s+)?(?:الطبقة\s+)?(?:الأولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة|الثامنة|التاسعة|العاشرة|الحادية\s+عشرة|الثانية\s+عشرة))",
        body_norm,
    )
    if m_tab:
        out["tabaqah"] = m_tab.group(1).strip()
    elif re.search(r"\b(صحابي|له صحبة|مخضرم)\b", body_norm):
        m_s = re.search(r"\b(صحابي(?:\s+جليل|\s+مشهور|\s+صغير)?|له صحبة|مخضرم)\b", body_norm)
        if m_s:
            out["tabaqah"] = m_s.group(1).strip()

    # استخراج الوفاة (مثل: "مات سنة أربع وأربعين أو بعدها" أو "استشهد سنة...")
    m_death = re.search(
        r"((?:مات|توفي|قتل|استشهد)\s+(?:سنة|في|بعد|قبل|نحو|قريب)[^\.•،]{3,75})",
        body_norm,
    )
    if m_death:
        out["death_text"] = re.sub(
            r"\s+(?:تمييز|خت|بخ|عخ|مق|مد|خد|تم|عس|سي|فق|[عخمدتسقزيبص4])(?:\s+(?:تمييز|خت|بخ|عخ|مق|مد|خد|تم|عس|سي|فق|[عخمدتسقزيبص4]))*\s*$",
            "",
            m_death.group(1).strip(),
        ).strip()

    # الخلاصة عند ابن حجر (ما قبل الطبقة أو الوفاة)
    summary_part = body_norm
    if m_tab and m_tab.start() > 2:
        summary_part = body_norm[: m_tab.start()].strip(" ،,:.")
    elif m_death and m_death.start() > 2:
        summary_part = body_norm[: m_death.start()].strip(" ،,:.")
    else:
        summary_part = body_norm.split(".", 1)[0].strip()
    out["taqrib_summary"] = summary_part[:220]

    syms, names = _decode_kuttub_symbols(main_part)
    out["kuttub_symbols"] = syms
    out["kuttub_names"] = names
    return out


def _infer_seecode_role(tabaqah: str, summary: str, tahrir: str) -> str:
    """تحديد الدور البصري المناسب للراوي في مشجّر SeeCode من خلاصته المحرّرة."""
    blob = _fold(f"{tabaqah} {summary}")
    if "صحابي" in blob or "له صحبه" in blob:
        return "sahabi"
    # تعقيب «تحرير التقريب» يُقدَّم فقط إذا ابتدأ باستدراك حكم جديد مثل «بل: ضعيف / بل: ثقة / بل: صدوق»
    tahrir_clean = _fold(tahrir[:160]) if tahrir else ""
    tahrir_override = tahrir_clean.startswith("بل ")
    verdict_first = tahrir_clean if tahrir_override else _fold(summary[:140])
    if any(k in verdict_first for k in ("كذاب", "متروك", "متهم", "ضعيف", "مجهول", "منكر", "لين", "واهي", "لا يحتج", "خلط", "اختلط", "سيئ الحفظ", "سيء الحفظ")):
        return "weak"
    if any(k in verdict_first for k in ("ثقه", "ثبت", "حافظ", "امام", "حجه", "متقن", "عدل")):
        return "thiqa"
    if any(k in verdict_first for k in ("صدوق", "حسن الحديث", "لا باس به", "ليس به باس", "مقبول", "صالح")):
        return "saduq"
    if any(k in blob for k in ("ضعيف", "متروك", "كذاب", "مجهول")):
        return "weak"
    if any(k in blob for k in ("ثقه", "ثبت", "حافظ")):
        return "thiqa"
    return "saduq"


def _extract_jarh_tadil_quotes(
    bio_sources: List[Dict[str, Any]],
    self_name: str = "",
    max_quotes: int = 10,
) -> List[Dict[str, Any]]:
    """استخراج أقوال أئمة الجرح والتعديل المسندة من نصوص التراجم وترتيبها زمنيًا بوفيات الأئمة."""
    self_norm = _normalize_ibn(self_name)
    critic_names = sorted(CRITIC_DEATH_YEAR.keys(), key=len, reverse=True)
    critic_alt = "|".join(re.escape(c) for c in critic_names)
    pat = re.compile(
        rf"(?:وقال|قال|وثّقه|وثقه|ضعّفه|ضعفه|ذكره)\s+(?:الإمام\s+|أبو\s+|ابن\s+)?({critic_alt})\b([^:\n]{{0,24}}):?\s*([^\.\n•]{{4,150}})"
    )
    seen_keys = set()
    quotes: List[Dict[str, Any]] = []
    for src in bio_sources:
        txt = _strip_diac(src.get("_full_text_for_quotes") or src.get("excerpt") or "")
        if not txt:
            continue
        cite = src.get("citation") or src.get("book_title") or ""
        for m in pat.finditer(txt):
            critic = m.group(1).strip()
            if self_norm and _normalize_ibn(critic) in self_norm:
                continue
            quote_body = " ".join((m.group(3) or "").split()).strip(" :،؛.")
            if len(quote_body) < 4:
                continue
            # تجنب السلاسل الإسنادية ("قال حدثنا..." أو "قال وأخبرنا...")
            if re.match(r"^(?:و)?(?:حدثنا|حدثني|أخبرنا|أخبرني|سمعت|أنبأنا|نا|ثنا)\b", quote_body):
                continue
            key = (critic, _fold(quote_body)[:36])
            if key in seen_keys:
                continue
            seen_keys.add(key)
            quotes.append({
                "critic": critic,
                "critic_death": CRITIC_DEATH_YEAR.get(critic, 999),
                "quote": quote_body[:180],
                "source": cite,
            })
    quotes.sort(key=lambda x: (x["critic_death"], x["critic"]))
    return quotes[:max_quotes]


def _scan_compact_book_direct(
    book: Dict[str, Any],
    clean_name: str,
    canonical_name: str = "",
) -> Tuple[bool, Optional[Dict[str, Any]]]:
    """مسح مباشر فائق السرعة عبر SQLite (_readable_book) للكتب المدمجة (التقريب وتحريره والكاشف وطبقات المدلسين)
    بلا اعتماد على Lucene/JVM وبـ 100% توافق مع الشاملة المحلية على ماك وويندوز والسحابة (~0.1–0.2ث للكتاب).
    يُعيد (scanned_completely, best_match)."""
    bid = int(book["book_id"])
    kind = book["kind"]
    toks = _name_tokens(clean_name)
    if not toks:
        return False, None
    try:
        import shamela_local_mcp as sm
        rb = sm._readable_book(bid)
    except Exception:
        rb = None
    if not rb:
        return False, None
    entries = rb.get("entries") or []
    # نستخدم المسح المباشر للكتب المدمجة فقط (<= 2600 صفحة) لضمان سرعة أقل من ربع ثانية
    if not entries or len(entries) > 2600:
        return False, None

    first_tok = toks[0]
    second_tok = toks[1] if len(toks) > 1 else ""
    best_match: Optional[Dict[str, Any]] = None
    fetch_fn = rb["fetch"]

    for i in range(0, len(entries), 120):
        chunk = entries[i: i + 120]
        try:
            fetched = fetch_fn(chunk)
        except Exception:
            continue
        for idx_p, pg in enumerate(fetched):
            body = pg.get("body") or ""
            if not body:
                continue
            b_norm = _normalize_ibn(body)
            if first_tok not in b_norm or (second_tok and second_tok not in b_norm):
                continue
            nxt = ""
            if idx_p + 1 < len(fetched):
                nxt = fetched[idx_p + 1].get("body") or ""
            elif i + 120 < len(entries):
                try:
                    nxt_list = fetch_fn([entries[i + 120]])
                    nxt = (nxt_list[0].get("body") or "") if nxt_list else ""
                except Exception:
                    nxt = ""
            sliced = _slice_numbered_entry(
                body, nxt, clean_name, book_kind=kind, canonical_name=canonical_name
            )
            if sliced and (best_match is None or sliced["score"] > best_match["score"]):
                part = str(pg.get("part") or "")
                if part.lower() in ("null", "none"):
                    part = ""
                pnum = pg.get("page_num")
                part_str = _format_part_str(part)
                num_str = f" · ت {sliced['entry_number']}" if sliced.get("entry_number") else ""
                best_match = {
                    "score": sliced["score"],
                    "book_id": bid,
                    "book_title": book["title"],
                    "short_label": book["short_label"],
                    "author": book["author"],
                    "death_hijri": book["death_hijri"],
                    "kind": kind,
                    "part": part,
                    "page_num": pnum,
                    "entry_number": sliced.get("entry_number") or "",
                    "headword": sliced.get("headword") or "",
                    "citation": f"{book['short_label']} ({part_str}ص{pnum}{num_str})",
                    "excerpt": sliced["text"],
                    "_full_text_for_quotes": sliced["text"],
                }
    return True, best_match


def _search_narrator_in_book(
    book: Dict[str, Any],
    clean_name: str,
    canonical_name: str = "",
    max_queries: int = 5,
) -> Optional[Dict[str, Any]]:
    """البحث الدقيق عن ترجمة راوٍ في كتاب رجال واحد وقصّ ترجمته المرقّمة."""
    # أولوية المسح المباشر للكتب المدمجة (تحرير التقريب، تقريب التهذيب، الكاشف، طبقات المدلسين) عبر SQLite
    # وإذا مُسح الكتاب كاملًا ولم يوجد الراوي (مثل راوٍ ليس في طبقات المدلسين)، فلا حاجة لإشغال Lucene!
    if book.get("kind") in ("tahrir", "taqrib", "kashif", "tadlis"):
        scanned_all, direct = _scan_compact_book_direct(book, clean_name, canonical_name=canonical_name)
        if scanned_all:
            return direct
    bid = int(book["book_id"])
    kind = book["kind"]
    search = _get_search()
    toks = _name_tokens(clean_name)
    if not toks:
        return None

    # بناء استعلامات مرشّحة ذكية: (١) العبارة الكاملة، (٢) بصيغة "ابن" بدل "بن" لطبعة تقريب التهذيب، (٣) الاسم المعياري أو الاسم والأب
    queries: List[Tuple[str, str]] = [(clean_name, "phrase")]
    if canonical_name and _normalize_ibn(canonical_name) != _normalize_ibn(clean_name):
        c_words = canonical_name.split()
        if len(c_words) >= 4:
            queries.append((" ".join(c_words[:5]), "phrase"))
    if " بن " in clean_name:
        queries.append((clean_name.replace(" بن ", " ابن "), "phrase"))
        parts = clean_name.split()
        # مثل: "يحيى بن سعيد الأنصاري" -> نجرب "يحيى بن سعيد" لأن النسب قد يفصل بينهما اسم الجد ("يحيى بن سعيد بن قيس الأنصاري")!
        if len(parts) >= 4 and parts[1] in ("بن", "ابن"):
            core3 = " ".join(parts[:3])
            queries.append((core3, "phrase"))
            queries.append((core3.replace(" بن ", " ابن "), "phrase"))
        elif len(parts) >= 3 and parts[0] in ("عبد", "أبو", "أبي") and parts[2] in ("بن", "ابن") and len(parts) >= 4:
            core4 = " ".join(parts[:4])
            queries.append((core4, "phrase"))
            queries.append((core4.replace(" بن ", " ابن "), "phrase"))
    # خط رجعة words بكل رموز الاسم (بدون "بن") لحالات اختلاف رسم الجد
    if len(toks) >= 2:
        queries.append((" ".join(toks[:4]), "words"))

    # إزالة التكرار مع الحفاظ على الترتيب
    dedup_queries: List[Tuple[str, str]] = []
    seen_q = set()
    for q_pair in queries:
        if q_pair not in seen_q:
            seen_q.add(q_pair)
            dedup_queries.append(q_pair)

    seen_pages = set()
    best_match: Optional[Dict[str, Any]] = None

    for q_str, q_mode in dedup_queries[:max_queries]:
        try:
            r = search.search(q_str, mode=q_mode, book_ids=[bid], limit=6)
            hits = r.get("results") or []
        except Exception:
            hits = []
        if not hits:
            continue
        for h in hits[:5]:
            part = str(h.get("part") or "")
            if part.lower() in ("null", "none"):
                part = ""
            pnum = h.get("page_num")
            pkey = (part, str(pnum))
            if pkey in seen_pages:
                continue
            seen_pages.add(pkey)
            body = _get_page_body(bid, part, pnum)
            if not body:
                continue
            next_body = ""
            try:
                if str(pnum).isdigit():
                    next_body = _get_page_body(bid, part, int(pnum) + 1)
            except Exception:
                next_body = ""
            sliced = _slice_numbered_entry(
                body, next_body, clean_name, book_kind=kind, canonical_name=canonical_name
            )
            if sliced and (best_match is None or sliced["score"] > best_match["score"]):
                part_str = _format_part_str(part)
                num_str = f" · ت {sliced['entry_number']}" if sliced.get("entry_number") else ""
                best_match = {
                    "score": sliced["score"],
                    "book_id": bid,
                    "book_title": book["title"],
                    "short_label": book["short_label"],
                    "author": book["author"],
                    "death_hijri": book["death_hijri"],
                    "kind": kind,
                    "part": part,
                    "page_num": pnum,
                    "entry_number": sliced.get("entry_number") or "",
                    "headword": sliced.get("headword") or "",
                    "citation": f"{book['short_label']} ({part_str}ص{pnum}{num_str})",
                    "excerpt": sliced["text"],
                    "_full_text_for_quotes": sliced["text"],
                }
        # إذا وجدنا تطابقًا قويًا جدًا (> 250) لترجمة مرقّمة أصلية نتوقف مبكرًا لتوفير الوقت
        if best_match and best_match["score"] >= 250 and best_match.get("entry_number"):
            break

    return best_match


def _sweep_bio_books_via_toc(
    bio_books: List[Dict[str, Any]],
    clean_name: str,
    canonical_name: str = "",
) -> Dict[int, Dict[str, Any]]:
    """مسح فهارس أمهات كتب الرجال المطوّلة عبر SQLite مباشرةً (search_toc_across_books) بدقة عالية وسرعة فائقة دون إشغال Lucene."""
    if not bio_books:
        return {}
    try:
        import shamela_local_mcp as sm
        if not hasattr(sm, "search_toc_across_books"):
            return {}
    except Exception:
        return {}

    book_map = {int(b["book_id"]): b for b in bio_books}
    book_ids = list(book_map.keys())
    toc_queries: List[str] = []
    if canonical_name:
        cw = canonical_name.split()
        if len(cw) >= 4:
            toc_queries.append(" ".join(cw[:5]))
    if clean_name and clean_name not in toc_queries:
        toc_queries.append(clean_name)

    best_toc_per_book: Dict[int, Tuple[int, Dict[str, Any]]] = {}
    for tq in toc_queries[:2]:
        try:
            resp = sm.search_toc_across_books(tq, book_ids=book_ids, max_hits=72, per_book_limit=6)
            rows = resp.get("results") or []
        except Exception:
            rows = []
        for row in rows:
            bid = int(row.get("book_id") or 0)
            if bid not in book_map:
                continue
            heading = str(row.get("heading") or "")
            snippet = str(row.get("snippet") or "")
            sc_h, _ = _score_headword_match(heading, clean_name, canonical_name=canonical_name)
            if sc_h <= 0:
                continue
            # مكافأة إذا كان الرأس في الفهرس نفسه يحتوي رمز الجماعة (ع) أو مطابقًا تمامًا للنسب
            h_clean = _strip_diac(heading)
            if re.search(r"(?:^|[\.\s\(\[])ع(?:[\.\s\)\]]|$)", h_clean):
                sc_h += 45
            if re.search(r"(?:^|[\.\s\(\[])تمييز(?:[\.\s\)\]]|$)", h_clean):
                sc_h -= 90
            # التحقق من أن النص المصاحب يؤكد نفس النسب المميز عند وجوده
            if canonical_name:
                c_extra = [t for t in _name_tokens(canonical_name) if t not in _name_tokens(clean_name)][:2]
                if c_extra and any(t in _normalize_ibn(snippet[:300]) for t in c_extra):
                    sc_h += 28
            prev = best_toc_per_book.get(bid)
            if prev is None or sc_h > prev[0]:
                best_toc_per_book[bid] = (sc_h, row)

    out: Dict[int, Dict[str, Any]] = {}
    for bid, (toc_sc, row) in best_toc_per_book.items():
        if toc_sc < 130:
            continue
        book = book_map[bid]
        part = str(row.get("part") or "")
        if part.lower() in ("null", "none"):
            part = ""
        pnum = row.get("page_num")
        body = _get_page_body(bid, part, pnum)
        if not body:
            continue
        next_body = ""
        next2_body = ""
        try:
            if str(pnum).isdigit():
                next_body = _get_page_body(bid, part, int(pnum) + 1)
                # في المطوّلات (تهذيب الكمال، سير أعلام النبلاء، تهذيب التهذيب) نلتقط الصفحة التالية أيضًا لأقوال الجرح والتعديل
                if book["short_label"] in ("تهذيب الكمال", "سير أعلام النبلاء", "تهذيب التهذيب"):
                    next2_body = _get_page_body(bid, part, int(pnum) + 2)
        except Exception:
            pass
        sliced = _slice_numbered_entry(
            body, next_body, clean_name, book_kind=book["kind"], canonical_name=canonical_name
        )
        if not sliced:
            # إذا طابق العنوان الفهرسي بدقة عالية جدًا نأخذ مقطع الصفحة حول العنوان مباشرةً
            if toc_sc < 175:
                continue
            m_num = re.search(r"([٠-٩\d]{1,5})", str(row.get("heading") or ""))
            sliced = {
                "score": toc_sc,
                "entry_number": (m_num.group(1).translate(_AR_DIGITS) if m_num else ""),
                "headword": str(row.get("heading") or "")[:160],
                "text": (body + ("\n" + next_body[:900] if next_body else ""))[:2600],
            }
        else:
            # دمج تعزيز الفهرس
            sliced["score"] = max(sliced["score"], toc_sc + 25)
        part_str = _format_part_str(part)
        num_str = f" · ت {sliced['entry_number']}" if sliced.get("entry_number") else ""
        full_for_quotes = sliced["text"] + ("\n" + next2_body[:1600] if next2_body else "")
        out[bid] = {
            "score": sliced["score"],
            "book_id": bid,
            "book_title": book["title"],
            "short_label": book["short_label"],
            "author": book["author"],
            "death_hijri": book["death_hijri"],
            "kind": book["kind"],
            "part": part,
            "page_num": pnum,
            "entry_number": sliced.get("entry_number") or "",
            "headword": sliced.get("headword") or "",
            "citation": f"{book['short_label']} ({part_str}ص{pnum}{num_str})",
            "excerpt": sliced["text"],
            "_full_text_for_quotes": full_for_quotes,
        }
    return out


def rawi_profile(
    name: str,
    include_full_bios: bool = True,
    max_sources: int = 10,
) -> Dict[str, Any]:
    """ملف الراوي الموثّق من أمهات كتب الرجال في الشاملة:
    البطاقة (الطبقة، الوفاة، الخلاصة في التقريب وتحريره والكاشف، التدليس، رموز من أخرج له)
    + أقوال أئمة الجرح والتعديل مرتَّبةً بالوفاة + مصادر ترجمته بالجزء والصفحة."""
    t0 = time.monotonic()
    clean_name = _clean_narrator_query(name)
    if not clean_name or len(clean_name) < 2:
        return {"status": "error", "message": "يلزم تمرير اسم الراوي في name."}

    cache_key = f"{_normalize_ibn(clean_name)}|{int(bool(include_full_bios))}|{int(max_sources or 10)}"
    cached = _RAWI_PROFILE_CACHE.get(cache_key)
    if cached and (time.monotonic() - cached[0]) < _RAWI_CACHE_TTL_SEC:
        return cached[1]

    books = _resolve_rijal_books()
    core_kinds = ("tahrir", "taqrib", "kashif")
    core_books = [b for b in books if b["kind"] in core_kinds]
    tadlis_books = [b for b in books if b["kind"] == "tadlis"]
    bio_books = [b for b in books if b["kind"] not in ("tahrir", "taqrib", "kashif", "tadlis")]

    # المرحلة (١): ضبط هوية الراوي والاسم المعياري (حتى الجد) من المراجع المحورية الثلاثة أولًا عبر المسح المباشر SQLite
    matches: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(3, max(1, len(core_books)))) as ex:
        futs = {ex.submit(_search_narrator_in_book, b, clean_name, "", 5): b for b in core_books}
        for fut in concurrent.futures.as_completed(futs):
            try:
                res = fut.result()
                if res:
                    matches.append(res)
            except Exception:
                continue

    # استخراج البيانات المهيكلة من المراجع الأساسية (تحرير التقريب ← تقريب التهذيب ← الكاشف)
    by_kind: Dict[str, Dict[str, Any]] = {}
    for m in matches:
        k = m["kind"]
        if k not in by_kind or m["score"] > by_kind[k]["score"]:
            by_kind[k] = m

    card: Dict[str, Any] = {
        "full_name": clean_name,
        "taqrib_number": "",
        "tabaqah": "",
        "death_text": "",
        "taqrib_summary": "",
        "tahrir_verdict": "",
        "kashif_summary": "",
        "tadlis_info": "",
        "kuttub_symbols": [],
        "kuttub_names": [],
        "role_suggestion": "saduq",
    }

    primary_taqrib = by_kind.get("tahrir") or by_kind.get("taqrib")
    if primary_taqrib:
        parsed = _parse_taqrib_entry(primary_taqrib["excerpt"])
        card.update(parsed)
        card["taqrib_number"] = primary_taqrib.get("entry_number") or ""

    kashif = by_kind.get("kashif")
    if kashif:
        k_txt = " ".join(_strip_diac(kashif["excerpt"]).split())
        card["kashif_summary"] = k_txt[:340]
        if not card["kuttub_symbols"]:
            syms, names = _decode_kuttub_symbols(k_txt)
            card["kuttub_symbols"] = syms
            card["kuttub_names"] = names

    canonical_name = _extract_canonical_search_name(card.get("full_name") or "", clean_name)

    # فحص «طبقات المدلسين» بعد ضبط الاسم المعياري حتى لا يُخلَط بين متشابهين (مثل يحيى الأنصاري ويحيى القطان)
    for tb in tadlis_books:
        try:
            t_res = _search_narrator_in_book(tb, clean_name, canonical_name=canonical_name, max_queries=3)
            if t_res and t_res["score"] >= 165:
                matches.append(t_res)
                by_kind["tadlis"] = t_res
        except Exception:
            pass

    tadlis = by_kind.get("tadlis")
    if tadlis:
        t_txt = " ".join(_strip_diac(tadlis["excerpt"]).split())
        card["tadlis_info"] = f"{t_txt[:260]} [{tadlis['citation']}]"

    # المرحلة (٢): مسح فهارس أمهات كتب الرجال المطوّلة عبر SQLite TOC (بـ ~1.2 ثانية للجميع دون إشغال Lucene!)
    # مع تقييد البحث بالاسم المعياري المستخلص من التقريب لمنع خلط المتفق والمفترق
    if include_full_bios and bio_books:
        is_non_sahabi_early = bool(card["tabaqah"] and "صحابي" not in card["tabaqah"] and "صحبة" not in card["tabaqah"])
        sweep_books = [b for b in bio_books if not (is_non_sahabi_early and b["kind"] == "sahabi")]
        toc_hits = _sweep_bio_books_via_toc(sweep_books, clean_name, canonical_name=canonical_name)
        matches.extend(toc_hits.values())
        # خط رجعة خفيف عبر Lucene لأهم المطوّلات فقط إذا قلّت نتائج فهارس TOC عن 3 كتب
        priority_fallback_labels = ("تهذيب الكمال", "الجرح والتعديل", "الثقات")
        missing_priority = (
            [b for b in sweep_books if b["short_label"] in priority_fallback_labels and int(b["book_id"]) not in toc_hits]
            if len(toc_hits) < 3 else []
        )
        if missing_priority:
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
                futs2 = {ex.submit(_search_narrator_in_book, b, clean_name, canonical_name, 3): b for b in missing_priority}
                for fut in concurrent.futures.as_completed(futs2):
                    try:
                        res = fut.result()
                        if res:
                            matches.append(res)
                    except Exception:
                        continue
    elif not primary_taqrib:
        # إذا كان صحابيًا ولم يُضبط في التقريب، نفحص كتب الصحابة عبر TOC
        sahabi_books = [b for b in bio_books if b["kind"] == "sahabi"]
        if sahabi_books:
            toc_sah = _sweep_bio_books_via_toc(sahabi_books, clean_name, canonical_name=canonical_name)
            matches.extend(toc_sah.values())
            for m in toc_sah.values():
                if "sahabi" not in by_kind or m["score"] > by_kind["sahabi"]["score"]:
                    by_kind["sahabi"] = m

    # تحديث by_kind بالنتائج الجديدة (للصحابة)
    for m in matches:
        k = m["kind"]
        if k not in by_kind or m["score"] > by_kind[k]["score"]:
            by_kind[k] = m

    # إن كان صحابيًا ولم يرد في التقريب بطبقة تابعة للتابعين، نأخذ من الإصابة أو أسد الغابة (بتحقق قوي >= 210)
    if not card["tabaqah"] and by_kind.get("sahabi") and by_kind["sahabi"]["score"] >= 210 and not primary_taqrib:
        card["tabaqah"] = "صحابي"
        if not card["taqrib_summary"]:
            card["taqrib_summary"] = "صحابي جليل (الصحابة كلهم عدول)"

    # إن ثبُت أنه من طبقة التابعين أو الأتباع (غير صحابي)، نُبعد كتب الصحابة من قائمة مصادر ترجمته حتى لا تُظهر خلطًا
    is_non_sahabi = bool(card["tabaqah"] and "صحابي" not in card["tabaqah"] and "صحبة" not in card["tabaqah"])
    filtered_matches = [m for m in matches if not (is_non_sahabi and m["kind"] == "sahabi")]

    card["role_suggestion"] = _infer_seecode_role(
        card["tabaqah"], card["taqrib_summary"] or card["kashif_summary"], card["tahrir_verdict"]
    )

    # استخراج أقوال أئمة الجرح والتعديل من جميع التراجم المضبوطة قبل القصّ
    jarh_quotes = _extract_jarh_tadil_quotes(filtered_matches, self_name=clean_name, max_quotes=10)

    # ترتيب مصادر الترجمة زمنيًا بوفاة المؤلف (الأقدم فالأقدم) مع ضمان ظهور المراجع الأساسية (التقريب وتحريره والكاشف) دائمًا
    filtered_matches.sort(key=lambda x: (x["death_hijri"], -x["score"]))
    cap = max(3, min(int(max_sources or 10), 18))
    selected_matches = filtered_matches[:cap]
    selected_ids = {int(m["book_id"]) for m in selected_matches}
    # إن كان المستخدم طلب حدًا صغيرًا (مثل 5) نضمن بقاء تحرير التقريب/التقريب والكاشف ضمن القائمة
    for must_kind in ("tahrir", "taqrib", "kashif"):
        mk = by_kind.get(must_kind)
        if mk and int(mk["book_id"]) not in selected_ids and len(selected_matches) >= 3:
            selected_matches[-1] = mk
            selected_ids.add(int(mk["book_id"]))
            selected_matches.sort(key=lambda x: (x["death_hijri"], -x["score"]))

    bio_sources = []
    for m in selected_matches:
        bio_sources.append({
            "book_id": m["book_id"],
            "book_title": m["book_title"],
            "short_label": m["short_label"],
            "author": m["author"],
            "death_hijri": m["death_hijri"],
            "part": m["part"],
            "page_num": m["page_num"],
            "entry_number": m["entry_number"],
            "citation": m["citation"],
            "excerpt": m["excerpt"][:950],
        })

    # تكوين خلاصة واحدة جاهزة للعرض الفوري في بطاقة الراوي
    verdict_parts = []
    if card["taqrib_summary"]:
        verdict_parts.append(f"التقريب: {card['taqrib_summary']}")
    if card["tahrir_verdict"]:
        verdict_parts.append(f"تحرير التقريب: {card['tahrir_verdict'][:240]}")
    elif card["kashif_summary"] and not card["taqrib_summary"]:
        verdict_parts.append(f"الكاشف: {card['kashif_summary'][:200]}")
    summary_line = " | ".join(verdict_parts) if verdict_parts else (
        f"تُرجم له في {len(bio_sources)} مصدرًا من أمهات كتب الرجال." if bio_sources else "لم يُعثر على ترجمة مطابقة بدقة في الأمهات الممسوحة."
    )

    elapsed = round(time.monotonic() - t0, 3)
    result: Dict[str, Any] = {
        "status": "ok",
        "tool": "rawi_profile",
        "query": name,
        "clean_name": clean_name,
        "found": bool(bio_sources),
        "card": card,
        "summary_line": summary_line,
        "jarh_tadil_quotes": jarh_quotes,
        "bio_sources": bio_sources,
        "sources_count": len(bio_sources),
        "elapsed_sec": elapsed,
    }
    # لا نُخزّن في الكاش نتيجة ناقصة بدون بطاقة أساسية إن حدث تعثر عابر
    if card.get("taqrib_summary") or card.get("kashif_summary") or len(bio_sources) >= 2:
        _RAWI_PROFILE_CACHE[cache_key] = (time.monotonic(), result)
    return result


def _extract_hadith_window(page_body: str, quote: str, max_len: int = 750) -> str:
    """قصّ مقطع السند والمتن الخاص بالحديث المطلوب من نص الصفحة بدقة (بدل بداية الصفحة العشوائية)."""
    if not page_body:
        return ""
    body_clean = " ".join(page_body.replace("\r", "\n").split())
    if len(body_clean) <= max_len:
        return body_clean
    import hadith_takhrij as ht
    words = [w for w in ht._distinctive_words(quote) if len(w) >= 3]
    best_pos = -1
    bf = _fold(body_clean)
    # نبحث عن أول كلمة مميزة في المتن، ونرجع قبلها ~380 حرفًا لالتقاط كامل السند الذي يسبق المتن!
    for w in words[:4]:
        idx = bf.find(w)
        if idx >= 0:
            best_pos = idx
            break
    if best_pos < 0:
        return body_clean[:max_len]
    # تحويل موضع النص المطوي تقريبيًا إلى موضع في النص الأصلي (بسبب التشكيل)
    scale = len(body_clean) / max(1, len(bf))
    approx = int(best_pos * scale)
    start = max(0, approx - 420)
    end = min(len(body_clean), start + max_len)
    return body_clean[start:end].strip()


def _clean_primary_hadith_query(hadith_text: str) -> str:
    """تنظيف متن الحديث المطلوب وعزله عن أي ألفاظ بديلة مُلحقة بـ (وفي لفظ / وفي رواية / وبلفظ)
    حتى لا ينحرف التخريج عن اللفظ المطلوب إلى لفظ آخر."""
    s = " ".join(str(hadith_text or "").split()).strip()
    if not s:
        return ""
    # قصّ أي لفظ ثانٍ مضاف بعد "وفي لفظ:" أو "وبلفظ:" أو "وفي رواية:"
    s = re.split(r"\s+(?:و)?(?:في\s+لفظ|بلفظ|في\s+رواية|أو\s+بلفظ)\s*[:«\"]?", s, maxsplit=1)[0].strip()
    # إذا كان محصورًا داخل أول علامتي تنصيص «...» نأخذ ما داخلهما فقط
    m_g = re.search(r"«([^»]{8,220})»", s)
    if m_g:
        s = m_g.group(1).strip()
    s = s.strip("«»\"'()[]،؛:. ")
    return " ".join(s.split()).strip()


def takhrij_all_routes(
    hadith_text: str,
    max_books: int = 14,
    db_path: str = "",
) -> List[Dict[str, Any]]:
    """تخريج استقصائي متوازٍ للحديث عبر جميع طبقات كتب السنة (لا يقف عند الصحيحين وحدهما،
    ويراعي فروق الروايات اللفظية مثل «بالنية / بالنيات» و«لامرئ / لكل امرئ»،
    مع التزام صارم باللفظ المطلوب واستبعاد التراجم والأبواب التي لا يرد فيها المتن نفسه)."""
    import hadith_takhrij as ht
    quote = _clean_primary_hadith_query(hadith_text)
    words = ht._distinctive_words(quote)
    if len(_fold(quote)) < 8 or len(words) < 2:
        return []

    cap = max(4, min(int(max_books or 14), 24))
    search = _get_search()
    # نستخدم الكلمات الأصلية غير المطوية لـ Lucene مع استبعاد حروف المعاني الشائعة، لأن Lucene يفهرس بالرسم العربي الأصلي
    raw_words = [
        w for w in re.findall(r"[\u0621-\u064A]{3,}", _strip_diac(quote))
        if _fold(w) not in ht._STOP_HADITH and _fold(w) not in ("انما", "وانما", "لكل", "فمن", "كانت", "لفظ", "روايه")
    ]
    if len(raw_words) < 2:
        raw_words = [w for w in re.findall(r"[\u0621-\u064A]{2,}", _strip_diac(quote))]
    # ترتيب الكلمات الدالة بدون تكرار مع الحفاظ على الظهور الأول وتجنّب كلمات الهمزة المتغيرة في الطليعة
    uniq_raw: List[str] = []
    for w in raw_words:
        if w not in uniq_raw:
            uniq_raw.append(w)
    probe_phrase = " ".join(uniq_raw[:5])
    # بناء خطة بحث مضغوطة من 4 استعلامات متكاملة (عبارة + كلمات + طرفا الجملة + جذور)
    # لتغطية فروق الرواية اللفظية (بالنيات/بالنية، الخالق/الله) دون إغراق حوض جسور Lucene
    query_plan: List[Tuple[str, str]] = []
    _seen_q = set()
    def _add_qp(q_s: str, q_m: str) -> None:
        q_k = (" ".join(q_s.split()), q_m)
        if q_k[0] and q_k not in _seen_q:
            _seen_q.add(q_k)
            query_plan.append(q_k)

    if len(uniq_raw) >= 3:
        _add_qp(probe_phrase, "phrase")
        _add_qp(" ".join(uniq_raw[:3]), "words")
    if len(uniq_raw) >= 2:
        _add_qp(f"{uniq_raw[0]} {uniq_raw[-1]}", "words")
    stable_root = [w for w in uniq_raw if "ئ" not in w and "ؤ" not in w][:3] or uniq_raw[:2]
    if len(stable_root) >= 2:
        _add_qp(" ".join(stable_root[:2]), "root")

    distinct = sorted(set(words), key=len, reverse=True)[:5]

    def _strip_chapter_headings(body: str) -> str:
        """إزالة سطور تراجم الأبواب (مثل: «٢٩ - باب ما جاء لا طاعة لمخلوق...») عند التحقق من ورود المتن الفعلي."""
        lines_out = []
        for ln in body.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            ln_clean = _strip_diac(ln).strip()
            # إذا كان السطر كله ترجمة باب (يبدأ بـ "باب" أو "رقم - باب" وليس فيه إسناد "حدثنا/أخبرنا/عن")
            if re.match(r"^(?:[\d٠-٩]+\s*[-–—\.\)]?\s*)?باب\b", ln_clean) and not re.search(r"\b(حدثنا|حدثني|أخبرنا|أخبرني|ثنا|نا)\b", ln_clean):
                continue
            # أيضًا نحذف ترجمة الباب المدمجة في سطر واحد قبل رقم الحديث التالي (مثل: "٢٩ - باب ما جاء ... ١٨٠٣ - حدثنا")
            ln_no_bab = re.sub(
                r"(?:[\d٠-٩]+\s*[-–—\.\)]?\s*)?باب\s+[^\n]{4,140}?(?=\s*[\d٠-٩]{1,5}\s*[-–—\.\)]\s*(?:حدثنا|حدثني|أخبرنا|أخبرني|ثنا|نا|عن))",
                " ",
                ln_clean,
            )
            lines_out.append(ln_no_bab)
        return "\n".join(lines_out)

    def _word_in_folded(w: str, pf: str) -> bool:
        w_no_p = w[1:] if len(w) >= 5 and w[0] in ("ب", "ل", "و", "ف", "ك") else w
        stem = (
            w_no_p[:-2] if len(w_no_p) >= 6 and w_no_p.endswith(("ات", "ون", "ين", "يه"))
            else (w_no_p[:-1] if len(w_no_p) >= 5 and w_no_p.endswith(("ه", "ا", "ي")) else w_no_p)
        )
        return (w in pf) or (w_no_p in pf) or (len(stem) >= 3 and stem in pf)

    def _page_matches_relaxed(body: str) -> bool:
        # استبعاد تراجم الأبواب أولًا حتى لا يُحسب عنوان باب في الترمذي كأنه متن حديث!
        matn_only = _strip_chapter_headings(body)
        if not matn_only.strip():
            return False
        if ht._contains(matn_only, quote):
            return True
        pf = _fold(matn_only)
        if not pf:
            return False
        core = [w for w in distinct if len(w) >= 3 and w not in ("انما", "وانما", "لكل", "فمن", "كانت")]
        if not core:
            core = distinct
        if not core:
            return False
        hits_w = sum(1 for w in core if _word_in_folded(w, pf))
        # إلزام وجود أقوى كلمة فارقة في اللفظ المطلوب (مثل «مخلوق» في «لا طاعة لمخلوق في معصية الخالق»)
        # لمنع تسرّب حديث ذي لفظ مغاير مثل «إنما الطاعة في المعروف»!
        anchor_w = core[0]
        if len(core) >= 3 and len(anchor_w) >= 5 and not _word_in_folded(anchor_w, pf):
            return False
        min_ratio = 0.72 if len(core) >= 3 else 0.65
        return hits_w >= min(2, len(core)) and (hits_w / len(core)) >= min_ratio

    def _search_tier_all_works(tier_tuple) -> List[Dict[str, Any]]:
        tier_name, works = tier_tuple
        bid_to_work: Dict[int, tuple] = {}
        primary_bids: List[int] = []
        for work_name, famous in works:
            eds = ht.editions_for_work(work_name, db_path)
            if eds:
                ed0 = eds[0]
                bid = int(ed0["book_id"])
                bid_to_work[bid] = (work_name, famous, ed0.get("title") or work_name)
                primary_bids.append(bid)
        if not primary_bids:
            return []

        found_by_work: Dict[str, Dict[str, Any]] = {}
        for q_try, q_mode in query_plan:
            if time.monotonic() > deadline:
                break
            missing_bids = [b for b in primary_bids if bid_to_work[b][0] not in found_by_work]
            if not missing_bids:
                break
            try:
                r = search.search(q_try, mode=q_mode, book_ids=missing_bids, limit=max(18, len(missing_bids) * 4))
                hits = r.get("results") or []
            except Exception:
                hits = []
            for h in hits:
                bid = int(h.get("book_id") or 0)
                info = bid_to_work.get(bid)
                if not info:
                    continue
                work_name, famous, title = info
                part = str(h.get("part") or "")
                page = ht.to_int(h.get("page_num")) or h.get("page_num")
                body = _get_page_body(bid, part, page)
                if not body or not _page_matches_relaxed(body):
                    continue
                hnum = ht.hadith_number_at(body, quote)
                if work_name in found_by_work:
                    prev = found_by_work[work_name]
                    prev["occurrences"] += 1
                    # نفضّل الموضع الذي يحمل رقم حديث ظاهر أو الأسبق جزءًا وصفحة (مثل ح 1 ج1 ص6 في البخاري بدل ج7 ص45)
                    prev_has = prev.get("hadith_number") is not None
                    curr_has = hnum is not None
                    prev_pos = (ht.to_int(prev.get("part")) or 999, ht.to_int(prev.get("page")) or 99999)
                    curr_pos = (ht.to_int(part) or 999, ht.to_int(page) or 99999)
                    if (curr_has and not prev_has) or (curr_has == prev_has and curr_pos < prev_pos):
                        num_txt = f"ح ({hnum})" if curr_has else "بلا رقم ظاهر"
                        part_txt = _format_part_str(part)
                        prev.update({
                            "hadith_number": hnum,
                            "part": part,
                            "page": page,
                            "citation": f"{h.get('title') or title} — {num_txt} · {part_txt}ص{page}",
                            "isnad_excerpt": _extract_hadith_window(body, quote, max_len=780),
                        })
                    continue
                isnad_excerpt = _extract_hadith_window(body, quote, max_len=780)
                num_txt = f"ح ({hnum})" if hnum is not None and str(hnum).strip() else "بلا رقم ظاهر"
                part_txt = _format_part_str(part)
                found_by_work[work_name] = {
                    "tier": tier_name,
                    "famous": famous,
                    "work": work_name,
                    "book_id": bid,
                    "title": h.get("title") or title,
                    "hadith_number": hnum,
                    "part": part,
                    "page": page,
                    "occurrences": 1,
                    "citation": f"{h.get('title') or title} — {num_txt} · {part_txt}ص{page}",
                    "isnad_excerpt": isnad_excerpt,
                }
        order = {w: i for i, (w, _) in enumerate(works)}
        return sorted(found_by_work.values(), key=lambda x: order.get(x["work"], 99))

    deadline = time.monotonic() + 22.0
    # استخدام عاملين فقط حتى لا يتكدّس حوض جسور Lucene (3 عمال) ويسقط قاطع الأمان (120ث)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        tier_results = list(ex.map(_search_tier_all_works, ht.TIERS))

    all_hits: List[Dict[str, Any]] = []
    for tier_hits in tier_results:
        for item in tier_hits:
            all_hits.append(item)
            if len(all_hits) >= cap:
                return all_hits
    return all_hits


_ISNAD_CHAIN_RE = re.compile(
    r"(?:حدثنا|حدثني|أخبرنا|أخبرني|أنبأنا|سمعت|ثنا|نا|عن)\s+"
    r"((?:أبي|أبو|ابن|عبد|أم)?\s*[\u0621-\u064A]{3,14}"
    r"(?:\s+(?:بن|ابن)\s+(?:أبي\s+|عبد\s+)?[\u0621-\u064A]{3,14}){0,2})"
)
_ISNAD_NOISE = frozenset({
    "رسول", "النبي", "الله", "عليه", "وسلم", "صلى", "قال", "كان", "رجل", "امرأة",
    "بعض", "غيره", "أبيه", "أمه", "جده", "عمه", "أخيه", "هذا", "ذلك", "النفس",
})


def _extract_narrators_and_madar(takhrij_hits: List[Dict[str, Any]], limit: int = 10) -> Tuple[List[str], List[Dict[str, Any]]]:
    """استخراج أسماء الرواة ومدار الإسناد من نصوص الأسانيد الفعلية المستخرجة من كتب السنة."""
    ctr: Counter = Counter()
    for h in takhrij_hits:
        txt = _strip_diac(h.get("isnad_excerpt") or "")
        for m in _ISNAD_CHAIN_RE.finditer(txt):
            cand = " ".join(m.group(1).split()).strip()
            toks = cand.split()
            if not toks or len(cand) < 4:
                continue
            if toks[0] in _ISNAD_NOISE or any(t in ("قال", "رسول", "النبي", "صلى", "وسلم") for t in toks):
                continue
            if cand.endswith((" بن", " ابن", " بن أبي", " بن عبد")):
                continue
            ctr[cand] += 1
    ranked = [nm for nm, _ in ctr.most_common(limit)]
    madar = [{"narrator": nm, "routes_count": cnt} for nm, cnt in ctr.most_common(6) if cnt >= 2]
    return ranked, madar


def hadith_isnad_dossier(
    hadith_text: str = "",
    narrators: Optional[List[str]] = None,
    max_books: int = 12,
    max_narrators: int = 8,
    include_full_bios: bool = False,
) -> Dict[str, Any]:
    """الأداة المخصصة لسمة «مشجّر الأسانيد ومدار الحديث (SeeCode)»:
    تجمع في ضربة واحدة:
    1) مواضع رواية الحديث المطلوب عبر كتب السنة (الكتاب، الطبعة، رقم الحديث، الجزء، الصفحة، السند والمتن)
    2) مدار الإسناد المرشّح
    3) بطاقة rawi_profile موثّقة لكل راوٍ (الطبقة، الوفاة، الخلاصة، التدليس، من أخرج له، أقوال النقاد، مصادر الترجمة)."""
    t0 = time.monotonic()
    h_text = _clean_primary_hadith_query(hadith_text)
    n_list = [str(x).strip() for x in (narrators or []) if str(x).strip()]
    if not h_text and not n_list:
        return {"status": "error", "message": "يلزم تمرير hadith_text أو narrators (أو كليهما)."}

    takhrij_locations: List[Dict[str, Any]] = []
    madar_candidates: List[Dict[str, Any]] = []
    if h_text:
        takhrij_locations = takhrij_all_routes(h_text, max_books=max_books)
        auto_narrs, madar_candidates = _extract_narrators_and_madar(takhrij_locations, limit=max_narrators)
        for nm in auto_narrs:
            if nm not in n_list:
                n_list.append(nm)

    n_cap = max(1, min(int(max_narrators or 8), 12))
    n_list = n_list[:n_cap]

    narrator_profiles: List[Dict[str, Any]] = []
    if n_list:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(n_list))) as ex:
            futs = [ex.submit(rawi_profile, nm, include_full_bios, 6) for nm in n_list]
            for fut in futs:
                try:
                    prof = fut.result()
                    if prof and prof.get("status") == "ok":
                        narrator_profiles.append(prof)
                except Exception:
                    continue

    return {
        "status": "ok",
        "tool": "hadith_isnad_dossier",
        "hadith_text": h_text,
        "takhrij_count": len(takhrij_locations),
        "takhrij_locations": takhrij_locations,
        "madar_candidates": madar_candidates,
        "narrators_count": len(narrator_profiles),
        "narrator_profiles": narrator_profiles,
        "elapsed_sec": round(time.monotonic() - t0, 3),
    }


def format_isnad_dossier_for_llm(dossier: Dict[str, Any]) -> str:
    """تنسيق ملف التخريج وتراجم الرواة كنص مرجعي محرّر يُحقن قبل توليد JSON مشجّر SeeCode
    لضمان دقة مطلقة في أرقام الأحاديث والأجزاء والصفحات وطبقات الرواة وخلاصاتهم."""
    if not dossier or dossier.get("status") != "ok":
        return ""
    lines: List[str] = [
        "\n--- [ملف التوثيق الحي من مكتبة الشاملة — أداة ملف الراوي ومواضع الرواية (التزم بهذه البيانات الموثّقة حرفيًا ولا تخترع أرقامًا)] ---"
    ]
    locs = dossier.get("takhrij_locations") or []
    h_req = dossier.get("hadith_text") or ""
    in_sahihayn = any((loc.get("famous") or "") in ("البخاري", "مسلم") or (loc.get("tier") or "") == "الصحيحان" for loc in locs)
    if h_req:
        lines.append(f"### 0) اللفظ المطلوب تشجيره بدقة: «{h_req}»")
        if not in_sahihayn:
            lines.append(
                "⚠️ **تنبيه منهجي إلزامي (فصل اللفظ عن الشاهد المعنوي):** لم يثبت هذا اللفظ بعينه في «صحيح البخاري» ولا «صحيح مسلم»! "
                "لذلك **يُمنع منعًا باتًا** رسم «صحيح البخاري» أو «صحيح مسلم» كطريقٍ أو مخرّجٍ داخل شجرة هذا اللفظ أو داخل `takhrij_locations` حتى لا يُوهم الباحث أنه في الصحيحين بهذا اللفظ! "
                "بل اقتصِر في الشجرة و`hadith_text` و`exact_hadith_query` على هذا اللفظ وحده ومصادره الفعلية أدناه، "
                "وإن كان له أصل بالمعنى في الصحيحين بلفظ آخر (مثل «إنما الطاعة في المعروف»)، فأشِر إلى ذلك إشارةً وجيزة في `verdict_ar` وضعه داخل حقل `related_wordings` المنفصل ليظهر كزر مستقل أسفل المشجّر!"
            )
    if locs:
        lines.append(f"### 1) مواضع رواية هذا اللفظ بعينه الموثّقة في كتب السنة ({len(locs)} مخرّجًا):")
        for idx, loc in enumerate(locs[:12], 1):
            hnum = loc.get("hadith_number")
            num_s = f"رقم الحديث: {hnum}" if hnum is not None else "رقم الحديث: غير ظاهر"
            part_s = f"الجزء: {loc.get('part')}" if loc.get("part") else "جزء واحد"
            lines.append(
                f"{idx}. **{loc.get('famous') or loc.get('work')}** ({loc.get('title')}) — "
                f"{num_s} | {part_s} | الصفحة: {loc.get('page')} | الطبقة: {loc.get('tier')}"
            )
            if loc.get("isnad_excerpt"):
                lines.append(f"   السند والمتن: {loc['isnad_excerpt'][:460]}")

    madars = dossier.get("madar_candidates") or []
    if madars:
        m_txt = "، ".join(f"{m['narrator']} ({m['routes_count']} طرق)" for m in madars[:5])
        lines.append(f"\n### 2) مرشّحو مدار الإسناد في الطرق المستخرجة:\n- {m_txt}")

    profs = dossier.get("narrator_profiles") or []
    if profs:
        lines.append(f"\n### 3) بطاقات الرواة الموثّقة من أمهات كتب الرجال ({len(profs)} راويًا):")
        for p in profs:
            if not p.get("found"):
                continue
            c = p.get("card") or {}
            kuttub = "، ".join(c.get("kuttub_names") or []) or "—"
            lines.append(
                f"- **{p.get('clean_name')}** ({c.get('full_name') or p.get('clean_name')}): "
                f"الطبقة: {c.get('tabaqah') or '؟'} | الوفاة: {c.get('death_text') or '؟'} | "
                f"الخلاصة: {p.get('summary_line') or '؟'} | من أخرج له: {kuttub}"
            )
            if c.get("tadlis_info"):
                lines.append(f"  التدليس: {c['tadlis_info'][:200]}")
            qs = p.get("jarh_tadil_quotes") or []
            if qs:
                q_str = "؛ ".join(f"قال {q['critic']}: «{q['quote']}» ({q['source']})" for q in qs[:3])
                lines.append(f"  أقوال النقاد: {q_str}")
            srcs = p.get("bio_sources") or []
            if srcs:
                s_str = " · ".join(s["citation"] for s in srcs[:5])
                lines.append(f"  مصادر الترجمة: {s_str}")

    lines.append("--- [نهاية ملف التوثيق الحي — أدرج أرقام الأحاديث والأجزاء والصفحات وحقول tabaqah/tahrir/kuttub/jarh_quotes/bio_sources/takhrij_locations في JSON المشجّر] ---\n")
    return "\n".join(lines)
