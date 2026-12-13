# -*- coding: utf-8 -*-
"""
مراجع الجودة البصرية بالمتصفح لمحاكي التفكيك ثلاثي الأبعاد (Teardown 3D Visual Self-Review Loop).

مستوحى مباشرةً من حلقة المراجعة في elvarofficial/teardown (SKILL.md):
1. يخدم صفحة المحاكي مؤقتًا على خادم محلي معزول (127.0.0.1:0) مع /static/js/three.min.js المحلي.
2. يلتقط عبر Playwright Chromium أربع زوايا حقيقية (منظور رئيسي، زاوية مقابلة مصمتة، تفكيك 65%، قطع مقطعي 48%).
3. يركّبها في لوحة مراجعة 2×2 (1280×720 PNG) ويرسلها لنموذج الرؤية (Vision LLM) مع أخطاء الكونسول
   لاكتشاف التداخلات أو القطع العائمة أو ضعف التفاصيل وإصلاح كود window.TEARDOWN_BUILD تلقائيًا.
"""

from __future__ import annotations

import base64
import functools
import http.server
import io
import json
import os
import shutil
import socketserver
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple


_CAPTURE_MJS = r"""
import fs from 'fs';
import path from 'path';
import { createRequire } from 'module';

const pwPath = process.env.ALMOGHNI_PW_PATH;
const url = process.env.ALMOGHNI_URL;
const outDir = process.env.ALMOGHNI_OUT_DIR;

const req = createRequire(import.meta.url);
const { chromium } = req(pwPath);

const gpuArgs = process.platform === 'darwin'
  ? ['--use-gl=angle', '--use-angle=metal', '--enable-webgl', '--ignore-gpu-blocklist']
  : ['--use-gl=angle', '--enable-webgl', '--ignore-gpu-blocklist', '--no-sandbox'];

const launchOpts = { headless: true, args: gpuArgs };
if (process.env.ALMOGHNI_CHROMIUM_BIN) {
  launchOpts.executablePath = process.env.ALMOGHNI_CHROMIUM_BIN;
}
const browser = await chromium.launch(launchOpts);
const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });

const errors = [];
page.on('pageerror', (err) => errors.push(String(err && err.message ? err.message : err)));
page.on('console', (msg) => {
  if (msg.type() === 'error') errors.push(msg.text());
});

await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 20000 });
try {
  await page.waitForFunction(() => window.__TD_READY__ === true || !!window.__TD_ERROR__, null, { timeout: 12000 });
} catch (e) {
  errors.push('Timed out waiting for __TD_READY__');
}
const tdErr = await page.evaluate(() => window.__TD_ERROR__ || null);
if (tdErr && !errors.includes(tdErr)) errors.push(tdErr);
await page.waitForTimeout(220);

const info = await page.evaluate(() => {
  if (window.__TD_CONTROL__ && typeof window.__TD_CONTROL__.info === 'function') {
    return window.__TD_CONTROL__.info();
  }
  return { revision: null, hasGTAO: false, subsystems: 0, meshes: 0, initCam: [9, 5, 11], initTarget: [0, 0.3, 0] };
});

// اختبار تفاعلي سريع للأزرار والأوضاع (كما يفعل كلود كود في lsheet للتحقق من خلو التفاعل من الأخطاء)
let uiChecksPassed = true;
try {
  await page.evaluate(() => {
    const clickSel = (s) => { const el = document.querySelector(s); if (el) el.click(); };
    clickSel('[data-mode="solid"]');
    clickSel('[data-mode="xray"]');
    clickSel('[data-mode="cutaway"]');
    clickSel('#btnLabels');
    clickSel('#btnLabels');
    const subBtns = document.querySelectorAll('.td-sub-btn');
    if (subBtns.length > 1) subBtns[1].click();
    if (subBtns.length > 0) subBtns[0].click();
  });
} catch (uiErr) {
  uiChecksPassed = false;
  errors.push('UI interaction check failed: ' + String(uiErr));
}

const ic = Array.isArray(info.initCam) ? info.initCam : [9.2, 4.9, 11.4];
const it = Array.isArray(info.initTarget) ? info.initTarget : [0, 0.4, 0];

const shots = [
  { name: '01_hero.png', opts: { playing: false, time: 0.35, explode: 0, cut: 0, mode: 'cutaway', cam: ic, target: it, hideHud: false } },
  { name: '02_opposite.png', opts: { playing: false, time: 1.65, explode: 0, cut: 0, mode: 'solid', cam: [-ic[0] * 0.95, ic[1] * 0.85, ic[2] * 0.9], target: it, hideHud: true } },
  { name: '03_explode.png', opts: { playing: false, time: 0.75, explode: 0.65, cut: 0, mode: 'cutaway', cam: [ic[0] * 1.15, ic[1] * 1.15, ic[2] * 1.15], target: it, hideHud: true } },
  { name: '04_section.png', opts: { playing: false, time: 1.15, explode: 0, cut: 0.48, mode: 'solid', cam: [ic[0] * 0.78, ic[1] * 0.72, ic[2] * 0.92], target: it, hideHud: true } },
];

for (const s of shots) {
  await page.evaluate((o) => {
    if (window.__TD_CONTROL__ && typeof window.__TD_CONTROL__.setView === 'function') {
      window.__TD_CONTROL__.setView(o);
    }
  }, s.opts);
  await page.waitForTimeout(140);
  await page.screenshot({ path: path.join(outDir, s.name), type: 'png' });
}

await browser.close();
fs.writeFileSync(path.join(outDir, 'meta.json'), JSON.stringify({ info, errors, uiChecksPassed }, null, 2), 'utf8');
"""


