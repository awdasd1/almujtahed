#!/usr/bin/env python3
"""بحث مباشر في فهرس Lucene داخل تطبيق الشاملة (المسار الكسول).

قرار المنتج: لا تحويل جماعي ولا فهرس مكرر. نبحث في فهرس الشاملة نفسه
بأدواتهم المدمجة (JRE + Lucene عبر JPype)، والكتاب يُحوَّل إلى صيغتنا
عند أول لمس له فقط (قراءة/تحقق) عبر shamela_link.extract — فيتراكم
عندنا مع الوقت ما تلمسه البحوث فعلًا، ونبقى خفافًا عند التثبيت.

الحقول المستعملة كما هي في فهرسهم: n_body نص مطبّع بمواضع (عبارات
ممكنة)، book_key كلمة رقم الكتاب عندهم، وbook/date قيم رقمية (الكتاب
ووفاة المؤلف) للفلترة. الربط برقمنا عبر خريطة هوية محفوظة يبنيها
shamela_link من مطابقة العناوين.
"""
import json
import os
import re
import sqlite3
import sys
import threading
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

_LOCK = threading.Lock()
_STATE = {"jpype": None, "reader": None, "searcher": None, "sf": None, "root": None,
          "executor": None, "title_reader": None, "title_searcher": None, "title_store": None}


def _total_ram_gb() -> float:
    """ذاكرة الجهاز الكلية بالجيجا (لضبط حجم حوض الجسور وسقف JVM تلقائيًا:
    جهاز 8GB لا يحتمل ثلاثة جسور بسقوف كاملة، وفهرس Lucene نفسه mmap)."""
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / float(1024 ** 3)
    except Exception:
        pass
    try:
        import ctypes

        class _MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_uint32), ("dwMemoryLoad", ctypes.c_uint32),
                        ("ullTotalPhys", ctypes.c_uint64), ("ullAvailPhys", ctypes.c_uint64),
                        ("ullTotalPageFile", ctypes.c_uint64), ("ullAvailPageFile", ctypes.c_uint64),
                        ("ullTotalVirtual", ctypes.c_uint64), ("ullAvailVirtual", ctypes.c_uint64),
                        ("ullAvailExtendedVirtual", ctypes.c_uint64)]

        _ms = _MEMORYSTATUSEX()
        _ms.dwLength = ctypes.sizeof(_ms)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(_ms))
        return _ms.ullTotalPhys / float(1024 ** 3)
    except Exception:
        return 0.0


_RAM_GB = _total_ram_gb()
_LOW_RAM = 0 < _RAM_GB <= 9.5


def _jvm_heap() -> str:
    return os.environ.get("ALMOGHNI_BRIDGE_XMX") or ("512m" if _LOW_RAM else ("640m" if os.name == "nt" else "768m"))

# --- طبقة التوسيع (1.10.270): الجسر كان ينهار تحت التوازي العالي لثلاث علل:
# (1) كل نتيجة تفتح اتصال SQLite ومسح مجلد جديدًا في _part_page،
# (2) مثال StoredFields واحد مشترك يفسد فكّ ضغطه تحت التزامن (DataFormatException)،
# (3) لا ذاكرة للبحوث المتكررة بين الوكلاء والجولات.
_PAGE_TABLES: dict = {}          # their_id -> {seq: (part, page)}
_PAGE_TABLE_ORDER: list = []     # LRU أسماء الكتب المحمّلة
_PAGE_TABLE_MAX = 96
_TITLE_PAGE_TABLES: dict = {}    # their_id -> {title_id: seq}
_TITLE_TABLE_ORDER: list = []
_DB_PATHS: dict = {}             # their_id -> مسار قاعدة الكتاب عندهم
_T2O = {"sig": None, "inv": {}}
from collections import OrderedDict as _OD
_RESULT_CACHE: "_OD" = _OD()     # مفتاح البحث -> النتيجة
_CACHE_LOCK = threading.Lock()
_CACHE_MAX = 1024


def _cache_query_key(query: str) -> str:
    """تطبيع مفتاح كاش Lucene (إزالة التشكيل والمسافات الزائدة) لتعظيم إصابات الكاش (1.10.953)."""
    s = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", str(query or ""))
    return re.sub(r"\s+", " ", s).strip()


def _title_page_table(tid: int) -> dict:
    """جدول مواضع عناوين الأبواب للكتاب {their_title_id: page_seq} بقضية واحدة (LRU)."""
    tab = _TITLE_PAGE_TABLES.get(tid)
    if tab is not None:
        return tab
    tab = {}
    book_db = _book_db_path(tid)
    if book_db:
        try:
            con = sqlite3.connect(f"file:{book_db}?mode=ro", uri=True)
            for ttid, tpage in con.execute("SELECT id, page FROM title"):
                tab[int(ttid)] = int(tpage or 0)
            con.close()
        except Exception:
            tab = {}
    _TITLE_PAGE_TABLES[tid] = tab
    _TITLE_TABLE_ORDER.append(tid)
    while len(_TITLE_TABLE_ORDER) > _PAGE_TABLE_MAX:
        _TITLE_PAGE_TABLES.pop(_TITLE_TABLE_ORDER.pop(0), None)
    return tab


def is_available() -> bool:
    """فحص سريع لجاهزية فهرس الشاملة (store/page + JRE) دون إقلاع JVM."""
    if _STATE.get("reader") is not None:
        return True
    try:
        import shamela_link as SL
        root = SL.find_shamela_root()
        db_dir = SL.data_database_dir()
        if not root or not db_dir:
            return False
        if not (db_dir / "store" / "page").exists():
            return False
        jvm, jars = SL._find_jvm_and_jars(root)
        return bool(jvm and jars)
    except Exception:
        return False


def _their2our(id_map: dict) -> dict:
    sig = (len(id_map), id(id_map))
    if _T2O["sig"] != sig:
        _T2O["inv"] = {v: k for k, v in id_map.items()}
        _T2O["sig"] = sig
    return _T2O["inv"]


def _book_db_path(tid: int):
    if tid in _DB_PATHS:
        return _DB_PATHS[tid]
    import shamela_link as SL
    _dbd = SL.data_database_dir()
    found = next(iter(__import__("glob").glob(
        str(_dbd / "book" / "*" / f"{tid}.db"))), None) if _dbd else None
    _DB_PATHS[tid] = found
    return found


def _page_table(tid: int) -> dict:
    """جدول صفحات الكتاب كله بقضية واحدة، يُحمَّل مرة ويُخزَّن (LRU)."""
    tab = _PAGE_TABLES.get(tid)
    if tab is not None:
        return tab
    tab = {}
    book_db = _book_db_path(tid)
    if book_db:
        try:
            con = sqlite3.connect(f"file:{book_db}?mode=ro", uri=True)
            for pid, part, pnum in con.execute("SELECT id, part, page FROM page"):
                tab[int(pid)] = (str(part or ""), int(pnum or 0))
            con.close()
        except Exception:
            tab = {}
    _PAGE_TABLES[tid] = tab
    _PAGE_TABLE_ORDER.append(tid)
    while len(_PAGE_TABLE_ORDER) > _PAGE_TABLE_MAX:
        _PAGE_TABLES.pop(_PAGE_TABLE_ORDER.pop(0), None)
    return tab


_DOC_INDEX_CACHE: dict = {}


def _doc_indexes_for_book(jpype, reader, tid: int) -> dict:
    """{seq: docIndex} لكتاب واحد بقفزة بادئة في مصطلحات id — بلا مسح."""
    cached = _DOC_INDEX_CACHE.get(tid)
    if cached is not None:
        return cached
    docs = {}
    BytesRef = jpype.JClass("org.apache.lucene.util.BytesRef")
    JByte = jpype.JByte
    JArray = jpype.JArray
    prefix = f"{int(tid)}-"
    target = BytesRef(JArray(JByte)(prefix.encode("utf-8")))
    for leaf_ctx in reader.leaves():
        leaf = leaf_ctx.reader()
        terms = leaf.terms("id")
        if terms is None:
            continue
        it = terms.iterator()
        base = int(leaf_ctx.docBase)
        it.seekCeil(target)
        term = it.term()
        while term is not None:
            s = term.utf8ToString()
            if not s.startswith(prefix):
                break
            try:
                seq = int(s[len(prefix):])
            except ValueError:
                term = it.next()
                continue
            postings = it.postings(None)
            while True:
                d = int(postings.nextDoc())
                if d == 2147483647:
                    break
                docs[seq] = base + d
            term = it.next()
    if len(_DOC_INDEX_CACHE) >= 6:
        _DOC_INDEX_CACHE.pop(next(iter(_DOC_INDEX_CACHE)), None)
    _DOC_INDEX_CACHE[tid] = docs
    return docs


