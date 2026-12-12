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
    slug = slugify_item(str(sima.get("slug") or sima.get("id") or sima.get("name") or "sima"), "custom-sima")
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
        "## طريقة الاستيراد داخل تطبيق المغني\n"
        "1. افتح تبويب **✨ سمات** داخل تطبيق المغني.\n"
        "2. اضغط **استيراد من GitHub** والصق رابط هذا المجلد أو رابط ملف `SKILL.md`.\n"
        "3. اضغط **جلب وفحص أمني** ثم **اعتماد وحفظ السمة**.\n"
    )
    files.append((f"{base_dir}/README.md", readme.encode("utf-8")))
    return files
