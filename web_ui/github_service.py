"""
=============================================================================
github_service.py — خدمة الربط والنشر المباشر مع GitHub لحساب المستخدم في «المغني»
=============================================================================
- التحقق من حساب المستخدم عبر GitHub REST API (GET /user)
- استعراض مستودعات المستخدم (العامة والخاصة)
- إنشاء مستودع جديد (عام Public أو خاص Private) أو تحديث خصوصيته عند الطلب
- رفع وتحديث الملفات النصية والثنائية (السمات SKILL.md، الأنماط البصرية والطباعية،
  مجموعات الوكلاء منزوعة الأسرار، أو أي نص/ملف يريد المستخدم مشاركته مع الجمهور)
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


GITHUB_API_BASE = "https://api.github.com"
_USER_AGENT = "Almoghni-GitHub-Service/1.0"


class GitHubServiceError(RuntimeError):
    """خطأ منظم من خدمة GitHub برسالة عربية واضحة للمستخدم."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _github_headers(token: str) -> Dict[str, str]:
    tok = str(token or "").strip()
    if not tok:
        raise GitHubServiceError("لم يتم ربط رمز دخول GitHub بعد؛ أضفه من تبويب الخدمات ← GitHub.", 401)
    return {
        "Authorization": f"Bearer {tok}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": _USER_AGENT,
        "Content-Type": "application/json",
    }


def _github_request(
    method: str,
    path: str,
    token: str,
    payload: Optional[Dict[str, Any]] = None,
    timeout: int = 25,
) -> Tuple[int, Any, Dict[str, str]]:
    url = path if path.startswith("http") else f"{GITHUB_API_BASE}{path}"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=body, headers=_github_headers(token), method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            headers = {k.lower(): v for k, v in resp.headers.items()}
            data = json.loads(raw) if raw.strip() else {}
            return resp.status, data, headers
    except urllib.error.HTTPError as exc:
        raw_err = ""
        try:
            raw_err = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        err_obj = {}
        try:
            err_obj = json.loads(raw_err) if raw_err.strip() else {}
        except Exception:
            pass
        msg_en = str(err_obj.get("message") or raw_err[:200] or exc.reason or "").strip()
        if exc.code == 401:
            raise GitHubServiceError(
                "رمز دخول GitHub (Token) غير صالح أو منتهي الصلاحية. تحقق منه في تبويب الخدمات ← GitHub.",
                401,
            )
        if exc.code == 403:
            raise GitHubServiceError(
                f"رفض GitHub الصلاحية (403): تأكد أن رمز الدخول يملك صلاحية `repo` (أو Contents: Read & Write). التفاصيل: {msg_en}",
                403,
            )
        if exc.code == 404:
            return 404, err_obj, {}
        if exc.code == 422:
            raise GitHubServiceError(f"تعذر قبول البيانات في GitHub (422): {msg_en}", 422)
        raise GitHubServiceError(f"خطأ من خادم GitHub ({exc.code}): {msg_en}", exc.code or 502)
    except urllib.error.URLError as exc:
        raise GitHubServiceError(f"تعذر الاتصال بخادم GitHub: {exc.reason}", 502)


def sanitize_repo_name(name: str, fallback: str = "almoghni-library") -> str:
    raw = str(name or "").strip()
    if "/" in raw:
        raw = raw.split("/")[-1].strip()
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", raw).strip(".-_")
    return (cleaned[:90] or fallback)


def sanitize_repo_path(path: str, fallback: str = "shared/item.md") -> str:
    raw = str(path or "").strip().replace("\\", "/").lstrip("/")
    parts = [p.strip() for p in raw.split("/") if p.strip() and p.strip() not in (".", "..")]
    safe_parts: List[str] = []
    for p in parts:
        clean = re.sub(r"[<>:\"|?*\x00-\x1f]+", "-", p).strip()
        if clean:
            safe_parts.append(clean[:120])
    return "/".join(safe_parts) or fallback


def slugify_item(name: str, fallback: str = "item") -> str:
    s = str(name or "").strip().lower()
    s = re.sub(r"[^\w\u0600-\u06ff-]+", "-", s, flags=re.UNICODE)
    s = re.sub(r"-{2,}", "-", s).strip("-_")
    return (s[:70] or fallback)


