# -*- coding: utf-8 -*-
"""
mcp_so_directory.py — محرك البحث والتصنيف والتفاصيل لدليل خوادم MCP الخارجية (https://mcp.so/)
داخل تطبيق «المغني»:
- بحث حي في mcp.so مع دعم الاستعلام بالعربية وترجمته تلقائيًا إلى كلمات مفتاحية إنجليزية دقيقة.
- تصنيف تلقائي للخوادم حسب نوع المخرج/الاستخدام (باوربوينت وعروض، فيديو وصوت، صور ومخططات، مستندات وPDF، بحث أكاديمي، إنتاجية).
- تمييز التسعير ونوع الوصول (🟢 مجاني بالكامل · 🟡 مجاني بحدود/مفتاح API · 🔴 مدفوع) + سحابي مباشر مقابل محلي.
- استخلاص تفاصيل الخادم من صفحة mcp.so/servers/{slug} بما فيها رابط MCP السحابي والأدوات (tools) وروابط الموقع الرسمي وGitHub.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple


MCP_SO_BASE_URL = "https://mcp.so"

MCP_SO_CATEGORIES: List[Dict[str, str]] = [
    {"id": "all", "label": "الكل", "icon": "🌐", "en_query": ""},
    {"id": "powerpoint", "label": "باوربوينت وعروض", "icon": "📊", "en_query": "powerpoint"},
    {"id": "video", "label": "فيديو وصوت", "icon": "🎬", "en_query": "video"},
    {"id": "design", "label": "صور ومخططات", "icon": "🖼️", "en_query": "diagram"},
    {"id": "docs", "label": "مستندات وPDF وWord", "icon": "📄", "en_query": "pdf"},
    {"id": "research", "label": "بحث أكاديمي وويب", "icon": "📚", "en_query": "research"},
    {"id": "productivity", "label": "أدوات وإنتاجية", "icon": "⚙️", "en_query": "notion"},
]

_AR_TO_EN_HINTS: List[Tuple[str, str]] = [
    ("باور بوينت", "powerpoint"),
    ("باوربوينت", "powerpoint"),
    ("بوربوينت", "powerpoint"),
    ("عرض تقديمي", "presentation"),
    ("عروض تقديمية", "presentation"),
    ("عروض", "slides"),
    ("شرائح", "slides"),
    ("فيديو", "video"),
    ("فديو", "video"),
    ("موشن جرافيك", "video"),
    ("صوت", "audio"),
    ("بودكاست", "podcast"),
    ("يوتيوب", "youtube"),
    ("صور", "image"),
    ("تصميم", "figma"),
    ("مخطط", "diagram"),
    ("خريطة ذهنية", "mindmap"),
    ("خرائط ذهنية", "mindmap"),
    ("إنفوجرافيك", "chart"),
    ("انفوجرافيك", "chart"),
    ("رسم بياني", "chart"),
    ("بي دي اف", "pdf"),
    ("مستند", "document"),
    ("وورد", "word"),
    ("نوشن", "notion"),
    ("أكاديمي", "academic"),
    ("اكاديمي", "academic"),
    ("مراجع", "zotero"),
    ("أبحاث", "research"),
    ("بحث", "search"),
    ("ترجمة", "translate"),
    ("خرائط", "maps"),
    ("قواعد بيانات", "postgres"),
    ("إكسل", "excel"),
    ("اكسل", "excel"),
    ("جداول", "spreadsheet"),
    ("تلخيص", "summarize"),
]


def fallback_arabic_to_mcp_query(query: str, category: str = "all") -> str:
    """تحويل احتياطي سريع من العربية إلى كلمات بحث إنجليزية مناسبة لـ mcp.so (عند عدم توفر ترجمة LLM)."""
    q = (query or "").strip()
    if not q:
        cat_item = next((c for c in MCP_SO_CATEGORIES if c["id"] == category), None)
        return (cat_item["en_query"] if cat_item else "") or ""
    if not re.search(r"[\u0600-\u06FF]", q):
        return q
    matched_terms: List[str] = []
    for ar, en in _AR_TO_EN_HINTS:
        if ar in q:
            matched_terms.append(en)
    # حفظ الكلمات الإنجليزية الموجودة داخل الاستعلام العربي (مثل PDF, PowerPoint, Notion)
    latin_tokens = re.findall(r"[A-Za-z0-9_.\-]{2,}", q)
    # نختار أول كلمة مفتاحية مخصصة (لأن بحث mcp.so يطابق جميع الكلمات معًا AND؛ ونفضّل التخصص على كلمة search العامة)
    ordered = list(dict.fromkeys(matched_terms + latin_tokens))
    specific = [t for t in ordered if t != "search"]
    if specific:
        return specific[0][:60]
    if ordered:
        return ordered[0][:60]
    cat_item = next((c for c in MCP_SO_CATEGORIES if c["id"] == category), None)
    if cat_item and cat_item["en_query"]:
        return cat_item["en_query"]
    return "mcp tools"


def classify_mcp_so_category(name: str = "", tagline: str = "", category_name: str = "") -> Dict[str, str]:
    """تصنيف خادم MCP حسب نوع المخرج والاستخدام بالعربية."""
    blob = f"{name} {tagline} {category_name}".lower()
    if any(k in blob for k in ("powerpoint", "pptx", "slide", "deck", "presentation", "keynote", "gamma", "pitch")):
        return {"id": "powerpoint", "label": "باوربوينت وعروض", "icon": "📊"}
    if any(k in blob for k in ("video", "mp4", "youtube", "tiktok", "audio", "tts", "speech", "podcast", "ffmpeg", "clip", "motion-graphics", "remotion", "elevenlabs")):
        return {"id": "video", "label": "فيديو وصوت", "icon": "🎬"}
    if any(k in blob for k in ("diagram", "mermaid", "chart", "mindmap", "mind map", "sketch", "figma", "canva", "svg", "image", "infographic", "excalidraw", "visual", "graph")):
        return {"id": "design", "label": "صور ومخططات", "icon": "🖼️"}
    if any(k in blob for k in ("pdf", "docx", "word", "document", "markdown", "ebook", "epub", "notion", "google docs", "latex", "spreadsheet", "excel", "csv")):
        return {"id": "docs", "label": "مستندات وPDF وWord", "icon": "📄"}
    if any(k in blob for k in ("research", "academic", "scholar", "arxiv", "pubmed", "zotero", "citation", "paper", "search", "crawl", "scrape", "tavily", "exa", "perplexity")):
        return {"id": "research", "label": "بحث أكاديمي وويب", "icon": "📚"}
    return {"id": "productivity", "label": "أدوات وإنتاجية", "icon": "⚙️"}


def classify_mcp_so_pricing(item: Dict[str, Any]) -> Dict[str, str]:
    """تقدير واضح لحالة التسعير والوصول (مجاني بالكامل / مجاني بحدود أو مفتاح API / مدفوع)."""
    auth = str(item.get("authType") or item.get("auth_type") or "").strip().lower()
    lic = str(item.get("license") or "").strip().upper()
    blob = " ".join([
        str(item.get("tagline") or ""),
        str(item.get("description") or ""),
        str(item.get("content") or "")[:4000],
    ]).lower()

    has_oss_license = any(k in lic for k in ("MIT", "APACHE", "GPL", "BSD", "ISC", "MPL", "AGPL"))
    mentions_paid_only = bool(re.search(
        r"\b(paid\s+only|subscription\s+required|paid\s+plan\s+required|commercial\s+license\s+only|enterprise\s+only|requires\s+a\s+paid)\b",
        blob,
    ))
    mentions_freemium = bool(re.search(
        r"\b(free\s+tier|free\s+trial|freemium|api[\s_-]*key|sign\s+in|account\s+required|credits|pricing|pro\s+plan|plan\s+and\s+trial|oauth)\b",
        blob,
    ))
    mentions_open_free = bool(re.search(r"\b(open[\s-]*source|100%\s*free|completely\s+free|free\s+and\s+open)\b", blob))

    if mentions_paid_only and not mentions_freemium and not has_oss_license:
        return {
            "tier": "paid",
            "label": "🔴 مدفوع / اشتراك",
            "note": "يتطلب اشتراكًا مدفوعًا لدى مزوّد الخدمة — راجع صفحة الموقع للتفاصيل.",
        }
    if auth in ("oauth", "api-key", "api_key", "token", "bearer") or (mentions_freemium and not (has_oss_license and auth in ("", "none"))):
        auth_hint = "تسجيل دخول OAuth" if auth == "oauth" else ("مفتاح API" if "api" in auth or "key" in auth or "token" in auth else "حساب أو خطة استخدام")
        return {
            "tier": "freemium",
            "label": "🟡 مجاني بحدود / مفتاح API",
            "note": f"يتطلب {auth_hint} (غالبًا يتوفر حد مجاني وباقات مدفوعة — تحقّق من الموقع قبل التطبيق).",
        }
    if has_oss_license or mentions_open_free or auth in ("", "none"):
        lic_txt = f"برخصة مفتوحة ({lic})" if has_oss_license else "مفتوح المصدر أو دون اشتراك إلزامي"
        return {
            "tier": "free",
            "label": "🟢 مجاني بالكامل",
            "note": f"{lic_txt} — راجع صفحة الخادم للتأكد إن كان يحتاج مفتاح خدمة خارجية.",
        }
    return {
        "tier": "freemium",
        "label": "🟡 مجاني بحدود / مفتاح API",
        "note": "تحقّق من شروط الاستخدام والتسعير في موقع الخادم.",
    }


def _http_fetch_mcp_so(url: str, timeout: int = 16) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _read_js_quoted_string(src: str, start_quote_idx: int) -> Tuple[str, int]:
    """قراءة نص JavaScript محصور بعلامتي اقتباس مزدوجتين مع معالجة المحارف المهربة."""
    n = len(src)
    if start_quote_idx >= n or src[start_quote_idx] != '"':
        return "", start_quote_idx
    i = start_quote_idx + 1
    buf: List[str] = []
    while i < n:
        ch = src[i]
        if ch == "\\" and i + 1 < n:
            nxt = src[i + 1]
            if nxt == "n":
                buf.append("\n")
            elif nxt == "r":
                buf.append("\r")
            elif nxt == "t":
                buf.append("\t")
            elif nxt == "u" and i + 5 < n:
                hx = src[i + 2:i + 6]
                try:
                    buf.append(chr(int(hx, 16)))
                    i += 6
                    continue
                except Exception:
                    buf.append("\\u")
            elif nxt == "x" and i + 3 < n:
                hx = src[i + 2:i + 4]
                try:
                    buf.append(chr(int(hx, 16)))
                    i += 4
                    continue
                except Exception:
                    buf.append("\\x")
            else:
                buf.append(nxt)
            i += 2
            continue
        if ch == '"':
            return "".join(buf), i + 1
        buf.append(ch)
        i += 1
    return "".join(buf), n


def _extract_js_object_slice(src: str, open_brace_idx: int) -> str:
    """استخراج كتلة كائن JS متوازن الأقواس مع تجاهل الأقواس داخل النصوص."""
    n = len(src)
    if open_brace_idx < 0 or open_brace_idx >= n or src[open_brace_idx] != "{":
        return ""
    depth = 0
    in_str = False
    i = open_brace_idx
    while i < n:
        ch = src[i]
        if in_str:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return src[open_brace_idx:i + 1]
        i += 1
    return ""


def _read_js_field_str(obj_text: str, key: str) -> str:
    m = re.search(rf'(?<=[{{,])\s*{re.escape(key)}\s*:\s*"', obj_text)
    if not m:
        return ""
    val, _ = _read_js_quoted_string(obj_text, m.end() - 1)
    return val


def _read_js_field_bool(obj_text: str, key: str) -> bool:
    m = re.search(rf'(?<=[{{,])\s*{re.escape(key)}\s*:\s*(!0|!1|true|false)\b', obj_text)
    if not m:
        return False
    return m.group(1) in ("!0", "true")


def _read_js_field_int(obj_text: str, key: str) -> int:
    m = re.search(rf'(?<=[{{,])\s*{re.escape(key)}\s*:\s*(\d+)\b', obj_text)
    if not m:
        return 0
    try:
        return int(m.group(1))
    except Exception:
        return 0


def parse_mcp_so_search_html(raw_html: str) -> List[Dict[str, Any]]:
    """استخراج قائمة خوادم MCP المهيكلة من صفحة SSR في mcp.so."""
    if not raw_html:
        return []
    items: List[Dict[str, Any]] = []
    seen_slugs: set = set()
    # نبحث عن كل كائن يبدأ بـ {id:"...",slug:"..."
    for m in re.finditer(r'\{id:"[^"]+",slug:"([^"]+)"', raw_html):
        slug = m.group(1).strip()
        if not slug or slug in seen_slugs:
            continue
        obj_text = _extract_js_object_slice(raw_html, m.start())
        if not obj_text or len(obj_text) < 40:
            continue
        name = _read_js_field_str(obj_text, "name") or slug
        tagline = _read_js_field_str(obj_text, "tagline") or _read_js_field_str(obj_text, "description")
        if not name:
            continue
        seen_slugs.add(slug)
        author = _read_js_field_str(obj_text, "authorName")
        icon_url = _read_js_field_str(obj_text, "iconUrl")
        cat_name = _read_js_field_str(obj_text, "categoryName")
        auth_type = _read_js_field_str(obj_text, "authType")
        is_remote = _read_js_field_bool(obj_text, "isRemote")
        verified = _read_js_field_bool(obj_text, "verified")
        stars = _read_js_field_int(obj_text, "stars")
        rec: Dict[str, Any] = {
            "slug": slug,
            "name": name[:140],
            "tagline": tagline[:320],
            "description": tagline[:320],
            "author": author[:80],
            "icon_url": icon_url,
            "category_raw": cat_name,
            "is_remote": is_remote,
            "auth_type": auth_type,
            "verified": verified,
            "stars": stars,
            "page_url": f"{MCP_SO_BASE_URL}/servers/{slug}",
        }
        rec["category"] = classify_mcp_so_category(name, tagline, cat_name)
        rec["pricing"] = classify_mcp_so_pricing(rec)
        items.append(rec)
    return items


_NON_MCP_DOMAINS = (
    "github.com", "mcp.so", "npmjs.com", "pypi.org", "docs.", "/docs/",
    "example.com", "localhost", "127.0.0.1", "0.0.0.0",
    "vscode.dev", "cursor.com", "glama.ai", "shields.io", "badge",
    "/storage/", "/assets/", "cdn.", "avatars.githubusercontent.com",
)


def _is_placeholder_url(u: str) -> bool:
    """كشف الروابط التمثيلية مثل https://<your-server>/mcp أو {domain} التي تفشل في DNS."""
    s = (u or "").strip()
    if not s:
        return True
    low = s.lower()
    if any(ch in s for ch in ("<", ">", "{", "}", "[", "]", " ", "\n", "\t", "...")):
        return True
    if any(tok in low for tok in ("your-", "your_", "my-server", "my-domain", "yourdomain", "your-coral", "x3c", "example.com", "placeholder", "replace-me", "tenant-id")):
        return True
    try:
        p = urllib.parse.urlparse(s)
        host = (p.hostname or "").lower()
        if not host or "." not in host or not re.match(r"^[a-z0-9.-]+$", host):
            return True
    except Exception:
        return True
    return False


