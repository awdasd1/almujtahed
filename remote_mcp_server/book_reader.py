"""
قارئ الكتب التراثي المباشر لخادم الشاملة السحابي (https://mcp.almoghni.ai)
- قراءة فقط (Read-Only) · صفر تسجيل للاستعلامات · سريع جدًا (< 50ms)
- روابط مباشرة للكتب والصفحات:
    /book/{book_id}
    /book/{book_id}/{page_num}?part={part}&q={highlight}
- حقن تلقائي لحقل `url` وروابط Markdown HTTPS في مخرجات `POST /mcp` لـ Claude Desktop وسائر عملاء MCP.
"""
from __future__ import annotations

import html as _html
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, urlencode

PUBLIC_BASE_URL = os.environ.get("REMOTE_SHAMELA_PUBLIC_URL", "https://mcp.almoghni.ai").strip().rstrip("/")


def build_book_url(
    book_id: Any,
    page_num: Any = None,
    part: Any = None,
    q: Optional[str] = None,
    base_url: Optional[str] = None,
) -> str:
    """بناء رابط مباشر موثّق لكتاب أو صفحة على خادم المغني السحابي."""
    base = (base_url or PUBLIC_BASE_URL).rstrip("/")
    bid_s = str(book_id or "").strip().lstrip("#")
    if not bid_s.isdigit():
        return base
    if page_num is not None and str(page_num).strip().isdigit():
        path = f"{base}/book/{bid_s}/{int(str(page_num).strip())}"
    else:
        path = f"{base}/book/{bid_s}"
    params: Dict[str, str] = {}
    p_s = str(part or "").strip()
    if p_s and p_s not in ("0", "None", "null"):
        params["part"] = p_s
    q_s = str(q or "").strip()
    if q_s:
        params["q"] = q_s[:120]
    if params:
        return f"{path}?{urlencode(params)}"
    return path


_INTERNAL_LINK_RE = re.compile(
    r"#almoghni-book/(\d+)(?:/([^/\s)]+))?(?:/(\d+))?",
)


def _rewrite_internal_md_links(text: str, base_url: Optional[str] = None) -> str:
    if not text or "#almoghni-book/" not in text:
        return text

    def _sub(m: re.Match) -> str:
        bid = m.group(1)
        g2 = m.group(2)
        g3 = m.group(3)
        if g3:
            part = None if g2 in ("_", "-", "") else g2
            return build_book_url(bid, g3, part=part, base_url=base_url)
        if g2 and g2.isdigit():
            return build_book_url(bid, g2, base_url=base_url)
        return build_book_url(bid, base_url=base_url)

    return _INTERNAL_LINK_RE.sub(_sub, text)


def enrich_mcp_result_with_urls(obj: Any, *, base_url: Optional[str] = None, _depth: int = 0) -> Any:
    """حقن حقل `url` المباشر وتحديث روابط Markdown في مخرجات أدوات `POST /mcp` (بلا تعديل الأصل)."""
    if _depth > 9 or obj is None:
        return obj
    if isinstance(obj, str):
        return _rewrite_internal_md_links(obj, base_url=base_url)
    if isinstance(obj, list):
        return [enrich_mcp_result_with_urls(x, base_url=base_url, _depth=_depth + 1) for x in obj]
    if isinstance(obj, dict):
        out: Dict[str, Any] = {}
        for k, v in obj.items():
            out[k] = enrich_mcp_result_with_urls(v, base_url=base_url, _depth=_depth + 1)

        bid = out.get("book_id")
        if bid is None and isinstance(out.get("book"), dict):
            bid = out["book"].get("book_id")
        if bid not in (None, "") and str(bid).lstrip("#").isdigit():
            pg = out.get("page_num")
            if pg is None:
                pg = out.get("page")
            if isinstance(pg, dict):
                pt_in = pg.get("part") if pg.get("part") not in (None, "") else pg.get("part_raw")
                pn_in = pg.get("page_num") if pg.get("page_num") is not None else pg.get("page")
                if pn_in not in (None, "") and str(pn_in).isdigit():
                    pg["url"] = build_book_url(bid, pn_in, part=pt_in, base_url=base_url)
                    out.setdefault("url", pg["url"])
            elif pg not in (None, "") and str(pg).isdigit():
                pt = out.get("part") if out.get("part") not in (None, "") else (
                    out.get("part_raw") if out.get("part_raw") not in (None, "") else out.get("vol")
                )
                out["url"] = build_book_url(bid, pg, part=pt, base_url=base_url)
            else:
                out.setdefault("url", build_book_url(bid, base_url=base_url))
        return out
    return obj


def _e(val: Any) -> str:
    return _html.escape(str(val or ""), quote=True)


def _format_body_paragraphs(raw: str) -> str:
    txt = str(raw or "").strip()
    if not txt:
        return "<p class='empty-note'>لا يوجد نص في هذه الصفحة.</p>"
    # إزالة وسوم HTML غير الآمنة مع الإبقاء على فواصل الأسطر النظيفة
    txt = re.sub(r"<br\s*/?>", "\n", txt, flags=re.I)
    txt = re.sub(r"</p\s*>", "\n\n", txt, flags=re.I)
    txt = re.sub(r"<[^>]+>", "", txt)
    paras = [p.strip() for p in re.split(r"\n{1,}", txt) if p.strip()]
    return "\n".join(f"<p>{_e(p)}</p>" for p in paras)


