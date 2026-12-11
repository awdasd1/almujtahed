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

import concurrent.futures
import json
import re
import threading
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple


MCP_SO_BASE_URL = "https://mcp.so"
MCP_REGISTRY_BASE_URL = "https://registry.modelcontextprotocol.io"
GLAMA_BASE_URL = "https://glama.ai"
SMITHERY_REGISTRY_BASE_URL = "https://registry.smithery.ai"
SMITHERY_WEB_BASE_URL = "https://smithery.ai"

MCP_DIRECTORY_SOURCES: List[Dict[str, str]] = [
    {"id": "all", "label": "جميع الأدلة (4)", "icon": "🌍", "url": ""},
    {"id": "mcp_so", "label": "mcp.so", "icon": "🌐", "url": "https://mcp.so"},
    {"id": "mcp_registry", "label": "السجل الرسمي MCP", "icon": "🏛️", "url": "https://registry.modelcontextprotocol.io"},
    {"id": "glama", "label": "Glama.ai", "icon": "✨", "url": "https://glama.ai/mcp/servers"},
    {"id": "smithery", "label": "Smithery.ai", "icon": "🔨", "url": "https://smithery.ai/servers"},
]

MCP_SO_CATEGORIES: List[Dict[str, str]] = [
    {"id": "all", "label": "الكل", "icon": "🌐", "en_query": ""},
    {"id": "powerpoint", "label": "باوربوينت وعروض", "icon": "📊", "en_query": "powerpoint"},
    {"id": "podcast", "label": "بودكاست وصوت (TTS)", "icon": "🎙️", "en_query": "audio"},
    {"id": "video", "label": "فيديو وموشن", "icon": "🎬", "en_query": "video"},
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
    ("تحويل النص الى صوت", "tts"),
    ("تحويل النص إلى صوت", "tts"),
    ("نطق", "tts"),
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
    if any(k in blob for k in ("podcast", "tts", "text-to-speech", "speech", "voice", "elevenlabs", "audio", "whisper", "transcrib")):
        return {"id": "podcast", "label": "بودكاست وصوت (TTS)", "icon": "🎙️"}
    if any(k in blob for k in ("video", "mp4", "youtube", "tiktok", "ffmpeg", "clip", "motion-graphics", "remotion")):
        return {"id": "video", "label": "فيديو وموشن", "icon": "🎬"}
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


def _http_fetch_json(url: str, timeout: int = 14) -> Any:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) Almoghni/1.16",
            "Accept": "application/json, text/plain, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def _infer_auth_from_text(text: str, explicit_auth: str = "") -> str:
    ea = (explicit_auth or "").strip().lower()
    if ea in ("oauth", "oauth2", "oauth2.0", "bearer", "api-key", "apikey", "api_key", "token"):
        return "oauth" if "oauth" in ea else "api-key"
    if ea == "none":
        return "none"
    low = (text or "").lower()
    if any(k in low for k in ("oauth", "sign in", "log in", "login required", "authenticate with")):
        return "oauth"
    if any(k in low for k in ("api key", "api_key", "bearer token", "subscription token", "access token")):
        return "api-key"
    return ea


def _normalize_dedup_key(item: Dict[str, Any]) -> str:
    rm = str(item.get("remote_mcp_url") or "").strip().lower().rstrip("/")
    if rm:
        return "url:" + rm
    repo = str(item.get("repo_url") or "").strip().lower().rstrip("/")
    if repo and "github.com/" in repo:
        m = re.search(r"github\.com/([^/]+/[^/]+)", repo)
        if m:
            return "gh:" + m.group(1).removesuffix(".git")
    nm = re.sub(r"[^a-z0-9\u0600-\u06ff]+", "", str(item.get("name") or item.get("slug") or "").lower())
    return f"name:{nm}" if nm else f"{item.get('source', '')}:{item.get('slug', '')}"


# ---------------------------------------------------------------------------
# 1) محرك mcp.so
# ---------------------------------------------------------------------------
def _search_single_mcp_so(q: str, timeout: int = 14) -> Tuple[List[Dict[str, Any]], str]:
    url = f"{MCP_SO_BASE_URL}/search?q={urllib.parse.quote(q)}" if q else f"{MCP_SO_BASE_URL}/servers"
    raw_html = _http_fetch_mcp_so(url, timeout=timeout)
    items = parse_mcp_so_search_html(raw_html)
    if not items and q and len(q.split()) > 1:
        primary_tok = q.split()[0]
        url = f"{MCP_SO_BASE_URL}/search?q={urllib.parse.quote(primary_tok)}"
        raw_html = _http_fetch_mcp_so(url, timeout=timeout)
        items = parse_mcp_so_search_html(raw_html)
    for it in items:
        it["source"] = "mcp_so"
        it["source_label"] = "🌐 mcp.so"
    return items, url