def find_node_and_playwright(repo_root: Optional[Path] = None) -> Tuple[Optional[str], Optional[str]]:
    """البحث عن مسار Node.js ومكتبة Playwright المثبّتة محليًا."""
    node_bin = shutil.which("node")
    if not node_bin:
        for cand in (
            Path.home() / ".hermes" / "node" / "bin" / "node",
            Path("/opt/homebrew/bin/node"),
            Path("/usr/local/bin/node"),
        ):
            if cand.is_file():
                node_bin = str(cand)
                break
    if not node_bin:
        return None, None

    root = repo_root or Path(__file__).resolve().parent.parent
    pw_candidates = [
        Path.home() / ".claude" / "skills" / "teardown" / "node_modules" / "playwright",
        root / "web_ui" / "hyperframes_runtime" / "node_modules" / "playwright",
        root / "node_modules" / "playwright",
    ]
    for p in pw_candidates:
        if (p / "package.json").is_file():
            return node_bin, str(p)
    return node_bin, None


def _find_chromium_executable() -> Optional[str]:
    """البحث عن متصفح Chromium/Chrome محلي لتشغيل WebGL + GTAO في المراجعة البصرية."""
    ms_cache = Path.home() / "Library" / "Caches" / "ms-playwright"
    if ms_cache.is_dir():
        for pat in (
            "chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
            "chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium",
            "chromium_headless_shell-*/chrome-headless-shell-mac*/chrome-headless-shell",
        ):
            hits = sorted(ms_cache.glob(pat), reverse=True)
            for h in hits:
                if h.is_file():
                    return str(h)
    for sys_chrome in (
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
        Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
    ):
        if sys_chrome.is_file():
            return str(sys_chrome)
    return None


def validate_js_syntax_with_node(js_code: str) -> Tuple[bool, str]:
    """التحقق من سلامة صياغة JavaScript عبر node --check قبل قبول الكود المعدّل."""
    node_bin, _ = find_node_and_playwright()
    if not node_bin or not (js_code or "").strip():
        return True, ""
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as f:
            f.write(js_code)
            tmp_path = f.name
        try:
            res = subprocess.run(
                [node_bin, "--check", tmp_path],
                capture_output=True,
                text=True,
                timeout=8,
            )
            if res.returncode == 0:
                return True, ""
            return False, (res.stderr or res.stdout or "JS syntax error").strip()[:500]
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
    except Exception:
        return True, ""