def _find_prev_next_and_parts(
    rb: Dict[str, Any],
    cur_part: str,
    cur_page: int,
) -> Tuple[Optional[Tuple[str, int]], Optional[Tuple[str, int]], List[str], Optional[int]]:
    entries = rb.get("entries") or []
    # توحيد الموضع (part, page_num) مرتبًا حسب الظهور في الكتاب
    ordered: List[Tuple[str, int, Optional[int]]] = []
    seen = set()
    parts_list: List[str] = []
    seen_parts = set()
    for e in entries:
        pt = str(e.get("part") or "").strip()
        try:
            pn = int(e.get("page_num"))
        except Exception:
            continue
        if pt and pt not in seen_parts:
            seen_parts.add(pt)
            parts_list.append(pt)
        key = (pt, pn)
        if key not in seen:
            seen.add(key)
            pid = e.get("page_id")
            try:
                pid_i = int(pid) if pid is not None else None
            except Exception:
                pid_i = None
            ordered.append((pt, pn, pid_i))

    cur_idx = -1
    cur_pid: Optional[int] = None
    for idx, (pt, pn, pid_i) in enumerate(ordered):
        if pn == cur_page and (pt == cur_part or (not cur_part and idx >= 0)):
            cur_idx = idx
            cur_pid = pid_i
            break
    if cur_idx < 0:
        for idx, (pt, pn, pid_i) in enumerate(ordered):
            if pn == cur_page:
                cur_idx = idx
                cur_pid = pid_i
                break

    prev_loc = (ordered[cur_idx - 1][0], ordered[cur_idx - 1][1]) if cur_idx > 0 else None
    next_loc = (ordered[cur_idx + 1][0], ordered[cur_idx + 1][1]) if (0 <= cur_idx < len(ordered) - 1) else None
    return prev_loc, next_loc, parts_list, cur_pid


def _heading_chain_and_toc(
    rb: Dict[str, Any],
    cur_pid: Optional[int],
    book_id: int,
) -> Tuple[List[str], List[Dict[str, Any]]]:
    rows = rb["toc"]() if callable(rb.get("toc")) else []
    if not rows:
        return [], []
    pid_to_loc: Dict[int, Tuple[str, int]] = {}
    for e in (rb.get("entries") or []):
        pid = e.get("page_id")
        if pid is not None:
            try:
                pid_to_loc[int(pid)] = (str(e.get("part") or "").strip(), int(e.get("page_num")))
            except Exception:
                pass

    sorted_rows = sorted(
        [r for r in rows if isinstance(r, dict)],
        key=lambda r: int(r["page_id"]) if str(r.get("page_id") or "").lstrip("-").isdigit() else 10**12,
    )
    toc_items: List[Dict[str, Any]] = []
    id_map: Dict[Any, Dict[str, Any]] = {}
    last_before: Optional[Dict[str, Any]] = None
    for r in sorted_rows:
        t = str(r.get("title_text") or "").strip()
        if not t:
            continue
        pid_raw = r.get("page_id")
        try:
            pid_i = int(pid_raw)
        except Exception:
            pid_i = None
        tid = r.get("shamela_title_id")
        if tid is not None:
            id_map[tid] = r
        if cur_pid is not None and pid_i is not None and pid_i <= cur_pid:
            last_before = r
        loc = pid_to_loc.get(pid_i) if pid_i is not None else None
        if loc:
            pt, pn = loc
            href = f"/book/{book_id}/{pn}" + (f"?part={quote(pt)}" if pt else "")
            loc_label = f"{pt}/{pn}" if pt else f"ص {pn}"
            toc_items.append({"title": t, "href": href, "loc": loc_label, "active": bool(cur_pid is not None and pid_i == cur_pid)})
        if len(toc_items) >= 450:
            break

    chain: List[str] = []
    node = last_before
    guard = 0
    while node and guard < 6:
        t = str(node.get("title_text") or "").strip()
        if t:
            chain.append(t)
        parent = node.get("parent_id")
        if not parent or parent == node.get("shamela_title_id"):
            break
        node = id_map.get(parent)
        guard += 1
    chain.reverse()
    return chain, toc_items