def github_get_user(token: str) -> Dict[str, Any]:
    """جلب بيانات حساب المستخدم المربوط في GitHub مع الصلاحيات."""
    status, data, headers = _github_request("GET", "/user", token)
    if status != 200 or not isinstance(data, dict) or not data.get("login"):
        raise GitHubServiceError("تعذر قراءة بيانات حساب GitHub.", 502)
    scopes_raw = headers.get("x-oauth-scopes", "")
    scopes = [s.strip() for s in scopes_raw.split(",") if s.strip()]
    return {
        "login": str(data.get("login") or ""),
        "name": str(data.get("name") or data.get("login") or ""),
        "avatar_url": str(data.get("avatar_url") or ""),
        "html_url": str(data.get("html_url") or f"https://github.com/{data.get('login')}"),
        "public_repos": int(data.get("public_repos") or 0),
        "private_repos": int(data.get("total_private_repos") or data.get("owned_private_repos") or 0),
        "scopes": scopes,
    }


def github_list_repos(token: str, per_page: int = 60) -> List[Dict[str, Any]]:
    """استعراض مستودعات المستخدم (العامة والخاصة) مرتبة بآخر تحديث."""
    limit = max(1, min(100, int(per_page or 60)))
    status, data, _ = _github_request(
        "GET",
        f"/user/repos?sort=updated&direction=desc&per_page={limit}&affiliation=owner,collaborator",
        token,
    )
    if status != 200 or not isinstance(data, list):
        return []
    out: List[Dict[str, Any]] = []
    for r in data:
        if not isinstance(r, dict) or not r.get("name"):
            continue
        out.append({
            "name": str(r.get("name") or ""),
            "full_name": str(r.get("full_name") or ""),
            "owner": str(((r.get("owner") or {}).get("login")) or ""),
            "private": bool(r.get("private")),
            "description": str(r.get("description") or ""),
            "html_url": str(r.get("html_url") or ""),
            "default_branch": str(r.get("default_branch") or "main"),
            "updated_at": str(r.get("updated_at") or ""),
        })
    return out


def github_ensure_repo(
    token: str,
    owner: str,
    repo_name: str,
    private: bool = False,
    description: str = "",
    update_visibility: bool = False,
) -> Dict[str, Any]:
    """التحقق من وجود المستودع، أو إنشاؤه فورًا بالخصوصية المطلوبة (عام/خاص)، أو تحديث خصوصيته عند الطلب."""
    clean_repo = sanitize_repo_name(repo_name)
    encoded_owner = urllib.parse.quote(owner, safe="")
    encoded_repo = urllib.parse.quote(clean_repo, safe="")
    status, data, _ = _github_request("GET", f"/repos/{encoded_owner}/{encoded_repo}", token)
    if status == 200 and isinstance(data, dict) and data.get("full_name"):
        current_private = bool(data.get("private"))
        if update_visibility and current_private != bool(private):
            p_status, p_data, _ = _github_request(
                "PATCH",
                f"/repos/{encoded_owner}/{encoded_repo}",
                token,
                payload={"private": bool(private)},
            )
            if p_status == 200 and isinstance(p_data, dict):
                data = p_data
        return {
            "name": str(data.get("name") or clean_repo),
            "full_name": str(data.get("full_name") or f"{owner}/{clean_repo}"),
            "owner": str(((data.get("owner") or {}).get("login")) or owner),
            "private": bool(data.get("private")),
            "html_url": str(data.get("html_url") or f"https://github.com/{owner}/{clean_repo}"),
            "default_branch": str(data.get("default_branch") or "main"),
            "created": False,
        }

    # إنشاء المستودع تلقائيًا بالخصوصية المختارة (عام Public أو خاص Private)
    desc_clean = str(description or "مكتبة سمات وأنماط ومشاركات تطبيق المغني").strip()[:300]
    c_status, c_data, _ = _github_request(
        "POST",
        "/user/repos",
        token,
        payload={
            "name": clean_repo,
            "description": desc_clean,
            "private": bool(private),
            "auto_init": True,
        },
    )
    if c_status not in (200, 201) or not isinstance(c_data, dict):
        raise GitHubServiceError(f"تعذر إنشاء المستودع «{clean_repo}» على GitHub.", 502)
    return {
        "name": str(c_data.get("name") or clean_repo),
        "full_name": str(c_data.get("full_name") or f"{owner}/{clean_repo}"),
        "owner": str(((c_data.get("owner") or {}).get("login")) or owner),
        "private": bool(c_data.get("private")),
        "html_url": str(c_data.get("html_url") or f"https://github.com/{owner}/{clean_repo}"),
        "default_branch": str(c_data.get("default_branch") or "main"),
        "created": True,
    }


