"""النسخة المصوّرة من الشاملة: ربط صفحة النص بصفحة الـ PDF الممسوح.

الطريقة هي طريقة تطبيق الشاملة نفسه حرفيًا (فُكّكت من شيفرته وقورنت
ببياناته): كتالوجه master.db فيه لكل كتاب pdf_links، وكل قيد ملف فيها
يُقرأ هكذا — مفتاح الجزء ابتداءً هو أول رقم في اسم الملف (وصفر يعني
«@@»: غلاف/واجهة لا متن)، ثم قطع «|» اللاحقة تُلغي وتضيف: القطعة
الفارغة «@@»، و«#N» إصدار الملف، و«@N» فرق الترقيم (difference)،
و«fN» اسم مستعار لمجلد، وأي قطعة أخرى هي اسم الجزء بعينه. وعرض
الصفحة عندهم: رقم صفحة المصوّرة = الرقم المطبوع (page من جدول صفحات
الكتاب عندهم) + فرق ملف جزئها، وجزء الصفحة إن غاب من خريطتهم سقط
إلى مفتاح «0». لا تخمين عندنا بعد اليوم: ما لا تحسمه خريطتهم لا
يُخترع له مقابل (إلا ملفًا وحيدًا لا ثاني له فهو الكتاب كله بيقين).
التغطية جزئية (~خُمس المكتبة)، فغياب الملف جواب مشروع.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

try:
    import shamela_link
except Exception:
    shamela_link = None

_INTRO_TAGS = {"المقدمة", "المقدمه", "تقديم", "مقدمة", "التمهيد"}
_FILE_INDEX = {"root": None, "by_name": {}}
_PDF_BOOK_IDS_CACHE: dict = {"loaded": False, "ids": frozenset()}

# المرجع المركزي الموحّد للطبعات المعتمدة ذات النسخة المصوّرة الكاملة في الشاملة
# (pdf_ondisk = 1 و size > 0) لمنع تشتّت الطبعات داخل البحث الواحد (1.10.951):
CANONICAL_EDITION_IDS: frozenset = frozenset({
    1228,  # صحيح البخاري - ن عطاءات العلم (107MB)
    1481,  # صحيح مسلم - ت عبد الباقي (80MB)
    8151,  # سنن أبي داود - ت الأرنؤوط (74MB)
    1220,  # سنن الترمذي - ط الرسالة (148MB)
    1197,  # سنن النسائي - ط الرسالة (74MB)
    8128,  # سنن ابن ماجه - ت الأرنؤوط (49MB)
    6193,  # مسند أحمد - ط الرسالة (379MB)
    6494,  # موطأ مالك - رواية يحيى - ت الأعظمي (145MB)
    8445,  # السنن الكبرى - البيهقي - ت التركي (201MB)
    1482,  # الإحسان في تقريب صحيح ابن حبان (144MB)
    1268,  # المستدرك على الصحيحين - ط الرسالة (123MB)
    2437,  # المغني لابن قدامة - ت التركي (160MB)
    5772,  # الإنصاف في معرفة الراجح من الخلاف - ت الفقي (96MB)
    5792,  # كشاف القناع عن متن الإقناع - ت مصيلحي (80MB)
    222,   # التمهيد - ابن عبد البر - ت بشار (167MB)
    1113,  # نيل الأوطار شرح منتقى الأخبار - ت حلاق (125MB)
    188,   # زاد المعاد في هدي خير العباد - ط عطاءات العلم (64MB)
    5822,  # إرشاد الساري لشرح صحيح البخاري - ط عطاءات العلم
    267,   # مذكرة أصول الفقه على روضة الناظر - ط عطاءات العلم
    2970,  # شرح العقيدة الطحاوية - ط الرسالة [PDF]
    175,   # الصواعق المرسلة - ط عطاءات العلم [PDF]
    196,   # شفاء العليل - ط عطاءات العلم [PDF]
    5560,  # اجتماع الجيوش الإسلامية - ط عطاءات العلم [PDF]
    847,   # الإبانة عن أصول الديانة - ت العصيمي [PDF]
    28,    # قواعد ابن رجب - ط ركائز [PDF]
    8304,  # إيضاح المسالك للونشريسي - ت الغرياني [PDF]
    5423,  # إعلام الموقعين - ت مشهور [PDF]
    5606,  # أضواء البيان - ط عطاءات العلم [PDF]
    2994,  # تفسير ابن كثير - ت السلامة [PDF]
    686,   # المقدمة في الأصول لابن القصار - ت السليماني [PDF]
})

# الطبعات البديلة للأعمال نفسها (تُؤخَّر لصالح الطبعة الموحّدة ما لم تُطلب صراحةً):
SECONDARY_EDITION_IDS: frozenset = frozenset({
    1458, 1167, 706, 842,  # بدائل صحيح البخاري (منها السلطانية ondisk=3 والسهارنفوري)
    683,                   # صحيح مسلم - ط التركية (ondisk=2 جزئي)
    630, 1480,             # بدائل سنن أبي داود
    2859, 1279,            # بدائل سنن الترمذي
    797,                   # بديل سنن النسائي
    1095, 1092,            # بدائل سنن ابن ماجه
    8129,                  # بديل مسند أحمد
    1468, 2864, 5187,      # بدائل موطأ مالك
    3587,                  # بديل مذكرة أصول الفقه للشنقيطي (بلا مصور)
    2855,                  # بديل السنن الكبرى للبيهقي
    518,                   # بديل صحيح ابن حبان
    1097, 1631,            # بدائل المستدرك
    2992,                  # بديل المغني
    5570,                  # بديل الإنصاف (ت التركي — size=0 بلا ملفات PDF)
    598,                   # بديل كشاف القناع
    1477,                  # بديل التمهيد (بلا PDF)
    3297,                  # بديل نيل الأوطار (بلا PDF)
    5828,                  # بديل زاد المعاد (بلا PDF)
    5830, 5831,            # بدائل إرشاد الساري
})

# خريطة صريحة من كل طبعة بديلة إلى نظيرتها الموحّدة المصوّرة PDF كاملة (1.10.964)
_SECONDARY_TO_CANONICAL_MAP: dict = {
    1458: 1228, 1167: 1228, 706: 1228, 842: 1228,   # صحيح البخاري
    683: 1481,                                       # صحيح مسلم
    630: 8151, 1480: 8151,                           # سنن أبي داود
    2859: 1220, 1279: 1220,                          # سنن الترمذي
    797: 1197,                                       # سنن النسائي
    1095: 8128, 1092: 8128,                          # سنن ابن ماجه
    8129: 6193,                                      # مسند أحمد
    1468: 6494, 2864: 6494, 5187: 6494,              # موطأ مالك
    3587: 267,                                       # مذكرة أصول الفقه للشنقيطي
    2855: 8445,                                      # السنن الكبرى للبيهقي
    518: 1482,                                       # صحيح ابن حبان
    1097: 1268, 1631: 1268,                          # المستدرك
    2992: 2437,                                      # المغني
    5570: 5772,                                      # الإنصاف
    598: 5792,                                       # كشاف القناع
    1477: 222,                                       # التمهيد لابن عبد البر
    3297: 1113,                                      # نيل الأوطار
    5828: 188,                                       # زاد المعاد
    5830: 5822, 5831: 5822,                          # إرشاد الساري
    7526: 2970,                                      # شرح العقيدة الطحاوية
    2590: 175,                                       # الصواعق المرسلة
    4432: 196,                                       # شفاء العليل
    5829: 5560,                                      # اجتماع الجيوش
    2871: 847,                                       # الإبانة عن أصول الديانة
    5466: 28,                                        # قواعد ابن رجب
    8255: 8304,                                      # إيضاح المسالك
    4303: 5423,                                      # إعلام الموقعين
    6010: 5606,                                      # أضواء البيان
    6094: 2994,                                      # تفسير ابن كثير
    558: 686,                                        # المقدمة في الأصول لابن القصار
}
_PDF_EDITION_MAP_CACHE: dict = {"loaded": False, "map": {}}


def preferred_pdf_edition_map() -> dict:
    """خريطة حتمية (مخبّأة في الذاكرة) تربط كل book_id بلا PDF كامل بنظيرته
    الشقيقة ذات النسخة المصوّرة الكاملة (PDF) للعمل نفسه في الكتالوج (1.10.964)."""
    if _PDF_EDITION_MAP_CACHE["loaded"]:
        return _PDF_EDITION_MAP_CACHE["map"]
    pdfs = pdf_book_ids()
    ed_map: dict = {}
    for sec_id, can_id in _SECONDARY_TO_CANONICAL_MAP.items():
        if not pdfs or can_id in pdfs:
            ed_map[int(sec_id)] = int(can_id)
    try:
        cat = shamela_link._catalog_path()
        if cat.exists() and pdfs:
            ccon = sqlite3.connect(f"file:{cat}?mode=ro", uri=True)
            rows = ccon.execute(
                "SELECT book_id, title_ar, main_author_name_ar FROM books"
            ).fetchall()
            ccon.close()

            def _base_key(t: str, a: str) -> str:
                s = re.sub(
                    r"\s*[-–—]\s*(?:ط|ت|ن|دار|تحقيق|طبعة|مؤسسة|نسخة|الطبعة).*$",
                    "",
                    str(t or ""),
                ).strip()
                s = re.sub(r"[ً-ٰٟ]", "", s)
                s = re.sub(r"\s+", " ", s)
                auth = re.sub(r"[ً-ٰٟ]", "", str(a or "")).strip()[:16]
                return f"{s}|{auth}" if len(s) >= 6 else ""

            groups: dict = {}
            for bid, title, author in rows:
                try:
                    bi = int(bid)
                except Exception:
                    continue
                k = _base_key(title, author)
                if k:
                    groups.setdefault(k, []).append(bi)
            for _k, bids in groups.items():
                pdf_cands = [b for b in bids if b in pdfs]
                nopdf_cands = [b for b in bids if b not in pdfs]
                if not pdf_cands or not nopdf_cands:
                    continue
                # تفضيل الطبعة المعتمدة أولًا إن وُجدت بين المصوّرات
                best_pdf = next((b for b in pdf_cands if b in CANONICAL_EDITION_IDS), pdf_cands[0])
                for nb in nopdf_cands:
                    ed_map.setdefault(nb, best_pdf)
    except Exception:
        pass
    _PDF_EDITION_MAP_CACHE["map"] = ed_map
    _PDF_EDITION_MAP_CACHE["loaded"] = True
    return ed_map


def preferred_pdf_book_id(book_id: int) -> int | None:
    """إرجاع رقم الطبعة الشقيقة ذات المصوّر PDF الكامل إن كان الكتاب بلا PDF، وإلا None."""
    try:
        bid = int(book_id)
    except Exception:
        return None
    if bid in pdf_book_ids() and bid not in SECONDARY_EDITION_IDS:
        return None
    return preferred_pdf_edition_map().get(bid)


def pdf_book_ids() -> frozenset:
    """مجموعة book_id في كتالوجنا التي لها نسخة مصوّرة (PDF) **كاملة** على القرص في الشاملة
    (pdf_ondisk = 1 و size > 0 في pdf_links؛ تُستبعد المصورات الناقصة 2/3 أو الصفرية).
    تُقرأ مرة واحدة من master.db + shamela_index.db وتُخبأ في الذاكرة (1.10.951)."""
    if _PDF_BOOK_IDS_CACHE["loaded"]:
        return _PDF_BOOK_IDS_CACHE["ids"]
    ids = set()
    try:
        db_dir = shamela_link.data_database_dir()
        master = (db_dir / "master.db") if db_dir else None
        if master and master.exists():
            mcon = sqlite3.connect(f"file:{master}?mode=ro", uri=True)
            ondisk_sids = set()
            for r in mcon.execute(
                "SELECT book_id, pdf_links FROM book WHERE trim(CAST(pdf_ondisk AS TEXT)) = '1'"
            ).fetchall():
                if not r or r[0] is None:
                    continue
                pl = r[1]
                if not pl:
                    continue
                try:
                    pd = json.loads(pl) if isinstance(pl, str) else {}
                    if int((pd or {}).get("size") or 0) <= 0:
                        continue
                except Exception:
                    continue
                ondisk_sids.add(int(r[0]))
            mcon.close()
            if ondisk_sids:
                cat = shamela_link._catalog_path()
                if cat.exists():
                    ccon = sqlite3.connect(f"file:{cat}?mode=ro", uri=True)
                    for bid, sid in ccon.execute(
                        "SELECT book_id, shamela_id FROM books WHERE shamela_id IS NOT NULL"
                    ).fetchall():
                        try:
                            if int(sid) in ondisk_sids:
                                ids.add(int(bid))
                        except Exception:
                            pass
                    ccon.close()
                for our_s, their_s in (shamela_link.load_id_map() or {}).items():
                    try:
                        if int(their_s) in ondisk_sids:
                            ids.add(int(our_s))
                    except Exception:
                        pass
    except Exception:
        pass
    res = frozenset(ids)
    _PDF_BOOK_IDS_CACHE["ids"] = res
    _PDF_BOOK_IDS_CACHE["loaded"] = True
    return res


def _pdf_root():
    env_dir = os.environ.get("SHAMELA_PDF_DIR", "").strip()
    if env_dir:
        p = Path(env_dir).resolve()
        if p.is_dir():
            return p
    if shamela_link is None:
        return None
    root = shamela_link.find_shamela_root()
    if not root:
        return None
    pdf = root / "pdf"
    return pdf if pdf.is_dir() else None


def _file_index(root: Path) -> dict:
    """{اسم الملف: [مساراته]} — يُبنى مرة ويُعاد بناؤه إن تغيّر الجذر."""
    if _FILE_INDEX["root"] == str(root) and _FILE_INDEX["by_name"]:
        return _FILE_INDEX["by_name"]
    by_name = {}
    for path in root.rglob("*.pdf"):
        by_name.setdefault(path.name, []).append(path)
    _FILE_INDEX.update({"root": str(root), "by_name": by_name})
    return by_name


def _their_id(book_id, rel_path: str = ""):
    """رقم الكتاب عند الشاملة: من عمود shamela_id في كتالوجنا أو خريطة الهوية."""
    env_db = os.environ.get("SHAMELA_DB_PATH", "").strip()
    cat = Path(env_db).resolve() if env_db and Path(env_db).is_file() else (
        shamela_link._catalog_path() if shamela_link is not None else None
    )
    if cat and cat.exists():
        try:
            con = sqlite3.connect(f"file:{cat}?mode=ro", uri=True)
            row = None
            if book_id:
                row = con.execute("SELECT shamela_id FROM books WHERE book_id=?", (int(book_id),)).fetchone()
            if not row and rel_path:
                row = con.execute("SELECT shamela_id FROM books WHERE rel_path=?", (str(rel_path),)).fetchone()
            con.close()
            if row and row[0]:
                return int(row[0])
        except Exception:
            pass
    if book_id and shamela_link is not None:
        mapped = shamela_link.load_id_map().get(str(book_id))
        if mapped:
            return int(mapped)
    return None


def _master_row(their_id: int):
    env_master = os.environ.get("SHAMELA_MASTER_DB", "").strip()
    master = Path(env_master).resolve() if env_master and Path(env_master).is_file() else None
    if master is None and shamela_link is not None:
        db_dir = shamela_link.data_database_dir()
        if db_dir:
            cand = db_dir / "master.db"
            if cand.exists():
                master = cand
    if master is None or not master.exists():
        return None
    con = sqlite3.connect(f"file:{master}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    row = con.execute(
        "SELECT book_name, pdf_links, pdf_ondisk FROM book WHERE book_id=?", (their_id,)
    ).fetchone()
    con.close()
    return dict(row) if row else None


def _their_book_db(their_id: int):
    if shamela_link is None:
        return None
    db_dir = shamela_link.data_database_dir()
    if not db_dir:
        return None
    cand = db_dir / "book" / f"{their_id % 1000:03d}" / f"{their_id}.db"
    if cand.exists():
        return cand
    found = list((db_dir / "book").rglob(f"{their_id}.db"))
    return found[0] if found else None


def _their_parts(their_id: int) -> list:
    """أجزاء الكتاب عندهم بترتيب ظهورها في صفحاتهم."""
    cand = _their_book_db(their_id)
    if not cand:
        return []
    try:
        con = sqlite3.connect(f"file:{cand}?mode=ro", uri=True)
        rows = con.execute("SELECT part FROM page GROUP BY part ORDER BY MIN(id)").fetchall()
        con.close()
        return [str(r[0] or "") for r in rows]
    except Exception:
        return []


def _part_ranges(their_id: int, book_id: Any = None) -> list:
    """[(الجزء، عدد صفحاته، أول صفحة مطبوعة، آخرها)] بترتيب الكتاب.
    يقرأ من database/book عند توفره، وإلا يستنتج النطاقات مباشرة من ملف الكتاب المستخرج في shamela4_data (للخادم السحابي)."""
    cand = _their_book_db(their_id)
    if cand:
        try:
            con = sqlite3.connect(f"file:{cand}?mode=ro", uri=True)
            rows = con.execute(
                "SELECT part, COUNT(*), MIN(page), MAX(page) FROM page GROUP BY part ORDER BY MIN(id)"
            ).fetchall()
            con.close()
            if rows:
                return [(str(r[0] or ""), int(r[1]), int(r[2] or 0), int(r[3] or 0)) for r in rows]
        except Exception:
            pass
    if book_id:
        try:
            import shamela_local_mcp as _slm
            rb = _slm._readable_book(int(book_id))
            entries = (rb or {}).get("entries") or []
            if entries:
                order = []
                stats = {}
                for e in entries:
                    pt = str(e.get("part") or "")
                    try:
                        pn = int(e.get("page_num") or 0)
                    except Exception:
                        pn = 0
                    if pt not in stats:
                        order.append(pt)
                        stats[pt] = [0, pn if pn > 0 else 10**9, pn]
                    stats[pt][0] += 1
                    if pn > 0:
                        if pn < stats[pt][1]:
                            stats[pt][1] = pn
                        if pn > stats[pt][2]:
                            stats[pt][2] = pn
                return [
                    (pt, stats[pt][0], 0 if stats[pt][1] == 10**9 else stats[pt][1], stats[pt][2])
                    for pt in order
                ]
        except Exception:
            pass
    return []


def _printed_span(mn, mx, count=0) -> int:
    try:
        span = int(mx or 0) - int(mn or 0) + 1
    except (TypeError, ValueError):
        span = 0
    if span <= 0:
        span = int(count or 0)
    return max(1, span) if (span or count) else 0


def _is_intro(part: str) -> bool:
    return any(w in (part or "") for w in ("مقدمة", "مقدمه", "تقديم"))


def _val(text: str) -> int:
    """أول عدد في النص (دالة val عند الشاملة)، و0 عند غيابه."""
    try:
        return int(re.findall(r"\d+|$", str(text or ""))[0])
    except Exception:
        return 0


_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _norm_part_key(part) -> str:
    key = str(part or "").strip().translate(_AR_DIGITS)
    return "" if key in ("None", "null") else key


def _parse_entries(pdf_links: str) -> list:
    """قيود ملفات المصوّرة كما يقرؤها تطبيق الشاملة (CoreDb.getMeta):
    {name, part, difference, version} — مفتاح الجزء من أول رقم في اسم
    الملف (0 يصير «@@»)، وقطع «|» من بعده: فارغة «@@»، و«#N» إصدار،
    و«@N» فرق ترقيم، و«fN» مجلد مستعار يُهمل هنا، وغيرها اسم الجزء."""
    try:
        data = json.loads(pdf_links or "{}")
    except Exception:
        return []
    entries = []
    for raw in data.get("files") or []:
        if isinstance(raw, dict):
            raw = str(raw.get("file") or raw.get("name") or "")
        raw = str(raw or "")
        if not raw:
            continue
        base = raw[raw.rfind("/") + 1:] if "/" in raw else raw
        part = str(_val(base))
        if part == "0":
            part = "@@"
        difference, version = 0, 1
        pieces = base.split("|")
        if len(pieces) > 1:
            base = pieces[0]
            for piece in pieces[1:]:
                if not piece:
                    part = "@@"
                    continue
                head, rest = piece[0], piece[1:]
                if head == "#":
                    try:
                        version = int(rest)
                    except ValueError:
                        pass
                elif head == "@":
                    try:
                        difference = int(rest)
                    except ValueError:
                        pass
                elif head == "f":
                    continue
                else:
                    part = piece.strip()
        name = Path(base.strip()).name
        if name:
            entries.append({"name": name, "part": part,
                            "difference": difference, "version": version})
    return entries


def _pdf_map(entries: list) -> dict:
    """{مفتاح الجزء: قيد ملفه} — القيد الأخير يغلب كما في قاموسهم."""
    out = {}
    for entry in entries:
        out[str(entry.get("part") or "")] = entry
    return out


def _select_entry(pdf_map: dict, want_part, parts: list):
    """قيد ملف جزء بعينه باختيار الشاملة (DisplayBook.currentPdf):
    جزء الصفحة نفسه (أو «0» لكتاب بلا أجزاء)، والساقط منه يرجع إلى
    «0». من بعدها لا اجتهاد إلا في يقينين: مقدمة بمفتاح مقدمة وحيد،
    أو كتاب لا ملف له إلا واحد فهو لكل أجزائه."""
    if not pdf_map:
        return None, ""
    has_parts = bool([p for p in (parts or []) if str(p or "").strip()])
    key = _norm_part_key(want_part) if has_parts else "0"
    if has_parts and not key:
        key = _norm_part_key(parts[0])
    entry = pdf_map.get(key)
    if entry is None and key.isdigit():
        entry = pdf_map.get(str(int(key)))
        if entry is not None:
            key = str(int(key))
    if entry is None:
        entry = pdf_map.get("0")
        if entry is not None:
            key = "0"
    if entry is None and _is_intro(key):
        intros = [k for k in pdf_map if _is_intro(k)]
        if len(intros) == 1:
            key = intros[0]
            entry = pdf_map[key]
    if entry is None:
        distinct = {e.get("name") for e in pdf_map.values()}
        if len(distinct) == 1:
            entry = next(iter(pdf_map.values()))
            key = next(k for k, e in pdf_map.items() if e is entry)
    return entry, key


def _pdf_pages(path: Path) -> int:
    try:
        import fitz
        doc = fitz.open(str(path))
        count = doc.page_count
        doc.close()
        return count
    except Exception:
        pass
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(path)).pages)
    except Exception:
        return 0


def resolve_pdf(book_id=None, rel_path: str = "", part=None, page_num=None) -> dict:
    """حلّ صفحة النص إلى ملف مصوّرة ورقم صفحة فيها. available=False سبب مشروع."""
    out = {"available": False}
    their_id = _their_id(book_id, rel_path)
    if not their_id:
        out["reason"] = "لا مقابل لهذا الكتاب عند الشاملة"
        return out
    out["their_id"] = their_id
    row = _master_row(their_id)
    if not row or not row.get("pdf_links"):
        out["reason"] = "لا توجد نسخة مصوّرة لهذا الكتاب في الشاملة يمكنك إضافتها عن طريق الشاملة إن كانت متوفرة هنا أو رفع نسخة من جهاز أو سحبها من الشبكة"
        return out
    entries = _parse_entries(row["pdf_links"])
    if not entries:
        out["reason"] = "لا توجد نسخة مصوّرة لهذا الكتاب في الشاملة يمكنك إضافتها عن طريق الشاملة إن كانت متوفرة هنا أو رفع نسخة من جهاز أو سحبها من الشبكة"
        return out
    root = _pdf_root()
    if not root:
        out["reason"] = "مجلد مصوّرات الشاملة غير موجود على هذا الجهاز"
        return out
    index = _file_index(root)
    ranges = _part_ranges(their_id, book_id=book_id)
    parts = [r[0] for r in ranges]
    pdf_map = _pdf_map(entries)
    entry, map_key = _select_entry(pdf_map, part, parts)
    if entry is None:
        out["reason"] = "لا ملف مصوّرة لهذا الجزء"
        return out
    file_name = entry["name"]
    candidates = index.get(file_name) or []
    if not candidates:
        out["reason"] = "النسخة المصوّرة غير منزّلة على هذا الجهاز"
        return out
    book_name = str(row.get("book_name") or "")
    path = next((p for p in candidates if p.parent.name == book_name), candidates[0])
    total = _pdf_pages(path)
    try:
        printed = int(page_num or 0)
    except (TypeError, ValueError):
        printed = 0
    if printed <= 0:
        printed = 1
    # صيغة الشاملة نفسها: صفحة المصوّرة = المطبوعة + فرق ترقيم ملف الجزء
    page = printed + int(entry.get("difference") or 0)
    clamped = False
    if page < 1:
        page, clamped = 1, True
    if total and page > total:
        page, clamped = total, True
    volumes = []
    for name, count, mn, _mx in ranges:
        e2, _k2 = _select_entry(pdf_map, name, parts)
        if not e2 or e2.get("name") != file_name:
            continue
        volumes.append({
            "name": name,
            "pages": _printed_span(mn, _mx, count),
            "pdf_start": max(1, int(mn or 1) + int(e2.get("difference") or 0)),
        })
    out.update({
        "available": True,
        "file_name": file_name,
        "pdf_path": str(path),
        "pdf_page": page,
        "pdf_pages": total,
        "book_name": book_name,
        "clamped": clamped,
        "difference": int(entry.get("difference") or 0),
        "part_key": map_key,
        "volumes": volumes,
    })
    return out


_MISSING_PDF = "لا توجد نسخة مصوّرة لهذا الكتاب في الشاملة يمكنك إضافتها عن طريق الشاملة إن كانت متوفرة هنا أو رفع نسخة من جهاز أو سحبها من الشبكة"


def list_volumes(book_id=None, rel_path: str = "") -> dict:
    """أجزاء الكتاب في المصوّرة، وهل ملف كل جزء منزّل على الجهاز."""
    out = {"available": False, "volumes": []}
    their_id = _their_id(book_id, rel_path)
    if not their_id:
        out["reason"] = "لا مقابل لهذا الكتاب عند الشاملة"
        return out
    row = _master_row(their_id)
    if not row or not row.get("pdf_links"):
        out["reason"] = _MISSING_PDF
        return out
    entries = _parse_entries(row["pdf_links"])
    if not entries:
        out["reason"] = _MISSING_PDF
        return out
    root = _pdf_root()
    index = _file_index(root) if root else {}
    ranges = _part_ranges(their_id, book_id=book_id)
    parts = [r[0] for r in ranges]
    pdf_map = _pdf_map(entries)
    volumes = []
    if ranges:
        for name, count, _mn, _mx in ranges:
            entry, _k = _select_entry(pdf_map, name, parts)
            fn = entry.get("name") if entry else None
            cands = index.get(fn) if fn else None
            volumes.append({
                "name": str(name or "").strip() or "1",
                "pages": _printed_span(_mn, _mx, count),
                "file_name": fn,
                "available": bool(cands),
            })
    else:
        for i, entry in enumerate(entries):
            fn = entry["name"]
            volumes.append({
                "name": str(entry.get("part") or "").strip() or str(i + 1),
                "pages": 0,
                "file_name": fn,
                "available": bool(index.get(fn)),
            })
    out["volumes"] = volumes
    out["book_name"] = str(row.get("book_name") or "")
    out["available"] = any(v["available"] for v in volumes)
    if not root:
        out["reason"] = "مجلد مصوّرات الشاملة غير موجود على هذا الجهاز"
    elif not out["available"]:
        out["reason"] = "النسخة المصوّرة غير منزّلة على هذا الجهاز"
    return out


def group_visual_lines(lines):
    """تجميع ملاحظات التعرف البصري في أسطر بصرية حقيقية: محرك Vision
    يرجع العربية أحيانًا كلمةً كلمة (ملاحظة لكل كلمة) فتخرج الكلمات
    عمودية سطرًا لكل كلمة إن جُمعت كما هي. الكلمات المتقاربة رأسيًا
    (ضمن ارتفاع سطر) سطرٌ واحد يُرتب يمينًا إلى يسار كما يُقرأ."""
    rows = []
    for line in sorted(lines or [], key=lambda z: (float(z.get("y") or 0), -float(z.get("x") or 0))):
        text = str(line.get("text") or "").strip()
        if not text:
            continue
        y = float(line.get("y") or 0)
        tol = max(0.008, 0.6 * float(line.get("h") or 0.02))
        if rows and abs(y - rows[-1]["y"]) <= tol:
            rows[-1]["items"].append({"text": text, "x": float(line.get("x") or 0)})
        else:
            rows.append({"y": y, "items": [{"text": text, "x": float(line.get("x") or 0)}]})
    out = []
    for row in rows:
        items = sorted(row["items"], key=lambda z: -z["x"])
        out.append({"text": " ".join(item["text"] for item in items), "y": row["y"]})
    return out


def _ocr_helper():
    env = os.getenv("ALMOGHNI_OCR_HELPER", "").strip()
    cands = [
        Path(env) if env else None,
        _HERE / "tools" / "ocr_locate",
        _HERE / "ocr_locate",
    ]
    for cand in cands:
        if cand and cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    return shutil.which("ocr_locate") or ""


def ocr_region_text(book_id=None, rel_path: str = "", part=None, page_num=None,
                    pdf_page=None, rect: dict = None) -> dict:
    """نص أي جزء مقصوص من صفحة المصوّرة بالتعرف البصري، لنقله إلى المحادثة."""
    out = {"text": ""}
    helper = _ocr_helper()
    if not helper:
        out["reason"] = "أداة التعرف البصري غير متوفرة على هذا الجهاز"
        return out
    rect = rect or {}
    try:
        rx, ry = float(rect.get("x") or 0), float(rect.get("y") or 0)
        rw, rh = float(rect.get("w") or 0), float(rect.get("h") or 0)
    except (TypeError, ValueError):
        out["reason"] = "قصاصة غير صالحة"
        return out
    if rw < 0.01 or rh < 0.005:
        out["reason"] = "حدّد قصاصة أولاً"
        return out
    info = resolve_pdf(book_id, rel_path, part, page_num)
    if not info.get("available"):
        out["reason"] = info.get("reason") or "لا نسخة مصوّرة"
        return out
    page = int(pdf_page or info["pdf_page"])
    try:
        import fitz
        doc = fitz.open(info["pdf_path"])
        pg = doc[max(0, min(doc.page_count - 1, page - 1))]
        clip = fitz.Rect(rx * pg.rect.width, ry * pg.rect.height,
                         (rx + rw) * pg.rect.width, (ry + rh) * pg.rect.height)
        pix = pg.get_pixmap(dpi=200, clip=clip)
        doc.close()
    except Exception as exc:
        out["reason"] = f"تعذر تصيير القصاصة: {exc}"
        return out
    fd, name = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    try:
        Path(name).write_bytes(pix.tobytes("png"))
        proc = subprocess.run(
            [helper, name, "نص"], capture_output=True, text=True, timeout=240)
        data = json.loads(proc.stdout or "{}")
    except Exception as exc:
        out["reason"] = f"تعذر التعرف البصري: {exc}"
        return out
    finally:
        try:
            os.remove(name)
        except OSError:
            pass
    lines = group_visual_lines(data.get("lines") or [])
    text = "\n".join(l["text"] for l in lines)
    if not text:
        out["reason"] = "لم يُقرأ نص في هذه القصاصة"
        return out
    out["text"] = text
    out["pdf_page"] = page
    return out


def render_pdf_page(book_id=None, rel_path: str = "", part=None, page_num=None, pdf_page=None) -> bytes:
    """تصيير صفحة المصوّرة المطلوبة صورة PNG."""
    info = resolve_pdf(book_id, rel_path, part, page_num)
    if not info.get("available"):
        raise RuntimeError(info.get("reason") or "لا نسخة مصوّرة")
    try:
        import fitz
    except ImportError:
        raise RuntimeError("محرك تصيير المصوّرات (PyMuPDF) غير مثبّت")
    doc = fitz.open(info["pdf_path"])
    try:
        page = int(pdf_page or info["pdf_page"])
        page = max(1, min(doc.page_count, page))
        pix = doc[page - 1].get_pixmap(dpi=130)
        return pix.tobytes("png")
    finally:
        doc.close()