_READER_CSS = """
:root {
  --bg: #faf7f2;
  --paper: #ffffff;
  --ink: #1f1d1a;
  --muted: #665f55;
  --accent: #0f6e56;
  --accent-soft: #e6f4ef;
  --border: #e7dfd2;
  --mark: #fff1a8;
  --shadow: 0 8px 28px rgba(31, 29, 26, 0.06);
  --font-size: 20px;
}
[data-theme="dark"] {
  --bg: #141517;
  --paper: #1c1e22;
  --ink: #ece8df;
  --muted: #a39d92;
  --accent: #4ecba6;
  --accent-soft: #1a332c;
  --border: #2c3037;
  --mark: #5b4b13;
  --shadow: 0 8px 28px rgba(0, 0, 0, 0.35);
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: "Amiri", "Noto Naskh Arabic", "Traditional Arabic", "Geeza Pro", Georgia, serif;
  line-height: 1.95;
  direction: rtl;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.topbar {
  position: sticky; top: 0; z-index: 20;
  background: var(--paper);
  border-bottom: 1px solid var(--border);
  padding: 10px 18px;
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
}
.brand {
  font-family: system-ui, -apple-system, "Segoe UI", Tahoma, sans-serif;
  font-weight: 700; font-size: 15px; color: var(--accent);
  display: inline-flex; align-items: center; gap: 6px;
}
.spacer { flex: 1; }
.btn {
  font-family: system-ui, -apple-system, "Segoe UI", Tahoma, sans-serif;
  font-size: 13px; padding: 6px 12px; border-radius: 8px;
  border: 1px solid var(--border); background: var(--bg); color: var(--ink);
  cursor: pointer; display: inline-flex; align-items: center; gap: 5px;
}
.btn:hover { border-color: var(--accent); color: var(--accent); text-decoration: none; }
.btn-primary { background: var(--accent); color: #fff; border-color: var(--accent); }
.btn-primary:hover { opacity: .92; color: #fff; }
.jump-form { display: inline-flex; align-items: center; gap: 6px; }
.jump-form input, .jump-form select {
  font-family: system-ui, sans-serif; font-size: 13px;
  padding: 5px 8px; border-radius: 7px; border: 1px solid var(--border);
  background: var(--bg); color: var(--ink); width: 72px; text-align: center;
}
.layout {
  max-width: 1120px; margin: 22px auto 48px; padding: 0 16px;
  display: grid; grid-template-columns: 1fr; gap: 20px;
}
.layout.has-toc.toc-open { grid-template-columns: 290px 1fr; }
@media (max-width: 860px) {
  .layout.has-toc.toc-open { grid-template-columns: 1fr; }
}
.toc-panel {
  display: none; background: var(--paper); border: 1px solid var(--border);
  border-radius: 14px; padding: 14px; box-shadow: var(--shadow);
  max-height: calc(100vh - 96px); overflow-y: auto; position: sticky; top: 72px;
  font-family: system-ui, -apple-system, "Segoe UI", Tahoma, sans-serif;
}
.layout.toc-open .toc-panel { display: block; }
.toc-panel h3 { margin: 0 0 10px; font-size: 14px; color: var(--accent); }
.toc-filter {
  width: 100%; padding: 7px 10px; border-radius: 8px; border: 1px solid var(--border);
  background: var(--bg); color: var(--ink); font-size: 13px; margin-bottom: 10px;
}
.toc-list { list-style: none; margin: 0; padding: 0; }
.toc-list li { border-bottom: 1px dashed var(--border); }
.toc-list a {
  display: flex; justify-content: space-between; gap: 8px;
  padding: 7px 4px; font-size: 13px; color: var(--ink); line-height: 1.5;
}
.toc-list a.active, .toc-list a:hover { color: var(--accent); font-weight: 600; text-decoration: none; }
.toc-loc { color: var(--muted); font-size: 11.5px; white-space: nowrap; }
.card {
  background: var(--paper); border: 1px solid var(--border);
  border-radius: 16px; padding: 26px 32px; box-shadow: var(--shadow);
}
@media (max-width: 600px) { .card { padding: 18px 16px; } }
.book-meta {
  border-bottom: 1px solid var(--border); padding-bottom: 14px; margin-bottom: 18px;
}
.book-title { margin: 0 0 6px; font-size: 25px; line-height: 1.45; }
.meta-row {
  font-family: system-ui, -apple-system, "Segoe UI", Tahoma, sans-serif;
  font-size: 13px; color: var(--muted);
  display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: center;
}
.pill {
  background: var(--accent-soft); color: var(--accent);
  padding: 2px 10px; border-radius: 999px; font-weight: 600; font-size: 12.5px;
}
.breadcrumb {
  font-family: system-ui, -apple-system, "Segoe UI", Tahoma, sans-serif;
  font-size: 13px; color: var(--muted); background: var(--bg);
  padding: 8px 12px; border-radius: 10px; margin-bottom: 18px;
  border-right: 3px solid var(--accent);
}
.page-body { font-size: var(--font-size); line-height: 2.05; }
.page-body p { margin: 0 0 14px; text-align: justify; }
mark.q-hit {
  background: var(--mark); color: inherit; padding: 1px 3px; border-radius: 4px;
}
.footnotes {
  margin-top: 24px; padding-top: 14px; border-top: 1px solid var(--border);
  font-size: calc(var(--font-size) - 3px); color: var(--muted); line-height: 1.85;
}
.footnotes-title {
  font-family: system-ui, sans-serif; font-size: 12.5px; font-weight: 700;
  color: var(--accent); margin-bottom: 8px;
}
.pager {
  display: flex; justify-content: space-between; align-items: center; gap: 10px;
  margin-top: 24px; padding-top: 16px; border-top: 1px solid var(--border);
  flex-wrap: wrap;
}
.footer-note {
  text-align: center; font-family: system-ui, sans-serif;
  font-size: 12px; color: var(--muted); margin: 22px 0 36px;
}
"""