def github_upsert_file(
    token: str,
    owner: str,
    repo: str,
    path: str,
    content_bytes: bytes,
    commit_message: str,
    branch: str = "",
) -> Dict[str, Any]:
    """رفع ملف جديد أو تحديث ملف قائم داخل مستودع GitHub عبر Contents API."""
    clean_path = sanitize_repo_path(path)
    encoded_owner = urllib.parse.quote(owner, safe="")
    encoded_repo = urllib.parse.quote(repo, safe="")
    encoded_path = "/".join(urllib.parse.quote(seg, safe="") for seg in clean_path.split("/"))
    branch_q = f"?ref={urllib.parse.quote(branch, safe='')}" if branch else ""

    existing_sha = ""
    g_status, g_data, _ = _github_request("GET", f"/repos/{encoded_owner}/{encoded_repo}/contents/{encoded_path}{branch_q}", token)
    if g_status == 200 and isinstance(g_data, dict) and g_data.get("sha"):
        existing_sha = str(g_data["sha"])

    body: Dict[str, Any] = {
        "message": str(commit_message or f"رفع {clean_path} من تطبيق المغني").strip()[:240],
        "content": base64.b64encode(content_bytes).decode("ascii"),
    }
    if branch:
        body["branch"] = branch
    if existing_sha:
        body["sha"] = existing_sha

    p_status, p_data, _ = _github_request(
        "PUT",
        f"/repos/{encoded_owner}/{encoded_repo}/contents/{encoded_path}",
        token,
        payload=body,
        timeout=35,
    )
    if p_status not in (200, 201) or not isinstance(p_data, dict):
        raise GitHubServiceError(f"تعذر رفع الملف `{clean_path}` إلى المستودع.", 502)

    content_obj = p_data.get("content") if isinstance(p_data.get("content"), dict) else {}
    commit_obj = p_data.get("commit") if isinstance(p_data.get("commit"), dict) else {}
    return {
        "path": str(content_obj.get("path") or clean_path),
        "sha": str(content_obj.get("sha") or ""),
        "html_url": str(content_obj.get("html_url") or f"https://github.com/{owner}/{repo}/blob/{branch or 'main'}/{clean_path}"),
        "download_url": str(content_obj.get("download_url") or ""),
        "commit_url": str(commit_obj.get("html_url") or ""),
        "updated": bool(existing_sha),
    }


def github_publish_bundle(
    token: str,
    repo_name: str,
    files: List[Tuple[str, bytes]],
    *,
    private: bool = False,
    repo_description: str = "",
    commit_message: str = "",
    update_visibility: bool = False,
    branch: str = "",
) -> Dict[str, Any]:
    """نشر حزمة ملفات كاملة إلى مستودع المستخدم على GitHub (عام أو خاص) مع إنشاء المستودع تلقائيًا."""
    if not files:
        raise GitHubServiceError("لا توجد ملفات للرفع إلى GitHub.", 400)
    user = github_get_user(token)
    owner = user["login"]
    repo_info = github_ensure_repo(
        token=token,
        owner=owner,
        repo_name=repo_name,
        private=private,
        description=repo_description,
        update_visibility=update_visibility,
    )
    target_branch = str(branch or repo_info.get("default_branch") or "main").strip()
    uploaded: List[Dict[str, Any]] = []
    for rel_path, raw_bytes in files:
        msg = commit_message or f"نشر {rel_path} عبر تطبيق المغني"
        res = github_upsert_file(
            token=token,
            owner=repo_info["owner"],
            repo=repo_info["name"],
            path=rel_path,
            content_bytes=raw_bytes,
            commit_message=msg,
            branch=target_branch,
        )
        uploaded.append(res)

    primary = uploaded[0]
    first_path = primary["path"]
    folder_rel = "/".join(first_path.split("/")[:-1])
    folder_url = (
        f"https://github.com/{repo_info['owner']}/{repo_info['name']}/tree/{target_branch}/{folder_rel}"
        if folder_rel
        else repo_info["html_url"]
    )
    return {
        "ok": True,
        "owner": repo_info["owner"],
        "repo": repo_info["name"],
        "full_name": repo_info["full_name"],
        "private": repo_info["private"],
        "created_repo": repo_info["created"],
        "branch": target_branch,
        "repo_url": repo_info["html_url"],
        "folder_url": folder_url,
        "primary_file_url": primary["html_url"],
        "download_url": primary.get("download_url") or "",
        "uploaded_files": uploaded,
    }


