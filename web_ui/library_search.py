#!/usr/bin/env python3
"""بحث المكتبة المفهرسة (FTS5) — أدوات MCP من الجيل الثاني.

الفلسفة (على منهج «الفهارس قبل المتون»):
- الفهرس يرشّح المواضع في أجزاء الثانية عبر ٨٥٨٩ كتابًا، والقراءة والمطابقة
  تبقيان من ملفات الكتب عبر shamela_local_mcp.
- سقف الوفاة معامل مرن يختاره الباحث (death_max) وليس ثابتًا: ٥٠٠ أو ١٠٠٠
  أو ١٣٠٠ أو بلا سقف. كتب الأحياء/المجهولين (99999) تُستبعد عند وضع سقف
  ما لم يُطلب شمولها صراحة (include_alive).
"""
import glob
import json
import os
import re
import sqlite3
import threading
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
META_DB = os.environ.get("ALMOGHNI_META_DB", os.path.join(_ROOT, "shamela_index.db"))


def _default_fts_dir() -> str:
    env = os.environ.get("ALMOGHNI_FTS_DIR")
    if env:
        return env
    # المصدر الحاكم (ملف library_source.txt): shamela → فهرس المستوردة إن وُجد
    try:
        with open(os.path.join(_ROOT, "library_source.txt"), encoding="utf-8") as fh:
            if fh.read().strip().lower() == "shamela":
                cand = os.path.join(_ROOT, "library_fts_shamela")
                if glob.glob(os.path.join(cand, "shard*.db")):
                    return cand
    except OSError:
        pass
    for cand in (os.path.join(_ROOT, "library_fts"), os.path.join(_ROOT, "exp_fts", "full")):
        if glob.glob(os.path.join(cand, "shard*.db")):
            return cand
    return os.path.join(_ROOT, "library_fts")


FTS_DIR = _default_fts_dir()


def _shamela_lucene_ready() -> bool:
    """هل مصدر المكتبة shamela وفهرس Lucene متاح للبحث المباشر؟"""
    try:
        from shamela_local_mcp import _library_source
        if _library_source() != "shamela":
            return False
        import shamela_search
        return bool(shamela_search.is_available())
    except Exception:
        return False


def index_status() -> dict:
    """حالة الفهرس: جاهز (FTS5 أو جسر Lucene الشاملة) / يُبنى الآن / غير مبني."""
    shards = glob.glob(os.path.join(FTS_DIR, "shard*.db"))
    building = os.path.exists(os.path.join(FTS_DIR, ".building"))
    if shards:
        backend = "fts5"
        available = True
    elif _shamela_lucene_ready():
        backend = "shamela_lucene"
        available = True
    else:
        backend = "none"
        available = False
    status = {"available": available, "backend": backend,
              "building": building, "shards": len(shards), "dir": FTS_DIR}
    if building:
        books_done = books_total = pages = 0
        started = None
        for path in glob.glob(os.path.join(FTS_DIR, "shard*.db.progress.json")):
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, ValueError):
                continue
            books_done += int(data.get("books_done") or 0)
            books_total += int(data.get("books_total") or 0)
            pages += int(data.get("pages") or 0)
            ts = data.get("started_at")
            if ts and (started is None or ts < started):
                started = ts
        if books_total:
            progress = {"books_done": books_done, "books_total": books_total, "pages": pages,
                        "percent": round(100 * books_done / books_total, 1)}
            if started and books_done:
                elapsed = max(1.0, time.time() - started)
                progress["eta_sec"] = round(elapsed * (books_total - books_done) / books_done)
            status["progress"] = progress
    return status


_BUILD_STARTED = False


_AYAH_BUILD_STARTED = False


def _ensure_ayah_async() -> None:
    """فهرس الآيات يُبنى في الخلفية عند غيابه (يعتمد على فهرس المكتبة)."""
    global _AYAH_BUILD_STARTED
    if _AYAH_BUILD_STARTED or os.path.exists(os.path.join(FTS_DIR, "ayah_index.db")):
        return
    if not os.path.exists(os.path.join(_HERE, "quran_uthmani.json")):
        return
    _AYAH_BUILD_STARTED = True

    def _run():
        try:
            import build_ayah_index
            build_ayah_index.build(FTS_DIR)
        except Exception as exc:
            print(f"⚠ [AyahIndex] تعذر بناء فهرس الآيات: {exc}")

    import threading as _th
    _th.Thread(target=_run, daemon=True, name="ayah-index-builder").start()
    print("📖 [AyahIndex] بدأ بناء فهرس مواضع الآيات في الخلفية.")


_GRADINGS_BUILD_STARTED = False


def _ensure_gradings_async() -> None:
    """فهرس أحكام الحديث يُبنى في الخلفية عند غيابه."""
    global _GRADINGS_BUILD_STARTED
    if _GRADINGS_BUILD_STARTED or os.path.exists(os.path.join(FTS_DIR, "hadith_gradings.db")):
        return
    _GRADINGS_BUILD_STARTED = True

    def _run():
        try:
            import build_hadith_gradings
            build_hadith_gradings.build(FTS_DIR)
        except Exception as exc:
            print(f"⚠ [GradingsIndex] تعذر بناء فهرس أحكام الحديث: {exc}")

    import threading as _th
    _th.Thread(target=_run, daemon=True, name="gradings-index-builder").start()
    print("📖 [GradingsIndex] بدأ بناء فهرس أحكام الحديث في الخلفية.")


def warm_index_async() -> None:
    """إحماء الفهرس في خيط خلفي: فتح الشظايا وتشغيل استعلامات أولى عند الإقلاع،
    حتى لا يدفع أول وكيل/مستخدم كلفة البدء البارد (خدمة دافئة دائمًا)."""
    def _run():
        try:
            secs = get_index().warm_up()
            print(f"🔥 [FTS] إحماء فهرس المكتبة اكتمل في {secs}s", flush=True)
        except Exception as exc:
            print(f"⚠ [FTS] تعذر إحماء الفهرس: {exc}", flush=True)

    import threading as _th
    _th.Thread(target=_run, daemon=True, name="fts-warmup").start()


def ensure_index_async() -> None:
    """عند غياب الفهرس يُبنى مرة واحدة في خيط خلفي (لا يعطّل إقلاع التطبيق).
    مصدر الشاملة الكسول لا يحتاج فهرسنا أصلًا: البحث في فهرسها مباشرة."""
    global _BUILD_STARTED
    try:
        from shamela_local_mcp import _library_source
        if _library_source() == "shamela":
            print("📚 [FTS] المصدر: الشاملة المحلية — لا بناء لفهرس محلي.", flush=True)
            return
        # دفاع سباق: خادم بدأ قبل ضبط علم المصدر — إن وُجدت شاملة منزّلة
        # فلا بناء، وابحث في فهرسها (الجسر يقرأ العلم عند كل طلب).
        import shamela_link
        cen = shamela_link.census()
        if cen.get("found") and (cen.get("downloaded") or 0) > 0:
            shamela_link.set_library_source("shamela")
            print("📚 [FTS] وُجدت شاملة محلية منزّلة — ضُبط المصدر عليها، لا بناء.", flush=True)
            return
    except Exception:
        pass
    st = index_status()
    if st["available"]:
        _ensure_ayah_async()
        _ensure_gradings_async()
    if st["available"] or st["building"] or _BUILD_STARTED:
        return
    _BUILD_STARTED = True

    def _run():
        try:
            import build_library_index
            build_library_index.build(out_dir=FTS_DIR)
        except Exception as exc:
            print(f"⚠ [FTS] تعذر بناء فهرس المكتبة: {exc}")

    import threading as _th
    _th.Thread(target=_run, daemon=True, name="fts-index-builder").start()
    print("📚 [FTS] فهرس المكتبة غير موجود — بدأ بناؤه في الخلفية (مرة واحدة).")

try:
    from shamela_local_mcp import clean_arabic_text as _normalize
except Exception:  # تشغيل مستقل
    _FALLBACK_TABLE = {}
    for _cp in range(0x064B, 0x0660):
        _FALLBACK_TABLE[_cp] = None
    _FALLBACK_TABLE[0x0670] = None
    _FALLBACK_TABLE[0x0640] = None
    for _ch in "إأآ":
        _FALLBACK_TABLE[ord(_ch)] = "ا"
    _FALLBACK_TABLE[ord("ى")] = "ي"
    _FALLBACK_TABLE[ord("ة")] = "ه"

    def _normalize(text: str) -> str:
        if not text:
            return ""
        t = re.sub(r"<[^>]+>", " ", text)
        t = t.translate(_FALLBACK_TABLE)
        return " ".join(t.split())

_GEO_CATS = {"البلدان والرحلات", "الأنساب"}
_LEX_CATS = {"الغريب والمعاجم", "كتب اللغة", "النحو والصرف"}
_HEADING_BOOST_PREFIX = ("باب", "فصل", "مساله", "كتاب", "حكم", "في", "ذكر", "حديث", "قوله")


_CONTENT_WORD = re.compile(r"[\u0600-\u06FF]{2,}")


def _content_words(query: str) -> list:
    return _CONTENT_WORD.findall(query or "")


def _too_broad_library(query: str, book_ids=None, categories=None) -> bool:
    """كلمة واحدة في المكتبة كلها ضجيج؛ يُباح داخل كتاب أو تصنيف."""
    if len(_content_words(query)) >= 2:
        return False
    if book_ids or categories:
        return False
    return True


_TOO_BROAD_MSG = (
    "كلمة واحدة في المكتبة كلها ضجيج لا بحث. للفظ: lugha_search أو word_dossier. "
    "لحديث: hadith_dossier. لآية: ayah_loci. لمسألة فقه: fiqh_topic_locations. "
    "لعقيدة: creed_issue. لبحث داخل كتاب بعينه مرّر book_ids."
)


def _match_expr(query: str, mode: str) -> str:
    q = _normalize(query or "")
    if not q:
        return ""
    if mode == "boolean":
        # تمرير منطقي خام بعد تنقية علامات الخطر
        raw = re.sub(r'[;"\']', " ", query)
        raw = re.sub(r"\b(AND|OR|NOT)\b", lambda m: m.group(1), raw, flags=re.I)
        return _normalize(raw) if not re.search(r"\b(AND|OR|NOT)\b", raw, flags=re.I) else raw
    if mode == "phrase":
        return '"' + q.replace('"', " ") + '"'
    if mode == "any":
        return " OR ".join(q.split())
    return " AND ".join(q.split())  # words