def _is_valid_remote_mcp_url(u: str) -> bool:
    s = (u or "").strip()
    if not s.startswith(("http://", "https://")) or _is_placeholder_url(s):
        return False
    low = s.lower()
    if any(bad in low for bad in _NON_MCP_DOMAINS):
        return False
    return True


def _extract_remote_mcp_url(config_str: str, content_str: str, website_url: str, is_remote: bool) -> Tuple[str, str]:
    """استخلاص رابط خادم MCP السحابي (HTTP/SSE) الحقيقي مع التمييز الدقيق بين السحابي والمحلي والرابط التمثيلي.
    يرجع: (url, reason) حيث reason ∈ {'direct', 'placeholder', 'local_stdio', 'missing'}.
    """
    has_local_command = False
    saw_placeholder = False

    # 1) فحص JSON config أولًا (أدق مصدر)
    if config_str:
        try:
            cfg = json.loads(config_str)
            servers = cfg.get("mcpServers") if isinstance(cfg, dict) else None
            if isinstance(servers, dict):
                for _k, v in servers.items():
                    if not isinstance(v, dict):
                        continue
                    if v.get("command"):
                        has_local_command = True
                    for fld in ("url", "serverUrl", "sseUrl", "endpoint", "httpUrl"):
                        val = str(v.get(fld) or "").strip()
                        if not val:
                            continue
                        if _is_placeholder_url(val):
                            saw_placeholder = True
                            continue
                        if _is_valid_remote_mcp_url(val):
                            return val, "direct"
                    # أحيانًا يُستخدم mcp-remote مع رابط HTTP في args
                    args = v.get("args") or []
                    if isinstance(args, list):
                        for a in args:
                            sa = str(a or "").strip()
                            if sa.startswith(("http://", "https://")):
                                if _is_placeholder_url(sa):
                                    saw_placeholder = True
                                elif _is_valid_remote_mcp_url(sa) and ("mcp" in sa.lower() or "sse" in sa.lower()):
                                    return sa, "direct"
        except Exception:
            pass

    # إذا كان ملف config يحدّد أمر تشغيل محلي (npx / docker / uvx / python) دون رابط سحابي فهذا خادم محلي stdio
    if has_local_command and not is_remote:
        return "", ("placeholder" if saw_placeholder else "local_stdio")

    # 2) البحث في README/content عن روابط MCP صريحة مثل https://mcp.slideworks.io/mcp أو .../sse
    for pat in (
        r"https?://[A-Za-z0-9._\-<>\{\}]+/(?:[A-Za-z0-9._\-/<>\{\}]*?)(?:mcp|sse)(?=[/?#`\'\"\s\)\.,;:]|$)",
        r"https?://mcp\.[A-Za-z0-9._\-<>\{\}]+(?:/[A-Za-z0-9._\-/<>\{\}]*)?",
    ):
        for m in re.finditer(pat, content_str or "", flags=re.I):
            u = m.group(0).rstrip(".,);:`'\"")
            if _is_placeholder_url(u):
                saw_placeholder = True
                continue
            low = u.lower()
            if not re.search(r"(^https?://mcp\.|/(?:mcp|sse)(?:$|[/?#]))", low):
                continue
            if _is_valid_remote_mcp_url(u):
                return u, "direct"

    # 3) إذا كان websiteUrl نفسه يبدأ بـ https://mcp.
    if is_remote and website_url and re.match(r"^https?://mcp\.", website_url, flags=re.I) and _is_valid_remote_mcp_url(website_url):
        return website_url.rstrip("/"), "direct"

    if saw_placeholder:
        return "", "placeholder"
    if has_local_command:
        return "", "local_stdio"
    return "", "missing"


