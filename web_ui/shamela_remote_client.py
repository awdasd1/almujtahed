"""
جسر العميل الهجين لمكتبة الشاملة البعيدة — للمغني (web_ui/shamela_remote_client.py)

فلسفة الثقة الكاملة (نموذج Claude Desktop):
- تبقى الواجهة + مفاتيح OpenRouter + المحادثات + المشاريع والوكلاء 100% داخل جهاز الباحث فقط.
- في وضع `off` (الافتراضي حاليًا): تمرير فوري 100% للمكتبة المحلية بلا أي تغيير في السلوك.
- في وضع `hybrid` أو `remote_only`: تُوجَّه استدعاءات قراءة الشاملة فقط إلى سيرفر الشاملة البعيد عبر HTTPS
  بمفتاح Bearer خاص، مع كاش محلي للكتب والصفحات وتجميع نداءات التحقق (`batch`) وتراجع تلقائي للمحلي عند انقطاع الشبكة في وضع `hybrid`.
"""
from __future__ import annotations

import json
import os
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from requests.adapters import HTTPAdapter

_LOCK = threading.RLock()
_CLIENT: Optional[requests.Session] = None
_FALLBACK_CLIENT: Optional[requests.Session] = None
_CONFIG_PATH: Optional[Path] = None
_INSTALLED = False
_ORIGINALS: Dict[str, Any] = {}
_FALLBACK_WARNED_URLS: set = set()

DEFAULT_REMOTE_SHAMELA_URL = "https://mcp.almoghni.ai"

_BOOK_CACHE: "OrderedDict[str, Tuple[float, Any]]" = OrderedDict()
_PAGE_CACHE: "OrderedDict[Tuple[str, int, str], Tuple[float, Any]]" = OrderedDict()
_BOOK_CACHE_MAX = 4096
_PAGE_CACHE_MAX = 4096
_CACHE_TTL_SEC = 1800.0

_STATE: Dict[str, Any] = {
    "mode": "off",  # off | hybrid | remote_only
    "url": "",
    "token": "",
    "timeout_sec": 30.0,
}


def _default_config_path() -> Path:
    here = Path(__file__).resolve().parent
    return here / "remote_shamela_config.json"


_CLOUD_STATUS_CACHE: Tuple[float, Optional[Dict[str, Any]]] = (0.0, None)
_CLOUD_STATUS_TTL_SEC = 20.0

_MODE_LABELS: Dict[str, str] = {
    "off": "محلي فقط (مكتبة الجهاز)",
    "hybrid": "هجين (السحابي السريع + تراجع محلي)",
    "remote_only": "سحابي فقط (سيرفر المغني السحابي)",
}


def _normalize_managed_url(raw_url: str) -> str:
    u = str(raw_url or "").strip().rstrip("/")
    low = u.lower()
    if not u or "khizanat-almaarif" in low or low.endswith("/mcp"):
        return DEFAULT_REMOTE_SHAMELA_URL
    return u


def _load_config(config_path: Optional[Path] = None) -> Dict[str, Any]:
    global _CONFIG_PATH
    with _LOCK:
        if config_path is not None:
            _CONFIG_PATH = Path(config_path)
        elif _CONFIG_PATH is None:
            _CONFIG_PATH = _default_config_path()

        env_url = str(os.environ.get("REMOTE_SHAMELA_URL") or "").strip().rstrip("/")
        cfg = {
            "mode": str(os.environ.get("REMOTE_SHAMELA_MODE") or "off").strip().lower(),
            "url": env_url or DEFAULT_REMOTE_SHAMELA_URL,
            "token": str(os.environ.get("REMOTE_SHAMELA_TOKEN") or "").strip(),
            "timeout_sec": float(os.environ.get("REMOTE_SHAMELA_TIMEOUT") or 30.0),
        }
        if _CONFIG_PATH.is_file():
            try:
                disk = json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
                if isinstance(disk, dict):
                    if disk.get("mode"):
                        cfg["mode"] = str(disk["mode"]).strip().lower()
                    if disk.get("url") is not None and not env_url:
                        raw_disk_url = str(disk["url"]).strip().rstrip("/")
                        norm_url = _normalize_managed_url(raw_disk_url)
                        cfg["url"] = norm_url
                        # لا نمرّر مفتاح خادم خارجي إلى سيرفر المغني السحابي المدمج
                        if norm_url == DEFAULT_REMOTE_SHAMELA_URL:
                            cfg["token"] = ""
                    if disk.get("token") is not None and cfg["url"] != DEFAULT_REMOTE_SHAMELA_URL:
                        cfg["token"] = str(disk["token"]).strip()
                    if disk.get("timeout_sec"):
                        cfg["timeout_sec"] = float(disk["timeout_sec"])
            except Exception:
                pass
        if not cfg["url"]:
            cfg["url"] = DEFAULT_REMOTE_SHAMELA_URL
        if cfg["url"] == DEFAULT_REMOTE_SHAMELA_URL:
            cfg["token"] = ""
        if cfg["mode"] not in ("off", "hybrid", "remote_only"):
            cfg["mode"] = "off"
        _STATE.update(cfg)
        return dict(_STATE)