class LibraryIndex:
    def __init__(self, fts_dir: str = None, meta_db: str = None):
        self.fts_dir = fts_dir or FTS_DIR
        self.meta_db = meta_db or META_DB
        self.shard_paths = sorted(glob.glob(os.path.join(self.fts_dir, "shard*.db")))
        if not self.shard_paths:
            raise FileNotFoundError(f"no FTS shards in {self.fts_dir}")
        self.meta = {}
        con = sqlite3.connect(self.meta_db)
        for r in con.execute("SELECT book_id, title_ar, main_author_name_ar, main_author_death_hijri, category_name_ar FROM books"):
            self.meta[r[0]] = {"title": r[1], "author": r[2], "death": r[3], "category": r[4]}
        con.close()
        self._local = threading.local()

    def _cons(self):
        cons = getattr(self._local, "cons", None)
        if cons is None:
            cons = [sqlite3.connect(f"file:{p}?mode=ro", uri=True) for p in self.shard_paths]
            self._local.cons = cons
        return cons

    # ---------- مرشحات البيانات الوصفية ----------
    def _passes(self, bid, death_max, death_min, categories, include_alive):
        m = self.meta.get(bid)
        if m is None:
            return False
        if categories and m["category"] not in categories:
            return False
        d = m["death"]
        if death_max is not None or death_min is not None:
            if not d or int(d) <= 0 or int(d) >= 9999:
                return bool(include_alive)
            if death_max is not None and int(d) > int(death_max):
                return False
            if death_min is not None and int(d) < int(death_min):
                return False
        return True

    def _query_shards(self, table, match, limit, book_ids=None):
        fetch = limit * 4
        in_clause, params_extra = "", []
        if book_ids:
            ids = [int(b) for b in book_ids][:2000]
            in_clause = f" AND book_id IN ({','.join('?' * len(ids))})"
            params_extra = ids
        snip = f"snippet({table},0,'[',']','…',64)" if table == "pages_fts" else "text"
        sql = (f"SELECT book_id, page_id, part, page_num, {snip}, bm25({table}), rowid FROM {table} "
               f"WHERE {table} MATCH ?{in_clause} ORDER BY bm25({table}) LIMIT ?") if table == "pages_fts" else \
              (f"SELECT book_id, page_id, NULL, NULL, text, bm25({table}) FROM {table} "
               f"WHERE {table} MATCH ?{in_clause} ORDER BY bm25({table}) LIMIT ?")
        hits = []
        for si, con in enumerate(self._cons()):
            try:
                rows = con.execute(sql, [match] + params_extra + [fetch]).fetchall()
                if table == "pages_fts":
                    hits.extend((*r[:6], si, r[6]) for r in rows)
                else:
                    hits.extend(rows)
            except Exception:
                continue
        hits.sort(key=lambda r: r[5])
        return hits

    def _expand_fts_snippet(self, full_txt: Optional[str], raw_snip: str, *, full_cap: int = 1400, win_before: int = 450, win_after: int = 750) -> str:
        """توسيع مقتطف FTS5 من صف الفهرس نفسه بـ O(1) rowid بلا مسح جدول ولا فتح ملفات صفحات (v1.15.64):
        إن كانت الصفحة قصيرة/متوسطة (≤ 1400 حرف) تُعاد كاملةً بلا بتر أبدًا (لئلا يُحذف عنوان الباب أو رقم الطبقة)،
        وإن طالت تُؤخذ نافذة سياقية واسعة (1200 حرف) متمركزة حول موضع المطابقة."""
        fallback = (raw_snip or "")[:1200]
        if not full_txt:
            return fallback
        clean_full = re.sub(r"\s+", " ", full_txt).strip()
        if len(clean_full) <= full_cap:
            return clean_full
        # تحديد موضع المطابقة داخل النص الكامل عبر أول قطعة صالحة من raw_snip
        anchor_pos = -1
        for frag in re.split(r"…+", raw_snip or ""):
            frag_c = re.sub(r"[\[\]]", "", frag).strip()
            frag_c = re.sub(r"\s+", " ", frag_c)
            if len(frag_c) >= 8:
                probe = frag_c[:40]
                p = clean_full.find(probe)
                if p >= 0:
                    anchor_pos = p
                    break
                m_br = re.search(r"\[([^\]]{2,30})\]", frag)
                if m_br:
                    p2 = clean_full.find(m_br.group(1))
                    if p2 >= 0:
                        anchor_pos = p2
                        break
        if anchor_pos < 0:
            return clean_full[: full_cap] + "…"
        st = max(0, anchor_pos - win_before)
        en = min(len(clean_full), anchor_pos + win_after)
        if st > 0:
            sp = clean_full.find(" ", st)
            if 0 < sp - st < 25:
                st = sp + 1
        if en < len(clean_full):
            sp = clean_full.rfind(" ", st, en)
            if sp > st + 200:
                en = sp
        prefix = "…" if st > 0 else ""
        suffix = "…" if en < len(clean_full) else ""
        return f"{prefix}{clean_full[st:en].strip()}{suffix}"

    def _shape(self, rows, limit, death_max, death_min, categories, include_alive, boost_fn=None):
        out, seen = [], set()
        adj = []
        for r in rows:
            bid = r[0]
            if not self._passes(bid, death_max, death_min, categories, include_alive):
                continue
            score = r[5] - (boost_fn(r) if boost_fn else 0.0)
            adj.append((score, r))
        adj.sort(key=lambda x: x[0])
        cons = self._cons()
        for score, r in adj:
            key = (r[0], r[1])
            if key in seen:
                continue
            seen.add(key)
            m = self.meta.get(r[0], {})
            raw_s = r[4] or ""
            full_txt = None
            if len(r) >= 8 and r[6] is not None and r[7] is not None:
                try:
                    _row = cons[int(r[6])].execute(
                        "SELECT text FROM pages_fts WHERE rowid=?", (int(r[7]),)
                    ).fetchone()
                    if _row:
                        full_txt = _row[0]
                except Exception:
                    full_txt = None
            snip_out = (
                self._expand_fts_snippet(full_txt, raw_s)
                if full_txt is not None
                else raw_s[:1200]
            )
            out.append({
                "book_id": r[0], "title": m.get("title"), "author": m.get("author"),
                "author_death_hijri": m.get("death"), "category": m.get("category"),
                "part": r[2], "page_num": r[3], "page_id": r[1],
                "snippet": snip_out, "score": round(score, 3),
            })
            if len(out) >= limit:
                break
        return out

    def warm_up(self):
        """فتح اتصالات الشظايا وتشغيل استعلامات صغيرة عبر الأدوات الكبرى لتسخين الذاكرة."""
        import time as _time
        t0 = _time.time()
        try:
            self._cons()
            self.search("كسوف الشمس", mode="words", limit=1)
            self.search_headings("القرء", mode="words", limit=1)
            self.tarikh_search("انكسفت الشمس", limit=2)
        except Exception:
            pass
        return round(_time.time() - t0, 2)

    # ---------- الأدوات ----------
    def search(self, query, mode="phrase", death_max=None, death_min=None, categories=None,
               book_ids=None, include_alive=False, limit=10):
        if _too_broad_library(query, book_ids, categories):
            return {"status": "too_broad", "query": query, "mode": mode, "count": 0,
                    "results": [], "message": _TOO_BROAD_MSG}
        match = _match_expr(query, mode)
        if not match:
            return {"status": "error", "message": "empty query"}
        rows = self._query_shards("pages_fts", match, limit, book_ids)
        results = self._shape(rows, limit, death_max, death_min, categories, include_alive)
        results = self._boost_pdf_in_search_results(results, explicit_books=bool(book_ids))
        scope_books = len(book_ids) if book_ids else sum(
            1 for bid in self.meta if self._passes(bid, death_max, death_min, categories, include_alive))
        return {"status": "ok", "query": query, "mode": mode, "death_max": death_max,
                "count": len(results), "results": results,
                "coverage": {"returned": len(results), "limit": limit,
                             "books_in_scope": scope_books,
                             "note": "النتائج مرشحات بمقتطفات مرتبة بالصلة، لا إحصاءً كليًا؛ للإحصاء استخدم survey_topic، وللصفر الموثق نطاقًا مغلقًا."}}

    def search_headings(self, query, mode="phrase", death_max=None, death_min=None, categories=None,
                        book_ids=None, include_alive=False, limit=10, demote_lexica=True):
        match = _match_expr(query, mode)
        if not match:
            return {"status": "error", "message": "empty query"}
        rows = self._query_shards("headings_fts", match, limit, book_ids)

        def boost(r):
            m = self.meta.get(r[0], {})
            text = (r[4] or "").strip()
            b = 0.0
            if text.startswith(_HEADING_BOOST_PREFIX):
                b += 1.6
            if m.get("category") in _GEO_CATS:
                b -= 3.0
            elif demote_lexica and m.get("category") in _LEX_CATS:
                b -= 1.2
            return b

        results = self._shape(rows, limit, death_max, death_min, categories, include_alive, boost_fn=boost)
        return {"status": "ok", "query": query, "mode": mode, "death_max": death_max,
                "count": len(results), "results": results}

    def search_batch(self, queries, mode="phrase", death_max=None, death_min=None, categories=None,
                     book_ids=None, include_alive=False, limit_per_query=5):
        qs = [q for q in (queries or []) if q and str(q).strip()][:24]
        groups, merged, seen = [], [], set()
        for q in qs:
            r = self.search(q, mode=mode, death_max=death_max, death_min=death_min,
                            categories=categories, book_ids=book_ids,
                            include_alive=include_alive, limit=limit_per_query)
            groups.append({"query": q, "count": r.get("count", 0), "results": r.get("results", [])})
            for hit in r.get("results", []):
                k = (hit["book_id"], hit["page_id"])
                if k not in seen:
                    seen.add(k)
                    merged.append(hit)
        merged.sort(key=lambda h: h["score"])
        return {"status": "ok", "queries": len(qs), "death_max": death_max,
                "groups": groups, "merged": merged[: limit_per_query * len(qs)]}

    # ---------- ملف موضوع (دوسيه طبقي × مذاهب) ----------
    _DOSSIER_LAYERS = [("حتى 400هـ", None, 400), ("401–700هـ", 401, 700),
                       ("701–1100هـ", 701, 1100), ("بعد 1100هـ", 1101, None)]
    _MADHHAB_CATS = {"حنفي": ["الفقه الحنفي"], "مالكي": ["الفقه المالكي"],
                     "شافعي": ["الفقه الشافعي"], "حنبلي": ["الفقه الحنبلي"],
                     "ظاهري/فقه عام": ["الفقه العام"]}
    _ENCYCLOPEDIA_IDS = [4278, 417, 7747, 7560]  # الكويتية، جمال عبد الناصر (المصرية)، الموسوعة الفقهية، التويجري
    # أمهات شروح الحديث وكتب الخلاف العالي والإجماع الجامعة للأقوال والاعتراضات وتعقّب الإجماعات
    # مرتّبةً بأولوية الاعتماد العلمي (يتصدرها فتح الباري وشرح النووي والمغني وبداية المجتهد
    # والاستذكار والإشراف والأوسط، ثم كتب الإجماع والخلاف المقارن من فريق تحرير الفقه المقارن،
    # ويكون طرح التثريب احتياطيًا أخيرًا لا يتقدّم الأمهات العظمى أبدًا):
    _KHILAF_SHURUH_IDS = [
        1455,  # فتح الباري بشرح البخاري - ط السلفية
        1473,  # شرح النووي على مسلم
        2437,  # المغني لابن قدامة - ت التركي
        5841,  # بداية المجتهد ونهاية المقتصد لابن رشد
        1478,  # الاستذكار لابن عبد البر
        8155,  # الإشراف على مذاهب العلماء لابن المنذر
        5653,  # الأوسط في السنن والإجماع والاختلاف لابن المنذر
        4973,  # الإفصاح عن معاني الصحاح لابن هبيرة
        8516,  # الإجماع لابن المنذر
        4591,  # مراتب الإجماع لابن حزم
        1669,  # اختلاف الفقهاء للمروزي
        5414,  # التجريد للقدوري
        1378,  # عيون الأدلة لابن القصار
        5068,  # الإشراف على نكت مسائل الخلاف للقاضي عبد الوهاب
        8252,  # الخلافيات للبيهقي
        2127,  # الحاوي الكبير للماوردي
        1113,  # نيل الأوطار للشوكاني
        7163,  # موسوعة الإجماع في الفقه الإسلامي
        3998,  # طرح التثريب للعراقي (احتياطي أخير)
    ]
    _KHILAF_RANK = {bid: i for i, bid in enumerate(_KHILAF_SHURUH_IDS)}

    # خريطة الطبقات الثلاث (المتقدمون · المتوسطون · المتأخرون) في كل مذهب (1.10.974 —
    # مستمدة من «فريق تحرير الفقه المقارن — مضبوط بالطبقات والنماذج» وفهرس ضبط المذاهب)
    _MADHHAB_TIER_IDS = {
        "حنفي": (
            ("المتقدمون", (8220, 5414, 1852)),
            ("المتوسطون", (2874, 4404, 5844)),
            ("المتأخرون", (4548, 5072, 5790, 5775)),
        ),
        "مالكي": (
            ("المتقدمون", (566, 222, 1477, 1478, 5846)),
            ("المتوسطون", (5841, 1476, 5774, 549)),
            ("المتأخرون", (86, 5768, 5770, 5776, 5773)),
        ),
        "شافعي": (
            ("المتقدمون", (1446, 2127, 4399)),
            ("المتوسطون", (1618, 4487)),
            ("المتأخرون", (4288, 1704)),
        ),
        "حنبلي": (
            ("المتقدمون", (1671, 4196, 5572, 2437)),
            ("المتوسطون", (4396, 4453, 2561, 188, 5828, 5772)),
            ("المتأخرون", (2595, 5000, 5589, 5792, 2182)),
        ),
        "ظاهري/فقه عام": (
            ("المتقدمون", (738, 3794, 4591, 2187, 2273)),
            ("المتوسطون", (222, 1477, 1478, 2437, 5841, 1618)),
            ("المتأخرون", (1113,)),
        ),
    }

    # شريحة تفسير آيات الأحكام وأمهات التفسير والناسخ والمنسوخ (16 كتابًا من فريق تحرير الفقه المقارن)
    _AYAT_AHKAM_IDS = [
        5614,  # تفسير القرطبي = الجامع لأحكام القرآن
        1306,  # أحكام القرآن لابن العربي
        6074,  # أحكام القرآن للجصاص
        6075,  # أحكام القرآن للكيا الهراسي
        1690,  # أحكام القرآن للشافعي - جمع البيهقي
        8301,  # أحكام القرآن لابن الفرس
        1234,  # الإكليل في استنباط التنزيل للسيوطي
        2839,  # تفسير الطبري جامع البيان
        1346,  # تفسير ابن كثير
        3111,  # تفسير ابن أبي حاتم
        4724,  # الدر المنثور للسيوطي
        6118,  # مفاتيح الغيب للرازي
        6104,  # زاد المسير لابن الجوزي
        6112,  # تفسير الخازن
        4824,  # الناسخ والمنسوخ للنحاس
        1617,  # نواسخ القرآن لابن الجوزي
    ]

    # شريحة القواعد الفقهية والأصولية وتخريج الفروع على الأصول والمقاصد والفروق
    # (37 كتابًا مضبوطًا من وكيل الأصول والقواعد والمقاصد والفروق وتخريج الفروع)
    _QAWAID_USUL_SUBAXES = (
        ("تخريج الفروع على الأصول", (2177, 8433, 2174, 3019)),
        ("القواعد الفقهية والفروق والأشباه", (5466, 28, 5757, 5832, 1453, 3090, 1622, 8304, 5754, 5526, 5545, 5604)),
        ("المقاصد والتعليل والفتوى", (4281, 3075, 5423, 5059, 5833, 5439, 8366)),
        ("أمهات أصول الفقه", (5758, 4283, 1866, 3942, 2872, 2192, 8184, 5965, 5046, 8172, 2582, 3935, 2194, 3229, 3410)),
    )
    _QAWAID_USUL_MAQASID_IDS = [
        bid for _axis, _bids in _QAWAID_USUL_SUBAXES for bid in _bids
    ]

    @classmethod
    def _book_tier_for_madhhab(cls, madhhab_label: str, book_id: int, author_death=None) -> str:
        """تحديد طبقة الكتاب المذهبية (المتقدمون / المتوسطون / المتأخرون) بدقة من الخريطة أو سنة الوفاة."""
        tiers = (getattr(cls, "_MADHHAB_TIER_IDS", None) or {}).get(madhhab_label) or ()
        for tier_name, bids in tiers:
            if book_id in bids:
                return tier_name
        if isinstance(author_death, int):
            if author_death <= 550:
                return "المتقدمون"
            if author_death <= 900:
                return "المتوسطون"
            return "المتأخرون"
        return ""

    @staticmethod
    def _prefer_pdf_editions(hits: list) -> list:
        """عند تعدد طبعات العمل الواحد في نتائج البحث، تُقدّم الطبعة الموحّدة المعتمدة
        (CANONICAL_EDITION_IDS من shamela_pdf) ثم الطبعة ذات النسخة المصوّرة الكاملة (PDF)
        على الطبعة النصية المجردة قبل طيّ الطبعات بـ _edition_key (1.10.951)."""
        if not hits:
            return []
        try:
            import shamela_pdf as _spdf
            pdf_ids = _spdf.pdf_book_ids()
            canon_ids = _spdf.CANONICAL_EDITION_IDS
        except Exception:
            pdf_ids = frozenset()
            canon_ids = frozenset({1228, 1481})
        # ترتيب مستقر يقدّم داخل كل عمل (edition_key) الطبعة الموحّدة ثم المصورة PDF دون الإخلال بترتيب الأعمال
        best_for_ek: dict = {}
        for h in hits:
            ek = LibraryIndex._edition_key(h)
            bid = int(h.get("book_id") or 0) if str(h.get("book_id") or "").isdigit() else 0
            rank = 2 if bid in canon_ids else (1 if bid in pdf_ids else 0)
            if ek not in best_for_ek or rank > best_for_ek[ek][0]:
                best_for_ek[ek] = (rank, h)
        out, seen = [], set()
        for h in hits:
            ek = LibraryIndex._edition_key(h)
            if ek in seen:
                continue
            seen.add(ek)
            out.append(best_for_ek[ek][1])
        return out

    @staticmethod
    def _boost_pdf_in_search_results(hits: list, *, explicit_books: bool = False) -> list:
        """رفع تغطية المصوّرات الكاملة PDF تلقائيًا في نتائج البحث مع الحفاظ على دقة الصلة (1.10.964):
        1) إن لم يحدد الباحث أرقام كتب بعينها: يطوي طبعات العمل الواحد لصالح الطبعة الموحّدة ثم المصوّرة PDF،
           ويمنح المصوّرات PDF تقدّمًا معتدلًا عند تقارب درجات الصلة مع تأخير الطبعات البديلة.
        2) يوسم كل نتيجة بحقل has_pdf لتظهر بوضوح للباحث والنموذج."""
        if not hits:
            return []
        try:
            import shamela_pdf as _spdf
            pdf_ids = _spdf.pdf_book_ids()
            canon_ids = _spdf.CANONICAL_EDITION_IDS
            sec_ids = _spdf.SECONDARY_EDITION_IDS
        except Exception:
            pdf_ids = frozenset()
            canon_ids = frozenset({1228, 1481})
            sec_ids = frozenset()

        work = list(hits) if explicit_books else LibraryIndex._prefer_pdf_editions(hits)
        if not explicit_books and len(work) > 1:
            scores = [float(h.get("score") or 0.0) for h in work]
            higher_is_better = any(s > 0 for s in scores)

            def _eff_key(pair):
                orig_idx, h = pair
                bid = int(h.get("book_id") or 0) if str(h.get("book_id") or "").isdigit() else 0
                raw_s = float(h.get("score") or 0.0)
                if bid in canon_ids:
                    mult = 1.18
                elif bid in pdf_ids:
                    mult = 1.12
                elif bid in sec_ids:
                    mult = 0.82
                else:
                    mult = 1.0
                if higher_is_better:
                    return (-(raw_s * mult), orig_idx)
                return (raw_s * mult, orig_idx)

            work = [h for _, h in sorted(enumerate(work), key=_eff_key)]

        for h in work:
            bid = int(h.get("book_id") or 0) if str(h.get("book_id") or "").isdigit() else 0
            h["has_pdf"] = bool(bid and bid in pdf_ids)
        return work

    @classmethod
    def _sort_khilaf_by_authority(cls, hits: list) -> list:
        """ترتيب حتمي لنتائج شريحة الخلاف والشروح بحسب رتبة الكتاب العلمية في
        `_KHILAF_SHURUH_IDS` بدل ترتيب BM25 الخام (منعًا لهيمنة طرح التثريب على فتح الباري والمغني)."""
        return sorted(
            list(hits or []),
            key=lambda h: cls._KHILAF_RANK.get(int(h.get("book_id") or 0), 999),
        )

    @staticmethod
    def _edition_key(hit):
        t = re.split(r"\s+-\s+|، ت|، ط|\s+ط\s+", (hit.get("title") or ""))[0].strip()
        return t + "|" + (hit.get("author") or "")[:14]

    _MADHHAB_AUTH_MAP = {
        "حنفي": "الحنفي", "مالكي": "المالكي", "شافعي": "الشافعي",
        "حنبلي": "الحنبلي", "ظاهري/فقه عام": "الظاهري",
    }

    @classmethod
    def _authority_ids_for_madhhab(cls, madhhab_label: str) -> list:
        key = cls._MADHHAB_AUTH_MAP.get(madhhab_label)
        if not key:
            return []
        info = (_load_madhhab_authority().get("madahib") or {}).get(key) or {}
        ids, seen = [], set()
        for lay in info.get("layers") or []:
            for b in lay.get("books") or []:
                bid = b.get("book_id")
                if bid and int(bid) not in seen:
                    seen.add(int(bid))
                    ids.append(int(bid))
        return ids

    def dossier_topic(self, topic, per_cell=2, death_max=None):
        """قائمة قراءة مركّبة قبل الحفر: أمهات كل مذهب المعتمدة (key_authorities)
        + الموسوعات + عناوين الأبواب + طبقات زمنية أربع × مذاهب أهل السنة
        (الأربعة + الظاهرية/الفقه العام)، وسطر تغطية يوثّق كل خلية صفرية."""
        topic = (topic or "").strip()
        if not topic:
            return {"status": "error", "message": "empty topic"}
        # مصطلحات تُبحث عند مذهب باسم آخر: التورق اسم حنبلي، وغيرهم يورده في العينة وبيوع الآجال
        aliases = []
        for key, alt in (("التورق", ["بيع العينة", "العينة"]), ("العينة", ["بيع العينة", "التورق"]),
                         ("بيوع الآجال", ["بيع العينة", "العينة"])):
            if key in topic:
                aliases = alt
                break
        cap = max(1, min(int(per_cell or 2), 4))
        fiqh_cats = [c for cats in self._MADHHAB_CATS.values() for c in cats]

        def _fetch_enc():
            out = []
            if death_max is not None and int(death_max) < 1400:
                return {"results": out}
            for eid in self._ENCYCLOPEDIA_IDS:  # حصة لكل موسوعة بترتيب الاعتماد، لا ترتيب BM25 وحده
                r = self.search(topic, mode="phrase", book_ids=[eid],
                                death_max=death_max, include_alive=(death_max is None), limit=2)
                if not r.get("results"):
                    for alt in aliases:
                        r = self.search(alt, mode="phrase", book_ids=[eid],
                                        death_max=death_max, include_alive=(death_max is None), limit=2)
                        if r.get("results"):
                            break
                out.extend(r.get("results", []))
            return {"results": out}

        def _fetch_heads():
            return self.search_headings(topic, mode="phrase", categories=fiqh_cats,
                                        death_max=death_max, limit=8)

        _PROMPT_STOP = {
            "اذكر", "بالتفصيل", "الحالات", "التي", "الذي", "يكون", "تكون", "فيها",
            "فيه", "ما", "حكم", "بين", "وضح", "اشرح", "تحدث", "عن", "مع", "الأدلة",
            "الادلة", "ذكر", "تفصيل", "بيان", "مفصلا", "مفصل", "هل", "كيف", "متى",
            "أين", "اين", "لماذا", "من", "في", "على", "إلى", "الى", "أقوال", "اقوال",
            "العلماء", "الفقهاء", "المذاهب", "الراجح", "الخلاصة",
        }

        def _norm_tok(w: str) -> str:
            s = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", w or "")
            s = re.sub(r"[أإآٱ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
            return re.sub(r"[^\w\u0600-\u06ff]+", "", s)

        _PROMPT_STOP_NORM = {_norm_tok(x) for x in _PROMPT_STOP}

        def _relaxed_queries(text: str) -> list:
            """صيغ مخففة تدريجيًا للعبارات الطويلة: تزيل ألفاظ السؤال الإنشائية
            أولًا ثم المعطوفات الطرفية ثم تقصّر تدريجيًا حتى كلمتين محوريتين."""
            toks = [w for w in text.split() if w.strip()]
            cands = []
            # 0) تجريد كلمات السؤال الإنشائية (مثل «اذكر بالتفصيل الحالات التي يكون فيها ... مع الأدلة»)
            core = [w for w in toks if w not in _PROMPT_STOP and _norm_tok(w) not in _PROMPT_STOP_NORM]
            if 2 <= len(core) < len(toks):
                cands.append(" ".join(core))
                toks = core
            if len(toks) <= 2:
                return cands
            # 1) إسقاط المعطوفات الطرفية بواو عطف (مثل «وبعده» أو «وشروطه»)
            no_tail_waw = list(toks)
            while len(no_tail_waw) > 2 and no_tail_waw[-1].startswith("و") and len(no_tail_waw[-1]) >= 3:
                no_tail_waw.pop()
            if len(no_tail_waw) < len(toks):
                q_waw = " ".join(no_tail_waw)
                if q_waw not in cands and q_waw != text:
                    cands.append(q_waw)
            # 2) تقصير تدريجي من الذيل حتى كلمتين محوريتين
            cur = list(no_tail_waw)
            while len(cur) > 2:
                cur = cur[:-1]
                q_str = " ".join(cur)
                if q_str not in cands and q_str != text:
                    cands.append(q_str)
            return cands

        relaxed_qs = _relaxed_queries(topic)
        # استعلام البحث الفعّال: إن كان العنوان جملة سؤال طويلة نستخدم جوهرها في الاستعلامات
        eff_topic = relaxed_qs[0] if (len(topic.split()) >= 7 and relaxed_qs) else topic

        def _fetch_khilaf_shuruh():
            # شريحة شروح الحديث وكتب الخلاف العالي الجامعة مرتّبة بأولوية الأمهات العظمى
            picked_ks, seen_ks = [], set()

            def _absorb(hits):
                for h in hits or []:
                    ek = self._edition_key(h)
                    if ek in seen_ks:
                        continue
                    seen_ks.add(ek)
                    picked_ks.append(h)
                    if len(picked_ks) >= 7:
                        return True
                return False

            r_ks = self.search(eff_topic, mode="phrase", book_ids=list(self._KHILAF_SHURUH_IDS),
                               death_max=death_max, limit=24)
            if not _absorb(r_ks.get("results")):
                if len(picked_ks) < 5:
                    r_w = self.search(eff_topic, mode="words", book_ids=list(self._KHILAF_SHURUH_IDS),
                                      death_max=death_max, limit=24)
                    _absorb(r_w.get("results"))
                for rq in relaxed_qs:
                    if len(picked_ks) >= 5:
                        break
                    r_rel = self.search(rq, mode="words", book_ids=list(self._KHILAF_SHURUH_IDS),
                                        death_max=death_max, limit=24)
                    if _absorb(r_rel.get("results")):
                        break
            # ترتيب حتمي بأولوية الأمهات (فتح الباري، شرح النووي، المغني، بداية المجتهد...)
            # لمنع هيمنة طرح التثريب أو أي كتاب متأخر بالدرجة اللفظية الخام
            return LibraryIndex._sort_khilaf_by_authority(picked_ks)[:6]

        def _fetch_madhhab_auth(madhhab):
            auth_ids = self._authority_ids_for_madhhab(madhhab)
            if not auth_ids:
                return madhhab, []
            picked_auth, seen_a = [], set()

            def _absorb_a(hits):
                for h in LibraryIndex._prefer_pdf_editions(hits or []):
                    ek = self._edition_key(h)
                    if ek in seen_a:
                        continue
                    seen_a.add(ek)
                    picked_auth.append(h)
                    if len(picked_auth) >= 4:
                        return True
                return False

            r_auth = self.search(eff_topic, mode="phrase", book_ids=auth_ids,
                                 death_max=death_max, limit=12)
            if not _absorb_a(r_auth.get("results")):
                if len(picked_auth) < 2:
                    r_w = self.search(eff_topic, mode="words", book_ids=auth_ids,
                                      death_max=death_max, limit=12)
                    _absorb_a(r_w.get("results"))
                for rq in relaxed_qs:
                    if len(picked_auth) >= 2:
                        break
                    r_rel = self.search(rq, mode="words", book_ids=auth_ids,
                                        death_max=death_max, limit=12)
                    if _absorb_a(r_rel.get("results")):
                        break
            return madhhab, picked_auth

        def _fetch_madhhab_unified(madhhab, cats, active_layers):
            """استعلام موحّد لكل مذهب (1.10.953): يجلب في ضربة Lucene واحدة كلاً من
            طبقات المذهب الأربع وأمهاته المعتمدة (التي يرجّحها _scholarly_rerank بـ ×1.45)،
            ولا يطلق استعلام أمهات إضافي إلا إذا عاد أقل من 2 من أمهات ذلك المذهب."""
            alive = (death_max is None)
            lim = max(24, cap * len(active_layers) * 4)
            r = self.search(eff_topic, mode="phrase", categories=cats,
                            death_max=death_max, include_alive=alive, limit=lim)
            mode_used = "phrase"
            hits = list(r.get("results") or [])
            if len(hits) < cap * 2:
                rw = self.search(eff_topic, mode="words", categories=cats,
                                 death_max=death_max, include_alive=alive, limit=lim)
                if not hits:
                    mode_used = "words"
                hits.extend(rw.get("results") or [])
            if not hits and relaxed_qs:
                for rq in relaxed_qs[:2]:
                    rr = self.search(rq, mode="words", categories=cats,
                                     death_max=death_max, include_alive=alive, limit=lim)
                    if rr.get("results"):
                        mode_used = "words"
                        hits.extend(rr.get("results") or [])
                        break
            if not hits:
                for alt in aliases:
                    ra = self.search(alt, mode="words", categories=cats,
                                     death_max=death_max, include_alive=alive, limit=lim)
                    if ra.get("results"):
                        mode_used = "alias:" + alt
                        hits.extend(ra.get("results") or [])
                        break

            hits = LibraryIndex._prefer_pdf_editions(hits)

            # استخلاص أمهات المذهب من الضربة الموحدة أولًا مع تغطية الطبقات الثلاث (المتقدمون · المتوسطون · المتأخرون)
            auth_ids = list(self._authority_ids_for_madhhab(madhhab) or [])
            for _tname, _tbids in (getattr(LibraryIndex, "_MADHHAB_TIER_IDS", {}).get(madhhab) or ()):
                for _tb in _tbids:
                    if int(_tb) not in auth_ids:
                        auth_ids.append(int(_tb))
            auth_set = set(int(x) for x in auth_ids)
            auth_candidates, seen_a = [], set()
            if auth_set:
                for h in hits:
                    try:
                        bid_i = int(h.get("book_id") or 0)
                    except Exception:
                        bid_i = 0
                    if bid_i not in auth_set:
                        continue
                    ek = self._edition_key(h)
                    if ek in seen_a:
                        continue
                    seen_a.add(ek)
                    _tier = LibraryIndex._book_tier_for_madhhab(madhhab, bid_i, h.get("author_death_hijri"))
                    if _tier:
                        h["tier"] = _tier
                    auth_candidates.append(h)
                # خط رجعة: إن لم تكفِ الضربة الموحدة لجلب 2 من أمهات المذهب نستكمل باستعلام الأمهات فقط
                if len(auth_candidates) < 2:
                    _, extra_auth = _fetch_madhhab_auth(madhhab)
                    for h in extra_auth or []:
                        ek = self._edition_key(h)
                        if ek in seen_a:
                            continue
                        seen_a.add(ek)
                        try:
                            _ebid = int(h.get("book_id") or 0)
                        except Exception:
                            _ebid = 0
                        _tier = LibraryIndex._book_tier_for_madhhab(madhhab, _ebid, h.get("author_death_hijri"))
                        if _tier:
                            h["tier"] = _tier
                        auth_candidates.append(h)

            # اختيار متوازن يقدّم ممثّلًا من كل طبقة متاحة (المتقدمون → المتوسطون → المتأخرون) ثم يستكمل حتى 4
            picked_auth = []
            _used_cand = set()
            for _want_tier in ("المتقدمون", "المتوسطون", "المتأخرون"):
                for _idx_c, h in enumerate(auth_candidates):
                    if _idx_c in _used_cand:
                        continue
                    if h.get("tier") == _want_tier:
                        picked_auth.append(h)
                        _used_cand.add(_idx_c)
                        break
            for _idx_c, h in enumerate(auth_candidates):
                if len(picked_auth) >= 4:
                    break
                if _idx_c not in _used_cand:
                    picked_auth.append(h)
                    _used_cand.add(_idx_c)

            # توزيع النتائج في الذاكرة على الطبقات الزمنية الأربع بلا تكرار طبعات
            per_layer = {lname: [] for lname, _dmin, _emax in active_layers}
            seen_ed_layer = {lname: set() for lname, _dmin, _emax in active_layers}
            for h in hits:
                d = h.get("author_death_hijri")
                for lname, dmin, emax in active_layers:
                    if len(per_layer[lname]) >= cap:
                        continue
                    if d is None:
                        if emax is not None:
                            continue
                    else:
                        if dmin is not None and d < dmin:
                            continue
                        if emax is not None and d > emax:
                            continue
                    ek = self._edition_key(h)
                    if ek in seen_ed_layer[lname]:
                        break
                    seen_ed_layer[lname].add(ek)
                    per_layer[lname].append(h)
                    break
            cells_out = {
                (lname, madhhab): (mode_used if per_layer[lname] else None, per_layer[lname])
                for lname, _dmin, _emax in active_layers
            }
            return madhhab, picked_auth, cells_out

        def _fetch_ayat_ahkam():
            """شريحة تفسير آيات الأحكام وأمهات التفسير والناسخ والمنسوخ (16 كتابًا من فريق تحرير الفقه المقارن)."""
            ayat_ids = list(getattr(self, "_AYAT_AHKAM_IDS", LibraryIndex._AYAT_AHKAM_IDS) or [])
            if not ayat_ids:
                return []
            order_rank = {bid: i for i, bid in enumerate(ayat_ids)}
            picked_ay, seen_ay = [], set()

            def _absorb_ay(hits):
                ranked = sorted(
                    LibraryIndex._prefer_pdf_editions(hits or []),
                    key=lambda h: (order_rank.get(int(h.get("book_id") or 0), 999), -(float(h.get("score") or 0))),
                )
                for h in ranked:
                    ek = self._edition_key(h)
                    if ek in seen_ay:
                        continue
                    seen_ay.add(ek)
                    picked_ay.append(h)
                    if len(picked_ay) >= 4:
                        return True
                return False

            r_ay = self.search(eff_topic, mode="phrase", book_ids=ayat_ids,
                               death_max=death_max, limit=18)
            if not _absorb_ay(r_ay.get("results")):
                if len(picked_ay) < 3:
                    rw = self.search(eff_topic, mode="words", book_ids=ayat_ids,
                                     death_max=death_max, limit=18)
                    _absorb_ay(rw.get("results"))
                for rq in relaxed_qs[:2]:
                    if len(picked_ay) >= 3:
                        break
                    rr = self.search(rq, mode="words", book_ids=ayat_ids,
                                     death_max=death_max, limit=18)
                    if _absorb_ay(rr.get("results")):
                        break
            return picked_ay[:4]

        def _fetch_qawaid_usul_maqasid():
            """شريحة القواعد الفقهية والأصولية وتخريج الفروع على الأصول والمقاصد والفروق
            (37 كتابًا من فريق تحرير الفقه المقارن، بتمثيل متوازن للمحاور الأربعة)."""
            subaxes = getattr(self, "_QAWAID_USUL_SUBAXES", LibraryIndex._QAWAID_USUL_SUBAXES) or ()
            qm_ids = list(getattr(self, "_QAWAID_USUL_MAQASID_IDS", LibraryIndex._QAWAID_USUL_MAQASID_IDS) or [])
            if not qm_ids:
                return []
            bid_to_axis = {}
            order_rank = {}
            _rk = 0
            for axis_name, bids in subaxes:
                for b in bids:
                    if b not in bid_to_axis:
                        bid_to_axis[b] = axis_name
                        order_rank[b] = _rk
                        _rk += 1

            cands, seen_q = [], set()

            def _absorb_q(hits):
                for h in LibraryIndex._prefer_pdf_editions(hits or []):
                    ek = self._edition_key(h)
                    if ek in seen_q:
                        continue
                    seen_q.add(ek)
                    try:
                        bid_i = int(h.get("book_id") or 0)
                    except Exception:
                        bid_i = 0
                    ax = bid_to_axis.get(bid_i, "")
                    if ax:
                        h["sub_axis"] = ax
                    cands.append(h)

            r_q = self.search(eff_topic, mode="phrase", book_ids=qm_ids,
                              death_max=death_max, limit=24)
            _absorb_q(r_q.get("results"))
            if len(cands) < 4:
                rw = self.search(eff_topic, mode="words", book_ids=qm_ids,
                                 death_max=death_max, limit=24)
                _absorb_q(rw.get("results"))
            if len(cands) < 3:
                for rq in relaxed_qs[:2]:
                    rr = self.search(rq, mode="words", book_ids=qm_ids,
                                     death_max=death_max, limit=24)
                    _absorb_q(rr.get("results"))
                    if len(cands) >= 4:
                        break

            # ترتيب حسب أولوية الكتاب ثم التقاط ممثّل واحد من كل محور فرعي أولًا (تخريج/قواعد/مقاصد/أصول)
            cands.sort(key=lambda h: (order_rank.get(int(h.get("book_id") or 0), 999), -(float(h.get("score") or 0))))
            picked_q, used_q = [], set()
            for axis_name, _bids in subaxes:
                for i_c, h in enumerate(cands):
                    if i_c in used_q:
                        continue
                    if h.get("sub_axis") == axis_name:
                        picked_q.append(h)
                        used_q.add(i_c)
                        break
            for i_c, h in enumerate(cands):
                if len(picked_q) >= 6:
                    break
                if i_c not in used_q:
                    picked_q.append(h)
                    used_q.add(i_c)
            return picked_q[:6]

        import concurrent.futures as _cf
        active_layers = []
        for lname, dmin, dmax in self._DOSSIER_LAYERS:
            eff_max = dmax
            if death_max is not None:
                if dmin is not None and dmin > death_max:
                    continue
                eff_max = death_max if dmax is None else min(dmax, death_max)
            active_layers.append((lname, dmin, eff_max))

        # تنفيذ كل استعلامات الملف الفقهي بالتوازي الداخلي (المذاهب الخمسة + الخلاف والإجماع + آيات الأحكام + القواعد والأصول وتخريج الفروع والمقاصد + الموسوعات + العناوين)
        with _cf.ThreadPoolExecutor(max_workers=8) as _ex:
            fut_enc = _ex.submit(_fetch_enc)
            fut_heads = _ex.submit(_fetch_heads)
            fut_ks = _ex.submit(_fetch_khilaf_shuruh)
            fut_ayat = _ex.submit(_fetch_ayat_ahkam)
            fut_qm = _ex.submit(_fetch_qawaid_usul_maqasid)
            fut_unified = [
                _ex.submit(_fetch_madhhab_unified, madhhab, cats, active_layers)
                for madhhab, cats in self._MADHHAB_CATS.items()
            ]
            enc = fut_enc.result()
            heads = fut_heads.result()
            khilaf_and_shuruh = fut_ks.result()
            ayat_al_ahkam = fut_ayat.result()
            qawaid_usul_maqasid = fut_qm.result()
            key_authorities = {}
            cell_map = {}
            for fu in fut_unified:
                mh, pa, cmap = fu.result()
                if pa:
                    key_authorities[mh] = pa
                cell_map.update(cmap)

        layers_out, zeros, filled = [], [], 0
        for lname, _dmin, _eff_max in active_layers:
            cells = {}
            for madhhab in self._MADHHAB_CATS.keys():
                mode_used, picked = cell_map.get((lname, madhhab), (None, []))
                if picked:
                    filled += 1
                else:
                    zeros.append(f"{madhhab}/{lname}")
                cells[madhhab] = {"mode": mode_used, "hits": picked}
            layers_out.append({"layer": lname, "cells": cells})
        total_cells = sum(len(l["cells"]) for l in layers_out)
        return {"status": "ok", "topic": topic, "death_max": death_max,
                "topic_aliases": aliases,
                "khilaf_and_shuruh": khilaf_and_shuruh,
                "key_authorities": key_authorities,
                "ayat_al_ahkam": ayat_al_ahkam,
                "qawaid_usul_maqasid": qawaid_usul_maqasid,
                "encyclopedia_entries": enc.get("results", []),
                "headings": heads.get("results", []),
                "layers": layers_out,
                "coverage": {"cells_total": total_cells, "cells_filled": filled,
                             "zero_cells_documented": zeros,
                             "ayat_al_ahkam_hits": len(ayat_al_ahkam),
                             "qawaid_usul_maqasid_hits": len(qawaid_usul_maqasid),
                             "scope": "مذاهب أهل السنة بطبقاتها (المتقدمون · المتوسطون · المتأخرون) + شروح الحديث وكتب الإجماع والخلاف العالي + تفسير آيات الأحكام + القواعد الفقهية والأصولية وتخريج الفروع على الأصول والمقاصد + الموسوعات الفقهية؛ وبحث مفتوح على كامل المكتبة بلا حصر"},
                "note": "ابدأ بشريحة khilaf_and_shuruh (فتح الباري، شرح النووي، المغني، بداية المجتهد، الاستذكار، الإشراف، الأوسط، الإفصاح، الإجماع) وأمهات كل مذهب المصنّفة بالطبقات الثلاث (المتقدمون/المتوسطون/المتأخرون) في key_authorities، واستفد من ayat_al_ahkam (تفسير آيات الأحكام) وqawaid_usul_maqasid (تخريج الفروع والقواعد والفروق والمقاصد والأصول) والمقارنة المرجعية (encyclopedia_entries)، وخرّج كل حديث رئيسي بـhadith_dossier بالتوازي، وطابق نقولك بـverify_batch."}

    # ---------- ملف موضوع أصولي (دوسيه أصول الفقه عبر المدارس الأربع وأركان الأصول وشروحها) ----------
    # أمهات أصول الفقه الموثقة من الكتالوج (بتفضيل الطبعات ذات المصور الكامل pdf_ondisk=1)
    _USUL_SCHOOLS = {
        "المتكلمون_والشافعية": [
            2872,  # الرسالة للشافعي [PDF] — الركن الأول
            2185,  # المعتمد في أصول الفقه لأبي الحسين البصري [PDF] — الركن الثاني
            2617,  # البرهان في أصول الفقه للجويني — الركن الثالث
            1866,  # المستصفى للغزالي — الركن الرابع
            1573,  # المحصول للرازي
            5574,  # التحصيل من المحصول للأرموي [PDF]
            3942,  # الإحكام في أصول الأحكام للآمدي [PDF]
            2866,  # بيان المختصر شرح مختصر ابن الحاجب [PDF]
            2194,  # رفع الحاجب عن مختصر ابن الحاجب للسبكي [PDF]
            4351,  # الإبهاج في شرح المنهاج للسبكي [PDF]
            2582,  # نهاية السول للإسنوي
            5213,  # نهاية الوصول في دراية الأصول للصفي الهندي [PDF]
            5758,  # البحر المحيط في أصول الفقه للزركشي
            8172,  # تشنيف المسامع بجمع الجوامع للزركشي [PDF]
            5074,  # الغيث الهامع شرح جمع الجوامع [PDF]
            5771,  # حاشية العطار على جمع الجوامع
            6190,  # التبصرة في أصول الفقه للشيرازي [PDF]
            4450,  # قواطع الأدلة في الأصول للسمعاني
            1734,  # المنخول للغزالي
        ],
        "الفقهاء_والحنفية": [
            652,   # الفصول في الأصول للجصاص
            5014,  # تقويم الأدلة في أصول الفقه للدبوسي [PDF]
            2179,  # أصول السرخسي - ت الأفغاني [PDF]
            3229,  # كشف الأسرار لعبد العزيز البخاري
            3410,  # التلويح على التوضيح للتفتازاني
            2189,  # تيسير التحرير لأمير بادشاه [PDF]
            5769,  # التقرير والتحبير لابن أمير حاج
        ],
        "الحنابلة": [
            5965,  # العدة في أصول الفقه لأبي يعلى [PDF]
            5046,  # التمهيد في أصول الفقه لأبي الخطاب [PDF]
            8178,  # الواضح في أصول الفقه لابن عقيل [PDF]
            4425,  # روضة الناظر وجنة المناظر لابن قدامة
            4400,  # المسودة في أصول الفقه لآل تيمية
            8184,  # أصول الفقه لابن مفلح
            3935,  # شرح مختصر الروضة للطوفي
            2192,  # التحبير شرح التحرير للمرداوي
            4431,  # شرح الكوكب المنير لابن النجار
            267,   # مذكرة أصول الفقه للشنقيطي - ط عطاءات العلم [PDF]
        ],
        "المالكية_والظاهرية_والمقاصد": [
            3794,  # الإحكام في أصول الأحكام لابن حزم [PDF]
            686,   # المقدمة في الأصول لابن القصار - ت السليماني [PDF]
            5884,  # شرح تنقيح الفصول للقرافي
            4281,  # الموافقات للشاطبي
            4283,  # إرشاد الفحول للشوكاني
            5630,  # نشر البنود على مراقي السعود للشنقيطي
            2177,  # تخريج الفروع على الأصول للزنجاني
            8433,  # مفتاح الوصول إلى بناء الفروع على الأصول للتلمساني
            2174,  # التمهيد في تخريج الفروع على الأصول للإسنوي
            3019,  # القواعد والفوائد الأصولية لابن اللحام
            5423,  # إعلام الموقعين عن رب العالمين [PDF]
        ],
    }

    def dossier_usul(self, topic, death_max=None, per_school=3):
        """ملف موضوع في أصول الفقه عبر المدارس الأصولية الأربع (1.10.954):
        يجمع في 5 استعلامات Lucene متوازية فقط أمهات المتكلمين والشافعية، والحنفية (الفقهاء)،
        والحنابلة، والمالكية والظاهرية والمقاصد، مع فهرس عناوين أبواب قسم أصول الفقه."""
        import concurrent.futures as _cf

        cap = max(1, min(int(per_school or 3), 6))
        eff_topic = (topic or "").strip()
        _stop_u = {
            "في", "من", "على", "عن", "إلى", "الى", "مع", "ما", "هل", "حكم", "مسألة", "مسالة",
            "فصل", "القول", "بيان", "ذكر", "ثمرة", "الخلاف", "الأقوال", "الاقوال", "الأدلة", "الادلة",
            "أصول", "اصول", "الفقه", "عند", "الأصوليين", "الاصوليين", "بالتفصيل", "شرح", "تحرير",
        }
        _toks_u = [w for w in eff_topic.split() if w.strip()]
        _core_u = [w for w in _toks_u if w not in _stop_u]
        relaxed_qs = []
        if 2 <= len(_core_u) < len(_toks_u):
            relaxed_qs.append(" ".join(_core_u))
            _toks_u = _core_u
        cur_u = list(_toks_u)
        while len(cur_u) > 2:
            cur_u = cur_u[:-1]
            qs = " ".join(cur_u)
            if qs not in relaxed_qs and qs != eff_topic:
                relaxed_qs.append(qs)
        if len(eff_topic.split()) >= 7 and relaxed_qs:
            eff_topic = relaxed_qs[0]

        def _fetch_school(school_name, book_ids):
            order_rank = {bid: i for i, bid in enumerate(book_ids)}
            picked, seen = [], set()
            mode_used = "phrase"

            def _absorb(hits):
                ranked = sorted(
                    LibraryIndex._prefer_pdf_editions(hits or []),
                    key=lambda h: (order_rank.get(int(h.get("book_id") or 0), 999), -(float(h.get("score") or 0))),
                )
                for h in ranked:
                    ek = self._edition_key(h)
                    if ek in seen:
                        continue
                    seen.add(ek)
                    picked.append(h)
                    if len(picked) >= cap:
                        return True
                return False

            r = self.search(eff_topic, mode="phrase", book_ids=book_ids,
                            death_max=death_max, limit=max(16, cap * 5))
            if not _absorb(r.get("results")):
                if len(picked) < cap:
                    rw = self.search(eff_topic, mode="words", book_ids=book_ids,
                                     death_max=death_max, limit=max(16, cap * 5))
                    if not picked and rw.get("results"):
                        mode_used = "words"
                    _absorb(rw.get("results"))
                for rq in relaxed_qs[:2]:
                    if len(picked) >= cap:
                        break
                    rr = self.search(rq, mode="words", book_ids=book_ids,
                                     death_max=death_max, limit=max(16, cap * 5))
                    if not picked and rr.get("results"):
                        mode_used = "words"
                    if _absorb(rr.get("results")):
                        break
            return school_name, mode_used, picked

        def _fetch_usul_headings():
            h = self.search_headings(eff_topic, categories=["أصول الفقه"],
                                     death_max=death_max, limit=18)
            if not (h.get("results")) and relaxed_qs:
                h = self.search_headings(relaxed_qs[0], categories=["أصول الفقه"],
                                         death_max=death_max, limit=18)
            return h

        with _cf.ThreadPoolExecutor(max_workers=5) as _ex:
            fut_heads = _ex.submit(_fetch_usul_headings)
            fut_schools = [
                _ex.submit(_fetch_school, sname, bids)
                for sname, bids in self._USUL_SCHOOLS.items()
            ]
            heads = fut_heads.result()
            schools_out = {}
            filled = 0
            zeros = []
            for fs in fut_schools:
                sname, mode_used, picked = fs.result()
                schools_out[sname] = {"mode": mode_used if picked else None, "hits": picked}
                if picked:
                    filled += 1
                else:
                    zeros.append(sname)

        return {
            "status": "ok",
            "discipline": "usul",
            "topic": topic,
            "death_max": death_max,
            "schools": schools_out,
            "headings": heads.get("results", []),
            "coverage": {
                "schools_total": len(self._USUL_SCHOOLS),
                "schools_filled": filled,
                "zero_schools_documented": zeros,
                "scope": "أمهات أصول الفقه عبر المدارس الأربع: المتكلمون والشافعية، الفقهاء والحنفية، الحنابلة، والمالكية والظاهرية والمقاصد",
            },
            "note": "جُمعت أمهات المدارس الأصولية الأربع في ضربة واحدة (الرسالة، البرهان، المستصفى، المحصول، الإحكام للآمدي، البحر المحيط، الإبهاج، الفصول للجصاص، أصول السرخسي، كشف الأسرار، العدة، التمهيد، روضة الناظر، شرح الكوكب المنير، الإحكام لابن حزم، الموافقات، إرشاد الفحول). افتح الفصول الكاملة عند الحاجة بـ read_pages_batch(scope='section') وخرّج الأدلة الحديثية بـ hadith_dossier(texts=[...]).",
        }

    # ── الدوسيهات المتقدمة الشاملة للفنون الستة (1.10.975) ──
    _AQEEDAH_SCHOOLS = {
        "السلف_وأصول_السنة": [
            4199,  # التوحيد لمحمد بن عبد الوهاب
            1639,  # فتح المجيد شرح كتاب التوحيد
            1638,  # تيسير العزيز الحميد
            2970,  # شرح العقيدة الطحاوية - ط الرسالة [PDF]
            5479,  # العقيدة الواسطية لابن تيمية
            3483,  # خلق أفعال العباد للبخاري [PDF]
            3276,  # شرح أصول اعتقاد أهل السنة والجماعة للالكائي
            4791,  # الشريعة للآجري
            305,   # السنة لعبد الله بن أحمد
            995,   # السنة لأبي بكر الخلال [PDF]
            2892,  # الإبانة الكبرى لابن بطة [PDF]
            3072,  # شرح السنة للبربهاري
            1154,  # الإيمان لأبي عبيد [PDF]
            2704,  # الإيمان لابن تيمية
            5613,  # معارج القبول لحافظ حكمي
            2971,  # لوامع الأنوار البهية للسفاريني
        ],
        "الأسماء_والصفات": [
            5947,  # التدمرية لابن تيمية
            5542,  # الفتوى الحموية الكبرى لابن تيمية
            273,   # جواب الاعتراضات المصرية على الفتيا الحموية [PDF]
            589,   # التوحيد لابن منده [PDF]
            4769,  # التوحيد لابن خزيمة
            2233,  # النعوت (الأسماء والصفات) للنسائي
            3316,  # الأسماء والصفات للبيهقي
            4209,  # الصفات للدارقطني
            2246,  # العلو للعلي الغفار للذهبي
            5560,  # اجتماع الجيوش الإسلامية - ط عطاءات العلم [PDF]
            5200,  # نونية ابن القيم الكافية الشافية - ط عطاءات العلم [PDF]
            935,   # شرح القواعد المثلى [PDF]
            2238,  # منهج ودراسات لآيات الأسماء والصفات للشنقيطي
        ],
        "الردود_على_الطوائف": [
            4780,  # الرد على الجهمية للدارمي - ت البدر [PDF]
            3129,  # نقض الدارمي على المريسي
            2750,  # الرد على الجهمية والزنادقة للإمام أحمد
            5684,  # درء تعارض العقل والنقل لابن تيمية (الفلاسفة والأشاعرة والمعتزلة)
            1661,  # بيان تلبيس الجهمية لابن تيمية
            2753,  # الرد على المنطقيين لابن تيمية
            285,   # الانتصار لأهل الأثر (نقض المنطق) لابن تيمية [PDF]
            863,   # منهاج السنة النبوية لابن تيمية (الرافضة والقدرية)
            161,   # الجواب الصحيح لمن بدل دين المسيح لابن تيمية
            175,   # الصواعق المرسلة لابن القيم - ط عطاءات العلم [PDF]
            196,   # شفاء العليل في القضاء والقدر - ط عطاءات العلم [PDF]
            2596,  # الانتصار في الرد على المعتزلة القدرية للعمراني [PDF]
            5536,  # الاستغاثة في الرد على البكري لابن تيمية
            4339,  # اقتضاء الصراط المستقيم لابن تيمية
            4000,  # تهافت الفلاسفة للغزالي
            2561,  # مجموع الفتاوى لابن تيمية [PDF]
        ],
        "الملل_والنحل_والفرق": [
            1755,  # مقالات الإسلاميين للأشعري
            2273,  # الفصل في الملل والأهواء والنحل لابن حزم
            4398,  # الملل والنحل للشهرستاني
            2272,  # الفرق بين الفرق للبغدادي
            2217,  # التبصير في الدين للإسفراييني
            847,   # الإبانة عن أصول الديانة - ت العصيمي [PDF]
            2212,  # التوحيد للماتريدي
        ],
        "شروح_أحاديث_العقائد_وتخريجاتها": [
            1455,  # فتح الباري بشرح البخاري (كتاب الإيمان والتوحيد) [PDF]
            1473,  # شرح النووي على مسلم (كتاب الإيمان)
            815,   # شرح كتاب التوحيد من صحيح البخاري لابن باز [PDF]
            4452,  # السنة لابن أبي عاصم ومعها ظلال الجنة للألباني
            4769,  # التوحيد لابن خزيمة
            589,   # التوحيد لابن منده [PDF]
            3276,  # شرح أصول اعتقاد أهل السنة والجماعة للالكائي
            4791,  # الشريعة للآجري
            222,   # التمهيد لابن عبد البر [PDF]
        ],
    }

    _QAWAID_SCHOOLS = {
        "الأشباه_والنظائر_والشافعية_والحنفية": [
            5832,  # الأشباه والنظائر للسيوطي [PDF]
            1453,  # الأشباه والنظائر لابن نجيم [PDF]
            3090,  # الأشباه والنظائر للسبكي [PDF]
            5757,  # المنثور في القواعد الفقهية للزركشي [PDF]
            2190,  # شرح القواعد الفقهية للزرقا [PDF]
            3075,  # قواعد الأحكام في مصالح الأنام للعز بن عبد السلام
            5754,  # غمز عيون البصائر للحموي
        ],
        "المالكية_والحنابلة_والفروق": [
            28,    # قواعد ابن رجب - ط ركائز [PDF]
            5466,  # قواعد ابن رجب - ت مشهور
            8304,  # إيضاح المسالك إلى قواعد الإمام مالك - ت الغرياني [PDF]
            5526,  # شرح المنهج المنتخب إلى قواعد المذهب للمنجور
            1622,  # الفروق للقرافي (أنوار البروق)
            5545,  # الفروق للسامري
            5604,  # الفروق الفقهية للدمشقي
        ],
        "تخريج_الفروع_على_الأصول": [
            2177,  # تخريج الفروع على الأصول للزنجاني
            8433,  # مفتاح الوصول إلى بناء الفروع على الأصول للتلمساني
            2174,  # التمهيد في تخريج الفروع على الأصول للإسنوي
            3019,  # القواعد والفوائد الأصولية لابن اللحام
        ],
        "المقاصد_والموسوعات": [
            5423,  # إعلام الموقعين عن رب العالمين - ت مشهور [PDF]
            2984,  # الوجيز في إيضاح قواعد الفقه الكلية [PDF]
            4281,  # الموافقات للشاطبي
            5833,  # الاعتصام للشاطبي
            5439,  # شفاء الغليل للغزالي
            5059,  # الإحكام في تمييز الفتاوى عن الأحكام للقرافي
            5296,  # مقاصد الشريعة الإسلامية لابن عاشور
            5172,  # موسوعة القواعد الفقهية للبورنو
        ],
    }

    _TAFSIR_SCHOOLS = {
        "المأثور_والرواية": [
            2839,  # تفسير الطبري جامع البيان - ت التركي
            2994,  # تفسير ابن كثير - ت السلامة [PDF]
            36,    # تفسير البغوي - ط طيبة
            3111,  # تفسير ابن أبي حاتم
            4724,  # الدر المنثور في التفسير بالمأثور للسيوطي
            5866,  # تفسير عبد الرزاق
            5921,  # تفسير ابن المنذر
            5564,  # الكشف والبيان للثعلبي
        ],
        "اللغوي_والبلاغي_والإعرابي": [
            6083,  # البحر المحيط في التفسير لأبي حيان الأندلسي
            3514,  # التحرير والتنوير لابن عاشور [PDF]
            6111,  # الكشاف للزمخشري
            6116,  # المحرر الوجيز لابن عطية [PDF]
            3225,  # الدر المصون في علوم الكتاب المكنون للسمين الحلبي
            6079,  # إعراب القرآن للنحاس
            6117,  # معاني القرآن للفراء
            858,   # معاني القرآن وإعرابه للزجاج
            5977,  # روح المعاني للألوسي [PDF]
            1273,  # إرشاد العقل السليم لأبي السعود
            3253,  # نظم الدرر في تناسب الآيات والسور للبقاعي [PDF]
        ],
        "التحليلي_والاستنباطي_وعلوم_القرآن": [
            6118,  # مفاتيح الغيب للرازي
            6104,  # زاد المسير لابن الجوزي
            2967,  # النكت والعيون للماوردي
            6868,  # التسهيل لعلوم التنزيل لابن جزي [PDF]
            4282,  # البرهان في علوم القرآن للزركشي
            4352,  # الإتقان في علوم القرآن للسيوطي
        ],
        "آيات_الأحكام_والترجيح": [
            5614,  # الجامع لأحكام القرآن للقرطبي [PDF]
            1306,  # أحكام القرآن لابن العربي
            6074,  # أحكام القرآن للجصاص ت قمحاوي
            6075,  # أحكام القرآن للكيا الهراسي
            1690,  # أحكام القرآن للشافعي - جمع البيهقي
            8301,  # أحكام القرآن لابن الفرس
            1234,  # الإكليل في استنباط التنزيل للسيوطي
            5606,  # أضواء البيان - ط عطاءات العلم [PDF]
            37,    # تفسير السعدي = تيسير الكريم الرحمن [PDF]
            6107,  # فتح القدير للشوكاني
            2603,  # أحكام القرآن للجصاص
            4824,  # الناسخ والمنسوخ للنحاس
            1617,  # نواسخ القرآن لابن الجوزي
        ],
    }

    _HADITH_SCIENCES_SCHOOLS = {
        "شروح_الحديث": [
            1455,  # فتح الباري بشرح البخاري - ط السلفية [PDF]
            1946,  # عمدة القاري شرح صحيح البخاري للعيني
            5822,  # إرشاد الساري لشرح صحيح البخاري للقسطلاني [PDF]
            1473,  # شرح النووي على مسلم
            8196,  # إكمال المعلم بفوائد مسلم للقاضي عياض
            8284,  # المفهم لما أشكل من تلخيص كتاب مسلم للقرطبي
            222,   # التمهيد لابن عبد البر - ت بشار [PDF]
            1478,  # الاستذكار لابن عبد البر
            1948,  # عون المعبود وحاشية ابن القيم
            5801,  # تحفة الأحوذي للمباركفوري
            1068,  # شرح سنن ابن ماجه لمغلطاي [PDF]
            2870,  # مرقاة المفاتيح شرح مشكاة المصابيح
            5920,  # شرح مشكل الآثار للطحاوي
            1368,  # شرح معاني الآثار للطحاوي
        ],
        "التخريج_والعلل_والزوائد": [
            1389,  # التلخيص الحبير لابن حجر
            4276,  # نصب الراية للزيلعي
            2025,  # البدر المنير لابن الملقن
            5927,  # إرواء الغليل للألباني
            3241,  # علل الدارقطني
            1207,  # العلل لابن أبي حاتم [PDF]
            1636,  # العلل ومعرفة الرجال للإمام أحمد
            56,    # مجمع الزوائد ومنبع الفوائد للهيثمي
            5970,  # المطالب العالية بزوائد المسانيد الثمانية لابن حجر
        ],
        "أحاديث_الأحكام": [
            1113,  # نيل الأوطار شرح منتقى الأخبار للشوكاني [PDF]
            1001,  # سبل السلام شرح بلوغ المرام للصنعاني [PDF]
            1452,  # إحكام الأحكام شرح عمدة الأحكام لابن دقيق العيد
            3998,  # طرح التثريب للعراقي
            5353,  # كشف اللثام شرح عمدة الأحكام للسفاريني [PDF]
            519,   # عمدة الأحكام للمقدسي [PDF]
            1003,  # المحرر في الحديث لابن عبد الهادي [PDF]
            665,   # منحة العلام في شرح بلوغ المرام [PDF]
        ],
        "الأطراف_والجوامع": [
            4255,  # تحفة الأشراف بمعرفة الأطراف للمزي [PDF]
            6238,  # إتحاف المهرة لابن حجر [PDF]
            6194,  # جامع الأصول لابن الأثير
            7346,  # جمع الفوائد للروداني
            1654,  # كنز العمال للمتقي الهندي [PDF]
        ],
        "المصطلح_والجرح_والتعديل": [
            5989,  # مقدمة ابن الصلاح (معرفة أنواع علوم الحديث)
            2958,  # النكت على كتاب ابن الصلاح لابن حجر
            2718,  # التقييد والإيضاح شرح مقدمة ابن الصلاح للعراقي
            2038,  # فتح المغيث بشرح ألفية الحديث للسخاوي
            3345,  # تدريب الراوي للسيوطي
            296,   # نزهة النظر في توضيح نخبة الفكر لابن حجر [PDF]
            4808,  # الكفاية في علم الرواية للخطيب البغدادي [PDF]
            3420,  # شرح علل الترمذي لابن رجب
            1716,  # تهذيب الكمال في أسماء الرجال للمزي
            1163,  # تهذيب التهذيب لابن حجر [PDF]
            3076,  # تقريب التهذيب لابن حجر
            1465,  # ميزان الاعتدال للذهبي
            7289,  # لسان الميزان لابن حجر [PDF]
            1615,  # الجرح والتعديل لابن أبي حاتم
            4609,  # الكامل في ضعفاء الرجال لابن عدي
            108,   # التاريخ الكبير للبخاري
        ],
    }

    _LUGHA_SCHOOLS = {
        "الأصول_الأربعة_للأدب_واللغة": [
            6248,  # أدب الكاتب لابن قتيبة (الأصل الأول)
            1395,  # شرح أدب الكاتب للجواليقي
            3008,  # الكامل في اللغة والأدب للمبرد (الأصل الثاني)
            3868,  # البيان والتبيين للجاحظ (الأصل الثالث)
            3270,  # أمالي القالي (الأصل الرابع — النوادر والأمالي)
            5102,  # البارع في اللغة لأبي علي القالي [PDF]
        ],
        "البلاغة_والبيان_والبديع_والنقد": [
            4455,  # دلائل الإعجاز لعبد القاهر الجرجاني
            2878,  # أسرار البلاغة لعبد القاهر الجرجاني
            6356,  # مفتاح العلوم للسكاكي
            2611,  # الإيضاح في علوم البلاغة للقزويني
            3862,  # المثل السائر في أدب الكاتب والشاعر لابن الأثير
            6172,  # الصناعتين لأبي هلال العسكري
            3977,  # العمدة في محاسن الشعر لابن رشيق
            3124,  # خزانة الأدب وغاية الأرب لابن حجة الحموي (البديع)
            2458,  # معاهد التنصيص على شواهد التلخيص
            5006,  # الأطول شرح تلخيص مفتاح العلوم
        ],
        "النحو_والصرف_والتركيب": [
            6022,  # الكتاب لسيبويه
            5399,  # شرح كتاب سيبويه للسيرافي
            2463,  # المقتضب للمبرد
            2598,  # الأصول في النحو لابن السراج
            3638,  # الخصائص لابن جني
            4962,  # شرح المفصل لابن يعيش
            5736,  # شرح شافية ابن الحاجب للرضي الأستراباذي
            2467,  # مغني اللبيب عن كتب الأعاريب لابن هشام
            3598,  # شرح ابن عقيل على ألفية ابن مالك
            4362,  # شرح الأشموني لألفية ابن مالك
            2470,  # همع الهوامع للسيوطي
        ],
        "المعاجم_الكبرى_وفقه_اللغة": [
            1459,  # العين للخليل بن أحمد
            2503,  # تهذيب اللغة للأزهري
            6061,  # الصحاح تاج اللغة للجوهري
            5826,  # معجم مقاييس اللغة لابن فارس [PDF]
            3498,  # المحكم والمحيط الأعظم لابن سيده
            1462,  # لسان العرب لابن منظور
            2558,  # القاموس المحيط للفيروزآبادي
            2502,  # تاج العروس للزبيدي [PDF]
            4518,  # المصباح المنير للفيومي
            5737,  # أساس البلاغة للزمخشري [PDF]
            6119,  # المفردات في غريب القرآن للراغب
            6151,  # النهاية في غريب الحديث والأثر لابن الأثير
            4126,  # فقه اللغة وسر العربية للثعالبي
            3630,  # الصاحبي في فقه اللغة لابن فارس
            2449,  # المزهر في علوم اللغة للسيوطي
        ],
        "الدواوين_والمعلقات_والشروح_والشواهد": [
            4633,  # خزانة الأدب ولب لباب لسان العرب للبغدادي (موسوعة الشواهد)
            5398,  # شرح شواهد المغني للسيوطي
            4144,  # شرح المعلقات السبع للزوزني
            7551,  # شرح القصائد العشر للتبريزي
            2432,  # المفضليات للمفضل الضبي
            2433,  # الأصمعيات للأصمعي
            6320,  # شرح ديوان الحماسة للمرزوقي
            2434,  # شرح ديوان الحماسة للتبريزي
            725,   # شرح ديوان المتنبي للواحدي
            2435,  # شرح ديوان المتنبي للعكبري
            6486,  # ديوان امرئ القيس
            6174,  # العقد الفريد لابن عبد ربه
            6175,  # عيون الأخبار لابن قتيبة
            3394,  # صبح الأعشى في صناعة الإنشا للقلقشندي
        ],
    }

    _TARIKH_SCHOOLS = {
        "المقدمات_وأصول_التاريخ": [
            4569,  # تاريخ ابن خلدون (ومقدمته في أصول التاريخ والعمران)
            32,    # الإعلان بالتوبيخ لمن ذم أهل التوريخ للسخاوي [PDF]
            7456,  # رحلة ابن خلدون
        ],
        "الحوليات_والتواريخ_والسيرة": [
            3519,  # تاريخ الطبري (تاريخ الرسل والملوك)
            1785,  # البداية والنهاية لابن كثير - ت التركي [PDF]
            5827,  # الكامل في التاريخ لابن الأثير
            4577,  # تاريخ الإسلام للذهبي - ت تدمري [PDF]
            4584,  # المنتظم في تاريخ الملوك والأمم لابن الجوزي
            2310,  # تاريخ خليفة بن خياط
            6180,  # سيرة ابن هشام - ت السقا [PDF]
            2408,  # الروض الأنف في شرح سيرة ابن هشام للسهيلي [PDF]
            4545,  # فتوح البلدان للبلاذري
            1230,  # أنساب الأشراف للبلاذري [PDF]
            707,   # تاريخ بغداد للخطيب البغدادي [PDF]
            66,    # تاريخ دمشق لابن عساكر [PDF]
            4578,  # شذرات الذهب لابن العماد
            4411,  # النجوم الزاهرة لابن تغري بردي
            2340,  # السلوك لمعرفة دول الملوك للمقريزي
            6745,  # بدائع الزهور في وقائع الدهور لابن إياس [PDF]
            4617,  # المختصر في أخبار البشر لأبي الفداء
        ],
        "التراجم_والطبقات": [
            137,   # الطبقات الكبرى لابن سعد - ط الخانجي [PDF]
            3974,  # سير أعلام النبلاء للذهبي - ط الرسالة [PDF]
            3506,  # الإصابة في تمييز الصحابة لابن حجر [PDF]
            1341,  # الاستيعاب في معرفة الأصحاب لابن عبد البر [PDF]
            1021,  # أسد الغابة في معرفة الصحابة لابن الأثير [PDF]
            3827,  # حلية الأولياء وطبقات الأصفياء لأبي نعيم
            927,   # وفيات الأعيان لابن خلكان
            2348,  # الوافي بالوفيات للصفدي
            4560,  # الأعلام للزركلي
            2372,  # طبقات الشافعية الكبرى للسبكي
            1353,  # طبقات الحنابلة لابن أبي يعلى [PDF]
            980,   # ذيل طبقات الحنابلة لابن رجب [PDF]
            1072,  # الجواهر المضية في طبقات الحنفية [PDF]
            2368,  # الديباج المذهب في أعيان المالكية لابن فرحون
        ],
        "نقد_التاريخ_ومروياته_والإخباريين": [
            2957,  # العواصم من القواصم لابن العربي
            8382,  # صحيح وضعيف تاريخ الطبري للبرزنجي [PDF]
            863,   # منهاج السنة النبوية لابن تيمية
            1465,  # ميزان الاعتدال للذهبي
            7289,  # لسان الميزان لابن حجر [PDF]
            1716,  # تهذيب الكمال للمزي
            1163,  # تهذيب التهذيب لابن حجر [PDF]
            4609,  # الكامل في ضعفاء الرجال لابن عدي
            4797,  # الضعفاء الكبير للعقيلي
            3796,  # الجامع لكتب الضعفاء والمتروكين [PDF]
            96,    # تاريخ ابن معين
            1615,  # الجرح والتعديل لابن أبي حاتم
        ],
    }

    # ── دوسيه الأبحاث المعاصرة والنوازل والقرارات المجمعية (1.10.976) ──
    # أربعة محاور معاصرة (المجامع والهيئات الشرعية، الاقتصاد والمالية، الطب والحيويات، المؤلفات المتخصصة والأبحاث العلمية)
    # تُدمج مع طبقات المقارنة المذهبية والتخريجات الأصولية والقواعدية من دوسيه الفقه (fiqh_dossier)
    _NAWAZIL_SCHOOLS = {
        "قرارات_المجامع_والهيئات_الشرعية": [
            2973,  # مجلة مجمع الفقه الإسلامي (أبحاث وقرارات وتوصيات المجمع الفقهي الدولي)
            5848,  # أبحاث هيئة كبار العلماء [PDF]
            2986,  # فتاوى اللجنة الدائمة للبحوث العلمية والإفتاء - المجموعة الأولى
            5857,  # فتاوى اللجنة الدائمة للبحوث العلمية والإفتاء - المجموعة الثانية
            2961,  # مجلة البحوث الإسلامية (هيئة كبار العلماء والإفتاء)
            7926,  # المجامع الفقهية وأثرها في الاجتهاد المعاصر
            412,   # فتاوى دار الإفتاء المصرية
            639,   # الدرر البهية من الفتاوى الكويتية
            1472,  # فتاوى إسلامية
            6485,  # فتاوى الشبكة الإسلامية
        ],
        "الأبحاث_الاقتصادية_والمعاملات_المالية": [
            5130,  # المعاملات المالية أصالة ومعاصرة لدبيان الدبيان [PDF]
            1022,  # فقه الهندسة المالية الإسلامية لمرضي العنزي [PDF]
            1445,  # أحكام عقود التمويل في الفقه الإسلامي لعبد الله المعيدي [PDF]
            1065,  # الشامل في زكاة الأسهم واستثمار أموال الزكاة للمرزوقي [PDF]
            1124,  # ربط الديون والالتزامات الآجلة بالذهب أو الفضة أو بسلة من العملات للمرزوقي [PDF]
            1126,  # شركات العقد في الشرع الإسلامي للمرزوقي [PDF]
            1215,  # الاتجار في العملات عبر وسائل الاتصال الحديثة للمرزوقي [PDF]
            6784,  # تغير الأجل وأثره في الديون لمرضي العنزي [PDF]
            443,   # جواب الاستفتاء عن حقيقة الربا - آثار المعلمي [PDF]
            540,   # القواعد والضوابط الفقهية في الضمان المالي للهاجري [PDF]
            1360,  # بحوث في قضايا فقهية معاصرة لمحمد تقي العثماني
            1417,  # الفتاوى الاقتصادية
            1269,  # يسألونك عن المعاملات المالية المعاصرة لحسام الدين عفانة
            4521,  # عقود التأمين حقيقتها وحكمها لحمد الحماد
            4552,  # شرعية المعاملات التي تقوم بها البنوك الإسلامية المعاصرة
            5427,  # التورق المصرفي لرياض آل رشود
            5138,  # الأسهم - حكمها وآثارها لصالح السلطان
            7349,  # أحكام الاكتتاب في الشركات المساهمة لحسان السيف
            7370,  # زكاة الأسهم والسندات والورق النقدي لصالح السدلان
            4669,  # بيع المرابحة للآمر بالشراء لحسام الدين عفانة
            1744,  # بطاقة الائتمان لبكر أبو زيد
            7632,  # أنظمة الدفع الإلكتروني المعاصر غير الائتماني في الفقه الإسلامي
            7665,  # فقه المعاملات المعاصرة
            902,   # فقه المعاملات
            2609,  # فقه المعاملات لعبد العزيز عزام
            3325,  # فقه التاجر المسلم لحسام الدين عفانة
            1525,  # الاقتصاد الإسلامي
            3722,  # خصائص ومقومات الاقتصاد الإسلامي
            4312,  # الإسلام والتوازن الاقتصادي بين الأفراد والدول
            5743,  # الفتاوى الذهبية في بيع وشراء الذهب لابن عثيمين
        ],
        "الأبحاث_الطبية_والحيوية": [
            660,   # أثر تطور المعارف الطبية على تغير الفتوى والقضاء لحاتم الحاج [PDF]
            3951,  # أحكام الجراحة الطبية والآثار المترتبة عليها لمحمد المختار الشنقيطي
            5441,  # المفطرات الطبية المعاصرة دراسة فقهية طبية مقارنة للكندي
            5849,  # فتاوى الطب والمرضى
            836,   # الأحكام الشرعية المتعلقة بالوباء والطاعون والأوبئة المعاصرة [PDF]
            966,   # الأحكام الفقهية المتعلقة بالأجزاء الزائدة والمنفصلة والمبتورة
            7072,  # فتاوى عاجلة لمنسوبي الصحة لابن باز
            610,   # موسوعة صناعة الحلال [PDF]
            7115,  # رسالة في الدماء الطبيعية للنساء لابن عثيمين
            8476,  # ذوو الاحتياجات الخاصة في ضوء القرآن والسنة
            2973,  # مجلة مجمع الفقه الإسلامي (أبحاث وقرارات طبية: موت الدماغ، زرع الأعضاء، التلقيح، الجينوم)
            5848,  # أبحاث هيئة كبار العلماء (نقل الأعضاء، التشريح، القضايا الطبية) [PDF]
        ],
        "المؤلفات_المتخصصة_والأبحاث_العلمية": [
            364,   # الفقه الإسلامي وأدلته لوهبة الزحيلي [PDF]
            4278,  # الموسوعة الفقهية الكويتية [PDF]
            3931,  # فقه النوازل لبكر أبو زيد
            1576,  # بحوث لبعض النوازل الفقهية المعاصرة (30 جزءاً)
            4564,  # مجموع فتاوى ورسائل ابن عثيمين [PDF]
            3883,  # الشرح الممتع على زاد المستقنع لابن عثيمين [PDF]
            5710,  # مجموع فتاوى ومقالات متنوعة لابن باز
            2996,  # فتاوى ورسائل الشيخ محمد بن إبراهيم آل الشيخ
            1090,  # مجلة جامعة أم القرى لعلوم الشريعة واللغة العربية
            1788,  # مجلة الجامعة الإسلامية بالمدينة المنورة
            881,   # فقه النوازل في العبادات لخالد المشيقح
            5329,  # نوازل الزكاة لعبد الله الغفيلي
            6764,  # فقه الصيام ومستجداته المعاصرة لفضل مراد [PDF]
            8248,  # المقدمة في فقه العصر لفضل مراد
            5424,  # فقه النوازل للأقليات المسلمة لمحمد يسري إبراهيم
            5188,  # المسائل الفقهية المستجدة في النكاح مع بيان ما أخذ به القانون
            74,    # إبرام عقود النكاح عبر وسائل الاتصالات الحديثة
            288,   # مدونة أحكام الوقف الفقهية [PDF]
            740,   # الآراء الفقهية المعاصرة المحكوم عليها بالشذوذ في العبادات [PDF]
            7809,  # نتائج البحوث وخواتيم الكتب
            3560,  # التشريع الجنائي الإسلامي مقارنا بالقانون الوضعي لعبد القادر عودة
            3633,  # الجنايات في الفقه الإسلامي دراسة مقارنة بالقانون للشاذلي
            3087,  # أحكام الأحوال الشخصية في الشريعة الإسلامية لخلاف
            6037,  # نظام الإثبات في الفقه الإسلامي
            3078,  # مجموع فتاوى صالح الفوزان
            6239,  # موقع الإسلام سؤال وجواب
        ],
    }

    # جسر التكييف الفقهي التلقائي لربط المصطلحات المعاصرة بأصولها التراثية في دوسيه الفقه
    # كل قيمة عبارة عن قائمة عبارات فقهية تراثية قصيرة تُجرّب بالتتابع (لتجنّب AND الصارم لعدة مصطلحات في صفحة واحدة)
    _NAWAZIL_CLASSICAL_BRIDGES = (
        (("التأمين", "التامين"), ("الغرر القمار", "بيع الغرر", "الضمان الكفالة", "العاقلة")),
        (("بطاقة الائتمان", "البطاقات الائتمانية", "البطاقة الائتمانية"), ("الكفالة الضمان", "الحوالة الضمان", "القرض المنفعة")),
        (("التورق المصرفي", "التورق المنظم", "التورق"), ("بيع العينة", "التورق", "بيوع الآجال")),
        (("المرابحة للآمر", "المرابحة المصرفية", "المرابحة"), ("بيع المرابحة", "الوعد الملزم", "بيع ما لا يملك")),
        (("الأسهم", "الاسهم", "الشركات المساهمة", "الاكتتاب", "الصكوك"), ("الشركة المضاربة", "شركة العنان", "القراض")),
        (("العملات الرقمية", "العملات المشفرة", "البتكوين", "النقود الورقية", "التضخم", "ربط الديون"), ("بيع الصرف", "الفلوس القرض", "رخص السعر")),
        (("التوريق", "بيع الدين", "خصم الأوراق", "الكمبيالة"), ("بيع الدين", "الحوالة", "السفتجة")),
        (("الشرط الجزائي", "غرامة التأخير"), ("الشرط الجزائي", "بيع العربون", "الشرط في البيع")),
        (("الملكية الفكرية", "حقوق التأليف", "حقوق النشر", "الاسم التجاري"), ("المنافع الأموال", "الاعتياض عن الحقوق")),
        (("التجارة الإلكترونية", "الاتصالات الحديثة", "التعاقد الإلكتروني"), ("التعاقد بالكتابة", "مجلس العقد")),
        (("نقل الأعضاء", "زراعة الأعضاء", "زرع الأعضاء", "التبرع بالأعضاء"), ("التداوي الاضطرار", "كسر عظم الميت", "الانتفاع بآدمي")),
        (("موت الدماغ", "الموت الدماغي", "أجهزة الإنعاش"), ("علامات الموت", "التداوي المريض", "المحتضر")),
        (("التلقيح الصناعي", "أطفال الأنابيب", "الاستنساخ", "تأجير الأرحام"), ("إلحاق النسب", "الاستلحاق", "العزل الجنين")),
        (("الإجهاض", "إسقاط الجنين", "الجنين المشوه"), ("إسقاط الجنين", "الإجهاض", "غرة الجنين")),
        (("جراحة التجميل", "عمليات التجميل", "الجراحة الطبية"), ("تغيير خلق الله", "التداوي الجراحة", "الوشم والنمص")),
        (("المفطرات الطبية", "الإبر المغذية", "بخاخ الربو", "المنظار", "التخدير"), ("الحقنة الصائم", "السعوط المفطرات", "الواصل إلى الجوف")),
        (("الوباء", "كورونا", "الجائحة", "الحجر الصحي"), ("الطاعون الوباء", "وضع الجوائح")),
    )

    # كتب تأصيل التخريج والقواعد التطبيقية المضافة لشريحة التخريج المعاصر
    _NAWAZIL_TAKHRIJ_EXTRA_IDS = (
        5103,  # التخريج عند الفقهاء والأصوليين ليعقوب الباحسين [PDF]
        5864,  # القواعد الفقهية وتطبيقاتها في المذاهب الأربعة لمحمد الزحيلي [PDF]
        2190,  # شرح القواعد الفقهية لأحمد الزرقا [PDF]
        2984,  # الوجيز في إيضاح قواعد الفقه الكلية للبورنو [PDF]
        5172,  # موسوعة القواعد الفقهية للبورنو
        5296,  # مقاصد الشريعة الإسلامية لابن عاشور
    )

    def _dossier_by_schools(self, topic, schools_map, heading_cats, discipline, death_max=None, per_school=3):
        """محرك الدوسيه المتخصص المتوازي للعقيدة والقواعد والتفسير (1.10.965)."""
        import concurrent.futures as _cf

        cap = max(1, min(int(per_school or 3), 6))
        eff_topic = (topic or "").strip()
        _stop = {
            "في", "من", "على", "عن", "إلى", "الى", "مع", "ما", "هل", "حكم", "مسألة", "مسالة",
            "فصل", "القول", "بيان", "ذكر", "ثمرة", "الخلاف", "الأقوال", "الاقوال", "الأدلة", "الادلة",
            "العقيدة", "التفسير", "القواعد", "الفقهية", "بالتفصيل", "شرح", "تحرير", "موقف", "مذهب",
        }
        _toks = [w for w in eff_topic.split() if w.strip()]
        _core = [w for w in _toks if w not in _stop]
        relaxed_qs = []
        if 2 <= len(_core) < len(_toks):
            relaxed_qs.append(" ".join(_core))
            _toks = _core
        cur = list(_toks)
        while len(cur) > 2:
            cur = cur[:-1]
            qs = " ".join(cur)
            if qs not in relaxed_qs and qs != eff_topic:
                relaxed_qs.append(qs)
        if len(eff_topic.split()) >= 7 and relaxed_qs:
            eff_topic = relaxed_qs[0]

        def _fetch_school(school_name, book_ids):
            order_rank = {bid: i for i, bid in enumerate(book_ids)}
            picked, seen = [], set()
            mode_used = "phrase"

            def _absorb(hits):
                ranked = sorted(
                    LibraryIndex._prefer_pdf_editions(hits or []),
                    key=lambda h: (order_rank.get(int(h.get("book_id") or 0), 999), -(float(h.get("score") or 0))),
                )
                for h in ranked:
                    ek = self._edition_key(h)
                    if ek in seen:
                        continue
                    seen.add(ek)
                    picked.append(h)
                    if len(picked) >= cap:
                        return True
                return False

            r = self.search(eff_topic, mode="phrase", book_ids=book_ids,
                            death_max=death_max, limit=max(16, cap * 5))
            if not _absorb(r.get("results")):
                if len(picked) < cap:
                    rw = self.search(eff_topic, mode="words", book_ids=book_ids,
                                     death_max=death_max, limit=max(16, cap * 5))
                    if not picked and rw.get("results"):
                        mode_used = "words"
                    _absorb(rw.get("results"))
                for rq in relaxed_qs[:2]:
                    if len(picked) >= cap:
                        break
                    rr = self.search(rq, mode="words", book_ids=book_ids,
                                     death_max=death_max, limit=max(16, cap * 5))
                    if not picked and rr.get("results"):
                        mode_used = "words"
                    if _absorb(rr.get("results")):
                        break
            return school_name, mode_used, picked

        def _fetch_headings():
            h = self.search_headings(eff_topic, categories=heading_cats,
                                     death_max=death_max, limit=18)
            if not (h.get("results")) and relaxed_qs:
                h = self.search_headings(relaxed_qs[0], categories=heading_cats,
                                         death_max=death_max, limit=18)
            return h

        with _cf.ThreadPoolExecutor(max_workers=len(schools_map) + 1) as _ex:
            fut_heads = _ex.submit(_fetch_headings)
            fut_schools = [
                _ex.submit(_fetch_school, sname, bids)
                for sname, bids in schools_map.items()
            ]
            heads = fut_heads.result()
            schools_out = {}
            filled = 0
            zeros = []
            for fs in fut_schools:
                sname, mode_used, picked = fs.result()
                schools_out[sname] = {"mode": mode_used if picked else None, "hits": picked}
                if picked:
                    filled += 1
                else:
                    zeros.append(sname)

        return {
            "status": "ok",
            "discipline": discipline,
            "topic": topic,
            "death_max": death_max,
            "schools": schools_out,
            "headings": heads.get("results", []),
            "coverage": {
                "schools_total": len(schools_map),
                "schools_filled": filled,
                "zero_schools_documented": zeros,
                "headings": len(heads.get("results", [])),
            },
        }

    def dossier_aqeedah(self, topic, death_max=None, per_school=3):
        """دوسيه العقيدة والمذاهب والفرق عبر أمهات السلف والتحرير والمقالات (1.10.965)."""
        return self._dossier_by_schools(
            topic, self._AQEEDAH_SCHOOLS, ["العقيدة", "الفرق والردود"], "aqeedah",
            death_max=death_max, per_school=per_school,
        )

    def dossier_qawaid(self, topic, death_max=None, per_school=3):
        """دوسيه القواعد الفقهية والفروق والمقاصد عبر المذاهب (1.10.965)."""
        return self._dossier_by_schools(
            topic, self._QAWAID_SCHOOLS, ["علوم الفقه والقواعد الفقهية", "أصول الفقه"], "qawaid",
            death_max=death_max, per_school=per_school,
        )

    def dossier_tafsir(self, topic, death_max=None, per_school=3):
        """دوسيه التفسير الموضوعي وأقوال المفسرين واللغوي والبلاغي وآيات الأحكام (1.10.975)."""
        return self._dossier_by_schools(
            topic, self._TAFSIR_SCHOOLS, ["التفسير", "علوم القرآن وأصول التفسير"], "tafsir",
            death_max=death_max, per_school=per_school,
        )

    def dossier_hadith_sciences(self, topic, death_max=None, per_school=3):
        """دوسيه علوم الحديث المتقدم: الشروح، التخريج والعلل والزوائد، أحاديث الأحكام، الأطراف والجوامع، المصطلح والجرح والتعديل (1.10.975)."""
        return self._dossier_by_schools(
            topic, self._HADITH_SCIENCES_SCHOOLS,
            ["شروح الحديث", "التخريج والأطراف", "العلل والسؤالات", "علوم الحديث", "كتب السنة"],
            "hadith_sciences",
            death_max=death_max, per_school=per_school,
        )

    def dossier_lugha(self, topic, death_max=None, per_school=3):
        """دوسيه اللغة والأدب المتقدم: الأصول الأربعة، البلاغة والبيان والبديع، النحو والصرف، المعاجم الكبرى، الدواوين والمعلقات والشواهد (1.10.975)."""
        return self._dossier_by_schools(
            topic, self._LUGHA_SCHOOLS,
            ["اللغة", "الغريب والمعاجم ولغة الفقه", "النحو والصرف", "الأدب", "البلاغة"],
            "lugha",
            death_max=death_max, per_school=per_school,
        )

    # أمهات القراءات والتجويد ورسم المصحف والوقف والابتداء وعد الآي (1.15.13)
    _QIRAAT_SCHOOLS = {
        "أمهات_القراءات_والتوجيه": [
            5932,  # النشر في القراءات العشر لابن الجزري (ت 833)
            1879,  # السبعة في القراءات لابن مجاهد (ت 324)
            1878,  # التيسير في القراءات السبع للداني (ت 444)
            7175,  # الحجة للقراء السبعة لأبي علي الفارسي (ت 377)
            6227,  # الحجة في القراءات السبع لابن خالويه (ت 370)
            1880,  # حجة القراءات لأبي زرعة (ت 403)
            1156,  # الكشف عن وجوه القراءات السبع وعللها لمكي (ت 437)
            7228,  # المبسوط في القراءات العشر لابن مهران (ت 381)
            1870,  # إبراز المعاني شرح الشاطبية لأبي شامة (ت 665)
            7824,  # سراج القارئ المبتدي شرح الشاطبية لابن القاصح (ت 801)
            6727,  # لطائف الإشارات لفنون القراءات للقسطلاني (ت 923)
            3662,  # إتحاف فضلاء البشر في القراءات الأربعة عشر للدمياطي (ت 1117)
            676,   # المحتسب في تبيين وجوه شواذ القراءات لابن جني (ت 392)
            859,   # البدور الزاهرة في القراءات العشر المتواترة للنشار (ت 938)
        ],
        "التجويد_والأداء_والشروح": [
            2882,  # التمهيد في علم التجويد لابن الجزري (ت 833)
            3809,  # جمال القراء وكمال الإقراء للسخاوي (ت 643)
            6461,  # غيث النفع في القراءات السبع للصفاقسي (ت 1118)
            7752,  # الوافي في شرح الشاطبية لعبد الفتاح القاضي (ت 1403)
            52,    # البدور الزاهرة لعبد الفتاح القاضي (ت 1403)
            2569,  # غاية المريد في علم التجويد لعطية قابل نصر (ت 1424)
            3106,  # الهادي شرح طيبة النشر لمحيسن (ت 1422)
        ],
        "الرسم_والضبط_والوقف_والعد": [
            3986,  # المقنع في رسم مصاحف الأمصار للداني (ت 444)
            1887,  # المحكم في نقط المصاحف للداني (ت 444)
            1883,  # البيان في عد آي القرآن للداني (ت 444)
            6285,  # المكتفى في الوقف والابتدا للداني (ت 444)
            5077,  # إيضاح الوقف والابتداء لابن الأنباري (ت 328)
            5637,  # القطع والائتناف للنحاس (ت 338)
            2263,  # منار الهدى في بيان الوقف والابتدا للأشموني (ت 1100)
        ],
    }

    # أمهات البلدان والأماكن والخطط والرحلات التراثية (1.15.13)
    _BULDAN_SCHOOLS = {
        "معاجم_البلدان_والمواضع": [
            6159,  # معجم البلدان لياقوت الحموي (ت 626)
            4395,  # معجم ما استعجم للبكري (ت 487)
            970,   # الروض المعطار في خبر الأقطار للحميري (ت 900)
            4298,  # مراصد الاطلاع لابن عبد الحق (ت 739)
            116,   # الأماكن، ما اتفق لفظه وافترق مسماه للحازمي (ت 584)
            3458,  # آثار البلاد وأخبار العباد للقزويني (ت 682)
            3947,  # البلدان لليعقوبي (ت 293)
            4545,  # فتوح البلدان للبلاذري (ت 279)
        ],
        "الجغرافية_والمسالك_والممالك": [
            6155,  # أحسن التقاسيم في معرفة الأقاليم للمقدسي (ت 380)
            6184,  # المسالك والممالك للبكري (ت 487)
            4394,  # المسالك والممالك لابن خرداذبة (ت 280)
            4383,  # صورة الأرض لابن حوقل (ت 368)
            4389,  # نزهة المشتاق في اختراق الآفاق للإدريسي (ت 560)
            2461,  # الأعلاق النفيسة (ت 255)
        ],
        "خطط_الأمصار_والحرمين_والرحلات": [
            3453,  # أخبار مكة للأزرقي (ت 250)
            25,    # أخبار مكة للفاكهي (ت 272)
            4837,  # تاريخ المدينة لابن شبة (ت 262)
            6154,  # وفاء الوفاء بأخبار دار المصطفى للسمهودي (ت 911)
            2976,  # شفاء الغرام بأخبار البلد الحرام للفاسي (ت 832)
            4328,  # المواعظ والاعتبار بذكر الخطط والآثار للمقريزي (ت 845)
            1406,  # فضائل بيت المقدس لابن الجوزي (ت 597)
            1448,  # الأنس الجليل بتاريخ القدس والخليل للعليمي (ت 928)
            4380,  # رحلة ابن بطوطة (ت 779)
            4102,  # رحلة ابن جبير (ت 614)
            7463,  # الإفادة والاعتبار بأرض مصر لعبد اللطيف البغدادي (ت 629)
        ],
    }

    # أمهات الرقائق والزهد والتزكية والآداب والأخلاق (1.15.13)
    _RAQAIQ_SCHOOLS = {
        "الزهد_والرقائق_المسندة": [
            4785,  # الزهد والرقائق لابن المبارك (ت 181)
            5717,  # الزهد لوكيع بن الجراح (ت 197)
            3003,  # الزهد لأحمد بن حنبل (ت 241)
            4784,  # الزهد لهناد بن السري (ت 243)
            2899,  # الزهد لأبي داود (ت 275)
            5718,  # ذم الدنيا لابن أبي الدنيا (ت 281)
            4639,  # محاسبة النفس لابن أبي الدنيا (ت 281)
            2938,  # الرقة والبكاء لابن أبي الدنيا (ت 281)
            3827,  # حلية الأولياء لأبي نعيم (ت 430)
            4437,  # صفة الصفوة لابن الجوزي (ت 597)
            3371,  # الرقة والبكاء لابن قدامة (ت 620)
            719,   # شعب الإيمان للبيهقي (ت 458)
        ],
        "التزكية_وأعمال_القلوب": [
            190,   # مدارج السالكين لابن القيم (ت 751)
            8118,  # الداء والدواء لابن القيم (ت 751)
            238,   # عدة الصابرين لابن القيم (ت 751)
            237,   # طريق الهجرتين لابن القيم (ت 751)
            201,   # الفوائد لابن القيم (ت 751)
            5491,  # الوابل الصيب لابن القيم (ت 751)
            2390,  # الاستقامة لابن تيمية (ت 728)
            2392,  # التحفة العراقية في الأعمال القلبية لابن تيمية (ت 728)
            5936,  # العبودية لابن تيمية (ت 728)
            1061,  # لطائف المعارف لابن رجب (ت 795)
            1765,  # جامع العلوم والحكم لابن رجب (ت 795)
            3404,  # إحياء علوم الدين للغزالي (ت 505)
            8115,  # مختصر منهاج القاصدين لابن قدامة المقدسي (ت 689)
            463,   # قوت القلوب لأبي طالب المكي (ت 386)
            3617,  # الرسالة القشيرية (ت 465)
            2415,  # مقاصد الرعاية لحقوق الله للعز بن عبد السلام (ت 660)
        ],
        "الآداب_الشرعية_والأخلاق_والأذكار": [
            4750,  # الأدب المفرد للبخاري (ت 256)
            5749,  # الآداب الشرعية والمنح المرعية لابن مفلح (ت 763)
            736,   # أدب الدنيا والدين للماوردي (ت 450)
            5911,  # جامع بيان العلم وفضله لابن عبد البر (ت 463)
            539,   # بهجة المجالس لابن عبد البر (ت 463)
            2454,  # روضة العقلاء ونزهة الفضلاء لابن حبان (ت 354)
            1187,  # أخلاق العلماء للآجري (ت 360)
            8579,  # تذكرة السامع والمتكلم لابن جماعة (ت 733)
            1557,  # التبيان في آداب حملة القرآن للنووي (ت 676)
            1637,  # رياض الصالحين للنووي (ت 676)
            4971,  # الأذكار للنووي (ت 676)
            6191,  # غذاء الألباب في شرح منظومة الآداب للسفاريني (ت 1188)
        ],
    }

    def dossier_qiraat(self, topic, death_max=None, per_school=3):
        """دوسيه القراءات والتجويد ورسم المصحف والوقف والابتداء وعد الآي (1.15.13)."""
        return self._dossier_by_schools(
            topic, self._QIRAAT_SCHOOLS,
            ["التجويد والقراءات", "علوم القرآن وأصول التفسير"],
            "qiraat",
            death_max=death_max, per_school=per_school,
        )

    def dossier_buldan(self, topic, death_max=None, per_school=3):
        """دوسيه البلدان والأماكن والخطط والرحلات والجغرافية التاريخية (1.15.13)."""
        return self._dossier_by_schools(
            topic, self._BULDAN_SCHOOLS,
            ["البلدان والرحلات", "التاريخ"],
            "buldan",
            death_max=death_max, per_school=per_school,
        )

    def dossier_raqaiq(self, topic, death_max=None, per_school=3):
        """دوسيه الرقائق والزهد وأعمال القلوب والآداب الشرعية والأخلاق (1.15.13)."""
        return self._dossier_by_schools(
            topic, self._RAQAIQ_SCHOOLS,
            ["الرقائق والآداب والأذكار", "كتب السنة"],
            "raqaiq",
            death_max=death_max, per_school=per_school,
        )

    def dossier_tarikh(self, topic, death_max=None, per_school=3):
        """دوسيه التاريخ والتراجم والطبقات ونقد التاريخ ومروياته: المقدمات، الحوليات والسيرة، التراجم والطبقات، نقد المرويات والإخباريين (1.10.975)."""
        return self._dossier_by_schools(
            topic, self._TARIKH_SCHOOLS,
            ["التاريخ", "السيرة النبوية", "التراجم والطبقات", "البلدان والرحلات"],
            "tarikh",
            death_max=death_max, per_school=per_school,
        )

    def dossier_nawazil(self, topic, death_max=None, per_school=3, classical_query=None):
        """دوسيه الأبحاث المعاصرة والنوازل والقرارات المجمعية مع طبقات مقارنة وتخريجات من دوسيه الفقه (1.10.976):
        يجمع في ضربة متوازية واحدة المحاور الأربعة المعاصرة (قرارات المجامع والهيئات الشرعية،
        الأبحاث الاقتصادية والمالية، الأبحاث الطبية والحيوية، والمؤلفات المتخصصة والأبحاث العلمية)
        مع جسر تأصيلي من دوسيه الفقه: طبقات المذاهب المقارنة (المتقدمون · المتوسطون · المتأخرون)
        وشريحة التخريج (كتب الخلاف العالي + القواعد الفقهية وتخريج الفروع على الأصول والمقاصد)."""
        import concurrent.futures as _cf

        cap = max(1, min(int(per_school or 3), 6))
        eff_topic = (topic or "").strip()
        if not eff_topic:
            return {"status": "error", "message": "empty topic"}

        _stop = {
            "في", "من", "على", "عن", "إلى", "الى", "مع", "ما", "هل", "حكم", "مسألة", "مسالة",
            "بحث", "أبحاث", "ابحاث", "معاصرة", "المعاصرة", "المعاصر", "فقه", "النوازل", "نازلة",
            "بالتفصيل", "شرح", "تحرير", "بيان", "ذكر", "دراسة", "فقهية", "شرعية", "قرارات", "المجامع",
        }

        def _build_relaxed(q_str):
            toks = [w for w in (q_str or "").split() if w.strip()]
            core = [w for w in toks if w not in _stop]
            rqs = []
            if 2 <= len(core) < len(toks):
                rqs.append(" ".join(core))
                toks = core
            cur = list(toks)
            while len(cur) > 2:
                cur = cur[:-1]
                qs = " ".join(cur)
                if qs not in rqs and qs != q_str:
                    rqs.append(qs)
            return rqs

        relaxed_qs = _build_relaxed(eff_topic)
        if len(eff_topic.split()) >= 7 and relaxed_qs:
            eff_topic = relaxed_qs[0]

        # تحديد استعلام التأصيل التراثي: المعطى صراحة أو تلقائيًا من جسر التكييف الفقهي عند الحاجة
        explicit_cl = (classical_query or "").strip()
        auto_bridges = ()
        for triggers, bridge_terms in self._NAWAZIL_CLASSICAL_BRIDGES:
            if any(tr in eff_topic for tr in triggers):
                auto_bridges = bridge_terms
                break
        cl_primary = explicit_cl or eff_topic
        cl_relaxed = _build_relaxed(cl_primary)
        cl_fallbacks = []
        if explicit_cl:
            # تجزئة الاستعلام الصريح إذا كان متعدد الكلمات (مثل "التورق بيع العينة" → "بيع العينة"، "التورق")
            _cl_toks = [w for w in explicit_cl.split() if len(w) >= 3]
            if len(_cl_toks) >= 3:
                for i in range(len(_cl_toks) - 1):
                    _pair = f"{_cl_toks[i]} {_cl_toks[i+1]}"
                    if _pair not in cl_fallbacks and _pair != cl_primary:
                        cl_fallbacks.append(_pair)
        for _bt in auto_bridges:
            if _bt not in cl_fallbacks and _bt != cl_primary:
                cl_fallbacks.append(_bt)
        if explicit_cl and eff_topic != explicit_cl and eff_topic not in cl_fallbacks:
            cl_fallbacks.append(eff_topic)
        for rq in cl_relaxed[:2]:
            if rq not in cl_fallbacks and rq != cl_primary:
                cl_fallbacks.append(rq)
        if explicit_cl:
            for _tok in [w for w in explicit_cl.split() if len(w) >= 4]:
                if _tok not in cl_fallbacks and _tok != cl_primary:
                    cl_fallbacks.append(_tok)

        def _fetch_school(school_name, book_ids):
            order_rank = {bid: i for i, bid in enumerate(book_ids)}
            picked, seen = [], set()
            mode_used = "phrase"

            def _absorb(hits):
                ranked = sorted(
                    LibraryIndex._prefer_pdf_editions(hits or []),
                    key=lambda h: (order_rank.get(int(h.get("book_id") or 0), 999), -(float(h.get("score") or 0))),
                )
                for h in ranked:
                    ek = self._edition_key(h)
                    if ek in seen:
                        continue
                    seen.add(ek)
                    picked.append(h)
                    if len(picked) >= cap:
                        return True
                return False

            _alive_n = (death_max is None)
            r = self.search(eff_topic, mode="phrase", book_ids=book_ids,
                            death_max=death_max, include_alive=_alive_n, limit=max(16, cap * 5))
            if not _absorb(r.get("results")):
                if len(picked) < cap:
                    rw = self.search(eff_topic, mode="words", book_ids=book_ids,
                                     death_max=death_max, include_alive=_alive_n, limit=max(16, cap * 5))
                    if not picked and rw.get("results"):
                        mode_used = "words"
                    _absorb(rw.get("results"))
                for rq in relaxed_qs[:2]:
                    if len(picked) >= cap:
                        break
                    rr = self.search(rq, mode="words", book_ids=book_ids,
                                     death_max=death_max, include_alive=_alive_n, limit=max(16, cap * 5))
                    if not picked and rr.get("results"):
                        mode_used = "words"
                    if _absorb(rr.get("results")):
                        break
            return school_name, mode_used, picked

        def _fetch_headings():
            cats = ["مسائل فقهية", "الفتاوى", "الفقه العام", "الجوامع"]
            h = self.search_headings(eff_topic, categories=cats,
                                     death_max=death_max, limit=18)
            if not (h.get("results")) and relaxed_qs:
                h = self.search_headings(relaxed_qs[0], categories=cats,
                                         death_max=death_max, limit=18)
            return h

        # ── شريحة الطبقات المقارنة من دوسيه الفقه (المذاهب الخمسة × المتقدمون/المتوسطون/المتأخرون) ──
        def _fetch_madhhab_layer(madhhab):
            auth_ids = list(self._authority_ids_for_madhhab(madhhab) or [])
            for _tname, _tbids in (getattr(LibraryIndex, "_MADHHAB_TIER_IDS", {}).get(madhhab) or ()):
                for _tb in _tbids:
                    if int(_tb) not in auth_ids:
                        auth_ids.append(int(_tb))
            if not auth_ids:
                return madhhab, []
            candidates, seen = [], set()

            def _absorb_m(hits):
                for h in LibraryIndex._prefer_pdf_editions(hits or []):
                    ek = self._edition_key(h)
                    if ek in seen:
                        continue
                    seen.add(ek)
                    try:
                        bid_i = int(h.get("book_id") or 0)
                    except Exception:
                        bid_i = 0
                    tier = LibraryIndex._book_tier_for_madhhab(madhhab, bid_i, h.get("author_death_hijri"))
                    if tier:
                        h["tier"] = tier
                    candidates.append(h)
                    if len(candidates) >= 8:
                        return True
                return False

            r = self.search(cl_primary, mode="phrase", book_ids=auth_ids, death_max=death_max, limit=12)
            _absorb_m(r.get("results"))
            if len(candidates) < 3:
                rw = self.search(cl_primary, mode="words", book_ids=auth_ids, death_max=death_max, limit=12)
                _absorb_m(rw.get("results"))
            if len(candidates) < 2:
                for fb in cl_fallbacks[:4]:
                    rf = self.search(fb, mode="words", book_ids=auth_ids, death_max=death_max, limit=12)
                    if _absorb_m(rf.get("results")) or len(candidates) >= 3:
                        break

            # انتقاء ممثّل من كل طبقة متاحة (المتقدمون → المتوسطون → المتأخرون) بحد أقصى 3 للمذهب
            picked, used_idx = [], set()
            for tname in ("المتقدمون", "المتوسطون", "المتأخرون"):
                for ci, h in enumerate(candidates):
                    if ci in used_idx:
                        continue
                    if h.get("tier") == tname:
                        picked.append(h)
                        used_idx.add(ci)
                        break
            for ci, h in enumerate(candidates):
                if len(picked) >= 3:
                    break
                if ci not in used_idx:
                    picked.append(h)
                    used_idx.add(ci)
            return madhhab, picked[:3]

        # ── شريحة الخلاف العالي والشروح من دوسيه الفقه ──
        def _fetch_khilaf():
            picked_ks, seen_ks = [], set()

            def _absorb_ks(hits):
                for h in LibraryIndex._prefer_pdf_editions(hits or []):
                    ek = self._edition_key(h)
                    if ek in seen_ks:
                        continue
                    seen_ks.add(ek)
                    picked_ks.append(h)
                    if len(picked_ks) >= 6:
                        return True
                return False

            r = self.search(cl_primary, mode="phrase", book_ids=list(self._KHILAF_SHURUH_IDS), death_max=death_max, limit=16)
            _absorb_ks(r.get("results"))
            if len(picked_ks) < 3:
                rw = self.search(cl_primary, mode="words", book_ids=list(self._KHILAF_SHURUH_IDS), death_max=death_max, limit=16)
                _absorb_ks(rw.get("results"))
            if len(picked_ks) < 2:
                for fb in cl_fallbacks[:4]:
                    rf = self.search(fb, mode="words", book_ids=list(self._KHILAF_SHURUH_IDS), death_max=death_max, limit=16)
                    if _absorb_ks(rf.get("results")) or len(picked_ks) >= 3:
                        break
            return LibraryIndex._sort_khilaf_by_authority(picked_ks)[:4]

        # ── شريحة التخريج الفقهي والأصولي والمقاصدي والقواعد من دوسيه الفقه ──
        def _fetch_takhrij_qawaid():
            q_ids = list(self._QAWAID_USUL_MAQASID_IDS) + [
                b for b in self._NAWAZIL_TAKHRIJ_EXTRA_IDS if b not in self._QAWAID_USUL_MAQASID_IDS
            ]
            axis_by_bid = {}
            for ax_name, ax_bids in self._QAWAID_USUL_SUBAXES:
                for _b in ax_bids:
                    axis_by_bid[_b] = ax_name
            for _b in self._NAWAZIL_TAKHRIJ_EXTRA_IDS:
                axis_by_bid.setdefault(_b, "تأصيل التخريج والقواعد التطبيقية")

            cands, seen_q = [], set()

            def _absorb_q(hits):
                for h in LibraryIndex._prefer_pdf_editions(hits or []):
                    ek = self._edition_key(h)
                    if ek in seen_q:
                        continue
                    seen_q.add(ek)
                    try:
                        bid_i = int(h.get("book_id") or 0)
                    except Exception:
                        bid_i = 0
                    h["sub_axis"] = axis_by_bid.get(bid_i, "القواعد والأصول والتخريج")
                    cands.append(h)
                    if len(cands) >= 12:
                        return True
                return False

            r = self.search(cl_primary, mode="phrase", book_ids=q_ids, death_max=death_max, limit=20)
            _absorb_q(r.get("results"))
            if len(cands) < 4:
                rw = self.search(cl_primary, mode="words", book_ids=q_ids, death_max=death_max, limit=20)
                _absorb_q(rw.get("results"))
            if len(cands) < 3:
                for fb in cl_fallbacks[:4]:
                    rf = self.search(fb, mode="words", book_ids=q_ids, death_max=death_max, limit=20)
                    if _absorb_q(rf.get("results")) or len(cands) >= 5:
                        break

            # تمثيل متوازن عبر المحاور الفرعية (تخريج الفروع، القواعد، المقاصد، الأصول، التأصيل التطبيقي)
            picked, used_i = [], set()
            for ax_target in (
                "تخريج الفروع على الأصول",
                "تأصيل التخريج والقواعد التطبيقية",
                "القواعد الفقهية والفروق والأشباه",
                "المقاصد والتعليل والفتوى",
                "أمهات أصول الفقه",
            ):
                for ci, h in enumerate(cands):
                    if ci in used_i:
                        continue
                    if h.get("sub_axis") == ax_target:
                        picked.append(h)
                        used_i.add(ci)
                        break
            for ci, h in enumerate(cands):
                if len(picked) >= 5:
                    break
                if ci not in used_i:
                    picked.append(h)
                    used_i.add(ci)
            return picked[:5]

        madhhab_list = list(self._MADHHAB_CATS.keys())
        with _cf.ThreadPoolExecutor(max_workers=len(self._NAWAZIL_SCHOOLS) + len(madhhab_list) + 3) as _ex:
            fut_heads = _ex.submit(_fetch_headings)
            fut_schools = [
                _ex.submit(_fetch_school, sname, bids)
                for sname, bids in self._NAWAZIL_SCHOOLS.items()
            ]
            fut_madhahib = [
                _ex.submit(_fetch_madhhab_layer, m)
                for m in madhhab_list
            ]
            fut_khilaf = _ex.submit(_fetch_khilaf)
            fut_qawaid = _ex.submit(_fetch_takhrij_qawaid)

            heads = fut_heads.result()
            schools_out = {}
            filled = 0
            zeros = []
            for fs in fut_schools:
                sname, mode_used, picked = fs.result()
                schools_out[sname] = {"mode": mode_used if picked else None, "hits": picked}
                if picked:
                    filled += 1
                else:
                    zeros.append(sname)

            fiqh_comparative_layers = {}
            madhahib_filled = 0
            for fm in fut_madhahib:
                m_name, m_hits = fm.result()
                fiqh_comparative_layers[m_name] = m_hits
                if m_hits:
                    madhahib_filled += 1

            khilaf_rows = fut_khilaf.result()
            qawaid_rows = fut_qawaid.result()

        return {
            "status": "ok",
            "discipline": "nawazil",
            "topic": topic,
            "classical_query_used": explicit_cl or (f"{eff_topic} [+ جسر: {' · '.join(auto_bridges)}]" if auto_bridges else eff_topic),
            "death_max": death_max,
            "schools": schools_out,
            "fiqh_comparative_layers": fiqh_comparative_layers,
            "fiqh_takhrij": {
                "khilaf_and_shuruh": khilaf_rows,
                "qawaid_usul_maqasid": qawaid_rows,
            },
            "headings": heads.get("results", []),
            "coverage": {
                "schools_total": len(self._NAWAZIL_SCHOOLS),
                "schools_filled": filled,
                "zero_schools_documented": zeros,
                "fiqh_madhahib_compared": madhahib_filled,
                "fiqh_khilaf_hits": len(khilaf_rows),
                "fiqh_takhrij_qawaid_hits": len(qawaid_rows),
                "headings": len(heads.get("results", [])),
            },
            "note": (
                "دوسيه الأبحاث المعاصرة والنوازل: يجمع المحاور الأربعة المعاصرة (قرارات المجامع والهيئات الشرعية، "
                "الأبحاث الاقتصادية والمالية، الأبحاث الطبية والحيوية، المؤلفات المتخصصة والأبحاث العلمية) "
                "مع طبقات مقارنة مذهبية من دوسيه الفقه (fiqh_comparative_layers: المتقدمون · المتوسطون · المتأخرون) "
                "وشريحة التخريج الفقهي والأصولي والمقاصدي (fiqh_takhrij: khilaf_and_shuruh + qawaid_usul_maqasid)."
            ),
        }

    # ---------- فهرس الآيات (يقرأ ayah_index.db) ----------
    def ayah_loci(self, surah, ayah, kind="all", limit=40, death_max=None):
        """مواضع آية في التفاسير مرتبة بوفاة المفسر، واستشهاداتها في المكتبة."""
        db_path = os.path.join(self.fts_dir, "ayah_index.db")
        if not os.path.exists(db_path):
            return {"status": "unavailable", "message": "فهرس الآيات يُبنى أو غير موجود بعد."}
        try:
            con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            q = "SELECT book_id, page_id, part, page_num, kind FROM ayah_loci WHERE surah=? AND ayah=?"
            args = [int(surah), int(ayah)]
            if kind == "tafsir":
                q += " AND kind IN ('tafsir','tafsir_incipit','tafsir_seq','tafsir_ctx')"
            elif kind == "citation":
                q += " AND kind='citation'"
            rows = con.execute(q, args).fetchall()
            total_tafsir_books = con.execute(
                "SELECT count(DISTINCT book_id) FROM ayah_loci WHERE surah=? AND ayah=? AND kind IN ('tafsir','tafsir_incipit','tafsir_seq','tafsir_ctx')",
                (int(surah), int(ayah))).fetchone()[0]
            con.close()
        except Exception as exc:
            return {"status": "error", "message": f"تعذر فهرس الآيات: {exc}"}
        out, seen_pg = [], set()
        for bid, pid, part, pnum, k in rows:
            if death_max is not None and not self._passes(bid, death_max, None, None, False):
                continue
            pk = (bid, part, pnum, k)
            if pk in seen_pg:
                continue
            seen_pg.add(pk)
            m = self.meta.get(bid, {})
            out.append({"book_id": bid, "title": m.get("title"), "author": m.get("author"),
                        "author_death_hijri": m.get("death"), "category": m.get("category"),
                        "part": part, "page_num": pnum, "page_id": pid, "kind": k})
        _krank = {"tafsir": 0, "tafsir_incipit": 1, "tafsir_seq": 1, "tafsir_ctx": 2, "citation": 3}
        out.sort(key=lambda h: (_krank.get(h["kind"], 1), h["author_death_hijri"] if h["author_death_hijri"] and h["author_death_hijri"] != 99999 else 99998))
        return {"status": "ok", "surah": int(surah), "ayah": int(ayah),
                "death_max": death_max,
                "loci": out[: int(limit or 40)],
                "coverage": {"total_loci": len(out) if death_max is not None else len(rows),
                             "tafsir_books_with_locus": len({h["book_id"] for h in out}) if death_max is not None else total_tafsir_books,
                             "tafsir_books_total": 273,
                             "note": "المواضع من مراسي ﴿﴾ (tafsir) ومن مطلع الآية في التفاسير الخالية منها (tafsir_incipit) ومن ملء تسلسلي بين مرساين (tafsir_seq)؛ وtafsir_ctx موضع سياقي لآية قصيرة أو مكررة اللفظ أُسند لصفحة أقرب مرسى في سورتها بلا مطابقة نصية — اقرأ الصفحة ولا تنقل منه كشاهد نصي."}}

    # ---------- نسب عبارة (أقدم القائلين) ----------
    def attestations(self, phrases, limit_works=12, death_max=None):
        """من قال هذه العبارة وأقدمهم: بحث عباري، طيّ طبعات، ترتيب بالوفيات."""
        phrases = [p for p in (phrases or []) if p and str(p).strip()][:4]
        if not phrases:
            return {"status": "error", "message": "empty phrases"}
        works, cent = {}, {}
        scanned_books = set()
        for ph in phrases:
            r = self.search(ph, mode="phrase", death_max=death_max, limit=240)
            for h in r.get("results", []):
                scanned_books.add(h["book_id"])
                key = self._edition_key(h)
                d = h.get("author_death_hijri")
                cur = works.get(key)
                if cur is None or (d or 99999) < (cur["author_death_hijri"] or 99999):
                    works[key] = h
                c = ((d - 1) // 100 + 1) if d and d != 99999 else None
                cent[c] = cent.get(c, 0) + 1
        ordered = sorted(works.values(),
                           key=lambda h: (h["author_death_hijri"] if h["author_death_hijri"] and h["author_death_hijri"] != 99999 else 99998))
        # مقدمات المحققين ودراسات الطبعات ليست من متن المؤلف: تُستبعد من «الأقدم» حتى لا تُنسب عبارة حديثة الصياغة لصاحب الكتاب
        _front = ("مقدمة", "مدخل", "تمهيد", "تقديم", "دراسة")
        body_first = [h for h in ordered if not any(w in str(h.get("part") or "") for w in _front)]
        front_n = len(ordered) - len(body_first)
        return {"status": "ok", "phrases": phrases, "death_max": death_max,
                "earliest": (body_first or ordered)[: int(limit_works or 12)],
                "coverage": {"works_found": len(ordered), "books_with_hits": len(scanned_books),
                             "front_matter_excluded_from_earliest": front_n,
                             "by_century": {str(k): v for k, v in sorted(cent.items(), key=lambda kv: (kv[0] is None, kv[0]))},
                             "note": "أقدم ما وُجد فيما أرجعه البحث العباري (٢٤٠ مرشحًا لكل صيغة)؛ ليس حصرًا كليًا، ومقدمات المحققين مستبعدة من الأقدمية."}}

    # ---------- مواضع حديث بأصناف كتب الحديث ----------
    _SAHIHAYN_IDS = [1228, 1481]  # صحيح البخاري ن عطاءات العلم + صحيح مسلم ت عبد الباقي (موحّدة كاملة المصوّر 1.10.951)

    def hadith_loci(self, text, limit=20, death_max=None):
        cats = [("أصول", ["كتب السنة"]), ("شروح", ["شروح الحديث"]),
                ("تخريج", ["التخريج والأطراف", "العلل والسؤالات الحديثية"])]
        groups, seen = {}, set()
        collapsed = 0
        identity = {}
        # تعريف الحديث من سلّم الأصول قبل أي بحث نصي في التصنيفات
        try:
            import hadith_takhrij as _ht
            tr = _ht.takhrij(text, META_DB, guides=True)
            identity = tr.get("identity") or {}
            ladder_rows = []
            for hit in (tr.get("found") or []):
                bid = hit.get("book_id")
                if bid and death_max is not None and not self._passes(int(bid), death_max, None, None, False):
                    continue
                m = self.meta.get(int(bid), {}) if bid else {}
                row = {
                    "book_id": bid, "title": hit.get("title") or m.get("title"),
                    "author": m.get("author"), "author_death_hijri": m.get("death"),
                    "part": hit.get("part"), "page_num": hit.get("page"),
                    "page_id": hit.get("page_id"), "from_ladder": True,
                    "number": hit.get("number"), "work": hit.get("work"),
                    "famous": hit.get("famous"), "tier": hit.get("tier"),
                    "snippet": hit.get("snippet") or "",
                }
                ladder_rows.append(row)
                seen.add((bid, hit.get("page")))
            if ladder_rows:
                groups["أصول"] = ladder_rows
        except Exception:
            identity = identity or {}

        # حصة إلزامية للصحيحين عبر FTS السريع: لا يغرق البخاري أو مسلم تحت المستخرجات والشروح
        # عندما يبحث المستخدم بصيغة وصفية أو اسم راوٍ (مثل «ابن بحينة سجود السهو» أو «عمران بن حصين الخرباق»)
        sahih_ids = [
            sid for sid in (getattr(self, "_SAHIHAYN_IDS", []) or [])
            if death_max is None or self._passes(int(sid), death_max, None, None, False)
        ]
        if sahih_ids:
            existing_titles = " ".join(str(r.get("title") or "") for r in (groups.get("أصول") or []))
            has_bukhari = "صحيح البخاري" in existing_titles
            has_muslim = "صحيح مسلم" in existing_titles
            if not (has_bukhari and has_muslim):
                s_hits = []
                r_sp = self.search(text, mode="phrase", book_ids=sahih_ids, death_max=death_max, limit=8)
                s_hits.extend(r_sp.get("results") or [])
                if len(s_hits) < 2:
                    r_sw = self.search(text, mode="words", book_ids=sahih_ids, death_max=death_max, limit=8)
                    s_hits.extend(r_sw.get("results") or [])
                if len(s_hits) < 2:
                    # تخفيف ذكي: نجرّب أولًا الجمع بين الكلمة المميزة للراوي وجذر كلمة الموضوع (مثل: بحينة + سجد عند «ابن بحينة سجود السهو»)
                    # ثم أول كلمتين، ثم الأولى، ثم الأخيرتين
                    toks = [w for w in (text or "").split() if len(w) >= 3 and w not in ("حديث", "قصة", "رواية", "الصحيحين", "البخاري", "مسلم")]
                    cands_q = []
                    if len(toks) >= 3:
                        _subj = re.sub(r"^ال", "", toks[2])
                        _subj_cons = re.sub(r"[اويىةه]", "", _subj)
                        if len(_subj_cons) >= 3:
                            cands_q.append(f"{toks[0]} {toks[1]} {_subj_cons}")
                            cands_q.append(f"{toks[1]} {_subj_cons}")
                    if len(toks) >= 2:
                        cands_q.append(" ".join(toks[:2]))
                    if toks:
                        cands_q.append(toks[0])
                    if len(toks) >= 3:
                        cands_q.append(" ".join(toks[-2:]))
                    for cand_q in cands_q:
                        if not cand_q or cand_q == text:
                            continue
                        r_sc = self.search(cand_q, mode="words", book_ids=sahih_ids, death_max=death_max, limit=18)
                        if r_sc.get("results"):
                            s_hits.extend(r_sc.get("results") or [])
                            break
                if s_hits:
                    usul_existing = list(groups.get("أصول") or [])
                    seen_stems = {
                        ("صحيح البخاري" if "صحيح البخاري" in str(r.get("title") or "")
                         else "صحيح مسلم" if "صحيح مسلم" in str(r.get("title") or "") else "")
                        for r in usul_existing
                    }
                    # جذور بقية الكلمات لتمييز الحديث المقصود حين يكون للراوي عدة أحاديث في الصحيحين
                    _root_hints = []
                    for _w in (text or "").split():
                        _cw = re.sub(r"^ال", "", _w.strip())
                        if len(_cw) >= 3 and _cw not in ("حديث", "قصة", "رواية", "ابن", "عن", "في"):
                            _root_hints.append(_cw[:3])
                            _cons = re.sub(r"[اويىةه]", "", _cw)
                            if len(_cons) >= 3 and _cons[:3] != _cw[:3]:
                                _root_hints.append(_cons[:3])
                    def _sahih_score(h):
                        sn = str(h.get("snippet") or "")
                        ov = sum(1 for rt in _root_hints if rt in sn)
                        is_b = 0 if "صحيح البخاري" in (h.get("title") or "") else 1
                        pref_ed = 0 if h.get("book_id") in (1228, 1481) else 1
                        return (is_b, -ov, pref_ed)
                    s_hits.sort(key=_sahih_score)
                    prepended = []
                    for sh in s_hits:
                        t_s = str(sh.get("title") or "")
                        stem_s = "صحيح البخاري" if "صحيح البخاري" in t_s else ("صحيح مسلم" if "صحيح مسلم" in t_s else t_s)
                        if stem_s in seen_stems:
                            continue
                        seen_stems.add(stem_s)
                        prepended.append(sh)
                        seen.add((sh.get("book_id"), sh.get("page_id")))
                        seen.add((sh.get("book_id"), sh.get("page_num")))
                    if prepended:
                        groups["أصول"] = prepended + usul_existing

        for label, cs in cats:
            if label == "أصول" and groups.get("أصول") and any(r.get("from_ladder") for r in groups["أصول"]):
                continue  # السلّم عرّف الأصول؛ لا تخلط معها ضجيج FTS
            r = self.search(text, mode="phrase", categories=cs, death_max=death_max, limit=int(limit or 20))
            if not r.get("results"):
                r = self.search(text, mode="words", categories=cs, death_max=death_max, limit=int(limit or 20))
            rows, seen_works = list(groups.get(label) or []), set()
            for existing_row in rows:
                st0 = re.split(r"\s+-\s+|\s+ت\s+|\s+ط\s+", existing_row.get("title") or "")[0].strip()
                if st0:
                    seen_works.add(st0)
            for h in LibraryIndex._prefer_pdf_editions(r.get("results", [])):
                t_h = str(h.get("title") or "")
                if label == "أصول" and ("بحاشية" in t_h or "حاشية" in t_h):
                    continue
                k = (h["book_id"], h["page_id"])
                if k in seen:
                    continue
                seen.add(k)
                # طيّ طبعات العمل الواحد: الطبعة المصوّرة PDF أولًا ثم أول طبعة ملتقطة
                stem = re.split(r"\s+-\s+|\s+ت\s+|\s+ط\s+", t_h)[0].strip()
                if stem in seen_works:
                    collapsed += 1
                    continue
                seen_works.add(stem)
                rows.append(h)
            if label == "أصول":
                def _rank(h):
                    t = h.get("title") or ""
                    r0 = 0 if "صحيح البخاري" in t else (1 if "صحيح مسلم" in t else 2)
                    d_val = h.get("author_death_hijri")
                    return (r0, d_val if d_val and d_val != 99999 else 99998)
                rows.sort(key=_rank)  # الصحاح قبل المسانيد والسنن
            else:
                rows.sort(key=lambda h: (h.get("author_death_hijri") if h.get("author_death_hijri") and h.get("author_death_hijri") != 99999 else 99998))
            groups[label] = rows
        note = ("تعريف الحديث من سلّم الأصول ثم مواضع الشروح والتخريج. "
                "مرشحات لا حكم؛ الدرجة من كتب التخريج مقروءة على صفحاتها.")
        if death_max is not None:
            note += f" تم قصر جميع الأصول والشروح والتخريج على المؤلفين المتوفين حتى عام {int(death_max)}هـ فقط."
        if identity.get("famous") or identity.get("work"):
            note = (f"عُرّف الحديث في {identity.get('famous') or identity.get('work')}"
                    + (f" رقم ({identity['number']})" if identity.get("number") else "")
                    + f" — طبقة «{identity.get('tier') or ''}». " + note)
        return {"status": "ok", "text": text, "death_max": death_max, "identity": identity, "groups": groups,
                "editions_collapsed": collapsed, "note": note}

    # ---------- فهرس قواعد وأشباه (عناوين) ----------
    def qawaid_search(self, query, limit=15, death_max=None):
        cats = ["علوم الفقه والقواعد الفقهية", "أصول الفقه", "الفقه العام"]
        heads = self.search_headings(query, mode="words", categories=cats, death_max=death_max, limit=int(limit or 15))
        att = self.attestations([query], limit_works=5, death_max=death_max) if len((query or "").split()) >= 2 else None
        return {"status": "ok", "query": query, "death_max": death_max, "headings": heads.get("results", []),
                "attestation_earliest": (att or {}).get("earliest"),
                "coverage": (att or {}).get("coverage"),
                "note": "عناوين كتب القواعد والأشباه والفروق أولًا؛ اقرأ موضع القاعدة وطابق قبل النقل."}

    # ---------- مركّب مسائل عقدية ----------
    def creed_search(self, query, limit=12, death_max=None):
        cats = ["العقيدة", "الفرق والردود"]
        heads = self.search_headings(query, mode="words", categories=cats, death_max=death_max, limit=int(limit or 12))
        hits = self.search(query, mode="words", categories=cats, death_max=death_max, limit=int(limit or 12))
        return {"status": "ok", "query": query, "death_max": death_max, "headings": heads.get("results", []),
                "passages": hits.get("results", []), "coverage": hits.get("coverage"),
                "note": "كتب العقيدة والمقالات بنصوص أصحابها؛ انسب كل قول لقائله بعد قراءة الصفحة، وفرّق بين قول المدرسة ونقل خصومها عنها."}

    # ---------- شجرة موضوعات الفقه (بذرة أبواب × مذاهب) ----------
    _FIQH_TOPICS = [
        ("miyah", "المياه وأقسامها", ["أقسام المياه", "الماء الطهور"]), ("wudu", "الوضوء ونواقضه", ["نواقض الوضوء", "أحكام الوضوء"]),
        ("ghusl", "الغسل وموجباته", ["موجبات الغسل", "أحكام الغسل"]), ("tayammum", "التيمم", ["أحكام التيمم", "شرائط التيمم"]),
        ("hayd", "الحيض والنفاس", ["أحكام الحيض", "أقل الحيض وأكثره"]), ("najasa", "النجاسات وإزالتها", ["إزالة النجاسة", "أقسام النجاسات"]),
        ("adhan", "الأذان والإقامة", ["أحكام الأذان", "مشروعية الأذان"]), ("salah_shurut", "شروط الصلاة وأركانها", ["شروط صحة الصلاة", "أركان الصلاة"]),
        ("sujud_sahw", "سجود السهو", ["سجود السهو", "أحكام السهو في الصلاة"]), ("jamaa", "صلاة الجماعة والإمامة", ["أحكام صلاة الجماعة", "شروط الإمامة"]),
        ("musafir", "صلاة المسافر: القصر والجمع", ["قصر الصلاة في السفر", "الجمع بين الصلاتين"]), ("jumua", "صلاة الجمعة", ["شروط صلاة الجمعة", "أحكام الجمعة"]),
        ("janaza", "صلاة الجنازة وتجهيز الميت", ["صلاة الجنازة", "تغسيل الميت وتكفينه"]), ("qada_fawait", "قضاء الفوائت", ["قضاء الصلوات الفوائت"]),
        ("zakat_mal", "زكاة المال ونصابه", ["نصاب زكاة المال", "أحكام زكاة الذهب والفضة"]), ("zakat_fitr", "زكاة الفطر", ["أحكام زكاة الفطر", "مقدار زكاة الفطر"]),
        ("masarif", "مصارف الزكاة الثمانية", ["مصارف الزكاة", "إعطاء الزكاة للأقارب"]), ("urud", "زكاة عروض التجارة", ["زكاة عروض التجارة"]),
        ("sawm_ruya", "ثبوت رمضان ورؤية الهلال", ["رؤية هلال رمضان", "ثبوت الشهر بالرؤية"]), ("mufsidat", "مفسدات الصوم", ["ما يفسد الصوم", "المفطرات"]),
        ("itikaf", "الاعتكاف", ["أحكام الاعتكاف"]), ("qada_ramadan", "قضاء رمضان وكفارته", ["قضاء صوم رمضان", "كفارة الجماع في رمضان"]),
        ("mawaqit", "مواقيت الحج والعمرة", ["مواقيت الحج", "الإحرام من الميقات"]), ("mahzurat", "محظورات الإحرام", ["محظورات الإحرام", "ما يحرم على المحرم"]),
        ("tawaf", "الطواف والسعي", ["أحكام الطواف", "شروط السعي"]), ("arafa", "الوقوف بعرفة وأيام منى", ["الوقوف بعرفة", "رمي الجمار"]),
        ("hady", "الهدي والفدية", ["أحكام الهدي", "فدية الأذى"]), ("khitba", "الخطبة وأحكامها", ["أحكام الخطبة", "النظر إلى المخطوبة"]),
        ("nikah_arkan", "أركان النكاح والولي والشهود", ["أركان عقد النكاح", "اشتراط الولي في النكاح"]), ("sadaq", "الصداق والمهر", ["أحكام الصداق", "تقدير المهر"]),
        ("shighar", "نكاح الشغار", ["نكاح الشغار"]), ("muta", "نكاح المتعة", ["نكاح المتعة", "تحريم زواج المتعة"]),
        ("maharim", "المحرمات من النساء", ["المحرمات من النساء في النكاح", "الجمع بين الأختين"]), ("uyub", "عيوب النكاح وخيار الفسخ", ["العيوب الموجبة لفسخ النكاح"]),
        ("talaq_sunni", "الطلاق السني والبدعي", ["الطلاق السني والبدعي", "طلاق الحائض"]), ("rajaa", "الرجعة", ["أحكام الرجعة", "إشهاد على الرجعة"]),
        ("ila", "الإيلاء", ["أحكام الإيلاء"]), ("zihar", "الظهار وكفارته", ["أحكام الظهار", "كفارة الظهار"]),
        ("lian", "اللعان", ["أحكام اللعان"]), ("idda", "العدة وأنواعها", ["عدة المطلقة", "عدة المتوفى عنها زوجها"]),
        ("khul", "الخلع", ["أحكام الخلع", "الخلع بغير عوض"]), ("hadana", "الحضانة", ["أحكام الحضانة", "الأحق بالحضانة"]),
        ("nafaqat", "النفقات", ["نفقة الزوجة", "نفقة الأقارب"]), ("ayna", "بيع العينة", ["بيع العينة", "مسألة العينة"]),
        ("tawarruq", "التورق", ["مسألة التورق", "بيع العينة", "العينة"]),
        ("maadum", "بيع المعدوم وما لا يملك", ["بيع المعدوم", "بيع ما لا يملك"]), ("riba", "الربا: الفضل والنسيئة", ["ربا الفضل", "ربا النسيئة"]),
        ("sarf", "الصرف وبيع النقدين", ["أحكام الصرف", "بيع الذهب بالذهب"]), ("salam", "السلم وشروطه", ["عقد السلم", "شروط صحة السلم"]),
        ("rahn", "الرهن", ["أحكام الرهن"]), ("hawala", "الحوالة", ["أحكام الحوالة"]), ("kafala", "الكفالة والضمان", ["أحكام الكفالة", "ضمان الدين"]),
        ("sharika", "الشركة والمضاربة", ["أحكام المضاربة", "أنواع الشركات"]), ("ijara", "الإجارة", ["أحكام الإجارة", "فسخ عقد الإجارة"]),
        ("muzaraa", "المزارعة والمساقاة", ["أحكام المزارعة", "المساقاة"]), ("shufa", "الشفعة", ["أحكام الشفعة"]),
        ("ariya", "العارية والوديعة", ["أحكام العارية", "ضمان الوديعة"]), ("ghasb", "الغصب وضمانه", ["أحكام الغصب", "ضمان المغصوب"]),
        ("luqata", "اللقطة", ["أحكام اللقطة"]), ("shahadat", "الشهادات وأحكامها", ["شروط الشهادة", "شهادة النساء"]),
        ("ayman_qada", "الأيمان في الدعاوى", ["اليمين في الدعوى", "النكول عن اليمين"]), ("iqrar", "الإقرار", ["أحكام الإقرار"]),
        ("zina", "حد الزنا وإثباته", ["حد الزنا", "إثبات الزنا بالإقرار"]), ("qadhf", "حد القذف", ["حد القذف"]),
        ("sariqa", "حد السرقة ونصابها", ["نصاب السرقة", "شروط قطع اليد"]), ("khamr", "حد شرب الخمر", ["حد شارب الخمر"]),
        ("hiraba", "الحرابة وقطع الطريق", ["حد الحرابة", "عقوبة المحاربين"]), ("ridda", "الردة وأحكام المرتد", ["أحكام المرتد", "استتابة المرتد"]),
        ("qisas", "القصاص في النفس والأعضاء", ["القصاص في القتل العمد", "شروط القصاص"]), ("diyat", "الديات ومقاديرها", ["دية القتل الخطأ", "مقدار الدية"]),
        ("aqila", "العاقلة والقسامة", ["تحمل العاقلة الدية", "أحكام القسامة"]), ("ghanaim", "الغنائم والفيء", ["قسمة الغنائم", "أحكام الفيء"]),
        ("jizya", "الجزية وأحكام أهل الذمة", ["أخذ الجزية", "عقد الذمة"]), ("dhabaih", "الذبائح وشروطها", ["شروط الذكاة", "ذكاة ما لا يؤكل"]),
        ("sayd", "الصيد وأحكامه", ["أحكام الصيد", "صيد الكلب المعلم"]), ("atima", "الأطعمة المحرمة والأشربة", ["المحرمات من الأطعمة", "أكل الميتة للمضطر"]),
        ("ayman_nudhur", "الأيمان والنذور وكفارتها", ["كفارة اليمين", "أحكام النذر"]), ("wasiyya", "الوصية وحدودها", ["الوصية للوارث", "الوصية بأكثر من الثلث"]),
        ("faraid", "الفرائض: أصحاب الفروض والعصبات", ["أصحاب الفروض", "التعصيب في الميراث"]), ("hajb", "الحجب في الميراث", ["حجب الحرمان", "حجب النقصان"]),
        ("waqf", "الوقف وأحكامه", ["أحكام الوقف", "شرط الواقف"]), ("taam_qabl_qabd", "بيع الطعام قبل قبضه", ["بيع الطعام قبل قبضه", "بيع ما اشترى قبل القبض"]),
    ]

    def _match_seed(self, query, seeds):
        q = _normalize(query or "")
        best, best_score = None, 0.0
        for item in seeds:
            title, phrases = item[1], item[2]
            for c in [title] + list(phrases):
                cn = _normalize(c)
                if cn and (cn in q or q in cn):
                    score = 2.0
                else:
                    ct, qt = set(cn.split()), set(q.split())
                    score = len(ct & qt) / max(1, len(ct | qt)) if ct and qt else 0.0
                if score > best_score:
                    best, best_score = item, score
        return (best, best_score) if best_score >= 0.34 else (None, best_score)

    def fiqh_topics(self, query=""):
        """موضوعات شجرة الفقه المنسّقة: الموضوع المطابق وعدد مواضعه عند كل مذهب."""
        item, _ = self._match_seed(query, self._FIQH_TOPICS) if query else (None, 0.0)
        out = []
        items = [item] if item else self._FIQH_TOPICS
        for iid, title, phrases in items:
            counts = {}
            for madhhab, cats in self._MADHHAB_CATS.items():
                h = self.search_headings(phrases[0], mode="phrase", categories=cats, limit=1)
                counts[madhhab] = h.get("count", 0)
            if not any(counts.values()):
                # عناوين الأبواب غالبًا باسم الباب مجردًا («كتاب الخلع») لا بصياغة المسألة
                for madhhab, cats in self._MADHHAB_CATS.items():
                    h = self.search_headings(title, mode="phrase", categories=cats, limit=1)
                    counts[madhhab] = h.get("count", 0)
            out.append({"topic_id": iid, "topic": title, "phrases": phrases, "locations_by_madhhab": counts})
        return {"status": "ok", "query": query, "matched": bool(item),
                "topics": out, "seed_total": len(self._FIQH_TOPICS),
                "note": "شجرة موضوعات منسّقة تنمو؛ المواضع التفصيلية بـfiqh_topic_locations، ولكل موضوع غير مفهرس استعمل dossier_topic."}

    def fiqh_topic_locations(self, topic, madhhab=None, per_madhhab=6, death_max=None):
        """مواضع موضوع فقهي موسومة بالمذهب من عناوين أبواب كتب المذاهب نفسها."""
        item, _ = self._match_seed(topic, self._FIQH_TOPICS)
        if not item:
            return {"status": "not_indexed", "query": topic,
                    "indexed_topics": [t for _, t, _ in self._FIQH_TOPICS],
                    "note": "الموضوع ليس في الشجرة بعد؛ استعمل dossier_topic أو fiqh_dossier له."}
        iid, title, phrases = item
        groups = {}
        for mh, cats in self._MADHHAB_CATS.items():
            if madhhab and mh != madhhab and not mh.startswith(str(madhhab)):
                continue
            locs = []
            for ph in phrases:
                h = self.search_headings(ph, mode="phrase", categories=cats, death_max=death_max, limit=int(per_madhhab or 6))
                locs = h.get("results", [])
                if locs:
                    break
            if not locs:
                h = self.search_headings(phrases[0], mode="words", categories=cats, death_max=death_max, limit=int(per_madhhab or 6))
                locs = h.get("results", [])
            groups[mh] = [{"book_id": x["book_id"], "title": x["title"], "author": x["author"],
                           "author_death_hijri": x["author_death_hijri"], "part": x["part"],
                           "page_num": x["page_num"], "page_id": x["page_id"], "heading": x["snippet"]}
                          for x in locs]
        return {"status": "ok", "topic_id": iid, "topic": title, "phrases": phrases,
                "death_max": death_max,
                "locations_by_madhhab": groups,
                "coverage": {k: len(v) for k, v in groups.items()},
                "note": "مواضع من عناوين أبواب كتب كل مذهب؛ اقرأ الصفحة وطابق قبل النقل، والشجرة تنمو موضوعًا موضوعًا."}

    # ---------- فهرس مسائل العقيدة (بذرة منسّقة × مدارس) ----------
    _CREED_ISSUES = [
        ("iman_ziyada", "زيادة الإيمان ونقصانه", ["الإيمان يزيد وينقص"]),
        ("iman_qawl_wa_amal", "الإيمان قول وعمل", ["الإيمان قول وعمل", "الإيمان قول باللسان وعمل"]),
        ("istithna", "الاستثناء في الإيمان", ["أنا مؤمن إن شاء الله", "الاستثناء في الإيمان"]),
        ("kalam_allah", "القرآن كلام الله غير مخلوق", ["القرآن كلام الله غير مخلوق", "كلام الله غير مخلوق"]),
        ("ruya", "رؤية الله يوم القيامة", ["رؤية الله يوم القيامة", "يرون ربهم", "النظر إلى وجه الله"]),
        ("istiwa_wa_uluw", "الاستواء وعلو الله على خلقه", ["الرحمن على العرش استوى", "الله فوق عرشه", "علو الله على خلقه"]),
        ("sifat_khabariyya", "الصفات الخبرية (الوجه واليدان ونحوهما)", ["إثبات صفة اليدين", "صفة الوجه لله", "الصفات الخبرية"]),
        ("qadar_afal", "خلق أفعال العباد والقدر", ["خلق أفعال العباد", "أفعال العباد مخلوقة", "القدر خيره وشره"]),
        ("kabira_takfir", "مرتكب الكبيرة والتكفير", ["حكم مرتكب الكبيرة", "تكفير مرتكب الكبائر"]),
        ("irja", "الإرجاء والمرجئة", ["تعريف الإرجاء", "المرجئة والإيمان"]),
        ("shafaa", "الشفاعة لأهل الكبائر", ["الشفاعة لأهل الكبائر", "شفاعة النبي لأمته"]),
        ("adhab_qabr", "عذاب القبر ونعيمه", ["عذاب القبر ونعيمه", "إثبات عذاب القبر"]),
        ("mizan_hawd_sirat", "الميزان والحوض والصراط", ["الميزان يوم القيامة", "الحوض المورود", "الصراط على متن جهنم"]),
        ("karamat", "كرامات الأولياء", ["كرامات الأولياء", "إثبات كرامات الأولياء"]),
        ("sahaba", "فضل الصحابة وترتيبهم في الفضل", ["تفضيل أبي بكر وعمر", "فضل الصحابة وترتيبهم"]),
        ("sama_taa", "السمع والطاعة لولاة الأمر", ["السمع والطاعة للأئمة", "طاعة ولاة الأمور"]),
        ("ashrat", "أشراط الساعة: الدجال ونزول عيسى", ["خروج الدجال", "نزول عيسى ابن مريم"]),
        ("lafz_quran", "مسألة اللفظ بالقرآن", ["لفظي بالقرآن مخلوق", "اللفظ بالقرآن"]),
        ("janna_nar", "خلق الجنة والنار وبقاؤهما", ["الجنة والنار مخلوقتان", "بقاء الجنة والنار"]),
        ("asma_sifat_tawqif", "أسماء الله وصفاته توقيفية", ["أسماء الله توقيفية", "إثبات أسماء الله وصفاته"]),
        ("islam_iman_farq", "الفرق بين الإسلام والإيمان", ["الفرق بين الإسلام والإيمان", "الإسلام والإيمان إذا اجتمعا افترقا"]),
        ("kalam_harf_sawt", "كلام الله بحرف وصوت مسموع", ["كلام الله بحرف وصوت", "كلام الله مسموع منه"]),
        ("irada_sharia", "إرادة الله الكونية والشرعية", ["الإرادة الكونية والشرعية", "الفرق بين المشيئة والمحبة"]),
        ("hikma_talil", "حكمة الله وتعليل أفعاله", ["أفعال الله معللة بالحكم", "الحكمة والتعليل في أفعال الله"]),
        ("husn_qubh", "التحسين والتقبيح العقليان", ["التحسين والتقبيح العقليان", "حسن الأشياء وقبحها بالعقل"]),
        ("awwal_wajib", "أول واجب على المكلف", ["أول واجب على المكلف", "وجوب النظر على المكلف"]),
        ("iman_muqallid", "إيمان المقلد", ["إيمان المقلد", "حكم إيمان المقلد"]),
        ("waad_waeed", "الوعد والوعيد وخلود أهل الكبائر", ["خلود أهل الكبائر في النار", "الوعد والوعيد عند المعتزلة"]),
        ("imama_khilafa", "الإمامة وثبوت خلافة أبي بكر", ["ثبوت خلافة أبي بكر", "إمامة أبي بكر الصديق"]),
        ("adala_sahaba", "عدالة الصحابة", ["عدالة الصحابة", "الصحابة كلهم عدول"]),
        ("maratib_qadar", "مراتب القدر الأربع", ["مراتب القدر", "العلم والكتابة والمشيئة والخلق"]),
        ("lawh_qalam", "اللوح المحفوظ وكتابة المقادير", ["اللوح المحفوظ", "كتب الله مقادير الخلائق"]),
        ("isma_anbiya", "عصمة الأنبياء", ["عصمة الأنبياء", "تنزيه الأنبياء عن الكبائر والصغائر"]),
        ("isra_miraj", "الإسراء والمعراج ورؤية النبي ربه", ["المعراج يقظة بالروح والجسد", "هل رأى النبي ربه ليلة المعراج"]),
        ("jinn", "الإيمان بالجن والشياطين", ["وجود الجن والشياطين", "الإيمان بالجن"]),
        ("ruh", "حقيقة الروح وخلقها", ["الروح مخلوقة", "حقيقة الروح وماهيتها"]),
        ("atfal_mushrikin", "أطفال المشركين في الآخرة", ["أطفال المشركين", "أولاد المشركين في الآخرة"]),
        ("sihr", "حقيقة السحر وحكم تعلمه", ["حقيقة السحر وتأثيره", "حكم تعلم السحر"]),
        ("kahana", "الكهانة والعرافة وتصديق الكهان", ["إتيان الكهان والعرافين", "تصديق الكهان"]),
        ("tamaim_ruqa", "التمائم والرقى", ["حكم تعليق التمائم", "الرقية الشرعية وشروطها"]),
        ("halaf", "الحلف بغير الله", ["الحلف بغير الله", "من حلف بغير الله فقد أشرك"]),
        ("dhabh_nadhr", "الذبح والنذر لغير الله", ["الذبح لغير الله", "النذر لغير الله"]),
        ("tiyara", "الطيرة والتشاؤم", ["الطيرة شرك", "لا عدوى ولا طيرة"]),
        ("qubur_bina", "زيارة القبور والبناء عليها", ["البناء على القبور", "حكم زيارة النساء للقبور"]),
        ("istighatha_tawassul", "الاستغاثة والتوسل", ["الاستغاثة بالموتى", "التوسل بجاه النبي"]),
        ("wala_bara", "الولاء والبراء", ["الولاء والبراء", "تحريم موالاة الكفار"]),
        ("hukm_bighayr", "الحكم بغير ما أنزل الله", ["الحكم بغير ما أنزل الله", "كفر دون كفر في الحكم"]),
        ("khuruj", "الخروج على الأئمة", ["الخروج على الإمام", "تحريم الخروج على ولاة الأمر"]),
        ("kaff_sahaba", "الكف عما شجر بين الصحابة", ["الكف عما شجر بين الصحابة", "ما وقع بين الصحابة من الفتن"]),
        ("sifat_filiyya", "الصفات الفعلية الاختيارية", ["الصفات الفعلية الاختيارية", "قيام الأفعال الاختيارية بالله"]),
        ("shurut_tawhid", "شروط لا إله إلا الله ونواقض الإسلام", ["شروط لا إله إلا الله", "نواقض الإسلام"]),
        ("malak_bashar", "تفضيل الملائكة والأنبياء", ["تفضيل الملائكة على صالحي البشر", "أيهما أفضل الملائكة أم الأنبياء"]),
        ("khatm_nubuwwa", "ختم النبوة بمحمد ﷺ", ["لا نبي بعدي", "خاتم النبيين"]),
        ("iman_kutub_rusul", "الإيمان بالكتب والرسل", ["الإيمان بالكتب المنزلة", "الإيمان بالرسل والأنبياء"]),
        ("tafdil_anbiya", "التفاضل بين الأنبياء", ["تفضيل بعض الأنبياء على بعض", "لا تفضلوني على يونس"]),
        ("bath_nushur", "البعث والنشور وحشر الأجساد", ["البعث والنشور", "حشر الأجساد يوم القيامة"]),
        ("nafkha", "النفخ في الصور والصعقة", ["النفخ في الصور", "صعقة الخلائق"]),
        ("hisab_jaza", "الحساب والجزاء وتطاير الصحف", ["عرض الأعمال يوم القيامة", "تطاير صحف الأعمال"]),
        ("atfal_muminin", "أطفال المؤمنين في الآخرة", ["أطفال المؤمنين في الجنة", "أولاد المسلمين في الآخرة"]),
        ("sabb_sahaba", "حكم سب الصحابة", ["حكم من سب الصحابة", "تحريم سب الصحابة"]),
        ("takfir_muayyan", "تكفير المعيّن وشروطه", ["تكفير المعين وضوابطه", "موانع التكفير"]),
        ("shirk_asghar", "الشرك الأصغر وكفر دون كفر", ["الشرك الأصغر والرياء", "كفر دون كفر"]),
        ("nifaq", "النفاق الاعتقادي والعملي", ["النفاق الأكبر والأصغر", "النفاق العملي"]),
        ("jahmiyya", "حكم الجهمية", ["كفر الجهمية", "حكم الجهمية عند السلف"]),
        ("isma_samiyyat", "إثبات السمع والبصر وسائر الصفات السمعية", ["إثبات صفة السمع والبصر", "الصفات السمعية"]),
        ("ghadab_rida", "إثبات الغضب والرضا والمحبة لله", ["إثبات صفة الغضب لله", "إثبات محبة الله لعباده"]),
        ("nuzul_ityan", "النزول والمجيء والإتيان", ["نزول الله إلى سماء الدنيا", "يأتي الله يوم القيامة في ظلل"]),
        ("qadam_kursi", "القدم والكرسي والعرش", ["وضع الجبار قدمه في النار", "الكرسي موضع القدمين"]),
        ("awwal_makhluq", "أول المخلوقات: القلم والعرش", ["أول ما خلق الله القلم", "العرش أول المخلوقات"]),
        ("sura_adam", "خلق آدم على الصورة", ["خلق الله آدم على صورته", "مسألة الصورة في الصفات"]),
        ("taklim_musa", "تكليم الله موسى", ["كلم الله موسى تكليما", "سماع موسى كلام الله"]),
        ("qadariyya_jabriyya", "القدرية والجبرية", ["القدرية مجوس هذه الأمة", "الجبرية والقدرية والمرجئة"]),
        ("khawarij", "الخوارج وحكم قتالهم", ["حكم الخوارج", "قتال الخوارج والحرورية"]),
        ("mahdi", "خروج المهدي", ["خروج المهدي في آخر الزمان", "المهدي من أهل البيت"]),
        ("yajuj_dabba", "يأجوج ومأجوج والدابة", ["خروج يأجوج ومأجوج", "خروج دابة الأرض"]),
        ("tulu_shams", "طلوع الشمس من مغربها والدخان", ["طلوع الشمس من مغربها", "الدخان من أشراط الساعة"]),
        ("tasdiq_tarif", "مسمى الإيمان عند المتكلمين: التصديق", ["الإيمان هو التصديق", "مسمى الإيمان عند الأشاعرة"]),
        ("kalam_nafsi", "الكلام النفسي عند الأشاعرة", ["الكلام النفسي", "إثبات الكلام النفسي"]),
        ("ruya_manam", "رؤية الله في المنام", ["رؤية الله في المنام", "رأيت ربي في المنام"]),
        ("huduth_alam", "حدوث العالم", ["حدوث العالم", "إثبات حدوث الأجسام"]),
        ("taklif_mala_yutaq", "تكليف ما لا يُطاق", ["تكليف ما لا يطاق", "جواز تكليف المحال"]),
        ("israr_saghira", "الإصرار على الصغيرة", ["الإصرار على الصغيرة كبيرة", "لا صغيرة مع الإصرار"]),
        ("tawba", "التوبة وقبولها من العصاة", ["قبول توبة العاصي", "التوبة النصوح وشروطها"]),
        ("malaika_khalq", "خلق الملائكة والإيمان بهم", ["خلق الملائكة من نور", "الإيمان بالملائكة وصفاتهم"]),
        ("maqam_mahmud", "المقام المحمود", ["المقام المحمود هو الشفاعة", "تفسير المقام المحمود"]),
        ("barzakh_hayat", "حياة الأنبياء والشهداء في قبورهم", ["الأنبياء أحياء في قبورهم", "حياة الشهداء عند ربهم"]),
        ("fitan_ashrat_kubra", "الفتن وأشراط الساعة الكبرى", ["أشراط الساعة الكبرى", "الفتن قبل قيام الساعة"]),
        ("iman_bilghayb", "الإيمان بالغيب وأركان الإيمان الستة", ["أركان الإيمان الستة", "الإيمان بالغيب"]),
        ("qada_wa_qadar_dua", "الدعاء ورد القضاء", ["الدعاء يرد القضاء", "لا يرد القضاء إلا الدعاء"]),
        ("hubb_lillah", "الحب والبغض في الله من الإيمان", ["الحب في الله من الإيمان", "أوثق عرى الإيمان"]),
        ("dhikr_qalb", "حياة القلوب ومرضها في الإيمان", ["مرض القلب وشكّه", "قسوة القلب وعلاجها"]),
        ("amr_qadar_shar", "الأمر بالمعروف ركن في مسائل الإيمان عند الفرق", ["الأمر بالمعروف عند المعتزلة", "الأصل الخامس الأمر بالمعروف"]),
    ]
    _CREED_SCHOOLS = [
        ("أهل الحديث والأثر", ["الآجري", "اللالكائي", "ابن بطة", "الخلال", "حرب الكرماني", "ابن خزيمة",
                                "الدارمي", "ابن منده", "الصابوني", "ابن قدامة", "ابن تيمية", "ابن القيم",
                                "البربهاري", "ابن أبي عاصم", "عبد الله بن أحمد", "المروزي"], []),
        ("الأشاعرة", ["الباقلاني", "ابن فورك", "الجويني", "الغزالي", "فخر الدين الرازي", "الآمدي",
                      "الإيجي", "السنوسي", "اللقاني", "البيجوري", "القشيري", "الجرجاني", "الدواني"], []),
        ("الماتريدية", ["الماتريدي", "أبو المعين النسفي", "نجم الدين النسفي", "التفتازاني", "البابرتي",
                        "الكمال بن الهمام", "الطحاوي", "ابن أبي العز", "البزدوي", "الخيالي"], []),
        ("الظاهرية", ["ابن حزم"], []),
        ("المعتزلة (من كتبهم الباقية)", ["القاضي عبد الجبار", "عبد الجبار الهمذاني", "الزمخشري", "أبو الحسين البصري"], []),
        ("كتب المقالات والفرق (نقل عن المدارس)", [], ["مقالات الإسلاميين", "الملل والنحل", "الفرق بين الفرق",
                                                      "الفصل في الملل", "التنبيه والرد على أهل الأهواء"]),
    ]

    def _creed_corpora(self):
        if getattr(self, "_creed_corpora_cache", None) is not None:
            return self._creed_corpora_cache
        corpora = {}
        for school, authors, titles in self._CREED_SCHOOLS:
            ids = []
            for bid, m in self.meta.items():
                au = _normalize(m.get("author") or "")
                ti = _normalize(m.get("title") or "")
                if any(_normalize(a) in au and "والد" not in au for a in authors) or \
                   any(_normalize(t) in ti for t in titles):
                    ids.append(bid)
            corpora[school] = ids
        self._creed_corpora_cache = corpora
        return corpora

    def creed_issue(self, issue, per_school=4, death_max=None):
        """مسألة عقدية مفهرسة: أقسامها من كتب كل مدرسة (بذرة مسائل منسّقة وأشهر
        كتب المدارس)، مع عدّاد لكل مدرسة وفصل بين قول المدرسة من كتبها ونقل المقالات عنها."""
        q = _normalize(issue or "")
        best, best_score = None, 0.0
        for iid, title, phrases in self._CREED_ISSUES:
            candidates = [title] + phrases
            for c in candidates:
                cn = _normalize(c)
                if cn and (cn in q or q in cn):
                    score = 2.0
                else:
                    ct, qt = set(cn.split()), set(q.split())
                    score = len(ct & qt) / max(1, len(ct | qt)) if ct and qt else 0.0
                if score > best_score:
                    best, best_score = (iid, title, phrases), score
        if not best or best_score < 0.34:
            fb = self.creed_search(issue, limit=10, death_max=death_max)
            return {"status": "not_indexed", "query": issue, "death_max": death_max,
                    "indexed_issues": [t for _, t, _ in self._CREED_ISSUES],
                    "fallback": fb,
                    "note": "هذه المسألة ليست في البذرة المفهرسة بعد؛ هذه نتائج بحث العقيدة العام، ويمكن طلب إضافتها للبذرة."}
        iid, title, phrases = best
        corpora = self._creed_corpora()
        by_school = {}
        for school, _, _ in self._CREED_SCHOOLS:
            ids = corpora.get(school) or []
            if death_max is not None:
                ids = [b for b in ids if self._passes(b, death_max, None, None, False)]
            sections, passages = [], []
            if ids:
                for ph in phrases:
                    h = self.search_headings(ph, mode="phrase", book_ids=ids, death_max=death_max, limit=int(per_school or 4))
                    sections = h.get("results", [])
                    if sections:
                        break
                if not sections:
                    h = self.search_headings(phrases[0], mode="words", book_ids=ids, death_max=death_max, limit=int(per_school or 4))
                    sections = h.get("results", [])
                _lim_sc = int(per_school or 4)
                # نرفع سقف البحث المبدئي إلى 60 نتيجة لأن كتابًا مطوّلًا واحدًا (كبيان تلبيس الجهمية
                # أو جواب الاعتراضات لابن تيمية) قد يحتل أول 15–35 نتيجة BM25 وحده ويحجب أمهات
                # المتقدمين (السنة لعبد الله بن أحمد، الإبانة لابن بطة، التوحيد لابن خزيمة، الشريعة للآجري).
                p = self.search(phrases[0], mode="words", book_ids=ids, death_max=death_max, limit=max(_lim_sc * 15, 60))
                # منع هيمنة مؤلف واحد أو كتاب واحد على حصة المدرسة العقدية (1.10.979):
                # اختيار نتيجة واحدة لكل مؤلف أولًا مع تفضيل تنوّع الطبقات، ثم استكمال بكتب مختلفة.
                _raw_passages = p.get("results", [])
                _picked_p, _seen_bk, _seen_au = [], set(), set()
                for _item in _raw_passages:
                    _bk = _item.get("book_id")
                    _au = _normalize(_item.get("author") or "")
                    if _bk in _seen_bk or (_au and _au in _seen_au):
                        continue
                    _seen_bk.add(_bk)
                    if _au:
                        _seen_au.add(_au)
                    _picked_p.append(_item)
                    if len(_picked_p) >= _lim_sc:
                        break
                if len(_picked_p) < _lim_sc:
                    for _item in _raw_passages:
                        _bk = _item.get("book_id")
                        if _bk in _seen_bk:
                            continue
                        _seen_bk.add(_bk)
                        _picked_p.append(_item)
                        if len(_picked_p) >= _lim_sc:
                            break
                if len(_picked_p) < _lim_sc:
                    _have_keys = {(_x.get("book_id"), _x.get("page_id")) for _x in _picked_p}
                    for _item in _raw_passages:
                        if (_item.get("book_id"), _item.get("page_id")) not in _have_keys:
                            _picked_p.append(_item)
                            _have_keys.add((_item.get("book_id"), _item.get("page_id")))
                            if len(_picked_p) >= _lim_sc:
                                break
                passages = _picked_p
                if not sections and passages:
                    # حصاد عنوان الباب الحاكم من فهرس كتاب كل مقطع (من طبقة الشاملة)،
                    # بشرط ملاءمته لألفاظ المسألة حتى لا يدخل عناوين أبواب مجاورة.
                    try:
                        import shamela_local_mcp as _sm
                        _stop = {"في", "من", "على", "الى", "إلى", "عن", "ما", "لا", "ال"}
                        issue_words = set()
                        for ph in phrases:
                            issue_words |= {w for w in _normalize(ph).split() if len(w) > 2 and w not in _stop}
                        for h in passages[: int(per_school or 4)]:
                            if not h.get("page_num"):
                                continue
                            gh = _sm.get_issue_heading(h["book_id"], h["page_num"], h.get("part"))
                            hd = (gh or {}).get("heading") or {}
                            htitle = (hd.get("title") or "").strip()
                            hwords = {w for w in _normalize(htitle).split() if len(w) > 2}
                            if len(htitle) >= 8 and (hwords & issue_words):
                                sections.append({"book_id": h["book_id"], "title": h["title"],
                                                 "snippet": htitle, "page_num": h["page_num"],
                                                 "part": h.get("part"), "page_id": h["page_id"],
                                                 "harvested_from_toc": True})
                    except Exception:
                        pass
            by_school[school] = {"corpus_books": len(ids), "sections": sections, "passages": passages}
        return {"status": "ok", "issue_id": iid, "issue": title, "phrases": phrases,
                "by_school": by_school,
                "coverage": {s: {"sections": len(v["sections"]), "passages": len(v["passages"]),
                                 "corpus_books": v["corpus_books"]} for s, v in by_school.items()},
                "note": "أقسام من كتب كل مدرسة نفسها (والمقالات نقلٌ عنها لا قول لها)؛ انسب بعد قراءة الصفحة، والبذرة تنمو مسألة مسألة."}

    # ---------- مركّب لغة ومعاجم ----------
    @staticmethod
    def _work_stem(title):
        return re.split(r"\s+-\s+|\s+ت\s+|\s+ط\s+", title or "")[0].strip()

    def _diverse_order(self, rows, limit, per_work=1):
        """ترتيب وفيات مع حدّ لكل عمل (لا لكل طبعة): طبعات عمل واحد لا تحتكر النتائج."""
        seen, works, ordered = set(), {}, []
        for h in sorted(rows,
                        key=lambda x: (x["author_death_hijri"] if x.get("author_death_hijri") and x["author_death_hijri"] != 99999 else 99998)):
            k = (h["book_id"], h["page_id"])
            stem = self._work_stem(h.get("title"))
            if k in seen or works.get(stem, 0) >= per_work:
                continue
            seen.add(k)
            works[stem] = works.get(stem, 0) + 1
            ordered.append(h)
            if len(ordered) >= int(limit or 12):
                break
        return ordered

    def lugha_search(self, word, limit=16, death_max=None):
        cats = ["كتب اللغة", "الغريب والمعاجم"]
        heads = self.search_headings(word, mode="words", categories=cats, death_max=death_max, limit=int(limit or 12))
        # تجميع واسع ثم تنويع بحسب العمل: بلا ذلك لا تبلغ مادة العين/الصحاح القصيرة
        # أعلى BM25 بين آلاف الصفحات الحاوية للفظ (bench12: لم يظهرا أصلًا).
        # والصيغة المعرّفة بأل تُبحث أيضًا: مادة الصحاح لا تحمل «قرء» مجردًا قط.
        lim = max(int(limit or 12) * 6, 60)
        hits = self.search(word, mode="words", categories=cats, death_max=death_max, limit=lim)
        pool = list(hits.get("results", []))
        w = (word or "").strip()
        if w and not w.startswith("ال") and " " not in w:
            hits2 = self.search("ال" + w, mode="words", categories=cats, death_max=death_max, limit=lim)
            have = {(h["book_id"], h["page_id"]) for h in pool}
            pool.extend(h for h in hits2.get("results", []) if (h["book_id"], h["page_id"]) not in have)
        in_pool = {(h["book_id"], h["page_id"]) for h in pool}
        for hd in heads.get("results", []):
            # عناوين مواد المعاجم هي أبواب المداخل نفسها: مرشح بموضع صفحته
            if (hd["book_id"], hd["page_id"]) not in in_pool:
                pool.append({**hd, "snippet": hd.get("snippet") or hd.get("heading") or "", "via_heading": True})
        ordered = self._diverse_order(pool, int(limit or 12), per_work=1)
        return {"status": "ok", "word": word, "death_max": death_max, "lexicon_headings": heads.get("results", []),
                "passages_by_death": ordered, "coverage": hits.get("coverage"),
                "note": "مواد المعاجم وكتب الغريب مرتبة بوفيات أصحابها؛ مادة اللفظ في المعجم تُقرأ في صفحتها كاملة، فقد يبدأ الشاهد قبل موضع المطابقة."}

    # ---------- مركّب تاريخ وسير ----------
    def _page_text(self, book_id, page_id):
        cache = getattr(self, "_page_text_cache", None)
        if cache is None:
            cache = self._page_text_cache = {}
        key = (book_id, page_id)
        if key in cache:
            return cache[key]
        cons = self._cons()
        shard_map = getattr(self, "_book_shard", None) or {}
        order = list(range(len(cons)))
        cached = shard_map.get(book_id)
        if cached is not None:
            order = [cached] + [i for i in order if i != cached]
        for i in order:
            try:
                row = cons[i].execute(
                    "SELECT text FROM pages_fts WHERE book_id=? AND page_id=? LIMIT 1",
                    (book_id, page_id)).fetchone()
            except Exception:
                continue
            if row:
                if shard_map is not None:
                    shard_map[book_id] = i
                if len(cache) > 300:
                    cache.clear()
                cache[key] = row[0]
                return row[0]
        return None

    def _verified_snippet(self, book_id, page_id, snippet):
        """مقتطف البحث لا يُنقل إلا إن ثبت تتابع فعلي منه في نص صفحته (مطابقة داخلية).
        المقتطف قد يجمع شذرات متباعدة بينها «…»؛ تُفحص كل شذرة ويُعتمد أطول ثابتة."""
        text = self._page_text(book_id, page_id)
        if not text:
            return None
        pw = _normalize(text).split()

        def _is_seq(qw):
            for st in [i for i, w in enumerate(pw) if w == qw[0]]:
                pi, ok = st, True
                for w in qw[1:]:
                    found = -1
                    for k in range(pi + 1, min(len(pw), pi + 2 + 6)):
                        if pw[k] == w:
                            found = k
                            break
                    if found < 0:
                        ok = False
                        break
                    pi = found
                if ok:
                    return True
            return False

        best = None
        for frag in re.split(r"…+", snippet or ""):
            q = " ".join(re.sub(r"[\[\]]", " ", frag).split())
            qw = _normalize(q).split()
            if len(qw) >= 4 and _is_seq(qw) and (best is None or len(q) > len(best)):
                best = q
        return best

    _YEAR_STRONG = re.compile(r"(دخلت سنه|ابتداء سنه|ذكر سنه)")
    _YEAR_WEAK = re.compile(r"سنه\s+([0-9٠-٩]+|واحد|اثنت|ثلاث|اربع|خمس|ست|سبع|ثمان|تسع|عشر|مائ)")

    def _year_headings(self, book_id):
        """كل ترويسات السنة في كتاب (مخبأة): تُجلب مرة وتُستشار لكل مواضعه."""
        cache = getattr(self, "_year_headings_cache", None)
        if cache is None:
            cache = self._year_headings_cache = {}
        if book_id in cache:
            return cache[book_id]
        cons = self._cons()
        shard_map = getattr(self, "_book_shard", None)
        if shard_map is None:
            shard_map = self._book_shard = {}
        order = list(range(len(cons)))
        cached = shard_map.get(book_id)
        if cached is not None:
            order = [cached] + [i for i in order if i != cached]
        rows_out = []
        for i in order:
            try:
                rows = cons[i].execute(
                    "SELECT page_id, text FROM headings_fts WHERE headings_fts MATCH 'سنه' "
                    "AND book_id=? ORDER BY page_id",
                    (book_id,)).fetchall()
            except Exception:
                continue
            if rows:
                shard_map[book_id] = i
                rows_out = [(pid, " ".join((t or "").split())) for pid, t in rows]
                break
        cache[book_id] = rows_out
        return rows_out

    def _year_context(self, book_id, page_id):
        """أقرب ترويسة سنة سابقة لموضع داخل الكتاب نفسه من فهرس العناوين.

        أخبار الحوليات تُروى بـ«وفيها» وسنتها في ترويسة متقدمة؛ بلا هذا السياق
        يصل الباحث خبرًا بلا تاريخ (كسوف الكامل 453هـ وصل بلا سنة في bench13)."""
        import bisect
        rows = self._year_headings(book_id)
        if not rows:
            return None
        pids = [r[0] for r in rows]
        i = bisect.bisect_right(pids, page_id) - 1
        fallback = None
        steps = 0
        while i >= 0 and steps < 80:
            pid, t = rows[i]
            n = _normalize(t)
            if self._YEAR_STRONG.search(n):
                return {"year_heading": t, "year_heading_page_id": pid}
            if fallback is None and len(t) <= 60 and self._YEAR_WEAK.search(n):
                fallback = {"year_heading": t, "year_heading_page_id": pid}
            i -= 1
            steps += 1
        return fallback

    _YEAR_WORDS = {"واحد": 1, "احد": 1, "اثنتين": 2, "اثنين": 2, "ثنتين": 2, "ثلاث": 3, "اربع": 4,
                   "خمس": 5, "ست": 6, "سبع": 7, "ثمان": 8, "تسع": 9, "عشر": 10, "عشره": 10,
                   "عشرين": 20, "ثلاثين": 30, "اربعين": 40, "خمسين": 50, "ستين": 60,
                   "سبعين": 70, "ثمانين": 80, "تسعين": 90,
                   "مائه": 100, "مايه": 100, "مائتين": 200, "مايتين": 200,
                   "ثلاثمائه": 300, "اربعمائه": 400, "خمسمائه": 500, "ستمائه": 600,
                   "سبعمائه": 700, "ثمانمائه": 800, "تسعمائه": 900}

    def _parse_year(self, heading):
        """رقم السنة من ترويسة مطبعة («ثم دخلت سنه تسع وستين ومائتين») أو None."""
        n = _normalize(heading or "")
        m = re.search(r"سنه\s+([^.]+)", n)
        if not m:
            return None
        rest = m.group(1)
        digits = re.search(r"[0-9٠-٩]+", rest)
        if digits:
            try:
                return int(digits.group(0).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")))
            except Exception:
                return None
        total, seen = 0, False
        for tok in re.split(r"[\sو]+", rest):
            v = self._YEAR_WORDS.get(tok)
            if v is not None:
                total += v
                seen = True
            elif tok in ("من", "الهجره") or not tok:
                continue
            elif seen:
                break
        return total if seen and total > 0 else None

    def tarikh_search(self, query, limit=12, death_max=None):
        cats = ["التاريخ", "السيرة النبوية", "التراجم والطبقات", "البلدان والرحلات"]
        heads = self.search_headings(query, mode="words", categories=cats, death_max=death_max, limit=int(limit or 12))
        # تجميع واسع ثم تنويع بحسب العمل: بلا ذلك تخنق قصة مشهورة واحدة
        # (كسوف يوم موت إبراهيم في عشرات كتب السيرة وطبعاتها) أخبارَ الحوليات المؤرخة (bench13).
        pool_limit = max(int(limit or 12) * 10, 240)
        hits = self.search(query, mode="words", categories=cats, death_max=death_max, limit=pool_limit)
        pool = list(hits.get("results", []))
        for h in pool:
            yc = self._year_context(h["book_id"], h["page_id"])
            if yc:
                h["year_context"] = yc
                h["year"] = self._parse_year(yc.get("year_heading"))
        ordered = self._diverse_order(pool, int(limit or 12), per_work=1)
        quotes = []
        for h in ordered:
            q = self._verified_snippet(h["book_id"], h["page_id"], h.get("snippet") or "")
            if q and len(q) >= 30:
                quotes.append({"book_id": h["book_id"], "title": h.get("title"),
                               "author": h.get("author"), "part": h.get("part"),
                               "page_num": h.get("page_num"), "year": h.get("year"),
                               "year_heading": (h.get("year_context") or {}).get("year_heading"),
                               "quote": q, "match_status": "MATCH_NORMALIZED"})
        # عناقيد وقائع على كامل التجميع لا على المعروض فقط: تعداد الأحداث المؤرخة
        events_map = {}
        for h in pool:
            if not h.get("year"):
                continue
            ev = events_map.setdefault(h["year"], {"year": h["year"], "books": [], "hits": 0, "quote": None})
            ev["hits"] += 1
            title = h.get("title")
            if title and title not in ev["books"]:
                ev["books"].append(title)
            if ev["quote"] is None and ev.get("_qtries", 0) < 2:
                ev["_qtries"] = ev.get("_qtries", 0) + 1
                q = self._verified_snippet(h["book_id"], h["page_id"], h.get("snippet") or "")
                if q and len(q) >= 30:
                    ev["quote"] = {"book_id": h["book_id"], "title": title, "part": h.get("part"),
                                   "page_num": h.get("page_num"), "quote": q,
                                   "match_status": "MATCH_NORMALIZED"}
        events = sorted(events_map.values(), key=lambda e: e["year"])
        for e in events:
            e.pop("_qtries", None)
        return {"status": "ok", "query": query, "headings": heads.get("results", []),
                "passages_by_death": ordered, "coverage": hits.get("coverage"),
                "quotes": quotes, "events": events,
                "note": "روايات مرتبة بوفاة المؤرخ لتتبع طبقات النقل؛ قابل بين الأصول قبل الترجيح. "
                        "حقل year_context عند وجوده هو أقرب ترويسة سنة سابقة للموضع في كتابه — به تُقرأ أخبار «وفيها» مؤرخة. "
                        "حقل quotes اقتباسات من المقتطفات ثبتت مطابقتها لنص صفحاتها داخل الخادم، مؤرخة بترويساتها؛ النقل المعتمد منها. "
                        "حقل events عناقيد سنوات مؤرخة على كامل تجميع البحث (لا المعروض فقط) بأسماء الكتب الحاملة واقتباس ثابت لكل سنة — هي هيكل التعداد، وتفاصيل كل واقعة من صفحتها."}

    def survey(self, term, death_max=None, categories=None, include_alive=False):
        match = _match_expr(term, "words")
        if not match:
            return {"status": "error", "message": "empty term"}
        per_book = {}
        for con in self._cons():
            try:
                for bid, c in con.execute(
                        "SELECT book_id, count(*) FROM pages_fts WHERE pages_fts MATCH ? GROUP BY book_id", (match,)):
                    per_book[bid] = per_book.get(bid, 0) + c
            except Exception:
                continue
        total_pages = 0
        by_cat, by_century, book_rows = {}, {}, []
        for bid, c in per_book.items():
            if not self._passes(bid, death_max, None, categories, include_alive):
                continue
            m = self.meta.get(bid, {})
            total_pages += c
            by_cat[m.get("category")] = by_cat.get(m.get("category"), 0) + c
            d = m.get("death")
            cent = ((d - 1) // 100 + 1) if d and d != 99999 else None
            by_century[cent] = by_century.get(cent, 0) + c
            book_rows.append({"book_id": bid, "title": m.get("title"), "death": d, "hits": c})
        book_rows.sort(key=lambda r: -r["hits"])
        return {"status": "ok", "term": term, "death_max": death_max,
                "matching_pages": total_pages, "books_with_hits": len(book_rows),
                "by_category": dict(sorted(by_cat.items(), key=lambda kv: -kv[1])),
                "by_century": {str(k): v for k, v in sorted(by_century.items(), key=lambda kv: (kv[0] is None, kv[0]))},
                "top_books": book_rows[:12]}


class ShamelaLuceneIndex(LibraryIndex):
    """محرك بحث المكتبة الموحد فوق فهرس Lucene الشاملة (المسار الكسول):
    يرث كل أدوات الدوسيهات والتحقيق من LibraryIndex (dossier_topic, hadith_loci,
    attestations, qawaid_search, creed_search, creed_issue, lugha_search,
    tarikh_search, fiqh_topics, fiqh_topic_locations) ويشغّلها مباشرة على
    فهرس الشاملة (store/page + store/title) دون الحاجة لبناء library_fts."""

    def __init__(self, fts_dir: str = None, meta_db: str = None):
        self.fts_dir = fts_dir or FTS_DIR
        self.meta_db = meta_db or META_DB
        self.shard_paths = []
        self.meta = {}
        try:
            con = sqlite3.connect(f"file:{self.meta_db}?mode=ro", uri=True)
            for r in con.execute("SELECT book_id, title_ar, main_author_name_ar, main_author_death_hijri, category_name_ar FROM books"):
                self.meta[r[0]] = {"title": r[1], "author": r[2], "death": r[3], "category": r[4]}
            con.close()
        except Exception:
            pass
        self._local = threading.local()

    def warm_up(self):
        import time as _time
        import shamela_search
        t0 = _time.time()
        shamela_search.warm()
        return round(_time.time() - t0, 2)

    def search(self, query, mode="phrase", death_max=None, death_min=None, categories=None,
               book_ids=None, include_alive=False, limit=10):
        if _too_broad_library(query, book_ids, categories):
            return {"status": "too_broad", "query": query, "mode": mode, "count": 0,
                    "results": [], "message": _TOO_BROAD_MSG}
        import shamela_search
        res = shamela_search.search(
            query, mode=mode, death_max=death_max, death_min=death_min,
            categories=categories, book_ids=book_ids,
            include_alive=include_alive, limit=int(limit or 10))
        if isinstance(res, dict) and isinstance(res.get("results"), list):
            res["results"] = self._boost_pdf_in_search_results(
                res["results"], explicit_books=bool(book_ids)
            )
            res["count"] = len(res["results"])
        return res

    def search_headings(self, query, mode="phrase", death_max=None, death_min=None, categories=None,
                        book_ids=None, include_alive=False, limit=10, demote_lexica=True):
        import shamela_search
        return shamela_search.search_headings(
            query, mode=mode, death_max=death_max, death_min=death_min,
            categories=categories, book_ids=book_ids,
            include_alive=include_alive, limit=int(limit or 10),
            demote_lexica=demote_lexica)

    def search_batch(self, queries, mode="phrase", death_max=None, death_min=None, categories=None,
                     book_ids=None, include_alive=False, limit_per_query=5):
        import shamela_search
        return shamela_search.search_batch(
            queries, mode=mode, death_max=death_max, death_min=death_min,
            categories=categories, book_ids=book_ids,
            include_alive=include_alive, limit_per_query=int(limit_per_query or 5))

    def survey(self, term, death_max=None, categories=None, include_alive=False):
        import shamela_search
        return shamela_search.survey(
            term, death_max=death_max, categories=categories, include_alive=include_alive)

    def ayah_loci(self, surah, ayah, kind="all", limit=40, death_max=None):
        db_path = os.path.join(self.fts_dir, "ayah_index.db")
        if os.path.exists(db_path):
            return super().ayah_loci(surah, ayah, kind=kind, limit=limit, death_max=death_max)
        # بحث مباشر بنص الآية في التفاسير عبر فهرس الشاملة عند غياب ayah_index.db
        try:
            s_i, a_i = int(surah), int(ayah)
        except Exception:
            return {"status": "error", "message": "رقم سورة أو آية غير صالح."}
        qpath = os.path.join(_HERE, "quran_uthmani.json")
        ayah_text = ""
        try:
            with open(qpath, encoding="utf-8") as fh:
                qdata = json.load(fh)
            if isinstance(qdata, dict) and isinstance(qdata.get("quran"), list):
                for item in qdata["quran"]:
                    if int(item.get("chapter") or 0) == s_i and int(item.get("verse") or 0) == a_i:
                        ayah_text = str(item.get("text") or "")
                        break
            elif isinstance(qdata, dict):
                s_obj = qdata.get(str(s_i)) or qdata.get(s_i)
                if isinstance(s_obj, dict):
                    ayah_text = str(s_obj.get(str(a_i)) or s_obj.get(a_i) or "")
                elif isinstance(s_obj, list) and 1 <= a_i <= len(s_obj):
                    ayah_text = str(s_obj[a_i - 1] or "")
            elif isinstance(qdata, list):
                for item in qdata:
                    if isinstance(item, dict) and int(item.get("chapter") or item.get("surah") or 0) == s_i:
                        if int(item.get("verse") or 0) == a_i:
                            ayah_text = str(item.get("text") or "")
                            break
                        ay = item.get("ayahs") or item.get("verses")
                        if isinstance(ay, list) and 1 <= a_i <= len(ay):
                            val = ay[a_i - 1]
                            ayah_text = str(val.get("text") if isinstance(val, dict) else val)
                            break
        except Exception:
            ayah_text = ""
        words = [w for w in _normalize(ayah_text).split() if len(w) >= 2]
        if not words:
            return {"status": "unavailable", "message": "تعذر استخراج نص الآية للبحث المباشر."}
        phrase = " ".join(words[:5]) if len(words) >= 3 else " ".join(words)
        cats = ["التفسير", "علوم القرآن وأصول التفسير"] if kind == "tafsir" else None
        r = self.search(phrase, mode="phrase", categories=cats, death_max=death_max, limit=max(int(limit or 40), 40))
        if not r.get("results") and len(words) > 3:
            r = self.search(" ".join(words[:3]), mode="words", categories=cats, death_max=death_max, limit=max(int(limit or 40), 40))
        out, seen_books = [], set()
        for h in r.get("results") or []:
            bid = h.get("book_id")
            if bid in seen_books:
                continue
            if death_max is not None and not self._passes(int(bid), death_max, None, None, False):
                continue
            seen_books.add(bid)
            out.append({
                "book_id": bid, "title": h.get("title"), "author": h.get("author"),
                "author_death_hijri": h.get("author_death_hijri"),
                "category": h.get("category"), "part": h.get("part"),
                "page_num": h.get("page_num"), "page_id": h.get("page_id"),
                "kind": "tafsir" if (h.get("category") in ("التفسير", "علوم القرآن وأصول التفسير")) else "citation",
            })
        out.sort(key=lambda h: h["author_death_hijri"] if h["author_death_hijri"] and h["author_death_hijri"] != 99999 else 99998)
        return {
            "status": "ok", "surah": s_i, "ayah": a_i, "ayah_query": phrase, "death_max": death_max,
            "loci": out[: int(limit or 40)],
            "coverage": {"total_loci": len(out), "tafsir_books_with_locus": len(out),
                         "backend": "shamela_lucene",
                         "note": "مواضع الآية مستخرجة بالبحث المباشر في التفاسير عبر فهرس الشاملة مرتبةً بوفاة المفسر."},
        }

    def _page_text(self, book_id, page_id):
        cache = getattr(self, "_page_text_cache", None)
        if cache is None:
            cache = self._page_text_cache = {}
        key = (book_id, page_id)
        if key in cache:
            return cache[key]
        try:
            import shamela_local_mcp as _slm
            seq = int(page_id) % 1000000 if page_id else 0
            rb = _slm._readable_book(str(book_id))
            if rb and seq:
                for e in rb.get("entries") or []:
                    if e.get("seq") == seq:
                        pg = _slm.get_page(str(book_id), e["page_num"], part=e.get("part"))
                        txt = ((pg.get("page") or {}).get("body") or "") if pg.get("status") == "ok" else ""
                        if len(cache) > 300:
                            cache.clear()
                        cache[key] = txt
                        return txt
        except Exception:
            pass
        return None

    def _year_headings(self, book_id):
        cache = getattr(self, "_year_headings_cache", None)
        if cache is None:
            cache = self._year_headings_cache = {}
        if book_id in cache:
            return cache[book_id]
        rows_out = []
        try:
            import shamela_local_mcp as _slm
            toc = (_slm.get_book_toc(str(book_id)) or {}).get("toc") or []
            for item in toc:
                txt = str(item.get("title_text") or "")
                n = _normalize(txt)
                if self._YEAR_STRONG.search(n) or self._YEAR_WEAK.search(n):
                    rows_out.append((int(item.get("page_id") or 0), txt))
            rows_out.sort(key=lambda x: x[0])
        except Exception:
            rows_out = []
        cache[book_id] = rows_out
        return rows_out


_INDEX = None


def get_index():
    global _INDEX
    if _INDEX is not None:
        return _INDEX
    if glob.glob(os.path.join(FTS_DIR, "shard*.db")):
        _INDEX = LibraryIndex()
    elif _shamela_lucene_ready():
        _INDEX = ShamelaLuceneIndex()
    else:
        _INDEX = LibraryIndex()
    return _INDEX


LIBRARY_MCP_TOOLS_SPEC = [
    {"name": "search_library",
     "description": "بحث عبارة من كلمتين فأكثر في المكتبة مع ترتيب طبقي علمي (أمهات التراث قبل المجلات)، ويدعم البحث بالجذر الصرفي (mode='root') والذكي (mode='smart') لتفادي الأصفار الكاذبة. كلمة واحدة في المكتبة كلها تُرفض؛ قيّدها بكتاب أو تصنيف.",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string"}, "mode": {"type": "string", "enum": ["phrase", "words", "smart", "root", "any", "boolean"]},
         "death_max": {"type": "integer"}, "death_min": {"type": "integer"},
         "categories": {"type": "array", "items": {"type": "string"}},
         "book_ids": {"type": "array", "items": {"type": "integer"}},
         "include_alive": {"type": "boolean"}, "limit": {"type": "integer"}}, "required": ["query"]}},
    {"name": "search_headings",
     "description": "بحث حقيقي في فهرس عناوين الأبواب والفصول (٤ ملايين عنوان) للوصول إلى فصل المسألة قبل قراءة المتون. يقدّم صيغ الأبواب (باب/فصل/مسألة/حكم) ويدعم البحث بالجذر (mode='root') ويؤخّر معاجم البلدان واللغة افتراضيًا.",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string"}, "mode": {"type": "string", "enum": ["phrase", "words", "root", "any"]},
         "death_max": {"type": "integer"}, "categories": {"type": "array", "items": {"type": "string"}},
         "book_ids": {"type": "array", "items": {"type": "integer"}}, "limit": {"type": "integer"}}, "required": ["query"]}},
    {"name": "search_batch",
     "description": "حتى ٢٤ بحثًا متوازيًا في استدعاء واحد بنفس المرشحات، مدموجة ومنزوعة التكرار — مثالية لمراسي المسألة وصياغاتها المتعددة دفعة واحدة.",
     "inputSchema": {"type": "object", "properties": {
         "queries": {"type": "array", "items": {"type": "string"}}, "mode": {"type": "string", "enum": ["phrase", "words", "smart", "root", "any"]},
         "death_max": {"type": "integer"}, "categories": {"type": "array", "items": {"type": "string"}},
         "book_ids": {"type": "array", "items": {"type": "integer"}}, "limit_per_query": {"type": "integer"}}, "required": ["queries"]}},
    {"name": "survey_topic",
     "description": "مسح إحصائي قبل الحفر: كم صفحة تحوي المصطلح، موزعة بحسب التصنيف والقرن الهجري وأغزر الكتب — ليعرف الباحث أين يتركز موضوعه قبل البحث العميق.",
     "inputSchema": {"type": "object", "properties": {
         "term": {"type": "string"}, "death_max": {"type": "integer"},
         "categories": {"type": "array", "items": {"type": "string"}}}, "required": ["term"]}},
    {"name": "dossier_topic",
     "description": "ملف موضوع فقهي مركّب قبل الحفر: مداخل الموسوعات الفقهية عندنا (الكويتية والتويجري) + عناوين أبواب + قائمة قراءة بأربع طبقات زمنية (حتى ٤٠٠ / ٤٠١–٧٠٠ / ٧٠١–١١٠٠ / بعد ١١٠٠) مضروبة في مذاهب أهل السنة (حنفي/مالكي/شافعي/حنبلي/ظاهري-فقه عام)، بموضعين لكل خلية من الفهرس، وسطر تغطية يوثق الخلايا الصفرية. death_max سقف الباحث يقص الطبقات. بعده: اقرأ بـget_page وطابق بـverify_quote، وللحديث trace_hadith.",
     "inputSchema": {"type": "object", "properties": {
         "topic": {"type": "string"}, "per_cell": {"type": "integer"},
         "death_max": {"type": "integer"}}, "required": ["topic"]}},
    {"name": "ayah_loci",
     "description": "مواضع آية (بالسورة والرقم) في كتب التفسير مرتبة بوفاة المفسر من فهرس مراسي ﴿﴾ المبني على المكتبة كلها، مع استشهادات الآية في بقية الكتب وسطر تغطية (كم تفسيرًا لها موضع من ٢٧٣). kind: all/tafsir/citation. بعدها اقرأ المواضع بـget_page.",
     "inputSchema": {"type": "object", "properties": {
         "surah": {"type": "integer"}, "ayah": {"type": "integer"},
         "kind": {"type": "string", "enum": ["all", "tafsir", "citation"]},
         "limit": {"type": "integer"}}, "required": ["surah", "ayah"]}},
    {"name": "attestations",
     "description": "نسب عبارة قصيرة ثابتة: من قالها وأقدمهم بترتيب وفيات المؤلفين، مع طيّ طبعات العمل الواحد وتوزيع قرون — لأسئلة «من أول من قال» و«هل سُبق إليه». النتيجة أقدم ما وُجد في مرشحات البحث لا حصر كلي.",
     "inputSchema": {"type": "object", "properties": {
         "phrases": {"type": "array", "items": {"type": "string"}},
         "limit_works": {"type": "integer"}}, "required": ["phrases"]}},
    {"name": "hadith_loci",
     "description": "يعرّف الحديث من سلّم الأصول ثم مواضع الشروح والتخريج. ابدأ به أو بـhadith_dossier لا ببحث مفتوح لمتنه.",
     "inputSchema": {"type": "object", "properties": {
         "text": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["text"]}},
    {"name": "qawaid_search",
     "description": "بحث قاعدة فقهية/أصولية: عناوين كتب القواعد والأشباه والفروق والأصول الحاملة لها، مع أقدم شاهد على صياغتها بترتيب الوفيات — لأسئلة القواعد والفروق والأشباه والنظائر.",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["query"]}},
    {"name": "creed_search",
     "description": "مسألة عقدية: عناوين ومواضع في كتب العقيدة والفرق والردود بنصوص أصحابها، لاستخراج مقالات المدارس من كتبها مع التنبيه على الفرق بين قول المدرسة ونقل خصومها.",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["query"]}},
    {"name": "tarikh_search",
     "description": "حدث أو علم تاريخي: عناوين كتب التاريخ والسير والتراجم، وروايات مرتبة بوفاة المؤرخ لتتبع طبقات النقل والمقابلة بين الأصول.",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["query"]}},
    {"name": "lugha_search",
     "description": "لفظ لغوي: مواد المعاجم وكتب الغريب والمعاني مرتبة بوفيات أصحابها، لتعريف اللفظ وتاريخ استعماله عند اللغويين والمفسرين الأوائل.",
     "inputSchema": {"type": "object", "properties": {
         "word": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["word"]}},
    {"name": "creed_issue",
     "description": "مسألة عقدية مفهرسة: أقسام المسألة من كتب كل مدرسة سنية (أهل الحديث والأثر/الأشاعرة/الماتريدية/الظاهرية) وكتب المقالات ناقلة عنها، من بذرة مسائل منسّقة. إن لم تكن المسألة مفهرسة أُعيدت قائمة المسائل مع بحث عام.",
     "inputSchema": {"type": "object", "properties": {
         "issue": {"type": "string"}, "per_school": {"type": "integer"}}, "required": ["issue"]}},
    {"name": "fiqh_topics",
     "description": "شجرة موضوعات الفقه المنسّقة: موضوعات الأبواب الفقهية وعدد مواضع كل موضوع عند كل مذهب. ابحث فيها قبل fiqh_topic_locations.",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string"}}, "required": []}},
    {"name": "fiqh_topic_locations",
     "description": "مواضع موضوع فقهي موسومة بالمذهب من عناوين أبواب كتب المذاهب نفسها، بعناوين حقيقية ومواضع قابلة للقراءة والمطابقة.",
     "inputSchema": {"type": "object", "properties": {
         "topic": {"type": "string"}, "madhhab": {"type": "string"}, "per_madhhab": {"type": "integer"}}, "required": ["topic"]}},
    {"name": "madhhab_authorities",
     "description": "فهرس ضبط المذهب: الكتب المعتمدة الحاسمة مرتبة بطبقات العصر (نص/تحرير/ترجيح/اعتماد/ضبط متأخر) مع علماء كل طبقة وقاموس اصطلاحي موزون (الأظهر/المشهور/النص/وجهان...) وقواعد الترجيح داخل المذهب — كل اقتباس موثّق بمطابقة على صفحته. استعمله قبل الحكم بأن قولًا هو «المذهب» أو «المقرر».",
     "inputSchema": {"type": "object", "properties": {
         "madhhab": {"type": "string", "description": "الحنفي أو المالكي أو الشافعي أو الحنبلي أو الظاهري"}}, "required": ["madhhab"]}},
    {"name": "authority_books",
     "description": "فهارس ضبط ثلاثة: كتب الإجماع التي تنقل الإجماع (ابن المنذر، ابن حزم، ابن عبد البر...)، وكتب أسباب الخلاف (البطليوسي، رفع الملام، بداية المجتهد)، وكتب الخلاف العالي بين المذاهب (المروزي، التجريد، الخلافيات، الإفصاح...) — طبقات الكتب وأدوارها ومبادئ موثّقة من مقدماتها. استعمل قسم الإجماع قبل أي ادعاء إجماع، وقسم الأسباب عند تعليل الخلاف، وقسم الخلاف للمقارنة العالية.",
     "inputSchema": {"type": "object", "properties": {
         "kind": {"type": "string", "description": "ijma (إجماع) أو asbab (أسباب الخلاف) أو khilaf (الخلاف العالي)"}}, "required": ["kind"]}},
]


_MADHHAB_AUTHORITY_CACHE = None


def _load_madhhab_authority():
    global _MADHHAB_AUTHORITY_CACHE
    if _MADHHAB_AUTHORITY_CACHE is None:
        path = os.path.join(_HERE, "madhhab_authority.json")
        try:
            with open(path, encoding="utf-8") as f:
                _MADHHAB_AUTHORITY_CACHE = json.load(f)
        except Exception:
            _MADHHAB_AUTHORITY_CACHE = {}
    return _MADHHAB_AUTHORITY_CACHE


_MADHHAB_ALIASES = {
    "الحنفي": ("حنفي", "الحنفي", "الحنفية", "حنفية", "الاحناف", "الأحناف", "احناف", "أحناف", "ابو حنيفة", "أبو حنيفة"),
    "المالكي": ("مالكي", "المالكي", "المالكية", "مالكيه", "مالكية", "الامام مالك", "الإمام مالك"),
    "الشافعي": ("شافعي", "الشافعي", "الشافعية", "شافعية", "الشوافع", "الامام الشافعي", "الإمام الشافعي"),
    "الحنبلي": ("حنبلي", "الحنبلي", "الحنابلة", "حنابلة", "الحنابله", "الامام احمد", "الإمام أحمد"),
    "الظاهري": ("ظاهري", "الظاهري", "الظاهرية", "ظاهرية", "ابن حزم"),
}


def _filter_authority_payload_by_death_max(payload: dict, death_max):
    """تصفية طبقات وكتب المرجعيات المذهبية والعلمية بحيث لا تتجاوز سقف الوفاة المحدد."""
    if death_max is None:
        return payload
    try:
        dm = int(death_max)
    except Exception:
        return payload
    import copy as _cp
    out = _cp.deepcopy(payload)
    meta = {}
    try:
        meta = get_index().meta or {}
    except Exception:
        meta = {}

    def _book_ok(b: dict) -> bool:
        d = b.get("death") or b.get("author_death_hijri") or b.get("death_hijri")
        if not d and b.get("book_id") is not None:
            try:
                d = (meta.get(int(b["book_id"])) or {}).get("death")
            except Exception:
                d = None
        try:
            di = int(d)
        except Exception:
            return False
        return 0 < di <= dm and di < 9999

    if isinstance(out.get("layers"), list):
        new_layers = []
        for lyr in out["layers"]:
            if not isinstance(lyr, dict):
                continue
            lyr_cp = dict(lyr)
            if isinstance(lyr_cp.get("books"), list):
                lyr_cp["books"] = [b for b in lyr_cp["books"] if isinstance(b, dict) and _book_ok(b)]
            if lyr_cp.get("books"):
                new_layers.append(lyr_cp)
        out["layers"] = new_layers
    if isinstance(out.get("books"), list):
        out["books"] = [b for b in out["books"] if isinstance(b, dict) and _book_ok(b)]
    out["death_max"] = dm
    return out


def madhhab_authorities(madhhab: str, death_max=None):
    """خريطة ضبط مذهب: طبقات الكتب المعتمدة + الاصطلاح + قواعد الترجيح، بمصادر موثّقة."""
    data = _load_madhhab_authority()
    madahib = data.get("madahib") or {}
    raw = (madhhab or "").strip()
    key = raw
    if key not in madahib:
        norm = _normalize(raw)
        for canon, aliases in _MADHHAB_ALIASES.items():
            if canon in madahib and any(_normalize(a) in norm for a in aliases):
                key = canon
                break
    if key not in madahib:
        for k in madahib:
            if key and (key in k or k in key or key.replace("ال", "") == k.replace("ال", "")):
                key = k
                break
    if key not in madahib:
        return {"status": "not_built", "madhhab": madhhab,
                "available": sorted(madahib.keys()),
                "message": "هذا المذهب لم يُبنَ فهرس ضبطه بعد. " + (data.get("gaps") or "")}
    out = {"status": "ok", "madhhab": key, "discipline": data.get("discipline"),
           "gaps": data.get("gaps")}
    out.update(madahib[key])
    return _filter_authority_payload_by_death_max(out, death_max)


_DISCIPLINE_BOOKS_CACHE = None


def _load_discipline_books():
    global _DISCIPLINE_BOOKS_CACHE
    if _DISCIPLINE_BOOKS_CACHE is None:
        path = os.path.join(_HERE, "discipline_books.json")
        try:
            with open(path, encoding="utf-8") as f:
                _DISCIPLINE_BOOKS_CACHE = json.load(f)
        except Exception:
            _DISCIPLINE_BOOKS_CACHE = {}
    return _DISCIPLINE_BOOKS_CACHE


_AUTHORITY_KIND_ALIASES = {
    "ijma": "ijma", "إجماع": "ijma", "الاجماع": "ijma", "الإجماع": "ijma",
    "asbab": "asbab", "أسباب": "asbab", "اسباب": "asbab", "أسباب الخلاف": "asbab",
    "khilaf": "khilaf", "خلاف": "khilaf", "الخلاف": "khilaf", "الخلاف العالي": "khilaf",
}


def authority_books(kind: str, death_max=None):
    """فهرس ضبط: كتب الإجماع / أسباب الخلاف / الخلاف العالي، بطبقات ومبادئ موثّقة."""
    data = _load_discipline_books()
    sections = data.get("sections") or {}
    raw = (kind or "").strip()
    key = _AUTHORITY_KIND_ALIASES.get(raw) or _AUTHORITY_KIND_ALIASES.get(raw.lower())
    if not key:
        for alias, candidate in _AUTHORITY_KIND_ALIASES.items():
            if alias and alias in raw:
                key = candidate
                break
    if not key or key not in sections:
        return {"status": "not_built", "kind": kind,
                "available": {k: v.get("name") for k, v in sections.items()},
                "message": "اطلب ijma للإجماع أو asbab لأسباب الخلاف أو khilaf للخلاف العالي."}
    out = {"status": "ok", "kind": key, "discipline": data.get("discipline")}
    out.update(sections[key])
    return _filter_authority_payload_by_death_max(out, death_max)


def ijma_book_ids():
    """أرقام كتب الإجماع المعتمدة عند بوابة التوثيق لحسم ادعاءات الإجماع."""
    try:
        section = (_load_discipline_books().get("sections") or {}).get("ijma") or {}
        ids = set()
        for layer in section.get("layers") or []:
            for b in layer.get("books") or []:
                if b.get("book_id"):
                    ids.add(str(b["book_id"]))
        return ids
    except Exception:
        return set()


def _shamela_bridge(name: str, args: dict):
    """اعتراض المسار الكسول: بحث مباشر في فهرس الشاملة وقت التشغيل بدل
    فهرسنا الجاهز. يُفعَّل عند مصدر shamela ووجود فهرسها؛ غير ذلك None (سقوط)."""
    if name not in ("search_library", "search_headings"):
        return None
    try:
        from shamela_local_mcp import _library_source
        if _library_source() != "shamela":
            return None
        import shamela_search
        picked = None
        if args.get("book_ids") is not None or args.get("categories"):
            try:
                picked = args.get("book_ids") or _book_ids_for_categories(args.get("categories") or [])
            except Exception:
                picked = args.get("book_ids")
        q = str(args.get("query") or args.get("text") or "")
        r = shamela_search.search(q, mode=str(args.get("mode") or "phrase"),
                                  death_max=args.get("death_max"), death_min=args.get("death_min"),
                                  categories=args.get("categories"), book_ids=picked,
                                  include_alive=bool(args.get("include_alive")),
                                  limit=max(1, int(args.get("limit") or 10)))
        if name == "search_headings":
            r["note"] = ("العناوين عندهم داخل متن الصفحات (بيانات فهرس الشاملة): "
                         "النتائج شواهد متن تشتمل على العنوان — اقرأ الصفحة لالتقاط التبويب.")
        return r
    except Exception:
        return None


def execute_library_tool(name: str, args: dict):
    if name == "madhhab_authorities":
        return madhhab_authorities((args or {}).get("madhhab", ""), death_max=(args or {}).get("death_max"))
    if name == "authority_books":
        return authority_books((args or {}).get("kind", ""), death_max=(args or {}).get("death_max"))
    st = index_status()
    if not st["available"]:
        return {"status": "unavailable",
                "message": "فهرس المكتبة يُبنى الآن لأول مرة وسيكون جاهزًا خلال دقائق؛ أعد المحاولة بعد قليل." if st["building"]
                           else "فهرس المكتبة غير مبني بعد؛ سيُبنى تلقائيًا عند تشغيل التطبيق."}
    idx = get_index()
    a = args or {}
    if name == "search_library":
        return idx.search(a.get("query", ""), mode=a.get("mode", "phrase"), death_max=a.get("death_max"),
                          death_min=a.get("death_min"), categories=a.get("categories"),
                          book_ids=a.get("book_ids"), include_alive=bool(a.get("include_alive")),
                          limit=int(a.get("limit") or 10))
    if name == "search_headings":
        return idx.search_headings(a.get("query", ""), mode=a.get("mode", "phrase"), death_max=a.get("death_max"),
                                   categories=a.get("categories"), book_ids=a.get("book_ids"),
                                   limit=int(a.get("limit") or 10))
    if name == "search_batch":
        return idx.search_batch(a.get("queries") or [], mode=a.get("mode", "phrase"), death_max=a.get("death_max"),
                                categories=a.get("categories"), book_ids=a.get("book_ids"),
                                limit_per_query=int(a.get("limit_per_query") or 5))
    if name == "survey_topic":
        return idx.survey(a.get("term", ""), death_max=a.get("death_max"), categories=a.get("categories"))
    if name == "dossier_topic":
        return idx.dossier_topic(a.get("topic", ""), per_cell=int(a.get("per_cell") or 2),
                                 death_max=a.get("death_max"))
    if name == "ayah_loci":
        return idx.ayah_loci(a.get("surah"), a.get("ayah"), kind=a.get("kind", "all"),
                             limit=int(a.get("limit") or 40), death_max=a.get("death_max"))
    if name == "attestations":
        return idx.attestations(a.get("phrases") or [], limit_works=int(a.get("limit_works") or 12),
                                death_max=a.get("death_max"))
    if name == "hadith_loci":
        return idx.hadith_loci(a.get("text", ""), limit=int(a.get("limit") or 20),
                               death_max=a.get("death_max"))
    if name == "qawaid_search":
        return idx.qawaid_search(a.get("query", ""), limit=int(a.get("limit") or 15),
                                 death_max=a.get("death_max"))
    if name == "creed_search":
        return idx.creed_search(a.get("query", ""), limit=int(a.get("limit") or 12),
                                death_max=a.get("death_max"))
    if name == "tarikh_search":
        return idx.tarikh_search(a.get("query", ""), limit=int(a.get("limit") or 12),
                                 death_max=a.get("death_max"))
    if name == "lugha_search":
        return idx.lugha_search(a.get("word", ""), limit=int(a.get("limit") or 12),
                                death_max=a.get("death_max"))
    if name == "creed_issue":
        return idx.creed_issue(a.get("issue", ""), per_school=int(a.get("per_school") or 4),
                               death_max=a.get("death_max"))
    if name == "fiqh_topics":
        return idx.fiqh_topics(a.get("query", ""))
    if name == "fiqh_topic_locations":
        return idx.fiqh_topic_locations(a.get("topic", ""), madhhab=a.get("madhhab"),
                                        per_madhhab=int(a.get("per_madhhab") or 6),
                                        death_max=a.get("death_max"))
    return {"status": "error", "message": f"unknown tool {name}"}
