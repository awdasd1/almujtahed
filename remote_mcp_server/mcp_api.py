#!/usr/bin/env python3
"""
خادم الشاملة MCP البعيد — للمغني (Read-Only · Zero Query Logging · Multi-Token Auth)
يعمل على خادم Linux (مثل Hetzner Bare-Metal) بخدمة متعددة العمّال فوق مكتبة الشاملة المستخرجة وفهرس SQLite FTS5.

الخصائص الأمنية والأدائية:
1. قراءة فقط (Read-Only): لا يكتب أي بيانات محادثات أو أبحاث، ولا يحفظ أي مفاتيح OpenRouter.
2. صفر تسجيل للاستعلامات (Zero Query Logging): لا يطبع نصوص أسئلة الباحثين في السجلات.
3. مصادقة متعددة المفاتيح (Bearer Token): دعم مفتاح رئيسي أو ملف مفاتيح (`TOKENS_FILE`) لكل باحث/جهة مع حد سرعة مستقل.
4. عزل الأدوات الثقيلة (`scan_books_exhaustive`): طابور متزامن مستقل يمنع مزاحمة البحث السريع.
5. دعم مزدوج: REST سريع ومجمّع (`/v1/*` مع `/v1/pages-batch` و`/v1/verify-quotes-batch`) + بروتوكول MCP القياسي (`POST /mcp`).
"""
from __future__ import annotations

import asyncio
import hmac
import json
import os
import sys
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

# ربط وحدة أدوات الشاملة نفسها (نفس الأدوات المتفوقة التي بنيناها في المغني!)
_HERE = Path(__file__).resolve().parent
_WEB_UI_CANDIDATES = [
    Path(os.environ.get("ALMOGHNI_WEB_UI_DIR", "")).resolve() if os.environ.get("ALMOGHNI_WEB_UI_DIR") else None,
    _HERE.parent / "web_ui",
    _HERE / "web_ui",
]
for _cand in _WEB_UI_CANDIDATES:
    if _cand and (_cand / "shamela_local_mcp.py").is_file():
        if str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))
        break

import shamela_local_mcp as slm  # noqa: E402
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import book_reader as _reader  # noqa: E402

# توجيه مسار البيانات والفهرس على السيرفر إذا ضُبطا في البيئة
if os.environ.get("SHAMELA_DATA_DIR"):
    _d = Path(os.environ["SHAMELA_DATA_DIR"]).resolve()
    if _d.is_dir():
        slm.SHAMELA_DATA_DIR = _d
if os.environ.get("SHAMELA_DB_PATH"):
    _db = Path(os.environ["SHAMELA_DB_PATH"]).resolve()
    if _db.is_file():
        slm.DB_PATH = _db
# ضبط مسارات المصوّرات (PDF) وقاعدة master.db افتراضيًا داخل /srv/shamela إن لم تُمرّر في البيئة
if Path("/srv/shamela").is_dir():
    os.environ.setdefault("SHAMELA_PDF_DIR", "/srv/shamela/pdf")
    os.environ.setdefault("SHAMELA_MASTER_DB", "/srv/shamela/database/master.db")

# ── إعدادات الأمان والسرعة ────────────────────────────────────────────────────
PUBLIC_ACCESS = os.environ.get("REMOTE_SHAMELA_PUBLIC_ACCESS", "1").strip().lower() not in ("0", "false", "no", "off")
PUBLIC_RPM = int(os.environ.get("REMOTE_SHAMELA_PUBLIC_RPM", "90"))
PUBLIC_HEAVY_RPM = int(os.environ.get("REMOTE_SHAMELA_PUBLIC_HEAVY_RPM", "6"))
DEFAULT_RPM = int(os.environ.get("REMOTE_SHAMELA_RPM", "240"))
HEAVY_RPM = int(os.environ.get("REMOTE_SHAMELA_HEAVY_RPM", "24"))
MAX_HEAVY_CONCURRENCY = max(1, int(os.environ.get("REMOTE_SHAMELA_MAX_HEAVY", "6")))
TOKENS_FILE = os.environ.get("REMOTE_SHAMELA_TOKENS_FILE", "").strip()