def _fetch_pages_local(tid: int, seqs) -> dict:
    """نصوص صفحات بعينها من مخزن الشاملة: أساس الكتب الافتراضية —
    تُقرأ الصفحة من فهرسهم عند اللمس فلا استخراج ولا تكرار نصوص."""
    try:
        reader = _ensure_reader()
        if reader is None:
            return {"status": "error", "message": "جسر الشاملة غير جاهز",
                    "pages": {}}
        jpype = _STATE["jpype"]
        sf = _STATE["sf"]
        docs = _doc_indexes_for_book(jpype, reader, int(tid))
        out = {}
        for seq in seqs or []:
            di = docs.get(int(seq))
            if di is None:
                continue
            doc = sf.document(di)
            foot = doc.get("foot")
            out[str(int(seq))] = {
                "body": str(doc.get("body") or ""),
                "footnotes": str(foot) if foot else None,
            }
        return {"status": "ok", "pages": out}
    except Exception as exc:
        return {"status": "error", "message": str(exc)[:200], "pages": {}}


def fetch_pages(tid: int, seqs) -> dict:
    """جلب صفحات كتاب عبر حوض الجسور إن قام، وإلا محليًا."""
    seqs = [int(s) for s in (seqs or [])][:200]
    if not seqs:
        return {"status": "ok", "pages": {}}
    if os.environ.get("ALMOGHNI_BRIDGE_WORKER") != "1" and _POOL_N > 0:
        if not _POOL["started"]:
            _pool_start()
        if _POOL["workers"]:
            try:
                r = _pool_route({"op": "pages", "tid": int(tid),
                                 "seqs": seqs})
                if r and r.get("status") == "ok":
                    return r
            except Exception:
                pass
    return _fetch_pages_local(int(tid), seqs)


def _attach():
    import jpype
    if not jpype.isJVMStarted():
        return False
    try:
        if not jpype.isThreadAttachedToJVM():
            jpype.attachThreadToJVM()
    except Exception:
        pass
    return True


def _ensure_reader():
    """فتح قارئ فهرس الشاملة (مرة واحدة، ويُجدَّد عند تغيّر المقاطع).
    مصدر الفهرس: مرآتنا الداخلية إن اكتملت، وإلا تثبيت الشاملة نفسه؛
    والـ JRE/Lucene يُستعاران دائمًا من تثبيت الشاملة."""
    import shamela_link as SL
    app_root = SL.find_shamela_root()
    db_dir = SL.data_database_dir()
    if not app_root or not db_dir:
        return None
    store = db_dir / "store" / "page"
    if not store.exists():
        return None
    with _LOCK:
        if _STATE["reader"] is not None and _STATE.get("store") == str(store):
            try:
                import jpype
                if _attach():
                    DirectoryReader = jpype.JClass("org.apache.lucene.index.DirectoryReader")
                    newer = DirectoryReader.openIfChanged(_STATE["reader"])
                    if newer is not None:
                        _STATE["reader"] = newer
                        _STATE["searcher"] = _new_searcher(jpype, newer)
                        _STATE["sf"] = newer.storedFields()
            except Exception:
                pass
            return _STATE["reader"]
        try:
            import jpype  # type: ignore
        except ImportError:
            # لا تثبيت من الإنترنت وقت التشغيل أبدًا: كان كل عامل جسر على
            # ويندوز (حيث غابت jpype1 عن حزمة المتطلبات) يحاول تثبيتها
            # عند كل بحث فيتعلّق دقائق ثم يموت. تُشحن مع التطبيق، وغيابها
            # يُشخَّص فورًا في bridge_diagnostics بدل التعليق الصامت.
            _LAST_ERROR.update({
                "message": "jpype1 غير مثبّتة في بيئة التشغيل — جسر الشاملة "
                           "متوقف (أعد تثبيت التطبيق أو ثبّتها في بيئته)",
                "at": __import__("time").time()})
            return None
        jvm, jars = SL._find_jvm_and_jars(app_root)
        root = app_root
        if not jvm or not jars:
            return None
        if not jpype.isJVMStarted():
            # سقف ذاكرة متواضع لكل JVM: مع تعدد جسور العمال لا يجوز أن
            # يستأثر كلٌّ منها بربع ذاكرة الجهاز؛ الفهرس نفسه mmap خارج الكومة.
            # أجهزة ≤9.5GB تأخذ سقفًا أخف (512m) تلقائيًا.
            jpype.startJVM(jvm, f"-Xmx{_jvm_heap()}", classpath=jars, convertStrings=True)
        _attach()
        # نطاق وكيل قد يتجاوز ألف كتاب؛ سقف BooleanQuery الافتراضي 1024
        # كان يُسقط البحث إلى مسح ملفات مع استخراج كسول (دقائق بدل ثوانٍ).
        try:
            jpype.JClass("org.apache.lucene.search.BooleanQuery").setMaxClauseCount(65536)
        except Exception:
            pass
        Paths = jpype.JClass("java.nio.file.Paths")
        FSDirectory = jpype.JClass("org.apache.lucene.store.FSDirectory")
        DirectoryReader = jpype.JClass("org.apache.lucene.index.DirectoryReader")
        reader = DirectoryReader.open(FSDirectory.open(Paths.get(str(store))))
        _STATE.update({
            "jpype": jpype, "reader": reader,
            "searcher": _new_searcher(jpype, reader),
            "sf": reader.storedFields(), "root": root, "store": str(store),
        })
        return reader


def _new_searcher(jpype, reader):
    """داخل عامل جسر (عملية مستقلة تجيب طلبًا واحدًا كل مرة) نمنح الباحث
    مجمّع خيوط جافا صغيرًا فيتوازى الاستعلام الواحد عبر مقاطع الفهرس.
    في العملية الأم (احتياطي محلي) باحث عادي: المجمّع المشترك أغرق تحت
    تزامن بحوث كثيرة كما أظهر قياس الضغط."""
    IndexSearcher = jpype.JClass("org.apache.lucene.search.IndexSearcher")
    if os.environ.get("ALMOGHNI_BRIDGE_WORKER") == "1":
        if _STATE.get("executor") is None:
            try:
                Executors = jpype.JClass("java.util.concurrent.Executors")
                _STATE["executor"] = Executors.newFixedThreadPool(4)
            except Exception:
                _STATE["executor"] = None
        if _STATE.get("executor") is not None:
            try:
                return IndexSearcher(reader, _STATE["executor"])
            except Exception:
                pass
    return IndexSearcher(reader)


def warm():
    """تسخين الجسر عند إقلاع الخادم: تشغيل جسور العمال وتسخينها، حتى لا
    تدفع الجولة الأولى كلفة الإقلاع البارد متزامنة مع تزاحم الوكلاء.
    داخل عامل: تسخين محلي فقط."""
    if os.environ.get("ALMOGHNI_BRIDGE_WORKER") == "1":
        try:
            if _ensure_reader() is None:
                return False
            _ours()
            _search_local("الغناء", mode="words", limit=1)
            return True
        except Exception:
            return False
    if _pool_start():
        return True
    try:
        if _ensure_reader() is None:
            return False
        _ours()
        import shamela_link as SL
        SL.ensure_id_map()
        _search_local("الغناء", mode="words", limit=1)
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# تجميع الجسور المتوازية: عمليات عاملة لكل منها JVM وقارئها، توزَّع عليها
# الطلبات (الأقل انشغالًا أولًا) وتُجمع الأجوبة. الفهرس واحد للقراءة فقط،
# فلا تجزئة ولا دمج نتائج — كل جسر يرى الفهرس كاملًا ويجيب عن طلبه كاملًا.
# ---------------------------------------------------------------------------
import atexit as _atexit
import queue as _queue
import subprocess as _subprocess
import tempfile as _tempfile