def strip_secrets_from_share_obj(obj: Any) -> Any:
    """تنظيف أي مفاتيح API أو رموز سرية قبل نشر مجموعات الوكلاء أو القوالب على مستودع عام."""
    secret_keys = {"api_key", "apikey", "auth_token", "token", "secret", "password", "openrouter", "tavily", "github"}
    if isinstance(obj, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in obj.items():
            kl = str(k or "").strip().lower()
            if kl in secret_keys or kl.endswith("_token") or kl.endswith("_api_key") or kl.endswith("_secret"):
                continue
            cleaned[k] = strip_secrets_from_share_obj(v)
        return cleaned
    if isinstance(obj, list):
        return [strip_secrets_from_share_obj(x) for x in obj]
    return obj


_ARABIC_TO_LATIN = {
    "ا": "a", "أ": "a", "إ": "i", "آ": "a", "ى": "a", "ة": "h",
    "ب": "b", "ت": "t", "ث": "th", "ج": "j", "ح": "h", "خ": "kh",
    "د": "d", "ذ": "dh", "ر": "r", "ز": "z", "س": "s", "ش": "sh",
    "ص": "s", "ض": "d", "ط": "t", "ظ": "z", "ع": "a", "غ": "gh",
    "ف": "f", "ق": "q", "ك": "k", "ل": "l", "م": "m", "ن": "n",
    "ه": "h", "و": "w", "ؤ": "w", "ي": "y", "ئ": "y", "ء": "",
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
    "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
}

_CLAUDE_RESERVED_MARKETPLACE_NAMES = {
    "claude-code-marketplace", "claude-code-plugins", "claude-plugins-official",
    "anthropic-marketplace", "anthropic-plugins", "agent-skills", "anthropic-agent-skills",
    "life-sciences", "knowledge-work-plugins", "claude-for-legal",
    "claude-for-financial-services", "financial-services-plugins",
    "first-party-plugins", "claude-tag-plugins",
    "inline", "builtin", "skills-dir", "synced", "claude-plugin-test",
}


def slugify_ascii_identifier(text: str, fallback: str = "almoghni-skill", max_len: int = 60) -> str:
    """توليد معرّف ASCII متوافق 100% مع شروط Claude Desktop / Claude Code Marketplace ([a-z0-9][a-z0-9._-]*)."""
    raw = str(text or "").strip().lower()
    # إزالة التشكيل العربي
    raw = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", raw)
    out_chars: List[str] = []
    for ch in raw:
        if ch in _ARABIC_TO_LATIN:
            out_chars.append(_ARABIC_TO_LATIN[ch])
        elif ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in ("-", "_"):
            out_chars.append(ch)
        else:
            out_chars.append("-")
    slug = "".join(out_chars)
    slug = re.sub(r"[^a-z0-9_-]+", "-", slug)
    slug = re.sub(r"-{2,}", "-", slug).strip("-_")
    if not slug or not slug[0].isalnum():
        h = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:6] if raw else ""
        slug = f"{fallback}-{h}" if h else fallback
    slug = slug[:max_len].strip("-_") or fallback
    if slug in _CLAUDE_RESERVED_MARKETPLACE_NAMES:
        slug = f"almoghni-{slug}"[:max_len]
    return slug


def github_get_file_text(
    token: str,
    owner: str,
    repo: str,
    path: str,
    branch: str = "",
) -> Optional[str]:
    """قراءة محتوى ملف نصي من مستودع GitHub إن وجد، وإرجاع None عند عدم وجوده."""
    clean_path = sanitize_repo_path(path, path)
    encoded_path = "/".join(urllib.parse.quote(p, safe="") for p in clean_path.split("/"))
    q = f"?ref={urllib.parse.quote(branch)}" if branch else ""
    status, data, _ = _github_request("GET", f"/repos/{owner}/{repo}/contents/{encoded_path}{q}", token)
    if status != 200 or not isinstance(data, dict):
        return None
    content_b64 = str(data.get("content") or "").replace("\n", "")
    if not content_b64:
        return None
    try:
        return base64.b64decode(content_b64).decode("utf-8", errors="replace")
    except Exception:
        return None


def github_list_dir(
    token: str,
    owner: str,
    repo: str,
    path: str,
    branch: str = "",
) -> List[Dict[str, Any]]:
    """استعراض عناصر مجلد داخل مستودع GitHub."""
    clean_path = sanitize_repo_path(path, path)
    encoded_path = "/".join(urllib.parse.quote(p, safe="") for p in clean_path.split("/"))
    q = f"?ref={urllib.parse.quote(branch)}" if branch else ""
    status, data, _ = _github_request("GET", f"/repos/{owner}/{repo}/contents/{encoded_path}{q}", token)
    if status != 200 or not isinstance(data, list):
        return []
    return [x for x in data if isinstance(x, dict)]