# ---------------------------------------------------------------------------
# 2) السجل الرسمي لبروتوكول MCP: https://registry.modelcontextprotocol.io/
# ---------------------------------------------------------------------------
def parse_official_registry_payload(payload: Any) -> List[Dict[str, Any]]:
    servers = (payload or {}).get("servers") if isinstance(payload, dict) else []
    if not isinstance(servers, list):
        return []
    out: List[Dict[str, Any]] = []
    seen: set = set()
    for entry in servers:
        if not isinstance(entry, dict):
            continue
        srv = entry.get("server") if isinstance(entry.get("server"), dict) else entry
        if not isinstance(srv, dict):
            continue
        meta_off = ((entry.get("_meta") or {}).get("io.modelcontextprotocol.registry/official") or {})
        if isinstance(meta_off, dict) and meta_off.get("status") == "deleted":
            continue
        reg_name = str(srv.get("name") or "").strip()
        if not reg_name or reg_name in seen:
            continue
        seen.add(reg_name)
        title = str(srv.get("title") or "").strip() or reg_name.split("/")[-1].replace("-", " ").replace("_", " ").title()
        desc = str(srv.get("description") or "").strip()
        website_url = str(srv.get("websiteUrl") or "").strip()
        repo_obj = srv.get("repository") if isinstance(srv.get("repository"), dict) else {}
        repo_url = str(repo_obj.get("url") or "").strip()
        remotes = srv.get("remotes") if isinstance(srv.get("remotes"), list) else []
        packages = srv.get("packages") if isinstance(srv.get("packages"), list) else []

        remote_url = ""
        remote_reason = "missing"
        explicit_auth = ""
        for rem in remotes:
            if not isinstance(rem, dict):
                continue
            cand = str(rem.get("url") or "").strip()
            headers = rem.get("headers") if isinstance(rem.get("headers"), list) else []
            if headers:
                for h in headers:
                    if isinstance(h, dict) and (h.get("isSecret") or "auth" in str(h.get("name") or "").lower() or "key" in str(h.get("name") or "").lower()):
                        explicit_auth = "api-key"
            if cand:
                if _is_valid_remote_mcp_url(cand):
                    remote_url = cand
                    remote_reason = "direct"
                    break
                elif _is_placeholder_url(cand):
                    remote_reason = "placeholder"

        if not remote_url and packages and remote_reason == "missing":
            remote_reason = "local_stdio"

        is_remote = bool(remote_url)
        auth_type = _infer_auth_from_text(desc, explicit_auth) if is_remote else explicit_auth
        author = reg_name.split("/")[0] if "/" in reg_name else ""
        rec: Dict[str, Any] = {
            "id": f"reg:{reg_name}",
            "slug": reg_name,
            "source": "mcp_registry",
            "source_label": "🏛️ السجل الرسمي MCP",
            "name": title[:140],
            "tagline": desc[:260],
            "description": desc[:1000],
            "author": author[:80],
            "license": "",
            "runtime": "remote" if is_remote else ("stdio" if packages else ""),
            "auth_type": auth_type,
            "is_remote": is_remote,
            "verified": True,
            "stars": 0,
            "uses": 0,
            "healthy": True if is_remote else None,
            "page_url": website_url or repo_url or f"{MCP_REGISTRY_BASE_URL}/v0.1/servers/{urllib.parse.quote(reg_name, safe='')}/versions/latest",
            "website_url": website_url,
            "repo_url": repo_url,
            "remote_mcp_url": remote_url,
            "remote_url_reason": remote_reason,
            "config_json": json.dumps({"remotes": remotes, "packages": packages}, ensure_ascii=False, indent=2) if (remotes or packages) else "",
            "tools": [],
        }
        rec["category"] = classify_mcp_so_category(title, desc, reg_name)
        rec["pricing"] = classify_mcp_so_pricing(rec)
        out.append(rec)
    return out


def search_official_mcp_registry(en_query: str = "", limit: int = 20, timeout: int = 12) -> List[Dict[str, Any]]:
    q = (en_query or "").strip()
    params = {"limit": str(min(max(limit * 2, 24), 50))}
    if q:
        params["search"] = q
    url = f"{MCP_REGISTRY_BASE_URL}/v0.1/servers?{urllib.parse.urlencode(params)}"
    data = _http_fetch_json(url, timeout=timeout)
    items = parse_official_registry_payload(data)
    if not items and q and len(q.split()) > 1:
        params["search"] = q.split()[0]
        url = f"{MCP_REGISTRY_BASE_URL}/v0.1/servers?{urllib.parse.urlencode(params)}"
        data = _http_fetch_json(url, timeout=timeout)
        items = parse_official_registry_payload(data)
    return items[:limit]