_POOL = {"workers": [], "lock": threading.Lock(), "started": False}
_POOL_FAIL = {"n": 0, "until": 0.0}
try:
    # على الأجهزة ضعيفة الذاكرة (<= 9.5GB) جسر واحد فقط؛ على ويندوز ذي الذاكرة الكافية
    # (مثل 16GB) عاملان متوازيان (2 × 640m = 1.28GB) حتى لا تصطف fiqh_dossier وhadith_dossier
    # في طابور واحد؛ وعلى ماك/لينكس واسع الذاكرة 3 عمال.
    _default_pool = 1 if _LOW_RAM else (2 if os.name == "nt" else 3)
    _POOL_N = int(os.environ.get("ALMOGHNI_BRIDGE_WORKERS") or _default_pool)
except Exception:
    _POOL_N = 1 if _LOW_RAM else (2 if os.name == "nt" else 3)


class _BridgeWorker:
    def __init__(self, idx: int):
        self.idx = idx
        self.busy = 0
        self.lock = threading.Lock()
        self.resp: "_queue.Queue" = _queue.Queue()
        self.proc = None
        self._spawn()

    def _spawn(self):
        env = dict(os.environ)
        env["ALMOGHNI_BRIDGE_WORKER"] = "1"
        log_path = Path(_tempfile.gettempdir()) / f"almoghni-bridge-{self.idx}.log"
        try:
            err = open(log_path, "ab")
        except Exception:
            err = _subprocess.DEVNULL
        self.proc = _subprocess.Popen(
            [sys.executable, "-u", str(Path(__file__).resolve().parent / "shamela_bridge_worker.py")],
            stdin=_subprocess.PIPE, stdout=_subprocess.PIPE, stderr=err,
            env=env, text=True, encoding="utf-8", bufsize=1)

        def _pump():
            try:
                for line in self.proc.stdout:
                    self.resp.put(line)
            except Exception:
                pass
            self.resp.put(None)  # علامة موت العامل

        threading.Thread(target=_pump, daemon=True, name=f"bridge-pump-{self.idx}").start()

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def request(self, payload: dict, timeout: float = 300.0) -> dict:
        with self.lock:
            if not self.alive():
                self._spawn()
            self.proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
            line = self.resp.get(timeout=timeout)
            if line is None:
                raise RuntimeError("bridge worker died")
            return json.loads(line)

    def kill(self):
        try:
            if self.proc is not None:
                self.proc.kill()
        except Exception:
            pass


def _reap_orphan_workers() -> int:
    """حصد عمال جسور يتامى (PPID=1) من جلسات سابقة قبل تشغيل حوضنا.

    العامل الجديد يموت بموت أبيه بحارس داخلي، لكن نسخًا من أبنية أقدم
    بلا حارس قد تبقى؛ هذا الحصد عند بدء الحوض يمنع تراكمها عبر الجلسات.
    POSIX فقط، وأي خطأ يُبتلع حتى لا يعطّل بدء البحث.
    """
    if os.name != "posix":
        return 0
    reaped = 0
    try:
        out = _subprocess.run(
            ["ps", "-axo", "pid=,ppid=,command="],
            capture_output=True, text=True, timeout=10).stdout
        for line in out.splitlines():
            parts = line.strip().split(None, 2)
            if len(parts) < 3:
                continue
            pid_s, ppid_s, cmd = parts
            if ppid_s != "1" or "shamela_bridge_worker.py" not in cmd:
                continue
            try:
                pid = int(pid_s)
                if pid == os.getpid():
                    continue
                os.kill(pid, 15)
                reaped += 1
            except Exception:
                continue
    except Exception:
        return reaped
    if reaped:
        print(f"🧹 [Bridge Pool] حُصد {reaped} عامل جسر يتيم من جلسات سابقة", flush=True)
    return reaped


def _pool_start() -> bool:
    """تشغيل عمال الجسور مرة واحدة + نبض تسخين لكل عامل. False إن تعذّر."""
    if _POOL_N <= 0 or os.environ.get("ALMOGHNI_BRIDGE_WORKER") == "1":
        return False
    with _POOL["lock"]:
        if _POOL["started"]:
            return bool(_POOL["workers"])
        _POOL["started"] = True
        _reap_orphan_workers()
        print(f"🌉 [Shamela Bridge] حوض جسور: {_POOL_N} عاملًا، سقف JVM {_jvm_heap()}، "
              f"ذاكرة الجهاز {_RAM_GB:.0f}GB{' (وضع خفيف تلقائي)' if _LOW_RAM else ''}", flush=True)
        try:
            _POOL["workers"] = [_BridgeWorker(i) for i in range(_POOL_N)]
        except Exception:
            _POOL["workers"] = []
            return False

        def _shutdown():
            for w in _POOL["workers"]:
                w.kill()

        _atexit.register(_shutdown)
    ok = 0
    for w in _POOL["workers"]:
        try:
            if w.request({"ping": 1}, timeout=180).get("pong"):
                ok += 1
        except Exception:
            pass
    if ok:
        print(f"🌉 [Bridge Pool] {_POOL_N} جسور شاملة متوازية جاهزة (أجاب {ok})", flush=True)
    return ok > 0


def _pool_route(payload: dict) -> dict:
    with _POOL["lock"]:
        workers = [w for w in _POOL["workers"] if w.alive()]
        if not workers:
            workers = _POOL["workers"]
        w = min(workers, key=lambda x: x.busy)
        w.busy += 1
    try:
        return w.request(payload)
    finally:
        with _POOL["lock"]:
            w.busy -= 1


def _bytesref(jpype, s: str):
    return jpype.JClass("org.apache.lucene.util.BytesRef")(jpype.JArray(jpype.JByte)(s.encode("utf-8")))


def _book_id_filter(jpype, id_map, book_ids):
    """فلتر نطاق الكتب في Lucene: TermInSetQuery لا سقف له عند آلاف الكتب،
    وخلاف BooleanQuery ببند SHOULD لكل كتاب (ينهار عند 1025)."""
    tids, seen = [], set()
    for oid in book_ids or []:
        tid = id_map.get(str(oid))
        if tid is None:
            continue
        s = str(tid)
        if s in seen:
            continue
        seen.add(s)
        tids.append(s)
    if not tids:
        return None
    try:
        TermInSetQuery = jpype.JClass("org.apache.lucene.search.TermInSetQuery")
        lst = jpype.JClass("java.util.ArrayList")()
        for s in tids:
            lst.add(_bytesref(jpype, s))
        return TermInSetQuery("book_key", lst)
    except Exception:
        pass
    Term = jpype.JClass("org.apache.lucene.index.Term")
    TermQuery = jpype.JClass("org.apache.lucene.search.TermQuery")
    Builder = jpype.JClass("org.apache.lucene.search.BooleanQuery$Builder")
    Occur = jpype.JClass("org.apache.lucene.search.BooleanClause$Occur")
    try:
        jpype.JClass("org.apache.lucene.search.BooleanQuery").setMaxClauseCount(
            max(1024, len(tids) + 16))
    except Exception:
        pass
    fb = Builder()
    for s in tids:
        fb.add(TermQuery(Term("book_key", _bytesref(jpype, s))), Occur.SHOULD)
    return fb.build()


_OURS_CACHE = None


def _ours() -> dict:
    """{our_id: {title, author, death, category, rel_path}} من كتالوجنا (يُخزَّن)."""
    global _OURS_CACHE
    if _OURS_CACHE is not None:
        return _OURS_CACHE
    import shamela_link as SL
    out = {}
    p = SL._catalog_path()
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        for bid, rel, title, author, death, cat in con.execute(
                "SELECT book_id, rel_path, title_ar, main_author_name_ar,"
                " main_author_death_hijri, category_name_ar FROM books"):
            out[int(bid)] = {"rel_path": str(rel or ""), "title": str(title or ""),
                             "author": str(author or ""), "death": death,
                             "category": str(cat or "")}
        con.close()
    except Exception:
        pass
    _OURS_CACHE = out
    return out


def _book_meta(our_id: int) -> dict:
    return _ours().get(int(our_id)) or {}