def render_book_page_html(
    slm: Any,
    book_id: int,
    page_num: Optional[int] = None,
    part: Optional[str] = None,
    q: Optional[str] = None,
) -> Tuple[int, str]:
    """توليد صفحة قراءة HTML كاملة لكتاب/صفحة من الشاملة السحابية."""
    rb = slm._readable_book(book_id)
    card = slm.resolve_book(book_id) or {}
    if not rb:
        return 404, _render_error_page(f"تعذر العثور على الكتاب رقم #{book_id} في المكتبة.")

    # إذا لم يُحدد رقم صفحة، نفتح أول صفحة فعلية في الكتاب
    if page_num is None:
        entries = rb.get("entries") or []
        if not entries:
            return 404, _render_error_page(f"الكتاب رقم #{book_id} لا يحتوي على صفحات مقروءة.")
        first = entries[0]
        part = part if part not in (None, "") else (str(first.get("part") or "").strip() or None)
        try:
            page_num = int(first.get("page_num") or 1)
        except Exception:
            page_num = 1

    res = slm.get_page(book_id, int(page_num), part=(str(part).strip() if part not in (None, "") else None))
    if not isinstance(res, dict) or res.get("status") != "ok":
        return 404, _render_error_page(f"تعذر العثور على الصفحة {page_num} في الكتاب #{book_id}.")

    book = res.get("book") or card or {}
    pg = res.get("page") or {}
    title = str(book.get("title") or slm._readable_title(rb, book_id) or f"كتاب #{book_id}").strip()
    author = str(book.get("author") or slm._readable_author(rb, book_id) or "").strip()
    category = str(book.get("category") or "").strip()
    death_y = book.get("death_year")
    cur_part = str(pg.get("part") or "").strip()
    cur_page = int(pg.get("page_num") or page_num)

    prev_loc, next_loc, parts_list, cur_pid = _find_prev_next_and_parts(rb, cur_part, cur_page)
    chain, toc_items = _heading_chain_and_toc(rb, cur_pid, book_id)

    loc_badge = f"الجزء {cur_part} · صفحة {cur_page}" if cur_part else f"صفحة {cur_page}"
    cite_loc = f"({cur_part}/{cur_page})" if cur_part else f"ص ({cur_page})"
    cite_text = f"{title} — {author} {cite_loc}" if author else f"{title} {cite_loc}"

    prev_btn = (
        f'<a class="btn" href="/book/{book_id}/{prev_loc[1]}'
        + (f'?part={quote(prev_loc[0])}' if prev_loc[0] else '')
        + '">→ الصفحة السابقة</a>'
        if prev_loc else '<span class="btn" style="opacity:.4;pointer-events:none;">→ الصفحة السابقة</span>'
    )
    next_btn = (
        f'<a class="btn" href="/book/{book_id}/{next_loc[1]}'
        + (f'?part={quote(next_loc[0])}' if next_loc[0] else '')
        + '">الصفحة التالية ←</a>'
        if next_loc else '<span class="btn" style="opacity:.4;pointer-events:none;">الصفحة التالية ←</span>'
    )

    part_selector = ""
    if len(parts_list) > 1:
        opts = "".join(
            f'<option value="{_e(p)}"{" selected" if p == cur_part else ""}>ج {_e(p)}</option>'
            for p in parts_list
        )
        part_selector = f'<select name="part" aria-label="الجزء">{opts}</select>'
    elif cur_part:
        part_selector = f'<input type="hidden" name="part" value="{_e(cur_part)}">'

    breadcrumb_html = ""
    if chain:
        breadcrumb_html = '<div class="breadcrumb">' + " ‹ ".join(_e(c) for c in chain) + "</div>"

    body_html = _format_body_paragraphs(pg.get("body") or "")
    fn_raw = str(pg.get("footnotes") or "").strip()
    fn_html = ""
    if fn_raw:
        fn_html = (
            '<div class="footnotes">'
            '<div class="footnotes-title">حاشية الكتاب / المحقق</div>'
            + _format_body_paragraphs(fn_raw)
            + "</div>"
        )

    toc_html = ""
    toc_btn = ""
    has_toc_cls = ""
    if toc_items:
        has_toc_cls = "has-toc"
        toc_btn = '<button type="button" class="btn" id="tocToggleBtn">📑 الفهرس</button>'
        lis = "".join(
            f'<li><a href="{_e(it["href"])}" class="{"active" if it["active"] else ""}">'
            f'<span>{_e(it["title"])}</span><span class="toc-loc">{_e(it["loc"])}</span></a></li>'
            for it in toc_items
        )
        toc_html = (
            '<aside class="toc-panel" id="tocPanel">'
            f'<h3>فهرس الأبواب ({len(toc_items)})</h3>'
            '<input class="toc-filter" id="tocFilter" type="search" placeholder="ابحث في أبواب الكتاب…">'
            f'<ul class="toc-list" id="tocList">{lis}</ul>'
            "</aside>"
        )

    death_pill = f"<span>ت {_e(death_y)} هـ</span>" if death_y else ""
    cat_pill = f"<span>القسم: {_e(category)}</span>" if category else ""
    author_pill = f"<span>المؤلف: <strong>{_e(author)}</strong></span>" if author else ""

    q_js = _html.escape(str(q or "").strip(), quote=True)
    cite_js = _html.escape(cite_text, quote=True)

    page_html = f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(title)} ({_e(loc_badge)}) — المغني</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&display=swap" rel="stylesheet">
<style>{_READER_CSS}</style>
</head>
<body>
<header class="topbar">
  <a class="brand" href="/">📚 المغني · المكتبة الشاملة</a>
  {toc_btn}
  <form class="jump-form" id="jumpForm" action="/book/{book_id}" method="get" onsubmit="return jumpToPage(event, {book_id})">
    {part_selector}
    <input type="number" name="page" id="jumpPage" min="1" value="{cur_page}" aria-label="الصفحة" title="رقم الصفحة">
    <button type="submit" class="btn">انتقال</button>
  </form>
  <span class="spacer"></span>
  <button type="button" class="btn btn-primary" id="webPdfBtn" style="display:none;" onclick="openWebPdf()">🖼️ النسخة المصوّرة</button>
  <button type="button" class="btn" onclick="copyCite()" id="copyBtn" data-cite="{cite_js}">📋 نسخ الإحالة</button>
  <button type="button" class="btn" onclick="adjFont(2)" title="تكبير الخط">أ+</button>
  <button type="button" class="btn" onclick="adjFont(-2)" title="تصغير الخط">أ-</button>
  <button type="button" class="btn" onclick="toggleTheme()" title="الوضع الليلي">🌓</button>
</header>

<main class="layout {has_toc_cls}" id="readerLayout">
  {toc_html}
  <article class="card">
    <div class="book-meta">
      <h1 class="book-title">{_e(title)}</h1>
      <div class="meta-row">
        <span class="pill">{_e(loc_badge)}</span>
        {author_pill}
        {death_pill}
        {cat_pill}
        <span>كتاب #{book_id}</span>
      </div>
    </div>
    {breadcrumb_html}
    <section class="page-body" id="pageBody" data-q="{q_js}">
      {body_html}
    </section>
    {fn_html}
    <nav class="pager">
      {prev_btn}
      <span class="pill">{_e(loc_badge)}</span>
      {next_btn}
    </nav>
  </article>
</main>

<div id="webPdfModal" style="display:none;position:fixed;inset:0;z-index:100;background:rgba(0,0,0,.78);align-items:center;justify-content:center;padding:16px;">
  <div style="background:var(--paper);border-radius:14px;max-width:940px;width:100%;max-height:94vh;display:flex;flex-direction:column;overflow:hidden;border:1px solid var(--border);">
    <div style="padding:10px 14px;border-bottom:1px solid var(--border);display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
      <strong style="font-family:system-ui,sans-serif;font-size:14px;">🖼️ النسخة المصوّرة — {_e(title)}</strong>
      <span id="webPdfMeta" class="pill"></span>
      <span class="spacer"></span>
      <button type="button" class="btn" onclick="stepWebPdf(-1)">→ السابقة</button>
      <button type="button" class="btn" onclick="stepWebPdf(1)">التالية ←</button>
      <button type="button" class="btn" onclick="closeWebPdf()">✕ إغلاق</button>
    </div>
    <div style="overflow:auto;padding:14px;text-align:center;background:var(--bg);flex:1;">
      <img id="webPdfImg" alt="صفحة النسخة المصوّرة" style="max-width:100%;height:auto;border-radius:8px;box-shadow:var(--shadow);">
    </div>
  </div>
