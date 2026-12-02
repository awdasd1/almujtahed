# -*- coding: utf-8 -*-
"""محرك التخريج المتدرج للأحاديث والآثار.

سياسة الاكتفاء المعتمدة:
1) إن كان الحديث في البخاري ومسلم أو في أحدهما فهذا أهم تخريج ويُكتفى به.
2) وإلا من بقية الكتب الستة (أبو داود والترمذي والنسائي وابن ماجه).
3) فإن لم يكن في الستة: صحيح ابن خزيمة ثم صحيح ابن حبان ثم مستدرك الحاكم.
4) ثم السنن والمسانيد (أحمد والدارمي والدارقطني والبيهقي والبزار وأبي يعلى).
5) ثم المعاجم (معاجم الطبراني الثلاثة).
6) ثم المصنفات والآثار: الموطأ، ومصنف ابن أبي شيبة، ومصنف عبد الرزاق،
   وشرح معاني الآثار ومشكل الآثار للطحاوي.
7) ثم الأذكار والمختصات: عمل اليوم والليلة لابن السني والنسائي، والعظمة
   لأبي الشيخ — كتب سنة شهيرة قد ينفرد بها الحديث.
   الحديث قد لا يكون في الستة فلا يُترك سلّم ما بعدها.

وكتب الأطراف والمعاجم تُفتح أولًا دلالةً سريعة على الموضع لا عزوًا بدل الأصل:
تحفة الأشراف للمزي، وإتحاف المهرة، والمعجم المفهرس لألفاظ الحديث النبوي.

لا تبعية على الخادم: يُستورد جسر الشاملة كسولًا من مجلد هذا الملف، وتُحلّ
طبعات كل عمل بمحلّل هوية الكتب (book_identity) فيُبحث في طبعة رئيسة واحدة
لكل عمل. وأي فشل يرجع نتيجة فارغة ولا يرمي — خط الرجعة: غياب المحرك لا
يعطّل ما عداه.
"""

from __future__ import annotations

import os
import re
import sys
from typing import Any, Dict, List, Optional

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

_DIAC = re.compile(r"[\u064B-\u0652\u0670\u0640]")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_FOLD_MAP = str.maketrans({"إ": "ا", "أ": "ا", "آ": "ا", "ى": "ي",
                           "ة": "ه", "ؤ": "و", "ئ": "ي"})


def to_int(value: Any) -> Optional[int]:
    try:
        return int(str(value).translate(_DIGITS).strip())
    except Exception:
        return None


def fold(text: str) -> str:
    t = re.sub(r"<[^>]+>", " ", str(text or ""))
    t = _DIAC.sub("", t)
    t = re.sub(r"[^\w\s]", " ", t)
    return " ".join(t.translate(_FOLD_MAP).split())


def _ascii_digits(text: str) -> str:
    return str(text or "").translate(_DIGITS)


# أصحاب الأعمال بترتيب التخريج: (اسم العمل للبحث، الاسم المشهور للعزو)
# طبقة بعد طبقة: لا تُخلط الستة بصحاح ما بعدها، ولا السنن بالمعاجم.
TIERS: List[tuple] = [
    ("الصحيحان", [
        ("صحيح البخاري", "البخاري"),
        ("صحيح مسلم", "مسلم"),
    ]),
    ("الكتب الستة", [
        ("سنن أبي داود", "أبو داود"),
        ("سنن الترمذي", "الترمذي"),
        ("سنن النسائي", "النسائي"),
        ("سنن ابن ماجه", "ابن ماجه"),
    ]),
    ("صحاح ما بعد الستة", [
        ("صحيح ابن خزيمة", "ابن خزيمة"),
        ("صحيح ابن حبان", "ابن حبان"),
        ("المستدرك على الصحيحين", "الحاكم"),
    ]),
    ("السنن والمسانيد", [
        ("مسند أحمد", "أحمد"),
        ("مسند الدارمي", "الدارمي"),
        ("سنن الدارقطني", "الدارقطني"),
        ("السنن الكبرى للبيهقي", "البيهقي"),
        ("مسند البزار", "البزار"),
        ("مسند أبي يعلى", "أبو يعلى"),
    ]),
    ("المعاجم", [
        ("المعجم الكبير للطبراني", "الطبراني في الكبير"),
        ("المعجم الأوسط للطبراني", "الطبراني في الأوسط"),
        ("المعجم الصغير للطبراني", "الطبراني في الصغير"),
    ]),
    ("المصنفات والآثار", [
        ("موطأ مالك", "مالك"),
        ("مصنف ابن أبي شيبة", "ابن أبي شيبة"),
        ("مصنف عبد الرزاق", "عبد الرزاق"),
        ("شرح معاني الآثار", "الطحاوي"),
        ("شرح مشكل الآثار", "الطحاوي في المشكل"),
    ]),
    ("الأذكار والمختصات", [
        ("عمل اليوم والليلة لابن السني", "ابن السني"),
        ("عمل اليوم والليلة للنسائي", "النسائي في اليوم والليلة"),
        ("العظمة لأبي الشيخ", "أبو الشيخ"),
    ]),
]
LADDER_TIERS = tuple(name for name, _w in TIERS)