def _id_map_cached() -> dict:
    """خريطة الهوية تُقرأ من قرصها مرة وتُجدَّد ببصمة زمن الملف فقط؛ كانت
    تُقرأ وتُحلَّل كاملة مع كل بحث فصارت ضريبة ثابتة حتى على ضربات الذاكرة."""
    import shamela_link as SL
    try:
        sig = SL._id_map_file().stat().st_mtime_ns
    except Exception:
        sig = None
    if _STATE.get("idmap") is not None and _STATE.get("idmap_sig") == sig:
        return _STATE["idmap"]
    m = SL.ensure_id_map()
    _STATE["idmap"] = m
    _STATE["idmap_sig"] = sig
    return m


_MODERN_DEMOTE_TOKENS = ("مجلات", "دوريات", "فتاوى", "معاصر", "بحوث", "رسائل جامعية")
_AUDIO_TRANSCRIPT_TOKENS = ("الشرح الصوتي", "شرح صوتي", "اللقاء الشهري", "نور على الدرب", "دروس صوتية", "أحمد الخليل", "مفرغ", "فتاوى اللجنة")
_HEADING_BOOST_PREFIX = ("باب", "فصل", "مسألة", "مسالة", "كتاب", "حكم", "مبحث", "فرع", "تنبيه")
_GEO_CATS = {"البلدان والرحلات", "الأنساب والقبائل"}
_LEX_CATS = {"الغريب والمعاجم", "كتب اللغة"}
_AUTHORITY_IDS_CACHE = None


def _authority_book_ids() -> set:
    """أرقام أمهات المذاهب وكتب الإجماع والخلاف العالي المعتمدة (تُحمَّل مرة واحدة)."""
    global _AUTHORITY_IDS_CACHE
    if _AUTHORITY_IDS_CACHE is not None:
        return _AUTHORITY_IDS_CACHE
    ids = set()
    for fname in ("madhhab_authority.json", "discipline_books.json"):
        fp = _HERE / fname
        if not fp.exists():
            continue
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        buckets = (data.get("madahib") or {}).values() if "madahib" in data else (data.get("sections") or {}).values()
        for sec in buckets:
            for lay in (sec.get("layers") or []):
                for b in (lay.get("books") or []):
                    bid = b.get("book_id")
                    if bid:
                        try:
                            ids.add(int(bid))
                        except Exception:
                            pass
    _AUTHORITY_IDS_CACHE = ids
    return ids


def _pdf_book_ids() -> frozenset:
    """مجموعة أرقام الكتب ذات النسخة المصوّرة PDF في الشاملة لترجيح الطبعة المصوّرة."""
    try:
        import shamela_pdf as _spdf
        return _spdf.pdf_book_ids()
    except Exception:
        return frozenset()


def _scholarly_rerank(rows, requested_categories=None, include_alive=False, limit=10, book_ids=None):
    """ترتيب علمي طبقي على مرشحي Lucene:
    يرجّح أمهات المذاهب المعتمدة (المغني، الإنصاف، المجموع، البدائع، المدونة...)
    والطبعات ذات النسخة المصوّرة PDF (1.10.949) والمتقدمين (ت ≤ 700 ثم 701–1100)،
    ويؤخّر التفريغات الصوتية والمجلات والفتاوى المعاصرة ما لم تُطلب صراحةً."""
    if not rows:
        return []
    req_cats = set(requested_categories or [])
    req_allows_modern = bool(include_alive) or any(
        any(tok in str(c) for tok in _MODERN_DEMOTE_TOKENS) for c in req_cats
    )
    auth_ids = _authority_book_ids()
    pdf_ids = _pdf_book_ids()
    strict_few_books = bool(book_ids) and len(book_ids) <= 3
    scored = []
    for idx, r in enumerate(rows):
        base = float(r.get("score") or 0.0)
        cat = str(r.get("category") or "")
        title = str(r.get("title") or "")
        try:
            bid_int = int(r.get("book_id") or 0)
        except Exception:
            bid_int = 0
        death_raw = r.get("author_death_hijri")
        death = int(death_raw) if str(death_raw or "").isdigit() else 99999
        mult = 1.0
        if bid_int in auth_ids:
            mult *= 1.45
        if bid_int in pdf_ids:
            mult *= 1.16
        # توحيد طبعات الصحيحين والسنن وأمهات المذاهب على النسخ المصوّرة الكاملة المعتمدة (1.10.951)
        if not strict_few_books:
            try:
                import shamela_pdf as _spdf_rr
                _canon_rr = _spdf_rr.CANONICAL_EDITION_IDS
                _sec_rr = _spdf_rr.SECONDARY_EDITION_IDS
            except Exception:
                _canon_rr = frozenset({1228, 1481})
                _sec_rr = frozenset({1458, 683})
            if bid_int in _canon_rr:
                mult *= 1.25
            elif bid_int in _sec_rr:
                mult *= 0.80
        if any(tok in title for tok in _AUDIO_TRANSCRIPT_TOKENS):
            mult *= 0.48
        elif not req_allows_modern:
            if any(tok in cat for tok in _MODERN_DEMOTE_TOKENS) or death >= 99999:
                mult *= 0.72
            elif death <= 700:
                mult *= 1.18
            elif death <= 1100:
                mult *= 1.08
        else:
            if death <= 700:
                mult *= 1.10
            elif death <= 1100:
                mult *= 1.04
        scored.append((base * mult, -idx, r))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    if strict_few_books:
        return [item[2] for item in scored[:int(limit)]]
    # تنويع أولي: لا يحتكر كتاب واحد أكثر من 3 نتائج في الصدارة
    per_book_cap = 3 if int(limit) <= 20 else 5
    picked, overflow, counts = [], [], {}
    for _, _, r in scored:
        bid = r.get("book_id")
        c = counts.get(bid, 0)
        if c < per_book_cap:
            counts[bid] = c + 1
            picked.append(r)
            if len(picked) >= int(limit):
                break
        else:
            overflow.append(r)
    if len(picked) < int(limit):
        picked.extend(overflow[:int(limit) - len(picked)])
    return picked[:int(limit)]


def _death_passes(death_raw, death_max=None, death_min=None, include_alive=False):
    """فحص صارم لسنة وفاة المؤلف:
    - عند عدم تحديد أي حد زمني (death_max و death_min كلاهما None): يمر الكل.
    - إذا كانت سنة الوفاة مجهولة أو معاصرة (None أو 0 أو >= 9999): لا يمر إلا عند include_alive=True.
    - إذا كانت سنة الوفاة معروفة (1..9998): يُلزم التقيد بسقف death_max وحد death_min دائمًا."""
    if death_max is None and death_min is None:
        return True
    s = str(death_raw if death_raw is not None else "").strip()
    d = int(s) if s.isdigit() else 99999
    if d <= 0 or d >= 9999:
        return bool(include_alive)
    if death_max is not None and d > int(death_max):
        return False
    if death_min is not None and d < int(death_min):
        return False
    return True


def _resolve_scope_book_ids(book_ids=None, categories=None, death_max=None,
                            death_min=None, include_alive=False):
    """ترجمة فلاتر التصنيف وسقف الوفاة إلى قائمة book_ids قبل استعلام Lucene
    حتى لا تسقط كتب المتقدمين خلف طوفان نتائج المعاصرين قبل الفلترة البعدية."""
    if not categories and death_max is None and death_min is None:
        return list(book_ids) if book_ids else None
    ours = _ours()
    if not ours:
        return list(book_ids) if book_ids else None
    cat_set = set(categories or [])
    base_ids = [int(b) for b in book_ids] if book_ids else list(ours.keys())
    out = []
    for bid in base_ids:
        m = ours.get(bid)
        if m is None:
            continue
        if cat_set and (m.get("category") or "") not in cat_set:
            continue
        if not _death_passes(m.get("death"), death_max=death_max, death_min=death_min, include_alive=include_alive):
            continue
        out.append(bid)
    return out


def _ensure_title_reader():
    """فتح قارئ فهرس عناوين الأبواب الحقيقي في الشاملة (store/title — ٤ ملايين عنوان)."""
    base = _ensure_reader()
    if base is None:
        return None
    import shamela_link as SL
    db_dir = SL.data_database_dir()
    if not db_dir:
        return None
    tstore = db_dir / "store" / "title"
    if not tstore.exists():
        return None
    with _LOCK:
        if _STATE.get("title_reader") is not None and _STATE.get("title_store") == str(tstore):
            return _STATE["title_reader"]
        jpype = _STATE["jpype"]
        _attach()
        try:
            J = jpype.JClass
            FSDir = J("org.apache.lucene.store.FSDirectory")
            Paths = J("java.nio.file.Paths")
            DirReader = J("org.apache.lucene.index.DirectoryReader")
            tr = DirReader.open(FSDir.open(Paths.get(str(tstore))))
            _STATE["title_reader"] = tr
            _STATE["title_searcher"] = _new_searcher(jpype, tr)
            _STATE["title_store"] = str(tstore)
            return tr
        except Exception:
            return None