def _stitch_contact_sheet(tile_paths: List[Tuple[str, Path]], out_path: Path) -> bytes:
    """دمج 4 لقطات في لوحة مراجعة 2×2 عالية الوضوح (1440×810 PNG) مع تسميات واضحة لكل زاوية."""
    from PIL import Image, ImageDraw

    tw, th = 720, 405
    sheet = Image.new("RGB", (tw * 2, th * 2), (240, 241, 244))
    draw = ImageDraw.Draw(sheet)
    positions = [(0, 0), (tw, 0), (0, th), (tw, th)]

    for idx, (label, p) in enumerate(tile_paths[:4]):
        if not p.is_file():
            continue
        with Image.open(p) as im:
            tile = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        ox, oy = positions[idx]
        sheet.paste(tile, (ox, oy))
        # شريط تسمية علوي واضح لكل زاوية
        draw.rectangle([ox + 8, oy + 8, ox + 245, oy + 32], fill=(22, 26, 30))
        draw.text((ox + 16, oy + 14), label, fill=(255, 255, 255))

    # خط فاصل خفيف بين البلاطات الأربع
    draw.line([(tw, 0), (tw, th * 2)], fill=(180, 185, 192), width=2)
    draw.line([(0, th), (tw * 2, th)], fill=(180, 185, 192), width=2)

    buf = io.BytesIO()
    sheet.save(buf, format="PNG", optimize=True)
    png_bytes = buf.getvalue()
    out_path.write_bytes(png_bytes)
    return png_bytes