def fetch_official_mcp_registry_detail(slug: str, timeout: int = 14) -> Dict[str, Any]:
    clean = (slug or "").strip()
    if not clean:
        raise ValueError("معرّف الخادم في السجل الرسمي مطلوب")
    url = f"{MCP_REGISTRY_BASE_URL}/v0.1/servers/{urllib.parse.quote(clean, safe='')}/versions/latest"
    try:
        data = _http_fetch_json(url, timeout=timeout)
        parsed = parse_official_registry_payload({"servers": [data]})
        if parsed:
            return parsed[0]
    except Exception:
        pass
    # Fallback via search
    sdata = _http_fetch_json(f"{MCP_REGISTRY_BASE_URL}/v0.1/servers?search={urllib.parse.quote(clean)}&limit=10", timeout=timeout)
    parsed = parse_official_registry_payload(sdata)
    for it in parsed:
        if it.get("slug") == clean:
            return it
    if parsed:
        return parsed[0]
    raise RuntimeError("لم يُعثر على الخادم في السجل الرسمي MCP")


# ---------------------------------------------------------------------------
# 3) دليل Glama.ai (https://glama.ai/mcp/servers) عبر Turbo-Stream .data
# ---------------------------------------------------------------------------
def _decode_glama_turbo_val(arr: List[Any], idx: Any, depth: int = 0) -> Any:
    if depth > 5:
        return None
    if isinstance(idx, int):
        if idx < 0 or idx >= len(arr):
            return None
        return _decode_glama_turbo_val(arr, arr[idx], depth + 1)
    if isinstance(idx, (str, float, bool)) or idx is None:
        return idx
    if isinstance(idx, list):
        out_l = []
        for x in idx[:40]:
            if isinstance(x, int) and 0 <= x < len(arr):
                v = arr[x]
                if isinstance(v, (str, int, float, bool)) or v is None:
                    out_l.append(v)
                else:
                    out_l.append(_decode_glama_turbo_val(arr, v, depth + 1))
            else:
                out_l.append(x)
        return out_l
    if isinstance(idx, dict):
        out_d: Dict[str, Any] = {}
        for k, v in idx.items():
            if isinstance(k, str) and k.startswith("_") and k[1:].isdigit():
                ki = int(k[1:])
                if 0 <= ki < len(arr):
                    rk = str(arr[ki])
                    if isinstance(v, int) and 0 <= v < len(arr):
                        rv = arr[v]
                        if isinstance(rv, (str, float, bool)) or rv is None:
                            out_d[rk] = rv
                        elif isinstance(rv, int) and rk in ("id", "githubStargazersCount", "appCount", "toolCount", "recentToolCallCount", "recentUsage", "discoverabilityScore"):
                            out_d[rk] = rv
                        elif isinstance(rv, (list, dict)):
                            out_d[rk] = _decode_glama_turbo_val(arr, rv, depth + 1)
                        else:
                            out_d[rk] = rv
                    elif isinstance(v, int) and v < 0:
                        out_d[rk] = None
        return out_d
    return idx