def _search_local(query, mode="phrase", death_max=None, death_min=None, categories=None,
                  book_ids=None, include_alive=False, limit=10):
    """التنفيذ المحلي المباشر في فهرس الشاملة (JVM هذه العملية)."""
    reader = _ensure_reader()
    if reader is None:
        return {"status": "error", "message": "shamela lucene unavailable", "results": []}
    import shamela_link as SL
    import shamela_local_mcp as _MCP
    jpype = _STATE["jpype"]
    _attach()
    J = jpype.JClass
    # حقل body عندهم مصطلحاته بتطبيع قريب من تطبيعنا (حذف تشكيل وتوحيد
    # حروف) — وm_body (جذور صرفية) للبحث الجذري mode="root" أو التوسيع عند الجفاف.
    q_text = _MCP.clean_arabic_text(query or "")
    tokens = [re.sub(r"[^\w]", "", t) for t in q_text.split()]
    tokens = [t for t in tokens if t]
    if not tokens:
        return {"status": "error", "message": "empty query", "results": []}

    eff_book_ids = _resolve_scope_book_ids(
        book_ids=book_ids, categories=categories,
        death_max=death_max, death_min=death_min, include_alive=include_alive)
    if eff_book_ids is not None and len(eff_book_ids) == 0:
        return {"status": "ok", "query": query, "mode": mode, "effective_mode": mode,
                "count": 0, "total_hits": 0, "results": [],
                "coverage": {"returned": 0, "limit": limit, "books_in_scope": 0,
                             "note": "لا توجد كتب مطابقة للقيود المحددة (التصنيف/سقف الوفاة)."}}

    Term = J("org.apache.lucene.index.Term")
    Builder = J("org.apache.lucene.search.BooleanQuery$Builder")
    Occur = J("org.apache.lucene.search.BooleanClause$Occur")

    def _build(field, qmode):
        b = Builder()
        if qmode == "smart":
            for t in tokens:
                b.add(J("org.apache.lucene.search.TermQuery")(Term(field, _bytesref(jpype, t))), Occur.MUST)
            if len(tokens) > 1:
                PhraseQuery = J("org.apache.lucene.search.PhraseQuery")
                pq = PhraseQuery.Builder()
                for t in tokens:
                    pq.add(Term(field, _bytesref(jpype, t)))
                b.add(pq.build(), Occur.SHOULD)
        elif qmode == "phrase" and len(tokens) > 1:
            PhraseQuery = J("org.apache.lucene.search.PhraseQuery")
            pq = PhraseQuery.Builder()
            for t in tokens:
                pq.add(Term(field, _bytesref(jpype, t)))
            b.add(pq.build(), Occur.MUST)
        elif qmode == "any":
            for t in tokens:
                b.add(J("org.apache.lucene.search.TermQuery")(Term(field, _bytesref(jpype, t))), Occur.SHOULD)
            try:
                b.setMinimumNumberShouldMatch(1)
            except Exception:
                pass
        else:  # words / root / boolean
            for t in tokens:
                b.add(J("org.apache.lucene.search.TermQuery")(Term(field, _bytesref(jpype, t))), Occur.MUST)
        return b

    # فلتر نطاق الكتب: أرقامنا → أرقامهم عبر خريطة الهوية
    id_map = _id_map_cached()  # {our_id(str): their_id}
    filt = _book_id_filter(jpype, id_map, eff_book_ids) if eff_book_ids else None
    if eff_book_ids and filt is None:
        return {"status": "ok", "query": query, "mode": mode, "effective_mode": mode,
                "count": 0, "total_hits": 0, "results": [],
                "coverage": {"returned": 0, "limit": limit, "books_in_scope": 0,
                             "note": "كتب النطاق غير مربوطة بفهرس الشاملة."}}

    def _full_query(field, qmode):
        bb = _build(field, qmode)
        if filt is not None:
            bb.add(filt, Occur.FILTER)
        return bb.build()

    searcher = _STATE["searcher"]
    fetch = max(int(limit) * 6, 48)

    def _total_hits_val(h):
        try:
            th = h.totalHits
            return int(th.value) if hasattr(th, "value") else int(th)
        except Exception:
            return len(h.scoreDocs)

    def _run_search():
        _sf = _STATE["reader"].storedFields()
        eff_mode = mode
        if mode == "root":
            _hits = searcher.search(_full_query("m_body", "words"), fetch)
            eff_mode = "root"
        else:
            _hits = searcher.search(_full_query("body", mode), fetch)
            if _total_hits_val(_hits) == 0 and mode != "phrase":
                _hits = searcher.search(_full_query("m_body", "words"), fetch)
                eff_mode = "root"
        return _hits, _sf, eff_mode

    try:
        hits, sf, eff_mode = _run_search()
    except Exception:
        hits, sf, eff_mode = _run_search()
    their2our = _their2our(id_map)
    total_hits = _total_hits_val(hits)

    def _part_page(tid: int, seq: int):
        return _page_table(tid).get(seq, ("", 0))

    raw_out, seen = [], set()
    for sd in hits.scoreDocs:
        doc = sf.document(int(sd.doc))
        idv = str(doc.get("id") or "")
        if "-" not in idv:
            continue
        tid_s, seq_s = idv.rsplit("-", 1)
        try:
            tid, seq = int(tid_s), int(seq_s)
        except ValueError:
            continue
        our_id = their2our.get(tid)
        if our_id is None:
            continue
        if (our_id, seq) in seen:
            continue
        meta = _book_meta(our_id)
        death = meta.get("death")
        if not _death_passes(death, death_max=death_max, death_min=death_min, include_alive=include_alive):
            continue
        if categories:
            if (meta.get("category") or "") not in categories:
                continue
        seen.add((our_id, seq))
        part, pnum = _part_page(tid, seq)
        body = " ".join(re.sub(r"<[^>]+>", " ", str(doc.get("body") or "")).split())
        _at = -1
        for _tok in tokens:
            _i = body.find(_tok)
            if _i >= 0 and (_at < 0 or _i < _at):
                _at = _i
        snippet = body[max(0, _at - 120):(_at + 560)] if _at >= 0 else body[:480]
        raw_out.append({
            "book_id": int(our_id), "shamela_id": tid,
            "title": meta.get("title") or "", "author": meta.get("author") or "",
            "author_death_hijri": death, "category": meta.get("category") or "",
            "rel_path": meta.get("rel_path") or "",
            "part": part, "page_num": pnum,
            "page_id": int(our_id) * 1000000 + seq,
            "snippet": snippet, "score": round(float(sd.score), 3),
            "_seq": seq,
        })
    out = _scholarly_rerank(
        raw_out, requested_categories=categories,
        include_alive=include_alive, limit=int(limit), book_ids=book_ids)
    return {"status": "ok", "query": query, "mode": mode, "effective_mode": eff_mode,
            "count": len(out), "total_hits": total_hits, "results": out,
            "coverage": {"returned": len(out), "limit": limit, "total_hits": total_hits,
                         "books_in_scope": len(eff_book_ids) if eff_book_ids is not None else len(_ours()),
                         "note": "بحث مباشر في فهرس الشاملة (متن مفصول عن الحاشية + ترتيب طبقي علمي)"}}