</div>

<div class="footer-note">
  المكتبة الشاملة السحابية — المغني (قراءة فقط · صفر تسجيل للاستعلامات) ·
  <a href="/">نقطة MCP لـ Claude Desktop</a>
</div>

<script>
(function() {{
  const savedTheme = localStorage.getItem('almoghni_reader_theme');
  if (savedTheme === 'dark') document.documentElement.setAttribute('data-theme', 'dark');
  const savedFs = parseInt(localStorage.getItem('almoghni_reader_fs') || '20', 10);
  if (savedFs >= 14 && savedFs <= 32) document.documentElement.style.setProperty('--font-size', savedFs + 'px');

  window.toggleTheme = function() {{
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    if (isDark) {{
      document.documentElement.removeAttribute('data-theme');
      localStorage.setItem('almoghni_reader_theme', 'light');
    }} else {{
      document.documentElement.setAttribute('data-theme', 'dark');
      localStorage.setItem('almoghni_reader_theme', 'dark');
    }}
  }};
  window.adjFont = function(delta) {{
    const cur = parseInt(getComputedStyle(document.documentElement).getPropertyValue('--font-size') || '20', 10);
    const nxt = Math.max(14, Math.min(32, cur + delta));
    document.documentElement.style.setProperty('--font-size', nxt + 'px');
    localStorage.setItem('almoghni_reader_fs', String(nxt));
  }};
  window.copyCite = function() {{
    const btn = document.getElementById('copyBtn');
    const txt = btn.getAttribute('data-cite') || '';
    navigator.clipboard.writeText(txt).then(() => {{
      const old = btn.textContent;
      btn.textContent = '✅ نُسخت الإحالة';
      setTimeout(() => btn.textContent = old, 1600);
    }});
  }};
  window.jumpToPage = function(ev, bid) {{
    ev.preventDefault();
    const pg = parseInt(document.getElementById('jumpPage').value || '1', 10);
    const partEl = document.querySelector('#jumpForm [name="part"]');
    const pt = partEl ? partEl.value.trim() : '';
    window.location.href = '/book/' + bid + '/' + (pg > 0 ? pg : 1) + (pt ? '?part=' + encodeURIComponent(pt) : '');
    return false;
  }};

  const tocBtn = document.getElementById('tocToggleBtn');
  const layout = document.getElementById('readerLayout');
  if (tocBtn && layout) {{
    tocBtn.addEventListener('click', () => layout.classList.toggle('toc-open'));
  }}
  const tocFilter = document.getElementById('tocFilter');
  if (tocFilter) {{
    const normAr = s => (s || '').replace(/[\\u064B-\\u065F\\u0670\\u0640]/g, '').replace(/[أإآٱ]/g, 'ا').replace(/ة/g, 'ه').replace(/ى/g, 'ي');
    tocFilter.addEventListener('input', () => {{
      const qn = normAr(tocFilter.value.trim());
      document.querySelectorAll('#tocList li').forEach(li => {{
        li.style.display = (!qn || normAr(li.textContent).includes(qn)) ? '' : 'none';
      }});
    }});
  }}

  // زر النسخة المصوّرة (يظهر تلقائيًا متى كانت المصوّرة متاحة على الخادم السحابي)
  let _pdfInfo = null, _pdfCur = 1;
  const _pdfQs = 'book_id={book_id}&page_num={cur_page}' + ({json.dumps(cur_part)} ? '&part=' + encodeURIComponent({json.dumps(cur_part)}) : '');
  fetch('/v1/reader/pdf-info?' + _pdfQs).then(r => r.ok ? r.json() : null).then(d => {{
    if (d && d.available) {{
      _pdfInfo = d;
      _pdfCur = d.pdf_page || 1;
      const b = document.getElementById('webPdfBtn');
      if (b) b.style.display = '';
    }}
  }}).catch(() => {{}});
  function _loadWebPdfImg() {{
    const img = document.getElementById('webPdfImg');
    const meta = document.getElementById('webPdfMeta');
    if (meta && _pdfInfo) meta.textContent = 'ص ' + _pdfCur + (_pdfInfo.pdf_pages ? ' / ' + _pdfInfo.pdf_pages : '');
    if (img) img.src = '/v1/reader/pdf-image?' + _pdfQs + '&pdf_page=' + _pdfCur;
  }}
  window.openWebPdf = function() {{
    if (!_pdfInfo) return;
    document.getElementById('webPdfModal').style.display = 'flex';
    _loadWebPdfImg();
  }};
  window.closeWebPdf = function() {{
    document.getElementById('webPdfModal').style.display = 'none';
  }};
  window.stepWebPdf = function(delta) {{
    if (!_pdfInfo) return;
    const maxP = _pdfInfo.pdf_pages || 99999;
    _pdfCur = Math.max(1, Math.min(maxP, _pdfCur + delta));
    _loadWebPdfImg();
  }};

  // تظليل آمن غير حساس للتشكيل للجملة الممررة عبر ?q=...
  const bodyEl = document.getElementById('pageBody');
  const qRaw = (bodyEl && bodyEl.getAttribute('data-q') || '').trim();
  if (qRaw && qRaw.length >= 3) {{
    const cleanQ = qRaw.replace(/[\\u064B-\\u065F\\u0670\\u0640]/g, '').trim();
    const words = cleanQ.split(/\\s+/).filter(w => w.length >= 2).slice(0, 6);
    if (words.length) {{
      const makeFlex = w => w.split('').map(ch => {{
        if ('أإآا'.includes(ch)) return '[أإآا][\\u064B-\\u065F\\u0670\\u0640]*';
        if ('ةه'.includes(ch)) return '[ةه][\\u064B-\\u065F\\u0670\\u0640]*';
        if ('يى'.includes(ch)) return '[يى][\\u064B-\\u065F\\u0670\\u0640]*';
        return ch.replace(/[.*+?^${{}}()|[\\]\\\\]/g, '\\\\$&') + '[\\u064B-\\u065F\\u0670\\u0640]*';
      }}).join('');
      const pat = new RegExp('(' + words.map(makeFlex).join('\\\\s+') + ')', 'g');
      let firstMark = null;
      bodyEl.querySelectorAll('p').forEach(p => {{
        const orig = p.textContent || '';
        if (pat.test(orig)) {{
          pat.lastIndex = 0;
          const frag = document.createDocumentFragment();
          let lastIdx = 0;
          let m;
          while ((m = pat.exec(orig)) !== null) {{
            if (m.index > lastIdx) frag.appendChild(document.createTextNode(orig.slice(lastIdx, m.index)));
            const mk = document.createElement('mark');
            mk.className = 'q-hit';
            mk.textContent = m[0];
            if (!firstMark) firstMark = mk;
            frag.appendChild(mk);
            lastIdx = pat.lastIndex;
          }}
          if (lastIdx < orig.length) frag.appendChild(document.createTextNode(orig.slice(lastIdx)));
          p.textContent = '';
          p.appendChild(frag);
        }}
      }});
      if (firstMark) firstMark.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
    }}
  }}
}})();
</script>
</body>
</html>"""
    return 200, page_html


def _render_error_page(msg: str) -> str:
    return f"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>المغني — المكتبة الشاملة</title><style>{_READER_CSS}</style></head>
<body>
<header class="topbar"><a class="brand" href="/">📚 المغني · المكتبة الشاملة</a></header>
<main class="layout"><article class="card"><h2>{_e(msg)}</h2><p><a class="btn btn-primary" href="/">العودة إلى الصفحة الرئيسية</a></p></article></main>
</body></html>"""