def build_claude_marketplace_manifest(
    owner_login: str,
    repo_name: str,
    existing_manifest: Optional[Dict[str, Any]] = None,
    skill_entries: Optional[List[Dict[str, Any]]] = None,
    repo_description: str = "",
    owner_name: str = "",
) -> Dict[str, Any]:
    """بناء أو تحديث ملف .claude-plugin/marketplace.json وفق مواصفات Anthropic Claude Desktop/Code الرسمية."""
    base = dict(existing_manifest) if isinstance(existing_manifest, dict) else {}
    mkt_name = slugify_ascii_identifier(str(base.get("name") or repo_name or owner_login), "almoghni-marketplace")
    desc = str(
        repo_description
        or base.get("description")
        or (base.get("metadata") or {}).get("description")
        or "مكتبة سمات ومهارات تطبيق المغني المتوافقة مع Claude Desktop وCursor"
    ).strip()[:300]
    version = str(base.get("version") or (base.get("metadata") or {}).get("version") or "1.0.0").strip() or "1.0.0"

    existing_owner = base.get("owner") if isinstance(base.get("owner"), dict) else {}
    owner_obj: Dict[str, Any] = {
        "name": str(existing_owner.get("name") or owner_name or owner_login or "Almoghni User").strip(),
    }
    if existing_owner.get("email"):
        owner_obj["email"] = str(existing_owner["email"]).strip()
    owner_url = str(existing_owner.get("url") or (f"https://github.com/{owner_login}" if owner_login else "")).strip()
    if owner_url:
        owner_obj["url"] = owner_url

    plugins_by_skill_path: Dict[str, Dict[str, Any]] = {}
    ordered_plugins: List[Dict[str, Any]] = []

    def _norm_skill_rel(p: str) -> str:
        s = str(p or "").strip().replace("\\", "/").lstrip("/")
        if s.startswith("./"):
            s = s[2:]
        s = s.rstrip("/")
        return f"./{s}" if s else "./skills"

    # الحفاظ على الإضافات الموجودة مسبقًا في marketplace.json مع تصحيح أسمائها إذا لزم
    for p in (base.get("plugins") or []):
        if not isinstance(p, dict):
            continue
        p_copy = dict(p)
        p_copy["name"] = slugify_ascii_identifier(str(p_copy.get("name") or "skill"), "almoghni-skill")
        p_copy.setdefault("source", "./")
        if p_copy.get("source") == "./" and "strict" not in p_copy:
            p_copy["strict"] = False
        if not str(p_copy.get("description") or "").strip():
            p_copy["description"] = f"Skill {p_copy['name']} published from Almoghni"
        ordered_plugins.append(p_copy)
        skills_list = p_copy.get("skills")
        if isinstance(skills_list, list):
            for sp in skills_list:
                plugins_by_skill_path[_norm_skill_rel(sp)] = p_copy
        elif isinstance(skills_list, str) and skills_list.strip():
            plugins_by_skill_path[_norm_skill_rel(skills_list)] = p_copy

    # دمج السمات الجديدة أو المكتشفة داخل مجلد skills/
    used_names = {str(p.get("name") or "") for p in ordered_plugins}
    for entry in (skill_entries or []):
        if not isinstance(entry, dict):
            continue
        rel_dir = _norm_skill_rel(str(entry.get("skill_path") or ""))
        title = str(entry.get("title") or entry.get("name") or "").strip()
        raw_slug = str(entry.get("slug") or rel_dir.split("/")[-1] or title or "skill").strip()
        ascii_name = slugify_ascii_identifier(raw_slug or title, "almoghni-skill")
        entry_desc = str(entry.get("description") or title or f"سمة {ascii_name} من تطبيق المغني").strip()[:300]
        entry_ver = str(entry.get("version") or "1.0.0").strip() or "1.0.0"

        if rel_dir in plugins_by_skill_path:
            existing_p = plugins_by_skill_path[rel_dir]
            existing_p["description"] = entry_desc
            existing_p["version"] = entry_ver
            if entry.get("tags") and isinstance(entry.get("tags"), list):
                existing_p["tags"] = [str(t).strip() for t in entry["tags"][:8] if str(t).strip()]
            continue

        # ضمان عدم تكرار اسم plugin داخل نفس الـ marketplace
        final_name = ascii_name
        if final_name in used_names:
            suffix = hashlib.sha1(rel_dir.encode("utf-8")).hexdigest()[:4]
            final_name = f"{ascii_name[:55]}-{suffix}"
        used_names.add(final_name)

        plugin_obj: Dict[str, Any] = {
            "name": final_name,
            "description": entry_desc,
            "version": entry_ver,
            "source": "./",
            "strict": False,
            "skills": [rel_dir],
        }
        if entry.get("tags") and isinstance(entry.get("tags"), list):
            clean_tags = [str(t).strip() for t in entry["tags"][:8] if str(t).strip()]
            if clean_tags:
                plugin_obj["tags"] = clean_tags
        ordered_plugins.append(plugin_obj)
        plugins_by_skill_path[rel_dir] = plugin_obj

    return {
        "name": mkt_name,
        "description": desc,
        "version": version,
        "owner": owner_obj,
        "metadata": {
            "description": desc,
            "version": version,
        },
        "plugins": ordered_plugins,
    }