def save_config(*, mode: Optional[str] = None, url: Optional[str] = None, token: Optional[str] = None, timeout_sec: Optional[float] = None) -> Dict[str, Any]:
    global _CLIENT, _CLOUD_STATUS_CACHE
    with _LOCK:
        cur = _load_config()
        if mode is not None:
            m = str(mode).strip().lower()
            if m not in ("off", "hybrid", "remote_only"):
                raise ValueError("الوضع يجب أن يكون: off أو hybrid أو remote_only")
            cur["mode"] = m
        if url is not None and str(url).strip():
            cur["url"] = _normalize_managed_url(str(url))
        else:
            cur["url"] = _normalize_managed_url(cur.get("url") or DEFAULT_REMOTE_SHAMELA_URL)
        if cur["url"] == DEFAULT_REMOTE_SHAMELA_URL:
            cur["token"] = ""
        elif token is not None:
            cur["token"] = str(token).strip()
        if timeout_sec is not None:
            cur["timeout_sec"] = max(5.0, min(120.0, float(timeout_sec)))

        _STATE.update(cur)
        p = _CONFIG_PATH or _default_config_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
        if _CLIENT is not None:
            try:
                _CLIENT.close()
            except Exception:
                pass
            _CLIENT = None
        _BOOK_CACHE.clear()
        _PAGE_CACHE.clear()
        _CLOUD_STATUS_CACHE = (0.0, None)
        return public_config()


def public_config() -> Dict[str, Any]:
    with _LOCK:
        cur = _load_config()
        return {
            "mode": cur["mode"],
            "mode_label": _MODE_LABELS.get(cur["mode"], cur["mode"]),
            "managed_cloud": cur["url"] == DEFAULT_REMOTE_SHAMELA_URL,
            "timeout_sec": cur["timeout_sec"],
            "active": is_remote_enabled(),
        }


def is_remote_enabled() -> bool:
    if os.environ.get("ALMOGHNI_DISABLE_REMOTE_SHAMELA") == "1":
        return False
    return _STATE["mode"] in ("hybrid", "remote_only") and bool(_STATE["url"])


def _get_http() -> requests.Session:
    global _CLIENT
    with _LOCK:
        if _CLIENT is None:
            sess = requests.Session()
            adapter = HTTPAdapter(pool_connections=16, pool_maxsize=24)
            sess.mount("https://", adapter)
            sess.mount("http://", adapter)
            if _STATE.get("token"):
                sess.headers.update({"Authorization": f"Bearer {_STATE['token']}"})
            _CLIENT = sess
        return _CLIENT


def _get_fallback_http() -> requests.Session:
    """جلسة نظيفة لخادم الشاملة السحابي الرسمي بلا تمرير مفتاح خادم خارجي."""
    global _FALLBACK_CLIENT
    with _LOCK:
        if _FALLBACK_CLIENT is None:
            sess = requests.Session()
            adapter = HTTPAdapter(pool_connections=16, pool_maxsize=24)
            sess.mount("https://", adapter)
            sess.mount("http://", adapter)
            _FALLBACK_CLIENT = sess
        return _FALLBACK_CLIENT


def _can_fallback_to_official_cloud(path: str, status_code: int) -> bool:
    cur_url = str(_STATE.get("url") or "").strip().rstrip("/").lower()
    return (
        status_code == 404
        and path.startswith("/v1/")
        and bool(cur_url)
        and cur_url != DEFAULT_REMOTE_SHAMELA_URL
    )


def _warn_fallback_once(bad_url: str, path: str) -> None:
    key = bad_url.lower()
    if key not in _FALLBACK_WARNED_URLS:
        _FALLBACK_WARNED_URLS.add(key)
        print(
            f"⚠️ [Remote Shamela] الخادم {bad_url} أعاد HTTP 404 على {path} "
            f"(لا يطابق واجهة خادم الشاملة السحابي /v1/*) — جارٍ التراجع التلقائي إلى {DEFAULT_REMOTE_SHAMELA_URL}",
            flush=True,
        )