def _search_headings_local(query, mode="phrase", death_max=None, death_min=None,
                           categories=None, book_ids=None, include_alive=False,
                           limit=10, demote_lexica=True):
    """بحث حقيقي في فهرس عناوين الأبواب (store/title — ٤ ملايين عنوان)."""
    treader = _ensure_title_reader()
    if treader is None:
        r = _search_local(query, mode=mode, death_max=death_max, death_min=death_min,
                          categories=categories, book_ids=book_ids,
                          include_alive=include_alive, limit=limit)
        r["source"] = "page_fallback"
        return r
    import shamela_local_mcp as _MCP
    jpype = _STATE["jpype"]
    _attach()
    J = jpype.JClass
    q_text = _MCP.clean_arabic_text(query or "")
    tokens = [re.sub(r"[^\w]", "", t) for t in q_text.split()]
    tokens = [t for t in tokens if t]
    if not tokens:
        return {"status": "error", "message": "empty query", "results": []}

    eff_book_ids = _resolve_scope_book_ids(
        book_ids=book_ids, categories=categories,
        death_max=death_max, death_min=death_min, include_alive=include_alive)
    if eff_book_ids is not None and len(eff_book_ids) == 0:
        return {"status": "ok", "query": query, "mode": mode, "source": "store/title",
                "count": 0, "results": []}

    Term = J("org.apache.lucene.index.Term")
    Builder = J("org.apache.lucene.search.BooleanQuery$Builder")
    Occur = J("org.apache.lucene.search.BooleanClause$Occur")
    id_map = _id_map_cached()
    filt = _book_id_filter(jpype, id_map, eff_book_ids) if eff_book_ids else None
    if eff_book_ids and filt is None:
        return {"status": "ok", "query": query, "mode": mode, "source": "store/title",
                "count": 0, "results": []}

    def _build_q(field, qmode):
        b = Builder()
        if qmode == "phrase" and len(tokens) > 1:
            pq = J("org.apache.lucene.search.PhraseQuery").Builder()
            for t in tokens:
                pq.add(Term(field, _bytesref(jpype, t)))
            b.add(pq.build(), Occur.MUST)
        elif qmode == "any":
            for t in tokens:
                b.add(J("org.apache.lucene.search.TermQuery")(Term(field, _bytesref(jpype, t))), Occur.SHOULD)
            try:
                b.setMinimumNumberShouldMatch(1)
            except Exception:
                pass
        else:
            for t in tokens:
                b.add(J("org.apache.lucene.search.TermQuery")(Term(field, _bytesref(jpype, t))), Occur.MUST)
        if filt is not None:
            b.add(filt, Occur.FILTER)
        return b.build()

    tsearcher = _STATE["title_searcher"]
    fetch = max(int(limit) * 6, 48)

    def _th_val(h):
        try:
            th = h.totalHits
            return int(th.value) if hasattr(th, "value") else int(th)
        except Exception:
            return len(h.scoreDocs)

    def _run():
        _sf = treader.storedFields()
        eff_mode = mode
        if mode == "root":
            _hits = tsearcher.search(_build_q("m_body", "words"), fetch)
            eff_mode = "root"
        else:
            _hits = tsearcher.search(_build_q("body", mode), fetch)
            if _th_val(_hits) == 0 and mode == "phrase" and len(tokens) > 1:
                _hits = tsearcher.search(_build_q("body", "words"), fetch)
                eff_mode = "words"
            if _th_val(_hits) == 0:
                _hits = tsearcher.search(_build_q("m_body", "words"), fetch)
                eff_mode = "root"
        return _hits, _sf, eff_mode

    try:
        hits, sf, eff_mode = _run()
    except Exception:
        hits, sf, eff_mode = _run()

    their2our = _their2our(id_map)
    req_cats = set(categories or [])
    scored, seen = [], set()
    for sd in hits.scoreDocs:
        doc = sf.document(int(sd.doc))
        idv = str(doc.get("id") or "")
        if "-" not in idv:
            continue
        tid_s, ttid_s = idv.rsplit("-", 1)
        try:
            tid, ttid = int(tid_s), int(ttid_s)
        except ValueError:
            continue
        our_id = their2our.get(tid)
        if our_id is None:
            continue
        meta = _book_meta(our_id)
        cat = meta.get("category") or ""
        if req_cats and cat not in req_cats:
            continue
        if not _death_passes(meta.get("death"), death_max=death_max, death_min=death_min, include_alive=include_alive):
            continue
        seq = _title_page_table(tid).get(ttid, 0)
        if seq <= 0:
            seq = 1
        if (our_id, seq) in seen:
            continue
        seen.add((our_id, seq))
        part, pnum = _page_table(tid).get(seq, ("", 0))
        heading_text = " ".join(re.sub(r"<[^>]+>", " ", str(doc.get("body") or "")).split())
        score = float(sd.score)
        if heading_text.startswith(_HEADING_BOOST_PREFIX):
            score *= 1.35
        if cat in _GEO_CATS and not req_cats:
            score *= 0.45
        elif demote_lexica and cat in _LEX_CATS and not req_cats:
            score *= 0.72
        scored.append({
            "book_id": int(our_id), "shamela_id": tid,
            "title": meta.get("title") or "", "author": meta.get("author") or "",
            "author_death_hijri": meta.get("death"), "category": cat,
            "rel_path": meta.get("rel_path") or "",
            "part": part, "page_num": pnum,
            "page_id": int(our_id) * 1000000 + seq,
            "snippet": heading_text, "heading": heading_text,
            "score": round(score, 3), "_seq": seq,
        })
    out = _scholarly_rerank(
        scored, requested_categories=categories,
        include_alive=include_alive, limit=int(limit), book_ids=book_ids)
    return {"status": "ok", "query": query, "mode": mode, "effective_mode": eff_mode,
            "source": "store/title", "count": len(out), "results": out,
            "note": "عناوين أبواب وفصول حقيقية من فهرس العناوين (٤ ملايين عنوان)."}


_LAST_ERROR = {"message": "", "at": 0.0}


def last_error() -> dict:
    return dict(_LAST_ERROR)


def bridge_diagnostics() -> dict:
    """تشخيص جسر الشاملة دون بحث فعلي: الجذر، الـ JVM، مكتبات Lucene."""
    import shamela_link as SL
    root = SL.find_shamela_root()
    jvm, jars = (SL._find_jvm_and_jars(root) if root else (None, []))
    return {
        "shamela_root": str(root) if root else "",
        "jvm_found": bool(jvm),
        "jvm_path": str(jvm or ""),
        "lucene_jars": len(jars or []),
        "reader_open": _STATE.get("reader") is not None,
        "last_error": dict(_LAST_ERROR),
    }