# أطراف ومعاجم للدلالة السريعة على الموضع (لا تخريجًا أصليًا).
GUIDE_BOOKS = [
    (4255, "تحفة الأشراف بمعرفة الأطراف"),
    (6238, "إتحاف المهرة بالفوائد المبتكرة من أطراف العشرة"),
    (3903, "المعجم المفهرس لألفاظ الحديث"),
]
# كتب أحكام لاحقة: تُستشار بعد الدلالة إن لزم، لا قبل الأصول.
GUIDE_GRADING = [
    (5765, "التلخيص الحبير"),
    (4276, "نصب الراية"),
    (5927, "إرواء الغليل"),
]


def _search():
    import shamela_search
    return shamela_search


def _mcp():
    import shamela_local_mcp
    return shamela_local_mcp


_DERIVATIVE_MARKERS = (
    "شرح ", "لشرح ", "بشرح ", "في شرح", "حاشية", "الحواشي", "الحواشى",
    "مختصر", "زوائد", "تخريج", "عمدة القاري", "فتح الباري", "إرشاد الساري",
    "الكوكب الدراري", "التوضيح", "عون المعبود", "بذل المجهود", "معالم السنن",
    "تحفة الأحوذي", "عارضة الأحوذي", "العرف الشذي", "البحر المحيط الثجاج",
    "الكوكب الوهاج", "فتح المنعم", "إكمال المعلم", "المفهم", "مستخرج",
    "صحيح سنن", "ضعيف سنن", "تهذيب سنن", "ذخيرة العقبى", "دراسة حول",
    "فضائل سنن", "خصائص مسند", "الفتح الرباني", "عقود الزبرجد", "زيادات",
    "الإكمال في ذكر", "القول المسدد", "المجرد في أسماء", "مشارق الأنوار",
    "المنهل العذب", "توفيق الرب",
)


def _is_derivative_for_work(work_name: str, cand_title: str) -> bool:
    """هل العنوان شرح/حاشية/مختصر/زوائد وليس أصل العمل المطلوب؟"""
    wn = fold(work_name)
    ct = fold(cand_title)
    if not ct or wn.startswith("شرح "):
        return False
    return any(fold(m) in ct for m in _DERIVATIVE_MARKERS)