def parse_glama_search_data(arr: Any) -> List[Dict[str, Any]]:
    if not isinstance(arr, list) or not arr:
        return []
    out: List[Dict[str, Any]] = []
    seen: set = set()

    def _find_section_results(section_key: str) -> List[Dict[str, Any]]:
        res_objs: List[Dict[str, Any]] = []
        for item in arr:
            if not isinstance(item, dict):
                continue
            for k, v in item.items():
                if isinstance(k, str) and k.startswith("_") and k[1:].isdigit():
                    ki = int(k[1:])
                    if 0 <= ki < len(arr) and arr[ki] == section_key and isinstance(v, int) and 0 <= v < len(arr):
                        sec = arr[v]
                        if isinstance(sec, dict):
                            for sk, sv in sec.items():
                                if isinstance(sk, str) and sk.startswith("_") and sk[1:].isdigit():
                                    ski = int(sk[1:])
                                    if 0 <= ski < len(arr) and arr[ski] == "results" and isinstance(sv, int) and 0 <= sv < len(arr):
                                        rlist = arr[sv]
                                        if isinstance(rlist, list):
                                            for ri in rlist[:25]:
                                                dec = _decode_glama_turbo_val(arr, ri, 0)
                                                if isinstance(dec, dict):
                                                    res_objs.append(dec)
        return res_objs

    # 1) خوادم Glama السحابية البعيدة (remoteServerSearchResult) أولًا
    for raw in _find_section_results("remoteServerSearchResult"):
        ns = str(raw.get("namespace") or "").strip()
        sl = str(raw.get("slug") or "").strip()
        if not ns or not sl:
            continue
        full_slug = f"remote:{ns}/{sl}"
        if full_slug in seen:
            continue
        seen.add(full_slug)
        title = str(raw.get("title") or raw.get("name") or sl).strip()
        desc = str(raw.get("description") or "").strip()
        auth_type = _infer_auth_from_text(desc, str(raw.get("authType") or ""))
        healthy = raw.get("healthy")
        gh_full = str(raw.get("githubRepositoryFullName") or "").strip()
        repo_url = f"https://github.com/{gh_full}" if gh_full else ""
        rec: Dict[str, Any] = {
            "id": f"glama:{full_slug}",
            "slug": full_slug,
            "source": "glama",
            "source_label": "✨ Glama.ai",
            "name": title[:140],
            "tagline": desc[:260],
            "description": desc[:1000],
            "author": ns[:80],
            "license": "",
            "runtime": "remote",
            "auth_type": auth_type,
            "is_remote": True,
            "verified": bool(raw.get("isVerified")),
            "stars": int(raw.get("githubStargazersCount") or 0) if isinstance(raw.get("githubStargazersCount"), int) else 0,
            "uses": int(raw.get("recentToolCallCount") or 0) if isinstance(raw.get("recentToolCallCount"), int) else 0,
            "healthy": bool(healthy) if isinstance(healthy, bool) else None,
            "page_url": f"{GLAMA_BASE_URL}/mcp/connectors/{ns}/{sl}",
            "website_url": f"{GLAMA_BASE_URL}/mcp/connectors/{ns}/{sl}",
            "repo_url": repo_url,
            "remote_mcp_url": "",
            "remote_url_reason": "direct",
            "tools": [],
        }
        rec["category"] = classify_mcp_so_category(title, desc, " ".join(str(a) for a in (raw.get("attributes") or [])))
        rec["pricing"] = classify_mcp_so_pricing(rec)
        out.append(rec)

    # 2) خوادم Glama العامة (serverSearchResult)
    for raw in _find_section_results("serverSearchResult"):
        ns_obj = raw.get("namespace")
        ns = str(ns_obj.get("slug") if isinstance(ns_obj, dict) else (ns_obj or "")).strip()
        sl = str(raw.get("slug") or "").strip()
        if not ns or not sl:
            continue
        full_slug = f"server:{ns}/{sl}"
        if full_slug in seen:
            continue
        seen.add(full_slug)
        title = str(raw.get("displayName") or raw.get("name") or sl).strip()
        desc = str(raw.get("descriptionPlainText") or raw.get("description") or "").strip()
        attrs = [str(a) for a in (raw.get("attributes") or []) if isinstance(a, str)]
        is_local_only = "hosting:local-only" in attrs
        is_remote = not is_local_only and any("remote" in a or "hosted" in a for a in attrs)
        rec = {
            "id": f"glama:{full_slug}",
            "slug": full_slug,
            "source": "glama",
            "source_label": "✨ Glama.ai",
            "name": title[:140],
            "tagline": desc[:260],
            "description": desc[:1000],
            "author": ns[:80],
            "license": "",
            "runtime": "remote" if is_remote else "stdio",
            "auth_type": _infer_auth_from_text(desc, ""),
            "is_remote": is_remote,
            "verified": False,
            "stars": 0,
            "uses": int(raw.get("recentUsage") or 0) if isinstance(raw.get("recentUsage"), int) else 0,
            "healthy": None,
            "page_url": f"{GLAMA_BASE_URL}/mcp/servers/{ns}/{sl}",
            "website_url": f"{GLAMA_BASE_URL}/mcp/servers/{ns}/{sl}",
            "repo_url": "",
            "remote_mcp_url": "",
            "remote_url_reason": "local_stdio" if is_local_only else "missing",
            "tools": [],
        }
        rec["category"] = classify_mcp_so_category(title, desc, " ".join(attrs))
        rec["pricing"] = classify_mcp_so_pricing(rec)
        out.append(rec)
    return out


def search_glama_mcp(en_query: str = "", limit: int = 20, timeout: int = 12) -> List[Dict[str, Any]]:
    q = (en_query or "").strip()
    url = f"{GLAMA_BASE_URL}/mcp/servers.data?query={urllib.parse.quote(q)}" if q else f"{GLAMA_BASE_URL}/mcp/servers.data"
    arr = _http_fetch_json(url, timeout=timeout)
    return parse_glama_search_data(arr)[:limit]