def _remote_search_via_mcp(query, mode="phrase", death_max=None, death_min=None,
                           categories=None, book_ids=None, include_alive=False, limit=10):
    """جسر البحث السحابي لـ shamela_search عند تفعيل الوضع السحابي (remote_only أو احتياطي) — v1.15.5.
    يمنع استدعاء حوض جسور Java المحلي وقاطع الأمان (120ث) عندما لا توجد شاملة محلية."""
    import concurrent.futures as _cf
    import shamela_remote_client as _SRC
    q_clean = str(query or "").strip()
    if not q_clean:
        return {"status": "ok", "query": "", "mode": mode, "source": "remote_mcp", "count": 0, "results": []}

    # تجريد حروف العطف والجر اللصيقة بالمفردة الواحدة (كـ «والعبدري» ← «العبدري»، «كالقرافي» ← «القرافي»)
    # قبل إرسالها إلى FTS5 لتصيب المعاجم والتراجم في 10ms بدل 0 نتائج (v1.15.6)
    if len(q_clean.split()) == 1:
        for _cpref in ("وال", "فال", "بال", "كال"):
            if q_clean.startswith(_cpref) and len(q_clean) >= 6:
                q_clean = "ال" + q_clean[len(_cpref):]
                break
        else:
            if q_clean.startswith("لل") and len(q_clean) >= 6:
                q_clean = "ال" + q_clean[2:]
            elif q_clean[0] in ("و", "ف", "ب", "ك") and len(q_clean) >= 5 and not q_clean.startswith(("وفي", "وعد", "وقف", "وضع", "وجب", "وجد", "وصل", "وصف", "فقه", "فصل", "فضل", "فتح", "باب", "بدع", "بيع", "كتاب", "كلام", "كشف")):
                pass

    eff_mode = str(mode or "smart").strip().lower()
    if eff_mode not in ("phrase", "words", "smart", "root", "any", "boolean"):
        eff_mode = "smart"
    args = {"query": q_clean, "mode": eff_mode, "limit": int(limit or 10)}
    if death_max is not None:
        args["death_max"] = int(death_max)
    if death_min is not None:
        args["death_min"] = int(death_min)
    if categories:
        args["categories"] = list(categories)
    norm_bids = [int(b) for b in (book_ids or []) if str(b).isdigit()]
    if norm_bids:
        args["book_ids"] = norm_bids
    if include_alive:
        args["include_alive"] = True

    def _norm_hits(raw_list, fallback_bid=None, fallback_title=""):
        out = []
        for h in (raw_list or []):
            if not isinstance(h, dict):
                continue
            bid = h.get("book_id") or fallback_bid
            try:
                bid = int(bid)
            except Exception:
                continue
            pnum = h.get("page_num") if h.get("page_num") is not None else h.get("page")
            try:
                pnum = int(pnum) if pnum not in (None, "") else 0
            except Exception:
                pnum = 0
            out.append({
                "book_id": bid,
                "shamela_id": h.get("shamela_id") or bid,
                "title": h.get("title") or h.get("book_title") or fallback_title or "",
                "author": h.get("author") or "",
                "author_death_hijri": h.get("author_death_hijri") if h.get("author_death_hijri") is not None else h.get("death"),
                "category": h.get("category") or "",
                "rel_path": h.get("rel_path") or "",
                "part": str(h.get("part") or ""),
                "page_num": pnum,
                "snippet": str(h.get("snippet") or h.get("text") or ""),
                "score": float(h.get("score") or 1.0),
            })
        return out

    try:
        res = _SRC.execute_tool_remote("search_library", args)
    except Exception as exc:
        return {"status": "error", "message": f"تعذر البحث السحابي: {exc}", "results": []}

    hits = _norm_hits((res or {}).get("results") or [])

    # إذا كان النطاق محصورًا بكتب محددة (مثل «تعليق وشرح مختصر» 4–14 كتابًا) ولم تُرجِع FTS5
    # نتائج كافية (مثل مفردة لغوية أو علم: «والاستصباح» ← «استصبح»، «والعبدري» ← «العبدري»)، نبحث متوازيًا داخل تلك الكتب
    if len(hits) < 3 and norm_bids and len(norm_bids) <= 14:
        q_variants = []
        if len(q_clean.split()) == 1:
            w = q_clean
            base = w
            for pref in ("وال", "فال", "بال", "كال", "لل", "ال", "و", "ف", "ب", "ل"):
                if w.startswith(pref) and len(w) - len(pref) >= 4:
                    base = w[len(pref):]
                    break
            # اشتقاق مصدري شائع: استفعال (استصباح) -> استفعل (استصبح) يُقدَّم للمعاجم
            if base.startswith("است") and len(base) >= 6 and base[-2] == "ا":
                v_verb = base[:-2] + base[-1]
                q_variants.append(v_verb)
            if w.startswith("ال") and w not in q_variants:
                q_variants.append(w)
            if base not in q_variants:
                q_variants.append(base)
        else:
            q_variants.append(q_clean)

        def _scan_one_book(bid_int):
            per_book = []
            for qv in q_variants[:2]:
                try:
                    r = _SRC.execute_tool_remote("search_in_book", {
                        "book": bid_int,
                        "query": qv,
                        "limit": max(2, min(4, int(limit or 10))),
                    })
                    if isinstance(r, dict) and r.get("results"):
                        per_book.extend(_norm_hits(
                            r.get("results"),
                            fallback_bid=bid_int,
                            fallback_title=str(r.get("book_title") or ""),
                        ))
                        if len(per_book) >= 2:
                            break
                except Exception:
                    continue
            return per_book

        seen_k = {(h["book_id"], h["part"], h["page_num"]) for h in hits}
        with _cf.ThreadPoolExecutor(max_workers=min(6, len(norm_bids))) as ex:
            for sub in ex.map(_scan_one_book, norm_bids):
                for h in sub:
                    k = (h["book_id"], h["part"], h["page_num"])
                    if k not in seen_k:
                        seen_k.add(k)
                        hits.append(h)

    hits = hits[: int(limit or 10)]
    return {
        "status": "ok",
        "query": q_clean,
        "mode": mode,
        "effective_mode": eff_mode,
        "source": "remote_mcp",
        "count": len(hits),
        "results": hits,
    }


def _remote_search_headings_via_mcp(query, mode="phrase", death_max=None,
                                    categories=None, book_ids=None, limit=10):
    """جسر بحث العناوين السحابي لـ shamela_search (v1.15.5)."""
    import shamela_remote_client as _SRC
    q_clean = str(query or "").strip()
    if not q_clean:
        return {"status": "ok", "query": "", "mode": mode, "source": "remote_mcp", "count": 0, "results": []}
    eff_mode = str(mode or "words").strip().lower()
    if eff_mode not in ("phrase", "words", "root", "any"):
        eff_mode = "words"
    args = {"query": q_clean, "mode": eff_mode, "limit": int(limit or 10)}
    if death_max is not None:
        args["death_max"] = int(death_max)
    if categories:
        args["categories"] = list(categories)
    norm_bids = [int(b) for b in (book_ids or []) if str(b).isdigit()]
    if norm_bids:
        args["book_ids"] = norm_bids
    try:
        res = _SRC.execute_tool_remote("search_headings", args)
    except Exception as exc:
        return {"status": "error", "message": f"تعذر بحث العناوين السحابي: {exc}", "results": []}
    raw = (res or {}).get("results") if isinstance(res, dict) else []
    out = []
    for h in (raw or []):
        if not isinstance(h, dict):
            continue
        out.append({
            "book_id": int(h.get("book_id") or 0),
            "title": h.get("title") or h.get("book_title") or "",
            "author": h.get("author") or "",
            "author_death_hijri": h.get("author_death_hijri"),
            "category": h.get("category") or "",
            "rel_path": h.get("rel_path") or "",
            "part": str(h.get("part") or ""),
            "page_num": int(h.get("page_num") or 0),
            "snippet": str(h.get("heading") or h.get("snippet") or ""),
            "heading": str(h.get("heading") or h.get("snippet") or ""),
            "score": float(h.get("score") or 1.0),
        })
    return {
        "status": "ok",
        "query": q_clean,
        "mode": mode,
        "effective_mode": eff_mode,
        "source": "remote_mcp",
        "count": len(out),
        "results": out,
    }


def search(query, mode="phrase", death_max=None, death_min=None, categories=None,
           book_ids=None, include_alive=False, limit=10):
    """بحث الجسر: ذاكرة نتائج أولًا، ثم الخادم السحابي في وضع remote_only،
    ثم توزيع على جسور العمال المتوازية إن قامت، وإلا تنفيذ محلي."""
    _ckey = (_cache_query_key(query), mode, death_max, death_min,
             tuple(categories or ()), tuple(sorted(int(b) for b in book_ids or [])),
             bool(include_alive), int(limit))
    with _CACHE_LOCK:
        _hit_cache = _RESULT_CACHE.get(_ckey)
        if _hit_cache is not None:
            _RESULT_CACHE.move_to_end(_ckey)
            return {**_hit_cache, "results": [dict(r) for r in _hit_cache["results"]]}
    try:
        import shamela_remote_client as _SRC
        _rem_only = _SRC.is_remote_only()
        _rem_on = _SRC.is_remote_enabled()
    except Exception:
        _rem_only = False
        _rem_on = False
    if _rem_only:
        result = _remote_search_via_mcp(
            query, mode=mode, death_max=death_max, death_min=death_min,
            categories=categories, book_ids=book_ids, include_alive=include_alive, limit=limit,
        )
        if result.get("status") == "ok":
            with _CACHE_LOCK:
                _RESULT_CACHE[_ckey] = result
                _RESULT_CACHE.move_to_end(_ckey)
                while len(_RESULT_CACHE) > _CACHE_MAX:
                    _RESULT_CACHE.popitem(last=False)
            return {**result, "results": [dict(r) for r in result["results"]]}
        return result
    result = None
    # قاطع أمان: انهيارات جسر متتالية (JVM لا يُقلع على الجهاز) لا يجوز
    # أن يدفع كل بحث لاحق ثمن إعادة المحاولة؛ راحة دقيقتين ثم محاولة.
    import time as _tmod
    if _tmod.time() < _POOL_FAIL["until"]:
        result = None
    elif os.environ.get("ALMOGHNI_BRIDGE_WORKER") != "1" and _POOL_N > 0:
        if not _POOL["started"]:
            _pool_start()
        if _POOL["workers"]:
            try:
                result = _pool_route({
                    "q": query, "mode": mode, "death_max": death_max,
                    "death_min": death_min, "categories": list(categories or []),
                    "book_ids": [int(b) for b in book_ids or []],
                    "include_alive": bool(include_alive), "limit": int(limit)})
                if not result or result.get("status") != "ok":
                    result = None
                    raise RuntimeError("bridge not ok")
                _POOL_FAIL["n"] = 0
            except Exception:
                result = None  # سقوط صامت للمسار المحلي الاحتياطي
                _POOL_FAIL["n"] += 1
                if _POOL_FAIL["n"] >= 3:
                    _POOL_FAIL["until"] = _tmod.time() + 120
                    _POOL_FAIL["n"] = 0
                    print("🌉 [Bridge Pool] قاطع الأمان: الجسر سقط 3 مرات "
                          "متتالية — راحة 120 ثانية (انظر bridge_diagnostics)",
                          flush=True)
    if result is None:
        result = _search_local(query, mode=mode, death_max=death_max,
                               death_min=death_min, categories=categories,
                               book_ids=book_ids, include_alive=include_alive,
                               limit=limit)
    if result.get("status") != "ok" and _rem_on:
        result = _remote_search_via_mcp(
            query, mode=mode, death_max=death_max, death_min=death_min,
            categories=categories, book_ids=book_ids, include_alive=include_alive, limit=limit,
        )
    if result.get("status") != "ok":
        import time as _time
        _LAST_ERROR.update({"message": str(result.get("message") or "")[:300],
                            "at": _time.time()})
    if result.get("status") == "ok":
        with _CACHE_LOCK:
            _RESULT_CACHE[_ckey] = result
            _RESULT_CACHE.move_to_end(_ckey)
            while len(_RESULT_CACHE) > _CACHE_MAX:
                _RESULT_CACHE.popitem(last=False)
        return {**result, "results": [dict(r) for r in result["results"]]}
    return result