def github_sync_claude_marketplace(
    token: str,
    repo_name: str,
    new_skill_entry: Optional[Dict[str, Any]] = None,
    repo_description: str = "",
    branch: str = "",
    owner_info: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """إنشاء أو تحديث .claude-plugin/marketplace.json في جذر المستودع ليقبله Claude Desktop فورًا عبر Add Marketplace."""
    user = owner_info or github_get_user(token)
    owner_login = user["login"]
    clean_repo = sanitize_repo_name(repo_name)

    st_r, repo_data, _ = _github_request("GET", f"/repos/{owner_login}/{clean_repo}", token)
    if st_r != 200 or not isinstance(repo_data, dict):
        raise GitHubServiceError(f"المستودع {owner_login}/{clean_repo} غير موجود بعد.", status_code=404)
    target_branch = str(branch or repo_data.get("default_branch") or "main").strip()

    existing_manifest = None
    existing_raw = github_get_file_text(token, owner_login, clean_repo, ".claude-plugin/marketplace.json", target_branch)
    if existing_raw:
        try:
            existing_manifest = json.loads(existing_raw)
        except Exception:
            existing_manifest = None

    discovered_entries: List[Dict[str, Any]] = []
    # استكشاف أي سمات منشورة مسبقًا داخل skills/ لضمّها تلقائيًا لفهرس Claude Marketplace
    for item in github_list_dir(token, owner_login, clean_repo, "skills", target_branch):
        if item.get("type") != "dir":
            continue
        dir_name = str(item.get("name") or "").strip()
        if not dir_name:
            continue
        dir_rel = f"skills/{dir_name}"
        meta_title = dir_name
        meta_desc = ""
        meta_ver = "1.0.0"
        meta_tags: List[str] = []
        sima_json_raw = github_get_file_text(token, owner_login, clean_repo, f"{dir_rel}/sima.json", target_branch)
        if sima_json_raw:
            try:
                sj = json.loads(sima_json_raw)
                s_obj = sj.get("sima") if isinstance(sj.get("sima"), dict) else sj
                if isinstance(s_obj, dict):
                    meta_title = str(s_obj.get("name") or dir_name).strip()
                    meta_desc = str(s_obj.get("description") or "").strip()
                    meta_ver = str(sj.get("version") or s_obj.get("version") or "1.0.0").strip()
                    if isinstance(s_obj.get("tags"), list):
                        meta_tags = [str(t) for t in s_obj["tags"] if str(t).strip()]
            except Exception:
                pass
        else:
            skill_md_raw = github_get_file_text(token, owner_login, clean_repo, f"{dir_rel}/SKILL.md", target_branch)
            if not skill_md_raw:
                continue
            m_name = re.search(r'(?m)^name:\s*"?([^"\n]+)"?', skill_md_raw)
            m_desc = re.search(r'(?m)^description:\s*"?([^"\n]+)"?', skill_md_raw)
            if m_name:
                meta_title = m_name.group(1).strip()
            if m_desc:
                meta_desc = m_desc.group(1).strip()
        discovered_entries.append({
            "skill_path": dir_rel,
            "slug": dir_name,
            "title": meta_title,
            "description": meta_desc or meta_title,
            "version": meta_ver,
            "tags": meta_tags,
        })

    if new_skill_entry:
        discovered_entries.append(new_skill_entry)

    manifest = build_claude_marketplace_manifest(
        owner_login=owner_login,
        repo_name=clean_repo,
        existing_manifest=existing_manifest,
        skill_entries=discovered_entries,
        repo_description=repo_description or str(repo_data.get("description") or ""),
        owner_name=str(user.get("name") or owner_login),
    )
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    res = github_upsert_file(
        token=token,
        owner=owner_login,
        repo=clean_repo,
        path=".claude-plugin/marketplace.json",
        content_bytes=manifest_bytes,
        commit_message="تحديث فهرس Claude Desktop Marketplace (.claude-plugin/marketplace.json) من تطبيق المغني",
        branch=target_branch,
    )
    return {
        "ok": True,
        "owner": owner_login,
        "repo": clean_repo,
        "full_name": f"{owner_login}/{clean_repo}",
        "repo_url": f"https://github.com/{owner_login}/{clean_repo}",
        "marketplace_file_url": res["html_url"],
        "plugins_count": len(manifest.get("plugins") or []),
        "manifest": manifest,
    }


def compute_sima_content_fingerprint(sima: Dict[str, Any]) -> str:
    """بصمة مختصرة للمحتوى الجوهري للسمة للتحقق من وجود تطوير فعلي في النسخ المشتقّة."""
    if not isinstance(sima, dict):
        return ""
    norm = "\n".join([
        " ".join(str(sima.get("instructions") or "").split()),
        " ".join(str(sima.get("template_html") or "").split()),
        str(sima.get("output_mode") or "").strip().lower(),
    ])
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:24]