def fetch_glama_mcp_detail(slug: str, timeout: int = 14) -> Dict[str, Any]:
    raw_slug = (slug or "").strip()
    is_remote_kind = raw_slug.startswith("remote:")
    path_part = raw_slug.split(":", 1)[1] if ":" in raw_slug else raw_slug
    if not path_part or "/" not in path_part:
        raise ValueError("معرّف خادم Glama غير صالح")
    if is_remote_kind:
        data_url = f"{GLAMA_BASE_URL}/mcp/remote-servers/{path_part}.data"
        page_url = f"{GLAMA_BASE_URL}/mcp/connectors/{path_part}"
    else:
        data_url = f"{GLAMA_BASE_URL}/mcp/servers/{path_part}.data"
        page_url = f"{GLAMA_BASE_URL}/mcp/servers/{path_part}"

    arr = _http_fetch_json(data_url, timeout=timeout)
    remote_mcp_url = ""
    remote_reason = "missing"
    title = path_part.split("/")[-1]
    desc = ""
    auth_type = ""
    repo_url = ""
    website_url = page_url

    if isinstance(arr, list):
        # البحث عن الحقول الأساسية في كائنات Turbo-Stream
        for item in arr:
            if not isinstance(item, dict):
                continue
            dec = _decode_glama_turbo_val(arr, item, 0)
            if not isinstance(dec, dict):
                continue
            cand_u = dec.get("url")
            if isinstance(cand_u, str) and not remote_mcp_url and _is_valid_remote_mcp_url(cand_u):
                # تفضيل الروابط التي لا تنتهي بـ .well-known
                if ".well-known" not in cand_u:
                    remote_mcp_url = cand_u.strip()
                    remote_reason = "direct"
            if isinstance(dec.get("title"), str) and dec.get("description") and not desc:
                title = str(dec.get("title") or title).strip()
                desc = str(dec.get("description") or "").strip()
            if isinstance(dec.get("authType"), str) and not auth_type:
                auth_type = _infer_auth_from_text(desc, dec["authType"])
            if isinstance(dec.get("githubRepositoryFullName"), str) and dec["githubRepositoryFullName"] and not repo_url:
                repo_url = f"https://github.com/{dec['githubRepositoryFullName']}"

        # خط رجعة: البحث في السلاسل عن رابط MCP مباشر ليس من نطاق glama.ai أو .well-known
        if not remote_mcp_url:
            for s in arr:
                if isinstance(s, str) and s.startswith("https://") and ".well-known" not in s and _is_valid_remote_mcp_url(s):
                    if "/mcp" in s.lower() or "/sse" in s.lower():
                        remote_mcp_url = s.strip()
                        remote_reason = "direct"
                        break

    if not remote_mcp_url and not is_remote_kind:
        remote_reason = "local_stdio"

    rec: Dict[str, Any] = {
        "slug": raw_slug,
        "source": "glama",
        "source_label": "✨ Glama.ai",
        "name": title[:140],
        "tagline": desc[:300],
        "description": desc[:1200],
        "author": path_part.split("/")[0],
        "license": "",
        "runtime": "remote" if remote_mcp_url else "stdio",
        "auth_type": auth_type,
        "is_remote": bool(remote_mcp_url),
        "verified": True if remote_mcp_url else False,
        "stars": 0,
        "page_url": page_url,
        "website_url": website_url,
        "repo_url": repo_url,
        "docs_url": "",
        "remote_mcp_url": remote_mcp_url,
        "remote_url_reason": remote_reason,
        "config_json": "",
        "tools": [],
    }
    rec["category"] = classify_mcp_so_category(title, desc, "")
    rec["pricing"] = classify_mcp_so_pricing(rec)
    return rec


# ---------------------------------------------------------------------------
# 4) دليل Smithery.ai (https://registry.smithery.ai/servers)
# ---------------------------------------------------------------------------
_SMITHERY_CACHE_LOCK = threading.Lock()
_SMITHERY_CATALOG_CACHE: Dict[str, Any] = {"ts": 0.0, "servers": []}
_SMITHERY_CACHE_TTL = 900.0  # 15 دقيقة