def search_headings(query, mode="phrase", death_max=None, death_min=None,
                    categories=None, book_ids=None, include_alive=False,
                    limit=10, demote_lexica=True):
    """بحث حقيقي في فهرس عناوين الأبواب (store/title) مع التخزين المؤقت وتوزيع حوض الجسور ودعم السحابة."""
    _ckey = ("H", _cache_query_key(query), mode, death_max, death_min,
             tuple(categories or ()), tuple(sorted(int(b) for b in book_ids or [])),
             bool(include_alive), int(limit), bool(demote_lexica))
    with _CACHE_LOCK:
        _hit_cache = _RESULT_CACHE.get(_ckey)
        if _hit_cache is not None:
            _RESULT_CACHE.move_to_end(_ckey)
            return {**_hit_cache, "results": [dict(r) for r in _hit_cache["results"]]}
    try:
        import shamela_remote_client as _SRC
        if _SRC.is_remote_only():
            result = _remote_search_headings_via_mcp(
                query, mode=mode, death_max=death_max,
                categories=categories, book_ids=book_ids, limit=limit,
            )
            if result.get("status") == "ok":
                with _CACHE_LOCK:
                    _RESULT_CACHE[_ckey] = result
                    _RESULT_CACHE.move_to_end(_ckey)
                    while len(_RESULT_CACHE) > _CACHE_MAX:
                        _RESULT_CACHE.popitem(last=False)
                return {**result, "results": [dict(r) for r in result["results"]]}
            return result
    except Exception:
        pass
    result = None
    import time as _tmod
    if _tmod.time() >= _POOL_FAIL["until"] and os.environ.get("ALMOGHNI_BRIDGE_WORKER") != "1" and _POOL_N > 0:
        if not _POOL["started"]:
            _pool_start()
        if _POOL["workers"]:
            try:
                result = _pool_route({
                    "op": "headings", "q": query, "mode": mode,
                    "death_max": death_max, "death_min": death_min,
                    "categories": list(categories or []),
                    "book_ids": [int(b) for b in book_ids or []],
                    "include_alive": bool(include_alive),
                    "limit": int(limit), "demote_lexica": bool(demote_lexica),
                })
                if not result or result.get("status") != "ok":
                    result = None
            except Exception:
                result = None
    if result is None:
        result = _search_headings_local(
            query, mode=mode, death_max=death_max, death_min=death_min,
            categories=categories, book_ids=book_ids,
            include_alive=include_alive, limit=limit, demote_lexica=demote_lexica)
    if result.get("status") == "ok":
        with _CACHE_LOCK:
            _RESULT_CACHE[_ckey] = result
            _RESULT_CACHE.move_to_end(_ckey)
            while len(_RESULT_CACHE) > _CACHE_MAX:
                _RESULT_CACHE.popitem(last=False)
        return {**result, "results": [dict(r) for r in result["results"]]}
    return result


def search_batch(queries, mode="phrase", death_max=None, death_min=None,
                 categories=None, book_ids=None, include_alive=False, limit_per_query=5):
    """بحث دفعي متوازٍ حتى 24 استعلامًا في استدعاء واحد عبر حوض جسور الشاملة."""
    import concurrent.futures as _cf
    qs = [str(q).strip() for q in (queries or []) if q and str(q).strip()][:24]
    if not qs:
        return {"status": "ok", "queries": 0, "death_max": death_max, "groups": [], "merged": []}

    def _one(q):
        r = search(q, mode=mode, death_max=death_max, death_min=death_min,
                   categories=categories, book_ids=book_ids,
                   include_alive=include_alive, limit=int(limit_per_query or 5))
        return q, r

    if len(qs) <= 1:
        pairs = [_one(qs[0])]
    else:
        with _cf.ThreadPoolExecutor(max_workers=min(4, len(qs))) as ex:
            pairs = list(ex.map(_one, qs))

    groups, merged, seen = [], [], set()
    for q, r in pairs:
        res_list = r.get("results") or []
        groups.append({"query": q, "count": len(res_list), "effective_mode": r.get("effective_mode", mode),
                       "results": res_list})
        for hit in res_list:
            k = (hit.get("book_id"), hit.get("page_id"))
            if k not in seen:
                seen.add(k)
                merged.append(hit)
    merged.sort(key=lambda h: float(h.get("score") or 0.0), reverse=True)
    return {"status": "ok", "queries": len(qs), "death_max": death_max,
            "groups": groups, "merged": merged[: int(limit_per_query or 5) * len(qs)]}


def survey(term, death_max=None, categories=None, include_alive=False):
    """مسح إحصائي لمصطلح عبر فهرس الشاملة: توزيع الكتب والتصنيفات والقرون الهجرية."""
    if not (term or "").strip():
        return {"status": "error", "message": "empty term"}
    r = search(term, mode="words", death_max=death_max, categories=categories,
               include_alive=include_alive, limit=240)
    if r.get("status") != "ok":
        return r
    hits = r.get("results") or []
    per_book, by_cat, by_century, book_meta = {}, {}, {}, {}
    for h in hits:
        bid = h.get("book_id")
        per_book[bid] = per_book.get(bid, 0) + 1
        book_meta[bid] = h
        cat = h.get("category") or "غير مصنف"
        by_cat[cat] = by_cat.get(cat, 0) + 1
        d = h.get("author_death_hijri")
        d_int = int(d) if str(d or "").isdigit() else None
        cent = ((d_int - 1) // 100 + 1) if d_int and d_int != 99999 else None
        by_century[cent] = by_century.get(cent, 0) + 1
    book_rows = sorted(
        [{"book_id": bid, "title": book_meta[bid].get("title"),
          "death": book_meta[bid].get("author_death_hijri"), "hits": c}
         for bid, c in per_book.items()],
        key=lambda x: -x["hits"],
    )
    total_reported = int(r.get("total_hits") or len(hits))
    return {"status": "ok", "term": term, "death_max": death_max,
            "matching_pages": max(total_reported, len(hits)),
            "sampled_pages": len(hits),
            "books_with_hits": len(book_rows),
            "by_category": dict(sorted(by_cat.items(), key=lambda kv: -kv[1])),
            "by_century": {str(k): v for k, v in sorted(by_century.items(), key=lambda kv: (kv[0] is None, kv[0]))},
            "top_books": book_rows[:12]}