def parse_mcp_so_detail_html(raw_html: str, slug: str) -> Dict[str, Any]:
    """استخراج جميع تفاصيل خادم MCP من صفحة https://mcp.so/servers/{slug}."""
    m = re.search(rf'\{{id:"[^"]+",slug:"{re.escape(slug)}"', raw_html or "")
    if not m:
        raise RuntimeError(f"تعذر قراءة بيانات الخادم «{slug}» من mcp.so")
    obj_text = _extract_js_object_slice(raw_html, m.start())
    if not obj_text:
        raise RuntimeError(f"بيانات الخادم «{slug}» غير مكتملة في صفحة mcp.so")

    name = _read_js_field_str(obj_text, "name") or slug
    tagline = _read_js_field_str(obj_text, "tagline")
    description = _read_js_field_str(obj_text, "description") or tagline
    content = _read_js_field_str(obj_text, "content")
    repo_url = _read_js_field_str(obj_text, "repoUrl")
    website_url = _read_js_field_str(obj_text, "websiteUrl")
    docs_url = _read_js_field_str(obj_text, "docsUrl")
    author = _read_js_field_str(obj_text, "authorName")
    lic = _read_js_field_str(obj_text, "license")
    runtime = _read_js_field_str(obj_text, "runtime")
    auth_type = _read_js_field_str(obj_text, "authType")
    is_remote = _read_js_field_bool(obj_text, "isRemote")
    verified = _read_js_field_bool(obj_text, "verified")
    stars = _read_js_field_int(obj_text, "stars")
    config_str = _read_js_field_str(obj_text, "config")
    tools_str = _read_js_field_str(obj_text, "tools")

    tools_list: List[Dict[str, str]] = []
    if tools_str and tools_str.strip().startswith("["):
        try:
            parsed_tools = json.loads(tools_str)
            if isinstance(parsed_tools, list):
                for t in parsed_tools[:30]:
                    if isinstance(t, dict) and t.get("name"):
                        tools_list.append({
                            "name": str(t["name"])[:120],
                            "description": str(t.get("description") or "")[:360],
                        })
        except Exception:
            pass

    remote_mcp_url, remote_reason = _extract_remote_mcp_url(config_str, content, website_url, is_remote)
    if remote_mcp_url:
        is_remote = True
    elif remote_reason in ("local_stdio", "placeholder"):
        is_remote = False

    rec: Dict[str, Any] = {
        "slug": slug,
        "name": name[:140],
        "tagline": tagline[:320],
        "description": description[:1200],
        "content": content[:5000],
        "author": author[:80],
        "license": lic,
        "runtime": runtime,
        "auth_type": auth_type,
        "is_remote": is_remote,
        "verified": verified,
        "stars": stars,
        "page_url": f"{MCP_SO_BASE_URL}/servers/{slug}",
        "website_url": website_url,
        "repo_url": repo_url,
        "docs_url": docs_url,
        "remote_mcp_url": remote_mcp_url,
        "remote_url_reason": remote_reason,
        "config_json": config_str if config_str and config_str.strip() not in ("{}", "[]") else "",
        "tools": tools_list,
    }
    rec["category"] = classify_mcp_so_category(name, f"{tagline} {description[:300]}", "")
    rec["pricing"] = classify_mcp_so_pricing(rec)
    return rec