_HEAVY_TOOLS = {"scan_books_exhaustive"}
_ALLOWED_TOOLS = {
    "list_books",
    "search_library",
    "search_batch",
    "search_toc_across_books",
    "get_book_toc",
    "search_in_book",
    "search_headings",
    "read_pages_batch",
    "locate_in_book",
    "verify_quote",
    "verify_batch",
    "scan_books_exhaustive",
    "dossier_topic",
    "fiqh_dossier",
    "usul_dossier",
    "hadith_dossier",
    "hadith_sciences_dossier",
    "ayah_dossier",
    "tafsir_dossier",
    "aqeedah_dossier",
    "aqidah_dossier",
    "qawaid_dossier",
    "word_dossier",
    "lugha_dossier",
    "lughah_dossier",
    "tarikh_dossier",
    "history_dossier",
    "nawazil_dossier",
    "qiraat_dossier",
    "buldan_dossier",
    "raqaiq_dossier",
    # أدوات تحقيق المخطوطات الحتمية (1.15.53)
    "manuscript_parallel_dossier",
    "manuscript_footnote_dossier",
    # أدوات المغني التخصصية والبينية الحصرية التسع (1.15.56–1.15.57)
    "bayt_panorama",
    "arabic_root_atlas",
    "interdisciplinary_radar",
    "hadith_isnad_compass",
    "rawi_profile",
    "hadith_isnad_dossier",
    "madhhab_consensus_matrix",
    "ayah_sciences_panorama",
    "aqidah_trajectory_map",
    "usul_furu_bridge",
    "annals_event_triangulator",
}

_heavy_sem = threading.BoundedSemaphore(MAX_HEAVY_CONCURRENCY)
_rate_lock = threading.Lock()
_rate_buckets: Dict[str, deque] = {}
_heavy_buckets: Dict[str, deque] = {}
_tokens_cache: Dict[str, Any] = {"mtime": -1.0, "tokens": {}}


def _load_tokens() -> Dict[str, Dict[str, Any]]:
    """تحميل مفاتيح الوصول المسموحة من البيئة أو ملف JSON محلي (قابلة للتحديث الفوري بلا إعادة تشغيل)."""
    out: Dict[str, Dict[str, Any]] = {}
    env_raw = os.environ.get("REMOTE_SHAMELA_TOKENS", "").strip()
    if env_raw:
        for idx, tok in enumerate(x.strip() for x in env_raw.split(",") if x.strip()):
            out[tok] = {"label": f"env_{idx + 1}", "rpm": DEFAULT_RPM, "heavy_rpm": HEAVY_RPM, "enabled": True}
    single = os.environ.get("REMOTE_SHAMELA_TOKEN", "").strip()
    if single and single not in out:
        out[single] = {"label": "primary", "rpm": DEFAULT_RPM, "heavy_rpm": HEAVY_RPM, "enabled": True}

    if TOKENS_FILE and os.path.isfile(TOKENS_FILE):
        try:
            mt = os.path.getmtime(TOKENS_FILE)
            if mt != _tokens_cache["mtime"]:
                raw = json.loads(Path(TOKENS_FILE).read_text(encoding="utf-8"))
                parsed: Dict[str, Dict[str, Any]] = {}
                if isinstance(raw, dict):
                    for k, v in raw.items():
                        if not isinstance(k, str) or not k.strip():
                            continue
                        meta = v if isinstance(v, dict) else {"label": str(v)}
                        if meta.get("enabled", True):
                            parsed[k.strip()] = {
                                "label": str(meta.get("label") or "researcher"),
                                "rpm": int(meta.get("rpm") or DEFAULT_RPM),
                                "heavy_rpm": int(meta.get("heavy_rpm") or HEAVY_RPM),
                                "enabled": True,
                            }
                _tokens_cache["mtime"] = mt
                _tokens_cache["tokens"] = parsed
            out.update(_tokens_cache["tokens"])
        except Exception:
            pass
    return out


def _client_ip(request: Request) -> str:
    xff = (request.headers.get("x-forwarded-for") or "").strip()
    if xff:
        return xff.split(",")[0].strip() or "unknown"
    xri = (request.headers.get("x-real-ip") or "").strip()
    if xri:
        return xri
    return (request.client.host if request.client else "") or "unknown"