def _resolve_reader_book_id(
    slm: Any,
    book_id: Optional[int] = None,
    book_title: Optional[str] = None,
    rel_path: Optional[str] = None,
) -> Optional[int]:
    if book_id is not None and str(book_id).strip().lstrip("#").isdigit():
        return int(str(book_id).strip().lstrip("#"))
    if rel_path:
        m = re.search(r"(?:^|[\\/])(\d{1,6})__", str(rel_path))
        if m:
            return int(m.group(1))
        tail = re.split(r"[\\/]", str(rel_path).strip().rstrip("/\\"))[-1]
        if tail:
            rb_row = slm.resolve_book(tail)
            if isinstance(rb_row, dict) and rb_row.get("book_id"):
                return int(rb_row["book_id"])
    if book_title:
        rb_row = slm.resolve_book(str(book_title).strip())
        if isinstance(rb_row, dict) and rb_row.get("book_id"):
            return int(rb_row["book_id"])
    return None


def _norm_ar_words(s: str) -> List[str]:
    s = re.sub(r"<[^>]+>", " ", str(s or ""))
    s = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", s)
    s = re.sub(r"[أإآٱ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
    return [w for w in re.split(r"[^\w\u0600-\u06ff]+", s) if len(w) >= 3][:8]


def _page_matches_highlight(body: str, words: List[str]) -> bool:
    if not words or not body:
        return False
    b = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", body)
    b = re.sub(r"[أإآٱ]", "ا", b).replace("ة", "ه").replace("ى", "ي")
    hits = sum(1 for w in words if w in b)
    return hits >= max(1, int(len(words) * 0.6))


def _page_nums_match(a: Any, b: Any) -> bool:
    try:
        return int(a) == int(b)
    except Exception:
        return str(a or "").strip() == str(b or "").strip()


def build_reader_page_json(
    slm: Any,
    *,
    book_id: Optional[int] = None,
    book_title: Optional[str] = None,
    rel_path: Optional[str] = None,
    part: Optional[str] = None,
    page_num: Optional[int] = None,
    seq: Optional[int] = None,
    highlight: Optional[str] = None,
    strict: bool = False,
) -> Tuple[int, Dict[str, Any]]:
    """استجابة JSON مطابقة 100% لـ /api/book/page لقارئ تطبيق المغني الداخلي."""
    bid = _resolve_reader_book_id(slm, book_id=book_id, book_title=book_title, rel_path=rel_path)
    if not bid:
        return 404, {"detail": "تعذر تحديد الكتاب المطلوب للقراءة."}
    rb = slm._readable_book(bid)
    if not rb:
        return 404, {"detail": f"تعذر العثور على الكتاب #{bid} في المكتبة السحابية."}
    entries = rb.get("entries") or []
    if not entries:
        return 404, {"detail": "الكتاب لا يحتوي صفحات صالحة للقراءة."}

    card = slm.resolve_book(bid) or {}
    meta = rb.get("meta") or {}
    parts_list: List[str] = []
    seen_p = set()
    for e in entries:
        ps = str(e.get("part") or "").strip()
        if ps and ps not in seen_p:
            seen_p.add(ps)
            parts_list.append(ps)

    title = str(meta.get("title_ar") or card.get("title") or book_title or f"كتاب #{bid}").strip()
    author = str(meta.get("main_author_name_ar") or card.get("author") or "أحد أئمة التراث").strip()
    death_year = meta.get("main_author_death_hijri") if meta.get("main_author_death_hijri") is not None else card.get("death_year")
    category = str(meta.get("category_name_ar") or card.get("category") or "عام").strip()
    betaka = str(meta.get("betaka_text") or card.get("betaka_text") or "").strip()
    resolved_rel = str(card.get("rel_path") or rel_path or f"remote/{bid}").strip()

    target_idx = 0
    if seq is not None and not strict and 1 <= int(seq) <= len(entries):
        target_idx = int(seq) - 1
    elif part is not None and page_num is not None:
        p_str = str(part).strip()
        if p_str in ("None", "null"):
            p_str = ""
        found = False
        for i, e in enumerate(entries):
            if str(e.get("part") or "").strip() == p_str and _page_nums_match(e.get("page_num"), page_num):
                target_idx = i
                found = True
                break
        if not found and p_str == "1":
            for i, e in enumerate(entries):
                if not str(e.get("part") or "").strip() and _page_nums_match(e.get("page_num"), page_num):
                    target_idx = i
                    found = True
                    break
        if not found and strict:
            return 200, {
                "book_id": bid,
                "book_title": title,
                "author": author,
                "death_year": death_year,
                "category": category,
                "betaka_text": betaka,
                "rel_path": resolved_rel,
                "part": p_str,
                "page_num": page_num,
                "seq": None,
                "total_pages": len(entries),
                "parts": parts_list,
                "annalistic_year": None,
                "body": "",
                "footnotes": "",
                "prev_page": None,
                "next_page": None,
                "missing": True,
                "remote": True,
            }
        if not found:
            for i, e in enumerate(entries):
                if _page_nums_match(e.get("page_num"), page_num):
                    target_idx = i
                    break
    elif page_num is not None:
        for i, e in enumerate(entries):
            if _page_nums_match(e.get("page_num"), page_num):
                target_idx = i
                break
    elif part is not None:
        p_str = str(part).strip()
        for i, e in enumerate(entries):
            if str(e.get("part") or "").strip() == p_str:
                target_idx = i
                break

    entry = entries[target_idx]
    fetched = rb["fetch"]([entry])
    page_data = (fetched[0] if fetched else {}) or {}
    clean_body = re.sub(r"<[^>]+>", "", str(page_data.get("body") or "")).strip()

    q_words = _norm_ar_words(highlight or "")
    if q_words and page_num is not None and not _page_matches_highlight(clean_body, q_words):
        alt_indices = [i for i, e in enumerate(entries) if i != target_idx and _page_nums_match(e.get("page_num"), page_num)][:16]
        if alt_indices:
            alt_pages = rb["fetch"]([entries[i] for i in alt_indices])
            for i, ap in zip(alt_indices, alt_pages):
                cb = re.sub(r"<[^>]+>", "", str((ap or {}).get("body") or "")).strip()
                if _page_matches_highlight(cb, q_words):
                    target_idx = i
                    entry = entries[i]
                    page_data = ap or {}
                    clean_body = cb
                    break

    footnotes = re.sub(r"<[^>]+>", "", str(page_data.get("footnotes") or "")).strip()
    prev_p = None
    if target_idx > 0:
        prv = entries[target_idx - 1]
        prev_p = {"seq": target_idx, "part": prv.get("part"), "page_num": prv.get("page_num")}
    next_p = None
    if target_idx < len(entries) - 1:
        nxt = entries[target_idx + 1]
        next_p = {"seq": target_idx + 2, "part": nxt.get("part"), "page_num": nxt.get("page_num")}

    return 200, {
        "book_id": bid,
        "book_title": title,
        "author": author,
        "death_year": death_year,
        "category": category,
        "betaka_text": betaka,
        "rel_path": resolved_rel,
        "part": entry.get("part"),
        "page_num": entry.get("page_num"),
        "seq": target_idx + 1,
        "total_pages": len(entries),
        "parts": parts_list,
        "annalistic_year": None,
        "body": clean_body,
        "footnotes": footnotes,
        "prev_page": prev_p,
        "next_page": next_p,
        "missing": False,
        "remote": True,
    }


def build_surrounding_pages_json(
    slm: Any,
    *,
    book_id: Optional[int] = None,
    book_title: Optional[str] = None,
    rel_path: Optional[str] = None,
    part: Optional[str] = None,
    page_num: Optional[int] = 1,
    before: int = 3,
    after: int = 3,
) -> Tuple[int, Dict[str, Any]]:
    """استجابة JSON مطابقة 100% لـ /api/book/surrounding-pages لقارئ المغني الداخلي."""
    bid = _resolve_reader_book_id(slm, book_id=book_id, book_title=book_title, rel_path=rel_path)
    if not bid:
        return 404, {"detail": "تعذر تحديد الكتاب المطلوب."}
    rb = slm._readable_book(bid)
    if not rb:
        return 404, {"detail": f"تعذر العثور على الكتاب #{bid}."}
    entries = rb.get("entries") or []
    if not entries:
        return 404, {"detail": "الكتاب لا يحتوي صفحات صالحة للقراءة."}

    before_i = max(0, min(int(before or 3), 30))
    after_i = max(0, min(int(after or 3), 30))
    p_int = int(page_num or 1)
    p_str = str(part or "").strip()
    if p_str in ("None", "null"):
        p_str = ""

    target_idx = None
    for i, e in enumerate(entries):
        if _page_nums_match(e.get("page_num"), p_int):
            if not p_str or str(e.get("part") or "").strip() == p_str:
                target_idx = i
                break
    if target_idx is None:
        for i, e in enumerate(entries):
            if _page_nums_match(e.get("page_num"), p_int):
                target_idx = i
                break
    if target_idx is None:
        target_idx = 0

    start_i = max(0, target_idx - before_i)
    end_i = min(len(entries) - 1, target_idx + after_i)
    slice_entries = entries[start_i:end_i + 1]
    fetched = rb["fetch"](slice_entries)

    pages: List[Dict[str, Any]] = []
    for offset, (e, d) in enumerate(zip(slice_entries, fetched)):
        cur_i = start_i + offset
        raw_b = str((d or {}).get("body") or "")
        clean_b = re.sub(r"<[^>]+>", "", raw_b).strip()
        fn = re.sub(r"<[^>]+>", "", str((d or {}).get("footnotes") or "")).strip()
        title_matches = re.findall(r"<span[^>]*data-type=['\"]title['\"][^>]*>([^<]+)</span>", raw_b)
        clean_titles = [re.sub(r"[\u064B-\u065F\u0670]", "", t).strip() for t in title_matches if t.strip()]
        pages.append({
            "seq": cur_i + 1,
            "part": e.get("part"),
            "page_num": e.get("page_num"),
            "is_target": (cur_i == target_idx),
            "titles": clean_titles,
            "body": clean_b,
            "footnotes": fn,
        })

    card = slm.resolve_book(bid) or {}
    meta = rb.get("meta") or {}
    return 200, {
        "book_id": bid,
        "book_title": str(meta.get("title_ar") or card.get("title") or book_title or "").strip(),
        "author": str(meta.get("main_author_name_ar") or card.get("author") or "أحد أئمة التراث").strip(),
        "death_year": meta.get("main_author_death_hijri") if meta.get("main_author_death_hijri") is not None else card.get("death_year"),
        "category": str(meta.get("category_name_ar") or card.get("category") or "عام").strip(),
        "target_part": p_str or entries[target_idx].get("part"),
        "target_page": p_int,
        "annalistic_year": None,
        "pages_count": len(pages),
        "pages": pages,
        "remote": True,
    }


def render_landing_html(books_count: int) -> str:
    mcp_url = f"{PUBLIC_BASE_URL}/mcp"
    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>المغني — المكتبة الشاملة السحابية (MCP)</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&display=swap" rel="stylesheet">
<style>{_READER_CSS}
.hero {{ text-align: center; padding: 14px 0 8px; }}
.hero h1 {{ margin: 0 0 8px; font-size: 32px; color: var(--accent); }}
.hero p {{ margin: 0 auto 18px; max-width: 620px; color: var(--muted); font-family: system-ui, sans-serif; font-size: 15px; line-height: 1.8; }}
.mcp-box {{
  background: var(--bg); border: 1px solid var(--border); border-radius: 12px;
  padding: 14px 16px; max-width: 580px; margin: 0 auto 22px;
  display: flex; align-items: center; gap: 10px; justify-content: space-between; flex-wrap: wrap;
  font-family: system-ui, sans-serif;
}}
.mcp-url {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; direction: ltr; font-size: 14px; color: var(--ink); }}
.search-wrap {{ max-width: 620px; margin: 0 auto; font-family: system-ui, sans-serif; }}
.search-row {{ display: flex; gap: 8px; }}
.search-row input {{
  flex: 1; padding: 11px 14px; border-radius: 10px; border: 1px solid var(--border);
  background: var(--bg); color: var(--ink); font-size: 15px;
}}
.results {{ list-style: none; padding: 0; margin: 14px 0 0; text-align: right; }}
.results li {{ padding: 10px 12px; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; gap: 10px; }}
.results li small {{ color: var(--muted); display: block; font-size: 12.5px; }}
</style>
</head>
<body>
<header class="topbar">
  <span class="brand">📚 المغني · المكتبة الشاملة السحابية</span>
  <span class="spacer"></span>
  <span class="pill">{books_count:,} كتاب مفهرس</span>