def search_mcp_so(
    en_query: str = "",
    category: str = "all",
    pricing_filter: str = "all",
    remote_only: bool = False,
    limit: int = 24,
    timeout: int = 16,
) -> Dict[str, Any]:
    """بحث حي في دليل mcp.so مع تصفية حسب التصنيف والتسعير ونوع الاتصال."""
    q = (en_query or "").strip()
    if not q and category and category != "all":
        cat_item = next((c for c in MCP_SO_CATEGORIES if c["id"] == category), None)
        q = cat_item["en_query"] if cat_item else ""

    if q:
        url = f"{MCP_SO_BASE_URL}/search?q={urllib.parse.quote(q)}"
    else:
        url = f"{MCP_SO_BASE_URL}/servers"

    raw_html = _http_fetch_mcp_so(url, timeout=timeout)
    all_items = parse_mcp_so_search_html(raw_html)
    # لأن بحث mcp.so يطابق جميع الكلمات معًا (AND)، إذا أعاد استعلام متعدد الكلمات 0 نتيجة نُجرّب الكلمة المفتاحية الأولى
    if not all_items and q and len(q.split()) > 1:
        primary_tok = q.split()[0]
        url = f"{MCP_SO_BASE_URL}/search?q={urllib.parse.quote(primary_tok)}"
        raw_html = _http_fetch_mcp_so(url, timeout=timeout)
        all_items = parse_mcp_so_search_html(raw_html)
        if all_items:
            q = primary_tok

    filtered: List[Dict[str, Any]] = []
    for item in all_items:
        if remote_only and not item.get("is_remote"):
            continue
        if pricing_filter in ("free", "freemium", "paid") and item.get("pricing", {}).get("tier") != pricing_filter:
            continue
        if category and category != "all" and not q:
            if item.get("category", {}).get("id") != category:
                continue
        filtered.append(item)

    # ترتيب: السحابي المفتوح بلا تسجيل أولًا، ثم السحابي، ثم المطابق للتصنيف والموثّق
    def _rank(it: Dict[str, Any]) -> Tuple[int, int, int, int, int]:
        cat_match = 1 if (category != "all" and it.get("category", {}).get("id") == category) else 0
        is_open_remote = 1 if (it.get("is_remote") and str(it.get("auth_type") or "").lower() in ("", "none")) else 0
        return (cat_match, is_open_remote, 1 if it.get("is_remote") else 0, 1 if it.get("verified") else 0, int(it.get("stars") or 0))

    filtered.sort(key=_rank, reverse=True)
    return {
        "source_url": url,
        "en_query": q,
        "total": len(filtered),
        "items": filtered[:limit],
        "categories": MCP_SO_CATEGORIES,
    }


def fetch_mcp_so_server_detail(slug: str, timeout: int = 16) -> Dict[str, Any]:
    """جلب صفحة خادم واحد من mcp.so واستخراج تفاصيله الكاملة."""
    clean_slug = re.sub(r"[^A-Za-z0-9_.\-]", "", (slug or "").strip())
    if not clean_slug:
        raise ValueError("معرّف الخادم (slug) غير صالح")
    url = f"{MCP_SO_BASE_URL}/servers/{clean_slug}"
    raw_html = _http_fetch_mcp_so(url, timeout=timeout)
    return parse_mcp_so_detail_html(raw_html, clean_slug)