def _verify_token(request: Request, authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    tokens = _load_tokens()
    auth_raw = (authorization or "").strip()
    if auth_raw and auth_raw.lower().startswith("bearer "):
        cand = auth_raw[7:].strip()
        if cand:
            for tok, meta in tokens.items():
                if hmac.compare_digest(cand, tok):
                    return {
                        "token_id": meta["label"],
                        "rpm": meta["rpm"],
                        "heavy_rpm": meta["heavy_rpm"],
                        "auth_mode": "token",
                    }
            raise HTTPException(status_code=403, detail="رمز الوصول غير صالح أو موقوف.")

    if PUBLIC_ACCESS:
        ip = _client_ip(request)
        return {
            "token_id": f"ip:{ip}",
            "rpm": PUBLIC_RPM,
            "heavy_rpm": PUBLIC_HEAVY_RPM,
            "auth_mode": "public",
        }

    if not tokens:
        raise HTTPException(status_code=503, detail="لم يُضبط أي مفتاح وصول على خادم الشاملة البعيد.")
    raise HTTPException(status_code=401, detail="مطلوب رمز وصول Bearer صالح.")


def _check_rate(token_info: Dict[str, Any], heavy: bool = False) -> None:
    tid = token_info["token_id"]
    limit = int(token_info["heavy_rpm"] if heavy else token_info["rpm"])
    now = time.monotonic()
    cutoff = now - 60.0
    buckets = _heavy_buckets if heavy else _rate_buckets
    with _rate_lock:
        if len(buckets) > 2000:
            stale = [k for k, v in buckets.items() if not v or v[-1] < cutoff]
            for k in stale:
                buckets.pop(k, None)
        dq = buckets.setdefault(tid, deque())
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= limit:
            raise HTTPException(status_code=429, detail="تجاوزت حد الطلبات المسموح في الدقيقة؛ أعد المحاولة بعد ثوانٍ.")
        dq.append(now)


# ── نماذج الطلبات ─────────────────────────────────────────────────────────────
class ToolReq(BaseModel):
    name: str
    args: Dict[str, Any] = Field(default_factory=dict)


class ResolveBookReq(BaseModel):
    query: str


class ResolveBooksBatchReq(BaseModel):
    queries: List[str] = Field(default_factory=list, max_length=250)


class PageReq(BaseModel):
    book: Any
    page_num: int
    part: Optional[str] = None


class PagesBatchReq(BaseModel):
    items: List[PageReq] = Field(default_factory=list, max_length=120)


class PageRangeReq(BaseModel):
    book: Any
    start_page: int
    end_page: int
    part: Optional[str] = None


class VerifyQuoteReq(BaseModel):
    book: Any
    quote_text: str
    part: Optional[str] = None
    page_hint: Optional[int] = None


class VerifyQuotesBatchReq(BaseModel):
    items: List[VerifyQuoteReq] = Field(default_factory=list, max_length=120)


class TocReq(BaseModel):
    book: Any


class SearchInBookReq(BaseModel):
    book: Any
    query: str
    limit: int = 12


class SearchTocReq(BaseModel):
    query: str
    book_ids: Optional[List[int]] = None
    category: str = ""
    death_min: Optional[int] = None
    death_max: Optional[int] = None
    max_hits: int = 48
    per_book_limit: int = 4


class ReaderPageReq(BaseModel):
    book_id: Optional[int] = None
    book_title: Optional[str] = None
    rel_path: Optional[str] = None
    part: Optional[str] = None
    page_num: Optional[int] = None
    seq: Optional[int] = None
    highlight: Optional[str] = None
    strict: bool = False


class ReaderSurroundingReq(BaseModel):
    book_id: Optional[int] = None
    book_title: Optional[str] = None
    rel_path: Optional[str] = None
    part: Optional[str] = None
    page_num: Optional[int] = 1
    before: int = 3
    after: int = 3


_CATALOG_CACHE: Optional[List[Dict[str, Any]]] = None
_CATALOG_LOCK = threading.Lock()


def _load_catalog_rows() -> List[Dict[str, Any]]:
    global _CATALOG_CACHE
    with _CATALOG_LOCK:
        if _CATALOG_CACHE is not None:
            return _CATALOG_CACHE
        rows_out: List[Dict[str, Any]] = []
        try:
            conn = slm._books_conn() if hasattr(slm, "_books_conn") else slm._open_meta_db()
            if conn is not None:
                cur = conn.execute(
                    "SELECT book_id, title_ar, category_id, category_name_ar, main_author_name_ar, main_author_death_hijri "
                    "FROM books WHERE title_ar IS NOT NULL AND TRIM(title_ar) != '' ORDER BY category_id, title_ar"
                )
                for r in cur.fetchall():
                    rows_out.append({
                        "id": r[0],
                        "title": r[1],
                        "category_id": r[2],
                        "category_name": r[3] or "عام",
                        "author": r[4] or "أحد أئمة التراث",
                        "death": r[5],
                    })
                conn.close()
        except Exception:
            rows_out = []
        _CATALOG_CACHE = rows_out
        return rows_out


# ── تطبيق FastAPI ─────────────────────────────────────────────────────────────
app = FastAPI(
    title="Almoghni Remote Shamela MCP",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Mcp-Session-Id", "MCP-Protocol-Version"],
    expose_headers=["Mcp-Session-Id", "MCP-Protocol-Version"],
)


@app.get("/", response_class=HTMLResponse)
async def landing_page() -> HTMLResponse:
    books_count = 8602
    try:
        conn = slm._books_conn() if hasattr(slm, "_books_conn") else slm._open_meta_db()
        if conn is not None:
            books_count = int(conn.execute("SELECT COUNT(*) FROM books").fetchone()[0])
            conn.close()
    except Exception:
        pass
    return HTMLResponse(
        content=_reader.render_landing_html(books_count),
        headers={"Cache-Control": "public, max-age=300"},
    )


@app.get("/api/reader/search")
async def reader_search_books(
    request: Request,
    q: str = Query(default="", min_length=1, max_length=120),
) -> Dict[str, Any]:
    _check_rate({"token_id": f"ip:{_client_ip(request)}", "rpm": PUBLIC_RPM, "heavy_rpm": PUBLIC_HEAVY_RPM})
    res = await asyncio.to_thread(slm.execute_mcp_tool, "list_books", {"query": q.strip(), "limit": 20})
    books = (res.get("books") if isinstance(res, dict) else []) or []
    return {"ok": True, "books": books}


@app.get("/book/{book_id}", response_class=HTMLResponse)
async def read_book_root(
    book_id: int,
    part: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
) -> HTMLResponse:
    status_code, html_body = await asyncio.to_thread(
        _reader.render_book_page_html, slm, book_id, None, part, q,
    )
    return HTMLResponse(
        content=html_body,
        status_code=status_code,
        headers={"Cache-Control": "public, max-age=1800"},
    )


@app.get("/book/{book_id}/{page_num}", response_class=HTMLResponse)
async def read_book_page(
    book_id: int,
    page_num: int,
    part: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
) -> HTMLResponse:
    status_code, html_body = await asyncio.to_thread(
        _reader.render_book_page_html, slm, book_id, page_num, part, q,
    )
    return HTMLResponse(
        content=html_body,
        status_code=status_code,
        headers={"Cache-Control": "public, max-age=1800"},
    )


@app.get("/health")
def health() -> Dict[str, Any]:
    books_count = 0
    fts_ok = False
    try:
        conn = slm._books_conn() if hasattr(slm, "_books_conn") else slm._open_meta_db()
        if conn is not None:
            books_count = int(conn.execute("SELECT COUNT(*) FROM books").fetchone()[0])
            conn.close()
    except Exception:
        pass
    try:
        import library_search as _ls
        fts_ok = bool((_ls.index_status() or {}).get("available"))
    except Exception:
        fts_ok = False
    pdf_dir_p = Path(os.environ.get("SHAMELA_PDF_DIR", "/srv/shamela/pdf"))
    master_p = Path(os.environ.get("SHAMELA_MASTER_DB", "/srv/shamela/database/master.db"))
    pdf_ready = bool(pdf_dir_p.is_dir() and master_p.is_file() and any(pdf_dir_p.iterdir()))
    return {
        "status": "ok",
        "service": "almoghni-remote-shamela-mcp",
        "mode": "read_only_zero_query_log",
        "public_access": PUBLIC_ACCESS,
        "books_indexed": books_count,
        "fts_ready": fts_ok,
        "pdf_ready": pdf_ready,
        "data_dir_exists": bool(getattr(slm, "SHAMELA_DATA_DIR", None) and Path(slm.SHAMELA_DATA_DIR).is_dir()),
        "tools_count": len(_ALLOWED_TOOLS),
    }


@app.post("/v1/tool")
async def run_tool(body: ToolReq, tok: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    name = (body.name or "").strip()
    if name not in _ALLOWED_TOOLS:
        raise HTTPException(status_code=400, detail=f"الأداة غير مسموحة عبر خادم الشاملة البعيد: {name}")
    is_heavy = name in _HEAVY_TOOLS
    _check_rate(tok, heavy=is_heavy)

    def _exec() -> Any:
        if is_heavy:
            if not _heavy_sem.acquire(timeout=20):
                raise HTTPException(status_code=503, detail="خادم الجرد الشامل مشغول مؤقتًا؛ أعد المحاولة بعد ثوانٍ.")
            try:
                return slm.execute_mcp_tool(name, body.args or {})
            finally:
                _heavy_sem.release()
        return slm.execute_mcp_tool(name, body.args or {})

    t0 = time.monotonic()
    res = await asyncio.to_thread(_exec)
    return {"ok": True, "tool": name, "elapsed_ms": round((time.monotonic() - t0) * 1000, 1), "result": res}


@app.post("/v1/resolve-book")
async def api_resolve_book(body: ResolveBookReq, tok: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    _check_rate(tok)
    res = await asyncio.to_thread(slm.resolve_book, body.query)
    return {"ok": True, "result": res}


@app.post("/v1/resolve-books-batch")
async def api_resolve_books_batch(body: ResolveBooksBatchReq, tok: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    _check_rate(tok)
    def _run() -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for q in body.queries:
            qs = str(q or "").strip()
            if qs and qs not in out:
                out[qs] = slm.resolve_book(qs)
        return out
    res = await asyncio.to_thread(_run)
    return {"ok": True, "results": res}


@app.post("/v1/page")
async def api_get_page(body: PageReq, tok: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    _check_rate(tok)
    res = await asyncio.to_thread(slm.get_page, body.book, body.page_num, body.part)
    return {"ok": True, "result": res}


@app.post("/v1/pages-batch")
async def api_get_pages_batch(body: PagesBatchReq, tok: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    _check_rate(tok)
    def _run() -> List[Any]:
        return [slm.get_page(it.book, it.page_num, it.part) for it in body.items]
    res = await asyncio.to_thread(_run)
    return {"ok": True, "results": res}


@app.post("/v1/page-range")
async def api_get_page_range(body: PageRangeReq, tok: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    _check_rate(tok)
    res = await asyncio.to_thread(slm.get_page_range, body.book, body.start_page, body.end_page, body.part)
    return {"ok": True, "result": res}


@app.post("/v1/verify-quote")
async def api_verify_quote(body: VerifyQuoteReq, tok: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    _check_rate(tok)
    res = await asyncio.to_thread(slm.verify_quote, body.book, body.quote_text, body.part, body.page_hint)
    return {"ok": True, "result": res}


@app.post("/v1/verify-quotes-batch")
async def api_verify_quotes_batch(body: VerifyQuotesBatchReq, tok: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    _check_rate(tok)
    def _run() -> List[Any]:
        return [slm.verify_quote(it.book, it.quote_text, it.part, it.page_hint) for it in body.items]
    res = await asyncio.to_thread(_run)
    return {"ok": True, "results": res}


@app.post("/v1/toc")
async def api_get_toc(body: TocReq, tok: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    _check_rate(tok)
    res = await asyncio.to_thread(slm.get_book_toc, body.book)
    return {"ok": True, "result": res}


@app.post("/v1/search-in-book")
async def api_search_in_book(body: SearchInBookReq, tok: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    _check_rate(tok)
    res = await asyncio.to_thread(slm.search_in_book, body.book, body.query, body.limit)
    return {"ok": True, "result": res}


@app.post("/v1/search-toc")
async def api_search_toc(body: SearchTocReq, tok: Dict[str, Any] = Depends(_verify_token)) -> Dict[str, Any]:
    _check_rate(tok)
    res = await asyncio.to_thread(
        slm.search_toc_across_books,
        body.query,
        book_ids=body.book_ids,
        category=body.category,
        death_min=body.death_min,
        death_max=body.death_max,
        max_hits=body.max_hits,
        per_book_limit=body.per_book_limit,
    )
    return {"ok": True, "result": res}


@app.post("/v1/reader/page")
async def api_reader_page(body: ReaderPageReq, tok: Dict[str, Any] = Depends(_verify_token)) -> JSONResponse:
    _check_rate(tok)
    status_code, data = await asyncio.to_thread(
        _reader.build_reader_page_json,
        slm,
        book_id=body.book_id,
        book_title=body.book_title,
        rel_path=body.rel_path,
        part=body.part,
        page_num=body.page_num,
        seq=body.seq,
        highlight=body.highlight,
        strict=body.strict,
    )
    return JSONResponse(status_code=status_code, content=data)


@app.post("/v1/reader/surrounding-pages")
async def api_reader_surrounding(body: ReaderSurroundingReq, tok: Dict[str, Any] = Depends(_verify_token)) -> JSONResponse:
    _check_rate(tok)
    status_code, data = await asyncio.to_thread(
        _reader.build_surrounding_pages_json,
        slm,
        book_id=body.book_id,
        book_title=body.book_title,
        rel_path=body.rel_path,
        part=body.part,
        page_num=body.page_num,
        before=body.before,
        after=body.after,
    )
    return JSONResponse(status_code=status_code, content=data)


@app.get("/v1/reader/catalog")
async def api_reader_catalog(
    category_id: Optional[int] = Query(default=None),
    tok: Dict[str, Any] = Depends(_verify_token),
) -> List[Dict[str, Any]]:
    _check_rate(tok)
    rows = await asyncio.to_thread(_load_catalog_rows)
    if category_id is not None:
        return [b for b in rows if b.get("category_id") == category_id]
    return rows


@app.get("/v1/reader/books-search")
async def api_reader_books_search(
    q: str = Query(default=""),
    category_id: Optional[int] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    tok: Dict[str, Any] = Depends(_verify_token),
) -> Dict[str, Any]:
    _check_rate(tok)

    def _run() -> Dict[str, Any]:
        conn = slm._books_conn() if hasattr(slm, "_books_conn") else slm._open_meta_db()
        if conn is None:
            return {"books": [], "total": 0}
        try:
            query = (q or "").strip()
            cur = conn.cursor()
            if query.lstrip("#").isdigit():
                bid = int(query.lstrip("#"))
                rows = cur.execute(
                    "SELECT book_id, title_ar, category_id, category_name_ar, main_author_name_ar, "
                    "main_author_death_hijri, volume_count_observed, betaka_text FROM books WHERE book_id = ?",
                    (bid,),
                ).fetchall()
            else:
                cat_clause = "AND category_id = ?" if category_id else ""
                params: List[Any] = []
                if query:
                    clean_q = query.strip("«»\"'[]()")
                    sql = (
                        "SELECT book_id, title_ar, category_id, category_name_ar, main_author_name_ar, "
                        "main_author_death_hijri, volume_count_observed, betaka_text FROM books "
                        f"WHERE (title_ar LIKE ? OR main_author_name_ar LIKE ? OR betaka_text LIKE ?) {cat_clause} "
                        "ORDER BY CASE WHEN title_ar = ? THEN 0 WHEN title_ar LIKE ? THEN 1 "
                        "WHEN main_author_name_ar LIKE ? THEN 2 ELSE 3 END, "
                        "CASE WHEN main_author_death_hijri > 0 AND main_author_death_hijri <= 1000 THEN 0 ELSE 1 END, "
                        "volume_count_observed DESC LIMIT ?"
                    )
                    params.extend([f"%{clean_q}%", f"%{clean_q}%", f"%{clean_q}%"])
                    if category_id:
                        params.append(category_id)
                    params.extend([clean_q, f"{clean_q}%", f"{clean_q}%", limit])
                else:
                    sql = (
                        "SELECT book_id, title_ar, category_id, category_name_ar, main_author_name_ar, "
                        "main_author_death_hijri, volume_count_observed, betaka_text FROM books "
                        f"WHERE 1=1 {cat_clause} ORDER BY volume_count_observed DESC, book_id ASC LIMIT ?"
                    )
                    if category_id:
                        params.append(category_id)
                    params.append(limit)
                rows = cur.execute(sql, params).fetchall()
            out = [{
                "book_id": r[0],
                "title": r[1],
                "category_id": r[2],
                "category_name": r[3] or "عام",
                "author": r[4] or "أحد أئمة التراث",
                "death": f"{r[5]}هـ" if r[5] and r[5] != 99999 else "—",
                "volume_count": r[6] or 1,
                "betaka_snippet": (r[7] or "")[:150],
            } for r in rows]
            return {"books": out, "total": len(out)}
        finally:
            conn.close()

    return await asyncio.to_thread(_run)


@app.get("/v1/reader/pdf-info")
async def api_reader_pdf_info(
    book_id: Optional[int] = Query(default=None),
    rel_path: Optional[str] = Query(default=""),
    part: Optional[str] = Query(default=None),
    page_num: Optional[int] = Query(default=None),
    tok: Dict[str, Any] = Depends(_verify_token),
) -> Dict[str, Any]:
    _check_rate(tok)
    import shamela_pdf as _spdf
    info = await asyncio.to_thread(_spdf.resolve_pdf, book_id, rel_path or "", part, page_num)
    info.pop("pdf_path", None)
    info["remote"] = True
    return info


@app.get("/v1/reader/pdf-volumes")
async def api_reader_pdf_volumes(
    book_id: Optional[int] = Query(default=None),
    rel_path: Optional[str] = Query(default=""),
    tok: Dict[str, Any] = Depends(_verify_token),
) -> Dict[str, Any]:
    _check_rate(tok)
    import shamela_pdf as _spdf
    res = await asyncio.to_thread(_spdf.list_volumes, book_id, rel_path or "")
    res["remote"] = True
    return res


@app.get("/v1/reader/pdf-image")
async def api_reader_pdf_image(
    book_id: Optional[int] = Query(default=None),
    rel_path: Optional[str] = Query(default=""),
    part: Optional[str] = Query(default=None),
    page_num: Optional[int] = Query(default=None),
    pdf_page: Optional[int] = Query(default=None),
    tok: Dict[str, Any] = Depends(_verify_token),
) -> Response:
    _check_rate(tok)
    import shamela_pdf as _spdf
    try:
        raw = await asyncio.to_thread(_spdf.render_pdf_page, book_id, rel_path or "", part, page_num, pdf_page)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return Response(
        content=raw,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


# ── نقطة MCP القياسية (Streamable HTTP · JSON-RPC 2.0) لـ Claude Desktop وسائر عملاء MCP ──
_SUPPORTED_MCP_PROTOCOLS = {"2024-11-05", "2025-03-26", "2025-06-18"}


async def _handle_single_mcp_rpc(payload: Dict[str, Any], tok: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    rpc_id = payload.get("id")
    method = str(payload.get("method") or "")
    params = payload.get("params") or {}

    # الإشعارات القياسية (لا id لها) لا تُعاد لها رسالة JSON-RPC بل 202 Accepted
    if method.startswith("notifications/") or (rpc_id is None and method in {"initialized", "cancelled"}):
        return None

    if method == "initialize":
        req_ver = str(params.get("protocolVersion") or "").strip()
        proto = req_ver if req_ver in _SUPPORTED_MCP_PROTOCOLS else "2025-03-26"
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {
                    "name": "almoghni-shamela-mcp",
                    "title": "المغني — المكتبة الشاملة (8,602 كتاب)",
                    "version": "1.15.0",
                },
                "instructions": (
                    "خادم المكتبة الشاملة (المغني) للقراءة والتوثيق التراثي عبر 8,602 كتاب مفهرس. "
                    "استخدم search_library أو search_batch للبحث الشامل، وsearch_toc_across_books لمسح الفهارس، "
                    "وread_pages_batch لقراءة الصفحات، وverify_quote للتحقق الحرفي من النصوص قبل الاستشهاد. "
                    "كل نتيجة تحتوي حقل `url` المباشر لفتح الصفحة على خادم المغني "
                    "(بالصيغة https://mcp.almoghni.ai/book/{book_id}/{page}?part={part} ويمكن إضافة &q=كلمات_الشاهد لتظليل الشاهد تلقائيًا)؛ "
                    "اجعل إحالات الكتب والصفحات في إجابتك روابط Markdown قابلة للنقر باستخدام هذا الرابط المباشر."
                ),
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rpc_id, "result": {}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": rpc_id, "result": {"prompts": []}}
    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": rpc_id, "result": {"resources": []}}
    if method == "tools/list":
        specs = []
        for s in getattr(slm, "SHAMELA_MCP_TOOLS_SPEC", []):
            fn = s.get("function") if isinstance(s.get("function"), dict) else s
            tname = str(fn.get("name") or "").strip()
            if tname in _ALLOWED_TOOLS:
                specs.append({
                    "name": tname,
                    "description": fn.get("description", ""),
                    "inputSchema": fn.get("inputSchema") or fn.get("parameters") or {"type": "object", "properties": {}},
                    "annotations": {
                        "readOnlyHint": True,
                        "destructiveHint": False,
                        "idempotentHint": True,
                        "openWorldHint": False,
                    },
                })
        return {"jsonrpc": "2.0", "id": rpc_id, "result": {"tools": specs}}
    if method == "tools/call":
        tname = str(params.get("name") or "").strip()
        targs = params.get("arguments") or {}
        if tname not in _ALLOWED_TOOLS:
            return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32601, "message": f"Unknown tool: {tname}"}}
        is_heavy = tname in _HEAVY_TOOLS
        _check_rate(tok, heavy=is_heavy)

        def _exec_tool() -> Any:
            if is_heavy:
                if not _heavy_sem.acquire(timeout=20):
                    raise RuntimeError("خادم الجرد الشامل مشغول مؤقتًا؛ أعد المحاولة بعد ثوانٍ.")
                try:
                    return slm.execute_mcp_tool(tname, targs)
                finally:
                    _heavy_sem.release()
            return slm.execute_mcp_tool(tname, targs)

        try:
            res = await asyncio.to_thread(_exec_tool)
            res = _reader.enrich_mcp_result_with_urls(res)
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}],
                    "isError": False,
                },
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {
                    "content": [{"type": "text", "text": f"Tool execution error: {e}"}],
                    "isError": True,
                },
            }
    return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32601, "message": f"Unsupported method: {method}"}}


@app.get("/mcp")
async def mcp_get_stream() -> Response:
    # خادم stateless لا يحتاج قناة SSE دفعية؛ معيار Streamable HTTP يجيز 405 Method Not Allowed
    return Response(status_code=405, headers={"Allow": "POST, DELETE, OPTIONS"})


@app.delete("/mcp")
async def mcp_delete_session() -> Response:
    return Response(status_code=204)


@app.post("/mcp")
async def mcp_jsonrpc(request: Request, tok: Dict[str, Any] = Depends(_verify_token)) -> Response:
    payload = await request.json()
    if isinstance(payload, list):
        responses = []
        for item in payload:
            if isinstance(item, dict):
                r = await _handle_single_mcp_rpc(item, tok)
                if r is not None:
                    responses.append(r)
        if not responses:
            return Response(status_code=202)
        return JSONResponse(content=responses)
    if not isinstance(payload, dict):
        return JSONResponse(
            status_code=400,
            content={"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid JSON-RPC payload"}},
        )
    resp = await _handle_single_mcp_rpc(payload, tok)
    if resp is None:
        return Response(status_code=202)
    return JSONResponse(content=resp)