def _load_smithery_catalog(timeout: int = 12) -> List[Dict[str, Any]]:
    now = time.monotonic()
    with _SMITHERY_CACHE_LOCK:
        if _SMITHERY_CATALOG_CACHE["servers"] and (now - _SMITHERY_CATALOG_CACHE["ts"]) < _SMITHERY_CACHE_TTL:
            return list(_SMITHERY_CATALOG_CACHE["servers"])

    def _fetch_page(pg: int) -> List[Dict[str, Any]]:
        try:
            d = _http_fetch_json(f"{SMITHERY_REGISTRY_BASE_URL}/servers?page={pg}&pageSize=100", timeout=timeout)
            return list(d.get("servers") or []) if isinstance(d, dict) else []
        except Exception:
            return []

    all_rows: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        for chunk in ex.map(_fetch_page, (1, 2, 3)):
            all_rows.extend(chunk)
    if all_rows:
        with _SMITHERY_CACHE_LOCK:
            _SMITHERY_CATALOG_CACHE["ts"] = time.monotonic()
            _SMITHERY_CATALOG_CACHE["servers"] = all_rows
    return all_rows


def _normalize_smithery_item(raw: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    qn = str(raw.get("qualifiedName") or "").strip()
    if not qn or raw.get("inactive") or raw.get("unlisted"):
        return None
    title = str(raw.get("displayName") or qn).strip()
    desc = str(raw.get("description") or "").strip()
    is_remote = bool(raw.get("remote") or raw.get("isDeployed") or raw.get("deploymentUrl"))
    dep_url = str(raw.get("deploymentUrl") or "").strip()
    remote_url = dep_url if (dep_url and _is_valid_remote_mcp_url(dep_url)) else ""
    homepage = str(raw.get("homepage") or "").strip()
    auth_type = _infer_auth_from_text(desc, "")
    rec: Dict[str, Any] = {
        "id": f"smithery:{qn}",
        "slug": qn,
        "source": "smithery",
        "source_label": "🔨 Smithery.ai",
        "name": title[:140],
        "tagline": desc[:260],
        "description": desc[:1000],
        "author": str(raw.get("namespace") or "").strip()[:80],
        "license": "",
        "runtime": "remote" if is_remote else "stdio",
        "auth_type": auth_type,
        "is_remote": is_remote,
        "verified": bool(raw.get("verified")),
        "stars": 0,
        "uses": int(raw.get("useCount") or 0) if isinstance(raw.get("useCount"), int) else 0,
        "healthy": True if raw.get("isDeployed") else None,
        "page_url": f"{SMITHERY_WEB_BASE_URL}/server/{qn}",
        "website_url": homepage or f"{SMITHERY_WEB_BASE_URL}/server/{qn}",
        "repo_url": homepage if "github.com" in homepage else "",
        "remote_mcp_url": remote_url,
        "remote_url_reason": "direct" if remote_url else ("missing" if is_remote else "local_stdio"),
        "tools": [],
    }
    rec["category"] = classify_mcp_so_category(title, desc, qn)
    rec["pricing"] = classify_mcp_so_pricing(rec)
    return rec


def search_smithery_mcp(en_query: str = "", limit: int = 20, timeout: int = 12) -> List[Dict[str, Any]]:
    q = (en_query or "").strip().lower()
    raw_list: List[Dict[str, Any]] = []
    # محاولة البحث الحي أولًا إن كان يعمل على Smithery، وإلا نبحث في الفهرس المخزّن مؤقتًا لأبرز 300 خادم منشور
    if q:
        try:
            live = _http_fetch_json(f"{SMITHERY_REGISTRY_BASE_URL}/servers?q={urllib.parse.quote(q)}&pageSize=30", timeout=min(timeout, 6))
            if isinstance(live, dict) and isinstance(live.get("servers"), list):
                raw_list = live["servers"]
        except Exception:
            raw_list = []

    if not raw_list:
        catalog = _load_smithery_catalog(timeout=timeout)
        if not q:
            raw_list = catalog[:limit]
        else:
            toks = [t for t in re.split(r"[\s,+_-]+", q) if len(t) >= 2]
            scored: List[Tuple[int, int, Dict[str, Any]]] = []
            for s in catalog:
                hay = f"{s.get('displayName', '')} {s.get('qualifiedName', '')} {s.get('description', '')}".lower()
                hits = sum(1 for t in toks if t in hay)
                if hits > 0:
                    name_hit = 1 if any(t in str(s.get("displayName") or s.get("qualifiedName") or "").lower() for t in toks) else 0
                    scored.append((hits * 10 + name_hit * 5, int(s.get("useCount") or 0), s))
            scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
            raw_list = [s for _, _, s in scored[:limit]]

    out: List[Dict[str, Any]] = []
    for r in raw_list:
        norm = _normalize_smithery_item(r)
        if norm:
            out.append(norm)
    return out[:limit]


def fetch_smithery_mcp_detail(slug: str, timeout: int = 14) -> Dict[str, Any]:
    qn = (slug or "").strip()
    if not qn:
        raise ValueError("معرّف خادم Smithery مطلوب")
    url = f"{SMITHERY_REGISTRY_BASE_URL}/servers/{urllib.parse.quote(qn, safe='/')}"
    data = _http_fetch_json(url, timeout=timeout)
    if not isinstance(data, dict):
        raise RuntimeError("استجابة غير صالحة من Smithery")
    dep_url = str(data.get("deploymentUrl") or "").strip()
    conns = data.get("connections") if isinstance(data.get("connections"), list) else []
    explicit_auth = ""
    for c in conns:
        if not isinstance(c, dict):
            continue
        if not dep_url and isinstance(c.get("deploymentUrl"), str):
            dep_url = c["deploymentUrl"].strip()
        cfg = c.get("configSchema") if isinstance(c.get("configSchema"), dict) else {}
        if cfg.get("required"):
            explicit_auth = "api-key"
    remote_url = dep_url if (dep_url and _is_valid_remote_mcp_url(dep_url)) else ""
    tools_out: List[Dict[str, str]] = []
    for t in (data.get("tools") or [])[:40]:
        if isinstance(t, dict) and t.get("name"):
            tools_out.append({"name": str(t["name"])[:100], "description": str(t.get("description") or "")[:320]})
    title = str(data.get("displayName") or qn).strip()
    desc = str(data.get("description") or "").strip()
    homepage = str(data.get("homepage") or "").strip()
    rec: Dict[str, Any] = {
        "slug": qn,
        "source": "smithery",
        "source_label": "🔨 Smithery.ai",
        "name": title[:140],
        "tagline": desc[:300],
        "description": desc[:1200],
        "author": qn.split("/")[0] if "/" in qn else qn,
        "license": "",
        "runtime": "remote" if remote_url else "stdio",
        "auth_type": _infer_auth_from_text(desc, explicit_auth),
        "is_remote": bool(remote_url),
        "verified": bool(data.get("verified")),
        "stars": 0,
        "page_url": f"{SMITHERY_WEB_BASE_URL}/server/{qn}",
        "website_url": homepage or f"{SMITHERY_WEB_BASE_URL}/server/{qn}",
        "repo_url": homepage if "github.com" in homepage else "",
        "docs_url": "",
        "remote_mcp_url": remote_url,
        "remote_url_reason": "direct" if remote_url else "missing",
        "config_json": json.dumps(conns, ensure_ascii=False, indent=2) if conns else "",
        "tools": tools_out,
    }
    rec["category"] = classify_mcp_so_category(title, desc, qn)
    rec["pricing"] = classify_mcp_so_pricing(rec)
    return rec


# ---------------------------------------------------------------------------
# البحث الموحّد المتوازي عبر الأدلة الأربعة (mcp.so · السجل الرسمي · Glama · Smithery)
# ---------------------------------------------------------------------------
def search_mcp_so(
    en_query: str = "",
    category: str = "all",
    pricing_filter: str = "all",
    remote_only: bool = False,
    limit: int = 32,
    timeout: int = 14,
    sources: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """بحث حي وموحّد ومتوازٍ في أدلة خوادم MCP الأربعة:
    mcp.so · registry.modelcontextprotocol.io · glama.ai · smithery.ai"""
    q = (en_query or "").strip()
    if not q and category and category != "all":
        cat_item = next((c for c in MCP_SO_CATEGORIES if c["id"] == category), None)
        q = cat_item["en_query"] if cat_item else ""

    valid_sources = ("mcp_so", "mcp_registry", "glama", "smithery")
    if not sources or "all" in sources:
        active_sources = list(valid_sources)
    else:
        active_sources = [s for s in sources if s in valid_sources] or list(valid_sources)

    per_src_limit = max(14, limit)
    source_counts: Dict[str, int] = {s: 0 for s in active_sources}
    warnings: List[str] = []
    source_url = f"{MCP_SO_BASE_URL}/search?q={urllib.parse.quote(q)}" if q else f"{MCP_SO_BASE_URL}/servers"

    def _run_src(src_id: str) -> Tuple[str, List[Dict[str, Any]], Optional[str]]:
        try:
            if src_id == "mcp_so":
                items, u = _search_single_mcp_so(q, timeout=timeout)
                return src_id, items[:per_src_limit], u
            if src_id == "mcp_registry":
                return src_id, search_official_mcp_registry(q, limit=per_src_limit, timeout=timeout), None
            if src_id == "glama":
                return src_id, search_glama_mcp(q, limit=per_src_limit, timeout=timeout), None
            if src_id == "smithery":
                return src_id, search_smithery_mcp(q, limit=per_src_limit, timeout=timeout), None
        except Exception as exc:
            warnings.append(f"{src_id}: {str(exc)[:100]}")
        return src_id, [], None

    raw_collected: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(active_sources))) as ex:
        for src_id, items, maybe_url in ex.map(_run_src, active_sources):
            if src_id == "mcp_so" and maybe_url:
                source_url = maybe_url
            source_counts[src_id] = len(items)
            raw_collected.extend(items)

    # التصفية + إزالة التكرار عبر الأدلة الأربعة مع الاحتفاظ بأفضل نسخة (الرابط المباشر + الصحي + المفتوح)
    def _quality_score(it: Dict[str, Any]) -> Tuple[int, int, int, int, int, int]:
        has_direct = 1 if it.get("remote_mcp_url") else 0
        healthy = 1 if it.get("healthy") is True else (0 if it.get("healthy") is None else -1)
        is_open = 1 if (it.get("is_remote") and str(it.get("auth_type") or "").lower() in ("", "none")) else 0
        return (
            has_direct,
            healthy,
            is_open,
            1 if it.get("is_remote") else 0,
            1 if it.get("verified") else 0,
            int(it.get("stars") or 0) + min(int(it.get("uses") or 0), 50000) // 50,
        )

    dedup: Dict[str, Dict[str, Any]] = {}
    for item in raw_collected:
        if remote_only and not item.get("is_remote"):
            continue
        if pricing_filter in ("free", "freemium", "paid") and item.get("pricing", {}).get("tier") != pricing_filter:
            continue
        if category and category != "all" and not q:
            if item.get("category", {}).get("id") != category:
                continue
        dkey = _normalize_dedup_key(item)
        if dkey not in dedup:
            item.setdefault("also_in", [])
            dedup[dkey] = item
        else:
            prev = dedup[dkey]
            if _quality_score(item) > _quality_score(prev):
                prev_src = prev.get("source_label") or prev.get("source") or ""
                item["also_in"] = list(dict.fromkeys((prev.get("also_in") or []) + ([prev_src] if prev_src and prev_src != item.get("source_label") else [])))
                dedup[dkey] = item
            else:
                cur_src = item.get("source_label") or item.get("source") or ""
                if cur_src and cur_src != prev.get("source_label"):
                    prev["also_in"] = list(dict.fromkeys((prev.get("also_in") or []) + [cur_src]))

    filtered = list(dedup.values())

    def _rank(it: Dict[str, Any]) -> Tuple[int, int, int, int, int, int, int]:
        cat_match = 1 if (category != "all" and it.get("category", {}).get("id") == category) else 0
        healthy = 1 if it.get("healthy") is True else (0 if it.get("healthy") is None else -1)
        is_open_remote = 1 if (it.get("is_remote") and str(it.get("auth_type") or "").lower() in ("", "none") and it.get("healthy") is not False) else 0
        has_direct_url = 1 if it.get("remote_mcp_url") else 0
        return (
            cat_match,
            is_open_remote,
            healthy,
            has_direct_url,
            1 if it.get("is_remote") else 0,
            1 if it.get("verified") else 0,
            int(it.get("stars") or 0) + min(int(it.get("uses") or 0), 50000) // 25,
        )

    filtered.sort(key=_rank, reverse=True)
    return {
        "source_url": source_url,
        "en_query": q,
        "total": len(filtered),
        "items": filtered[:limit],
        "categories": MCP_SO_CATEGORIES,
        "sources": MCP_DIRECTORY_SOURCES,
        "active_sources": active_sources,
        "source_counts": source_counts,
        "warnings": warnings,
    }


def fetch_mcp_so_server_detail(slug: str, source: str = "mcp_so", timeout: int = 16) -> Dict[str, Any]:
    """جلب تفاصيل خادم واحد من أيٍّ من الأدلة الأربعة (mcp.so · السجل الرسمي · Glama · Smithery)."""
    src = (source or "mcp_so").strip().lower()
    if src == "mcp_registry":
        return fetch_official_mcp_registry_detail(slug, timeout=timeout)
    if src == "glama":
        return fetch_glama_mcp_detail(slug, timeout=timeout)
    if src == "smithery":
        return fetch_smithery_mcp_detail(slug, timeout=timeout)

    clean_slug = re.sub(r"[^A-Za-z0-9_.\-]", "", (slug or "").strip())
    if not clean_slug:
        raise ValueError("معرّف الخادم (slug) غير صالح")
    url = f"{MCP_SO_BASE_URL}/servers/{clean_slug}"
    raw_html = _http_fetch_mcp_so(url, timeout=timeout)
    det = parse_mcp_so_detail_html(raw_html, clean_slug)
    det["source"] = "mcp_so"
    det["source_label"] = "🌐 mcp.so"
    return det