def editions_for_work(work_name: str, db_path: str) -> List[Dict[str, Any]]:
    """كل طبعات العمل المحسومة (لا الطبعة الأولى وحدها): البحث في إحداها يكفي،
    مع منع خلط الشروح والحواشي والمختصرات بطبعات الأصل."""
    out: List[Dict[str, Any]] = []
    seen = set()

    def _add(bid: Any, title: str) -> None:
        try:
            n = int(bid)
        except Exception:
            return
        if n in seen:
            return
        seen.add(n)
        out.append({"book_id": n, "title": title or work_name})

    try:
        import book_identity
        r = book_identity.resolve_book(work_name, db_path, limit=8)
        title = str(r.get("title") or work_name)
        cand_titles: Dict[int, str] = {}
        for c in r.get("candidates") or []:
            ct = str(c.get("title") or "").strip()
            for cb in (c.get("book_ids") or [c.get("book_id")]):
                try:
                    cand_titles.setdefault(int(cb), ct)
                except Exception:
                    pass
        resolved_ids = [bid for bid in (r.get("book_ids") or []) if bid]
        if resolved_ids:
            # حُسمت طبعات العمل الأصلية: لا نضيف بقية candidates لأنها تشمل الشروح والمختصرات
            for bid in resolved_ids:
                try:
                    t = cand_titles.get(int(bid)) or title
                except Exception:
                    t = title
                if not _is_derivative_for_work(work_name, t):
                    _add(bid, t)
        else:
            for c in r.get("candidates") or []:
                ctitle = str(c.get("title") or title)
                if _is_derivative_for_work(work_name, ctitle):
                    continue
                for bid in (c.get("book_ids") or [c.get("book_id")]):
                    _add(bid, ctitle)
    except Exception:
        pass
    if not out:
        ed = _primary_edition(work_name, db_path)
        if ed:
            out.append(ed)
    # توحيد الطبعات على المرجع المركزي (CANONICAL_EDITION_IDS) ثم المصوّر الكامل PDF بترتيب مستقر (1.10.951)
    try:
        import shamela_pdf as _spdf
        _CANONICAL_EDITIONS = _spdf.CANONICAL_EDITION_IDS
        _pids = _spdf.pdf_book_ids()
    except Exception:
        _CANONICAL_EDITIONS = frozenset({1228, 1481})
        _pids = frozenset()
    if len(out) > 1:
        out.sort(key=lambda e: (
            0 if int(e.get("book_id") or 0) in _CANONICAL_EDITIONS else 1,
            0 if int(e.get("book_id") or 0) in _pids else 1,
        ))
    return out


def _primary_edition(work_name: str, db_path: str) -> Optional[Dict[str, Any]]:
    """الطبعة الرئيسة لعمل واحد بمحلّل الهوية (أول طبعة محسومة)."""
    try:
        import book_identity
        r = book_identity.resolve_book(work_name, db_path)
        if r.get("status") == "resolved" and r.get("book_ids"):
            bid = int(r["book_ids"][0])
            for c in r.get("candidates") or []:
                if int(c.get("book_id") or 0) == bid:
                    return {"book_id": bid, "title": c.get("title") or work_name}
            return {"book_id": bid, "title": work_name}
    except Exception:
        pass
    try:
        row = _mcp().resolve_book(work_name)
        if row and row.get("book_id"):
            return {"book_id": int(row["book_id"]),
                    "title": row.get("title") or work_name}
    except Exception:
        pass
    return None


_NUM_BEFORE = re.compile(r"(?:[\[\(]\s*(\d{1,5})\s*[\]\)]|(?<!\d)(\d{1,5})\s*[-–—]|[حح]\s*(\d{1,5}))")


_FN_MARKER = re.compile(r"(?:\(\s*¬\s*[\d٠-٩]+\s*\)|\[\s*¬\s*[\d٠-٩]+\s*\]|¬\s*[\d٠-٩]+)")


def _prep(body: str) -> str:
    """نص موحّد للفحص: لا وسوم ولا تشكيل ولا رموز حواشي (¬١)، أرقامه لاتينية، حروفه مطوية —
    وبهذه الصورة الواحدة تُبحث الأرقام والمتون فلا تنزاح المواضع."""
    t = re.sub(r"<[^>]+>", " ", str(body or ""))
    t = _FN_MARKER.sub(" ", t)
    t = _DIAC.sub("", t).translate(_DIGITS).translate(_FOLD_MAP)
    t = re.sub(r"[^\w\s\[\]\(\)-]", " ", t)
    return " ".join(t.split())