def normalize_sima_derived_from(raw: Any) -> Optional[Dict[str, str]]:
    """تطبيع بيانات الأصل للسمات المطوَّرة/المشتقّة لحفظ حقوق المؤلف الأصلي."""
    if not isinstance(raw, dict):
        return None
    orig_name = str(raw.get("original_name") or raw.get("name") or "").strip()[:140]
    orig_author = str(raw.get("original_author") or raw.get("author") or "").strip()[:120]
    orig_url = str(raw.get("original_source_url") or raw.get("source_url") or "").strip()[:400]
    orig_kind = str(raw.get("origin_kind") or ("imported" if orig_url else "builtin")).strip().lower()
    if orig_kind not in ("imported", "builtin", "custom"):
        orig_kind = "imported" if orig_url else "builtin"
    orig_id = str(raw.get("origin_id") or "").strip()[:120]
    orig_fp = str(raw.get("origin_fingerprint") or "").strip()[:64]
    if not (orig_name or orig_author or orig_url or orig_id):
        return None
    return {
        "original_name": orig_name or orig_id or "سمة أصلية",
        "original_author": orig_author or ("المغني" if orig_kind == "builtin" else "المؤلف الأصلي"),
        "original_source_url": orig_url,
        "origin_kind": orig_kind,
        "origin_id": orig_id,
        "origin_fingerprint": orig_fp,
    }


def assess_sima_publish_rights(sima: Dict[str, Any]) -> Dict[str, Any]:
    """تقييم أهلية رفع السمة إلى GitHub وفق سياسة حفظ الحقوق والإسناد الآلي المتوازنة."""
    s = sima if isinstance(sima, dict) else {}
    is_builtin = bool(s.get("builtin"))
    category = str(s.get("category") or "").strip().lower()
    source_url = str(s.get("source_url") or "").strip()
    derived = normalize_sima_derived_from(s.get("derived_from"))

    if is_builtin:
        return {
            "can_publish": False,
            "status": "builtin_original",
            "requires_attribution": False,
            "share_source_url": "",
            "attribution": None,
            "reason": "هذه سمة أساسية مدمجة في تطبيق المغني ولا تُرفع كما هي؛ يمكنك الضغط على «تطوير نسخة» وتعديلها برؤيتك الخاصة ثم نشرها مع إسناد آلي للأصل.",
        }

    if derived:
        orig_fp = derived.get("origin_fingerprint") or ""
        cur_fp = compute_sima_content_fingerprint(s)
        if orig_fp and cur_fp == orig_fp:
            return {
                "can_publish": False,
                "status": "derived_unmodified",
                "requires_attribution": True,
                "share_source_url": derived.get("original_source_url") or source_url,
                "attribution": derived,
                "reason": "هذه النسخة المشتقّة مطابقة تمامًا للأصل ولم تُطوَّر بعد؛ أضف تعديلاتك على التعليمات أو القالب أولًا ثم انشرها كعمل مطوَّر مع إسناد آلي للمؤلف الأصلي.",
            }
        return {
            "can_publish": True,
            "status": "user_derived",
            "requires_attribution": True,
            "share_source_url": derived.get("original_source_url") or source_url,
            "attribution": derived,
            "reason": "",
        }

    if category == "imported" or bool(source_url):
        return {
            "can_publish": False,
            "status": "imported_original",
            "requires_attribution": False,
            "share_source_url": source_url,
            "attribution": None,
            "reason": "حفظًا لحقوق المؤلف الأصلي، لا يمكن إعادة رفع سمة مستوردة من GitHub أو الويب كما هي. يمكنك مشاركة رابط المصدر الأصلي مباشرةً، أو الضغط على «تطوير نسخة» وتعديلها لنشرها كعمل مطوَّر مع إسناد آلي للمؤلف الأصلي.",
        }

    return {
        "can_publish": True,
        "status": "user_original",
        "requires_attribution": False,
        "share_source_url": "",
        "attribution": None,
        "reason": "",
    }