def _post(path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    cli = _get_http()
    r = cli.post(f"{_STATE['url']}{path}", json=payload, timeout=(8.0, _STATE["timeout_sec"]))
    if _can_fallback_to_official_cloud(path, r.status_code):
        _warn_fallback_once(_STATE["url"], path)
        fb = _get_fallback_http()
        r = fb.post(f"{DEFAULT_REMOTE_SHAMELA_URL}{path}", json=payload, timeout=(8.0, _STATE["timeout_sec"]))
    r.raise_for_status()
    return r.json()


def get_cloud_server_status(force: bool = False) -> Dict[str, Any]:
    """فحص سريع وخفيف لحالة الاتصال بسيرفر المغني السحابي المدمج مع كاش 20 ثانية."""
    global _CLOUD_STATUS_CACHE
    cur = _load_config()
    now = time.monotonic()
    if not force:
        with _LOCK:
            ts, cached = _CLOUD_STATUS_CACHE
            if cached is not None and (now - ts) < _CLOUD_STATUS_TTL_SEC:
                out = dict(cached)
                out["mode"] = cur["mode"]
                out["mode_label"] = _MODE_LABELS.get(cur["mode"], cur["mode"])
                out["active"] = is_remote_enabled()
                return out

    u = _normalize_managed_url(cur.get("url") or DEFAULT_REMOTE_SHAMELA_URL)
    t0 = time.monotonic()
    connected = False
    books_indexed = 0
    tools_count = 0
    err = ""
    try:
        with requests.Session() as cli:
            h = cli.get(f"{u}/health", timeout=(3.0, 4.5))
            if h.status_code == 404 and u != DEFAULT_REMOTE_SHAMELA_URL:
                h = cli.get(f"{DEFAULT_REMOTE_SHAMELA_URL}/health", timeout=(3.0, 4.5))
            h.raise_for_status()
            h_data = h.json() if h.content else {}
            if isinstance(h_data, dict) and str(h_data.get("status") or "").lower() == "ok":
                connected = True
                books_indexed = int(h_data.get("books_indexed") or 0)
                tools_count = int(h_data.get("tools_count") or 0)
            else:
                err = "استجابة غير متوقعة من سيرفر المغني السحابي"
    except Exception as exc:
        err = str(exc)[:180]

    ms = round((time.monotonic() - t0) * 1000, 1)
    status_obj: Dict[str, Any] = {
        "connected": connected,
        "status": "connected" if connected else "disconnected",
        "color": "green" if connected else "red",
        "label": "متصل بسيرفر المغني السحابي" if connected else "انقطع الاتصال بسيرفر المغني السحابي",
        "latency_ms": ms,
        "books_indexed": books_indexed,
        "tools_count": tools_count,
        "mode": cur["mode"],
        "mode_label": _MODE_LABELS.get(cur["mode"], cur["mode"]),
        "active": is_remote_enabled(),
        "error": err,
        "checked_at": time.time(),
    }
    with _LOCK:
        _CLOUD_STATUS_CACHE = (time.monotonic(), dict(status_obj))
    return status_obj


def test_connection(*, url: Optional[str] = None, token: Optional[str] = None) -> Dict[str, Any]:
    """فحص الاتصال الحي بسيرفر المغني السحابي المدمج وقياس زمن الاستجابة وعدد الكتب."""
    global _CLOUD_STATUS_CACHE
    cur = _load_config()
    u = _normalize_managed_url(url if (url is not None and str(url).strip()) else (cur["url"] or DEFAULT_REMOTE_SHAMELA_URL))
    t = "" if u == DEFAULT_REMOTE_SHAMELA_URL else (token if token is not None else cur["token"]).strip()
    t0 = time.monotonic()
    try:
        with requests.Session() as cli:
            h = cli.get(f"{u}/health", timeout=(6.0, 10.0))
            if h.status_code == 404:
                return {
                    "ok": False,
                    "connected": False,
                    "error": "تعذر التحقق من واجهة سيرفر المغني السحابي (HTTP 404).",
                    "latency_ms": round((time.monotonic() - t0) * 1000, 1),
                }
            h.raise_for_status()
            h_data = h.json()
            auth_ok = False
            auth_err = ""
            req_hdrs = {"Authorization": f"Bearer {t}"} if t else {}
            tr = cli.post(
                f"{u}/v1/tool",
                headers=req_hdrs,
                json={"name": "list_books", "args": {"limit": 1}},
                timeout=(6.0, 10.0),
            )
            if tr.status_code == 200:
                auth_ok = True
            else:
                auth_err = f"HTTP {tr.status_code}"
        ms = round((time.monotonic() - t0) * 1000, 1)
        with _LOCK:
            _CLOUD_STATUS_CACHE = (
                time.monotonic(),
                {
                    "connected": bool(auth_ok),
                    "status": "connected" if auth_ok else "disconnected",
                    "color": "green" if auth_ok else "red",
                    "label": "متصل بسيرفر المغني السحابي" if auth_ok else "انقطع الاتصال بسيرفر المغني السحابي",
                    "latency_ms": ms,
                    "books_indexed": int(h_data.get("books_indexed") or 0),
                    "tools_count": int(h_data.get("tools_count") or 0),
                    "mode": cur["mode"],
                    "mode_label": _MODE_LABELS.get(cur["mode"], cur["mode"]),
                    "active": is_remote_enabled(),
                    "error": auth_err,
                    "checked_at": time.time(),
                },
            )
        return {
            "ok": auth_ok,
            "connected": bool(auth_ok),
            "health": h_data,
            "auth_ok": auth_ok,
            "public_access": bool(h_data.get("public_access")),
            "auth_error": auth_err,
            "latency_ms": ms,
            "mode": cur["mode"],
            "mode_label": _MODE_LABELS.get(cur["mode"], cur["mode"]),
        }
    except Exception as exc:
        ms = round((time.monotonic() - t0) * 1000, 1)
        with _LOCK:
            _CLOUD_STATUS_CACHE = (
                time.monotonic(),
                {
                    "connected": False,
                    "status": "disconnected",
                    "color": "red",
                    "label": "انقطع الاتصال بسيرفر المغني السحابي",
                    "latency_ms": ms,
                    "books_indexed": 0,
                    "tools_count": 0,
                    "mode": cur["mode"],
                    "mode_label": _MODE_LABELS.get(cur["mode"], cur["mode"]),
                    "active": is_remote_enabled(),
                    "error": str(exc)[:180],
                    "checked_at": time.time(),
                },
            )
        return {"ok": False, "connected": False, "error": str(exc)[:240], "latency_ms": ms}


def _cache_book_unlocked(qs: str, res: Any, now: float) -> None:
    _BOOK_CACHE[qs] = (now, res)
    if isinstance(res, dict):
        bid = res.get("book_id")
        if bid not in (None, ""):
            s_bid = str(bid).strip()
            if s_bid:
                _BOOK_CACHE[s_bid] = (now, res)
                _BOOK_CACHE[f"#{s_bid}"] = (now, res)
    while len(_BOOK_CACHE) > _BOOK_CACHE_MAX:
        _BOOK_CACHE.popitem(last=False)


def _cache_page_unlocked(book: Any, page_num: int, part: Optional[str], res: Any, now: float) -> None:
    ckey = (str(book), int(page_num or 0), str(part or ""))
    _PAGE_CACHE[ckey] = (now, res)
    while len(_PAGE_CACHE) > _PAGE_CACHE_MAX:
        _PAGE_CACHE.popitem(last=False)


def resolve_books_batch_remote(queries: List[str]) -> Dict[str, Any]:
    """حل مجموعة كتب دفعة واحدة عبر السيرفر البعيد مع تخزينها في الكاش المحلي."""
    if not is_remote_enabled() or not queries:
        return {}
    now = time.monotonic()
    out: Dict[str, Any] = {}
    missing: List[str] = []
    with _LOCK:
        for q in queries:
            qs = str(q or "").strip()
            if not qs:
                continue
            hit = _BOOK_CACHE.get(qs)
            if hit and (now - hit[0]) < _CACHE_TTL_SEC:
                out[qs] = hit[1]
            elif qs not in missing:
                missing.append(qs)
    if missing:
        chunks = [missing[i:i + 200] for i in range(0, len(missing), 200)]
        def _fetch_chunk(ch: List[str]) -> Dict[str, Any]:
            return (_post("/v1/resolve-books-batch", {"queries": ch}).get("results") or {})
        if len(chunks) == 1:
            got_list = [_fetch_chunk(chunks[0])]
        else:
            with ThreadPoolExecutor(max_workers=min(4, len(chunks))) as ex:
                got_list = list(ex.map(_fetch_chunk, chunks))
        with _LOCK:
            for got in got_list:
                for k, v in got.items():
                    _cache_book_unlocked(k, v, now)
                    out[k] = v
    return out


def get_pages_batch_remote(items: List[Dict[str, Any]]) -> List[Any]:
    """جلب عشرات أو مئات الصفحات للتحقق وختم الحواشي بدفعات متوازية مع حفظها في _PAGE_CACHE."""
    if not is_remote_enabled() or not items:
        return []
    now = time.monotonic()
    results: List[Any] = [None] * len(items)
    missing_idx: Dict[Tuple[str, int, str], List[int]] = {}
    missing_payloads: List[Tuple[Tuple[str, int, str], Dict[str, Any]]] = []
    with _LOCK:
        for i, it in enumerate(items):
            bk = it.get("book")
            pg = int(it.get("page_num") or 0)
            pt = it.get("part")
            ckey = (str(bk), pg, str(pt or ""))
            hit = _PAGE_CACHE.get(ckey)
            if hit and (now - hit[0]) < _CACHE_TTL_SEC:
                _PAGE_CACHE.move_to_end(ckey)
                results[i] = hit[1]
            else:
                if ckey not in missing_idx:
                    missing_idx[ckey] = []
                    missing_payloads.append((ckey, {"book": bk, "page_num": pg, "part": pt}))
                missing_idx[ckey].append(i)

    if missing_payloads:
        chunks = [missing_payloads[i:i + 100] for i in range(0, len(missing_payloads), 100)]
        def _fetch_chunk(ch: List[Tuple[Tuple[str, int, str], Dict[str, Any]]]) -> List[Tuple[Tuple[str, int, str], Any]]:
            data = _post("/v1/pages-batch", {"items": [p for _, p in ch]})
            got = list(data.get("results") or [])
            return [(ch[j][0], got[j] if j < len(got) else None) for j in range(len(ch))]
        if len(chunks) == 1:
            chunk_results = [_fetch_chunk(chunks[0])]
        else:
            with ThreadPoolExecutor(max_workers=min(4, len(chunks))) as ex:
                chunk_results = list(ex.map(_fetch_chunk, chunks))
        with _LOCK:
            for pairs in chunk_results:
                for ckey, val in pairs:
                    _PAGE_CACHE[ckey] = (now, val)
                    while len(_PAGE_CACHE) > _PAGE_CACHE_MAX:
                        _PAGE_CACHE.popitem(last=False)
                    for orig_i in missing_idx.get(ckey, ()):
                        results[orig_i] = val
    return results


def prefetch_pages_remote(items: List[Tuple[Any, int, Optional[str]]]) -> int:
    """تسخين _PAGE_CACHE مسبقًا بمجموعة صفحات في نداءات Batch متوازية (بلا رمي استثناءات)."""
    if not is_remote_enabled() or not items:
        return 0
    seen = set()
    req_items: List[Dict[str, Any]] = []
    for bk, pg, pt in items:
        try:
            pg_i = int(pg)
        except Exception:
            continue
        ck = (str(bk), pg_i, str(pt or ""))
        if ck in seen:
            continue
        seen.add(ck)
        req_items.append({"book": bk, "page_num": pg_i, "part": (str(pt) if pt not in (None, "") else None)})
    if not req_items:
        return 0
    try:
        get_pages_batch_remote(req_items)
        return len(req_items)
    except Exception:
        return 0


def _warm_cache_from_tool_result(tool_name: str, res: Any) -> None:
    """استثمار نتائج read_pages_batch وغيرها لإحماء _PAGE_CACHE مجانًا قبل مرحلة الختم."""
    if tool_name != "read_pages_batch" or not isinstance(res, dict):
        return
    pages = res.get("pages") or res.get("results") or []
    if not isinstance(pages, list):
        return
    now = time.monotonic()
    with _LOCK:
        for p in pages:
            if not isinstance(p, dict):
                continue
            bid = p.get("book_id")
            pg = p.get("page_num") if p.get("page_num") is not None else p.get("page")
            if bid in (None, "") or pg in (None, ""):
                continue
            try:
                pg_i = int(pg)
            except Exception:
                continue
            pt = p.get("part") if p.get("part") not in (None, "") else p.get("part_raw")
            wrapped = {"status": "ok", "page": p}
            _cache_page_unlocked(str(bid), pg_i, str(pt or "") or None, wrapped, now)
            if pt in (None, ""):
                _cache_page_unlocked(str(bid), pg_i, None, wrapped, now)


_CATALOG_CACHE: Tuple[float, Optional[List[Dict[str, Any]]]] = (0.0, None)


def is_remote_only() -> bool:
    return _STATE["mode"] == "remote_only" and bool(_STATE["url"])


def _get(path: str, params: Optional[Dict[str, Any]] = None) -> Any:
    cli = _get_http()
    r = cli.get(f"{_STATE['url']}{path}", params=params or {}, timeout=(8.0, _STATE["timeout_sec"]))
    if _can_fallback_to_official_cloud(path, r.status_code):
        _warn_fallback_once(_STATE["url"], path)
        fb = _get_fallback_http()
        r = fb.get(f"{DEFAULT_REMOTE_SHAMELA_URL}{path}", params=params or {}, timeout=(8.0, _STATE["timeout_sec"]))
    r.raise_for_status()
    return r.json()


def reader_page_remote(
    *,
    book_id: Optional[int] = None,
    book_title: Optional[str] = None,
    rel_path: Optional[str] = None,
    part: Optional[str] = None,
    page_num: Optional[int] = None,
    seq: Optional[int] = None,
    highlight: Optional[str] = None,
    strict: bool = False,
) -> Optional[Dict[str, Any]]:
    """جلب صفحة قارئ المغني الداخلي بالكامل من الخادم السحابي لمن لا يملك الشاملة محليًا."""
    if not is_remote_enabled():
        return None
    cli = _get_http()
    r = cli.post(
        f"{_STATE['url']}/v1/reader/page",
        json={
            "book_id": book_id,
            "book_title": book_title,
            "rel_path": rel_path,
            "part": part,
            "page_num": page_num,
            "seq": seq,
            "highlight": highlight,
            "strict": bool(strict),
        },
        timeout=(8.0, _STATE["timeout_sec"]),
    )
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def reader_surrounding_pages_remote(
    *,
    book_id: Optional[int] = None,
    book_title: Optional[str] = None,
    rel_path: Optional[str] = None,
    part: Optional[str] = None,
    page_num: Optional[int] = 1,
    before: int = 3,
    after: int = 3,
) -> Optional[Dict[str, Any]]:
    """جلب الصفحات المجاورة لقارئ المغني الداخلي من الخادم السحابي."""
    if not is_remote_enabled():
        return None
    cli = _get_http()
    r = cli.post(
        f"{_STATE['url']}/v1/reader/surrounding-pages",
        json={
            "book_id": book_id,
            "book_title": book_title,
            "rel_path": rel_path,
            "part": part,
            "page_num": page_num,
            "before": int(before),
            "after": int(after),
        },
        timeout=(8.0, _STATE["timeout_sec"]),
    )
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def reader_catalog_remote(category_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """جلب فهرس الكتب الـ 8,602 من الخادم السحابي مع حفظه في الذاكرة المحلية 30 دقيقة."""
    global _CATALOG_CACHE
    if not is_remote_enabled():
        return []
    now = time.monotonic()
    with _LOCK:
        ts, cached = _CATALOG_CACHE
        if cached is not None and (now - ts) < _CACHE_TTL_SEC:
            rows = cached
        else:
            rows = None
    if rows is None:
        data = _get("/v1/reader/catalog")
        rows = data if isinstance(data, list) else []
        with _LOCK:
            _CATALOG_CACHE = (now, rows)
    if category_id is not None:
        return [b for b in rows if b.get("category_id") == category_id]
    return rows


def reader_search_books_remote(q: str = "", category_id: Optional[int] = None, limit: int = 50) -> Dict[str, Any]:
    """البحث اللحظي في فهرس الكتب عبر الخادم السحابي لمن لا يملك قاعدة فهرس محلية."""
    if not is_remote_enabled():
        return {"books": [], "total": 0}
    params: Dict[str, Any] = {"q": q or "", "limit": int(limit or 50)}
    if category_id is not None:
        params["category_id"] = int(category_id)
    data = _get("/v1/reader/books-search", params=params)
    return data if isinstance(data, dict) else {"books": [], "total": 0}


def reader_pdf_info_remote(
    *,
    book_id: Optional[int] = None,
    rel_path: str = "",
    part: Optional[str] = None,
    page_num: Optional[int] = None,
) -> Dict[str, Any]:
    """الاستعلام عن توفر النسخة المصوّرة (PDF) وموضع الصفحة على الخادم السحابي."""
    if not is_remote_enabled():
        return {"available": False, "reason": "الوضع السحابي غير مفعّل"}
    params: Dict[str, Any] = {}
    if book_id is not None:
        params["book_id"] = int(book_id)
    if rel_path:
        params["rel_path"] = str(rel_path)
    if part not in (None, ""):
        params["part"] = str(part)
    if page_num is not None:
        params["page_num"] = int(page_num)
    data = _get("/v1/reader/pdf-info", params=params)
    return data if isinstance(data, dict) else {"available": False}


def reader_pdf_volumes_remote(*, book_id: Optional[int] = None, rel_path: str = "") -> Dict[str, Any]:
    """جلب قائمة مجلدات النسخة المصوّرة (PDF) للكتاب من الخادم السحابي."""
    if not is_remote_enabled():
        return {"available": False, "volumes": []}
    params: Dict[str, Any] = {}
    if book_id is not None:
        params["book_id"] = int(book_id)
    if rel_path:
        params["rel_path"] = str(rel_path)
    data = _get("/v1/reader/pdf-volumes", params=params)
    return data if isinstance(data, dict) else {"available": False, "volumes": []}


def reader_pdf_image_remote(
    *,
    book_id: Optional[int] = None,
    rel_path: str = "",
    part: Optional[str] = None,
    page_num: Optional[int] = None,
    pdf_page: Optional[int] = None,
) -> bytes:
    """جلب صورة PNG لصفحة النسخة المصوّرة (PDF) مباشرة من الخادم السحابي."""
    if not is_remote_enabled():
        raise RuntimeError("الوضع السحابي غير مفعّل")
    params: Dict[str, Any] = {}
    if book_id is not None:
        params["book_id"] = int(book_id)
    if rel_path:
        params["rel_path"] = str(rel_path)
    if part not in (None, ""):
        params["part"] = str(part)
    if page_num is not None:
        params["page_num"] = int(page_num)
    if pdf_page is not None:
        params["pdf_page"] = int(pdf_page)
    cli = _get_http()
    r = cli.get(f"{_STATE['url']}/v1/reader/pdf-image", params=params, timeout=(8.0, _STATE["timeout_sec"]))
    r.raise_for_status()
    return r.content


def execute_tool_remote(tool_name: str, args: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """استدعاء أداة MCP على خادم الشاملة السحابي عبر /v1/tool وإرجاع ناتجها مباشرة (v1.15.5)."""
    if not is_remote_enabled():
        raise RuntimeError("الوضع السحابي غير مفعّل")
    data = _post("/v1/tool", {"name": str(tool_name), "args": dict(args or {})})
    if isinstance(data, dict) and "result" in data and isinstance(data["result"], dict):
        return data["result"]
    return data if isinstance(data, dict) else {"status": "error", "results": []}


def verify_quotes_batch_remote(items: List[Dict[str, Any]]) -> List[Any]:
    """التحقق المجمّع من عشرات الشواهد في نداء شبكة واحد."""
    if not is_remote_enabled() or not items:
        return []
    data = _post("/v1/verify-quotes-batch", {"items": items[:120]})
    return list(data.get("results") or [])


def install_remote_bridge(slm_module: Any, *, config_path: Optional[Path] = None) -> None:
    """تغليف دوال القراءة في shamela_local_mcp بجسر هجين شفاف (خامل 100% عند mode=off)."""
    global _INSTALLED
    with _LOCK:
        _load_config(config_path)
        if _INSTALLED:
            return
        _INSTALLED = True

        for fn_name in (
            "execute_mcp_tool",
            "resolve_book",
            "get_page",
            "get_page_range",
            "verify_quote",
            "get_book_toc",
            "search_in_book",
            "search_toc_across_books",
        ):
            if hasattr(slm_module, fn_name):
                _ORIGINALS[fn_name] = getattr(slm_module, fn_name)

        def _maybe_fallback(fn_name: str, exc: Exception, *args: Any, **kwargs: Any) -> Any:
            if _STATE["mode"] == "hybrid" and fn_name in _ORIGINALS:
                print(f"🌐 [Remote Shamela] تراجع تلقائي للمحلي في {fn_name}: {exc}", flush=True)
                return _ORIGINALS[fn_name](*args, **kwargs)
            raise exc

        def _w_execute_mcp_tool(name: str, args: Dict[str, Any]) -> Any:
            if not is_remote_enabled():
                return _ORIGINALS["execute_mcp_tool"](name, args)
            try:
                res = _post("/v1/tool", {"name": name, "args": args or {}}).get("result")
                try:
                    _warm_cache_from_tool_result(name, res)
                except Exception:
                    pass
                return res
            except Exception as exc:
                return _maybe_fallback("execute_mcp_tool", exc, name, args)

        def _w_resolve_book(query: Any, *args: Any, **kwargs: Any) -> Any:
            if not is_remote_enabled():
                return _ORIGINALS["resolve_book"](query, *args, **kwargs)
            qs = str(query or "").strip()
            # تجريد واو العطف البادئة قبل «ال» أو مطالع الكتب المشهورة («والتوحيد لابن خزيمة»، «وشرح السنة للبغوي») حتى مع الخادم البعيد (v1.15.30 / v1.15.34)
            import re as _re_waw
            if len(qs) >= 6 and _re_waw.match(
                r"^و(?=(?:ال|شرح|صحيح|سنن|مسند|تفسير|مجموع|فتح|معجم|طبقات|ديوان|كتاب|تاريخ|سير|"
                r"حاشية|مختصر|بداية|نهاية|بدائع|مواهب|روضة|تحفة|إرواء|تلخيص|عون|معالم|بذل|مغني|"
                r"موطأ|مصنف|أصول|قواعد|فروع|أحكام|إعلام|بيان|درء|منهاج|جامع|لسان|تاج|تهذيب|"
                r"خزانة|عمدة|جمهرة|يتيمة|زهر|عيون|أمالي|أدب|فحولة|مجمع|شذرات|حلية|صفة|شعب|"
                r"لطائف|مدارج|زاد|إحياء|قوت|نظم|غريب|مفردات|مقاييس|أساس|مصباح|صحاح|قاموس|دلائل|أسرار|إيضاح|مفتاح|فروق|كشاف|تأويل|مشكل|نفائس))",
                qs,
            ):
                qs = qs[1:]
            now = time.monotonic()
            with _LOCK:
                hit = _BOOK_CACHE.get(qs)
                if hit and (now - hit[0]) < _CACHE_TTL_SEC:
                    _BOOK_CACHE.move_to_end(qs)
                    return hit[1]
            try:
                res = _post("/v1/resolve-book", {"query": qs}).get("result")
                # حارس المستخرجات الجزئية («كرامات الأولياء للالكائي - من شرح أصول اعتقاد...» #4890 بدل الأصل #3276):
                # إن أعاد الخادم مستخرجًا بلفظ « - من » ولم يطلب الاستعلام ذلك، نعيد الطلب برأس العنوان بلا «للمؤلف»
                if (
                    isinstance(res, dict)
                    and res.get("status") == "ok"
                    and " - من " in str(res.get("title") or "")
                    and "من" not in qs.split()[:3]
                ):
                    import re as _re_rb
                    _hm = _re_rb.search(r"\s+ل(?=[\u0600-\u06FF])", qs)
                    if _hm and len(qs[:_hm.start()].strip()) >= 8:
                        _res2 = _post("/v1/resolve-book", {"query": qs[:_hm.start()].strip()}).get("result")
                        if (
                            isinstance(_res2, dict)
                            and _res2.get("status") == "ok"
                            and " - من " not in str(_res2.get("title") or "")
                        ):
                            res = _res2
                with _LOCK:
                    _cache_book_unlocked(qs, res, now)
                return res
            except Exception as exc:
                return _maybe_fallback("resolve_book", exc, query, *args, **kwargs)

        def _w_get_page(book: Any, page_num: int, part: Optional[str] = None, *args: Any, **kwargs: Any) -> Any:
            if not is_remote_enabled():
                return _ORIGINALS["get_page"](book, page_num, part, *args, **kwargs)
            ckey = (str(book), int(page_num or 0), str(part or ""))
            now = time.monotonic()
            with _LOCK:
                hit = _PAGE_CACHE.get(ckey)
                if hit and (now - hit[0]) < _CACHE_TTL_SEC:
                    _PAGE_CACHE.move_to_end(ckey)
                    return hit[1]
            try:
                res = _post("/v1/page", {"book": book, "page_num": int(page_num), "part": part}).get("result")
                with _LOCK:
                    _PAGE_CACHE[ckey] = (now, res)
                    if len(_PAGE_CACHE) > _PAGE_CACHE_MAX:
                        _PAGE_CACHE.popitem(last=False)
                return res
            except Exception as exc:
                return _maybe_fallback("get_page", exc, book, page_num, part, *args, **kwargs)

        def _w_get_page_range(book: Any, start_page: int, end_page: int, part: Optional[str] = None) -> Any:
            if not is_remote_enabled():
                return _ORIGINALS["get_page_range"](book, start_page, end_page, part)
            try:
                return _post("/v1/page-range", {"book": book, "start_page": int(start_page), "end_page": int(end_page), "part": part}).get("result")
            except Exception as exc:
                return _maybe_fallback("get_page_range", exc, book, start_page, end_page, part)

        def _w_verify_quote(book: Any, quote_text: str, part: Optional[str] = None, page_hint: Optional[int] = None) -> Any:
            if not is_remote_enabled():
                return _ORIGINALS["verify_quote"](book, quote_text, part, page_hint)
            try:
                return _post("/v1/verify-quote", {"book": book, "quote_text": quote_text, "part": part, "page_hint": page_hint}).get("result")
            except Exception as exc:
                return _maybe_fallback("verify_quote", exc, book, quote_text, part, page_hint)

        def _w_get_book_toc(book: Any, query: str = "", limit: int = 200, *args: Any, **kwargs: Any) -> Any:
            if not is_remote_enabled():
                return _ORIGINALS["get_book_toc"](book, query=query, limit=limit)
            try:
                payload: Dict[str, Any] = {"book": book}
                if query:
                    payload["query"] = query
                if limit is not None:
                    payload["limit"] = int(limit)
                return _post("/v1/toc", payload).get("result")
            except Exception as exc:
                return _maybe_fallback("get_book_toc", exc, book, query=query, limit=limit)

        def _w_search_in_book(book: Any, query: str, limit: int = 12) -> Any:
            if not is_remote_enabled():
                return _ORIGINALS["search_in_book"](book, query, limit)
            try:
                return _post("/v1/search-in-book", {"book": book, "query": query, "limit": int(limit)}).get("result")
            except Exception as exc:
                return _maybe_fallback("search_in_book", exc, book, query, limit)

        def _w_search_toc_across_books(
            query: str,
            book_ids: Optional[List[int]] = None,
            category: str = "",
            death_min: Optional[int] = None,
            death_max: Optional[int] = None,
            max_hits: int = 48,
            per_book_limit: int = 4,
        ) -> Any:
            if not is_remote_enabled():
                return _ORIGINALS["search_toc_across_books"](
                    query, book_ids=book_ids, category=category,
                    death_min=death_min, death_max=death_max,
                    max_hits=max_hits, per_book_limit=per_book_limit,
                )
            try:
                return _post("/v1/search-toc", {
                    "query": query, "book_ids": book_ids, "category": category,
                    "death_min": death_min, "death_max": death_max,
                    "max_hits": int(max_hits), "per_book_limit": int(per_book_limit),
                }).get("result")
            except Exception as exc:
                return _maybe_fallback(
                    "search_toc_across_books", exc,
                    query, book_ids=book_ids, category=category,
                    death_min=death_min, death_max=death_max,
                    max_hits=max_hits, per_book_limit=per_book_limit,
                )

        slm_module.execute_mcp_tool = _w_execute_mcp_tool
        slm_module.resolve_book = _w_resolve_book
        slm_module.get_page = _w_get_page
        slm_module.get_page_range = _w_get_page_range
        slm_module.verify_quote = _w_verify_quote
        slm_module.get_book_toc = _w_get_book_toc
        slm_module.search_in_book = _w_search_in_book
        slm_module.search_toc_across_books = _w_search_toc_across_books