</header>
<main class="layout">
  <section class="card hero">
    <h1>خادم المغني للمكتبة الشاملة (MCP)</h1>
    <p>
      وصول مفتوح للقراءة والتوثيق التراثي عبر <strong>{books_count:,}</strong> كتاب مفهرس (قراءة فقط · صفر تسجيل للاستعلامات · بلا مفتاح).
      أضف الرابط التالي في <strong>Claude Desktop</strong> مع اختيار <code>Sign-in method: None</code>:
    </p>
    <div class="mcp-box">
      <code class="mcp-url" id="mcpUrl">{_e(mcp_url)}</code>
      <button type="button" class="btn btn-primary" onclick="copyMcp(this)">📋 نسخ رابط MCP</button>
    </div>

    <div class="search-wrap">
      <form class="search-row" onsubmit="return searchBooks(event)">
        <input id="qInput" type="search" placeholder="ابحث باسم كتاب أو مؤلف لفتحه مباشرة (مثل: البحر المحيط، صحيح البخاري، المغني)…">
        <button type="submit" class="btn btn-primary">فتح / بحث</button>
      </form>
      <ul class="results" id="resList"></ul>
    </div>
  </section>
</main>
<script>
function copyMcp(btn) {{
  navigator.clipboard.writeText(document.getElementById('mcpUrl').textContent.trim()).then(() => {{
    const old = btn.textContent; btn.textContent = '✅ تم النسخ'; setTimeout(() => btn.textContent = old, 1600);
  }});
}}
async function searchBooks(ev) {{
  ev.preventDefault();
  const q = document.getElementById('qInput').value.trim();
  const ul = document.getElementById('resList');
  if (!q) return false;
  if (/^\\d+$/.test(q)) {{ window.location.href = '/book/' + q; return false; }}
  ul.innerHTML = '<li>جارٍ البحث…</li>';
  try {{
    const r = await fetch('/api/reader/search?q=' + encodeURIComponent(q));
    const d = await r.json();
    const items = d.books || [];
    ul.textContent = '';
    if (!items.length) {{
      const li = document.createElement('li'); li.textContent = 'لا توجد كتب مطابقة.'; ul.appendChild(li); return false;
    }}
    items.forEach(b => {{
      const li = document.createElement('li');
      const div = document.createElement('div');
      const a = document.createElement('a');
      a.href = '/book/' + encodeURIComponent(String(b.book_id || ''));
      const st = document.createElement('strong'); st.textContent = b.title || '';
      a.appendChild(st);
      const sm = document.createElement('small');
      sm.textContent = (b.author || '') + (b.category ? ' · ' + b.category : '') + ' · #' + (b.book_id || '');
      div.appendChild(a); div.appendChild(sm);
      const btn = document.createElement('a');
      btn.className = 'btn'; btn.href = a.href; btn.textContent = 'قراءة ←';
      li.appendChild(div); li.appendChild(btn);
      ul.appendChild(li);
    }});
  }} catch (e) {{
    ul.innerHTML = '<li>تعذر البحث مؤقتًا.</li>';
  }}
  return false;
}}
</script>
</body>
</html>"""