def hadith_number_at(body: str, quote: str) -> Optional[int]:
    """رقم الحديث الذي يسبق موضع النقل في متن الصفحة نفسها."""
    if not body:
        return None
    text = _prep(body)
    qf = fold(quote)
    pos = -1
    if len(qf) >= 8 and qf in text:
        pos = text.find(qf)
    if pos < 0:
        for a, b in ((0, 42), (len(qf) // 3, len(qf) // 3 + 42),
                     (max(0, len(qf) - 42), len(qf))):
            seg = qf[a:b].strip()
            if len(seg) >= 8 and seg in text:
                pos = text.find(seg)
                break
    if pos < 0:
        words = [w for w in qf.split() if len(w) >= 3]
        for w in sorted(words, key=len, reverse=True):
            idx = text.find(w)
            if idx >= 0:
                pos = idx
                break
    if pos < 0:
        return None
    found = None
    for m in _NUM_BEFORE.finditer(text[:pos]):
        found = next((g for g in m.groups() if g), None) or found
    if not found and pos < 140:
        m0 = _NUM_BEFORE.search(text[:200])
        if m0:
            found = next((g for g in m0.groups() if g), None)
    return to_int(found) if found else None


def page_has_number(body: str, number: int) -> bool:
    """الصفحة تحمل رقم الحديث: بهيئته «N -» أو «[N]» أو «ح N»."""
    if not body or not number:
        return False
    text = _ascii_digits(re.sub(r"<[^>]+>", " ", body))
    n = str(int(number))
    return bool(re.search(r"(?:\[\s*" + n + r"\s*\]|(?<!\d)" + n + r"\s*[-–—]|[حح]\s*" + n + r"(?!\d))", text))


_PAGE_MAPS: Dict[int, Dict[tuple, str]] = {}


def page_text(book_id: int, part: Any, page: Any) -> str:
    """متن الصفحة كاملًا: جلب الصفحة الواحدة من الخادم قد يرجع شطرها
    (صفحة الكتاب موزعة على سجلات)، فتُجمع سجلاتها من ملف الكتاب نفسه."""
    try:
        bid = int(book_id)
    except Exception:
        return ""
    if bid not in _PAGE_MAPS:
        mapping: Dict[tuple, str] = {}
        try:
            import json as _json
            row = _mcp().resolve_book(bid) or {}
            rel = str(row.get("rel_path") or "")
            bdir = _mcp()._dir_for_rel(rel) if rel else None
            pfile = (bdir / "pages.jsonl") if bdir is not None else None
            if pfile is not None and pfile.exists():
                with open(pfile, encoding="utf-8") as fh:
                    for line in fh:
                        try:
                            d = _json.loads(line)
                        except Exception:
                            continue
                        key = (str(d.get("part") or ""), str(d.get("page_num") or ""))
                        body = str(d.get("body") or "")
                        if body:
                            mapping[key] = (mapping.get(key, "") + "\n" + body)
        except Exception:
            mapping = {}
        _PAGE_MAPS[bid] = mapping
    text = _PAGE_MAPS[bid].get((str(part or ""), str(page or "")))
    if text:
        return text
    try:
        pg = _mcp().get_page(bid, int(page), part or None)
        if pg.get("status") == "ok":
            return str((pg.get("page") or {}).get("body") or "")
    except Exception:
        pass
    return ""


def _page_body(book_id: int, page: Any, part: Any) -> str:
    return page_text(book_id, part, page)


_STOP_HADITH = frozenset({"في", "من", "عن", "على", "الي", "إلى", "ان", "أن", "لا", "ما", "هو", "هي", "كان", "قال", "رسول", "الله", "صلي", "عليه", "وسلم", "ثم", "او", "أو", "اذا", "إذا"})


def _distinctive_words(quote: str) -> List[str]:
    qf = fold(quote)
    raw = [w for w in re.findall(r"[\u0600-\u06FF]{2,}", qf) if w not in _STOP_HADITH]
    if len(raw) < 2:
        raw = [w for w in re.findall(r"[\u0600-\u06FF]{2,}", qf)]
    return raw


def _contains(page_body: str, quote: str) -> bool:
    pf, qf = fold(page_body), fold(quote)
    if not pf or len(qf) < 8:
        return False
    if qf in pf:
        return True
    for a, b in ((0, 42), (len(qf) // 3, len(qf) // 3 + 42),
                 (max(0, len(qf) - 42), len(qf))):
        seg = qf[a:b].strip()
        if len(seg) >= 8 and seg in pf:
            return True
    words = [w for w in _distinctive_words(quote) if len(w) >= 3]
    if not words:
        words = _distinctive_words(quote)
    if not words:
        return False
    matched = sum(1 for w in words if w in pf)
    threshold = 1.0 if len(words) <= 2 else 0.7
    return (matched / len(words)) >= threshold


def page_contains_text(page_body: str, quote: str) -> bool:
    """الصفحة تحمل متن النقل (بتسامح الروايات المختلفة اللفظ والعبارات القصيرة)."""
    return _contains(page_body or "", quote)


def locate_in_book(book_id: int, quote: str, limit: int = 6) -> List[Dict[str, Any]]:
    """كل مواضع النقل المثبتة في كتاب واحد: جزء وصفحة ورقم حديث."""
    out: List[Dict[str, Any]] = []
    try:
        words = _distinctive_words(quote)
        if len(words) < 2:
            return out
        search = _search()
        hits = []
        r = search.search(" ".join(words[:7]), mode="phrase",
                          book_ids=[int(book_id)], limit=limit)
        hits.extend(r.get("results") or [])
        if not hits:
            distinct = sorted(set(words), key=len, reverse=True)[:6]
            if len(distinct) >= 2:
                r2 = search.search(" ".join(distinct), mode="words",
                                   book_ids=[int(book_id)], limit=limit)
                hits.extend(r2.get("results") or [])
        if not hits:
            distinct = sorted(set(words), key=len, reverse=True)[:5]
            if len(distinct) >= 2:
                r3 = search.search(" ".join(distinct), mode="root",
                                   book_ids=[int(book_id)], limit=limit)
                hits.extend(r3.get("results") or [])
        seen = set()
        for h in hits:
            key = (str(h.get("part") or ""), str(h.get("page_num") or ""))
            if key in seen:
                continue
            seen.add(key)
            body = _page_body(book_id, h.get("page_num"), h.get("part"))
            if body and _contains(body, quote):
                out.append({"book_id": int(book_id),
                            "part": str(h.get("part") or ""),
                            "page": to_int(h.get("page_num")) or h.get("page_num"),
                            "page_id": h.get("page_id"),
                            "number": hadith_number_at(body, quote),
                            "snippet": h.get("snippet") or body[:320]})
    except Exception:
        return out
    out.sort(key=lambda x: (str(x["part"]), int(x["page"]) if str(x["page"]).isdigit() else 0))
    return out


def _search_tier_batch(works: List[tuple], quote: str, db_path: str) -> List[Dict[str, Any]]:
    """بحث مجمّع فوري لطبقة كاملة (مثل الصحيحين معًا أو السنن الأربع معًا)
    في استعلام Lucene واحد بدل استعلام لكل طبعة على حدة، مع تفضيل
    الطبعة الأولى المحسومة لكل عمل لتطابق طبعة التوثيق والطباعة."""
    words = _distinctive_words(quote)
    if len(words) < 2:
        return []
    bid_to_work: Dict[int, tuple] = {}
    ed_rank: Dict[int, int] = {}
    primary_bids: List[int] = []
    all_bids: List[int] = []
    for work_name, famous in works:
        eds = editions_for_work(work_name, db_path)
        for idx_ed, ed in enumerate(eds):
            bid = int(ed["book_id"])
            if bid not in bid_to_work:
                bid_to_work[bid] = (work_name, famous, ed.get("title") or work_name)
                ed_rank[bid] = idx_ed
                all_bids.append(bid)
                if idx_ed == 0:
                    primary_bids.append(bid)
    if not all_bids:
        return []
    search = _search()
    hits = []
    probe_phrase = " ".join(words[:7])
    distinct = sorted(set(words), key=len, reverse=True)[:6]
    # البحث أولًا بالطبعة الموحّدة الأولى لكل عمل (مثل [1228, 1481] للصحيحين بدل 7 طبعات)
    # لتسريع Lucene وضمان توحيد الطبعة، مع خط رجعة للطبعات البديلة فقط عند فراغ الطبعة الأولى (1.10.953).
    bid_sets = [primary_bids] if primary_bids else []
    if len(all_bids) > len(primary_bids):
        bid_sets.append(all_bids)
    for target_bids in bid_sets:
        for q_try, q_mode in (
            (probe_phrase, "phrase"),
            (" ".join(distinct), "words"),
            (" ".join(distinct[:5]), "root"),
        ):
            r = search.search(q_try, mode=q_mode, book_ids=target_bids, limit=max(24, len(works) * 12))
            hits = r.get("results") or []
            if hits:
                break
        if hits:
            break
    if not hits:
        return []
    # تجميع النتائج حسب العمل مع تفضيل الطبعة الأولى المحسومة (ed_rank الأصغر)
    work_order = {w: idx for idx, (w, _) in enumerate(works)}
    # فرز النتائج المبدئي بحيث تأتي الطبعة الأعلى أولوية لكل عمل أولًا
    hits_sorted = sorted(hits, key=lambda h: ed_rank.get(int(h.get("book_id") or 0), 99))
    by_work: Dict[str, Dict[str, Any]] = {}
    for h in hits_sorted:
        bid = int(h.get("book_id") or 0)
        info = bid_to_work.get(bid)
        if not info:
            continue
        work_name, famous, title = info
        if work_name in by_work:
            by_work[work_name]["occurrences"] += 1
            continue
        body = _page_body(bid, h.get("page_num"), h.get("part"))
        if not body or not _contains(body, quote):
            continue
        by_work[work_name] = {
            "work": work_name, "famous": famous, "book_id": bid,
            "title": h.get("title") or title,
            "part": str(h.get("part") or ""),
            "page": to_int(h.get("page_num")) or h.get("page_num"),
            "page_id": h.get("page_id"),
            "number": hadith_number_at(body, quote),
            "snippet": h.get("snippet") or body[:320],
            "occurrences": 1,
        }
    ordered = sorted(by_work.values(), key=lambda x: work_order.get(x["work"], 99))
    return ordered


def _search_work(work_name: str, famous: str, quote: str,
                 db_path: str) -> Optional[Dict[str, Any]]:
    """أول طبعة يثبت فيها المتن على الصفحة؛ لا يُكتفى بطبعة رئيسة خالية."""
    for ed in editions_for_work(work_name, db_path):
        locs = locate_in_book(ed["book_id"], quote, limit=3)
        if not locs:
            continue
        first = locs[0]
        return {"work": work_name, "famous": famous, "book_id": ed["book_id"],
                "title": ed.get("title") or work_name, "part": first["part"],
                "page": first["page"], "page_id": first.get("page_id"),
                "number": first["number"], "snippet": first.get("snippet") or "",
                "occurrences": len(locs)}
    return None


def _guide_editions(db_path: str) -> List[Dict[str, Any]]:
    """طبعات الأطراف والمعاجم: الرقم المعروف ثم ما يحسمه محلّل الهوية."""
    out: List[Dict[str, Any]] = []
    seen = set()
    for bid, title in GUIDE_BOOKS:
        if bid and bid not in seen:
            out.append({"book_id": int(bid), "title": title})
            seen.add(int(bid))
        for ed in editions_for_work(title, db_path):
            try:
                n = int(ed.get("book_id") or 0)
            except Exception:
                n = 0
            if n and n not in seen:
                out.append({"book_id": n, "title": ed.get("title") or title})
                seen.add(n)
    return out


def _hinted_works_from_guides(guides: List[Dict[str, Any]]) -> List[tuple]:
    """أسماء الأصول التي سمّتها الأطراف/المعاجم في مقتطفاتها."""
    blob = " ".join(str(g.get("snippet") or "") + " " + str(g.get("title") or "")
                    for g in (guides or []))
    if not blob:
        return []
    hinted: List[tuple] = []
    seen = set()
    for _tier, works in TIERS:
        for work_name, famous in works:
            if work_name in seen:
                continue
            if famous in blob or work_name in blob:
                hinted.append((work_name, famous))
                seen.add(work_name)
    return hinted


def takhrij(text: str, db_path: str, guides: bool = True) -> Dict[str, Any]:
    """تخريج متدرج بنص الحديث: سلّم الأصول طبقة طبقة بضربة مجمّعة (الصحيحان
    أولًا ثم بقية الكتب الستة ثم الصحاح والمسانيد)، ولا يُستعان بالأطراف إلا
    عند خلوّ الطبقات العليا لتسريع التخريج إلى أجزاء من الثانية."""
    result: Dict[str, Any] = {"in_sahih": [], "found": [], "tier": None,
                              "sufficient": False, "note": "", "guides": [],
                              "identity": {}}
    quote = " ".join(str(text or "").split())
    if len(fold(quote)) < 8 or len(_distinctive_words(quote)) < 2:
        result["note"] = "نص أقصر من أن يُبحث عنه"
        return result
    try:
        for tier_name, works in TIERS:
            tier_hits = _search_tier_batch(works, quote, db_path)
            if tier_hits:
                for hit in tier_hits:
                    hit["tier"] = tier_name
                result["found"] = tier_hits
                result["tier"] = tier_name
                top = tier_hits[0]
                result["identity"] = {
                    "work": top.get("work"), "famous": top.get("famous"),
                    "book_id": top.get("book_id"), "title": top.get("title"),
                    "part": top.get("part"), "page": top.get("page"),
                    "number": top.get("number"), "tier": tier_name,
                    "occurrences": top.get("occurrences"),
                }
                if tier_name == "الصحيحان":
                    result["in_sahih"] = tier_hits
                    result["sufficient"] = True
                    names = " و".join(h["famous"] for h in tier_hits)
                    result["note"] = f"في {names}: تخريج يُكتفى به"
                else:
                    result["note"] = f"أول وجود في طبقة: {tier_name}"
                break
        if not result["found"] and guides:
            result["guides"] = guide_hits(quote, db_path=db_path)
            for work_name, famous in _hinted_works_from_guides(result.get("guides") or []):
                hit = _search_work(work_name, famous, quote, db_path)
                if hit:
                    hit["tier"] = "دلالة الأطراف"
                    result["found"] = [hit]
                    result["tier"] = "دلالة الأطراف"
                    result["identity"] = {
                        "work": hit.get("work"), "famous": hit.get("famous"),
                        "book_id": hit.get("book_id"), "title": hit.get("title"),
                        "part": hit.get("part"), "page": hit.get("page"),
                        "number": hit.get("number"), "tier": "دلالة الأطراف",
                        "occurrences": hit.get("occurrences"),
                    }
                    result["note"] = f"دلّت الأطراف على «{famous}» وثُبت المتن على صفحته"
                    break
        if not result["found"]:
            result["note"] = "لم يوجد في طبقات التخريج المعتمدة كلها"
            if result.get("guides"):
                result["note"] += "؛ ووُجدت دلالة في الأطراف/المعاجم تُراجع للأصل"
    except Exception as exc:  # خط الرجعة: فشل المحرك لا يكسر ما عداه
        result["note"] = f"تعذر التخريج الآلي: {exc}"
    return result


def guide_hits(text: str, db_path: str = "", limit: int = 2) -> List[Dict[str, Any]]:
    """دلالة سريعة من الأطراف والمعاجم على موضع الحديث، لا عزوًا بدل الأصل."""
    out: List[Dict[str, Any]] = []
    try:
        search = _search()
        words = [w for w in re.findall(r"[\u0600-\u06FF]{3,}", fold(text))]
        if len(words) < 3:
            return out
        probe = " ".join(words[:7])
        editions = _guide_editions(db_path) if db_path else [
            {"book_id": bid, "title": title} for bid, title in GUIDE_BOOKS]
        for ed in editions:
            bid = ed.get("book_id")
            title = ed.get("title") or ""
            if not bid:
                continue
            try:
                r = search.search(probe, mode="phrase", book_ids=[int(bid)], limit=limit)
                if not (r.get("results") or []):
                    r = search.search(probe, mode="words", book_ids=[int(bid)], limit=limit)
                for h in (r.get("results") or [])[:limit]:
                    out.append({"book_id": int(bid), "title": title,
                                "part": str(h.get("part") or ""),
                                "page": h.get("page_num"),
                                "snippet": " ".join(str(h.get("snippet") or "").split())[:280],
                                "guide": True})
            except Exception:
                continue
    except Exception:
        pass
    return out