def build_sima_publish_files(
    sima: Dict[str, Any],
    skill_md_text: str,
    folder_prefix: str = "",
) -> List[Tuple[str, bytes]]:
    """تجهيز ملفات سمة كاملة للرفع إلى GitHub بصيغة معيارية قابلة للاستيراد الفوري في المغني مع إسناد آلي للنسخ المشتقّة."""
    slug = slugify_ascii_identifier(str(sima.get("slug") or sima.get("id") or sima.get("name") or "sima"), "custom-sima")
    base_dir = sanitize_repo_path(folder_prefix or f"skills/{slug}", f"skills/{slug}")
    name = str(sima.get("name") or slug).strip()
    desc = str(sima.get("description") or "").strip()
    icon = str(sima.get("icon") or "✨").strip()
    out_mode = str(sima.get("output_mode") or "interactive_html").strip()
    derived = normalize_sima_derived_from(sima.get("derived_from"))
    now_str = datetime.now().strftime("%Y-%m-%d")

    files: List[Tuple[str, bytes]] = [
        (f"{base_dir}/SKILL.md", skill_md_text.encode("utf-8")),
    ]
    template_html = str(sima.get("template_html") or "").strip()
    if template_html:
        files.append((f"{base_dir}/template.html", template_html.encode("utf-8")))

    # حفظ سجل JSON كامل للسمة لتسهيل الاستيراد مع القالب والعينة وإعدادات الخلفية وبيانات الإسناد
    sima_record: Dict[str, Any] = {
        "id": sima.get("id") or slug,
        "slug": slug,
        "name": name,
        "icon": icon,
        "category": sima.get("category") or "custom",
        "output_mode": out_mode,
        "description": desc,
        "author": sima.get("author") or "المستخدم",
        "tags": sima.get("tags") or [],
        "instructions": sima.get("instructions") or "",
        "template_html": template_html,
        "demo_title": sima.get("demo_title") or name,
        "demo_subtitle": sima.get("demo_subtitle") or desc,
        "demo_sample": sima.get("demo_sample") or "",
        "background_mode": sima.get("background_mode") or "none",
        "background_image_model": sima.get("background_image_model") or "",
        "background_image_prompt": sima.get("background_image_prompt") or "",
        "background_aspect": sima.get("background_aspect") or "auto",
    }
    if derived:
        sima_record["derived_from"] = {
            "original_name": derived["original_name"],
            "original_author": derived["original_author"],
            "original_source_url": derived["original_source_url"],
            "origin_kind": derived["origin_kind"],
        }

    export_payload: Dict[str, Any] = {
        "app": "almoghni-sima",
        "version": str(sima.get("version") or "1.0.0"),
        "exported_at": now_str,
        "sima": sima_record,
    }
    if derived:
        export_payload["attribution"] = {
            "derived": True,
            "original_name": derived["original_name"],
            "original_author": derived["original_author"],
            "original_source_url": derived["original_source_url"],
            "origin_kind": derived["origin_kind"],
        }

    export_meta = strip_secrets_from_share_obj(export_payload)
    files.append((f"{base_dir}/sima.json", json.dumps(export_meta, ensure_ascii=False, indent=2).encode("utf-8")))

    attribution_md = ""
    if derived:
        src_line = (
            f"- **رابط المصدر الأصلي:** [{derived['original_source_url']}]({derived['original_source_url']})\n"
            if derived["original_source_url"]
            else "- **المصدر الأصلي:** تطبيق المغني (سمة أساسية مدمجة)\n"
        )
        attribution_md = (
            "\n## ⚖️ حفظ الحقوق والإسناد للأصل (Attribution)\n"
            "هذه السمة **نسخة مطوَّرة ومعدَّلة** مبنية على عمل أصلي محفوظ الحقوق:\n"
            f"- **السمة الأصلية:** {derived['original_name']}\n"
            f"- **المؤلف الأصلي:** {derived['original_author']}\n"
            f"{src_line}"
        )

    readme = (
        f"# {icon} {name}\n\n"
        f"{desc}\n\n"
        f"- **نمط الإخراج:** `{out_mode}`\n"
        f"- **المعيار:** `SKILL.md` (متوافق مع تطبيق **المغني** وClaude وCursor)\n"
        f"- **تاريخ النشر:** {now_str}\n"
        f"{attribution_md}\n"
        "## طريقة الاستيراد داخل تطبيق المغني أو Claude Desktop\n"
        "### في تطبيق المغني\n"
        "1. افتح تبويب **✨ سمات** داخل تطبيق المغني.\n"
        "2. اضغط **استيراد من GitHub** والصق رابط هذا المجلد أو رابط ملف `SKILL.md`.\n"
        "3. اضغط **جلب وفحص أمني** ثم **اعتماد وحفظ السمة**.\n\n"
        "### في Claude Desktop / Claude Code\n"
        "1. افتح **Plugins ← Add Marketplace** في Claude Desktop.\n"
        "2. الصق رابط هذا المستودع (يحتوي المستودع تلقائيًا على `.claude-plugin/marketplace.json`).\n"
        "3. اضغط **Sync** ثم ثبّت المهارة مباشرةً.\n"
    )
    files.append((f"{base_dir}/README.md", readme.encode("utf-8")))
    return files