def capture_teardown_review_sheet(
    html_content: str,
    static_dir: Path,
    save_sheet_to: Optional[Path] = None,
    timeout_sec: int = 35,
) -> Optional[Dict[str, Any]]:
    """تصوير 4 زوايا فعلية لمحاكي Teardown 3D في Chromium وإرجاع لوحة 2×2 PNG + تشخيص الكونسول."""
    node_bin, pw_path = find_node_and_playwright()
    if not node_bin or not pw_path:
        return None

    with tempfile.TemporaryDirectory(prefix="almoghni_td_rev_") as td:
        tmp = Path(td)
        (tmp / "index.html").write_text(html_content, encoding="utf-8")
        static_js_dir = tmp / "static" / "js"
        static_js_dir.mkdir(parents=True, exist_ok=True)
        src_three = Path(static_dir) / "js" / "three.min.js"
        if src_three.is_file():
            shutil.copy2(src_three, static_js_dir / "three.min.js")

        out_dir = tmp / "shots"
        out_dir.mkdir(parents=True, exist_ok=True)
        script_path = tmp / "capture.mjs"
        script_path.write_text(_CAPTURE_MJS, encoding="utf-8")

        class _QuietHandler(http.server.SimpleHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/favicon.ico":
                    self.send_response(204)
                    self.end_headers()
                    return
                super().do_GET()

            def log_message(self, format, *args):
                return

        handler = functools.partial(_QuietHandler, directory=str(tmp))
        httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
        port = httpd.server_address[1]
        srv_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        srv_thread.start()

        try:
            env = dict(os.environ)
            env["ALMOGHNI_PW_PATH"] = pw_path
            env["ALMOGHNI_URL"] = f"http://127.0.0.1:{port}/index.html"
            env["ALMOGHNI_OUT_DIR"] = str(out_dir)
            ms_pw_cache = Path.home() / "Library" / "Caches" / "ms-playwright"
            if ms_pw_cache.is_dir():
                env["PLAYWRIGHT_BROWSERS_PATH"] = str(ms_pw_cache)
            # إيجاد متصفح Chromium / Chrome المثبّت محليًا (لضمان العمل داخل التطبيق المجمّع أيضًا)
            chrome_bin = _find_chromium_executable()
            if chrome_bin:
                env["ALMOGHNI_CHROMIUM_BIN"] = chrome_bin

            res = subprocess.run(
                [node_bin, str(script_path)],
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
            if res.returncode != 0:
                return None

            meta_path = out_dir / "meta.json"
            meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
            tiles = [
                ("1: Hero 3/4 (Cutaway + HUD)", out_dir / "01_hero.png"),
                ("2: Opposite Angle (Solid)", out_dir / "02_opposite.png"),
                ("3: Exploded View (65%)", out_dir / "03_explode.png"),
                ("4: Section Cut (48%)", out_dir / "04_section.png"),
            ]
            if not any(p.is_file() for _, p in tiles):
                return None

            sheet_path = save_sheet_to or (out_dir / "review_sheet.png")
            png_bytes = _stitch_contact_sheet(tiles, sheet_path)
            b64 = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
            info = meta.get("info") or {}
            return {
                "sheet_data_uri": b64,
                "sheet_bytes_len": len(png_bytes),
                "console_errors": list(meta.get("errors") or []),
                "info": info,
                "mesh_count": int(info.get("meshes") or 0),
                "subsystem_count": int(info.get("subsystems") or 0),
                "has_gtao": bool(info.get("hasGTAO")),
                "three_revision": str(info.get("revision") or ""),
            }
        except Exception:
            return None
        finally:
            try:
                httpd.shutdown()
                httpd.server_close()
            except Exception:
                pass


def refine_teardown_3d_with_vision_sync(
    sima: Dict[str, Any],
    raw_out: str,
    rendered_html: str,
    *,
    title: str,
    source_text: str,
    user_note: str,
    static_dir: Path,
    call_llm_fn: Callable[[List[Dict[str, Any]]], str],
    render_fn: Callable[[Dict[str, Any], str, str], str],
    extract_js_fn: Callable[[str], str],
    max_rounds: int = 3,
) -> Tuple[str, str, Dict[str, Any]]:
    """
    حلقة المراجعة البصرية الذاتية متعددة الجولات (Playwright Vision Self-Review Loop — 3 جولات ذكية مع توقف مبكر):
    تلتقط 4 لقطات فعلية عالية الدقة من المحاكي (مع اختبار تفاعلي للأزرار ولحظتين زمنيتين) وتعرضها على نموذج الرؤية
    لتدقيق النسب والاتصال والتشريح الداخلي والمفاصل وإصلاح كود window.TEARDOWN_BUILD تدريجيًا كما في معمارية كلود كود.
    """
    review_info: Dict[str, Any] = {
        "reviewed": False,
        "rounds": 0,
        "improved": False,
        "approved_early": False,
        "mesh_count_before": 0,
        "mesh_count_after": 0,
        "console_errors_before": [],
        "console_errors_after": [],
    }
    cur_raw = raw_out
    cur_html = rendered_html
    cur_js = extract_js_fn(cur_raw)
    if not cur_js:
        return cur_raw, cur_html, review_info

    round_focus_map = {
        1: (
            "تركيز الجولة 1 (الكتلة والنسب والترابط وتأطير الكاميرا):\n"
            "- استبدل أي مكعبات أو أطباق بدائية في الكائنات الحية أو الأغطية المنحنية بمولّد `kit.G.loft(sections, { mod: kit.G.keels(...), color })` ذي ألوان الرؤوس التشريحية الحقيقية.\n"
            "- افحص اللقطة 3 (التفكيك 65%): هل هناك أي أجزاء متكدّسة عند `(0,0,0)` بسبب إلحاقها بـ `subId` بدل مفصلها `jPivot`؟ ألحق كل قطعة بمفصلها `THREE.Group`!\n"
            "- تأكّد من عدم وجود وجوه مقلوبة (inverted winding) ومن أن المجسّم كاملًا واضح في منتصف اللقطة 1 غير مقصوص."
        ),
        2: (
            "تركيز الجولة 2 (الكينماتيكا العكسية IK والتشريح الداخلي والواقعية المجهرية):\n"
            "- افحص تلامس الأرجل/القواعد مع الأرض (`floor_y`) باستخدام `kit.G.ik2(...)` كي لا يطفو طرف أو يغوص تحت الأرض، وافحص حركة المجسّم بين اللقطة 1 (`t=0.35`) واللقطة 2 (`t=1.65`).\n"
            "- افحص اللقطة 4 (القطع المقطعي 48%): هل تظهر الأعضاء الداخلية الحقيقية (قلب/غدد/عضلات/أمعاء أو مكابس/تروس/نوابض) بتفصيل واضح ومتمايز لونيًا؟ أضف ما ينقصها!"
        ),
        3: (
            "تركيز الجولة 3 (الصقل النهائي والتسميات وخلوّ التفاعل من العيوب):\n"
            "- راجع مواقع دبابيس `kit.hotspot` كي تشير إلى النقاط التشريحية/الميكانيكية الصحيحة بدقة دون تكدّس، وتأكّد من توازن الإضاءة والتباين وخلوّ الكونسول من أي أخطاء.\n"
            "- إذا كانت اللقطات الأربع ممتازة ومتقنة وخالية من أي خطأ بصري أو برمجي، أجب بكلمة `APPROVED_NO_CHANGES` فقط لإيقاف المراجعة فورًا."
        ),
    }

    total_rounds = max(1, min(4, int(max_rounds)))
    for rnd in range(1, total_rounds + 1):
        t0 = time.time()
        cap = capture_teardown_review_sheet(cur_html, static_dir=static_dir)
        if not cap or not cap.get("sheet_data_uri"):
            break
        review_info["reviewed"] = True
        if rnd == 1:
            review_info["mesh_count_before"] = cap.get("mesh_count", 0)
            review_info["console_errors_before"] = cap.get("console_errors", [])

        err_summary = (
            "أخطاء JavaScript/WebGL المرصودة في المتصفح:\n- " + "\n- ".join(cap["console_errors"][:6])
            if cap.get("console_errors")
            else "لا توجد أخطاء JS/WebGL في المتصفح."
        )
        box_info = (cap.get("info") or {}).get("box") or {}
        box_txt = (
            f"صندوق الإحاطة الفعلي (Box3): أبعاد {box_info.get('size')} · نصف القطر {box_info.get('radius')} · مسافة التأطير المثلى {box_info.get('fitDist')}"
            if box_info
            else ""
        )
        focus_txt = round_focus_map.get(rnd, round_focus_map[3])
        early_stop_note = (
            "\n- إذا وجدتَ المجسّم متقنًا بنسبة عالية جدًا وخاليًا من الأخطاء والتداخلات (مثل جودة معارض التشريح والـ CAD) يمكنك الرد بكلمة `APPROVED_NO_CHANGES` فقط."
            if (rnd >= 2 and not cap.get("console_errors"))
            else ""
        )

        critique_prompt = (
            f"جولة المراجعة البصرية {rnd}/{total_rounds} — انظر بعينيك إلى لوحة المراجعة عالية الدقة (4 زوايا حقيقية من المتصفح لمجسّم «{title}» بعد تشغيل Three.js r{cap.get('three_revision')} + GTAO):\n"
            f"- عدد القطع المبنية حاليًا: {cap.get('mesh_count', 0)} قطعة، وعدد الأنظمة الفرعية: {cap.get('subsystem_count', 0)}.\n"
            + (f"- {box_txt}\n" if box_txt else "")
            + f"- {err_summary}\n\n"
            + f"### {focus_txt}\n\n"
            "### قائمة المراجعة البصرية الهندسية الصارمة (وفق معيار elvarofficial/teardown):\n"
            "1. **الاتصال والمفاصل (الأهم!):** افحص إن كانت أي قطعة عائمة أو متكدسة عند نقطة الأصل `(0,0,0)` (خطأ شائع: إلحاق قطع المفصل بـ `kit.add(subId, ...)` بدل إلحاقها بمجموعة المفصل `kit.add(jPivot, ...)`!). ألحق كل قطعة مفصلية بمفصلها `THREE.Group` وأصلح الإحداثيات والأبعاد فورًا حتى يتصل كل طرف وذيل وذراع ومكبس بمفصله بدقة تامة.\n"
            "2. **الواقعية وكثافة التفاصيل (CAD / Anatomical Quality):** ارفع مستوى الواقعية والتفاصيل الدقيقة بشكل ملموس مستغلًا `kit.G.loft(sections, { mod: kit.G.keels(...), color })` للأجسام العضوية والدروع ذات التدرج اللوني، و`kit.G.ik2(...)` لثبات الأرجل على الأرض، و`extrude`/`bevelBox`/`boltCircle`/`tube`/`taperedTube`/`helix`/`gear`/`lathe` للآلات والأعضاء الداخلية حتى يبدو المجسّم حقيقيًا كصور الكتالوج الهندسي والتشريحي.\n"
            "3. **التأطير والكاميرا:** تأكّد أن المجسّم يملأ 62–72% من منتصف الشاشة في اللقطة 1 دون أن يُقصّ أو يختبئ خلف اللوحات الجانبية، وأن التوزيع في اللقطة 3 (التفكيك 65%) منظم وواضح.\n"
            "4. **سلامة الكود:** أخرج **الكود الكامل المحسّن فقط** يبدأ بـ `window.TEARDOWN_BUILD = function(THREE, kit) {` وينتهي بـ `};` بلا أي شرح نصي قبله أو بعده وبلا `fetch`/`eval`/`document.cookie`."
            + early_stop_note
            + "\n\n"
            + (f"ملاحظة الباحث الأصلية: {user_note}\n" if user_note else "")
            + f"مقتطف من البحث الأصلي للاستيثاق من الأسماء والأجزاء:\n{source_text[:4500]}\n\n"
            + f"الكود الحالي المطلوب تحسينه وإصلاح عيوبه البصرية:\n```javascript\n{cur_js[:28000]}\n```"
        )

        messages = [
            {
                "role": "system",
                "content": (
                    "أنت مهندس CAD وفنان تشريح 3D بصري صارم (معيار elvarofficial/teardown). "
                    "تفحص اللقطات الأربع المصوَّرة من المتصفح بدقة وتُعيد كتابة دالة `window.TEARDOWN_BUILD = function(THREE, kit) { ... };` "
                    "كاملةً ومحسّنة هندسيًا وبصريًا دون أي نص خارجي (أو تجيب بـ `APPROVED_NO_CHANGES` فقط إن لم يبقَ أي عيب بصري أو برمجي)."
                ),
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": critique_prompt},
                    {"type": "image_url", "image_url": {"url": cap["sheet_data_uri"]}},
                ],
            },
        ]

        try:
            refined_raw = call_llm_fn(messages)
        except Exception:
            break

        if "APPROVED_NO_CHANGES" in (refined_raw or "") and not cap.get("console_errors"):
            review_info["approved_early"] = True
            print(f"✅ [Teardown 3D Vision Review] اعتماد مبكر في الجولة {rnd} (0 أخطاء · {cap.get('mesh_count', 0)} قطعة)", flush=True)
            break

        refined_js = extract_js_fn(refined_raw)
        if not refined_js:
            break
        ok_syn, _syn_err = validate_js_syntax_with_node(refined_js)
        if not ok_syn:
            break

        refined_html = render_fn(sima, refined_raw, title)
        cap_after = capture_teardown_review_sheet(refined_html, static_dir=static_dir)
        # لا نقبل النسخة المحسّنة إذا أدخلت أخطاء runtime جديدة أو أفرغت المشهد
        if cap_after:
            if cap_after.get("mesh_count", 0) < 5:
                break
            if cap_after.get("console_errors") and not cap.get("console_errors"):
                break
            review_info["mesh_count_after"] = cap_after.get("mesh_count", 0)
            review_info["console_errors_after"] = cap_after.get("console_errors", [])

        cur_raw = refined_raw
        cur_html = refined_html
        cur_js = refined_js
        review_info["rounds"] = rnd
        review_info["improved"] = True
        print(
            f"🔍 [Teardown 3D Vision Review] جولة {rnd}/{total_rounds}: {cap.get('mesh_count', 0)} ← {review_info['mesh_count_after'] or '?'} قطعة 3D في {round(time.time() - t0, 1)}ث",
            flush=True,
        )

    return cur_raw, cur_html, review_info
