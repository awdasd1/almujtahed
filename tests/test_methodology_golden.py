# -*- coding: utf-8 -*-
"""حالات ذهبية لمنهجية ضبط المغني (docs/13-منهجية-الضبط.md).

ثابتة بلا نماذج ولا شبكة. كل حالة من خطأ وقع في بحث فعلي:
أي تعديل يكسر واحدة منها يُرَدّ ولو حسّن موضعًا آخر.
التشغيل: .venv/bin/python -m unittest discover -s tests -v
"""
import html
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("ALMOGHNI_DISABLE_REMOTE_SHAMELA", "1")
sys.path.insert(0, os.path.join(ROOT, "web_ui"))

import server  # noqa: E402


def stamps(fragment):
    out = []
    for m in re.finditer(r'<span class="cit-src"([^>]*)>', fragment or ""):
        attrs = {mm.group(1).lower(): html.unescape(mm.group(2))
                 for mm in re.finditer(r'data-([a-z-]+)="([^"]*)"', m.group(1), re.I)}
        out.append(attrs)
    return out


def stamped(fragment, part, page):
    return [s for s in stamps(fragment)
            if str(s.get("part")) == str(part) and str(s.get("page")) == str(page)]


class CitationIdentityTests(unittest.TestCase):
    """يُذكر كتاب فتكون إحالته له وحده: لا قريب بالاسم ولا عام بلا مقيّد."""

    def assert_book(self, fragment, part, page, must, must_not=()):
        rows = stamped(fragment, part, page)
        self.assertTrue(rows, f"لا ختم عند ({part}-{page}) في: {fragment[:200]}")
        for row in rows:
            title = row.get("book") or ""
            self.assertTrue(any(w in title for w in must),
                            f"الكتاب المختوم «{title}» ليس المذكور {must}")
            for bad in must_not:
                self.assertNotIn(bad, title,
                                 f"الكتاب المختوم «{title}» يحمل المحظور «{bad}»")
        return rows

    def test_abu_yaala_is_not_musnad_muallal_nor_ahmad(self):
        out, _ = server.enrich_unstamped_citations(
            "انظر: مسند أبي يعلى لأبو يعلى الموصلي (1-309). "
            "أخرجه أبو يعلى في المسند، (1-309)")
        self.assert_book(out, 1, 309, must=("أبي يعلى", "ابي يعلى"),
                         must_not=("المصنف المعلل", "أحمد"))

    def test_bazzar_is_not_hakim(self):
        out, _ = server.enrich_unstamped_citations(
            "أخرجه البزار في المسند، (2-205)")
        self.assert_book(out, 2, 205, must=("البزار", "البحر الزخار"),
                         must_not=("الحاكم", "المستدرك"))

    def test_hakim_is_not_bazzar(self):
        out, _ = server.enrich_unstamped_citations(
            "أخرجه الحاكم في المستدرك، (5-574)")
        self.assert_book(out, 5, 574, must=("المستدرك",),
                         must_not=("البزار", "البحر الزخار"))

    def test_ahmad_stays_ahmad(self):
        out, _ = server.enrich_unstamped_citations(
            "انظر: مسند أحمد لأحمد بن حنبل (2-128). "
            "أخرجه أحمد في المسند حديث رقم (724)، (2-128)")
        self.assert_book(out, 2, 128, must=("أحمد",),
                         must_not=("يعلى",))

    def test_tabarani_awsat_is_not_kabir(self):
        out, _ = server.enrich_unstamped_citations(
            "انظر: المعجم الأوسط للطبراني (4-181). "
            "أخرجه الطبراني في المعجم الأوسط، حديث رقم (3917)، (4-181)")
        self.assert_book(out, 4, 181, must=("الأوسط",),
                         must_not=("الكبير",))

    def test_tabarani_kabir_stays_kabir(self):
        out, _ = server.enrich_unstamped_citations(
            "انظر: المعجم الكبير للطبراني (18-170). "
            "أخرجه الطبراني في المعجم الكبير، حديث رقم (381)، (18-170)")
        self.assert_book(out, 18, 170, must=("الكبير",),
                         must_not=("الأوسط",))

    def test_ibn_abi_shayba_musannaf_is_not_musnad(self):
        out, _ = server.enrich_unstamped_citations(
            "انظر: المصنف - ابن أبي شيبة (18-546). "
            "أخرجه ابن أبي شيبة في المصنف، حديث رقم (35972)، (18-546)")
        rows = self.assert_book(out, 18, 546, must=("ابن أبي شيبة",))
        for row in rows:
            self.assertIn("المصنف", row.get("book") or "")

    def test_realign_fixes_stamp_that_contradicts_named_book(self):
        wrong = (
            'انظر: <span class="cit-src" data-book="مسند أبي يعلى - ت حسين أسد" '
            'data-rel-path="x" data-book-id="4593" data-part="1" data-page="309" '
            'data-quote="">مسند أبي يعلى لأبو يعلى الموصلي (1-309)</span>. '
            'أخرجه أبو يعلى في المسند، '
            '<span class="cit-src" data-book="المسند المصنف المعلل" '
            'data-rel-path="y" data-book-id="5251" data-part="1" data-page="309" '
            'data-quote="">(1-309)</span>')
        fixed = server._realign_citation_stamps(wrong)
        rows = stamped(fixed, 1, 309)
        self.assertTrue(rows)
        for row in rows:
            self.assertIn("يعلى", row.get("book") or "")
            self.assertEqual(str(row.get("book-id")), "4593")


class RealignBoundaryTests(unittest.TestCase):
    """إعادة الربط لا تعبر حاشية ولا تقرأ نص اقتباس مخفيًا (خطأ بحث ٠٠:٣٣)."""

    RAW = """<p>قال الحسن: لا طاعة لمخلوق في معصية الخالق<sup><small>(٩)</small></sup> وقال الدارقطني كلاما<sup><small>(١٠)</small></sup></p>
<ol>
<li id="fn9"><sup><small>(٩)</small></sup> ينظر: المصنف - ابن أبي شيبة (18-546).</li>
<li id="fn10"><sup><small>(١٠)</small></sup> ينظر: (5-155).</li>
<li id="fn29"><sup><small>(٢٩)</small></sup> انظر: العلل الواردة في الأحاديث النبوية للدارقطني (5-155).</li>
<li id="fn39"><sup><small>(٣٩)</small></sup> انظر: التمهيد - ابن عبد البر (23-277)؛ والتمهيد - ابن عبد البر (23-278).</li>
</ol>"""

    def pipeline(self):
        s1 = server.stamp_citation_sources(self.RAW, [])
        s2, _ = server.enrich_unstamped_citations(s1)
        s3, _stats = server._documentation_gate(s2, [], api_key="")
        return server._realign_citation_stamps(s3)

    def test_named_stamp_survives_previous_footnotes(self):
        out = self.pipeline()
        rows = stamped(out, 5, 155)
        self.assertTrue(rows, "ختم العلل (5-155) غائب")
        for row in rows:
            self.assertIn("الدارقطني", row.get("book") or "")
            self.assertNotIn("ابن أبي شيبة", row.get("book") or "")
        rows39 = stamped(out, 23, 277)
        self.assertTrue(rows39, "ختم التمهيد (23-277) غائب")
        for row in rows39:
            self.assertIn("التمهيد", row.get("book") or "")
            self.assertNotIn("أحمد", row.get("book") or "")

    def test_bare_locator_gets_no_guessed_book(self):
        out = self.pipeline()
        # الحاشية ١٠ موضع عارٍ بلا اسم كتاب: لا يبقى لها ختم بكتاب مخمَّن
        self.assertNotIn('id="fn10"', out)


class ImpossibleLocatorTests(unittest.TestCase):
    """موضع مستحيل في كتابه لا يُختم ولو حلّه الحلّال ضبابيًا.

    حادثة بحث ٠٠:٥٨: كتاب «جولة في كتابي (الأغاني) و(السيف اليماني)»
    لمحمد المجذوب — مقالات أدبية من مجلة، ٤٥٢ صفحة بلا أجزاء في
    المكتبة (صفحاته ٤١٧-٤٥٢) — خُتم بمواضع (36-281) و(1-454) و(5-161)
    لأن حارس الجزء كان يمرّر كل شيء إذا كان عدد المجلدات صفرًا/مجهولًا،
    ولا فحص أصلًا أن الصفحة موجودة في الكتاب."""

    def test_part_plausible_partless_and_bounds(self):
        self.assertFalse(server._part_plausible({"volumes": 0}, "5"))
        self.assertFalse(server._part_plausible({"volumes": 0}, "36"))
        self.assertTrue(server._part_plausible({"volumes": 0}, "1"))
        self.assertFalse(server._part_plausible({"volumes": 8}, "36"))
        self.assertTrue(server._part_plausible({"volumes": 8}, "9"))
        self.assertTrue(server._part_plausible({}, "36"))

    def test_majzoub_never_stamped_at_impossible_locators(self):
        out, _ = server.enrich_unstamped_citations(
            "انظر: جولة في كتابي (الأغاني) و (السيف اليماني) لمحمد المجذوب (5-161). "
            "وانظر: جولة في كتابي (الأغاني) و (السيف اليماني) لمحمد المجذوب (1-454).")
        for row in stamps(out):
            self.assertNotEqual(str(row.get("book-id")), "3707",
                                "خُتم كتاب المجذوب بموضع مستحيل فيه")

    def test_validator_downgrades_impossible_keeps_possible(self):
        text = (
            'انظر: <span class="cit-src" data-book="جولة في كتابي (الأغاني) و (السيف اليماني)" '
            'data-rel-path="32__الأدب/3707__x" data-book-id="3707" data-part="36" data-page="281" '
            'data-quote="">جولة في كتابي (الأغاني) و (السيف اليماني) لمحمد المجذوب (36-281)</span>. '
            'وانظر: <span class="cit-src" data-book="صحيح البخاري - ط السلطانية" '
            'data-rel-path="06__كتب-السنة/1458__x" data-book-id="1458" data-part="9" data-page="63" '
            'data-quote="">صحيح البخاري (9-63)</span>.')
        out = server._validate_citation_stamps(text)
        for row in stamps(out):
            self.assertNotEqual(str(row.get("book-id")), "3707")
        rows = stamped(out, 9, 63)
        self.assertTrue(rows and str(rows[0].get("book-id")) == "1458",
                        "ختم البخاري الصحيح يجب أن يبقى")


class GenericPhraseTests(unittest.TestCase):
    """عبارة عامة ليست اسم كتاب: لا تُحلّ ضبابيًا إلى كتاب يشاركها لفظًا.

    من فحص فعلي: «في الكبير» خُتمت الحاوي الكبير، و«في الشرح» الشرح
    الكبير على المقنع، و«في الرياض» الرياض النضرة، و«في الصحيحين»
    المستدرك على الصحيحين — مواضع ممكنة فيزيائيًا فلا يكفي حارس
    الاستحالة؛ الرفض هنا عند الحلّ نفسه، ويبقى ⚠ على ذمة النموذج."""

    GENERIC = ("في الكبير", "في الشرح", "في التفسير", "في الفتاوى",
               "في الرياض", "في الصحيحين", "في الجامع", "في التاريخ",
               "في الطبقات", "في الأوسط", "الشرح", "الكبير")

    def test_generic_phrases_get_no_stamp(self):
        for phrase in self.GENERIC:
            out, _ = server.enrich_unstamped_citations(
                f"انظر: {phrase} (3-100).")
            self.assertEqual(stamps(out), [],
                             f"العبارة العامة «{phrase}» خُتمت كتابًا")

    def test_distinctive_titles_still_stamp(self):
        cases = [
            ("انظر: المجموع للنووي (3-100).", "المجموع"),
            ("انظر: المغني لابن قدامة (3-100).", "المغني"),
            ("انظر: السنن الكبرى للبيهقي (3-100).", "السنن الكبرى"),
            ("انظر: تفسير ابن كثير (3-100).", "تفسير ابن كثير"),
            ("انظر: فتح الباري لابن حجر (13-242).", "فتح الباري"),
        ]
        for text, must in cases:
            out, _ = server.enrich_unstamped_citations(text)
            rows = stamps(out)
            self.assertTrue(rows, f"لا ختم في: {text}")
            self.assertIn(must, rows[0].get("book") or "")


class RuntimeLensTests(unittest.TestCase):
    """قاطع الاكتفاء لمحادثة بلا فريق فقط، والفريق لا يُتجاوز."""

    QUERY = "تخريج حديث إنما الأعمال بالنيات مختصر موثق دون الدخول في العلل المطولة"
    PROFILE = {"discipline": "حديث", "length": "مختصر"}

    def test_sufficiency_never_with_team(self):
        lens = server._research_runtime_lens(
            self.PROFILE, query=self.QUERY,
            agents=[{"name": "وكيل عزو المصادر", "desc": "تخريج"}])
        self.assertFalse(lens["sufficiency_eligible"])

    def test_sufficiency_in_concise_hadith_chat_without_team(self):
        lens = server._research_runtime_lens(
            self.PROFILE, query=self.QUERY, agents=None)
        self.assertTrue(lens["sufficiency_eligible"])

    def test_negated_depth_is_not_depth(self):
        self.assertFalse(server._named_hadith_needs_depth(self.QUERY))

    def test_requested_depth_is_depth(self):
        self.assertTrue(server._named_hadith_needs_depth(
            "تخريج حديث إنما الأعمال بالنيات مع دراسة العلل والطرق والمتابعات"))

    def test_named_matn_recognized_and_topic_word_is_not_matn(self):
        self.assertIn("إنما الأعمال بالنيات",
                      server._named_hadith_matn("حديث إنما الأعمال بالنيات") or "")
        self.assertIsNone(server._named_hadith_matn("حديث النية"))


class WorkspacePendingFlagTests(unittest.TestCase):
    """طلب تغيير المجلد يفرض سؤال المستخدم عند الإقلاع التالي حتى لو
    وُجدت قاعدة مؤقتة مزروعة في مجلد التشغيل."""

    def test_pending_flag_forces_question(self):
        import pathlib
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            flag = root / "workspace-pending.flag"
            orig_flag = server._WORKSPACE_PENDING_FLAG
            orig_pointer = server._WORKSPACE_POINTER
            orig_legacy = server._legacy_data_exists
            try:
                server._WORKSPACE_PENDING_FLAG = flag
                server._WORKSPACE_POINTER = root / "workspace.json"
                server._legacy_data_exists = lambda: True
                flag.write_text("1", encoding="utf-8")
                path, from_ptr = server._workspace_decision()
                self.assertIsNone(path)
                self.assertFalse(from_ptr)
                flag.unlink()
                path, from_ptr = server._workspace_decision()
                self.assertEqual(path, server.BASE_DIR)
            finally:
                server._WORKSPACE_PENDING_FLAG = orig_flag
                server._WORKSPACE_POINTER = orig_pointer
                server._legacy_data_exists = orig_legacy


class WorkspaceBootIdTests(unittest.TestCase):
    """حالة مساحة العمل تحمل بصمة إقلاع العملية حتى لا تقرأ الواجهة
    جاهزية خادم قديم يموت أثناء إعادة التشغيل بعد حفظ المجلد."""

    def test_status_has_boot_id(self):
        import asyncio
        from starlette.requests import Request
        req = Request({"type": "http", "method": "GET",
                       "path": "/api/workspace/status", "headers": []})
        out = asyncio.run(server.workspace_status(req))
        self.assertTrue(out.get("boot"))


class WorkspacePickConfirmTests(unittest.TestCase):
    """اختيار مجلد الحفظ لا يحفظ ولا ينشئ شيئًا وحده؛ الحفظ بضغطة
    «حفظ المجلد» تأكيدًا فقط."""

    def test_pick_returns_path_without_saving(self):
        import asyncio
        from starlette.requests import Request
        calls = {"set": 0}
        orig_pick = server._native_pick_folder
        orig_set = server._set_workspace
        orig_admin = server.require_admin
        try:
            server.require_admin = lambda req: "admin"
            server._native_pick_folder = lambda: "/tmp/picked/folder"
            server._set_workspace = lambda p: calls.__setitem__(
                "set", calls["set"] + 1) or {}
            req = Request({"type": "http", "method": "POST",
                           "path": "/api/workspace/pick", "headers": []})
            out = asyncio.run(server.workspace_pick(req))
            self.assertEqual(out["path"], "/tmp/picked/folder")
            self.assertEqual(calls["set"], 0,
                             "الاختيار وحده نفّذ حفظًا قبل تأكيد المستخدم")
        finally:
            server._native_pick_folder = orig_pick
            server._set_workspace = orig_set
            server.require_admin = orig_admin


class SupervisorRestartContractTests(unittest.TestCase):
    """إعادة تشغيل ويندوز بيد المشرف لا بتوليد ذاتي: الخادم يخرج برمز
    إعادة التشغيل وlaunch.ps1 يعيد إقلاعه عبر start_local كاملًا.
    التوليد المنفصل السابق ([pythonw, server.py] بلا مجارٍ إخراج)
    كان يموت عند أول طباعة بصمت فيتوقف السيرفر نهائيًا."""

    def test_windows_restart_exits_with_supervisor_code(self):
        import os
        import sys
        from unittest import mock
        captured = []

        class FakeTimer:
            def __init__(self, interval, fn):
                self.fn = fn

            def start(self):
                self.fn()

        def no_spawn(*a, **k):
            raise AssertionError("توليد ذاتي ممنوع: الإعادة بيد المشرف")

        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch.object(server.threading, "Timer", FakeTimer), \
                mock.patch.object(os, "_exit",
                                  side_effect=lambda c: captured.append(c)), \
                mock.patch("subprocess.Popen", no_spawn):
            server._restart_self()
        self.assertEqual(captured, [server._RESTART_EXIT_CODE])

    def test_launcher_loop_uses_same_code(self):
        import pathlib
        root = pathlib.Path(server.__file__).resolve().parent.parent
        ps1 = (root / "windows" / "launch.ps1").read_text(encoding="utf-8")
        self.assertIn(f"$restartCode = {server._RESTART_EXIT_CODE}", ps1)
        self.assertIn("while ($true)", ps1)
        src = pathlib.Path(server.__file__).read_text(encoding="utf-8")
        self.assertNotIn("Popen([sys.executable] + sys.argv", src)

    def test_workspace_pick_prefers_host_bridge(self):
        import pathlib
        root = pathlib.Path(server.__file__).resolve().parent.parent
        js = (root / "web_ui" / "static" / "js" / "app.js").read_text(
            encoding="utf-8")
        self.assertIn("_pickFolderViaHost", js)
        self.assertIn("almoghniFolder", js)
        self.assertLess(js.index("await _pickFolderViaHost"),
                        js.index("fetch('/api/workspace/pick'"))


class WorkspaceRestartPatienceTests(unittest.TestCase):
    """إعادة إقلاع بعد حفظ المجلد قد تطول دقائق (استيراد + إحماء جسر):
    الواجهة تصبر وتطارد الخادم الجديد ولا تستسلم بتحميل في الفراغ ولا
    برسالة خطأ إنجليزية خام، والمشرف يعيد الإقلاع سريعًا بلا تعداد."""

    def test_frontend_waits_minutes_not_seconds(self):
        import pathlib
        root = pathlib.Path(server.__file__).resolve().parent.parent
        js = (root / "web_ui" / "static" / "js" / "app.js").read_text(
            encoding="utf-8")
        self.assertIn("i < 240", js)
        self.assertIn("_watchWorkspaceGate", js)
        self.assertIn("تعذّر الاتصال بخادم المغني", js)
        # ضياع رد الحفظ نفسه يُطارد ولا يُحكم عليه بالفشل فورًا
        self.assertIn("await _workspaceSaved({ path })", js)

    def test_supervisor_relaunch_is_fast(self):
        import pathlib
        root = pathlib.Path(server.__file__).resolve().parent.parent
        ps1 = (root / "windows" / "launch.ps1").read_text(encoding="utf-8")
        start = (root / "start_local.py").read_text(encoding="utf-8")
        self.assertIn("ALMOGHNI_FAST_RESTART", ps1)
        self.assertIn('os.environ.get("ALMOGHNI_FAST_RESTART")', start)
        self.assertIn("ALMOGHNI_T0", start)


class GpuProbeCacheTests(unittest.TestCase):
    """فحص كرت الشاشة/المحركات يُحسب مرة واحدة في عمر العملية؛ تكراره
    عند كل طلب موارد خنق خادم ويندوز عشرات الثواني لكل طلب."""

    def test_engine_probe_cached(self):
        server._GPU_ENGINE_CACHE.clear()
        first = server._engine_can_use_gpu()
        self.assertIn("engine", server._GPU_ENGINE_CACHE)
        self.assertEqual(server._engine_can_use_gpu(), first)


class WorkspaceAndArchiveTests(unittest.TestCase):
    """مجلد الحفظ الآمن يُنشأ بمجلداته الفرعية الثمانية، والأرشفة
    تشمل المخطوطات والقراءة والتحليل، وبذور النسخة المشحونة خام."""

    def test_workspace_folders_created(self):
        import pathlib
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            server._ensure_workspace_folders(pathlib.Path(td))
            for name in ("المحادثات", "المشاريع", "الأدوات", "الوكلاء",
                         "المخطوطات", "القراءة والتحليل", "الأرشفة",
                         "صور النشر", "uploads"):
                self.assertTrue((pathlib.Path(td) / name).is_dir(), name)

    def test_archive_scopes_include_manuscripts_reading(self):
        scopes = server._normalize_archive_scopes(
            server.ArchiveCreateRequest(scopes=["manuscripts", "reading"]))
        self.assertEqual(scopes, ["manuscripts", "reading"])
        self.assertIn("المخطوطات", server._label_for_scopes(scopes))

    def test_shipped_seeds_are_raw(self):
        import json as _json
        import pathlib
        base = pathlib.Path(server.__file__).parent
        for name in ("default_chats.json", "default_projects.json",
                     "default_agent_groups.json"):
            self.assertEqual(_json.loads((base / name).read_text(
                encoding="utf-8")), [], name)
        seed = _json.loads((base / "static" / "default_settings.json")
                           .read_text(encoding="utf-8"))
        themes = {t.get("name") for t in seed.get("savedVisualThemes") or []}
        self.assertIn("الافتراضي", themes)
        self.assertFalse(any(seed.get("providers", {}).values()))


class ExternalArchiveRestoreTests(unittest.TestCase):
    """استرجاع نسخة مؤرشفة من أي مجلد خارجي: فحص يقرأ وصفها ويرفض
    المجلدات الغريبة، واسترجاع يستخدم منطق الأرشيف الداخلي نفسه."""

    def _make_archive(self, root):
        import json as _json
        import pathlib
        folder = pathlib.Path(root) / "archive_20260101_120000"
        folder.mkdir(parents=True)
        (folder / "manifest.json").write_text(_json.dumps({
            "owner_id": server.ADMIN_OWNER_ID,
            "scopes": ["projects"],
            "counts": {"projects": 2},
            "note": "نسخة تجريبية",
            "created_at": "2026-01-01 12:00",
        }), encoding="utf-8")
        (folder / "projects_data.json").write_text(
            _json.dumps([{"id": "p1"}, {"id": "p2"}]), encoding="utf-8")
        return folder

    def test_inspect_and_restore_from_any_folder(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            folder = self._make_archive(td)
            info = server._inspect_archive_dir(str(folder))
            self.assertEqual(info["note"], "نسخة تجريبية")
            self.assertEqual(info["scopes"], ["projects"])
            self.assertIn("2 مشروع", info["summary"])

            saved = {}
            orig_status = server._book_index_status
            orig_assert = server._assert_book_index_stable
            orig_save = server.save_stored_projects
            try:
                server._book_index_status = lambda: {"books": 5}
                server._assert_book_index_stable = lambda b: {"books": 5}
                server.save_stored_projects = lambda items, owner: \
                    saved.update(items=items, owner=owner)
                out = server._restore_archive_dir(str(folder), "admin")
            finally:
                server._book_index_status = orig_status
                server._assert_book_index_stable = orig_assert
                server.save_stored_projects = orig_save
            self.assertTrue(out["restored_projects"])
            self.assertEqual(len(saved["items"]), 2)

    def test_inspect_rejects_foreign_folder(self):
        import tempfile
        from fastapi import HTTPException
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(HTTPException):
                server._inspect_archive_dir(td)

    def test_endpoints_and_ui_exist(self):
        import pathlib
        root = pathlib.Path(server.__file__).resolve().parent.parent
        src = pathlib.Path(server.__file__).read_text(encoding="utf-8")
        self.assertIn("/api/archives/restore-path/preview", src)
        self.assertIn("/api/archives/restore-path", src)
        js = (root / "web_ui" / "static" / "js" / "archive.js").read_text(
            encoding="utf-8")
        self.assertIn("restoreExternalArchive", js)
        html = (root / "web_ui" / "templates" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn("externalArchivePath", html)


class WorkspaceMirrorTests(unittest.TestCase):
    """المرآة المقروءة: ملفات بشرية من الأعمال داخل المجلدات المسماة،
    تُحدَّث وتُحذف المستهلَكة، ولا تمسّ ملفًا وضعه المستخدم بيده."""

    def test_mirror_writes_readable_files(self):
        import pathlib
        import tempfile

        class FakeConn:
            def execute(self, *a):
                return iter([])

            def close(self):
                pass

        chat = {"id": "chat123456", "title": "بحث في السهو",
                "createdAt": "2026-01-01",
                "messages": [{"role": "user", "content": "سؤالي"},
                             {"role": "assistant", "content": "الجواب"}]}
        proj = {"id": "proj123456", "name": "مشروع الفقه",
                "query": "سؤال المشروع"}
        tool = {"id": "tool123456", "name": "أداة تجريبية",
                "python_code": "print('x')"}
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "ws"
            root.mkdir()
            uploads = pathlib.Path(td) / "uploads"
            design = uploads / "admin" / "designs"
            design.mkdir(parents=True)
            (design / "a.png").write_bytes(b"\x89PNG")
            saved = {}
            names = ("_WORKSPACE_FROM_POINTER", "_ensure_app_memory",
                     "_read_chat_sessions", "load_stored_projects",
                     "load_stored_agent_groups", "load_stored_tools",
                     "_load_owned_list", "_rd_load_bundle",
                     "UPLOADS_BUCKET_DIR")
            for name in names:
                saved[name] = getattr(server, name)
            try:
                server._WORKSPACE_FROM_POINTER = root
                server._ensure_app_memory = lambda: FakeConn()
                server._read_chat_sessions = lambda c, o: [chat]
                server.load_stored_projects = lambda o: [proj]
                server.load_stored_agent_groups = lambda o: []
                server.load_stored_tools = lambda o: [tool]
                server._load_owned_list = lambda o, k: []
                server._rd_load_bundle = lambda o: {
                    "projects": [], "assistants": [], "readers": []}
                server.UPLOADS_BUCKET_DIR = uploads
                out = server._sync_workspace_mirror()
                self.assertTrue(out["enabled"], out)
                chat_files = list((root / "المحادثات").glob("*.md"))
                self.assertEqual(len(chat_files), 1)
                text = chat_files[0].read_text(encoding="utf-8")
                self.assertIn("## أنت", text)
                self.assertIn("الجواب", text)
                self.assertTrue(
                    list((root / "المشاريع").glob("*.md")))
                self.assertTrue(
                    (root / "صور النشر" / "a.png").exists())
                # ملف المستخدم الأجنبي يبقى، والمحادثة المحذوفة تُزال
                mine = root / "المحادثات" / "ملفي الخاص.txt"
                mine.write_text("لي", encoding="utf-8")
                server._read_chat_sessions = lambda c, o: []
                server._sync_workspace_mirror()
                self.assertTrue(mine.exists())
                self.assertEqual(
                    list((root / "المحادثات").glob("*.md")), [])
            finally:
                for name, value in saved.items():
                    setattr(server, name, value)

    def test_mirror_endpoints_and_ui_exist(self):
        import pathlib
        root = pathlib.Path(server.__file__).resolve().parent.parent
        src = pathlib.Path(server.__file__).read_text(encoding="utf-8")
        self.assertIn("/api/workspace/mirror", src)
        js = (root / "web_ui" / "static" / "js" / "archive.js").read_text(
            encoding="utf-8")
        self.assertIn("syncWorkspaceMirror", js)
        html = (root / "web_ui" / "templates" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn("mirrorStatus", html)


class VirtualBookTests(unittest.TestCase):
    """كتب افتراضية: فتح كتاب غير مستخرج يبني فهرس مواضع فقط من قاعدة
    كتاب الشاملة ويجلب الصفحة عبر الجسر — لا استخراج نصوص بالجملة."""

    def test_fetch_pages_empty_is_free(self):
        import shamela_search
        self.assertEqual(shamela_search.fetch_pages(1, []),
                         {"status": "ok", "pages": {}})

    def test_virtual_index_from_page_table(self):
        import pathlib
        import tempfile
        import shamela_search
        rel = "اختبار/1__كتاب افتراضي"
        saved = {}
        for name in ("_their_id_for_book", "_virtual_book_dir",
                     "_book_meta_for_rel"):
            saved[name] = getattr(server, name)
        orig_table = shamela_search._page_table
        server.BOOK_PAGE_INDEX_CACHE.pop(rel, None)
        with tempfile.TemporaryDirectory() as td:
            bdir = pathlib.Path(td) / "book"
            try:
                server._their_id_for_book = lambda r, b=None: 4242
                server._virtual_book_dir = lambda r: bdir
                server._book_meta_for_rel = lambda r: {}
                shamela_search._page_table = lambda tid: {
                    3: ("2", 7), 1: ("", 1), 2: ("1", 4)}
                idx = server._virtual_index(rel)
                self.assertIsNotNone(idx)
                self.assertTrue(idx["virtual"])
                self.assertEqual([e["seq"] for e in idx["entries"]],
                                 [1, 2, 3])
                self.assertEqual(idx["parts"], ["1", "2"])
                self.assertEqual(idx["by_loc"]["2|7"], 2)
                self.assertTrue((bdir / "virtual_index.json").exists())
                # صفحات افتراضية: تُجلب مرة ثم تُقرأ من المخزن المحلي
                calls = {"n": 0}

                def fake_fetch(tid, seqs):
                    calls["n"] += 1
                    return {"status": "ok", "pages": {
                        str(s): {"body": "نص الصفحة",
                                 "footnotes": "حاشية"} for s in seqs}}

                orig_fetch = shamela_search.fetch_pages
                shamela_search.fetch_pages = fake_fetch
                try:
                    got = server._virtual_pages(idx, [2])
                    self.assertEqual(got[2]["body"], "نص الصفحة")
                    got = server._virtual_pages(idx, [2])
                    self.assertEqual(calls["n"], 1)
                finally:
                    shamela_search.fetch_pages = orig_fetch
                # كتاب صار مستخرجًا لا يعود افتراضيًا من ذاكرة قديمة
                (bdir / "pages.jsonl").write_text(
                    '{"part": "1", "page_num": 1, "body": "x"}\n',
                    encoding="utf-8")
                server.BOOK_PAGE_INDEX_CACHE[rel] = dict(idx)
                rebuilt = server.get_or_build_book_index(
                    rel, bdir / "pages.jsonl")
                self.assertFalse(rebuilt.get("virtual"))
            finally:
                for name, value in saved.items():
                    setattr(server, name, value)
                shamela_search._page_table = orig_table
                server.BOOK_PAGE_INDEX_CACHE.pop(rel, None)


class VirtualResolveTests(unittest.TestCase):
    """حلّ القراءة لكتاب غير مستخرج يحتفظ بمسار الكتالوج ويصل الافتراضي
    (كان مسار الكتالوج يضيع لأن باحث ملف الصفحات يعيد None مزدوجًا)."""

    def test_resolve_keeps_catalog_rel_for_virtual(self):
        class FakeCursor:
            def execute(self, *a):
                pass

            def fetchone(self):
                return {"rel_path": "shamela4_data/01__x/8586__y"}

        class FakeDB:
            def cursor(self):
                return FakeCursor()

        saved = {}
        for name in ("get_db", "_pages_file_for_rel", "_virtual_index"):
            saved[name] = getattr(server, name)
        try:
            server.get_db = lambda: FakeDB()
            server._pages_file_for_rel = lambda r: (None, None)
            sentinel = {"virtual": True, "entries": []}
            server._virtual_index = lambda rel, bid=None: sentinel
            rel, pages, virt = server._resolve_book_for_reading(
                None, None, 8586)
            self.assertEqual(rel, "01__x/8586__y")
            self.assertIsNone(pages)
            self.assertIs(virt, sentinel)
        finally:
            for name, value in saved.items():
                setattr(server, name, value)


class BookOpenPerformanceTests(unittest.TestCase):
    """فتح إحالة لا يعيد تحليل ملف صفحات الكتاب كله عند كل جلسة،
    وموضعه يُجلب من قاموس مباشر — بطء ويندوز الفادح عند فتح الكتب
    الضخمة كان من بناء الفهرس سطرًا سطرًا في كل عملية."""

    def test_page_index_sidecar_and_lookup(self):
        import json as _json
        import tempfile
        import shamela_local_mcp as mcp
        with tempfile.TemporaryDirectory() as td:
            import pathlib
            d = pathlib.Path(td)
            rows = [
                {"part": "2", "page_num": 57, "page_id": 10,
                 "body": "نص الصفحة المطلوبة", "footnotes": ""},
                {"part": "2", "page_num": 58, "page_id": 11,
                 "body": "صفحة تالية", "footnotes": ""},
            ]
            (d / "pages.jsonl").write_text(
                "\n".join(_json.dumps(r, ensure_ascii=False) for r in rows),
                encoding="utf-8")
            (d / "book_metadata.json").write_text(
                _json.dumps({"book_id": 999001, "title_ar": "كتاب اختبار",
                             "authors": [], "rel_path": "x"}),
                encoding="utf-8")
            mcp._BOOK_INDEX_CACHE.clear()
            idx = mcp.get_book_index(d)
            self.assertTrue((d / "pages.idx.json").exists(),
                            "لم يُحفظ فهرس الصفحات قرصيًا")
            self.assertIn("2|57", idx["by_loc"])
            mcp._BOOK_INDEX_CACHE.clear()
            idx2 = mcp.get_book_index(d)
            self.assertEqual(idx2["by_loc"]["2|57"][0]["page_id"], 10)


class ShamelaPdfMappingTests(unittest.TestCase):
    """مقابلة النصي بالمصوّر بطريقة الشاملة حرفيًا: مفتاح الجزء من أول
    رقم في اسم الملف (00 غلاف «@@» لا متن)، وقطع «|» تلغي وتضيف
    («@N» فرق الترقيم)، وصفحة المصوّرة = المطبوعة + فرق ملف الجزء.
    الخلل الذي وقع: «الطبقات الكبرى» جُعل غلافُها (tisaad00، صفحة
    واحدة) مصوّرةَ جزئها الأول فانزاحت كل الأجزاء ملفًا كاملًا."""

    LINKS = ('{"files": ["tisaad00.pdf", "tisaad01p.pdf|المقدمة",'
             ' "tisaad01.pdf", "tisaad02.pdf|@-2", "book9.pdf|#3",'
             ' "one.pdf|7"]}')

    def _map(self):
        import shamela_pdf as sp
        return sp, sp._pdf_map(sp._parse_entries(self.LINKS))

    def test_parse_shamela_pieces(self):
        sp, _m = self._map()
        by_name = {e["name"]: e for e in sp._parse_entries(self.LINKS)}
        self.assertEqual(by_name["tisaad00.pdf"]["part"], "@@")
        self.assertEqual(by_name["tisaad01p.pdf"]["part"], "المقدمة")
        self.assertEqual(by_name["tisaad01.pdf"]["part"], "1")
        self.assertEqual(by_name["tisaad02.pdf"]["difference"], -2)
        self.assertEqual(by_name["book9.pdf"]["version"], 3)
        self.assertEqual(by_name["book9.pdf"]["part"], "9")
        self.assertEqual(by_name["one.pdf"]["part"], "7")

    def test_part_one_is_not_the_cover(self):
        sp, m = self._map()
        parts = ["المقدمة", "1", "2"]
        entry, key = sp._select_entry(m, "1", parts)
        self.assertEqual(entry["name"], "tisaad01.pdf")
        entry, key = sp._select_entry(m, "المقدمة", parts)
        self.assertEqual(entry["name"], "tisaad01p.pdf")
        # صفحة المصوّرة = المطبوعة + الفرق (هنا ‎-2)
        entry, key = sp._select_entry(m, "2", parts)
        self.assertEqual(50 + entry["difference"], 48)

    def test_missing_part_falls_to_zero_then_nothing(self):
        sp, m = self._map()
        entry, _k = sp._select_entry(m, "99", ["1", "2"])
        self.assertIsNone(entry, "جزء لا مقابل له عند الشاملة لا يُخترع له ملف")
        entry, _k = sp._select_entry({"0": m["1"]}, "99", ["1"])
        self.assertEqual(entry["name"], "tisaad01.pdf")

    def test_single_file_book_is_whole_book(self):
        sp, m = self._map()
        one = sp._pdf_map(sp._parse_entries('{"files": ["/1/41557.pdf"]}'))
        entry, _k = sp._select_entry(one, "", [])
        self.assertEqual(entry["name"], "41557.pdf")


class RemovedFeaturesTests(unittest.TestCase):
    """مُزالان بقرار المستخدم فلا يرجعان بصمت: بانر «رأس المسألة
    الفقهية الحاكمة» في نافذة تصفح الكتاب (كان يظهر [object Object])،
    وتحديد موضع الشاهد بصريًا على المصوّرة (غير منضبط)."""

    def _read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_no_fiqh_banner_in_reader(self):
        reader = self._read("web_ui/static/js/reader.js")
        self.assertNotIn("fiqhIssue", reader)
        self.assertNotIn("رأس المسألة الفقهية الحاكمة: ${", reader)

    def test_no_witness_locate_anywhere(self):
        self.assertNotIn("locatePdfWitness",
                         self._read("web_ui/templates/index.html"))
        self.assertNotIn("pdf-locate", self._read("web_ui/static/js/reader.js"))
        self.assertNotIn("pdf-locate", self._read("web_ui/static/js/reading.js"))
        import shamela_pdf
        self.assertFalse(hasattr(shamela_pdf, "locate_witness"))
        self.assertTrue(hasattr(shamela_pdf, "ocr_region_text"),
                        "قصاصة OCR بقيت — ليست هي المزالة")

    def test_no_auto_highlight_on_text_and_lens_search_exists(self):
        reader = self._read("web_ui/static/js/reader.js")
        self.assertNotIn("highlightReaderPhrase", reader,
                         "تحديد الشاهد التلقائي على الكتاب النصي مُزال")
        index = self._read("web_ui/templates/index.html")
        self.assertIn("btnReaderLensSearch", index)
        self.assertNotIn("بمنظار", index, "عبارة «بمنظار» مُزالة من الواجهة")
        self.assertNotIn("readerLensBar", index,
                         "شريط البحث القديم مُزال — نافذة لا شريط")
        self.assertIn("z-index:100600", reader,
                      "نافذة البحث فوق طبقة نافذة الكتاب (100500) لا تحتها")
        # النافذة مستنسخة من «بحث في الإجابة»: فتح وتحديد تلقائي وسابق/تالٍ
        for fn in ("openReaderSearch", "closeReaderSearch", "runReaderSearch",
                   "jumpToReaderMark", "stepReaderSearch",
                   "refreshReaderSearchIfOpen", "_ensureReaderSearchModal"):
            self.assertIn(fn, reader, fn)
        self.assertIn('oninput="runReaderSearch()"', reader,
                      "التحديد فوري أثناء الكتابة كما في بحث الإجابة")


class BookIdentityProbesTests(unittest.TestCase):
    """هوية الكتاب على منهج الشاملة: (اسم العمل + المؤلف) لا الرقم وحده
    ولا ضبابية الاسم. الاسم المشترك بلا مؤلف لا يُحسم لأحد الطرفين أبدًا
    («فتح الباري» ليس ابن حجر ولا ابن رجب حتى يُذكر المؤلف)، والمؤلف
    المصرّح به مرشّح حاسم، والختم الصامت على الملتبس ممنوع."""

    @classmethod
    def setUpClass(cls):
        import book_identity
        cls.bi = book_identity
        cls.db = str(server.DB_INDEX_PATH)

    def _ids(self, query):
        r = self.bi.resolve_book(query, self.db)
        return r.get("status"), set(r.get("book_ids") or [])

    def test_shared_name_without_author_never_resolves(self):
        for q in ("فتح الباري", "المجموع", "المغني", "الموطأ"):
            status, _ = self._ids(q)
            self.assertEqual(status, "candidates", q)

    def test_explicit_author_decides_namesakes(self):
        self.assertEqual(self._ids("فتح الباري لابن حجر")[1], {1455})
        self.assertEqual(self._ids("فتح الباري لابن رجب")[1], {128})
        self.assertEqual(self._ids("المجموع للنووي")[1], {1618})
        self.assertEqual(self._ids("السيرة النبوية لابن هشام")[1], {6180, 2621})

    def test_editions_group_under_one_work(self):
        status, ids = self._ids("صحيح البخاري")
        self.assertEqual(status, "resolved")
        self.assertIn(1458, ids)  # ط السلطانية رأس العمل

    def test_mcp_author_filter_and_head_gate(self):
        import shamela_local_mcp as mcp
        self.assertIn(mcp.resolve_book("السيرة النبوية لابن هشام").get("book_id"),
                      (6180, 2621))
        self.assertIsNone(mcp.resolve_book("الشرح الكبير لابن قدامة").get("book_id"))
        self.assertTrue(mcp.resolve_book("فتح الباري").get("ambiguous"))

    def test_stamp_gate_blocks_bare_ambiguous(self):
        out, _ = server.enrich_unstamped_citations("انظر: فتح الباري (3/45)")
        self.assertIn("cit-unresolved", out)
        out, _ = server.enrich_unstamped_citations("انظر: فتح الباري لابن رجب (3/45)")
        self.assertIn('data-book-id="128"', out)


class SearchTabCleanupTests(unittest.TestCase):
    """تبويب البحث: لا شارة «دلالي مباشر %» ولا زر «تحقق حرفي (MCP)»
    على البطاقات، وزر «بحث في النتائج» بجانب عدد النتائج يفتح نافذة
    على نسق «بحث في الإجابة» (تحديد تلقائي وسابق/تالٍ)."""

    def _read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_results_selection_tooltip_in_template(self):
        index = self._read("web_ui/templates/index.html")
        self.assertIn("resultsSelectionTooltip", index)
        self.assertIn("sendResultSelectionToChat()", index)
        self.assertIn('onmouseup="onResultsTextSelected()"', index)

    def test_badges_removed_and_results_search_exists(self):
        search = self._read("web_ui/static/js/search.js")
        self.assertNotIn("دلالي مباشر", search)
        self.assertNotIn("تحقق حرفي (MCP)", search)
        self.assertNotIn("مناقشة في الشات", search)
        # النقل إلى الشات بنمط القارئ: تظليل ثم «اضغط للمدارسة»
        self.assertIn("resultsSelectionTooltip", search)
        self.assertIn("onResultsTextSelected", search)
        self.assertIn("sendResultSelectionToChat", search)
        index = self._read("web_ui/templates/index.html")
        self.assertIn("btnSearchInResults", index)
        self.assertIn('onclick="openResultsSearch()"', index)
        for fn in ("openResultsSearch", "closeResultsSearch", "runResultsSearch",
                   "jumpToResultsMark", "stepResultsSearch",
                   "refreshResultsSearchIfOpen", "_ensureResultsSearchModal"):
            self.assertIn(fn, search, fn)
        self.assertIn('oninput="runResultsSearch()"', search)


class ChatBeautifyTests(unittest.TestCase):
    """تجميل المحادثة الافتراضي: KaTeX للرموز الرياضية واقتباس مميز
    مصنف للآيات والأحاديث وأقوال العلماء — ويتعطل كاملًا إن كان في
    مجموعة الإجابة وكيل تنسيق وطباعة (يبقى على تعليماته السابقة)."""

    def _read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_katex_vendored_and_loaded(self):
        self.assertTrue(os.path.exists(os.path.join(
            ROOT, "web_ui", "static", "vendor", "katex", "katex.min.js")))
        self.assertTrue(os.path.exists(os.path.join(
            ROOT, "web_ui", "static", "vendor", "katex", "katex.min.css")))
        self.assertTrue(os.path.exists(os.path.join(
            ROOT, "web_ui", "static", "vendor", "katex", "fonts",
            "KaTeX_Main-Regular.woff2")))
        index = self._read("web_ui/templates/index.html")
        self.assertIn("/static/vendor/katex/katex.min.css", index)
        self.assertIn("/static/vendor/katex/katex.min.js", index)

    def test_beautify_logic_and_formatting_gate(self):
        chat = self._read("web_ui/static/js/chat.js")
        for fn in ("_protectMath", "_restoreMath", "_scholarQuoteMarkdown",
                   "_classScholarQuotes", "_groupHasFormattingAgent",
                   "_msgHasFormattingAgent"):
            self.assertIn(fn, chat, fn)
        self.assertIn("formattingAgent: _msgHasFormattingAgent(msg)", chat)
        self.assertIn("scholar-quote-${kind}", chat)
        self.assertIn("'quran'", chat)
        self.assertIn("'hadith'", chat)
        css2 = self._read("web_ui/static/css/claude_theme.css")
        self.assertIn(".scholar-quote-quran", css2)
        self.assertIn(".scholar-quote-hadith", css2)
        css = self._read("web_ui/static/css/claude_theme.css")
        self.assertIn(".scholar-quote", css)
        self.assertIn(".math-display", css)


class EmbeddedLayerReflowTests(unittest.TestCase):
    """ملفات PDF بطبقة نص مدمجة مفرّقة كلمةً في كل سطر (طبقة OCR خفية
    من الناشر): التحويل كان ينسخها كما هي فتخرج الكلمات عمودية ولا
    تصلها قراءة بصرية. نظيفة الحروف تُعاد تدفقها أسطرًا أفقية،
    وفاسدة الحروف تُقرأ بصريًا."""

    def test_embedded_reflow_wiring(self):
        with open(os.path.join(ROOT, "web_ui/doc_convert.py"), encoding="utf-8") as fh:
            conv = fh.read()
        self.assertIn("bang_ratio > 2.5", conv)
        self.assertIn("single_ratio > 0.7", conv)
        # إعادة تدفق الطبقة المدمجة تجري قبل اعتمادها نصًا للصفحة
        idx_reflow = conv.index("elif words_per_line < 2.0 and single_ratio > 0.7:")
        idx_append = conv.index('parts.append(f"[صفحة {i + 1}]\\n{embedded}")')
        self.assertLess(idx_reflow, idx_append)


class OcrModelReflowTests(unittest.TestCase):
    """نماذج قراءة الصفحات على ويندوز قد ترجع كلمة في كل سطر (لوحظ في
    Gemini Flash): تُعاد تدفق الكلمات أسطرًا أفقية عند قلة كلمات السطر،
    والأسطر الطبيعية لا تُمس، والتوجيه يمنع التفريق أصلًا."""

    def test_reflow_wiring_and_behavior(self):
        import importlib.util
        with open(os.path.join(ROOT, "web_ui/doc_convert.py"), encoding="utf-8") as fh:
            conv = fh.read()
        self.assertIn("def _reflow_model_lines", conv)
        self.assertIn("_reflow_model_lines([{\"text\": l} for l in lines])", conv)
        self.assertIn("ولا تضع كلمة واحدة في سطر أبدًا", conv)
        spec = importlib.util.spec_from_file_location(
            "doc_convert_g", os.path.join(ROOT, "web_ui/doc_convert.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        frag = [{"text": w} for w in
                "قال رسول الله صلى الله عليه وسلم كلمة كلمة في أسطر كثيرة متفرقة هنا حتى يطول النص المفرق كثيرًا جدًا".split()]
        out = mod._reflow_model_lines(frag)
        self.assertLess(len(out), len(frag))
        self.assertGreater(len(out[0]["text"].split()), 5)
        normal = [{"text": "هذا سطر طبيعي كامل الكلمات في صفحة مقروءة"},
                  {"text": "وسطر ثان كامل أيضًا بكلماته المتصلة"}]
        self.assertEqual([l["text"] for l in mod._reflow_model_lines(normal)],
                         [n["text"] for n in normal])


class OcrVisualLineGroupingTests(unittest.TestCase):
    """قراءة الصفحات المصورة محليًا: محرك Vision يفرّق العربية كلمةً
    كلمة أحيانًا، فتُجمَّع الكلمات المتقاربة رأسيًا في أسطر أفقية
    يمينًا إلى يسار وإلا خرج النص عموديًا كلمةً في كل سطر."""

    def test_grouping_source_and_wiring(self):
        with open(os.path.join(ROOT, "web_ui/shamela_pdf.py"), encoding="utf-8") as fh:
            shamela = fh.read()
        self.assertIn("def group_visual_lines", shamela)
        self.assertIn("group_visual_lines(data.get(\"lines\") or [])", shamela)
        with open(os.path.join(ROOT, "web_ui/doc_convert.py"), encoding="utf-8") as fh:
            conv = fh.read()
        self.assertIn("shamela_pdf.group_visual_lines(raw)", conv)

    def test_grouping_behavior(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "shamela_pdf_g", os.path.join(ROOT, "web_ui/shamela_pdf.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        frag = [
            {"text": "كيف", "y": 0.205, "x": 0.75, "h": 0.03},
            {"text": "رأينا", "y": 0.206, "x": 0.85, "h": 0.03},
            {"text": "الإمام", "y": 0.2055, "x": 0.60, "h": 0.03},
            {"text": "في", "y": 0.244, "x": 0.80, "h": 0.03},
            {"text": "القصة", "y": 0.243, "x": 0.70, "h": 0.03},
        ]
        out = mod.group_visual_lines(frag)
        self.assertEqual([l["text"] for l in out], ["رأينا كيف الإمام", "في القصة"])
        full = [
            {"text": "سطر كامل أول", "y": 0.20, "x": 0.09, "h": 0.03},
            {"text": "سطر كامل ثان", "y": 0.24, "x": 0.09, "h": 0.03},
        ]
        self.assertEqual([l["text"] for l in mod.group_visual_lines(full)],
                         ["سطر كامل أول", "سطر كامل ثان"])


class DefaultModelsTabTests(unittest.TestCase):
    """تبويب «النماذج الافتراضية»: مرجع واحد لنسخ الصوت والصوت المولّد
    وقراء المخطوطات والمدقق وقارئ الصفحات المصورة ورسم الصور، والاختيارات
    ملغاة من مواضع الاستعمال وتُقرأ منه وحده."""

    def _read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_tab_exists_with_all_sections(self):
        html = self._read("web_ui/templates/index.html")
        self.assertIn("switchSettingsTab('defaultModels')", html)
        self.assertIn('id="setPaneDefaultModels"', html)
        for sid in ("dmSttSelect", "dmTtsSelect", "dmMsReader1Select", "dmMsReader2Select",
                    "dmMsReader3Select", "dmMsAuditorSelect", "dmPageReaderSelect", "dmImageSelect",
                    "dmEmbeddingSelect"):
            self.assertIn(f'id="{sid}"', html)
        self.assertIn("resetDefaultModel('stt')", html)
        self.assertIn("resetDefaultModel('image')", html)
        self.assertIn("resetDefaultModel('embedding')", html)
        # بطاقة معلومات النموذج عند التمرير كما في قائمة المحادثات
        self.assertGreaterEqual(html.count('data-model-picker="1"'), 9)

    def test_defaults_and_consumers(self):
        app = self._read("web_ui/static/js/app.js")
        self.assertIn("DEFAULT_MODEL_DEFS", app)
        self.assertIn("'google/gemini-4-neon'", app)
        self.assertIn("window.defaultModel = defaultModel", app)
        chat = self._read("web_ui/static/js/chat.js")
        self.assertIn("defaultModel('stt')", chat)
        self.assertIn("defaultModel('tts')", chat)
        self.assertIn("defaultModel('image')", chat)
        self.assertNotIn('id="presImageModel"', chat)
        self.assertNotIn('id="treeImgModel"', chat)
        ms = self._read("web_ui/static/js/manuscripts.js")
        self.assertIn("defaultModel('msReader1')", ms) if "defaultModel('msReader1')" in ms else self.assertIn("dm('msReader1'", ms)
        self.assertNotIn("function msSaveModelChoice", ms)
        docs = self._read("web_ui/static/js/documents.js")
        self.assertIn("defaultModel('pageReader')", docs)
        self.assertNotIn("pickDocOcrModel", docs)
        designs = self._read("web_ui/static/js/designs.js")
        self.assertIn("defaultModel('image')", designs)
        html = self._read("web_ui/templates/index.html")
        self.assertNotIn('id="designImageModel"', html)
        self.assertNotIn('id="docOcrModal"', html)
        self.assertNotIn('id="btnDocOcrPick"', html)

    def test_server_accepts_default_models(self):
        server = self._read("web_ui/server.py")
        self.assertIn("tts_model: Optional[str] = None", server)
        self.assertIn("model: Optional[str] = None", server)
        self.assertIn('DESIGN_IMAGE_MODELS["gpt54"]', server)
        self.assertIn("def _design_image_model_id", server)
        # كتالوج التضمينات يُجلب مع كتالوج النماذج لتصنيف قسم الفهرسة
        self.assertIn("api/v1/embeddings/models", server)

    def test_catalog_filtering_and_embedding_section(self):
        app = self._read("web_ui/static/js/app.js")
        self.assertIn("function dmCatalogModels", app)
        self.assertIn("embedding: { def: 'baai/bge-m3'", app)
        self.assertIn("image: { def: 'openai/gpt-5.4-image-2'", app)
        docs = self._read("web_ui/static/js/documents.js")
        self.assertIn("defaultModel('embedding')", docs)


class QuranFontsTests(unittest.TestCase):
    """خطوط القرآن الكريم برواياتها مدمجة وتتصدر قوائم الخطوط قبل
    خطوط جوجل بأسمائها العربية، وأوزان كل خط هي ما يعرض عند اختياره."""

    QURAN_FILES = {
        "hafs.ttf": "KFGQPC Hafs V3",
        "hafs-nastaliq.otf": "KFGQPC Nastaleeq",
        "warsh.ttf": "KFGQPC Warsh V3",
        "qalun.ttf": "KFGQPC Qalun V3",
        "shubah.ttf": "KFGQPC Shubah V3",
        "bazzi.ttf": "KFGQPC Bazzi V3",
        "susi.ttf": "KFGQPC Susi V3",
        "duri.ttf": "KFGQPC Douri Uthmanic Script",
    }

    def test_quran_font_files_exist(self):
        base = os.path.join(ROOT, "web_ui/static/fonts/quran")
        for name in self.QURAN_FILES:
            path = os.path.join(base, name)
            self.assertTrue(os.path.isfile(path), name)
            self.assertGreater(os.path.getsize(path), 100_000, name)

    def test_quran_catalog_matches_files_and_precedes_google(self):
        with open(os.path.join(ROOT, "web_ui/static/js/app.js"), encoding="utf-8") as fh:
            app = fh.read()
        self.assertIn("const QURAN_FONT_CATALOG", app)
        self.assertIn("خطوط القرآن الكريم", app)
        for family in self.QURAN_FILES.values():
            self.assertIn(family, app)
        for label in ("حفص عن عاصم", "ورش عن نافع المدني", "قالون عن نافع المدني",
                      "شعبة عن عاصم الكوفي", "البزي عن ابن كثير المكي",
                      "السوسي عن أبي عمرو البصري", "الدوري عن أبي عمرو البصري"):
            self.assertIn(label, app)
        # المجموعة تُزرع قبل مجموعة جوجل في بانِيات القوائم الثلاث
        self.assertGreaterEqual(app.count("appendQuranFontGroup(select)"), 3)
        self.assertIn("quran:", app)
        self.assertIn("fontChoiceWeights", app)
        self.assertIn("syncPrintWeightOptions", app)


class WebRefArrowTests(unittest.TestCase):
    """مراجع الويب في المحادثة: نص المرجع بلا رابط، والسهم المائل ↗
    في نهايته وحده هو الرابط، والروابط الداخلية لا تُمس."""

    def _read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_web_ref_arrow_wiring(self):
        chat = self._read("web_ui/static/js/chat.js")
        self.assertIn("function _webRefArrows", chat)
        self.assertIn('class="web-ref-arrow"', chat)
        self.assertIn("webRefs: true", chat)
        css = self._read("web_ui/static/css/claude_theme.css")
        self.assertIn(".web-ref-arrow", css)


class VoiceRecordingTests(unittest.TestCase):
    """مايك المحادثة: تسجيل بموجات مهتزة وإيقاف/إرسال/مسح، والنسخ
    عبر Gemini 4 Neon في نقطة خادم واحدة، ثم النص سؤالًا للنموذج."""

    def _read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_mic_ui_next_to_globe(self):
        index = self._read("web_ui/templates/index.html")
        globe = index.index('id="chatWebSearchBtn"')
        mic = index.index('id="chatMicBtn"')
        self.assertGreater(mic, globe, "المايك بجانب الكرة الأرضية")
        for el in ("voiceRecordBar", "voiceWave", "voiceRecordTime",
                   "voiceStopBtn", "voiceSendBtn", "voiceDiscardBtn"):
            self.assertIn(el, index, el)
        css = self._read("web_ui/static/css/claude_theme.css")
        self.assertIn("@keyframes voiceWaveDance", css)
        self.assertIn(".voice-record-bar", css)

    def test_voice_logic_and_endpoint(self):
        chat = self._read("web_ui/static/js/chat.js")
        for fn in ("toggleVoiceRecording", "stopVoiceRecording",
                   "discardVoiceRecording", "_transcribeVoiceBlob"):
            self.assertIn(fn, chat, fn)
        self.assertIn("/api/chat/transcribe", chat)
        srv = self._read("web_ui/server.py")
        self.assertIn('TRANSCRIBE_MODEL = "google/gemini-4-neon"', srv)
        self.assertIn('@app.post("/api/chat/transcribe")', srv)
        self.assertIn('"input_audio"', srv)


class CompareChatBoxTests(unittest.TestCase):
    """تبويب المقارنة: لا حاويات قديمة أسفل أعمدة الأجوبة، بل مربع
    حوار المحادثة نفسه، والسؤال/الرفع/اختيار المجموعات يذهب للنموذجين."""

    def _read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_compare_uses_chat_box_clone(self):
        # v1.15.73: أُزيل محتوى تبويب «مقارنة» القديم واستُبدل بتبويب «دراسة ونقد» للأبحاث والكتب
        index = self._read("web_ui/templates/index.html")
        pane = index[index.index('id="paneCompare"'):index.index('id="paneArchive"')]
        self.assertIn("دراسة ونقد الأبحاث والكتب", pane)
        self.assertIn('id="scStudyTitleInput"', pane)
        self.assertIn('id="scSourceBox_shamela"', pane)
        self.assertIn('id="scSourceBox_web"', pane)
        self.assertIn('id="scSourceBox_upload"', pane)
        self.assertIn('id="scRunStep2Btn"', pane)
        self.assertIn('id="scRunStep3Btn"', pane)
        self.assertIn('id="scExportPdfBtn"', pane)
        self.assertIn('id="scSavedTableBody"', pane)

    def test_compare_logic_sends_to_both_models(self):
        src = self._read("web_ui/static/js/compare.js")
        for fn in ("handleCompareFileSelected", "renderCompareAttachmentsPreview",
                   "cmpKey", "cmpReadGroupIds", "cmpChosenGroup",
                   "cmpAgentsChosen", "cmpMcpToolsChosen", "cmpOpt",
                   "cmpToggleUseGroup", "renderCmpPath", "refreshComparePaths",
                   "toggleCmpMenu", "cmpToggleGroup", "cmpToggleAgent",
                   "cmpToggleMcpTool", "cmpSelectAllAgents",
                   "buildCmpPathPayload", "setCompareSlotThinking",
                   "setCompareSlotContext",
                   "handleCompareInputKey", "stopCompareGeneration"):
            self.assertIn(fn, src, fn)
        self.assertIn("compareAttachments", src)
        self.assertIn("/api/chat/upload", src)
        # طريقة المحادثة نفسها: طلب كامل per نموذج، بلا تجهيز خفي ولا بثّ.
        self.assertIn("/api/chat", src)
        self.assertNotIn("context_only: true", src)
        self.assertNotIn("/api/compare/stream", src)
        # مساران مستقلان بمفاتيح خاصة لكل نموذج لا تمسّ المحادثة.
        self.assertIn("almojtahed_cmp_p${slot}_", src)
        self.assertIn("cmpUseGroup${index}", src)

    def test_compare_defaults_and_excludes(self):
        src = self._read("web_ui/static/js/compare.js")
        # السياق الافتراضي مليون والتفكير متوسط لكل نموذج.
        self.assertIn("1048576", src)
        self.assertIn("'medium'", src)
        # gemini-2.5-flash مستبعد من المقارنة مطلقًا.
        self.assertIn("noFlash25", src)
        self.assertIn("gemini-2\\.5-flash", src)
        self.assertNotIn("model: 'google/gemini-2.5-flash'", src)


class ChatConcurrencyContractTests(unittest.TestCase):
    """طلبات /api/chat المتزامنة (مسارا المقارنة خصوصًا) يجب أن تتوازى:
    جسم البحث متزامن حاجب، فتشغيله داخل حلقة الأحداث يُسلسل الطلبات
    واحدًا بعد آخر ويجمّد التطبيق — يُشغَّل في خيط عبر to_thread."""

    def _read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_chat_endpoint_offloaded_to_thread(self):
        src = self._read("web_ui/server.py")
        self.assertIn("async def chat_endpoint(req: ChatRequest, request: Request):", src)
        self.assertIn("return await asyncio.to_thread(_chat_endpoint_sync, req, request)", src)
        self.assertIn("def _chat_endpoint_sync(req: ChatRequest, request: Request):", src)
        body = src[src.index("def _chat_endpoint_sync"):]
        body = body[:body.index("\n@app.", 100)] if "\n@app." in body[100:] else body
        self.assertNotIn("await ", body,
                         "جسم البحث المتزامن لا ينتظر شيئًا — كل عمله خيطي")


class SoloShamelaMcpRawTests(unittest.TestCase):
    """اختيار الشاملة وحدها مع تعطيل خيارات البحث الأربعة (المراسي
    والطباعة والخطة ومدير الأدوات) = MCP خام مباشر: السؤال كما هو إلى
    النموذج المحدد وهو يقود أدوات المغني بنفسه، بلا وكلاء ولا استرجاع
    مسبق. حادثة سجود السهو: ذهب الطلب إلى خط الوكلاء فمات استرجاعه
    بصياغة السؤال الطبيعية، ثم مُنع النموذج من البحث بنفسه فصرّح بخلو
    أربعين مقطعًا جُلبت بكلمات عامة لا بمسألته."""

    OFF = {"research_anchors": False, "print_format": False,
           "plan_indexes": False, "tools_manager": False}

    def _req(self, **kw):
        base = {"messages": [{"role": "user", "content": "سجود السهو"}],
                "model": "anthropic/claude-sonnet-5"}
        base.update(self.OFF)
        base.update(kw)
        return server.ChatRequest(**base)

    def test_solo_shamela_agent_all_options_off_is_raw(self):
        req = self._req(agent_group={"name": "الشاملة", "agents": [
            {"name": "الشاملة", "kind": "", "books": []}]})
        self.assertTrue(server._is_solo_shamela_mcp_raw_request(req))

    def test_any_option_on_keeps_team_pipeline(self):
        for opt in self.OFF:
            req = self._req(agent_group={"name": "الشاملة", "agents": [
                {"name": "الشاملة", "kind": "", "books": []}]})
            setattr(req, opt, True)
            self.assertFalse(server._is_solo_shamela_mcp_raw_request(req),
                             f"تفعيل {opt} يجب أن يبقي خط الفريق")

    def test_shamela_plus_another_collector_is_not_raw(self):
        req = self._req(agent_group={"name": "فريق", "agents": [
            {"name": "الشاملة", "kind": "", "books": []},
            {"name": "وكيل الفقه", "kind": "", "books": []}]})
        self.assertFalse(server._is_solo_shamela_mcp_raw_request(req))

    def test_director_does_not_count_as_collector(self):
        req = self._req(agent_group={"name": "الشاملة", "agents": [
            {"name": "مدير", "kind": "director", "books": []},
            {"name": "الشاملة", "kind": "", "books": []}]})
        self.assertTrue(server._is_solo_shamela_mcp_raw_request(req))

    def test_mcp_server_solo_without_group_is_raw(self):
        req = self._req(mcp_servers=[
            {"name": "الشاملة", "url": "http://127.0.0.1:8085/mcp",
             "tools": ["search_library"]}])
        self.assertTrue(server._is_solo_shamela_mcp_raw_request(req))

    def test_other_solo_agent_is_not_raw(self):
        req = self._req(agent_group={"name": "فريق", "agents": [
            {"name": "وكيل الفقه", "kind": "", "books": []}]})
        self.assertFalse(server._is_solo_shamela_mcp_raw_request(req))

    def test_special_modes_are_not_hijacked(self):
        group = {"name": "الشاملة", "agents": [
            {"name": "الشاملة", "kind": "", "books": []}]}
        for kw in ({"library_only": True}, {"graph_only": True},
                   {"table_only": True}, {"free_mode": True},
                   {"reading_assistant": True}, {"context_only": True}):
            req = self._req(agent_group=group, **kw)
            self.assertFalse(server._is_solo_shamela_mcp_raw_request(req),
                             f"{kw} لا يدخل MCP الخام")


class BridgeSpeedContractTests(unittest.TestCase):
    """سرعة البحث على منهج الشاملة: فهرسهم الجاهز بجسر واحد دائم
    الإحماء حيث الكلفة أغلى من التوازي، وصيغة بحث واحدة ذكية،
    ومقاطع من حقول الفهرس المخزنة دون فتح ملفات صفحات."""

    def _read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_single_bridge_on_windows_and_low_ram(self):
        src = self._read("web_ui/shamela_search.py")
        self.assertIn('os.name == "nt"', src)
        self.assertIn("ALMOGHNI_BRIDGE_WORKERS", src)

    def test_smart_single_query_mode(self):
        src = self._read("web_ui/shamela_search.py")
        self.assertIn('mode == "smart"', src)
        srv = self._read("web_ui/server.py")
        self.assertIn('_m = "smart" if mode == "phrase" else mode', srv)

    def test_snippets_from_index_not_page_files(self):
        srv = self._read("web_ui/server.py")
        seg = srv[srv.index("def _shamela_bridge_candidates"):srv.index("def _fts_candidates")]
        self.assertNotIn("get_page", seg,
                         "بناء المرشحين من الجسر لا يفتح ملفات صفحات")
        self.assertIn('h.get("snippet")', seg)


class DirectStoreReadTests(unittest.TestCase):
    """قراءة الصفحات من مخزن الشاملة مباشرة بلا تحويل الكتاب كله.

    الخطأ الأصلي (مقارنة حية 2026-12-01): كل كتاب جديد لمسه النموذج
    بأداة قراءة دفَع تحويلًا كاملًا من تطبيق الشاملة (3–166 ثانية
    للكتاب، 16 كتابًا في جولة واحدة) قبل قراءة أي صفحة، فصارت
    المقارنة دقائق طويلة بينما الخادم الذي يقرأ صفحات المخزن
    مباشرة (كما في Claude Desktop) ينتهي في أقل من دقيقة.
    العقد: أدوات القراءة الصفحية لا تستخرج كتابًا كاملًا أبدًا؛
    تقرأ الصفحة المطلوبة من مخزن Lucene مباشرة، والاستخراج الكسول
    يبقى ملاذًا أخيرًا عند تعذر القراءة المباشرة فقط."""

    def _read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_store_level_reader_exists(self):
        src = self._read("web_ui/shamela_link.py")
        for name in ("def direct_page_map", "def direct_read_pages",
                     "def direct_toc"):
            self.assertIn(name, src, f"قارئ المخزن المباشر مفقود: {name}")
        # totalHits في Lucene الشاملة دالة ترجع كائنًا له value؛ int()
        # عليها مباشرة كانت تقتل كل بحث داخل كتاب بصمت (قياس حي)
        seg = src[src.index("def direct_search_book"):]
        seg = seg[:seg.index("def direct_toc")]
        self.assertIn("_lucene_total", seg,
                      "عدّ نتائج Lucene لا يعالج صيغة totalHits الحديثة")
        self.assertNotIn("int(hits.totalHits)", seg)

    def test_read_tools_try_direct_before_extraction(self):
        src = self._read("web_ui/shamela_local_mcp.py")
        self.assertIn("allow_lazy", src,
                      "resolve_book_files لا يقبل كبح الاستخراج الكسول")
        for fn in ("def get_page(", "def get_page_range(",
                   "def get_book_toc(", "def build_book_map(",
                   "def get_issue_heading(", "def get_book_coverage("):
            seg = src[src.index(fn):src.index(fn) + 900]
            self.assertIn("_readable_book", seg,
                          f"{fn} لا يمر بطبقة القراءة المباشرة")

    def test_search_and_verify_also_direct(self):
        src = self._read("web_ui/shamela_link.py")
        self.assertIn("def direct_search_book", src,
                      "لا بحث داخل كتاب على فهرس المخزن مباشرة")
        mcp_src = self._read("web_ui/shamela_local_mcp.py")
        for fn in ("def verify_quote(", "def search_in_book(",
                   "def search_in_book_all_parts("):
            seg = mcp_src[mcp_src.index(fn):mcp_src.index(fn) + 1200]
            self.assertIn("_readable_book", seg,
                          f"{fn} ما زال على مسار الاستخراج الكامل")

    def test_search_verify_behavior_without_extraction(self):
        import shamela_local_mcp as mcp
        import shamela_link as SL

        entries = [
            {"seq": 11, "part": "1", "page_num": 5},
            {"seq": 12, "part": "1", "page_num": 6},
            {"seq": 13, "part": "1", "page_num": 7},
        ]
        pages = {
            11: {"body": "<p>باب سجود السهو قبل السلام وبعده</p>",
                 "footnotes": ""},
            12: {"body": "<p>قال إنما الأعمال بالنيات وإنما لكل امرئ</p>",
                 "footnotes": ""},
            13: {"body": "<p>المومن القوي خير وأحب</p>", "footnotes": ""},
        }
        saved = (mcp.resolve_book_files, mcp._direct_ids,
                 SL.direct_page_map, SL.direct_read_pages,
                 SL.direct_toc, SL.direct_search_book, mcp.resolve_book)
        try:
            def no_disk(book, allow_lazy=True):
                if allow_lazy:
                    raise AssertionError(
                        "استُدعي الاستخراج الكسول الكامل في بحث/تحقق")
                return None

            mcp.resolve_book_files = no_disk
            mcp._direct_ids = lambda book: (777, 4242)
            SL.direct_page_map = lambda tid: list(entries)
            SL.direct_read_pages = lambda tid, seqs: {
                s: pages[s] for s in seqs if s in pages}
            SL.direct_toc = lambda tid: []
            SL.direct_search_book = lambda tid, q, limit=48: [
                {"seq": 11, "score": 3.0}, {"seq": 12, "score": 2.0},
                {"seq": 13, "score": 1.0}]
            mcp.resolve_book = lambda book: {
                "status": "ok", "book_id": 777, "title": "كتاب تجريبي",
                "author": "مؤلف", "volumes": 1, "rel_path": "x/777"}

            hits = mcp.search_in_book(777, "سجود السهو", limit=5)
            self.assertEqual(hits.get("results_count"), 1)
            self.assertEqual(hits["results"][0]["seq"], 11)

            # مرشح فهرس رسمه يخالف رسم الاستعلام (مومن/مؤمن) لا يُرمى
            # باختبار حرفي أضيق من تطبيع الفهرس نفسه
            hits2 = mcp.search_in_book(777, "المؤمن القوي", limit=5)
            self.assertEqual(hits2.get("results_count"), 1,
                             f"مرشح الفهرس رُفض باختبار حرفي: {hits2}")
            self.assertEqual(hits2["results"][0]["seq"], 13)

            ver = mcp.verify_quote(777, "إنما الأعمال بالنيات")
            self.assertTrue(ver.get("verified"),
                            f"مطابقة مباشرة فشلت: {ver.get('match_status')}")
            self.assertEqual(ver["matches"][0]["seq"], 12)
        finally:
            (mcp.resolve_book_files, mcp._direct_ids, SL.direct_page_map,
             SL.direct_read_pages, SL.direct_toc, SL.direct_search_book,
             mcp.resolve_book) = saved

    def test_page_read_without_extraction_behavior(self):
        import shamela_local_mcp as mcp
        import shamela_link as SL

        entries = [
            {"seq": 11, "part": "1", "page_num": 5},
            {"seq": 12, "part": "1", "page_num": 5},
            {"seq": 13, "part": "1", "page_num": 6},
        ]
        pages = {
            11: {"body": "<p>نص الشاهد الأول</p>", "footnotes": "حاشية"},
            12: {"body": "<p>تمام الصفحة نفسها</p>", "footnotes": ""},
            13: {"body": "<p>الصفحة التالية</p>", "footnotes": ""},
        }
        saved = (mcp.resolve_book_files, mcp._direct_ids,
                 SL.direct_page_map, SL.direct_read_pages,
                 SL.direct_toc, mcp.resolve_book)
        try:
            def no_disk(book, allow_lazy=True):
                if allow_lazy:
                    raise AssertionError(
                        "استُدعي الاستخراج الكسول الكامل في مسار قراءة صفحة")
                return None

            mcp.resolve_book_files = no_disk
            mcp._direct_ids = lambda book: (777, 4242)
            SL.direct_page_map = lambda tid: list(entries)
            SL.direct_read_pages = lambda tid, seqs: {
                s: pages[s] for s in seqs if s in pages}
            SL.direct_toc = lambda tid: [
                {"their_title_id": 3, "parent_their_id": 0, "seq": 11,
                 "title": "باب سجود السهو"}]
            mcp.resolve_book = lambda book: {
                "status": "ok", "book_id": 777, "title": "كتاب تجريبي",
                "author": "مؤلف", "volumes": 1}

            got = mcp.get_page(777, 5, "1")
            self.assertEqual(got.get("status"), "ok")
            self.assertIn("نص الشاهد الأول", got["page"]["body"])
            self.assertIn("تمام الصفحة نفسها", got["page"]["body"],
                          "قيود الصفحة المطبوعة الواحدة لم تُدمج")

            rng = mcp.get_page_range(777, 5, 6, "1")
            self.assertEqual(rng.get("pages_count"), 3)

            toc = mcp.get_book_toc(777)
            self.assertEqual(toc.get("total_headings"), 1)
            self.assertEqual(toc["toc"][0]["title"], "باب سجود السهو")
        finally:
            (mcp.resolve_book_files, mcp._direct_ids, SL.direct_page_map,
             SL.direct_read_pages, SL.direct_toc,
             mcp.resolve_book) = saved


class McpModesContractTests(unittest.TestCase):
    """أنماط البحث الثلاثة في المحادثات (قرار الباحث 2026-12-01):
    (١) مجرد: سؤال المستخدم حرفيًا إلى نموذج الخادم مع أدوات MCP وحدها
    بلا أي توجيه من المغني — لا قاعدة ولا تدقيق لاحق ولا إعادة كتابة؛
    (٢) موجّه: نفسه + توجيه الأدوات الأربعة داخل الحلقة؛
    (٣) وكلاء مهندس المشروع يجمعون عبر MCP بدل فهارس الشاملة المحلية.
    ولكل خادم MCP نموذجه وتفكيره (متوسط) وسياقه (مليون) من إضافته."""

    def _read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_direct_mode_routing_and_fields(self):
        srv = self._read("web_ui/server.py")
        self.assertIn("mcp_direct", srv[srv.index("class ChatRequest"):srv.index("class ChatRequest") + 4000],
                      "ChatRequest بلا حقل mcp_direct")
        self.assertIn("def _mcp_direct_chat_sync", srv)
        seg = srv[srv.index("def _chat_endpoint_sync"):]
        self.assertLess(seg.index("req.mcp_direct"),
                        seg.index("_is_solo_shamela_mcp_raw_request"),
                        "توجيه MCP المباشر لا يسبق مسارات الفريق")

    def test_raw_loop_pure_no_guidance_no_audit(self):
        srv = self._read("web_ui/server.py")
        self.assertIn("def _mcp_model_loop", srv)
        seg = srv[srv.index("def _raw_mcp_chat_sync"):]
        seg = seg[:seg.index("def _record_research_metrics")]
        self.assertNotIn("_audit_raw_quotes", seg,
                         "المسار الخام ما زال يدقق ويعيد الكتابة")
        self.assertNotIn("RAW_MCP_CITATION_RULE", seg,
                         "المسار الخام ما زال يوجّه النموذج بقاعدة")

    def test_guidance_built_from_four_flags(self):
        import types
        base = dict(research_anchors=False, print_format=False,
                    plan_indexes=False, tools_manager=False)
        self.assertEqual(server._mcp_guidance_system(types.SimpleNamespace(**base)), "")
        g = server._mcp_guidance_system(types.SimpleNamespace(
            **{**base, "plan_indexes": True}))
        self.assertIn("خطة", g)
        g2 = server._mcp_guidance_system(types.SimpleNamespace(
            **{**base, "research_anchors": True, "print_format": True,
               "tools_manager": True}))
        self.assertTrue(g2 and g2 != g)

    def test_model_loop_pure_behavior(self):
        calls = {"n": 0, "payloads": []}

        def fake_read(payload):
            calls["n"] += 1
            calls["payloads"].append(payload)
            if calls["n"] == 1:
                return {"choices": [{"message": {"content": "", "tool_calls": [
                    {"id": "c1", "function": {"name": "m0_search",
                                              "arguments": "{}"}}]}}]}
            return {"choices": [{"message": {"content": "الجواب النهائي"}}]}

        saved = server._mcp_dispatch
        try:
            server._mcp_dispatch = lambda name, args, request: {"hits": 3}
            out = server._mcp_model_loop(
                key="k", model="m/x", request=None,
                messages=[{"role": "user", "content": "سؤال حرفي"}],
                tools=[{"type": "function", "function": {"name": "m0_search"}}],
                mapping={"m0_search": {"name": "search", "url": ""}},
                thinking_level=None, guidance=None, read_fn=fake_read)
        finally:
            server._mcp_dispatch = saved
        self.assertEqual(out["text"], "الجواب النهائي")
        first = calls["payloads"][0]
        self.assertTrue(all(m.get("role") != "system" for m in first["messages"]),
                        "النمط المجرد أضاف توجيه نظام خفيًا")

    def test_collector_agents_use_mcp(self):
        srv = self._read("web_ui/server.py")
        self.assertIn("def _mcp_collector_report", srv)
        seg = srv[srv.index("def _worker_subagent"):]
        seg = seg[:seg.index("def _worker_subagent") + 6000]
        self.assertIn("_mcp_collector_report", seg,
                      "وكيل الجامع من نوع MCP لا يستعلم عبر خادمه")

    def test_direct_entries_not_blinded_by_team_filter(self):
        # حادثة 2026-12-01 (16:49): بحث الباحث بخادم MCP الشاملة فعمل
        # نموذج المحادثة لا نموذج الخادم — لأن agentsChosenInGroup
        # تستبعد وكلاء MCP عمدًا (هم ليسوا وكلاء فريق)، فبُنيت إدخالات
        # المباشر فارغة دائمًا وسقط الطلب إلى الخام.
        js = self._read("web_ui/static/js/chat.js")
        seg = js[js.index("function buildMcpDirectEntries"):
                 js.index("function buildChatMcpPayload")]
        self.assertIn("(grp.agents || [])", seg,
                      "إدخالات MCP المباشرة تُبنى من مرشح يستبعد وكلاء MCP")
        payload = js[js.index("function buildChatAgentGroupPayload"):
                     js.index("function readChatMcps")]
        self.assertIn("mcpAgentsForPayload", payload,
                      "حمولة الفريق لا تحمل وكلاء MCP الجامعين إلى الخادم")
        srv = self._read("web_ui/server.py")
        seg2 = srv[srv.index("def _chat_endpoint_sync"):]
        self.assertLess(seg2.index("req.mcp_direct"),
                        seg2.index("req.raw_mcp"),
                        "المباشر بنموذج الخادم يُبتلع خلف علم الخام العام")

    def test_direct_chat_sync_executes(self):
        # حادثة 2026-12-01 (16:54): اشتغل المسار المباشر أخيرًا فانهار
        # بـNameError (ThreadPoolExecutor بلا تأهيل) وردّ الخادم 500
        # نصيًا فعجزت الواجهة عن قراءته. تُشغَّل الدالة هنا فعلًا
        # بنقل مزيّف حتى لا يفلت انهيار تنفيذي من العقود النصية.
        import types

        def _req(entries):
            return types.SimpleNamespace(
                mcp_direct=entries, model="google/gemini-2.5-flash",
                provider="openrouter", thinking_level="medium",
                temperature=0.2, api_key=None,
                research_anchors=False, print_format=False,
                plan_indexes=False, tools_manager=False,
                messages=[types.SimpleNamespace(role="user",
                                                content="سؤال")])

        saved = (server.owner_openrouter_key, server.mcp_openai_tools,
                 server._mcp_model_loop)
        try:
            server.owner_openrouter_key = lambda *a, **k: "k"
            server.mcp_openai_tools = lambda servers, allow_internal=False: (
                [{"type": "function", "function": {"name": "m0_search"}}],
                {"m0_search": {"name": "search", "url": servers[0].get("url", "")}})
            seen = {}

            def fake_loop(**kw):
                seen.update(kw)
                return {"text": "جواب الخادم", "rounds": 1, "trace": []}

            server._mcp_model_loop = fake_loop
            out = server._mcp_direct_chat_sync(_req([{
                "name": "الشاملة", "url": "https://mcp.example.com/mcp",
                "model": "anthropic/claude-sonnet-4.5", "thinking": "high",
                "context": 1048576, "tools": ["search"]}]), None)
            self.assertEqual(out["reply"], "جواب الخادم")
            self.assertEqual(seen["model"], "anthropic/claude-sonnet-4.5",
                             "لم يقُد الخادمَ نموذجُه المحدد عند إضافته")
            self.assertIsNone(seen["guidance"],
                              "النمط المجرد تسرّب إليه توجيه")

            def boom_loop(**kw):
                raise RuntimeError("انفجار تجريبي")

            server._mcp_model_loop = boom_loop
            out2 = server._mcp_direct_chat_sync(_req([{
                "name": "الشاملة", "url": "https://mcp.example.com/mcp",
                "model": "anthropic/claude-sonnet-4.5",
                "tools": ["search"]}]), None)
            self.assertIn("انفجار تجريبي", out2["reply"],
                          "انهيار خادم واحد أسقط المحادثة كلها بـ500")
        finally:
            (server.owner_openrouter_key, server.mcp_openai_tools,
             server._mcp_model_loop) = saved

    def test_guided_mode_runs_four_tools(self):
        # حادثة 2026-12-01 (17:07): فعّل الباحث الأدوات الأربعة كلها
        # فجاء البحث مطابقًا للمجرد — لأن «التوجيه» كان فقرات إرشاد
        # لا عملًا: لا لجنة مراسٍ اشتغلت بنماذجها، ولا خطة رُسمت،
        # ولا طباعة نُفّذت. النمط الموجّه = الأدوات الأربع تعمل فعلًا
        # حول حلقة MCP: مراسٍ معتمدة تُحقن، وخطة واستراتيجية تُرسمان
        # بنموذج الخادم، وطباعة بمرور أخير على الإخراج.
        import types

        req = types.SimpleNamespace(
            mcp_direct=[{"name": "الشاملة",
                         "url": "https://mcp.example.com/mcp",
                         "model": "anthropic/claude-sonnet-4.5",
                         "thinking": "medium", "tools": ["search"]}],
            model="anthropic/claude-sonnet-4.5", provider="openrouter",
            thinking_level="medium", temperature=0.2, api_key=None,
            research_anchors=True, print_format=True,
            plan_indexes=True, tools_manager=True,
            messages=[types.SimpleNamespace(role="user",
                                            content="ما حكم كذا؟")])
        saved = {name: getattr(server, name, None) for name in (
            "owner_openrouter_key", "mcp_openai_tools", "_mcp_model_loop",
            "generate_anchor_panel", "_mcp_plan_brief", "_mcp_tools_brief",
            "_mcp_print_finalize")}
        seen = {}
        try:
            server.owner_openrouter_key = lambda *a, **k: "k"
            server.mcp_openai_tools = lambda servers, allow_internal=False: (
                [{"type": "function", "function": {"name": "m0_search"}}],
                {"m0_search": {"name": "search", "url": ""}})
            server.generate_anchor_panel = lambda q, k: {"adopted": [
                {"phrase": "مرساة الحكم", "confidence": "عالية",
                 "genre": "فقه"}]}
            server._mcp_plan_brief = lambda **kw: "خطة مرسومة"
            server._mcp_tools_brief = lambda **kw: "استراتيجية أدوات"

            def fake_loop(**kw):
                seen.update(kw)
                return {"text": "جواب خام", "rounds": 2, "trace": []}

            server._mcp_model_loop = fake_loop
            server._mcp_print_finalize = lambda text, key: (
                "إخراج مطبوع", 0, {})
            out = server._mcp_direct_chat_sync(req, None)
        finally:
            for name, val in saved.items():
                if val is None:
                    try:
                        delattr(server, name)
                    except AttributeError:
                        pass
                else:
                    setattr(server, name, val)
        guidance = seen.get("guidance") or ""
        self.assertIn("مرساة الحكم", guidance,
                      "مراسي لجنة المراسي لم تُحقن في توجيه الحلقة")
        self.assertIn("خطة مرسومة", guidance,
                      "خطة البحث لم تُرسم قبل الحلقة")
        self.assertIn("استراتيجية أدوات", guidance,
                      "استراتيجية مدير الأدوات لم تُبنَ قبل الحلقة")
        self.assertIn("إخراج مطبوع", out["reply"],
                      "الطباعة لم تُنفَّذ بمرور أخير على الإخراج")
        # قرار الباحث (2026-12-02 — 1.10.946): الخطة داخلية للترتيب وتُحقن في
        # guidance لتوجيه الحلقة، لكنها لا تخرج في الإجابة النهائية للقارئ.
        self.assertNotIn("📋 خطة البحث", out["reply"],
                         "يجب ألا تخرج خطة البحث في الإجابة النهائية")
        self.assertNotIn("خطة مرسومة", out["reply"],
                         "يجب ألا يتسرب نص الخطة الداخلية إلى الإجابة النهائية")
        self.assertNotIn("mcp-plan-box", out["reply"],
                         "يجب ألا يظهر صندوق الخطة في الإجابة النهائية")

    def test_print_finalize_stamps_or_marks(self):
        # طباعة النمط الموجّه هي منظومة المغني نفسها (حادثة 2026-12-01
        # 18:03: مرور إعادة صياغة عام أعطى [١] بلا أختام، فلا حواشي
        # مرتبطة ولا نوافذ إحالات): ضبط الصدور بوكيل الطباعة ثم ختم
        # حتمي من الكتالوج — cit-src مختومة أو cit-unresolved/⚠ ظاهرة.
        text = ("نص الجواب وفيه نقل منقول (١) وتقرير بالمعنى (٢).\n\n"
                "(١) انظر: مجموع الفتاوى لابن تيمية (2-368)\n"
                "(٢) ينظر: الموافقات للشاطبي (2-413)")
        out, unresolved, stats = server._mcp_print_finalize(text, "")
        self.assertIn("cit-src", out,
                      "جواب MCP المطبوع بلا أختام cit-src من الكتالوج")
        self.assertIn("defs", stats)
        # بحوث MCP بلا جهاز تحذير ولا تقرير بحث (قرار 2026-12-01
        # 18:19): إحالة وهمية لا تُحلّ تبقى نصًا مقروءًا بلا ⚠ ولا
        # وسم cit-unresolved يشوّه البحث.
        fake = ("نص (١).\n\n"
                "(١) انظر: كتاب وهمي لا يوجد في المكتبة أصلا (3-99)")
        out2, _, _ = server._mcp_print_finalize(fake, "")
        self.assertNotIn("⚠", out2)
        self.assertNotIn("cit-unresolved", out2)
        self.assertIn("كتاب وهمي", out2)

    def test_print_leads_adjusted_by_print_agent(self):
        # وكيل الطباعة الأكاديمي بنموذجه الخاص يحكم انظر/ينظر قبل
        # الختم، كما قبل تصدير المخطوطات.
        text = ("نص (١).\n\n(١) ينظر: مجموع الفتاوى لابن تيمية (2-368)")
        saved = server._ms_citation_leads_sync
        try:
            server._ms_citation_leads_sync = lambda items, key: {
                "judgments": [{"i": 1, "h": "انظر"}],
                "model": "print-agent"}
            out, changed = server._mcp_print_leads_adjust(text, "k")
        finally:
            server._ms_citation_leads_sync = saved
        self.assertEqual(changed, 1)
        self.assertIn("انظر: مجموع الفتاوى", out)

    def test_print_rule_and_finalize_emit_scholarly_html_links(self):
        # حادثة 2026-12-01 (18:33): الطباعة ظهرت بلا نوافذ إحالة في
        # المتن ولا روابط بين المتن والحواشي — لأن _MCP_PRINT_RULE لم
        # يأمر بوسوم HTML الأكاديمية القياسية (<sup><small>(١)</small></sup>
        # و<ol><li id="fn1">...) التي تحوّلها الواجهة (renderScholarlyAnswer)
        # إلى روابط a.chat-fn-ref / a.chat-fn-back ومشغّلات نافذة الشاهد.
        self.assertIn("<sup><small>", server._MCP_PRINT_RULE)
        self.assertIn('id="fn1"', server._MCP_PRINT_RULE)
        self.assertIn("text-indent:30px", server._MCP_PRINT_RULE)
        # حتى لو خالف النموذج وكتب أسطر (١) عادية، يحوّلها _mcp_print_finalize
        # حتميًا إلى HTML الأكاديمي الكامل المرتبط:
        plain = (
            "## المحور الأول\n\n"
            "ذهب الجمهور إلى وجوب السجود قبل السلام في النقص (١) وبعده في الزيادة (٢).\n\n"
            "(١) انظر: مجموع الفتاوى لابن تيمية (2-368)\n"
            "(٢) ينظر: الموافقات للشاطبي (2-413)"
        )
        out, _, _ = server._mcp_print_finalize(plain, "")
        self.assertIn("<sup><small>(١)</small></sup>", out,
                      "المتن بلا وسم <sup><small> فلا روابط ولا نوافذ إحالة")
        self.assertIn('<li id="fn1"><sup><small>(١)</small></sup>', out,
                      "الحاشية بلا <li id=fn1><sup><small> فلا رابط رجوع للمتن")
        self.assertIn('<li id="fn2"><sup><small>(٢)</small></sup>', out)
        self.assertIn("<ol>", out)
        self.assertIn("cit-src", out)
        # تطبيع <sup>(١)</sup> الناقص <small> داخل HTML أيضًا:
        partial_html = (
            '<p style="text-indent:30px">قول محقق<sup>(١)</sup>.</p>\n'
            '<hr>\n<ol>\n<li id="fn1"><sup>(١)</sup> انظر: مجموع الفتاوى لابن تيمية (2-368)</li>\n</ol>'
        )
        out_p, _, _ = server._mcp_print_finalize(partial_html, "")
        self.assertIn("<sup><small>(١)</small></sup>", out_p)
        self.assertIn('<li id="fn1"><sup><small>(١)</small></sup>', out_p)
        # في chat.js: findDef يطابق المعرّف المسبوق بنطاق الرسالة (c0-fn1):
        js = self._read("web_ui/static/js/chat.js")
        self.assertIn('[id$="-fn${n}"]', js,
                      "findDef لا يطابق معرّف الحاشية المسبوق بنطاق الرسالة")

    def test_print_mode_forbids_and_strips_tables(self):
        # قرار الباحث 2026-12-01 (18:47): منع أي جداول عند استخدام
        # أداة الطباعة لأن للتطبيق أداة خاصة لرسم الجداول متى احتاجها.
        import types
        g = server._mcp_guidance_system(types.SimpleNamespace(
            research_anchors=False, print_format=True,
            plan_indexes=False, tools_manager=False))
        self.assertNotIn("وجداول مقارنة", g,
                         "توجيه الطباعة ما زال يطلب جداول مقارنة")
        self.assertIn("يُمنع", g)
        self.assertIn("جداول", server._MCP_PRINT_RULE)
        self.assertIn("يُمنع", server._MCP_PRINT_RULE)
        self.assertIn("يُمنع إنشاء أي جداول", server.ACADEMIC_ANSWER_RULE)
        # حارس حتمي: لو سرّب النموذج جدول HTML أو ماركداون يُحوَّل
        # إلى فقرات نثرية بلا <table> ولا ضياع محتوى ولا إحالات:
        with_html_table = (
            '<p style="text-indent:30px">تمهيد<sup><small>(١)</small></sup>.</p>\n'
            '<table><thead><tr><th>الحالة</th><th>الموضع</th></tr></thead>'
            '<tbody><tr><td>النقص</td><td>قبل السلام<sup><small>(١)</small></sup></td></tr>'
            '<tr><td>الزيادة</td><td>بعد السلام</td></tr></tbody></table>\n'
            '<hr>\n<ol>\n<li id="fn1"><sup><small>(١)</small></sup> انظر: مجموع الفتاوى لابن تيمية (2-368)</li>\n</ol>'
        )
        out1, _, _ = server._mcp_print_finalize(with_html_table, "")
        self.assertNotIn("<table", out1.lower(), "تسرّب <table> في إخراج الطباعة")
        self.assertIn("قبل السلام", out1)
        self.assertIn("بعد السلام", out1)
        self.assertIn("<sup><small>(١)</small></sup>", out1)
        with_md_table = (
            "## مقارنة\n\n"
            "| الحالة | الموضع |\n"
            "| --- | --- |\n"
            "| النقص | قبل السلام (١) |\n"
            "| الزيادة | بعد السلام |\n\n"
            "(١) انظر: مجموع الفتاوى لابن تيمية (2-368)"
        )
        out2, _, _ = server._mcp_print_finalize(with_md_table, "")
        self.assertNotIn("<table", out2.lower())
        self.assertNotIn("| --- |", out2)
        self.assertIn("قبل السلام", out2)
        self.assertIn("بعد السلام", out2)

    def test_internal_mcp_lists_library_search_tools_first(self):
        # قرار 1.15.60: توسيع سطح /mcp بالأدوات التسع الحصرية وأداتَي تحقيق المخطوطات
        # مع بقاء الدوسيهات الشاملة متصدّرة قبل أدوات الفهارس، وإخفاء أدوات الكتاب
        # الواحد المكررة (locate_in_book/get_page_range) من tools/list.
        names = [t.get("name") for t in server._mcp_protocol_tools()]
        self.assertLessEqual(len(names), 30,
                             f"سطح /mcp يجب ألا يتجاوز 30 أداة منتقاة، الموجود ({len(names)}): {names}")
        for wide in ("fiqh_dossier", "hadith_dossier", "search_library",
                     "search_headings", "read_pages_batch", "madhhab_authorities",
                     "bayt_panorama", "interdisciplinary_radar"):
            self.assertIn(wide, names)
        self.assertLess(names.index("fiqh_dossier"), names.index("get_book_toc"))
        for dup in ("locate_in_book", "get_page_range"):
            self.assertNotIn(dup, names, f"أداة مكررة للكتاب الواحد يجب إخفاؤها عن السطح الرشيق: {dup}")

    def test_ui_server_model_contract(self):
        js = self._read("web_ui/static/js/chat.js")
        self.assertIn("mcp_direct", js)
        self.assertIn("buildMcpDirectEntries", js)
        agents = self._read("web_ui/static/js/agents.js")
        self.assertIn("toggleMcpModelDropdown", agents)
        self.assertIn("mcpSelectedModelId", agents)
        html = self._read("web_ui/templates/index.html")
        for el in ("mcpCustomModelWrapper", "mcpThinkingSelect",
                   "mcpContextSelect", "mcpSelectedModelId"):
            self.assertIn(el, html, f"حقل نموذج الخادم مفقود: {el}")
        self.assertIn('value="medium" selected', html)
        self.assertIn('value="1048576" selected', html)


class RetiredModelHealingTests(unittest.TestCase):
    """نماذج متقاعدة عند المزود (حادثة 2026-12-01: حذف OpenRouter
    gemini-2.5-flash/pro ففشل وضع MCP الخام بـ«404» مجرد بلا تفسير):
    التطبيع المركزي يحوّل كل اسم متقاعد إلى خليفة حيّ، ومسارات MCP
    تمرّ عبره، وخطأ المزود يُعرض بنصّه لا برقم HTTP وحده."""

    RETIRED = ("google/gemini-2.5-flash", "google/gemini-2.5-pro",
               "anthropic/claude-3.7-sonnet", "anthropic/claude-3.5-sonnet",
               "anthropic/claude-3-opus")

    def test_normalizer_heals_retired_ids(self):
        for mid in ("google/gemini-2.5-flash", "gemini-2.5-flash",
                    "google/gemini-2.0-flash", "google/gemini-2.5-pro",
                    "google/gemini-1.5-pro", "", "claude-3-7-sonnet"):
            out = server.normalize_model_id(mid)
            self.assertNotIn(out, self.RETIRED,
                             f"{mid!r} ما زال يحوّل إلى متقاعد: {out}")

    def test_mcp_paths_normalize_model(self):
        with open(os.path.join(ROOT, "web_ui", "server.py"),
                  encoding="utf-8") as fh:
            srv = fh.read()
        raw = srv[srv.index("def _raw_mcp_chat_sync"):
                  srv.index("def _record_research_metrics")]
        self.assertIn("normalize_model_id", raw,
                      "المسار الخام يتجاوز التطبيع المركزي")
        direct = srv[srv.index("def _mcp_direct_chat_sync"):
                     srv.index("def _raw_mcp_chat_sync")]
        self.assertIn("normalize_model_id", direct,
                      "المسار المباشر يتجاوز التطبيع المركزي")
        self.assertEqual(srv.count('"claude-3-7-sonnet":'), 1,
                         "خرائط أسماء مكررة خارج التطبيع المركزي "
                         "(مصدر حقيقة واحد)")

    def test_provider_error_body_surfaced(self):
        import io
        import json as _json
        import urllib.error
        import urllib.request
        body = _json.dumps({"error": {
            "message": "google/gemini-2.5-flash is no longer available "
                       "on OpenRouter", "code": 404}}).encode("utf-8")
        err = urllib.error.HTTPError(
            "https://openrouter.ai/api/v1/chat/completions",
            404, "Not Found", {}, io.BytesIO(body))

        def _raise(*a, **k):
            raise err

        saved = urllib.request.urlopen
        try:
            urllib.request.urlopen = _raise
            with self.assertRaises(Exception) as ctx:
                server._openrouter_chat_read("k", {"model": "m"})
        finally:
            urllib.request.urlopen = saved
        self.assertIn("no longer available", str(ctx.exception),
                      "خطأ المزود يُبتلع ويبقى 404 مجردًا")


class MethodologyContractTests(unittest.TestCase):
    """حراس نصية لعقود المنهجية حتى لا تُسقطها طبقة لاحقة بصمت."""

    def test_citation_rule_names_identity(self):
        self.assertIn("هوية الإحالة هي اسم الكتاب", server.CITATION_FORMAT_RULE)

    def test_blueprint_projects_dispatch_in_parallel(self):
        with open(os.path.join(ROOT, "web_ui", "static", "js", "projects.js"),
                  encoding="utf-8") as fh:
            self.assertIn("agent_dispatch_mode: 'parallel'", fh.read())

    def test_methodology_doc_exists_with_zero_guess(self):
        with open(os.path.join(ROOT, "docs", "13-منهجية-الضبط.md"),
                  encoding="utf-8") as fh:
            doc = fh.read()
        self.assertIn("صفر تخمين", doc)
        self.assertIn("مصدر حقيقة واحد", doc)

    def test_canonical_label_shape(self):
        label = server.canonical_citation_label(
            "مجموع الفتاوى", "2", "368", author="ابن تيمية")
        self.assertIn("مجموع الفتاوى", label)
        self.assertIn("(2-368)", label)


class McpSearchUpgradeTests(unittest.TestCase):
    """عقود ترقية MCP الداخلي (المرحلتان 1 و2 — حادثة 2026-12-01):
    (1) إحياء كل أدوات الفهرس والدوسيهات عبر Lucene الشاملة بلا library_fts،
    (2) قبول صيغ المذاهب المتعددة في madhhab_authorities،
    (3) القراءة الدفعية read_pages_batch لعدة كتب بضربة واحدة مع العنوان والحاشية،
    (4) دعم الجذر الصرفي mode='root' والترتيب الطبقي وفهرس العناوين store/title،
    (5) ترشيق سطح /mcp ومنع إعلان أي أداة ميتة عند غياب محركها."""

    def test_shamela_lucene_index_revives_dossiers_without_fts_shards(self):
        import tempfile
        import library_search as ls
        import shamela_search as ss
        import shamela_local_mcp as slm

        fake_hit = {
            "book_id": 2437, "shamela_id": 8463,
            "title": "المغني لابن قدامة", "author": "ابن قدامة",
            "author_death_hijri": 620, "category": "الفقه الحنبلي",
            "rel_path": "fiqh/2437", "part": "6", "page_num": 262,
            "page_id": 2437000262, "snippet": "مسألة بيع العينة", "score": 12.5,
        }
        orig_fts = ls.FTS_DIR
        orig_idx = ls._INDEX
        orig_src = slm._library_source
        orig_search = ss.search
        orig_headings = ss.search_headings
        orig_avail = getattr(ss, "is_available", None)
        with tempfile.TemporaryDirectory() as empty_dir:
            try:
                ls.FTS_DIR = empty_dir
                ls._INDEX = None
                slm._library_source = lambda: "shamela"
                ss.is_available = lambda: True
                ss.search = lambda q, **kw: {
                    "status": "ok", "query": q, "mode": kw.get("mode", "phrase"),
                    "count": 1, "results": [dict(fake_hit)], "total_hits": 1,
                }
                ss.search_headings = lambda q, **kw: {
                    "status": "ok", "query": q, "mode": kw.get("mode", "phrase"),
                    "count": 1, "results": [dict(fake_hit)], "source": "store/title",
                }
                st = ls.index_status()
                self.assertTrue(st["available"], "يجب أن يُعدّ الفهرس متاحًا عبر جسر Lucene")
                self.assertEqual(st.get("backend"), "shamela_lucene")

                idx = ls.get_index()
                self.assertEqual(type(idx).__name__, "ShamelaLuceneIndex")

                r_batch = ls.execute_library_tool(
                    "search_batch", {"queries": ["بيع العينة", "سجود السهو"]})
                self.assertEqual(r_batch.get("status"), "ok")
                self.assertEqual(r_batch.get("queries"), 2)

                r_dos = ls.execute_library_tool("dossier_topic", {"topic": "بيع العينة"})
                self.assertEqual(r_dos.get("status"), "ok")
                self.assertGreater(r_dos["coverage"]["cells_filled"], 0)

                r_surv = ls.execute_library_tool("survey_topic", {"term": "بيع العينة"})
                self.assertEqual(r_surv.get("status"), "ok")
                self.assertGreaterEqual(r_surv.get("matching_pages", 0), 1)

                r_head = ls.execute_library_tool("search_headings", {"query": "سجود السهو"})
                self.assertEqual(r_head.get("status"), "ok")
                self.assertEqual(r_head.get("source"), "store/title")
            finally:
                ls.FTS_DIR = orig_fts
                ls._INDEX = orig_idx
                slm._library_source = orig_src
                ss.search = orig_search
                ss.search_headings = orig_headings
                if orig_avail is not None:
                    ss.is_available = orig_avail
                elif hasattr(ss, "is_available"):
                    delattr(ss, "is_available")

    def test_madhhab_authorities_accepts_plural_and_prefix_aliases(self):
        import library_search as ls
        for alias in ("الشافعية", "الحنابلة", "المالكية", "الحنفية",
                      "الأحناف", "الظاهرية", "المذهب الحنبلي", "فقه شافعي"):
            res = ls.madhhab_authorities(alias)
            self.assertEqual(
                res.get("status"), "ok",
                f"madhhab_authorities رفضت صيغة شائعة: {alias!r} -> {res.get('status')}")

    def test_read_pages_batch_reads_multiple_books_with_heading_and_footnotes(self):
        import shamela_local_mcp as slm
        self.assertTrue(hasattr(slm, "read_pages_batch"),
                        "أداة القراءة الدفعية read_pages_batch غير موجودة")
        orig_get_page = slm.get_page
        orig_heading = slm.get_issue_heading
        orig_cov = slm._cached_book_coverage_warning if hasattr(slm, "_cached_book_coverage_warning") else None
        try:
            def _fake_page(book, page_num, part=None):
                return {
                    "status": "ok",
                    "book": {"book_id": int(book), "title": f"كتاب {book}", "author": "مؤلف"},
                    "page": {"part": str(part or "1"), "page_num": int(page_num),
                             "seq": int(page_num), "body": f"متن ص{page_num}",
                             "footnotes": f"حاشية ص{page_num}", "chunks": 1},
                    "citation": {"book_id": int(book), "part": str(part or "1"), "page_num": int(page_num)},
                }
            slm.get_page = _fake_page
            slm.get_issue_heading = lambda book, page_num, part=None: {
                "status": "ok", "heading": {"title": f"باب مسألة {book}"}
            }
            res = slm.execute_mcp_tool("read_pages_batch", {
                "items": [
                    {"book": "2437", "part": "6", "page_num": 262},
                    {"book": "738", "part": "7", "page_num": 549},
                ]
            })
            self.assertEqual(res.get("status"), "ok")
            self.assertEqual(res.get("count"), 2)
            self.assertEqual(len(res.get("items") or []), 2)
            first = res["items"][0]
            self.assertEqual(first["body"], "متن ص262")
            self.assertEqual(first["footnotes"], "حاشية ص262")
            self.assertEqual(first["heading"], "باب مسألة 2437")
        finally:
            slm.get_page = orig_get_page
            slm.get_issue_heading = orig_heading
            if orig_cov is not None:
                slm._cached_book_coverage_warning = orig_cov

    def test_shamela_search_scholarly_ranking_and_root_schema(self):
        import shamela_search as ss
        import shamela_local_mcp as slm
        self.assertTrue(hasattr(ss, "_scholarly_rerank"),
                        "الترتيب العلمي الطبقي مفقود من shamela_search")
        rows = [
            {"book_id": 1, "title": "مجلة البحوث المعاصرة", "category": "مجلات ودوريات",
             "author_death_hijri": 99999, "score": 10.0},
            {"book_id": 2, "title": "المغني", "category": "الفقه الحنبلي",
             "author_death_hijri": 620, "score": 9.5},
        ]
        ranked = ss._scholarly_rerank(rows, requested_categories=None, include_alive=False, limit=10)
        self.assertEqual(ranked[0]["book_id"], 2,
                         "يجب تقديم أمّ التراث المتقدمة على المجلة المعاصرة عند تقارب الدرجة")
        # التحقق من إدراج mode='root' و'smart' في مخطط search_library
        spec = next(
            (t["function"] for t in slm.SHAMELA_MCP_TOOLS_SPEC
             if t["function"]["name"] == "search_library"),
            None,
        )
        self.assertIsNotNone(spec)
        modes = spec["parameters"]["properties"]["mode"]["enum"]
        self.assertIn("root", modes)
        self.assertIn("smart", modes)

    def test_mcp_protocol_tools_curated_surface_and_no_dead_tools(self):
        import tempfile
        import library_search as ls
        import shamela_local_mcp as slm
        import shamela_search as ss

        # 1) مع محرك فهرس متاح: سطح منتقى (<= 30 أداة تشمل الأدوات الحصرية) ويتصدره الدوسيهات والقراءة الدفعية
        orig_status = ls.index_status
        try:
            ls.index_status = lambda: {"available": True, "backend": "shamela_lucene", "shards": 0}
            tools = server._mcp_protocol_tools()
            names = [t["name"] for t in tools]
            self.assertLessEqual(len(names), 30,
                                 f"سطح /mcp متضخم ({len(names)} أداة): {names}")
            for must in ("fiqh_dossier", "hadith_dossier", "ayah_dossier",
                         "word_dossier", "creed_issue",
                         "search_library", "search_batch", "search_headings",
                         "read_pages_batch", "verify_batch", "madhhab_authorities", "get_book_toc"):
                self.assertIn(must, names, f"أداة جوهرية مفقودة من /mcp: {must}")
            self.assertLess(names.index("read_pages_batch"), names.index("get_book_toc"))

            # 2) عند غياب الفهرس كليًا (لا FTS ولا Lucene): حجب الأدوات المعتمدة على الفهرس
            ls.index_status = lambda: {"available": False, "building": False, "shards": 0}
            degraded = [t["name"] for t in server._mcp_protocol_tools()]
            for fts_only in ("search_library", "fiqh_dossier", "hadith_dossier", "search_batch"):
                self.assertNotIn(fts_only, degraded,
                                 f"أداة ميتة أُعلنت في /mcp رغم غياب الفهرس: {fts_only}")
            self.assertIn("read_pages_batch", degraded)
            self.assertIn("madhhab_authorities", degraded)
        finally:
            ls.index_status = orig_status

    def test_internal_mcp_saved_agent_auto_syncs_with_curated_surface(self):
        # حادثة 2026-12-01 (20:41): بقي وكيل MCP الداخلي المحفوظ سابقًا يعرض
        # 41 أداة قديمة (ويحرم النموذج من read_pages_batch الجديدة) حتى بعد ترشيق /mcp.
        import library_search as ls
        orig_status = ls.index_status
        try:
            ls.index_status = lambda: {"available": True, "backend": "shamela_lucene", "shards": 0}
            groups = [{
                "id": "g1", "name": "فريق",
                "agents": [
                    {
                        "id": "mcp_internal_old", "kind": "mcp",
                        "name": "المغني الداخلي",
                        "url": "http://127.0.0.1:8085/mcp",
                        "tools": [{"name": "search_library"}, {"name": "almoghni_guide"},
                                  {"name": "dossier_topic"}, {"name": "get_page"}],
                    },
                    {
                        "id": "mcp_internal_custom", "kind": "mcp",
                        "name": "حديث فقط",
                        "url": "http://127.0.0.1:8085/mcp",
                        "tools": [{"name": "hadith_dossier"}, {"name": "read_pages_batch"}],
                    },
                ],
            }]
            synced = server._sync_internal_mcp_agent_tools(groups)
            old_names = [t["name"] for t in synced[0]["agents"][0]["tools"]]
            self.assertEqual(len(old_names), len(server._mcp_protocol_tools()))
            self.assertLessEqual(len(old_names), 30)
            self.assertIn("read_pages_batch", old_names)
            self.assertNotIn("almoghni_guide", old_names)
            # تخصيص فرعي مقصود من أدوات السطح الحالي يُحترم بلا استبدال
            custom_names = [t["name"] for t in synced[0]["agents"][1]["tools"]]
            self.assertEqual(custom_names, ["hadith_dossier", "read_pages_batch"])
        finally:
            ls.index_status = orig_status

    def test_hadith_takhrij_handles_short_famous_matn_and_sahihayn_first(self):
        # حادثة 2026-12-01 (20:51): رفض hadith_takhrij حديثي «فليتحر الصواب»
        # (13 حرفًا، كلمتان) و«إذا شك أحدكم في صلاته» (3 كلمات >=3 حروف) فعاد
        # identity={} وتجاهل الصحيحين والسنن.
        import hadith_takhrij as ht
        self.assertTrue(
            ht.page_contains_text("فإذا شك أحدكم في صلاته فليتحر الصواب ثم ليتم عليه", "فليتحر الصواب"),
            "رفض _contains عبارة حديثية مميزة قصيرة (فليتحر الصواب)")
        self.assertTrue(
            ht.page_contains_text("قال رسول الله إذا شك أحدكم في صلاته فلم يدر كم صلى", "إذا شك أحدكم في صلاته"),
            "رفض _contains حديث (إذا شك أحدكم في صلاته)")

        # محاكاة بحث طبقة الصحيحين: يجب أن تجد الصحيح وتعيد identity دون إضاعة الوقت في الأطراف أولًا
        orig_eds = ht.editions_for_work
        orig_search = ht._search
        orig_body = ht._page_body
        guides_called = []
        orig_guides = ht.guide_hits

        class _FakeSearch:
            def search(self, q, mode="phrase", book_ids=None, limit=6, **kw):
                if book_ids and 1001 in book_ids:
                    return {"status": "ok", "results": [{
                        "book_id": 1001, "title": "صحيح البخاري",
                        "part": "1", "page_num": 89, "snippet": "فليتحر الصواب",
                    }]}
                return {"status": "ok", "results": []}

        try:
            ht.editions_for_work = lambda w, db: [{"book_id": 1001, "title": w}] if "البخاري" in w else []
            ht._search = lambda: _FakeSearch()
            ht._page_body = lambda bid, p, part: "401 - حدثنا ... فإذا شك أحدكم في صلاته فليتحر الصواب ثم ليتم عليه"
            ht.guide_hits = lambda *a, **k: (guides_called.append(1) or [])

            res = ht.takhrij("فليتحر الصواب", db_path="dummy.db", guides=True)
            self.assertEqual(res.get("tier"), "الصحيحان")
            self.assertTrue(res.get("sufficient"))
            self.assertEqual((res.get("identity") or {}).get("famous"), "البخاري")
            self.assertEqual((res.get("identity") or {}).get("number"), 401)
            self.assertEqual(guides_called, [], "لا يجوز استدعاء الأطراف قبل فحص الصحيحين متى وُجد فيهما")
        finally:
            ht.editions_for_work = orig_eds
            ht._search = orig_search
            ht._page_body = orig_body
            ht.guide_hits = orig_guides

    def test_scholarly_rerank_boosts_madhhab_authorities_and_demotes_audio(self):
        # حادثة 2026-12-01 (20:51): قدّم الفهرس «الشرح الصوتي لزاد المستقنع»
        # وكتبًا جانبية وتجاهل «المغني #2437» و«الإنصاف #5772».
        import shamela_search as ss
        rows = [
            {"book_id": 99901, "title": "الشرح الصوتي لزاد المستقنع - ابن عثيمين",
             "category": "الفقه الحنبلي", "author_death_hijri": 1421, "score": 11.0},
            {"book_id": 99902, "title": "التذكرة في الفقه على مذهب الإمام أحمد",
             "category": "الفقه الحنبلي", "author_death_hijri": 513, "score": 10.5},
            {"book_id": 2437, "title": "المغني لابن قدامة - ت التركي",
             "category": "الفقه الحنبلي", "author_death_hijri": 620, "score": 9.8},
            {"book_id": 5772, "title": "الإنصاف في معرفة الراجح من الخلاف - ت الفقي",
             "category": "الفقه الحنبلي", "author_death_hijri": 885, "score": 9.6},
        ]
        ranked = ss._scholarly_rerank(rows, requested_categories=["الفقه الحنبلي"],
                                      include_alive=True, limit=4)
        top_two = {ranked[0]["book_id"], ranked[1]["book_id"]}
        self.assertEqual(top_two, {2437, 5772},
                         f"يجب تصدّر أمهات المذهب (المغني والإنصاف)، لكن الترتيب كان: {[r['title'] for r in ranked]}")
        self.assertEqual(ranked[-1]["book_id"], 99901,
                         "يجب تأخير الشرح الصوتي المفرغ إلى ذيل القائمة")

    def test_dossier_topic_surfaces_key_authorities(self):
        import tempfile
        import library_search as ls
        import shamela_search as ss
        import shamela_local_mcp as slm

        orig_fts, orig_idx, orig_src = ls.FTS_DIR, ls._INDEX, slm._library_source
        orig_search, orig_head = ss.search, ss.search_headings
        orig_avail = ss.is_available
        with tempfile.TemporaryDirectory() as empty_dir:
            try:
                ls.FTS_DIR = empty_dir
                ls._INDEX = None
                slm._library_source = lambda: "shamela"
                ss.is_available = lambda: True

                def _fake_search(q, **kw):
                    bids = kw.get("book_ids") or []
                    if 2437 in bids:
                        return {"status": "ok", "count": 1, "results": [{
                            "book_id": 2437, "title": "المغني لابن قدامة - ت التركي",
                            "author": "ابن قدامة", "author_death_hijri": 620,
                            "category": "الفقه الحنبلي", "part": "2", "page_num": 15,
                            "page_id": 2437000015, "snippet": "باب سجود السهو", "score": 14.0,
                        }]}
                    return {"status": "ok", "count": 1, "results": [{
                        "book_id": 9999, "title": "كتاب فرعي", "author": "مؤلف",
                        "author_death_hijri": 600, "category": (kw.get("categories") or ["الفقه العام"])[0],
                        "part": "1", "page_num": 10, "page_id": 9999000010,
                        "snippet": q, "score": 8.0,
                    }]}

                ss.search = _fake_search
                ss.search_headings = lambda q, **kw: {"status": "ok", "count": 0, "results": []}

                res = ls.execute_library_tool("dossier_topic", {"topic": "سجود السهو", "per_cell": 2})
                self.assertEqual(res.get("status"), "ok")
                self.assertIn("key_authorities", res, "dossier_topic لم يرجع key_authorities لأمهات المذاهب")
                hanbali_auth = res["key_authorities"].get("حنابلة") or res["key_authorities"].get("حنبلي") or []
                self.assertTrue(any(h.get("book_id") == 2437 for h in hanbali_auth),
                                "المغني لم يظهر في key_authorities للحنابلة")
            finally:
                ls.FTS_DIR, ls._INDEX, slm._library_source = orig_fts, orig_idx, orig_src
                ss.search, ss.search_headings, ss.is_available = orig_search, orig_head, orig_avail

    def test_editions_for_work_excludes_commentaries_and_parses_parenthesized_hadith_num(self):
        """لا يجوز حشر الشروح (عمدة القاري، شرح النووي) ضمن طبعات الأصل عند حسم book_ids،
        كما يجب استخراج أرقام الأحاديث المكتوبة بين قوسين بأرقام عربية مشرقية مثل (٥٧٢) -."""
        import hadith_takhrij as ht
        import book_identity as bi

        orig_resolve = bi.resolve_book
        try:
            bi.resolve_book = lambda name, db, limit=8: {
                "status": "resolved",
                "title": "صحيح البخاري - ط السلطانية",
                "book_ids": [1458, 1167],
                "candidates": [
                    {"book_id": 1458, "title": "صحيح البخاري - ط السلطانية"},
                    {"book_id": 1167, "title": "صحيح البخاري - ط طوق النجاة"},
                    {"book_id": 1946, "title": "عمدة القاري شرح صحيح البخاري"},
                    {"book_id": 5822, "title": "إرشاد الساري لشرح صحيح البخاري"},
                ],
            }
            eds = ht.editions_for_work("صحيح البخاري", "dummy.db")
            ids = [e["book_id"] for e in eds]
            self.assertEqual(set(ids), {1458, 1167},
                             f"editions_for_work أدخلت شروحًا ضمن طبعات البخاري: {eds}")
            self.assertEqual(ids[0], 1167,
                             f"يجب تقديم الطبعة الكاملة المصوّر #1167 على الناقصة #1458: {eds}")
        finally:
            bi.resolve_book = orig_resolve

        muslim_body = "(٥٧٢) - وحَدَّثَنَاه عَبْدُ اللَّهِ بْنُ عَبْدِ الرَّحْمَنِ: إِذَا شَكَّ أَحَدُكُمْ فِي صَلَاتِهِ فَلْيَتَحَرَّ الصَّوَابَ ثُمَّ لِيُتِمَّ عَلَيْهِ"
        self.assertEqual(ht.hadith_number_at(muslim_body, "فليتحر الصواب"), 572,
                         "hadith_number_at فشل في التقاط رقم الحديث (٥٧٢) من صحيح مسلم")

    def test_mcp_protocol_instructions_forwarding_and_strict_tool_contracts(self):
        """معيار MCP: يجب نقل result.instructions القادم من initialize إلى حلقة النموذج
        حتى في النمط المجرد، ويجب أن تحمل أوصاف الأدوات الحرجة إلزام البحث والتخريج
        قبل الإجابة من الذاكرة، وأن يستبعد hadith_number_at رموز الحواشي (¬١)."""
        import hadith_takhrij as ht
        import shamela_local_mcp as slm
        import server

        # 1) استبعاد إشارات حواشي طبعة عطاءات العلم (¬٤) عند استخراج رقم الحديث
        bukhari_body = "٤٠٠ - حدَّثنا مُسْلِمٌ (¬١). ٤٠١ - حدَّثنا عُثْمانُ (¬٤) قال: إِذا شَكَّ أَحَدُكُمْ فِي صَلاتِهِ فَلْيَتَحَرَّ الصَّوابَ"
        self.assertEqual(ht.hadith_number_at(bukhari_body, "فليتحر الصواب"), 401,
                         "hadith_number_at التقط رقم الحاشية (¬٤) بدل رقم الحديث ٤٠١")

        # 2) أوصاف الأدوات الحرجة تحمل أوامر صريحة بعدم الإجابة من الذاكرة والتخريج المباشر
        by_name = {t["name"]: t["description"]
                   for t in server._mcp_protocol_tools() if isinstance(t, dict) and t.get("name")}
        self.assertIn("before answering from memory", by_name["fiqh_dossier"].lower())
        self.assertIn("hadith_dossier", by_name["fiqh_dossier"])
        self.assertIn("start here", by_name["hadith_dossier"].lower())
        self.assertIn("before answering from memory", by_name["search_library"].lower())

        # 3) _mcp_model_loop يضع server_instructions في رسالة system حتى لو guidance=None
        captured = {}
        def fake_read(payload):
            captured["messages"] = payload.get("messages")
            return {"choices": [{"message": {"content": "ok"}}]}

        server._mcp_model_loop(
            key="k", model="m", request=None,
            messages=[{"role": "user", "content": "سؤال"}],
            tools=[{"type": "function", "function": {"name": "t"}}],
            mapping={}, guidance=None,
            server_instructions="MCP SERVER RULE: search first",
            read_fn=fake_read,
        )
        self.assertEqual(captured["messages"][0]["role"], "system")
        self.assertIn("MCP SERVER RULE", captured["messages"][0]["content"])

        # 4) mcp_open_session للخادم الداخلي يحفظ ALMOGHNI_MCP_GUIDE في _MCP_SERVER_INSTRUCTIONS
        clean, sess, _tools = server.mcp_open_session("http://127.0.0.1:8085/mcp")
        self.assertEqual(sess, "internal")
        self.assertTrue(server._MCP_SERVER_INSTRUCTIONS.get(clean),
                        "لم يُحفظ ALMOGHNI_MCP_GUIDE في _MCP_SERVER_INSTRUCTIONS عند فتح الجلسة")

    def test_citation_conjunction_and_takhrij_edition_priority_and_parallel_calls(self):
        """حادثة 2026-12-01 (22:47 — البحث الثالث):
        1) عطف صفحتين «بدائع الصنائع (1-172) و(1-173)» لا يجوز أن يختم «و» على كتاب «الأغاني والسيف اليماني»،
           بل يختم (1-173) على نفس الكتاب السابق (بدائع الصنائع)، ويزيل واو العطف من «والمغني...».
        2) hadith_takhrij._search_tier_batch يفضّل الطبعة الأولى المحسومة (editions[0]) على الطبعات الثانوية.
        3) _mcp_model_loop ينفذ tool_calls المتعددة في نفس الجولة بالتوازي مع حفظ الترتيب."""
        import time
        import hadith_takhrij as ht
        import shamela_local_mcp as slm
        import server

        # 1) منع ختم «و» على كتاب مختلف وإسناد «و(1-173)» للكتاب السابق
        orig_resolve_book = slm.resolve_book
        orig_bi = server._book_identity_resolve
        try:
            def fake_resolve(q):
                qs = (q or "").strip()
                if qs in ("#2874", "بدائع الصنائع في ترتيب الشرائع", "بدائع الصنائع في ترتيب الشرائع للكاساني"):
                    return {"status": "ok", "book_id": 2874, "title": "بدائع الصنائع في ترتيب الشرائع",
                            "author": "الكاساني", "rel_path": "14/2874", "parts_count": 7}
                if qs in ("#2437", "المغني لابن قدامة", "المغني لابن قدامة - ت التركي", "المغني"):
                    return {"status": "ok", "book_id": 2437, "title": "المغني لابن قدامة - ت التركي",
                            "author": "ابن قدامة", "rel_path": "17/2437", "parts_count": 15}
                if qs == "و":
                    return {"status": "ok", "book_id": 3707, "title": "جولة في كتابي (الأغاني) و (السيف اليماني)",
                            "author": "محمد المجذوب", "rel_path": "32/3707", "parts_count": 1}
                return {"status": "not_found"}

            slm.resolve_book = fake_resolve
            server._book_identity_resolve = lambda name: {}
            sample = "انظر: بدائع الصنائع في ترتيب الشرائع للكاساني (1-172) و(1-173)، والمغني لابن قدامة - ت التركي (2-403)."
            stamped, unres = server.enrich_unstamped_citations(sample)
            self.assertNotIn("3707", stamped,
                             f"ختم حرف العطف «و» خطأً على كتاب المجذوب: {stamped}")
            self.assertNotIn("الأغاني", stamped)
            self.assertEqual(stamped.count('data-book-id="2874"'), 2,
                             f"لم يُختم الموضع المعطوف و(1-173) على بدائع الصنائع: {stamped}")
            self.assertIn('data-book-id="2437"', stamped,
                          f"لم يُحلّ «والمغني لابن قدامة - ت التركي (2-403)» بعد نزع واو العطف: {stamped}")
        finally:
            slm.resolve_book = orig_resolve_book
            server._book_identity_resolve = orig_bi

        # 2) _search_tier_batch يفضل الطبعة الأولى المحسومة (1458) على الطبعة الثانوية (1228)
        orig_eds, orig_search, orig_pb = ht.editions_for_work, ht._search, ht._page_body
        try:
            ht.editions_for_work = lambda w, db: [
                {"book_id": 1458, "title": "صحيح البخاري - ط السلطانية"},
                {"book_id": 1228, "title": "صحيح البخاري - ن عطاءات العلم"},
            ] if w == "صحيح البخاري" else []
            class _FakeSearch:
                def search(self, q, mode="phrase", book_ids=None, limit=12):
                    return {"status": "ok", "results": [
                        {"book_id": 1228, "title": "صحيح البخاري - ن عطاءات العلم",
                         "part": "1", "page_num": 240, "page_id": 1228000240, "snippet": "فليتحر الصواب"},
                        {"book_id": 1458, "title": "صحيح البخاري - ط السلطانية",
                         "part": "1", "page_num": 90, "page_id": 1458000090, "snippet": "فليتحر الصواب"},
                    ]}
            ht._search = lambda: _FakeSearch()
            ht._page_body = lambda bid, p, pt: "401 - إذا شك أحدكم في صلاته فليتحر الصواب فليتم عليه"
            hits = ht._search_tier_batch([("صحيح البخاري", "البخاري")], "فليتحر الصواب", "dummy.db")
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]["book_id"], 1458,
                             f"فضّل طبعة ثانوية ({hits[0]['book_id']}) على الطبعة الأولى المحسومة 1458")
        finally:
            ht.editions_for_work, ht._search, ht._page_body = orig_eds, orig_search, orig_pb

        # 3) _mcp_model_loop ينفّذ tool_calls المتعددة بالتوازي ويحفظ الترتيب
        orig_disp = server._mcp_dispatch
        try:
            def slow_disp(name, args, req):
                time.sleep(0.12)
                return {"n": args.get("i")}
            server._mcp_dispatch = slow_disp
            turn = [0]
            tool_order = []
            def fake_read(payload):
                turn[0] += 1
                if turn[0] == 1:
                    return {"choices": [{"message": {"content": "", "tool_calls": [
                        {"id": f"c{i}", "function": {"name": "m0_t", "arguments": f'{{"i": {i}}}'}}
                        for i in range(4)
                    ]}}]}
                tool_order.extend([m["tool_call_id"] for m in payload["messages"] if m.get("role") == "tool"])
                return {"choices": [{"message": {"content": "done"}}]}
            t0 = time.time()
            res = server._mcp_model_loop(
                key="k", model="m", request=None,
                messages=[{"role": "user", "content": "q"}],
                tools=[{"type": "function", "function": {"name": "m0_t"}}],
                mapping={"m0_t": {"name": "t", "url": "http://127.0.0.1:8085/mcp", "session": "internal"}},
                read_fn=fake_read,
            )
            dt = time.time() - t0
            self.assertEqual(tool_order, ["c0", "c1", "c2", "c3"])
            self.assertLess(dt, 0.35, f"تنفيذ 4 أدوات استغرق {dt:.2f}s (تسلسلي بدل متوازٍ)")
        finally:
            server._mcp_dispatch = orig_disp

    def test_realign_stamps_never_hijacks_author_ahmed_and_fiqh_dossier_5000_auth_budget(self):
        """حادثة 2026-12-01 (23:52 — fn8 وfn20):
        1) _realign_citation_stamps لا يجوز أن يلتقط كلمة «أحمد» في اسم مؤلف أو محقق أو كتاب فقهي
           فيبدّل الختم إلى «مسند أحمد» ويمسح اسم الكتاب فيترك (3-189) عاريًا.
        2) fiqh_dossier يمنح أمهات المذاهب (key_authorities) ميزانية 5000 حرف لعدم بتر الرد عن حكاية الخلاف."""
        import shamela_local_mcp as slm
        import server

        orig_resolve = slm.resolve_book
        try:
            slm.resolve_book = lambda q: (
                {"status": "ok", "book_id": 6193, "title": "مسند أحمد - ط الرسالة",
                 "author": "أحمد بن حنبل", "rel_path": "06/6193"}
                if "مسند أحمد" in str(q) else {"status": "not_found"}
            )
            html_in = (
                '<li id="fn20"><sup><small>(٢٠)</small></sup> ينظر: '
                '<span class="cit-src" data-book="حاشية السندي على البخاري" '
                'data-rel-path="07/9001" data-book-id="9001" data-part="3" data-page="189" data-quote="">'
                'حاشية السندي (ت أحمد) على البخاري (3-189)</span>، وفيه احتجاج الحنفية.</li>'
            )
            out = server._realign_citation_stamps(html_in)
            self.assertNotIn('data-book-id="6193"', out,
                             f"اختطف _realign_citation_stamps حاشية تحتوي «أحمد» وحولها إلى مسند أحمد: {out}")
            self.assertIn("حاشية السندي", out,
                          f"مسح _realign_citation_stamps اسم الكتاب وترك الموضع عاريًا: {out}")
        finally:
            slm.resolve_book = orig_resolve

        # 2) التأكد من أن fiqh_dossier يعطي key_authorities ميزانية 10000 حرف،
        # ويقدّم mandatory_next_steps لأول القاموس، وأن mcp_call_tool يسمح حتى 200,000 حرف
        with open(os.path.join(ROOT, "web_ui/shamela_local_mcp.py"), encoding="utf-8") as fh:
            src_slm = fh.read()
        self.assertIn("_auth_b = 5000 if brief else 10000", src_slm)

        # اختبار ترتيب المفاتيح في fiqh_dossier (mandatory_next_steps أول مفتاح)
        import library_search
        orig_get_idx = library_search.get_index
        try:
            class _FakeIdx:
                def dossier_topic(self, topic, per_cell=2, death_max=None):
                    return {
                        "status": "ok", "topic": topic,
                        "key_authorities": {}, "encyclopedia_entries": [],
                        "headings": [], "layers": [], "note": "",
                    }
            library_search.get_index = lambda: _FakeIdx()
            d_out = slm.fiqh_dossier("سجود السهو", brief=False)
            self.assertEqual(list(d_out.keys())[0], "mandatory_next_steps",
                             f"يجب أن يكون mandatory_next_steps أول مفتاح في fiqh_dossier، الموجود: {list(d_out.keys())[:4]}")
        finally:
            library_search.get_index = orig_get_idx

        # اختبار سقف mcp_call_tool الداخلي 200,000 حرف
        orig_disp = server._mcp_dispatch
        try:
            server._mcp_dispatch = lambda n, a, r: {"big": "أ" * 120000}
            out_tool = server.mcp_call_tool("http://127.0.0.1:8085/mcp", "internal", "fiqh_dossier", {})
            self.assertGreater(len(out_tool), 100000, f"قُصّت نتيجة mcp_call_tool قبل 200,000 حرف (طولها {len(out_tool)})")
        finally:
            server._mcp_dispatch = orig_disp

    def test_five_fixes_1_10_940_editions_raqam_majmu_abu_yala_plan_box(self):
        """حادثة 2026-12-02 00:37 (مراجعة الأبحاث الأربعة على 1.10.939):
        1) صيغة «صحيح مسلم، رقم (570)(2-83)» و«صحيح البخاري، ط السلطانية، رقم (1226)(2-68)» تُختم
           ولا تسقط في unresolved بسبب قوس رقم (570) الملتصق بـ (2-83).
        2) «صحيح مسلم (2-84)» لا يُختم على «مختصر صحيح مسلم للمنذري»، بل على أصل صحيح مسلم،
           و«كشاف القناع (1-409)» في سياق سجود السهو يختار الطبعة التي فيها سجود السهو لا باب التيمم.
        3) «القاضي أبي يعلى» / «الروايتين والوجهين لأبي يعلى» لا يُختطف إلى «مسند أبي يعلى الموصلي».
        4) «المجموع» لا يمتنع عن الحسم أمام «المجموع اللفيف» (مجلد 1 أدب).
        5) _mcp_plan_to_html لا يُبقي أسماء الأدوات التقنية m0_* ولا يكسر <i> بسبب نجمة القائمة * ."""
        import shamela_local_mcp as slm
        import server

        # 1 + 2: صيغة رقم (570)(2-83) ومنع مختصر صحيح مسلم + اختيار طبعة كشاف القناع المطابقة للسياق
        orig_resolve = slm.resolve_book
        orig_ident = server._book_identity_resolve
        orig_dir = slm._dir_for_rel
        orig_get_page = slm.get_page
        try:
            _books = {
                "683": {"status": "ok", "book_id": 683, "title": "صحيح مسلم - ط التركية",
                        "author": "مسلم", "rel_path": "06/683", "volumes": 8},
                "5377": {"status": "ok", "book_id": 5377, "title": "مختصر صحيح مسلم للمنذري ت الألباني",
                         "author": "عبد العظيم المنذري", "rel_path": "06/5377", "volumes": 3},
                "1458": {"status": "ok", "book_id": 1458, "title": "صحيح البخاري - ط السلطانية",
                         "author": "البخاري", "rel_path": "06/1458", "volumes": 10},
                "598": {"status": "ok", "book_id": 598, "title": "كشاف القناع عن متن الإقناع - ط وزارة العدل",
                        "author": "البهوتي", "rel_path": "17/598", "volumes": 16},
                "5792": {"status": "ok", "book_id": 5792, "title": "كشاف القناع عن متن الإقناع - ت مصيلحي",
                         "author": "البهوتي", "rel_path": "17/5792", "volumes": 6},
                "172": {"status": "ok", "book_id": 172, "title": "مسند أبي يعلى - ت السناري",
                        "author": "أبو يعلى الموصلي", "rel_path": "06/172", "volumes": 10},
                "4940": {"status": "ok", "book_id": 4940, "title": "الروايتين والوجهين - المسائل الفقهية منه",
                         "author": "القاضي أبو يعلى ابن الفراء", "rel_path": "17/4940", "volumes": 3},
            }

            def fake_resolve(q):
                qs = str(q or "").strip()
                if qs.startswith("#"):
                    return _books.get(qs[1:], {"status": "not_found"})
                if "صحيح مسلم" in qs and "مختصر" not in qs:
                    # تحاكي خطأ إرجاع المختصر أولًا عند الفحص الضبابي
                    return _books["5377"]
                if "صحيح البخاري" in qs:
                    return _books["1458"]
                if "كشاف القناع" in qs:
                    return _books["598"]
                if "مسند أبي يعلى" in qs:
                    return _books["172"]
                if "الروايتين" in qs:
                    return _books["4940"]
                return {"status": "not_found"}

            def fake_ident(q, *a, **kw):
                qs = str(q or "")
                if "صحيح مسلم" in qs and "مختصر" not in qs:
                    return {"status": "resolved", "confidence": 0.99, "book_ids": [683]}
                if "صحيح البخاري" in qs:
                    return {"status": "resolved", "confidence": 0.99, "book_ids": [1458]}
                if "كشاف القناع" in qs:
                    return {"status": "resolved", "confidence": 0.99, "book_ids": [598, 5792]}
                if "الروايتين" in qs:
                    return {"status": "resolved", "confidence": 0.99, "book_ids": [4940]}
                return {"status": "not_found", "candidates": []}

            def fake_get_page(bid, page_num, part=None):
                if int(bid) == 598 and int(page_num) == 409:
                    return {"status": "ok", "page": {"body": "باب التيمم: يتكرر نبشها جاز التيمم بترابها"}}
                if int(bid) == 5792 and int(page_num) == 409:
                    return {"status": "ok", "page": {"body": "باب سجود السهو محله ندبًا قبل السلام إلا إذا سلم عن نقص"}}
                if int(bid) == 683 and int(page_num) == 83:
                    return {"status": "ok", "page": {"body": "٨٥ - (٥٧٠) حديث عبد الله بن بحينة قام في الركعتين"}}
                if int(bid) == 1458 and int(page_num) == 68:
                    return {"status": "ok", "page": {"body": "١٢٢٦ - حدثنا عبد الله بن يوسف عن ابن بحينة"}}
                return {"status": "not_found"}

            slm.resolve_book = fake_resolve
            server._book_identity_resolve = fake_ident
            slm._dir_for_rel = lambda rel: "/tmp" if rel else None
            slm.get_page = fake_get_page

            sample = (
                '<p>علّل البهوتي أن محل سجود السهو ندبًا قبل السلام إلا إذا سلّم عن نقص<sup><small>(١)</small></sup>.</p>\n'
                '<p>وحديث ابن بحينة في ترك التشهد الأول<sup><small>(٢)</small></sup> و<sup><small>(٣)</small></sup>.</p>\n'
                '<p>وقال القاضي أبو يعلى في الروايتين إن السجود قبل السلام في النقصان<sup><small>(٤)</small></sup>.</p>\n'
                '<hr><ol>\n'
                '<li id="fn1"><sup><small>(١)</small></sup> ينظر: كشاف القناع عن متن الإقناع للبهوتي (1-409).</li>\n'
                '<li id="fn2"><sup><small>(٢)</small></sup> انظر: صحيح مسلم، رقم (570)(2-83).</li>\n'
                '<li id="fn3"><sup><small>(٣)</small></sup> انظر: صحيح البخاري، ط السلطانية، رقم (1226)(2-68).</li>\n'
                '<li id="fn4"><sup><small>(٤)</small></sup> ينظر: الروايتين والوجهين للقاضي أبي يعلى (1-147).</li>\n'
                '</ol>'
            )
            stamped, unres = server.enrich_unstamped_citations(sample)
            self.assertEqual(unres, 0, f"سقطت حواشٍ صحيحة في unresolved={unres}:\n{stamped}")
            # fn1 يجب أن يختار طبعة ت مصيلحي (#5792) التي فيها سجود السهو لا #598 التيمم!
            self.assertIn('data-book-id="5792"', stamped,
                          f"ختم كشاف القناع (1-409) على طبعة التيمم #598 بدل طبعة سجود السهو #5792:\n{stamped}")
            # fn2 لا يُختم على مختصر المنذري #5377، بل #683 صحيح مسلم
            self.assertIn('data-book-id="683"', stamped, f"لم يُختم صحيح مسلم رقم (570)(2-83):\n{stamped}")
            self.assertNotIn('data-book-id="5377"', stamped, f"خُتم صحيح مسلم على مختصر المنذري:\n{stamped}")
            # fn3 يُختم صحيح البخاري رقم (1226)(2-68)
            self.assertIn('data-book-id="1458"', stamped, f"لم يُختم صحيح البخاري ط السلطانية رقم (1226)(2-68):\n{stamped}")
            # fn4 لا يُختطف إلى مسند أبي يعلى #172
            self.assertNotIn('data-book-id="172"', stamped,
                             f"اختُطفت إحالة القاضي أبي يعلى إلى مسند أبي يعلى الموصلي #172:\n{stamped}")
            self.assertIn('data-book-id="4940"', stamped, f"لم تُختم إحالة القاضي أبي يعلى على #4940:\n{stamped}")
        finally:
            slm.resolve_book = orig_resolve
            server._book_identity_resolve = orig_ident
            slm._dir_for_rel = orig_dir
            slm.get_page = orig_get_page

        # 5: _mcp_plan_to_html يخفي بادئات m0_* ولا يكسر <i> بسبب نجمة القائمة *
        plan_md = (
            "### المحور الأول\n"
            "* **المسار والأداة:** `m0_fiqh_dossier` أولًا ثم `m0_hadith_dossier` و`m0_verify_batch`.\n"
            "* **الكتب:** (مثل: *المغني*، *المجموع*، *بداية المجتهد*).\n"
        )
        plan_html = server._mcp_plan_to_html(plan_md)
        self.assertNotIn("m0_", plan_html, f"تسرّبت بادئة الأداة التقنية m0_ لخطة البحث:\n{plan_html}")
        self.assertNotIn("<i> <b>", plan_html, f"كسرت نجمة القائمة وسم <i>:\n{plan_html}")
        self.assertNotIn("*بداية المجتهد*", plan_html, f"بقيت نجمة ماركداون غير محوّلة:\n{plan_html}")
        self.assertIn("<i>المغني</i>", plan_html)

        # 4: عند طلب فتح «المجموع» مع part=4 (عبر /api/book/page)، يُستبعد «المجموع اللفيف» (مجلد 1)
        # ويُحسم للنووي (#1618 ذي الـ 9 مجلدات) بدل 404.
        import asyncio
        res_pg = asyncio.run(server.get_book_page(book_title="المجموع", part="4", page_num=155))
        self.assertIn("المجموع", res_pg.get("book_title") or "")
        self.assertNotIn("اللفيف", res_pg.get("book_title") or "")

    def test_mcp_secrets_1_10_942_khilaf_shuruh_citation_section_scope_and_attribution(self):
        """ترقية 1.10.942 بأسرار الشاملة وخزانة المعارف:
        1) library_search.dossier_topic يعيد شريحة khilaf_and_shuruh (فتح الباري/شرح النووي/المغني/بداية المجتهد/الإشراف/نيل الأوطار)
           وينفّذ البحث بالتوازي الداخلي.
        2) fiqh_dossier يرفق نصوص khilaf_and_shuruh بميزانية 10000 حرف وحقل citation جاهز بالطبعة والرقم.
        3) read_pages_batch يدعم scope='section' لقراءة الفصل كاملًا من فهرس الكتاب ويعيد citation_ready.
        4) ALMOGHNI_MCP_GUIDE ينص على نسبة القول لقائله لا لناقله واستخدام citation الجاهز وscope='section'."""
        import library_search
        import shamela_local_mcp as slm
        import server

        # 1) _KHILAF_SHURUH_IDS موجود ويضم أمهات شروح الحديث والخلاف العالي
        k_ids = getattr(library_search.LibraryIndex, "_KHILAF_SHURUH_IDS", None)
        self.assertIsNotNone(k_ids, "يجب تعريف _KHILAF_SHURUH_IDS في LibraryIndex")
        for must_id in (1455, 1473, 2437, 5841, 8155, 1113):
            self.assertIn(must_id, k_ids)

        # 2) fiqh_dossier يرفق نص khilaf_and_shuruh مع حقل citation الجاهز
        orig_get_idx = library_search.get_index
        orig_gp = slm.get_page
        try:
            class _FakeIdx:
                def dossier_topic(self, topic, per_cell=2, death_max=None):
                    return {
                        "status": "ok", "topic": topic,
                        "khilaf_and_shuruh": [{
                            "book_id": 1455, "title": "فتح الباري بشرح البخاري - ط السلفية",
                            "author": "ابن حجر العسقلاني", "part": "3", "page_num": 94, "page_id": 1761,
                        }],
                        "key_authorities": {}, "encyclopedia_entries": [],
                        "headings": [], "layers": [], "note": "",
                    }
            library_search.get_index = lambda: _FakeIdx()
            slm.get_page = lambda bid, pn, part=None: {
                "status": "ok",
                "book": {"book_id": int(bid), "title": "فتح الباري بشرح البخاري - ط السلفية", "author": "ابن حجر العسقلاني"},
                "page": {"part": str(part or "3"), "page_num": int(pn), "body": "قول ابن حجر في سجود السهو " * 120, "footnotes": ""},
                "citation": {"book_id": int(bid), "book_title": "فتح الباري بشرح البخاري - ط السلفية", "part": "3", "page_num": 94},
            }
            d_out = slm.fiqh_dossier("سجود السهو", brief=False)
            self.assertIn("khilaf_and_shuruh", d_out)
            ks0 = d_out["khilaf_and_shuruh"][0]
            self.assertIn("text", ks0, "لم يُرفق نص الصفحة لـ khilaf_and_shuruh")
            self.assertIn("citation", ks0, "لم يُرفق حقل citation الجاهز بالطبعة والرقم")
            self.assertIn("فتح الباري", ks0["citation"])
            self.assertIn("3-94", ks0["citation"])
            self.assertIn("#1455", ks0["citation"])
        finally:
            library_search.get_index = orig_get_idx
            slm.get_page = orig_gp

        # 3) read_pages_batch يدعم scope='section' لقراءة صفحات الفصل كاملًا من الفهرس
        orig_rb = slm._readable_book
        orig_gp2 = slm.get_page
        orig_ih = slm.get_issue_heading
        orig_cw = slm._cached_book_coverage_warning
        try:
            fake_entries = [
                {"part": "3", "page_num": 93, "page_id": 10, "seq": 10},
                {"part": "3", "page_num": 94, "page_id": 11, "seq": 11},
                {"part": "3", "page_num": 95, "page_id": 12, "seq": 12},
                {"part": "3", "page_num": 96, "page_id": 13, "seq": 13},
            ]
            slm._readable_book = lambda b: {
                "entries": fake_entries,
                "toc": lambda: [
                    {"title_text": "باب ما جاء في السهو", "page_id": 10},
                    {"title_text": "باب آخر", "page_id": 13},
                ],
            }
            slm.get_page = lambda b, pn, part=None: {
                "status": "ok",
                "book": {"book_id": 1455, "title": "فتح الباري بشرح البخاري - ط السلفية", "author": "ابن حجر العسقلاني"},
                "page": {"part": "3", "page_num": int(pn), "body": f"محتوى الصفحة {pn}", "footnotes": ""},
                "citation": {"book_id": 1455, "book_title": "فتح الباري بشرح البخاري - ط السلفية", "part": "3", "page_num": int(pn)},
            }
            slm.get_issue_heading = lambda b, pn, part=None: {"status": "ok", "heading": {"title": "باب ما جاء في السهو"}}
            slm._cached_book_coverage_warning = lambda k: None

            rb_out = slm.read_pages_batch([{"book": "1455", "part": "3", "page_num": 94, "scope": "section"}])
            self.assertEqual(rb_out.get("status"), "ok")
            it0 = rb_out["items"][0]
            self.assertIn("محتوى الصفحة 93", it0["body"])
            self.assertIn("محتوى الصفحة 94", it0["body"])
            self.assertIn("محتوى الصفحة 95", it0["body"])
            self.assertNotIn("محتوى الصفحة 96", it0["body"], "تجاوز scope=section حدود الباب إلى الباب التالي")
            self.assertIn("#1455", it0.get("citation_ready") or "")
        finally:
            slm._readable_book = orig_rb
            slm.get_page = orig_gp2
            slm.get_issue_heading = orig_ih
            slm._cached_book_coverage_warning = orig_cw

        # 4) ALMOGHNI_MCP_GUIDE يحتوي قاعدة نسبة القول لقائله وkhilaf_and_shuruh وscope='section'
        guide = server.ALMOGHNI_MCP_GUIDE
        self.assertIn("khilaf_and_shuruh", guide)
        self.assertIn("scope", guide)
        self.assertIn("OWN VIEW vs REPORTED VIEW", guide)

    def test_dossier_relaxed_query_fallback_1_10_943(self):
        """
        حالة ذهبية (1.10.943): عند البحث بعبارة فقهية طويلة تحوي معطوفات طرفية مثل
        «سجود السهو قبل السلام وبعده»، يجب ألا تسقط 8 من 9 كتب في khilaf_and_shuruh
        بسبب واو «وبعده»؛ بل يتدرّج البحث تلقائيًا إلى العبارة المحورية مع بقاء المطابقة
        الأدق في المقدمة.
        """
        from web_ui import library_search as ls

        class _FakeLib:
            _KHILAF_SHURUH_IDS = ls.LibraryIndex._KHILAF_SHURUH_IDS
            _ENCYCLOPEDIA_IDS = []
            _DOSSIER_LAYERS = []
            _MADHHAB_CATS = {"حنبلي": ["الفقه الحنبلي"]}
            _edition_key = staticmethod(ls.LibraryIndex._edition_key)
            _authority_ids_for_madhhab = lambda self, m: [5792, 2437, 819] if m == "حنبلي" else []

            def search_headings(self, *a, **kw):
                return {"results": []}

            def search(self, query, mode="phrase", book_ids=None, **kw):
                bids = list(book_ids or [])
                q = query.strip()
                # الصيغة الكاملة بـ«وبعده» تطابق فتح الباري فقط (مثل الواقع الحي تمامًا)
                if "وبعده" in q:
                    if 1455 in bids:
                        return {"results": [{"book_id": 1455, "title": "فتح الباري", "author": "ابن حجر", "part": "3", "page_num": 94}]}
                    return {"results": []}
                # الصيغة المخففة بدون «وبعده» تطابق بقية الشروح وكتب الخلاف العالي والأمهات
                if "سجود السهو" in q:
                    catalog = {
                        1455: ("فتح الباري", "ابن حجر", "3", 94),
                        1473: ("شرح النووي على مسلم", "النووي", "5", 61),
                        2437: ("المغني لابن قدامة", "ابن قدامة", "2", 420),
                        5841: ("بداية المجتهد", "ابن رشد", "1", 190),
                        1478: ("الاستذكار", "ابن عبد البر", "2", 310),
                        5792: ("كشاف القناع", "البهوتي", "1", 409),
                        819: ("الإنصاف", "المرداوي", "2", 145),
                    }
                    out = []
                    for b in bids:
                        if b in catalog:
                            t, a, p, pn = catalog[b]
                            out.append({"book_id": b, "title": t, "author": a, "part": p, "page_num": pn})
                    return {"results": out}
                return {"results": []}

        # نربط الدالة الأصلية dossier_topic بالنسخة الوهمية
        fake = _FakeLib()
        fake.dossier_topic = ls.LibraryIndex.dossier_topic.__get__(fake, _FakeLib)
        out = fake.dossier_topic("سجود السهو قبل السلام وبعده")
        ks = out.get("khilaf_and_shuruh") or []
        ks_ids = [r["book_id"] for r in ks]
        self.assertGreaterEqual(len(ks_ids), 5, f"يجب أن تعود 5 كتب خلاف/شروح على الأقل بعد التخفيف التدريجي، العائد: {ks_ids}")
        self.assertEqual(ks_ids[0], 1455, "المطابقة الأدق (فتح الباري) يجب أن تبقى أولاً")
        self.assertIn(1473, ks_ids)
        self.assertIn(2437, ks_ids)
        self.assertIn(5841, ks_ids)
        ka_hanbali = (out.get("key_authorities") or {}).get("حنبلي") or []
        self.assertGreaterEqual(len(ka_hanbali), 2, f"يجب أن تعود أمهات المذهب بعد التخفيف التدريجي، العائد: {ka_hanbali}")

    def test_mcp_citation_markdown_notice_sahihayn_quota_and_ui_1_10_944(self):
        """
        حالة ذهبية (1.10.944): ضبط إحالات MCP المغني على مستوى دقة الشاملة:
        1) citation_markdown حتمي بصيغة [العنوان (ج-ص)](#almoghni-book/book_id/part/page) في كل أداة.
        2) حقل notice إلزامي في صدر كل رد أداة + تحديث ALMOGHNI_MCP_GUIDE.
        3) حصة إلزامية للصحيحين (1458/683/1481) في hadith_loci فلا تسقط أحاديث الصحيحين
           (مثل ابن بحينة وعمران بن حصين) تحت المستخرجات والشروح.
        4) واجهة chat.js تحوّل #almoghni-book/{id}/{part}/{page} إلى رابط .mcp-book-ref يفتح openBookReader.
        """
        from web_ui import shamela_local_mcp as slm
        from web_ui import library_search as ls
        from web_ui import server

        # 1) دالة _format_markdown_citation و_MCP_TOOL_NOTICE
        self.assertTrue(hasattr(slm, "_format_markdown_citation"), "يجب تعريف _format_markdown_citation")
        self.assertTrue(hasattr(slm, "_MCP_TOOL_NOTICE"), "يجب تعريف _MCP_TOOL_NOTICE")
        md = slm._format_markdown_citation("فتح الباري بشرح البخاري - ط السلفية", "3", 94, 1455)
        self.assertEqual(md, "[فتح الباري بشرح البخاري - ط السلفية (3-94)](#almoghni-book/1455/3/94)")
        self.assertIn("citation_markdown", slm._MCP_TOOL_NOTICE)
        self.assertIn("#almoghni-book/", slm._MCP_TOOL_NOTICE)

        # 2) read_pages_batch يرجع notice وcitation_markdown لكل عنصر
        orig_rb, orig_gp, orig_ih, orig_cw = (
            slm._readable_book, slm.get_page, slm.get_issue_heading, slm._cached_book_coverage_warning
        )
        try:
            slm._readable_book = lambda b: {
                "status": "ok", "book_id": 8155,
                "title": "الإشراف على مذاهب العلماء لابن المنذر", "author": "ابن المنذر",
            }
            slm.get_page = lambda b, pn, part=None: {
                "status": "ok",
                "book": {"book_id": 8155, "title": "الإشراف على مذاهب العلماء لابن المنذر", "author": "ابن المنذر"},
                "page": {"part": "2", "page_num": int(pn), "body": "افترق أهل العلم في سجود السهو أربع فرق", "footnotes": ""},
                "citation": {"book_id": 8155, "part": "2", "page_num": int(pn)},
            }
            slm.get_issue_heading = lambda b, pn, part=None: {"status": "ok", "heading": {"title": "باب سجود السهو"}}
            slm._cached_book_coverage_warning = lambda k: None
            rpb = slm.read_pages_batch([{"book": "8155", "part": "2", "page_num": 72}])
            self.assertIn("notice", rpb)
            self.assertEqual(list(rpb.keys())[0], "notice")
            self.assertEqual(
                rpb["items"][0].get("citation_markdown"),
                "[الإشراف على مذاهب العلماء لابن المنذر (2-72)](#almoghni-book/8155/2/72)",
            )
        finally:
            slm._readable_book = orig_rb
            slm.get_page = orig_gp
            slm.get_issue_heading = orig_ih
            slm._cached_book_coverage_warning = orig_cw

        # 3) حصة إلزامية للصحيحين في hadith_loci: حتى لو لم يُرجِع البحث العام في كتب السنة إلا المستخرجات
        class _FakeHadithIdx:
            _SAHIHAYN_IDS = getattr(ls.LibraryIndex, "_SAHIHAYN_IDS", [])
            meta = {
                1228: {"title": "صحيح البخاري - ن عطاءات العلم", "author": "البخاري", "death": 256},
                1481: {"title": "صحيح مسلم - ت عبد الباقي", "author": "مسلم", "death": 261},
                1893: {"title": "مستخرج الطوسي", "author": "الطوسي", "death": 312},
            }

            def search(self, query, mode="phrase", categories=None, book_ids=None, limit=20, **kw):
                if book_ids:
                    out = []
                    if 1228 in book_ids:
                        out.append({"book_id": 1228, "page_id": 617, "title": "صحيح البخاري - ن عطاءات العلم",
                                    "author": "البخاري", "author_death_hijri": 256, "part": "1", "page_num": 617})
                    if 1481 in book_ids:
                        out.append({"book_id": 1481, "page_id": 399, "title": "صحيح مسلم - ت عبد الباقي",
                                    "author": "مسلم", "author_death_hijri": 261, "part": "1", "page_num": 399})
                    return {"results": out}
                if categories == ["كتب السنة"]:
                    return {"results": [{"book_id": 1893, "page_id": 322, "title": "مستخرج الطوسي",
                                         "author": "الطوسي", "author_death_hijri": 312, "part": "2", "page_num": 322}]}
                return {"results": []}

        fake_h = _FakeHadithIdx()
        fake_h.hadith_loci = ls.LibraryIndex.hadith_loci.__get__(fake_h, _FakeHadithIdx)
        # نُعطّل سلّم hadith_takhrij مؤقتًا لمحاكاة حالة فشله مع «ابن بحينة»
        import hadith_takhrij as _ht
        orig_tk = _ht.takhrij
        try:
            _ht.takhrij = lambda *a, **kw: {"identity": {}, "found": []}
            loci = fake_h.hadith_loci("ابن بحينة سجود السهو", limit=8)
        finally:
            _ht.takhrij = orig_tk
        usul_ids = [r["book_id"] for r in (loci.get("groups") or {}).get("أصول") or []]
        self.assertIn(1228, usul_ids, f"يجب أن يدخل صحيح البخاري في أصول hadith_loci، العائد: {usul_ids}")
        self.assertIn(1481, usul_ids, f"يجب أن يدخل صحيح مسلم في أصول hadith_loci، العائد: {usul_ids}")
        self.assertEqual(usul_ids[0], 1228, "يجب أن يتقدم صحيح البخاري على المستخرجات")

        # 4) ALMOGHNI_MCP_GUIDE + chat.js يدعمان روابط #almoghni-book/ الحية
        self.assertIn("citation_markdown", server.ALMOGHNI_MCP_GUIDE)
        self.assertIn("#almoghni-book/", server.ALMOGHNI_MCP_GUIDE)
        with open("web_ui/static/js/chat.js", "r", encoding="utf-8") as fh:
            js = fh.read()
        self.assertIn("_localBookRefLinks", js)
        self.assertIn("mcp-book-ref", js)
        self.assertIn("#almoghni-book/", js)

    def test_strip_procedural_meta_sections_and_guided_prompt_1_10_945(self):
        """
        حالة ذهبية (1.10.945): إزالة فقرات التبرير الإجرائي من النمط الموجّه:
        1) _mcp_guidance_system و_MCP_PRINT_RULE لا يأمران بـ«ما تحقق وما تعذر»، بل يمنعان
           افتتاح البحث أو ختمه بالتبرير الإجرائي.
        2) _strip_procedural_meta_sections تحذف فقرة الصدر التبريرية (مثل «لم أستوفِ في هذا الجواب...
           لم أفتح أبواب الأمهات...») وقسم الخاتمة («خامسًا: خلاصة ما تحقق وما تعذر...») وتبقي
           صلب البحث العلمي وحواشيه سليمة.
        """
        from web_ui import server

        class _Req:
            plan_indexes = True
            research_anchors = True
            tools_manager = True
            print_format = True

        gs = server._mcp_guidance_system(_Req())
        self.assertNotIn("واختم ببيان ما تحقق منها وما تعذر", gs)
        self.assertIn("تبرير إجرائي", gs)
        self.assertIn("تبرير إجرائي", server._MCP_PRINT_RULE)
        self.assertTrue(hasattr(server, "_strip_procedural_meta_sections"),
                        "يجب تعريف الحارس الحتمي _strip_procedural_meta_sections")

        sample_html = (
            '<p style="text-indent:30px">لم أستوفِ في هذا الجواب كل ما في المسألة. '
            'قرأتُ ملف المسألة الفقهية وأحاديث الباب. ولم أفتح أبواب الأمهات لكل مذهب على حدة، '
            'ولم أبحث دعوى الإجماع بأداة الإجماع، ولم أفحص تغطية الكتب.</p>\n\n'
            '<p><b>أولًا: تحرير المسألة</b></p>\n'
            '<p style="text-indent:30px">اختلف الفقهاء في محل سجود السهو على خمسة أقوال.<sup><small>(١)</small></sup></p>\n'
            '<p><b>خامسًا: خلاصة ما تحقق وما تعذر</b></p>\n'
            '<p style="text-indent:30px">تحقق لي حصر الأقوال الخمسة، وتعذر أن أستوفي قراءة نصوص الأمهات '
            'ولم أتتبّع تخريجه بنفسي.<sup><small>(٢)</small></sup></p>\n'
            '<hr>\n<ol>\n'
            '<li id="fn1"><sup><small>(١)</small></sup> ينظر: طرح التثريب للعراقي (3-22).</li>\n'
            '<li id="fn2"><sup><small>(٢)</small></sup> ينظر: الدراية لابن حجر (1-207).</li>\n'
            '</ol>'
        )
        cleaned = server._strip_procedural_meta_sections(sample_html)
        self.assertNotIn("لم أستوفِ في هذا الجواب", cleaned)
        self.assertNotIn("خلاصة ما تحقق وما تعذر", cleaned)
        self.assertNotIn("تعذر أن أستوفي", cleaned)
        self.assertIn("أولًا: تحرير المسألة", cleaned)
        self.assertIn("اختلف الفقهاء في محل سجود السهو", cleaned)
        self.assertIn('id="fn1"', cleaned)
        self.assertNotIn('id="fn2"', cleaned, "يجب حذف الحاشية اليتيمة التي كانت حصرية في قسم «ما تعذر» المحذوف")

    def test_mcp_speed_cache_batch_hadith_and_slim_surface_1_10_947(self):
        """
        حالة ذهبية (1.10.947): الخطوة 1+2 (التسريع بالتوازي والـ Cache + ترشيق الأدوات):
        1) سطح /mcp رشيق (12 أداة غير متداخلة) مع بقاء _mcp_dispatch قابلًا للأسماء القديمة.
        2) _PAGE_CACHE يمنع إعادة قراءة الصفحة من القرص عند تكرار get_page.
        3) _attach_texts_parallel و_DOSSIER_CACHE موجودتان وعاملتان.
        4) hadith_dossier يدعم texts=[...] لتخريج عدة أحاديث بالتوازي في استدعاء واحد.
        """
        from web_ui import shamela_local_mcp as slm
        from web_ui import server

        # 1) السطح المنتقى (<= 30 أداة) + schema hadith_dossier يدعم texts
        tools = server._mcp_protocol_tools()
        names = [t["name"] for t in tools]
        self.assertLessEqual(len(names), 30)
        hd_spec = next(t for t in tools if t["name"] == "hadith_dossier")
        self.assertIn("texts", hd_spec["inputSchema"]["properties"],
                      "يجب أن تدعم مواصفة hadith_dossier معامل texts للتخريج الدفعي المتوازي")

        # 2) وجود _PAGE_CACHE و_DOSSIER_CACHE و_attach_texts_parallel
        self.assertTrue(hasattr(slm, "_PAGE_CACHE"), "يجب تعريف _PAGE_CACHE في shamela_local_mcp")
        self.assertTrue(hasattr(slm, "_DOSSIER_CACHE"), "يجب تعريف _DOSSIER_CACHE في shamela_local_mcp")
        self.assertTrue(hasattr(slm, "_attach_texts_parallel"), "يجب تعريف _attach_texts_parallel")

        # 3) التحقق من أن _PAGE_CACHE يخدم القراءة الثانية بلا إعادة استدعاء _readable_book
        calls = {"n": 0}
        orig_rb = slm._readable_book
        orig_res = slm.resolve_book
        slm._PAGE_CACHE.clear()
        try:
            def _fake_rb(b):
                calls["n"] += 1
                return {
                    "book_id": 999999,
                    "by_loc": {"1|10": [{"part": "1", "page_num": 10, "seq": 1, "page_id": 10}]},
                    "entries": [{"part": "1", "page_num": 10, "seq": 1, "page_id": 10}],
                    "fetch": lambda ms: [{"part": "1", "page_num": 10, "seq": 1, "body": "نص تجريبي محفوظ", "footnotes": ""}],
                }
            slm._readable_book = _fake_rb
            slm.resolve_book = lambda b: {"status": "ok", "book_id": 999999, "title": "كتاب تجريبي", "author": "مؤلف"}
            r1 = slm.get_page(999999, 10, "1")
            r2 = slm.get_page(999999, 10, "1")
            self.assertEqual(r1.get("status"), "ok")
            self.assertEqual(r2.get("status"), "ok")
            self.assertEqual(calls["n"], 1, f"يجب أن تُقرأ الصفحة من القرص مرة واحدة فقط ثم من _PAGE_CACHE، الفعلي: {calls['n']}")
        finally:
            slm._readable_book = orig_rb
            slm.resolve_book = orig_res
            slm._PAGE_CACHE.clear()

        # 4) التخريج الدفعي المتوازي في hadith_dossier(texts=[...])
        orig_single = getattr(slm, "_hadith_dossier_single", None)
        try:
            if orig_single is not None:
                slm._hadith_dossier_single = lambda q, limit=8, brief=False: {
                    "status": "ok", "text": q, "primary_sources": [{"title": f"أصل {q}"}]
                }
            batch_out = slm.hadith_dossier(texts=["حديث ابن بحينة", "حديث عمران بن حصين"])
            self.assertEqual(batch_out.get("status"), "ok")
            self.assertIn("notice", batch_out)
            self.assertEqual(batch_out.get("count"), 2)
            self.assertEqual(len(batch_out.get("items") or []), 2)
        finally:
            if orig_single is not None:
                slm._hadith_dossier_single = orig_single

    def test_mcp_fix_duplicate_citations_footnotes_bias_and_speed_1_10_948(self):
        """
        حالة ذهبية (1.10.948) لحادثة 2026-12-02 16:47:
        1) منع تكرار ختم cit-src مرتين في الحاشية الواحدة عند ورود رابط #almoghni-book
           بجانب الإحالة النصية، ومنع بقاء نص الماركداون الخام (#almoghni-book/...) في HTML الطباعة.
        2) توحيد الحواشي المتطابقة حرفيًا (نفس المصدر والجزء والصفحة بلا زيادة) وإعادة
           الترقيم بالتسلسل النظيف حتى لا تتكرر نفس الحاشية 10 مرات.
        3) ترتيب شريحة khilaf_and_shuruh بأولوية الأمهات (فتح الباري، شرح النووي، المغني،
           بداية المجتهد، الاستذكار، الإشراف...) بدل BM25 الخام حتى لا يهيمن «طرح التثريب» على الصدارة.
        4) دمج خلايا الطبقات الأربع لكل مذهب في استعلام واحد بدل 20 استعلامًا منفصلًا
           لرفع السرعة الفعلية على ويندوز (Lucene).
        """
        from web_ui import server
        from web_ui import library_search as ls

        # 1) فك روابط #almoghni-book المكررة قبل الختم + إزالة تكرار cit-src داخل الحاشية الواحدة
        raw_html = (
            '<p style="text-indent:30px">القول الأول في المسألة<sup><small>(١)</small></sup> '
            'والقول الثاني فيها<sup><small>(٢)</small></sup> '
            'وتكرار القول الأول<sup><small>(٣)</small></sup>.</p>\n'
            '<hr>\n<ol>\n'
            '<li id="fn1"><sup><small>(١)</small></sup> ينظر: طرح التثريب في شرح التقريب للعراقي (3-22) '
            '[(3-22)](#almoghni-book/3998/3/22).</li>\n'
            '<li id="fn2"><sup><small>(٢)</small></sup> ينظر: [فتح الباري بشرح البخاري - ط السلفية (3-93)](#almoghni-book/1455/3/93).</li>\n'
            '<li id="fn3"><sup><small>(٣)</small></sup> ينظر: طرح التثريب في شرح التقريب للعراقي (3-22) '
            '[(3-22)](#almoghni-book/3998/3/22).</li>\n'
            '</ol>'
        )
        self.assertTrue(hasattr(server, "_strip_almoghni_md_links_for_print"),
                        "يجب تعريف _strip_almoghni_md_links_for_print في server.py")
        stripped = server._strip_almoghni_md_links_for_print(raw_html)
        self.assertNotIn("#almoghni-book/", stripped,
                         "يجب ألا يبقى رابط #almoghni-book خامًا في طباعة HTML")
        self.assertEqual(stripped.count("(3-22)"), 2,
                         "يجب حذف التكرار المزدوج (3-22) [(3-22)](#almoghni-book/...) داخل كل حاشية")

        # 2) توحيد الحواشي المتطابقة وإزالة تكرار cit-src داخل <li> الواحدة
        self.assertTrue(hasattr(server, "_dedupe_footnote_citations_and_entries"),
                        "يجب تعريف _dedupe_footnote_citations_and_entries في server.py")
        dup_stamped = (
            '<p style="text-indent:30px">أولاً<sup><small>(١)</small></sup> '
            'ثانيًا<sup><small>(٢)</small></sup> ثالثًا<sup><small>(٣)</small></sup>.</p>\n'
            '<hr>\n<ol>\n'
            '<li id="fn1"><sup><small>(١)</small></sup> ينظر: '
            '<span class="cit-src" data-book-id="3998" data-part="3" data-page="22">طرح التثريب (3-22)</span> '
            '<span class="cit-src" data-book-id="3998" data-part="3" data-page="22">(3-22)</span>.</li>\n'
            '<li id="fn2"><sup><small>(٢)</small></sup> ينظر: '
            '<span class="cit-src" data-book-id="1455" data-part="3" data-page="93">فتح الباري (3-93)</span>.</li>\n'
            '<li id="fn3"><sup><small>(٣)</small></sup> ينظر: '
            '<span class="cit-src" data-book-id="3998" data-part="3" data-page="22">طرح التثريب (3-22)</span>.</li>\n'
            '</ol>'
        )
        deduped = server._dedupe_footnote_citations_and_entries(dup_stamped)
        fn_items = re.findall(r'<li[^>]*id="fn\d+"[^>]*>.*?</li>', deduped, re.S)
        self.assertEqual(len(fn_items), 2,
                         f"الحاشية الثالثة مطابقة للأولى فيجب توحيدها لتصبح 2 حاشية لا 3؛ الفعلي:\n{deduped}")
        self.assertEqual(fn_items[0].count('class="cit-src"'), 1,
                         f"يجب ألا يظهر أكثر من ختم cit-src واحد لنفس الموضع في الحاشية الواحدة:\n{fn_items[0]}")
        # المتن: الإشارة الثالثة يجب أن تُعاد توجيهها إلى (١) بدل (٣)
        body_part = deduped.split("<hr>")[0]
        self.assertNotIn("(٣)", body_part, "بعد دمج الحاشية (٣) مع (١) يجب ألا تبقى إشارة يتيمة (٣)")
        self.assertEqual(body_part.count("(١)"), 2, "يجب أن تشير الجملة الثالثة إلى الحاشية (١) الموحدة")

        # 3) ترتيب الأمهات في khilaf_and_shuruh يمنع هيمنة طرح التثريب على فتح الباري والمغني
        idx = ls.LibraryIndex.__new__(ls.LibraryIndex)
        self.assertTrue(hasattr(ls.LibraryIndex, "_sort_khilaf_by_authority"),
                        "يجب تعريف _sort_khilaf_by_authority في LibraryIndex")
        mixed = [
            {"book_id": 3998, "title": "طرح التثريب"},
            {"book_id": 1113, "title": "نيل الأوطار"},
            {"book_id": 2437, "title": "المغني لابن قدامة"},
            {"book_id": 1455, "title": "فتح الباري"},
        ]
        ordered = idx._sort_khilaf_by_authority(mixed)
        self.assertEqual([x["book_id"] for x in ordered[:2]], [1455, 2437],
                         f"يجب أن يتصدر فتح الباري والمغني على طرح التثريب: {[x['book_id'] for x in ordered]}")
        self.assertEqual(ordered[-1]["book_id"], 3998,
                         "طرح التثريب يجب أن يأتي أخيرًا لا أولًا")

    def test_prefer_pdf_editions_and_contextual_page_quote_1_10_949(self):
        """
        حالة ذهبية (1.10.949) لملاحظة الباحث 2026-12-02 18:02:
        1) وجود دالة shamela_pdf.pdf_book_ids() المخبأة التي ترجع أرقام الكتب ذات النسخة
           المصورة (PDF) في الشاملة.
        2) عند تساوي طبعتين للعمل نفسه في _scholarly_rerank أو _prefer_pdf_editions،
           تُقدّم الطبعة التي لها كتاب مصور (PDF) على الطبعة النصية المجردة.
        3) في madhhab_authority.json تُعتمد الطبعة المصورة للتمهيد (#222 ت بشار) بدل #1477.
        4) دالة _contextual_page_quote(body, ctx) تقتطع data-quote من موضع الشاهد الفعلي
           داخل الصفحة (مثل حديث ابن بحينة ١٢٢٥ في أسفل ص 2-67 من البخاري) لا من أول سطر
           عشوائي في الصفحة (حديث ١٢٢٠ نهي الاختصار في الصلاة) الذي أربك الباحث عند الفتح!
        """
        import json as _json
        from web_ui import shamela_pdf as spdf
        from web_ui import shamela_search as ss
        from web_ui import server

        # 1) shamela_pdf.pdf_book_ids() موجودة وتعيد frozenset
        self.assertTrue(hasattr(spdf, "pdf_book_ids"),
                        "يجب تعريف shamela_pdf.pdf_book_ids() للكتب ذات النسخة المصورة PDF")
        pids = spdf.pdf_book_ids()
        self.assertIsInstance(pids, (set, frozenset))

        # 2) _scholarly_rerank يرجح الطبعة ذات PDF عند تساوي الدرجة
        orig_pdf_fn = getattr(ss, "_pdf_book_ids", None)
        try:
            ss._pdf_book_ids = lambda: frozenset({2859})
            rows = [
                {"book_id": 1279, "title": "سنن الترمذي - ت شاكر", "score": 10.0, "category": "كتب السنة", "author_death_hijri": 279},
                {"book_id": 2859, "title": "سنن الترمذي - ت بشار", "score": 10.0, "category": "كتب السنة", "author_death_hijri": 279},
            ]
            ranked = ss._scholarly_rerank(rows, limit=2)
            self.assertEqual(ranked[0]["book_id"], 2859,
                             f"يجب تقديم الطبعة المصوّرة PDF (2859) على الطبعة بلا PDF (1279): {ranked}")
        finally:
            if orig_pdf_fn is not None:
                ss._pdf_book_ids = orig_pdf_fn

        # 3) madhhab_authority.json يعتمد التمهيد ت بشار (#222) ذي النسخة المصورة بدل #1477
        with open("web_ui/madhhab_authority.json", encoding="utf-8") as fh:
            ma_txt = fh.read()
        self.assertNotIn('"book_id": 1477', ma_txt,
                         "التمهيد #1477 بلا PDF يجب استبداله بالطبعة المصوّرة #222 (ت بشار)")
        self.assertIn('"book_id": 222', ma_txt)

        # 4) _contextual_page_quote يقتطع الشاهد الحقيقي من وسط/أسفل الصفحة لا أول سطر فيها
        self.assertTrue(hasattr(server, "_contextual_page_quote"),
                        "يجب تعريف _contextual_page_quote(body, ctx) في server.py")
        bukhari_p67 = (
            "١٢٢٠ - حَدَّثَنَا عَمْرُو بْنُ عَلِيٍّ: نُهِيَ أَنْ يُصَلِّيَ الرَّجُلُ مُخْتَصِرًا. "
            "بَابٌ: يُفْكِرُ الرَّجُلُ الشَّيْءَ فِي الصَّلَاةِ... " + ("كلام حشو طويل " * 30) +
            "١٢٢٥ - حَدَّثَنَا عَبْدُ اللهِ بْنُ يُوسُفَ عَنْ عَبْدِ اللهِ بْنِ بُحَيْنَةَ أَنَّهُ قَالَ: "
            "إِنَّ رَسُولَ اللهِ ﷺ قَامَ مِنِ اثْنَتَيْنِ مِنَ الظُّهْرِ، لَمْ يَجْلِسْ بَيْنَهُمَا، فَلَمَّا قَضَى صَلَاتَهُ سَجَدَ سَجْدَتَيْنِ ثُمَّ سَلَّمَ."
        )
        ctx = 'روى البخاري عن عبد الله بن بحينة أن رسول الله ﷺ «قَامَ مِنِ اثْنَتَيْنِ مِنَ الظُّهْرِ، لَمْ يَجْلِسْ بَيْنَهُمَا».'
        q = server._contextual_page_quote(bukhari_p67, ctx)
        self.assertIn("بحينة", q.replace("ُ", "").replace("َ", "").replace("ِ", "").replace("ْ", "").replace("ّ", ""),
                      f"يجب أن يقتطع _contextual_page_quote موضع حديث ابن بحينة لا أول الصفحة! الفعلي: {q}")
        self.assertNotIn("مختصرا", q.replace("ُ", "").replace("َ", "").replace("ِ", "").replace("ْ", "").replace("ّ", "").replace("ً", ""),
                         f"لا يجوز تظليل حديث ١٢٢٠ (الاختصار) عند توثيق حديث ابن بحينة ١٢٢٥! الفعلي: {q}")

    def test_unify_bukhari_to_ataat_al_ilm_1_10_950(self):
        """حالة ذهبية (1.10.950) لطلب المستخدم 2026-12-02 19:52:
        توحيد طبعة صحيح البخاري عبر المنظومة كلها على «صحيح البخاري - ن عطاءات العلم (#1228)»
        بدل «ط السلطانية (#1458)»."""
        import book_identity as bi
        import hadith_takhrij as ht
        import library_search as ls
        import shamela_search as ss
        import shamela_link as sl

        # 1) book_identity يحسم صحيح البخاري على #1228 (ن عطاءات العلم) أولًا
        r_bi = bi.resolve_book("صحيح البخاري", str(sl._catalog_path()), limit=6)
        self.assertEqual(r_bi.get("status"), "resolved")
        self.assertEqual(r_bi.get("book_ids", [None])[0], 1228,
                         f"يجب أن تكون #1228 (عطاءات العلم) رأس طبعات البخاري في book_identity، العائد: {r_bi.get('book_ids')}")
        self.assertIn("عطاءات العلم", r_bi.get("title") or "")

        # 2) hadith_takhrij.editions_for_work يضع #1228 أولًا
        eds = ht.editions_for_work("صحيح البخاري", str(sl._catalog_path()))
        self.assertTrue(eds and int(eds[0]["book_id"]) == 1228,
                        f"يجب أن يقدّم سلّم التخريج طبعة عطاءات العلم #1228 أولًا، العائد: {eds[:3]}")

        # 3) LibraryIndex._SAHIHAYN_IDS و _prefer_pdf_editions يوحّدان البخاري على #1228
        self.assertIn(1228, ls.LibraryIndex._SAHIHAYN_IDS)
        self.assertNotIn(1458, ls.LibraryIndex._SAHIHAYN_IDS)
        folded = ls.LibraryIndex._prefer_pdf_editions([
            {"book_id": 1458, "title": "صحيح البخاري - ط السلطانية", "author": "البخاري"},
            {"book_id": 1228, "title": "صحيح البخاري - ن عطاءات العلم", "author": "البخاري"},
        ])
        self.assertEqual([h["book_id"] for h in folded], [1228],
                         f"عند طي طبعات البخاري يجب إبقاء #1228 (عطاءات العلم)، العائد: {folded}")

        # 4) shamela_search._scholarly_rerank يقدّم #1228 على #1458 عند تساوي الدرجة
        rows = [
            {"book_id": 1458, "title": "صحيح البخاري - ط السلطانية", "category": "كتب السنة",
             "author_death_hijri": 256, "score": 10.0},
            {"book_id": 1228, "title": "صحيح البخاري - ن عطاءات العلم", "category": "كتب السنة",
             "author_death_hijri": 256, "score": 10.0},
        ]
        reranked = ss._scholarly_rerank(rows, limit=2)
        self.assertEqual(int(reranked[0]["book_id"]), 1228,
                         f"يجب تقديم #1228 على #1458 في _scholarly_rerank، العائد: {[r['book_id'] for r in reranked]}")

        # 5) _CANONICAL_HADITH_TITLES و _MCP_PRINT_RULE يعتمدان ن عطاءات العلم
        self.assertIn("صحيح البخاري - ن عطاءات العلم", server._CANONICAL_HADITH_TITLES)
        self.assertNotIn("صحيح البخاري - ط السلطانية", server._CANONICAL_HADITH_TITLES)
        self.assertIn("عطاءات العلم", server._MCP_PRINT_RULE)
        self.assertNotIn("ط السلطانية", server._MCP_PRINT_RULE)

        # 6) enrich_unstamped_citations يختم «صحيح البخاري (1-617)» على #1228 بلا تلميح طبعة
        sample_html = (
            '<p style="text-indent:30px">روى البخاري عن عبد الله بن بحينة أنه قام من اثنتين.<sup><small>(١)</small></sup></p>'
            '<hr><ol><li id="fn1"><sup><small>(١)</small></sup> انظر: صحيح البخاري (1-617).</li></ol>'
        )
        stamped, _ = server.enrich_unstamped_citations(sample_html)
        self.assertIn('data-book-id="1228"', stamped,
                      f"يجب أن تُختم إحالة «صحيح البخاري (1-617)» على #1228 (ن عطاءات العلم):\n{stamped}")

    def test_unify_core_editions_full_pdf_1_10_951(self):
        """حالة ذهبية (1.10.951) لتوحيد طبعات الصحيحين والسنن وأمهات المذاهب على طبعة واحدة
        كاملة المصوّر PDF (pdf_ondisk=1 و size>0) عبر مصدر حقيقة واحد في shamela_pdf."""
        import shamela_pdf as spdf
        import book_identity as bi
        import hadith_takhrij as ht
        import library_search as ls
        import shamela_search as ss
        import shamela_link as sl

        # 1) وجود سجل التوحيد المركزي في shamela_pdf واستبعاد المصوّر الناقص (pdf_ondisk != 1 أو size=0)
        self.assertTrue(hasattr(spdf, "CANONICAL_EDITION_IDS"),
                        "يجب تعريف shamela_pdf.CANONICAL_EDITION_IDS كمرجع مركزي موحّد")
        self.assertTrue(hasattr(spdf, "SECONDARY_EDITION_IDS"),
                        "يجب تعريف shamela_pdf.SECONDARY_EDITION_IDS للطبعات البديلة")
        pdf_ids = spdf.pdf_book_ids()
        for canon_bid in (1228, 1481, 8151, 1220, 1197, 8128, 6193, 6494, 8445, 1482, 1268,
                          2437, 5772, 5792, 222, 1113, 188, 5822):
            self.assertIn(canon_bid, spdf.CANONICAL_EDITION_IDS,
                          f"يجب إدراج الطبعة الموحّدة #{canon_bid} في CANONICAL_EDITION_IDS")
            self.assertIn(canon_bid, pdf_ids,
                          f"الطبعة الموحّدة #{canon_bid} يجب أن تكون مصوّرة كاملة (pdf_ondisk=1 و size>0)")
        # الطبعات الناقصة المصوّر (1458 ondisk=3, 683 ondisk=2, 5570 size=0) لا تُعدّ مصوّرة كاملة
        for broken_pdf_bid in (1458, 683, 5570):
            self.assertNotIn(broken_pdf_bid, pdf_ids,
                             f"الطبعة #{broken_pdf_bid} مصوّرها ناقص/صفري ولا يجوز عدّها في pdf_book_ids()")

        # 2) book_identity يضع الطبعة الموحّدة أولًا لكل من الصحيحين والسنن وأمهات الفقه
        db = str(sl._catalog_path())
        expected_heads = {
            "صحيح البخاري": 1228,
            "صحيح مسلم": 1481,
            "سنن أبي داود": 8151,
            "سنن الترمذي": 1220,
            "سنن النسائي": 1197,
            "سنن ابن ماجه": 8128,
            "مسند أحمد": 6193,
            "المغني لابن قدامة": 2437,
            "الإنصاف للمرداوي": 5772,
            "كشاف القناع للبهوتي": 5792,
            "نيل الأوطار": 1113,
            "زاد المعاد في هدي خير العباد": 188,
        }
        for q_name, exp_bid in expected_heads.items():
            r = bi.resolve_book(q_name, db, limit=6)
            self.assertEqual(r.get("status"), "resolved", f"لم يُحسم {q_name}: {r}")
            self.assertEqual(r.get("book_ids", [None])[0], exp_bid,
                             f"رأس طبعات «{q_name}» يجب أن يكون #{exp_bid}، العائد: {r.get('book_ids')}")

        # 3) hadith_takhrij يضع الطبعة الموحّدة أولًا في الكتب الستة
        for work_name, exp_bid in (
            ("صحيح البخاري", 1228),
            ("صحيح مسلم", 1481),
            ("سنن أبي داود", 8151),
            ("سنن الترمذي", 1220),
            ("سنن النسائي", 1197),
            ("سنن ابن ماجه", 8128),
        ):
            eds = ht.editions_for_work(work_name, db)
            self.assertTrue(eds and int(eds[0]["book_id"]) == exp_bid,
                            f"editions_for_work('{work_name}') يجب أن يبدأ بـ #{exp_bid}، العائد: {eds[:3]}")

        # 4) _SAHIHAYN_IDS موحّد على طبعتين فقط (البخاري 1228، مسلم 1481) بلا تشتت #683
        self.assertEqual(list(ls.LibraryIndex._SAHIHAYN_IDS), [1228, 1481],
                         f"يجب توحيد _SAHIHAYN_IDS على [1228, 1481]، الفعلي: {ls.LibraryIndex._SAHIHAYN_IDS}")

        # 5) _scholarly_rerank يقدّم #1481 على #683 و#5772 على #5570 عند تساوي الدرجة
        for canon_bid, sec_bid, title_c, title_s in (
            (1481, 683, "صحيح مسلم - ت عبد الباقي", "صحيح مسلم - ط التركية"),
            (5772, 5570, "الإنصاف - ت الفقي", "الإنصاف - ت التركي"),
        ):
            reranked = ss._scholarly_rerank([
                {"book_id": sec_bid, "title": title_s, "category": "كتب السنة", "author_death_hijri": 261, "score": 10.0},
                {"book_id": canon_bid, "title": title_c, "category": "كتب السنة", "author_death_hijri": 261, "score": 10.0},
            ], limit=2)
            self.assertEqual(int(reranked[0]["book_id"]), canon_bid,
                             f"يجب تقديم #{canon_bid} على #{sec_bid} في _scholarly_rerank")

        # 6) enrich_unstamped_citations يختم «صحيح مسلم (1-399)» على #1481 (ت عبد الباقي)
        sample_m = (
            '<p style="text-indent:30px">روى مسلم حديث عبد الله بن بحينة أنه قام من اثنتين.<sup><small>(١)</small></sup></p>'
            '<hr><ol><li id="fn1"><sup><small>(١)</small></sup> انظر: صحيح مسلم (1-399).</li></ol>'
        )
        stamped_m, _ = server.enrich_unstamped_citations(sample_m)
        self.assertIn('data-book-id="1481"', stamped_m,
                      f"يجب أن تُختم إحالة «صحيح مسلم (1-399)» على #1481 (ت عبد الباقي):\n{stamped_m}")

    def test_verify_and_repair_footnote_context_1_10_952(self):
        """حالة ذهبية (1.10.952) للمدقّق الآلي السريع لمطابقة كل حاشية بجملة المتن قبل التسليم:
        1) تصحيح انزياح الصفحة ±1 تلقائيًا في الختم والنص.
        2) إصلاح تبديل حاشيتين (حالة fn15/fn18 الواقعية) بإعادة التوجيه للحاشية المطابقة.
        3) وسم عدم التطابق الصريح data-verify='mismatch' بلا حذف صامت.
        4) عدم المساس بالإحالات السليمة أو النقول بالمعنى (ينظر:)."""
        self.assertTrue(hasattr(server, "_verify_and_repair_footnote_context"),
                        "يجب تعريف server._verify_and_repair_footnote_context")

        # محاكاة صفحات كتب لاختبار حتمي سريع بلا اعتماد على قرص
        fake_pages = {
            (1228, "1", "616"): "باب التشهد الأول وما جاء في الجلوس بين السجدتين في الصلاة",
            (1228, "1", "617"): "١٢٢٥ - عن عبد الله بن بحينة قال إن رسول الله ﷺ قام من اثنتين من الظهر لم يجلس بينهما فلما قضى صلاته سجد سجدتين",
            (4276, "2", "168"): "عن عبد الله بن جعفر قال من شك في صلاته فليسجد سجدتين بعد ما يسلم",
            (1455, "3", "94"): "عن ابن مسعود أن النبي ﷺ صلى الظهر خمسا فقيل له أزيد في الصلاة فثنى رجليه فسجد سجدتين بعدما سلم",
            (2437, "2", "416"): "فصل في سجود السهو ومذاهب العلماء في محله قبل السلام وبعده عند الشك والزيادة والنقص",
        }

        def _fake_reader(bid, part, page):
            return fake_pages.get((int(bid), str(part or ""), str(page or "")), "")

        # 1) تصحيح انزياح صفحة ±1: الحاشية ذكرت (1-616) والنص الحرفي في (1-617)
        html_shift = (
            '<p>روى البخاري عن ابن بحينة أنه «قام من اثنتين من الظهر لم يجلس بينهما».<sup><small>(١)</small></sup></p>'
            '<hr><ol>'
            '<li id="fn1"><sup><small>(١)</small></sup> انظر: '
            '<span class="cit-src" data-book="صحيح البخاري - ن عطاءات العلم" data-book-id="1228" data-part="1" data-page="616" data-quote="باب التشهد">صحيح البخاري - ن عطاءات العلم (1-616)</span>.</li>'
            '</ol>'
        )
        out1, st1 = server._verify_and_repair_footnote_context(html_shift, page_reader=_fake_reader)
        self.assertIn('data-page="617"', out1, f"يجب تصحيح انزياح الصفحة من 616 إلى 617:\n{out1}")
        self.assertIn("(1-617)", out1, f"يجب تحديث النص الظاهر للصفحة إلى (1-617):\n{out1}")
        self.assertGreaterEqual(st1.get("shifted_fixed", 0), 1)

        # 2) إصلاح تبديل حاشيتين: جملة «صلى الظهر خمسا... فسجد سجدتين بعدما سلم» رُقّمت (١) خطأً لنصب الراية 2-168، بينما (٢) فتح الباري 3-94 تحويها حرفيًا
        html_swap = (
            '<p>حديث ابن جعفر في الشك.<sup><small>(١)</small></sup> '
            'وحديث ابن مسعود أنه «صلى الظهر خمسا فسجد سجدتين بعدما سلم».<sup><small>(١)</small></sup> '
            'كما قرره ابن حجر في الشرح.<sup><small>(٢)</small></sup></p>'
            '<hr><ol>'
            '<li id="fn1"><sup><small>(١)</small></sup> انظر: '
            '<span class="cit-src" data-book="نصب الراية" data-book-id="4276" data-part="2" data-page="168" data-quote="من شك في صلاته">نصب الراية (2-168)</span>.</li>'
            '<li id="fn2"><sup><small>(٢)</small></sup> انظر: '
            '<span class="cit-src" data-book="فتح الباري" data-book-id="1455" data-part="3" data-page="94" data-quote="صلى الظهر خمسا">فتح الباري (3-94)</span>.</li>'
            '</ol>'
        )
        out2, st2 = server._verify_and_repair_footnote_context(html_swap, page_reader=_fake_reader)
        self.assertIn('فسجد سجدتين بعدما سلم».<sup><small>(٢)</small></sup>', out2,
                      f"يجب إعادة توجيه الإحالة المبدّلة إلى الحاشية (٢) المطابقة:\n{out2}")
        self.assertGreaterEqual(st2.get("reassigned", 0), 1)

        # 3) عدم تطابق صريح بلا بديل -> data-verify="mismatch" بلا حذف صامت
        html_bad = (
            '<p>قال ﷺ: «إنما الأعمال بالنيات وإنما لكل امرئ ما نوى».<sup><small>(١)</small></sup></p>'
            '<hr><ol>'
            '<li id="fn1"><sup><small>(١)</small></sup> انظر: '
            '<span class="cit-src" data-book="نصب الراية" data-book-id="4276" data-part="2" data-page="168" data-quote="من شك في صلاته">نصب الراية (2-168)</span>.</li>'
            '</ol>'
        )
        out3, st3 = server._verify_and_repair_footnote_context(html_bad, page_reader=_fake_reader)
        self.assertIn('data-verify="mismatch"', out3, f"يجب وسم عدم التطابق الصريح بـ data-verify='mismatch':\n{out3}")
        self.assertIn('id="fn1"', out3, "لا يجوز حذف الحاشية صمتًا عند تعذر التصحيح")
        self.assertGreaterEqual(st3.get("mismatches", 0), 1)

        # 4) عدم المساس بالإحالات السليمة والنقول بالمعنى (ينظر:)
        html_ok = (
            '<p>اختلف الفقهاء في محل سجود السهو قبل السلام وبعده.<sup><small>(١)</small></sup></p>'
            '<hr><ol>'
            '<li id="fn1"><sup><small>(١)</small></sup> ينظر: '
            '<span class="cit-src" data-book="المغني" data-book-id="2437" data-part="2" data-page="416" data-quote="فصل في سجود السهو">المغني (2-416)</span>.</li>'
            '</ol>'
        )
        out4, st4 = server._verify_and_repair_footnote_context(html_ok, page_reader=_fake_reader)
        self.assertNotIn('data-verify="mismatch"', out4)
        self.assertEqual(st4.get("mismatches", 0), 0)

    def test_speed_cache_unified_dossier_and_primary_tier_1_10_953(self):
        """حالة ذهبية (1.10.953) لتسريع البحث على ويندوز:
        1) _RESULT_CACHE بسعة >= 1024 ومفتاح مطبّع (إزالة التشكيل والمسافات الزائدة).
        2) dossier_topic يدمج استعلام الأمهات مع استعلام طبقات المذهب في ضربة واحدة عند الكفاية.
        3) _search_tier_batch يبحث بالطبعة الموحّدة الأولى لكل عمل أولًا (بدل كل الطبعات المكررة).
        4) _mcp_plan_and_tools_brief يدمج الخطة واستراتيجية الأدوات في استدعاء LLM واحد."""
        import shamela_search as ss
        import library_search as ls
        import hadith_takhrij as ht

        # 1) سعة الكاش >= 1024 وتطبيع المفتاح
        self.assertGreaterEqual(getattr(ss, "_CACHE_MAX", 0), 1024,
                                "يجب رفع سعة _RESULT_CACHE إلى >= 1024")
        self.assertTrue(hasattr(ss, "_cache_query_key"),
                        "يجب تعريف shamela_search._cache_query_key لتطبيع مفتاح الكاش")
        self.assertEqual(
            ss._cache_query_key("سُجُودُ   السَّهْوِ"),
            ss._cache_query_key("سجود السهو"),
            "يجب أن يتطابق مفتاح الكاش رغم اختلاف التشكيل والمسافات",
        )

        # 2) dossier_topic لا يطلق استعلام أمهات إضافي للمذهب إذا جُلبت >= 2 من أمهاته في استعلام المذهب الواحد
        calls_log = []
        class _FakeSpeedIdx:
            _DOSSIER_LAYERS = ls.LibraryIndex._DOSSIER_LAYERS
            _MADHHAB_CATS = {"حنبلي": ["الفقه الحنبلي"]}
            _ENCYCLOPEDIA_IDS = []
            _KHILAF_SHURUH_IDS = ls.LibraryIndex._KHILAF_SHURUH_IDS
            _KHILAF_RANK = ls.LibraryIndex._KHILAF_RANK
            _edition_key = staticmethod(ls.LibraryIndex._edition_key)
            _prefer_pdf_editions = staticmethod(ls.LibraryIndex._prefer_pdf_editions)
            _sort_khilaf_by_authority = classmethod(ls.LibraryIndex._sort_khilaf_by_authority.__func__)
            def _authority_ids_for_madhhab(self, m):
                return [2437, 5772, 5792]
            def _topic_aliases(self, topic):
                return []
            def search_headings(self, *a, **kw):
                return {"results": []}
            def search(self, query, mode="phrase", categories=None, book_ids=None, **kw):
                calls_log.append((categories, book_ids))
                if categories == ["الفقه الحنبلي"]:
                    return {"results": [
                        {"book_id": 2437, "title": "المغني - ت التركي", "author": "ابن قدامة", "author_death_hijri": 620, "part": "2", "page_num": 416},
                        {"book_id": 5772, "title": "الإنصاف - ت الفقي", "author": "المرداوي", "author_death_hijri": 885, "part": "2", "page_num": 140},
                        {"book_id": 5792, "title": "كشاف القناع - ت مصيلحي", "author": "البهوتي", "author_death_hijri": 1051, "part": "1", "page_num": 409},
                    ]}
                return {"results": []}

        fake_idx = _FakeSpeedIdx()
        fake_idx.dossier_topic = ls.LibraryIndex.dossier_topic.__get__(fake_idx, _FakeSpeedIdx)
        res = fake_idx.dossier_topic("سجود السهو", per_cell=2)
        self.assertGreaterEqual(len((res.get("key_authorities") or {}).get("حنبلي") or []), 2,
                                "يجب استخلاص أمهات الحنابلة من ضربة المذهب الموحدة")
        auth_specific_calls = [c for c in calls_log if c[1] == [2437, 5772, 5792]]
        self.assertEqual(len(auth_specific_calls), 0,
                         f"لا يجوز إطلاق استعلام أمهات منفصل بعد كفاية ضربة المذهب الموحدة! الاستدعاءات: {auth_specific_calls}")

        # 3) _search_tier_batch يمرّر الطبعة الأولى الموحّدة لكل عمل أولًا
        seen_bids = []
        orig_eds = ht.editions_for_work
        orig_s = ht._search
        orig_pb = ht._page_body
        try:
            ht.editions_for_work = lambda w, db: (
                [{"book_id": 1228, "title": "صحيح البخاري - ن عطاءات العلم"},
                 {"book_id": 1458, "title": "صحيح البخاري - ط السلطانية"}]
                if "البخاري" in w else
                [{"book_id": 1481, "title": "صحيح مسلم - ت عبد الباقي"},
                 {"book_id": 683, "title": "صحيح مسلم - ط التركية"}]
            )
            class _FakeS:
                def search(self, q, mode="phrase", book_ids=None, limit=30):
                    seen_bids.append(list(book_ids or []))
                    return {"results": [{"book_id": 1228, "title": "صحيح البخاري - ن عطاءات العلم",
                                         "part": "1", "page_num": 617, "page_id": 12280617,
                                         "snippet": "قام من اثنتين من الظهر"}]}
            ht._search = lambda: _FakeS()
            ht._page_body = lambda bid, pg, pt: "قام من اثنتين من الظهر لم يجلس بينهما"
            hits = ht._search_tier_batch([("صحيح البخاري", "البخاري"), ("صحيح مسلم", "مسلم")],
                                         "قام من اثنتين من الظهر لم يجلس بينهما", "x.db")
        finally:
            ht.editions_for_work = orig_eds
            ht._search = orig_s
            ht._page_body = orig_pb
        self.assertTrue(hits and seen_bids)
        self.assertEqual(seen_bids[0], [1228, 1481],
                         f"يجب أن تقتصر الضربة الأولى لـ _search_tier_batch على الطبعة الموحّدة لكل عمل [1228, 1481]، الفعلي: {seen_bids[0]}")

        # 4) وجود _mcp_plan_and_tools_brief لدمج الخطة والاستراتيجية في استدعاء واحد
        self.assertTrue(hasattr(server, "_mcp_plan_and_tools_brief"),
                        "يجب تعريف server._mcp_plan_and_tools_brief لدمج الخطة والاستراتيجية في استدعاء LLM واحد")

    def test_usul_dossier_shift_dedupe_and_long_page_quote_1_10_954(self):
        """حالة ذهبية (1.10.954) لملاحظات مراجعة البحث الأصولي 2026-12-02 20:48:
        1) تنظيف تكرار «و(2-236)» بعد تصحيح انزياح الصفحة في _dedupe_footnote_citations_and_entries.
        2) تظليل الشاهد الدقيق في الصفحات الطويلة بلا علامتي اقتباس (حديث الإسراء وموسى في مسلم 1-145).
        3) إضافة دوسيه أصول الفقه (dossier_usul + fiqh_dossier(discipline='usul') + usul_dossier)
           مع المدارس الأصولية الأربع والأمهات الكبرى."""
        import library_search as ls
        import shamela_local_mcp as slm

        # 1) تنظيف «(2-236) و(2-236)» بعد تصحيح انزياح الصفحة داخل الحاشية نفسها
        dup_li = (
            '<p>نص المسألة.<sup><small>(١)</small></sup></p>'
            '<hr><ol>'
            '<li id="fn1"><sup><small>(١)</small></sup> انظر: '
            '<span class="cit-src" data-book="الإبهاج" data-book-id="4351" data-part="2" data-page="236" data-quote="أ">الإبهاج (2-236)</span>'
            ' و<span class="cit-src" data-book="الإبهاج" data-book-id="4351" data-part="2" data-page="236" data-quote="ب">(2-236)</span>.</li>'
            '</ol>'
        )
        deduped = server._dedupe_footnote_citations_and_entries(dup_li)
        self.assertEqual(deduped.count('class="cit-src"'), 1,
                         f"يجب حذف الختم المكرر لنفس الصفحة داخل الحاشية:\n{deduped}")
        self.assertNotIn("و.", deduped, f"يجب تنظيف حرف العطف اليتيم بعد حذف الختم المكرر:\n{deduped}")

        # 2) _contextual_page_quote يلتقط حديث الإسراء وموسى في صفحة طويلة بلا علامتي اقتباس
        long_muslim_page = (
            "٢٥٨ - (١٦١) حدثنا محمد بن المثنى عن يحيى بن أبي كثير قال فإذا هو جالس على عرش بين السماء والأرض. "
            + ("حشو طويل من أحاديث الإيمان والأسانيد المتعددة " * 40)
            + "ثم فرضت علي الصلاة خمسين صلاة كل يوم فرجعت فمررت على موسى فقال بما أمرت قلت أمرت بخمسين صلاة كل يوم فقال ارجع إلى ربك فاسأله التخفيف فلم أزل أرجع بين ربي وموسى حتى قال هي خمس وهي خمسون."
        )
        ctx_no_quotes = "وحديث فرض الصلاة مروي في صحيح مسلم، وفيه المراجعة بين النبي صلى الله عليه وسلم وموسى عليه السلام حتى صارت الصلوات خمسًا."
        q = server._contextual_page_quote(long_muslim_page, ctx_no_quotes)
        self.assertIn("موسى", q, f"يجب أن يظلّل _contextual_page_quote موضع حديث موسى والخمس صلوات لا أول الصفحة! الفعلي: {q}")
        self.assertNotIn("المثنى", q, f"لا يجوز تظليل حديث ٢٥٨ في أعلى الصفحة عند الإحالة لحديث موسى! الفعلي: {q}")

        # 3) وجود dossier_usul في LibraryIndex و usul_dossier / discipline='usul' في shamela_local_mcp
        self.assertTrue(hasattr(ls.LibraryIndex, "dossier_usul"),
                        "يجب تعريف LibraryIndex.dossier_usul لدوسيه أصول الفقه")
        self.assertTrue(hasattr(ls.LibraryIndex, "_USUL_SCHOOLS"),
                        "يجب تعريف LibraryIndex._USUL_SCHOOLS للمدارس الأصولية الأربع")
        self.assertGreaterEqual(len(ls.LibraryIndex._USUL_SCHOOLS), 4)
        self.assertTrue(hasattr(slm, "usul_dossier"),
                        "يجب تعريف shamela_local_mcp.usul_dossier")
        # التأكد أن fiqh_dossier يقبل معامل discipline='usul' في مخطط MCP
        fiqh_tool = next((t for t in server._mcp_protocol_tools() if t.get("name") == "fiqh_dossier"), None)
        self.assertIsNotNone(fiqh_tool)
        props = ((fiqh_tool.get("inputSchema") or {}).get("properties") or {})
        self.assertIn("discipline", props,
                      "يجب إضافة معامل discipline ('fiqh'|'usul') إلى مخطط أداة fiqh_dossier في _mcp_protocol_tools")

    def test_author_possessive_usul_window_and_print_tone_1_10_955(self):
        """حالة ذهبية (1.10.955) لملاحظات مراجعة بحث الأصول 2026-12-02 21:18:
        1) إصلاح _short_author و _author_possessive: «لابن تيمية» لا «لتيمية»،
           و«لأبي حامد الغزالي» / «لأبي الخطاب الكلوذاني» بالجر لا «لأبو ...».
        2) دعم نافذة الصفحات المجاورة (±1) في _attach_texts_parallel لـ usul_dossier
           لتزويد النموذج بسياق الأمهات الأصولية من الجولة الأولى.
        3) منع عبارات النبرة الإجرائية في ثنايا المتن («الأصول المفتوحة») في _MCP_PRINT_RULE."""
        import shamela_local_mcp as slm

        # 1) صياغة أسماء المؤلفين في الحواشي
        self.assertEqual(server._author_possessive("مجد الدين بن تيمية"), "لابن تيمية")
        self.assertEqual(server._author_possessive("أحمد بن عبد الحليم بن تيمية"), "لابن تيمية")
        self.assertEqual(server._author_possessive("أبو حامد الغزالي"), "لأبي حامد الغزالي")
        self.assertEqual(server._author_possessive("أبو الخطاب الكلوذاني"), "لأبي الخطاب الكلوذاني")
        self.assertEqual(server._author_possessive("يحيى بن شرف النووي"), "للنووي")
        self.assertEqual(server._author_possessive("الشاطبي الأصولي النحوي"), "للشاطبي")

        # 2) نافذة الصفحات المجاورة (±1) في _attach_texts_parallel
        orig_get_page = slm.get_page
        try:
            def _fake_gp(bid, pnum, part=None):
                return {
                    "book": {"book_id": int(bid), "title": "البحر المحيط", "author": "الزركشي"},
                    "page": {"part": str(part or "5"), "page_num": int(pnum),
                             "body": f"متن الصفحة رقم {pnum} من المسألة الأصولية."},
                }
            slm.get_page = _fake_gp
            node = {"book_id": 5758, "part": "5", "page_num": 229, "title": "البحر المحيط"}
            n = slm._attach_texts_parallel([(node, 4000, 1)], max_workers=2)
            self.assertEqual(n, 1)
            self.assertIn("228", node.get("text") or "", "يجب تضمين الصفحة السابقة عند window=1")
            self.assertIn("229", node.get("text") or "", "يجب تضمين الصفحة الأساسية عند window=1")
            self.assertIn("230", node.get("text") or "", "يجب تضمين الصفحة اللاحقة عند window=1")
        finally:
            slm.get_page = orig_get_page

        # 3) نهي _MCP_PRINT_RULE عن عبارات «الأصول المفتوحة» في ثنايا المتن
        self.assertIn("الأصول المفتوحة", server._MCP_PRINT_RULE)

    def test_research_audit_dashboard_and_endpoint_1_10_956(self):
        """حالة ذهبية (1.10.956) للوحة تدقيق البحث التفاعلية (Research Audit Dashboard):
        1) _build_research_audit يحسب الدرجات والقيجات (overall/documentation/verification/diversity/pdf_coverage/efficiency)
           ويستخرج النجاحات والتنبيهات (بما فيها mismatch وتشتت الطبعات) وجدول الحواشي وتوزيع الأقسام.
        2) _mcp_model_loop يُعيد round_log منظّمًا بزمن وأدوات كل جولة.
        3) وجود نقطة نهاية POST /api/chat/audit في التطبيق لتحليل أي إجابة بأثر رجعي.
        4) وجود زر ونافذة لوحة تدقيق البحث بالـ ECharts في الواجهة (chat.js + index.html)."""
        self.assertTrue(hasattr(server, "_build_research_audit"),
                        "يجب تعريف server._build_research_audit لحساب بيانات داشبورد تدقيق البحث")

        sample_html = (
            '<p style="text-indent:30px">قرّر ابن قدامة المسألة في المغني<sup><small>(١)</small></sup> '
            'وروى البخاري الحديث<sup><small>(٢)</small></sup>.</p>'
            '<hr><ol>'
            '<li id="fn1"><sup><small>(١)</small></sup> انظر: '
            '<span class="cit-src" data-book="المغني لابن قدامة - ت التركي" data-book-id="2437" '
            'data-part="2" data-page="100" data-quote="شاهد المغني">المغني (2-100)</span>.</li>'
            '<li id="fn2"><sup><small>(٢)</small></sup> انظر: '
            '<span class="cit-src" data-verify="mismatch" data-book="صحيح البخاري - ن عطاءات العلم" data-book-id="1228" '
            'data-part="1" data-page="213" data-quote="شاهد البخاري">صحيح البخاري (1-213)</span>.</li>'
            '</ol>'
        )
        round_log = [
            {"round": 1, "tools": ["fiqh_dossier", "hadith_dossier"], "tool_errors": 0, "round_sec": 12.4, "elapsed_sec": 12.4},
            {"round": 2, "tools": ["كتابة الجواب"], "tool_errors": 0, "round_sec": 18.2, "elapsed_sec": 30.6},
        ]
        audit = server._build_research_audit(
            sample_html,
            round_log=round_log,
            print_stats={"defs": 2, "with_icon": 2, "leads_adjusted": 0,
                         "verify": {"checked": 2, "shifted_fixed": 1, "reassigned": 0, "mismatches": 1}},
            unresolved=0,
            duration_sec=30.6,
            model="anthropic/claude-sonnet-5.5",
            stages=["مراسٍ", "خطة", "طباعة"],
        )
        self.assertIn("scores", audit)
        for k in ("overall", "documentation", "verification", "diversity", "pdf_coverage", "efficiency"):
            self.assertIn(k, audit["scores"])
            self.assertGreaterEqual(audit["scores"][k], 0)
            self.assertLessEqual(audit["scores"][k], 100)
        self.assertEqual(audit["metrics"]["stamps"], 2)
        self.assertEqual(audit["metrics"]["pdf_stamps"], 2)
        self.assertEqual(audit["metrics"]["mismatches"], 1)
        self.assertEqual(audit["metrics"]["shifted_fixed"], 1)
        self.assertTrue(any(w.get("fn_num") == 2 for w in (audit.get("warnings") or [])),
                        "يجب رصد تنبيه للحاشية رقم 2 ذات data-verify='mismatch'")
        self.assertTrue(len(audit.get("successes") or []) >= 2)
        self.assertEqual(len(audit.get("footnotes_table") or []), 2)

        # التحقق من وجود نقطة النهاية /api/chat/audit في مسارات FastAPI
        routes = {getattr(r, "path", "") for r in server.app.routes}
        self.assertIn("/api/chat/audit", routes, "يجب تسجيل مسار POST /api/chat/audit")

        # التحقق من وجود الزر والداشبورد في الواجهة
        chat_js = open(os.path.join(ROOT, "web_ui", "static", "js", "chat.js"), encoding="utf-8").read()
        index_html = open(os.path.join(ROOT, "web_ui", "templates", "index.html"), encoding="utf-8").read()
        self.assertIn("openResearchAuditDashboard", chat_js)
        self.assertIn("researchAuditModal", index_html)

    def test_research_audit_critique_endpoint_and_ui_1_10_957(self):
        """حالة ذهبية (1.10.957) لقسم «تحليل ونقد» المستقل عن المحرك الحتمي:
        1) وجود دالة _parse_audit_critique_json ومسار POST /api/chat/audit/critique في server.py.
        2) المحرك الحتمي (_build_research_audit) لا يتأثر ولا يستدعي أي LLM مطلقًا.
        3) وجود بطاقة «تحليل ونقد» وزر تشغيلها عند الطلب في index.html و chat.js."""
        self.assertTrue(hasattr(server, "_parse_audit_critique_json"),
                        "يجب تعريف server._parse_audit_critique_json لتحليل مخرج النقد العلمي")
        routes = {getattr(r, "path", "") for r in server.app.routes}
        self.assertIn("/api/chat/audit/critique", routes,
                      "يجب تسجيل مسار POST /api/chat/audit/critique")

        parsed = server._parse_audit_critique_json(
            '```json\n{"scientific_score": 88, "verdict": "تحرير رصين مع فجوة في المذهب المالكي.", '
            '"gaps": ["لم يُذكر تفصيل القرافي في الفروق"], '
            '"attribution_notes": ["نسبة القول للحنفية تحتاج تفصيلًا بين المتقدمين والمتأخرين"], '
            '"strengths": ["تحرير محل النزاع بدقة"], '
            '"actionable_steps": ["أضف قول المالكية وتفصيل القرافي"]}\n```'
        )
        self.assertEqual(parsed["scientific_score"], 88)
        self.assertEqual(len(parsed["gaps"]), 1)
        self.assertEqual(len(parsed["actionable_steps"]), 1)

        with open(os.path.join(ROOT, "web_ui", "static", "js", "chat.js"), encoding="utf-8") as fh:
            chat_js = fh.read()
        with open(os.path.join(ROOT, "web_ui", "templates", "index.html"), encoding="utf-8") as fh:
            index_html = fh.read()
        self.assertIn("runResearchAuditCritique", chat_js)
        self.assertIn("التحليل والنقد", index_html)
        self.assertIn("raCritiqueCard", index_html)

    def test_audit_critique_reasoning_budget_and_empty_guard_1_10_958(self):
        """حالة ذهبية (1.10.958) لحادثة 2026-12-02 22:15 (openai/gpt-5 -> تعذر استخلاص التقييم):
        1) يجب ألا يمرّر api_chat_audit_critique ميزانية 2200 توكن ولا thinking_level='none'
           التي تترك نماذج التفكير مثل openai/gpt-5 تستهلك كامل الميزانية في التفكير وتعيد نصًا فارغًا.
        2) _parse_audit_critique_json يرمّم JSON محاطًا بنص أو فاصلة أخيرة زائدة ويعيد parsed_ok=False عند الفراغ."""
        import inspect
        src = inspect.getsource(server.api_chat_audit_critique)
        self.assertNotIn("max_tokens=2200", src,
                         "ميزانية 2200 توكن تبتلعها نماذج التفكير مثل openai/gpt-5 قبل كتابة الـ JSON")
        self.assertIn('thinking_level="low"', src,
                      "يجب تمرير thinking_level='low' لتقييد تفكير نماذج Reasoning مثل gpt-5")

        empty_p = server._parse_audit_critique_json("")
        self.assertFalse(empty_p.get("parsed_ok", True),
                         "يجب وسم الناتج الفارغ بـ parsed_ok=False لئلا يُحفظ كـ 200 OK فاسد")

        noisy = 'إليك التقييم:\n{"scientific_score": 91, "verdict": "بحث محرر ومتقن.", "gaps": ["غياب قول المالكية",], "attribution_notes": [], "strengths": ["تحرير دقيق"], "actionable_steps": ["أضف قول المالكية"]}\nشكرًا.'
        good_p = server._parse_audit_critique_json(noisy)
        self.assertTrue(good_p.get("parsed_ok"))
        self.assertEqual(good_p["scientific_score"], 91)
        self.assertEqual(good_p["gaps"], ["غياب قول المالكية"])

    def test_audit_critique_models_order_and_followup_input_1_10_959(self):
        """حالة ذهبية (1.10.959) لضبط «تحليل ونقد»:
        1) ترتيب نماذج النقد: الأول google/gemini-4-neon، والثاني meta/muse-wonder،
           والثالث anthropic/claude-sonnet-5.5.
        2) زر «↩️ استدراك» يدرج النص في مربع الحوار الحقيقي #chatInputText."""
        with open(os.path.join(ROOT, "web_ui", "static", "js", "chat.js"), encoding="utf-8") as fh:
            chat_js = fh.read()
        i1 = chat_js.find("'google/gemini-4-neon'")
        i2 = chat_js.find("'anthropic/claude-sonnet-5.5'", i1 if i1 >= 0 else 0)
        i3 = chat_js.find("'meta/muse-wonder'", i1 if i1 >= 0 else 0)
        self.assertGreater(i1, 0, "يجب وجود google/gemini-4-neon كأول نموذج نقد في chat.js")
        self.assertGreater(i2, i1, "يجب وجود anthropic/claude-sonnet-5.5 بعد google/gemini-4-neon")
        self.assertGreater(i3, i1, "يجب وجود meta/muse-wonder ضمن نماذج النقد")

        m_fn = re.search(r"function applyCritiqueFollowup[\s\S]*?\n\}", chat_js)
        self.assertIsNotNone(m_fn)
        self.assertIn("chatInputText", m_fn.group(0),
                      "يجب أن يدرج applyCritiqueFollowup نص الاستدراك في مربع الحوار #chatInputText")

    def test_amendment_close_and_consolidate_no_mcp_1_10_960(self):
        """حالة ذهبية (1.10.960) لدورة الاستدراك وإغلاق البحث دون MCP:
        1) تسجيل مسار POST /api/chat/consolidate ودالة _build_consolidate_messages في server.py.
        2) إغلاق البحث يستدعي النموذج الأساسي عبر call_openrouter_raw مباشرةً بلا أي أدوات MCP.
        3) في الواجهة (chat.js): جواب الاستدراك (is_amendment_reply) يُزيل زر تدقيق البحث
           ويستبدله بزر «إغلاق البحث» (closeAndConsolidateResearch) الذي يدمج الاستدراكات
           وينسّق النسخة النهائية عبر /api/chat/consolidate."""
        import inspect

        routes = {getattr(r, "path", "") for r in server.app.routes}
        self.assertIn("/api/chat/consolidate", routes,
                      "يجب تسجيل مسار POST /api/chat/consolidate لإغلاق البحث ودمج الاستدراكات")
        self.assertTrue(hasattr(server, "_build_consolidate_messages"),
                        "يجب تعريف server._build_consolidate_messages لبناء موجه الدمج")

        msgs = server._build_consolidate_messages(
            question="مسألة النسخ قبل التمكن",
            base_answer="<p>نص البحث الأصلي.</p>",
            amendments=[{"prompt": "أضف قول المالكية", "answer": "<p>نص الاستدراك في المذهب المالكي.</p>"}],
        )
        self.assertEqual(len(msgs), 2)
        self.assertIn("نص البحث الأصلي", msgs[1]["content"])
        self.assertIn("نص الاستدراك في المذهب المالكي", msgs[1]["content"])

        src = inspect.getsource(server.api_chat_consolidate)
        self.assertIn("call_openrouter_raw", src, "يجب استدعاء النموذج الأساسي مباشرة عبر call_openrouter_raw")
        self.assertNotIn("_mcp_model_loop", src, "يُمنع إرسال أي طلبات للـ MCP عند إغلاق البحث")
        self.assertNotIn("mcp_openai_tools", src, "يُمنع ربط أي أدوات MCP عند إغلاق البحث")

        with open(os.path.join(ROOT, "web_ui", "static", "js", "chat.js"), encoding="utf-8") as fh:
            chat_js = fh.read()
        self.assertIn("is_amendment_reply", chat_js)
        self.assertIn("closeAndConsolidateResearch", chat_js)
        self.assertIn("إغلاق البحث", chat_js)
        self.assertIn("/api/chat/consolidate", chat_js)

    def test_consolidate_no_empty_footnotes_and_academic_print_1_10_961(self):
        """1.10.961: منع الحواشي الفارغة (ينظر:.) عند انقطاع </ol>، وتجريد وسوم
        cit-src من مدخلات الدمج لتقليص التوكنات وتمكين إعادة الختم الطازج،
        ورفع max_tokens والاستكمال الآلي عند انقطاع الحواشي والالتزام بصياغة الطباعة الأكاديمية."""
        import inspect
        import web_ui.server as srv

        # 1) _dedupe_footnote_citations_and_entries لا يجوز أبدًا أن تحذف cit-src من حاشية أخرى
        # وتتركها «ينظر:.» حتى لو كانت </ol> مفقودة!
        truncated_html = (
            '<p style="text-indent:30px">فقرة أولى.<sup><small>(١)</small></sup> '
            'وفقرة ثانية.<sup><small>(٢)</small></sup></p>\n<hr>\n<ol>\n'
            '<li id="fn1"><sup><small>(١)</small></sup> ينظر: '
            '<span class="cit-src" data-book="إرشاد الفحول" data-book-id="4283" data-part="2" data-page="58">'
            'إرشاد الفحول للشوكاني (2-58)</span>.</li>\n'
            '<li id="fn2"><sup><small>(٢)</small></sup> ينظر: '
            '<span class="cit-src" data-book="إرشاد الفحول" data-book-id="4283" data-part="2" data-page="58">'
            'إرشاد الفحول للشوكاني (2-58)</span>.</li>\n'
            '<li id="fn3"><sup><small'
        )
        deduped = srv._dedupe_footnote_citations_and_entries(truncated_html)
        self.assertNotIn("ينظر:.", deduped, "يجب ألا تتحول أي حاشية إلى «ينظر:.» فارغة!")
        self.assertNotIn("انظر:.", deduped, "يجب ألا تتحول أي حاشية إلى «انظر:.» فارغة!")

        # 2) _build_consolidate_messages يجرّد وسوم <span class="cit-src"> من الدخل
        # مع حفظ اسم الكتاب وطبعته والصفحة كنص صافٍ حتى يعيد _mcp_print_finalize ختمها بالكامل
        base_with_spans = (
            '<p style="text-indent:30px">نص أصلي.<sup><small>(١)</small></sup></p>\n<hr>\n<ol>\n'
            '<li id="fn1"><sup><small>(١)</small></sup> ينظر: '
            '<span class="cit-src" data-book="البحر المحيط في أصول الفقه - ط الكتبي" '
            'data-rel-path="11/5758" data-book-id="5758" data-part="5" data-page="229" data-quote="نص طويل">'
            'البحر المحيط في أصول الفقه لبدر الدين الزركشي (5-229)</span>.</li>\n</ol>'
        )
        msgs = srv._build_consolidate_messages(
            question="النسخ قبل التمكن",
            base_answer=base_with_spans,
            amendments=[{"prompt": "موقف المالكية", "answer": "<p>الباجي.</p>"}],
        )
        user_msg = msgs[1]["content"]
        self.assertNotIn("<span class=\"cit-src\"", user_msg, "يجب تجريد وسوم cit-src من مدخلات الدمج لتقليص التوكنات ومنع أختام معطوبة")
        self.assertIn("ط الكتبي", user_msg, "يجب حفظ اسم الطبعة من data-book عند تجريد cit-src")
        self.assertIn("(5-229)", user_msg)
        self.assertIn("لا تذكر أسماء الكتب", msgs[0]["content"])

        # 3) api_chat_consolidate يستخدم أقصى سقف توكنات متاح عبر resolve_model_max_output_tokens ويدعم استكمال الحواشي المنقطعة بلا MCP
        src = inspect.getsource(srv.api_chat_consolidate)
        self.assertTrue(
            "32768" in src or "resolve_model_max_output_tokens" in src,
            "يجب رفع max_tokens إلى 32768 أو استخدام resolve_model_max_output_tokens لمنع انقطاع الحواشي",
        )
        self.assertTrue(
            hasattr(srv, "_consolidate_check_completeness"),
            "يجب وجود فاحص حتمي لاكتمال الحواشي وخلوها من الحواشي الفارغة بعد الدمج",
        )
        chk = srv._consolidate_check_completeness(
            '<p style="text-indent:30px">نص.<sup><small>(١)</small></sup> و<sup><small>(٢)</small></sup></p>'
            '<hr><ol><li id="fn1"><sup><small>(١)</small></sup> ينظر: كتاب (1-2).</li></ol>'
        )
        self.assertFalse(chk["complete"], "يجب اكتشاف نقص الحاشية (٢)")
        self.assertIn(2, chk["missing_fn_nums"])

    def test_model_max_output_tokens_and_amendment_critical_autonomy_1_10_962(self):
        """1.10.962:
        1) رفع سقف max_tokens في كامل التطبيق إلى أعلى حد يتيحه النموذج عبر
           resolve_model_max_output_tokens + OPENROUTER_MAX_OUTPUT + حماية التراجع عند 400.
        2) توجيه النموذج الأصلي في جولة الاستدراك أنه غير مُلزَم بملاحظة المدقق/الناقد
           إن لم يكن لها وجه صحيح معتبر، وله حق الاعتراض الموثق والتحقق باستعلام MCP محدد."""
        import inspect
        import web_ui.server as srv

        # 1) سقف التوكن الأعلى لكل نموذج
        self.assertTrue(hasattr(srv, "resolve_model_max_output_tokens"))
        self.assertTrue(hasattr(srv, "OPENROUTER_MAX_OUTPUT"))
        self.assertGreaterEqual(srv.resolve_model_max_output_tokens("anthropic/claude-sonnet-5.5"), 64000)
        self.assertGreaterEqual(srv.resolve_model_max_output_tokens("openai/gpt-5"), 128000)
        self.assertGreaterEqual(srv.resolve_model_max_output_tokens("google/gemini-4-neon"), 65536)
        self.assertGreaterEqual(srv.resolve_model_max_output_tokens("meta/muse-wonder"), 65536)

        # التقاط السقف الفعلي من كتالوج OpenRouter (top_provider.max_completion_tokens)
        srv._parse_openrouter_model({
            "id": "test-vendor/scholar-max-96k",
            "top_provider": {"max_completion_tokens": 96000},
        })
        self.assertEqual(srv.resolve_model_max_output_tokens("test-vendor/scholar-max-96k"), 96000)
        srv.OPENROUTER_MAX_OUTPUT.pop("test-vendor/scholar-max-96k", None)

        # حماية التراجع الذكي من رسائل 400 للمزوّد
        self.assertEqual(srv._extract_allowed_max_tokens_from_error("max_tokens exceeds maximum of 16384", 65536), 16384)
        self.assertLess(srv._extract_allowed_max_tokens_from_error("max_tokens too large", 65536), 65536)

        # استخدام resolve_model_max_output_tokens في المسارات الرئيسية
        for fn_obj in (srv._mcp_model_loop, srv.api_chat_consolidate, srv.api_chat_audit_critique):
            self.assertIn("resolve_model_max_output_tokens", inspect.getsource(fn_obj))

        # 2) استقلالية النموذج الأصلي في الاستدراك وحق الاعتراض والتحقق عبر MCP
        self.assertTrue(hasattr(srv, "_AMENDMENT_CRITICAL_VERIFY_RULE"))
        rule = srv._AMENDMENT_CRITICAL_VERIFY_RULE
        self.assertIn("لا يلزمك", rule)
        self.assertIn("الاعتراض", rule)
        self.assertIn("استعلام", rule)

        req_fields = getattr(srv.ChatRequest, "model_fields", {}) or {}
        self.assertIn("is_amendment", req_fields, "يجب دعم حقل is_amendment في ChatRequest")

        # التوجيه داخل الدمج يراعي حالة اعتراض النموذج الأصلي في الاستدراك
        cons_msgs = srv._build_consolidate_messages("سؤال", "<p>أصل</p>", [{"prompt": "استدراك", "answer": "<p>رد</p>"}])
        self.assertIn("اعترض", cons_msgs[0]["content"])

        with open(os.path.join(ROOT, "web_ui", "static", "js", "chat.js"), encoding="utf-8") as fh:
            chat_js = fh.read()
        self.assertIn("is_amendment:", chat_js)

    def test_merge_integrity_diff_and_draft_collapse_1_10_963(self):
        """1.10.963: فاحص سلامة الدمج الحتمي (_audit_consolidation_integrity) ومقارنة
        قبل/بعد الإغلاق + طيّ المسودات والاستدراكات في الواجهة."""
        import inspect
        import web_ui.server as srv

        self.assertTrue(
            hasattr(srv, "_audit_consolidation_integrity"),
            "يجب وجود الدالة الحتمية _audit_consolidation_integrity في server.py",
        )
        base_html = (
            '<p style="text-indent:30px">قول الجمهور في المسألة.<sup><small>(١)</small></sup></p>\n'
            '<hr><ol>'
            '<li id="fn1"><sup><small>(١)</small></sup> ينظر: '
            '<span class="cit-src" data-book="البحر المحيط - ط الكتبي" data-book-id="5758" data-part="5" data-page="229">'
            'البحر المحيط (5-229)</span>؛ '
            '<span class="cit-src" data-book="شرح مختصر الروضة" data-book-id="3935" data-part="2" data-page="281">'
            'شرح مختصر الروضة (2-281)</span>.</li></ol>'
        )
        amend_html = (
            '<p style="text-indent:30px">موقف المالكية عند الباجي.<sup><small>(١)</small></sup></p>\n'
            '<hr><ol>'
            '<li id="fn1"><sup><small>(١)</small></sup> انظر: '
            '<span class="cit-src" data-book="الإشارة للباجي" data-book-id="5457" data-part="" data-page="70">'
            'الإشارة للباجي ص(70)</span>.</li></ol>'
        )
        # حالة 1: دمج سليم 100% حفظ الأصل (2/2) ودمج الاستدراك (1/1) بلا اختلاق
        merged_clean = (
            '<p style="text-indent:30px">قول الجمهور وموقف المالكية معًا بتفصيل محرّر.<sup><small>(١)</small></sup> '
            'ونصّ الباجي.<sup><small>(٢)</small></sup></p>\n<hr><ol>'
            '<li id="fn1"><sup><small>(١)</small></sup> ينظر: '
            '<span class="cit-src" data-book="البحر المحيط - ط الكتبي" data-book-id="5758" data-part="5" data-page="229">'
            'البحر المحيط (5-229)</span>؛ '
            '<span class="cit-src" data-book="شرح مختصر الروضة" data-book-id="3935" data-part="2" data-page="281">'
            'شرح مختصر الروضة (2-281)</span>.</li>'
            '<li id="fn2"><sup><small>(٢)</small></sup> انظر: '
            '<span class="cit-src" data-book="الإشارة للباجي" data-book-id="5457" data-part="" data-page="70">'
            'الإشارة للباجي ص(70)</span>.</li></ol>'
        )
        rep = srv._audit_consolidation_integrity(base_html, [{"prompt": "المالكية", "answer": amend_html}], merged_clean)
        self.assertEqual(rep["base_total"], 2)
        self.assertEqual(rep["base_preserved"], 2)
        self.assertEqual(rep["base_preserved_pct"], 100)
        self.assertEqual(rep["amend_new_total"], 1)
        self.assertEqual(rep["amend_new_included"], 1)
        self.assertEqual(rep["dropped_citations"], [])
        self.assertEqual(rep["hallucinated_citations"], [])
        self.assertEqual(rep["diff"]["footnotes"]["before"], 1)
        self.assertEqual(rep["diff"]["footnotes"]["after"], 2)
        self.assertEqual(rep["diff"]["footnotes"]["delta"], 1)

        # حالة 2: دمج أسقط مرجعًا من الأصل وأضاف كتابًا غير موجود لا في الأصل ولا في الاستدراك
        merged_bad = (
            '<p style="text-indent:30px">نص مدمج.<sup><small>(١)</small></sup></p>\n<hr><ol>'
            '<li id="fn1"><sup><small>(١)</small></sup> ينظر: '
            '<span class="cit-src" data-book="البحر المحيط - ط الكتبي" data-book-id="5758" data-part="5" data-page="229">'
            'البحر المحيط (5-229)</span>؛ '
            '<span class="cit-src" data-book="كتاب مختلق" data-book-id="99999" data-part="1" data-page="10">'
            'كتاب مختلق (1-10)</span>.</li></ol>'
        )
        rep_bad = srv._audit_consolidation_integrity(base_html, [{"prompt": "المالكية", "answer": amend_html}], merged_bad)
        self.assertEqual(rep_bad["base_preserved"], 1)
        self.assertEqual(rep_bad["base_preserved_pct"], 50)
        self.assertEqual(len(rep_bad["dropped_citations"]), 1)
        self.assertEqual(len(rep_bad["hallucinated_citations"]), 1)

        # تكامل /api/chat/consolidate مع merge_integrity
        src = inspect.getsource(srv.api_chat_consolidate)
        self.assertIn("_audit_consolidation_integrity", src)
        self.assertIn("merge_integrity", src)

        # الواجهة: مقارنة قبل/بعد + طيّ المسودات
        with open(os.path.join(ROOT, "web_ui", "static", "js", "chat.js"), encoding="utf-8") as fh:
            chat_js = fh.read()
        self.assertIn("toggleConsolidationDiff", chat_js)
        self.assertIn("toggleClosedResearchDrafts", chat_js)
        self.assertIn("merge_integrity", chat_js)
        self.assertIn("chat-collapsed-drafts-bar", chat_js)

    def test_pdf_priority_and_audit_auto_repair_1_10_964(self):
        """1.10.964: رفع تغطية المصوّرات PDF تلقائيًا (preferred_pdf_book_id +
        _boost_pdf_in_search_results) + زر إصلاح الإحالات المشتبه بها آليًا
        من لوحة التدقيق (POST /api/chat/audit/repair)."""
        import inspect
        import shamela_pdf as spdf
        import library_search as ls
        import web_ui.server as srv

        # 1) خريطة الطبعات المصوّرة PDF الشقيقة في shamela_pdf
        self.assertTrue(hasattr(spdf, "preferred_pdf_edition_map"))
        self.assertTrue(hasattr(spdf, "preferred_pdf_book_id"))
        ed_map = spdf.preferred_pdf_edition_map()
        self.assertIsInstance(ed_map, dict)
        # بدائل الطبعات المعتمدة تُربط بنظيرتها المصوّرة PDF
        self.assertEqual(spdf.preferred_pdf_book_id(3587), 267)
        self.assertEqual(spdf.preferred_pdf_book_id(2992), 2437)
        self.assertEqual(spdf.preferred_pdf_book_id(1477), 222)

        # 2) تفضيل PDF التلقائي في نتائج البحث ووسم has_pdf
        self.assertTrue(hasattr(ls.LibraryIndex, "_boost_pdf_in_search_results"))
        sample_hits = [
            {"book_id": 3587, "title": "مذكرة أصول الفقه - ط العلوم", "author": "الشنقيطي", "score": -5.0},
            {"book_id": 267, "title": "مذكرة أصول الفقه - ط عطاءات العلم", "author": "الشنقيطي", "score": -4.8},
            {"book_id": 2437, "title": "المغني لابن قدامة - ت التركي", "author": "ابن قدامة", "score": -4.9},
        ]
        boosted = ls.LibraryIndex._boost_pdf_in_search_results(sample_hits)
        self.assertTrue(all("has_pdf" in h for h in boosted))
        # الطبعة المصوّرة #267 تطوي البديلة #3587 وتتصدر
        bids_out = [h["book_id"] for h in boosted]
        self.assertIn(267, bids_out)
        self.assertNotIn(3587, bids_out)

        # 3) محرك الإصلاح الآلي الحتمي + مسار /api/chat/audit/repair
        self.assertTrue(hasattr(srv, "_repair_research_citations"))
        self.assertTrue(hasattr(srv, "api_chat_audit_repair"))
        sample_html = (
            '<p style="text-indent:30px">نص علمي ثابت لا يتغير.<sup><small>(١)</small></sup></p>\n'
            '<hr><ol><li id="fn1"><sup><small>(١)</small></sup> ينظر: '
            '<span class="cit-src" data-book="صحيح البخاري - ن عطاءات العلم" data-book-id="1228" data-part="1" data-page="1">'
            'صحيح البخاري (1-1)</span>.</li></ol>'
        )
        repaired_html, rep_sum = srv._repair_research_citations(sample_html)
        self.assertIn("نص علمي ثابت لا يتغير.", repaired_html)
        self.assertIn("total_changes", rep_sum)
        self.assertIn("pdf_upgraded", rep_sum)
        self.assertIn("mismatches_fixed", rep_sum)
        self.assertNotIn("call_openrouter_raw", inspect.getsource(srv._repair_research_citations))

        # 4) الواجهة: زر الإصلاح في لوحة التدقيق
        with open(os.path.join(ROOT, "web_ui", "templates", "index.html"), encoding="utf-8") as fh:
            idx_html = fh.read()
        with open(os.path.join(ROOT, "web_ui", "static", "js", "chat.js"), encoding="utf-8") as fh:
            chat_js = fh.read()
        self.assertIn("raRepairBtn", idx_html)
        self.assertIn("repairResearchAuditCitations", idx_html)
        self.assertIn("repairResearchAuditCitations", chat_js)
        self.assertIn("/api/chat/audit/repair", chat_js)

    def test_specialized_dossiers_aqeedah_qawaid_tafsir_1_10_965(self):
        """1.10.965: إكمال الدوسيهات المتخصصة الثلاثة (العقيدة aqeedah_dossier +
        القواعد الفقهية qawaid_dossier + التفسير الموضوعي tafsir_dossier)
        بأمهات الكتب المصوّرة PDF ونافذة ±1 صفحة وتوجيه fiqh_dossier(discipline=...)."""
        import library_search as ls
        import shamela_local_mcp as slm
        import shamela_pdf as spdf

        # 1) توفر الدوال في LibraryIndex
        for fn_name in ("dossier_aqeedah", "dossier_qawaid", "dossier_tafsir"):
            self.assertTrue(hasattr(ls.LibraryIndex, fn_name), f"ينقص {fn_name} في LibraryIndex")

        # 2) تسجيل الأدوات الثلاث في MCP + دعم discipline في fiqh_dossier
        tool_names = {t["function"]["name"] for t in slm.SHAMELA_MCP_TOOLS_SPEC}
        for tname in ("aqeedah_dossier", "qawaid_dossier", "tafsir_dossier"):
            self.assertIn(tname, tool_names, f"يجب تسجيل الأداة {tname} في SHAMELA_MCP_TOOLS_SPEC")
            self.assertTrue(hasattr(slm, tname), f"يجب وجود الدالة {tname} في shamela_local_mcp")

        fiqh_schema = next(t["function"]["parameters"]["properties"]["discipline"]
                           for t in slm.SHAMELA_MCP_TOOLS_SPEC if t["function"]["name"] == "fiqh_dossier")
        for disc in ("fiqh", "usul", "aqeedah", "qawaid", "tafsir"):
            self.assertIn(disc, fiqh_schema.get("enum") or [])

        # 3) اختبار حي سريع لكل دوسيه عبر محرك الشاملة الحقيقي (brief=True للسرعة)
        aq = slm.aqeedah_dossier("رؤية الله يوم القيامة", per_school=2, brief=True)
        self.assertEqual(aq.get("discipline"), "aqeedah")
        self.assertGreaterEqual(aq.get("texts_attached", 0), 2)
        self.assertIn("السلف_وأصول_السنة", aq.get("schools") or {})

        qw = slm.qawaid_dossier("المشقة تجلب التيسير", per_school=2, brief=True)
        self.assertEqual(qw.get("discipline"), "qawaid")
        self.assertGreaterEqual(qw.get("texts_attached", 0), 2)
        self.assertIn("الأشباه_والنظائر_والشافعية_والحنفية", qw.get("schools") or {})

        tf = slm.tafsir_dossier("النسخ في القرآن", per_school=2, brief=True)
        self.assertEqual(tf.get("discipline"), "tafsir")
        self.assertGreaterEqual(tf.get("texts_attached", 0), 2)
        self.assertIn("المأثور_والرواية", tf.get("schools") or {})

        # 4) توحيد الطبعات المصوّرة PDF في shamela_pdf
        for cid in (2970, 175, 196, 28, 5423, 5606, 2994):
            self.assertIn(cid, spdf.CANONICAL_EDITION_IDS)

    def test_models_analytics_dashboard_1_10_966(self):
        """1.10.966: لوحة إحصائيات ومقارنة أداء النماذج عبر أبحاث المستخدم:
        - تجميع حتمي سريع لدرجات الجودة والتوثيق والتطابق وتغطية PDF والزمن والكتب والأخطاء لكل نموذج.
        - دعم الأبحاث ذات research_audit المحفوظ + التحليل بأثر رجعي للأبحاث القديمة ذات أختام cit-src.
        - استبعاد الاستدراكات اختياريًا + حساب الأبطال (champions) والسلسلة الزمنية (timeline).
        - تكامل الواجهة (index.html + chat.js) والـ API (GET /api/chat/analytics/models)."""
        import server as srv
        from pathlib import Path

        self.assertTrue(hasattr(srv, "_build_models_analytics"),
                        "يجب وجود الدالة الحتمية _build_models_analytics في server.py")

        sample_sessions = [
            {
                "id": "sess-1",
                "title": "مسألة النسخ قبل التمكن",
                "createdAt": "2026-12-01T10:00:00",
                "messages": [
                    {"role": "user", "content": "ما حكم النسخ قبل التمكن؟"},
                    {
                        "role": "assistant",
                        "model": "anthropic/claude-opus-4.5",
                        "duration_ms": 62000,
                        "content": "<p>بحث موثق</p>",
                        "research_audit": {
                            "scores": {
                                "overall": 92, "grade": "ممتاز",
                                "documentation": 96, "verification": 95,
                                "diversity": 90, "pdf_coverage": 88, "efficiency": 91,
                            },
                            "metrics": {
                                "footnotes": 18, "stamps": 24, "unique_books": 10,
                                "pdf_stamps": 21, "pdf_pct": 88,
                                "unresolved": 0, "mismatches": 0,
                                "rounds_count": 3, "duration_sec": 62.0,
                            },
                        },
                    },
                    {
                        "role": "assistant",
                        "model": "anthropic/claude-opus-4.5",
                        "is_amendment_reply": True,
                        "duration_ms": 20000,
                        "content": "<p>استدراك</p>",
                        "research_audit": {
                            "scores": {
                                "overall": 75, "grade": "جيد",
                                "documentation": 80, "verification": 80,
                                "diversity": 70, "pdf_coverage": 50, "efficiency": 85,
                            },
                            "metrics": {
                                "footnotes": 4, "stamps": 4, "unique_books": 2,
                                "pdf_stamps": 2, "pdf_pct": 50,
                                "unresolved": 0, "mismatches": 0,
                                "rounds_count": 1, "duration_sec": 20.0,
                            },
                        },
                    },
                ],
            },
            {
                "id": "sess-2",
                "title": "حكم بيع العينة",
                "createdAt": "2026-12-02T14:30:00",
                "messages": [
                    {"role": "user", "content": "ما حكم بيع العينة؟"},
                    {
                        "role": "assistant",
                        "model": "openai/gpt-5.2",
                        "duration_ms": 38000,
                        "consolidated": True,
                        "content": (
                            '<p>تحرير المسألة<sup>[1]</sup>.</p><hr><ol>'
                            '<li>ينظر: <span class="cit-src" data-book-id="2970" data-part="1" data-page="10" '
                            'data-rel-path="002970">شرح العقيدة الطحاوية (1-10)</span>.</li></ol>'
                        ),
                    },
                ],
            },
        ]

        # 1) استبعاد الاستدراكات افتراضيًا: يجب أن يظهر نموذجان فقط (كل واحد ببحث واحد)
        rep = srv._build_models_analytics(sample_sessions, include_amendments=False)
        self.assertEqual(rep["summary"]["total_researches"], 2)
        self.assertEqual(rep["summary"]["models_count"], 2)
        by_model = {m["model"]: m for m in rep["models"]}
        self.assertIn("anthropic/claude-opus-4.5", by_model)
        self.assertIn("openai/gpt-5.2", by_model)
        self.assertEqual(by_model["anthropic/claude-opus-4.5"]["count"], 1)
        self.assertEqual(by_model["anthropic/claude-opus-4.5"]["avg_overall"], 92.0)
        self.assertEqual(by_model["openai/gpt-5.2"]["count"], 1)
        self.assertEqual(by_model["openai/gpt-5.2"]["consolidated_count"], 1)
        self.assertGreater(by_model["openai/gpt-5.2"]["avg_stamps"], 0)
        self.assertTrue(len(by_model["openai/gpt-5.2"]["recent_researches"]) >= 1)
        self.assertEqual(rep["summary"]["champions"]["fastest"]["model"], "openai/gpt-5.2")
        self.assertTrue(len(rep["timeline"]) == 2)

        # 2) مع شمول الاستدراكات: يصبح لـ claude-opus-4.5 بحثان ومتوسطه (92+75)/2 = 83.5
        rep_all = srv._build_models_analytics(sample_sessions, include_amendments=True)
        by_model_all = {m["model"]: m for m in rep_all["models"]}
        self.assertEqual(by_model_all["anthropic/claude-opus-4.5"]["count"], 2)
        self.assertAlmostEqual(by_model_all["anthropic/claude-opus-4.5"]["avg_overall"], 83.5, places=1)

        # 3) وجود مسار API وعناصر الواجهة
        srv_txt = Path(srv.__file__).read_text(encoding="utf-8")
        self.assertIn('/api/chat/analytics/models', srv_txt)

        root = Path(srv.__file__).resolve().parent
        idx_html = (root / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="modelsAnalyticsModal"', idx_html)
        self.assertIn("openModelsAnalyticsDashboard", idx_html)

        chat_js = (root / "static" / "js" / "chat.js").read_text(encoding="utf-8")
        self.assertIn("openModelsAnalyticsDashboard", chat_js)
        self.assertIn("/api/chat/analytics/models", chat_js)

    def test_live_request_tracer_1_10_967(self):
        """1.10.967: نظام متابعة الطلب في الوقت الفعلي (Live Request Tracer):
        - تسجيل مراحل الرحلة (التطبيق ← الخادم ← OpenRouter ← الشاملة MCP ← بوابة التوثيق ← العودة)
        - تحديث النموذج العامل حاليًا، التوكنات، أزمنة الخطوات، وتوزيع الوقت بدقة
        - نقاط النهاية الحية /api/chat/trace/{trace_id} و /api/chat/trace/{trace_id}/stream
        - زر «📡 متابعة الطلب» في فقاعة الانتظار وزر «📡 رحلة الطلب» على الرسالة المحفوظة + نافذة ECharts."""
        import server as srv
        from pathlib import Path

        for attr in ("_trace_start", "_trace_event", "_trace_finish", "_trace_snapshot", "ChatRequest"):
            self.assertTrue(hasattr(srv, attr), f"ينقص {attr} في server.py")

        # 1) ChatRequest يقبل trace_id اختياريًا
        req = srv.ChatRequest(messages=[{"role": "user", "content": "سؤال تجريبي"}], trace_id="tr-test-967")
        self.assertEqual(req.trace_id, "tr-test-967")

        # 2) دورة حياة تتبّع كاملة: بدء → OpenRouter → MCP → OpenRouter → بوابة التوثيق → اكتمال
        tid = "tr-golden-967"
        srv._trace_start(tid, mode="mcp_raw", model="anthropic/claude-sonnet-5.5",
                         thinking_level="medium", question="حكم النسخ قبل التمكن")
        srv._trace_event(tid, stage="openrouter", action="llm_request",
                         label="إرسال الجولة 1 إلى OpenRouter",
                         model="anthropic/claude-sonnet-5.5", round_num=1)
        srv._trace_event(tid, stage="openrouter", action="llm_response",
                         label="عودة الجولة 1 من OpenRouter",
                         model="anthropic/claude-sonnet-5.5", round_num=1,
                         latency_ms=2150, prompt_tokens=1800, completion_tokens=420)
        srv._trace_event(tid, stage="mcp", action="mcp_call",
                         label="تنفيذ أداة fiqh_dossier", tool="fiqh_dossier", round_num=1)
        srv._trace_event(tid, stage="mcp", action="mcp_done",
                         label="اكتمال fiqh_dossier", tool="fiqh_dossier",
                         round_num=1, latency_ms=850, cached=False, detail="12 نصًا")
        srv._trace_event(tid, stage="finalize", action="finalize_done",
                         label="اكتمال بوابة التوثيق والختم الآلي", latency_ms=640)
        snap = srv._trace_finish(tid, status="completed")

        self.assertEqual(snap["trace_id"], tid)
        self.assertEqual(snap["status"], "completed")
        self.assertEqual(snap["progress_pct"], 100)
        self.assertEqual(snap["current_model"], "anthropic/claude-sonnet-5.5")
        self.assertEqual(snap["totals"]["llm_calls"], 1)
        self.assertEqual(snap["totals"]["mcp_calls"], 1)
        self.assertEqual(snap["totals"]["prompt_tokens"], 1800)
        self.assertEqual(snap["totals"]["completion_tokens"], 420)
        self.assertEqual(snap["totals"]["total_tokens"], 2220)
        self.assertGreaterEqual(snap["totals"]["openrouter_ms"], 2150)
        self.assertGreaterEqual(snap["totals"]["mcp_ms"], 850)
        self.assertGreaterEqual(snap["totals"]["finalize_ms"], 640)
        self.assertGreaterEqual(len(snap["events"]), 7)

        # 3) وجود نقاط النهاية وعناصر الواجهة (القيجات + الرسم الخطي + الزر)
        srv_txt = Path(srv.__file__).read_text(encoding="utf-8")
        self.assertIn('/api/chat/trace/{trace_id}/stream', srv_txt)
        self.assertIn('/api/chat/trace/{trace_id}', srv_txt)

        root = Path(srv.__file__).resolve().parent
        idx_html = (root / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="liveTraceModal"', idx_html)
        self.assertIn('id="ltChartLine"', idx_html)
        self.assertIn('id="ltGaugeProgress"', idx_html)

        chat_js = (root / "static" / "js" / "chat.js").read_text(encoding="utf-8")
        self.assertIn("openLiveTraceModal", chat_js)
        self.assertIn("openSavedMessageTrace", chat_js)
        self.assertIn("/api/chat/trace/", chat_js)

    def test_live_trace_propagates_across_threads_and_uses_mcp_direct_model_1_10_968(self):
        """عقد إصلاح 1.10.968:
        1) `_with_trace` ينقل trace_id إلى خيوط ThreadPoolExecutor الفرعية فلا تسقط أحداث
           MCP/OpenRouter في مسار MCP المباشر أو الوكلاء أو المراسي.
        2) عند إرسال طلب `mcp_direct` يكون النموذج الابتدائي في التتبع هو نموذج خادم MCP نفسه
           وليس نموذج القائمة العامة (تجنّب الإيهام بظهور نموذج لا دور له في الجولة).
        3) `progress_pct` لا يتراجع للخلف ويتصاعد فعليًا مع كل حدث MCP وOpenRouter."""
        import concurrent.futures
        import server as srv
        from pathlib import Path

        self.assertTrue(hasattr(srv, "_with_trace"), "ينقص _with_trace لتمرير trace_id عبر الخيوط")

        # 1) تمرير trace_id داخل ThreadPoolExecutor
        tid = "tr-thread-prop-968"
        srv._trace_start(tid, mode="mcp_direct", model="anthropic/claude-sonnet-5.5",
                         thinking_level="medium", question="اختبار تمرير الخيوط")
        prev = srv._set_current_trace_id(tid)
        try:
            def _child_worker(idx: int):
                cur = srv._current_trace_id()
                srv._trace_event(
                    cur, stage="mcp", action="mcp_done",
                    label=f"أداة من خيط {idx}", model="anthropic/claude-sonnet-5.5",
                    tool=f"tool_{idx}", round_num=1, latency_ms=120,
                )
                return cur

            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
                seen = list(ex.map(srv._with_trace(_child_worker), [1, 2]))
            self.assertEqual(seen, [tid, tid])
        finally:
            srv._set_current_trace_id(prev)

        snap = srv._trace_snapshot(tid)
        self.assertIsNotNone(snap)
        self.assertEqual(snap["totals"]["mcp_calls"], 2)
        self.assertGreater(snap["progress_pct"], 25)
        self.assertEqual(snap["current_model"], "anthropic/claude-sonnet-5.5")

        # 2) _chat_endpoint_sync يختار نموذج خادم MCP المباشر بدلاً من req.model العام
        srv_txt = Path(srv.__file__).read_text(encoding="utf-8")
        self.assertIn("if req.mcp_direct:", srv_txt)
        self.assertIn("_with_trace(_one", srv_txt)
        self.assertIn("_with_trace(_worker_subagent", srv_txt)
        self.assertIn("_with_trace(_exec_one_call", srv_txt)
        self.assertIn("_with_trace(generate_anchor_panel", srv_txt)

        # 3) الواجهة تعرض نموذج خادم MCP المباشر في شريط المتابعة الأولي لا النموذج العام
        root = Path(srv.__file__).resolve().parent
        chat_js = (root / "static" / "js" / "chat.js").read_text(encoding="utf-8")
        self.assertIn("traceInitModelId", chat_js)

    def test_trace_bottleneck_advisor_1_10_969(self):
        """عقد مستشار تشخيص التأخّر (1.10.969) — أُزيل لاحقًا عند تبسيط واجهة التتبع."""
        import server as srv
        if not hasattr(srv, "_trace_build_bottleneck_digest"):
            self.skipTest("أُزيل قسم تشخيص التأخّر المنفصل في الإصدارات اللاحقة")

        sample_trace = {
            "trace_id": "tr-diag-969",
            "status": "completed",
            "mode": "mcp_direct",
            "question": "حكم بيع العينة في المذاهب الأربعة",
            "current_model": "openai/gpt-5",
            "models_used": ["openai/gpt-5"],
            "thinking_level": "high",
            "elapsed_ms": 48000,
            "active_round": 3,
            "totals": {
                "llm_calls": 2,
                "mcp_calls": 2,
                "mcp_cached": 0,
                "mcp_errors": 0,
                "prompt_tokens": 5200,
                "completion_tokens": 2000,
                "reasoning_tokens": 1400,
                "total_tokens": 7200,
                "openrouter_ms": 41000,
                "mcp_ms": 4500,
                "finalize_ms": 1500,
            },
            "events": [
                {"seq": 1, "ts_ms": 0, "stage": "app", "action": "client_dispatch", "label": "خروج الطلب", "latency_ms": 0},
                {"seq": 2, "ts_ms": 22000, "stage": "openrouter", "action": "llm_response", "label": "عودة الجولة 1",
                 "model": "openai/gpt-5", "round": 1, "latency_ms": 21500, "prompt_tokens": 2400, "completion_tokens": 900, "reasoning_tokens": 700, "total_tokens": 3300},
                {"seq": 3, "ts_ms": 26000, "stage": "mcp", "action": "mcp_done", "label": "اكتمال fiqh_dossier",
                 "model": "openai/gpt-5", "tool": "fiqh_dossier", "round": 1, "latency_ms": 3900},
                {"seq": 4, "ts_ms": 46000, "stage": "openrouter", "action": "llm_response", "label": "عودة الجولة 2",
                 "model": "openai/gpt-5", "round": 2, "latency_ms": 19500, "prompt_tokens": 2800, "completion_tokens": 1100, "reasoning_tokens": 700, "total_tokens": 3900},
            ],
        }

        digest = srv._trace_build_bottleneck_digest(sample_trace)
        self.assertEqual(digest["elapsed_sec"], 48.0)
        self.assertEqual(digest["totals"]["reasoning_ratio_pct"], 70.0)
        self.assertTrue(digest["by_model"])
        self.assertEqual(digest["by_model"][0]["model"], "openai/gpt-5")
        self.assertTrue(digest["by_tool"])
        self.assertEqual(digest["by_tool"][0]["tool"], "fiqh_dossier")
        self.assertGreaterEqual(digest["slowest_steps"][0]["duration_sec"], 21.0)

        sample_json = '''```json
        {
          "health_score": 52,
          "summary": "معظم الزمن (85%) استُهلك في نموذجي OpenRouter بسبب التفكير العالي.",
          "primary_bottleneck": {"source": "thinking", "target": "openai/gpt-5 (تفكير high)", "duration_sec": 41.0, "share_pct": 85.4, "reason": "توكنات التفكير بلغت 70% من الخرج."},
          "bottlenecks": [{"step": "عودة الجولة 1", "impact": "عالي", "duration_sec": 21.5, "detail": "زمن استجابة مرتفع"}],
          "faster_model_suggestion": {"should_change": true, "current_model": "openai/gpt-5", "recommended_model": "google/gemini-4-neon", "recommended_label": "Gemini 4 Neon", "expected_speedup": "أسرع بنحو 55%", "reason": "أسرع مع أدوات MCP"},
          "thinking_suggestion": {"action": "lower", "current_level": "high", "recommended_level": "medium", "reason": "خفض التفكير يقلص الزمن دون فقدان الدقة"},
          "query_rewrite_suggestion": {"should_rewrite": true, "rewritten_query": "حكم بيع العينة في المذاهب الأربعة مع أدلتها والراجح", "why_better": "توجيه أدق لأدوات الفقه"},
          "quick_tips": ["جرّب تفكير medium للأسئلة الفقهية المعتادة"]
        }
        ```'''
        parsed = srv._parse_trace_diagnose_json(sample_json)
        self.assertTrue(parsed["parsed_ok"])
        self.assertEqual(parsed["health_score"], 52)
        self.assertEqual(parsed["primary_bottleneck"]["source"], "thinking")
        self.assertEqual(parsed["faster_model_suggestion"]["recommended_model"], "google/gemini-4-neon")
        self.assertEqual(parsed["thinking_suggestion"]["action"], "lower")
        self.assertEqual(parsed["thinking_suggestion"]["recommended_level"], "medium")
        self.assertTrue(parsed["query_rewrite_suggestion"]["should_rewrite"])
        self.assertFalse(srv._parse_trace_diagnose_json("")["parsed_ok"])

        srv_txt = Path(srv.__file__).read_text(encoding="utf-8")
        self.assertIn('/api/chat/trace/diagnose', srv_txt)

        root = Path(srv.__file__).resolve().parent
        idx_html = (root / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="ltDiagSection"', idx_html)
        self.assertIn('id="ltDiagModelSelect"', idx_html)
        self.assertIn('id="ltDiagRunBtn"', idx_html)

        chat_js = (root / "static" / "js" / "chat.js").read_text(encoding="utf-8")
        self.assertIn("runLiveTraceDiagnosis", chat_js)
        self.assertIn("google/gemini-4-neon", chat_js)
        self.assertIn("meta/muse-wonder", chat_js)
        self.assertIn("applyTraceFasterModel", chat_js)
        self.assertIn("applyTraceThinkingLevel", chat_js)
        self.assertIn("applyTraceRewrittenQuery", chat_js)

        # عقد 1.10.970: تطبيق النموذج والتفكير يزامن بطاقات MCP في الوكلاء (مثل «داخلي») ويحفظها ويعيد رسمها
        self.assertIn("_ltSyncActiveAgentsConfig", chat_js)
        self.assertIn("_ltNormalizeThinkingLevel", chat_js)
        self.assertIn("saveAgentGroups(groups)", chat_js)
        agents_js = (root / "static" / "js" / "agents.js").read_text(encoding="utf-8")
        self.assertIn("cleanAgentModelTitle(agent.model)", agents_js)
        self.assertIn("if (level === 'max') return 'أقصى';", agents_js)
        # عقد 1.10.971: زر «إصلاح الإحالات آليًا» يعيد رسم اللوحة بـ _raRenderAuditData دون استدعاء _raRenderAll غير المعرّفة
        self.assertNotIn("_raRenderAll(", chat_js)
        self.assertIn("if (_raState.audit) _raRenderAuditData(_raState.audit, msg);", chat_js)

    def test_trace_cost_card_1_10_972(self):
        """عقد كرت كلفة البحث داخل نافذة متابعة الطلب في الوقت الفعلي (1.10.972):
        - `_resolve_usage_cost_usd` يستخرج الكلفة الفعلية من usage.cost أو يقدّرها من OPENROUTER_PRICING.
        - `_trace_event` يجمع cost_usd في totals ويسجلها في الحدث.
        - الواجهة تعرض كرت `ltCostCounter` مباشرة بعد كرت `ltTokensCounter` بالدولار والريال."""
        import server as srv
        from pathlib import Path

        self.assertTrue(hasattr(srv, "_resolve_usage_cost_usd"))
        # 1) كلفة فعلية مباشرة من OpenRouter
        c1, est1 = srv._resolve_usage_cost_usd("anthropic/claude-sonnet-5.5", {"cost": 0.0185, "prompt_tokens": 1000, "completion_tokens": 500})
        self.assertAlmostEqual(c1, 0.0185, places=5)
        self.assertFalse(est1)

        # 2) تقدير من OPENROUTER_PRICING عند غياب usage.cost
        srv.OPENROUTER_PRICING["test/sample-fast"] = (0.000001, 0.000004)
        c2, est2 = srv._resolve_usage_cost_usd("test/sample-fast", {"prompt_tokens": 2000, "completion_tokens": 500})
        self.assertAlmostEqual(c2, 0.004, places=5)
        self.assertTrue(est2)

        # 3) تجميع الكلفة في _trace_event
        tid = "tr-cost-972"
        srv._trace_start(tid, mode="mcp_direct", model="anthropic/claude-sonnet-5.5", question="اختبار كلفة البحث")
        srv._trace_event(tid, stage="openrouter", action="llm_response", label="جولة 1",
                         model="anthropic/claude-sonnet-5.5", latency_ms=900,
                         prompt_tokens=1000, completion_tokens=300, cost_usd=0.012, cost_estimated=False)
        srv._trace_event(tid, stage="openrouter", action="llm_response", label="جولة 2",
                         model="anthropic/claude-sonnet-5.5", latency_ms=800,
                         prompt_tokens=1500, completion_tokens=400, cost_usd=0.015, cost_estimated=False)
        snap = srv._trace_snapshot(tid)
        self.assertAlmostEqual(snap["totals"]["cost_usd"], 0.027, places=5)
        self.assertFalse(snap["totals"]["cost_estimated"])

        # 4) موضع الكرت بعد كرت التوكنات في index.html وحسابه في chat.js
        root = Path(srv.__file__).resolve().parent
        idx_html = (root / "templates" / "index.html").read_text(encoding="utf-8")
        pos_tok = idx_html.find('id="ltTokensCounter"')
        pos_cost = idx_html.find('id="ltCostCounter"')
        self.assertGreater(pos_tok, 0)
        self.assertGreater(pos_cost, pos_tok, "يجب أن يظهر كرت كلفة البحث بعد كرت إجمالي التوكنات المرصودة")

        chat_js = (root / "static" / "js" / "chat.js").read_text(encoding="utf-8")
        self.assertIn("_ltComputeTraceCost", chat_js)
        self.assertIn("ltCostCounter", chat_js)

    def test_mcp_direct_group_name_and_research_diag_label_1_10_973(self):
        """عقد تحديد اسم المجموعة في وضع MCP مباشر وتسمية «تشخيص البحث» (1.10.973):
        - `_mcp_direct_chat_sync` يعيد `agent_group` مشتقًا من `group_name` لعناصر `mcp_direct`.
        - `buildMcpDirectEntries` يمرّر `group_name` و`groupNames` ويعرضها في شارة المجموعة بعد الإجابة.
        - استبدال «تشخيص التأخّر» بعبارة «تشخيص البحث» في الواجهة."""
        import server as srv
        from pathlib import Path
        from types import SimpleNamespace

        # 1) الخادم يرجع agent_group الفعلي لـ mcp_direct حتى في الحالات المبكرة
        dummy_req = SimpleNamespace(
            mcp_direct=[
                {"name": "داخلي", "group_name": "مجموعة أصول الفقه", "url": "http://127.0.0.1:8085/mcp"},
                {"name": "تفسير", "group_name": "مجموعة أصول الفقه", "url": "http://127.0.0.1:8085/mcp"},
                {"name": "حديث", "group_name": "مجموعة التخريج", "url": "http://127.0.0.1:8085/mcp"},
            ],
            model="anthropic/claude-sonnet-5.5",
            provider="openrouter",
            thinking_level="medium",
            api_key="",
            messages=[],
        )
        dummy_http = SimpleNamespace(headers={}, cookies={}, state=SimpleNamespace())
        old_key_fn = srv.owner_openrouter_key
        try:
            srv.owner_openrouter_key = lambda *a, **k: ""
            out = srv._mcp_direct_chat_sync(dummy_req, dummy_http)
        finally:
            srv.owner_openrouter_key = old_key_fn
        self.assertEqual(out.get("agent_group"), "مجموعة أصول الفقه + مجموعة التخريج")

        # 2) الواجهة تمرّر group_name وتبني mcpDirectGroupLabel وتستخدم «تشخيص البحث» بدل «تشخيص التأخّر»
        root = Path(srv.__file__).resolve().parent
        idx_html = (root / "templates" / "index.html").read_text(encoding="utf-8")
        chat_js = (root / "static" / "js" / "chat.js").read_text(encoding="utf-8")

        self.assertIn("group_name: grp.name || ''", chat_js)
        self.assertIn("mcpDirectGroupLabel", chat_js)
        self.assertNotIn("تشخيص التأخّر", idx_html)
        self.assertNotIn("تشخيص التأخّر", chat_js)

    def test_fiqh_dossier_tiered_comparative_corpus_1_10_974(self):
        """عقد ترقية دوسيه الفقه بكتب فريق تحرير الفقه المقارن (1.10.974):
        - الطبقات الثلاث (المتقدمون · المتوسطون · المتأخرون) في كل مذهب مع وسم `tier` في `key_authorities`.
        - شريحة تفسير آيات الأحكام (`ayat_al_ahkam` — 16 كتابًا).
        - شريحة القواعد الفقهية والأصولية وتخريج الفروع على الأصول والمقاصد (`qawaid_usul_maqasid` — 37 كتابًا بوسم `sub_axis`).
        - توسيع شريحة الإجماع والخلاف العالي (`_KHILAF_SHURUH_IDS`) مع إرفاق النصوص في `fiqh_dossier`."""
        import library_search as ls
        import shamela_local_mcp as slm

        # 1) ثوابت الطبقات وآيات الأحكام والقواعد/تخريج الفروع/المقاصد والخلاف والإجماع
        tiers = ls.LibraryIndex._MADHHAB_TIER_IDS
        for mh in ("حنفي", "مالكي", "شافعي", "حنبلي", "ظاهري/فقه عام"):
            self.assertIn(mh, tiers)
            names = [t[0] for t in tiers[mh]]
            self.assertEqual(names, ["المتقدمون", "المتوسطون", "المتأخرون"])

        self.assertGreaterEqual(len(ls.LibraryIndex._AYAT_AHKAM_IDS), 16)
        for bid in (5614, 1306, 6074, 6075, 1690, 8301, 1234):
            self.assertIn(bid, ls.LibraryIndex._AYAT_AHKAM_IDS)

        self.assertGreaterEqual(len(ls.LibraryIndex._QAWAID_USUL_MAQASID_IDS), 35)
        for bid in (2177, 8433, 2174, 3019, 5466, 5757, 4281, 3075, 1622, 5423):
            self.assertIn(bid, ls.LibraryIndex._QAWAID_USUL_MAQASID_IDS)

        for bid in (1455, 1473, 2437, 5841, 4973, 8516, 4591, 1669, 5414, 1378, 5068, 8252, 2127, 7163):
            self.assertIn(bid, ls.LibraryIndex._KHILAF_SHURUH_IDS)
        # طرح التثريب يظل احتياطيًا أخيرًا لا يتقدّم الأمهات
        self.assertEqual(ls.LibraryIndex._KHILAF_SHURUH_IDS[-1], 3998)

        # 2) dossier_topic يوسم الطبقات الثلاث ويعيد ayat_al_ahkam وqawaid_usul_maqasid
        class _FakeCompIdx:
            _DOSSIER_LAYERS = ls.LibraryIndex._DOSSIER_LAYERS
            _MADHHAB_CATS = {"حنبلي": ["الفقه الحنبلي"]}
            _ENCYCLOPEDIA_IDS = [4278]
            _KHILAF_SHURUH_IDS = ls.LibraryIndex._KHILAF_SHURUH_IDS
            _KHILAF_RANK = ls.LibraryIndex._KHILAF_RANK
            _AYAT_AHKAM_IDS = ls.LibraryIndex._AYAT_AHKAM_IDS
            _QAWAID_USUL_SUBAXES = ls.LibraryIndex._QAWAID_USUL_SUBAXES
            _QAWAID_USUL_MAQASID_IDS = ls.LibraryIndex._QAWAID_USUL_MAQASID_IDS
            _edition_key = staticmethod(ls.LibraryIndex._edition_key)
            _prefer_pdf_editions = staticmethod(ls.LibraryIndex._prefer_pdf_editions)
            _sort_khilaf_by_authority = classmethod(ls.LibraryIndex._sort_khilaf_by_authority.__func__)
            def _authority_ids_for_madhhab(self, m):
                return [2437, 5772, 5792, 2561]
            def search_headings(self, *a, **kw):
                return {"results": []}
            def search(self, query, mode="phrase", categories=None, book_ids=None, **kw):
                if categories == ["الفقه الحنبلي"]:
                    return {"results": [
                        {"book_id": 5792, "title": "كشاف القناع", "author": "البهوتي", "author_death_hijri": 1051, "part": "3", "page_num": 150, "score": 12.0},
                        {"book_id": 2437, "title": "المغني لابن قدامة", "author": "ابن قدامة", "author_death_hijri": 620, "part": "4", "page_num": 44, "score": 11.0},
                        {"book_id": 5772, "title": "الإنصاف للمرداوي", "author": "المرداوي", "author_death_hijri": 885, "part": "4", "page_num": 337, "score": 10.5},
                    ]}
                if book_ids and 5614 in book_ids:
                    return {"results": [
                        {"book_id": 5614, "title": "تفسير القرطبي", "author": "القرطبي", "author_death_hijri": 671, "part": "3", "page_num": 356, "score": 15.0},
                        {"book_id": 6074, "title": "أحكام القرآن للجصاص", "author": "الجصاص", "author_death_hijri": 370, "part": "2", "page_num": 190, "score": 14.0},
                    ]}
                if book_ids and 2177 in book_ids:
                    return {"results": [
                        {"book_id": 2177, "title": "تخريج الفروع على الأصول للزنجاني", "author": "الزنجاني", "author_death_hijri": 656, "part": "1", "page_num": 142, "score": 13.0},
                        {"book_id": 4281, "title": "الموافقات للشاطبي", "author": "الشاطبي", "author_death_hijri": 790, "part": "2", "page_num": 88, "score": 12.0},
                        {"book_id": 5466, "title": "قواعد ابن رجب", "author": "ابن رجب", "author_death_hijri": 795, "part": "1", "page_num": 201, "score": 11.5},
                    ]}
                return {"results": []}

        fake_idx = _FakeCompIdx()
        fake_idx.dossier_topic = ls.LibraryIndex.dossier_topic.__get__(fake_idx, _FakeCompIdx)
        res = fake_idx.dossier_topic("بيع العينة", per_cell=2)
        ka = res["key_authorities"]["حنبلي"]
        self.assertEqual([h.get("tier") for h in ka[:3]], ["المتقدمون", "المتوسطون", "المتأخرون"],
                         f"يجب ترتيب key_authorities بتغطية المتقدمين ثم المتوسطين ثم المتأخرين: {ka}")
        self.assertEqual(len(res.get("ayat_al_ahkam") or []), 2)
        qm = res.get("qawaid_usul_maqasid") or []
        self.assertEqual(len(qm), 3)
        axes = {h.get("sub_axis") for h in qm}
        self.assertIn("تخريج الفروع على الأصول", axes)
        self.assertIn("المقاصد والتعليل والفتوى", axes)
        self.assertIn("القواعد الفقهية والفروق والأشباه", axes)

        # 3) fiqh_dossier يرفق نصوص ayat_al_ahkam وqawaid_usul_maqasid والطبقتين الأوليين في key_authorities
        orig_get_idx = ls.get_index
        orig_get_page = slm.get_page
        try:
            slm._DOSSIER_CACHE.clear()
            ls.get_index = lambda: fake_idx
            slm.get_page = lambda bid, page_num, part=None: {
                "book": {"book_id": bid, "title": f"كتاب {bid}"},
                "page": {
                    "part": part or "1",
                    "page_num": page_num,
                    "body": f"نص تجريبي موثق للكتاب {bid} صفحة {page_num} حول بيع العينة وأحكامه.",
                },
            }
            dout = slm.fiqh_dossier("بيع العينة", per_cell=2, brief=False)
            self.assertTrue(dout["ayat_al_ahkam"][0].get("text"), "لم يُرفق نص تفسير آيات الأحكام")
            self.assertTrue(dout["qawaid_usul_maqasid"][0].get("text"), "لم يُرفق نص القواعد وتخريج الفروع والمقاصد")
            self.assertTrue(dout["key_authorities"]["حنبلي"][0].get("text"))
            self.assertTrue(dout["key_authorities"]["حنبلي"][1].get("text"),
                            "يجب إرفاق نص المرجع الثاني (طبقة أخرى) في key_authorities")
        finally:
            ls.get_index = orig_get_idx
            slm.get_page = orig_get_page
            slm._DOSSIER_CACHE.clear()

    def test_six_advanced_discipline_dossiers_1_10_975(self):
        """عقد الدوسيهات المتقدمة للفنون الستة الكبرى بالكتب الأصلية (1.10.975):
        1) العقيدة (5 محاور: التوحيد والسلف، الأسماء والصفات، الردود على الطوائف، الملل والنحل، شروح أحاديث العقائد).
        2) علوم الحديث (5 محاور: الشروح، التخريج والعلل، أحاديث الأحكام، الأطراف، المصطلح والجرح والتعديل).
        3) أصول الفقه والقواعد والفروق والمقاصد (أركان الأصول الأربعة وشروحها + تخريج الفروع والقواعد والفروق).
        4) التفسير (4 محاور: المأثور، اللغوي والبلاغي والإعرابي، التحليلي وعلوم القرآن، آيات الأحكام).
        5) اللغة والأدب (5 محاور: الأصول الأربعة، البلاغة والبيان والبديع، النحو والصرف، المعاجم، الدواوين والمعلقات والشواهد).
        6) التاريخ والتراجم والطبقات (4 محاور: المقدمات وأصول التاريخ، الحوليات والسيرة، التراجم والطبقات، نقد المرويات والإخباريين)."""
        import csv
        from pathlib import Path
        import library_search as ls
        import shamela_local_mcp as slm
        import server as srv

        # التحقق من أن جميع أرقام الكتب المسجّلة في الدوسيهات الستة موجودة فعلًا في كتالوج الشاملة books.csv
        books_csv = Path(ls.__file__).resolve().parent / "static" / "data" / "books.csv"
        with open(books_csv, encoding="utf-8-sig") as f:
            valid_ids = {int(r["book_id"]) for r in csv.DictReader(f) if str(r.get("book_id") or "").isdigit()}

        all_maps = {
            "aqeedah": ls.LibraryIndex._AQEEDAH_SCHOOLS,
            "hadith_sciences": ls.LibraryIndex._HADITH_SCIENCES_SCHOOLS,
            "usul": ls.LibraryIndex._USUL_SCHOOLS,
            "qawaid": ls.LibraryIndex._QAWAID_SCHOOLS,
            "tafsir": ls.LibraryIndex._TAFSIR_SCHOOLS,
            "lugha": ls.LibraryIndex._LUGHA_SCHOOLS,
            "tarikh": ls.LibraryIndex._TARIKH_SCHOOLS,
        }
        for name, smap in all_maps.items():
            for axis, bids in smap.items():
                self.assertTrue(bids, f"{name}/{axis} فارغ")
                missing = [b for b in bids if b not in valid_ids]
                self.assertEqual(missing, [], f"أرقام كتب غير موجودة في books.csv داخل {name}/{axis}: {missing}")

        # التحقق من المحاور الرئيسية المطلوبة في كل فن
        self.assertEqual(set(ls.LibraryIndex._AQEEDAH_SCHOOLS.keys()), {
            "السلف_وأصول_السنة", "الأسماء_والصفات", "الردود_على_الطوائف",
            "الملل_والنحل_والفرق", "شروح_أحاديث_العقائد_وتخريجاتها",
        })
        self.assertEqual(set(ls.LibraryIndex._HADITH_SCIENCES_SCHOOLS.keys()), {
            "شروح_الحديث", "التخريج_والعلل_والزوائد", "أحاديث_الأحكام",
            "الأطراف_والجوامع", "المصطلح_والجرح_والتعديل",
        })
        self.assertEqual(set(ls.LibraryIndex._TAFSIR_SCHOOLS.keys()), {
            "المأثور_والرواية", "اللغوي_والبلاغي_والإعرابي",
            "التحليلي_والاستنباطي_وعلوم_القرآن", "آيات_الأحكام_والترجيح",
        })
        self.assertEqual(set(ls.LibraryIndex._LUGHA_SCHOOLS.keys()), {
            "الأصول_الأربعة_للأدب_واللغة", "البلاغة_والبيان_والبديع_والنقد",
            "النحو_والصرف_والتركيب", "المعاجم_الكبرى_وفقه_اللغة",
            "الدواوين_والمعلقات_والشروح_والشواهد",
        })
        self.assertEqual(set(ls.LibraryIndex._TARIKH_SCHOOLS.keys()), {
            "المقدمات_وأصول_التاريخ", "الحوليات_والتواريخ_والسيرة",
            "التراجم_والطبقات", "نقد_التاريخ_ومروياته_والإخباريين",
        })

        # التحقق من أركان الأصول الأربعة والأصول اللغوية الأربعة وابن خلدون وأبي حيان وابن عاشور
        for bid in (2872, 2185, 2617, 1866):
            self.assertIn(bid, ls.LibraryIndex._USUL_SCHOOLS["المتكلمون_والشافعية"])
        for bid in (6248, 3008, 3868, 3270):
            self.assertIn(bid, ls.LibraryIndex._LUGHA_SCHOOLS["الأصول_الأربعة_للأدب_واللغة"])
        for bid in (6083, 3514, 6111, 3225):
            self.assertIn(bid, ls.LibraryIndex._TAFSIR_SCHOOLS["اللغوي_والبلاغي_والإعرابي"])
        for bid in (4569, 32):
            self.assertIn(bid, ls.LibraryIndex._TARIKH_SCHOOLS["المقدمات_وأصول_التاريخ"])

        # التحقق من تسجيل الأدوات وتوجيه fiqh_dossier(discipline=...) لكل التخصصات الثمانية
        for fn_name in ("dossier_hadith_sciences", "dossier_lugha", "dossier_tarikh"):
            self.assertTrue(hasattr(ls.LibraryIndex, fn_name))
        spec_names = {t["function"]["name"] for t in slm.SHAMELA_MCP_TOOLS_SPEC}
        for tname in ("aqeedah_dossier", "qawaid_dossier", "tafsir_dossier",
                      "hadith_sciences_dossier", "lugha_dossier", "tarikh_dossier"):
            self.assertIn(tname, spec_names)
            self.assertTrue(hasattr(slm, tname))
            self.assertIn(tname, srv._MCP_INDEX_DEPENDENT_TOOLS)
        fiqh_disc_enum = next(
            t["function"]["parameters"]["properties"]["discipline"]["enum"]
            for t in slm.SHAMELA_MCP_TOOLS_SPEC if t["function"]["name"] == "fiqh_dossier"
        )
        for d in ("fiqh", "usul", "aqeedah", "qawaid", "tafsir", "hadith_sciences", "lugha", "tarikh"):
            self.assertIn(d, fiqh_disc_enum)

    def test_nawazil_contemporary_dossier_1_10_976(self):
        """عقد دوسيه الأبحاث المعاصرة والنوازل والقرارات المجمعية مع طبقات مقارنة وتخريجات من دوسيه الفقه (1.10.976):
        1) المحاور المعاصرة الأربعة: قرارات المجامع والهيئات الشرعية، الأبحاث الاقتصادية والمالية، الأبحاث الطبية والحيوية، المؤلفات المتخصصة والأبحاث العلمية.
        2) التحقق من وجود جميع أرقام الكتب في books.csv.
        3) جسر المقارنة والتخريج من دوسيه الفقه: fiqh_comparative_layers (طبقات المذاهب) + fiqh_takhrij (khilaf_and_shuruh + qawaid_usul_maqasid).
        4) تسجيل nawazil_dossier ودمجه في fiqh_dossier(discipline='nawazil') وserver.py."""
        import csv
        from pathlib import Path
        import library_search as ls
        import shamela_local_mcp as slm
        import server as srv

        books_csv = Path(ls.__file__).resolve().parent / "static" / "data" / "books.csv"
        with open(books_csv, encoding="utf-8-sig") as f:
            valid_ids = {int(r["book_id"]) for r in csv.DictReader(f) if str(r.get("book_id") or "").isdigit()}

        self.assertEqual(set(ls.LibraryIndex._NAWAZIL_SCHOOLS.keys()), {
            "قرارات_المجامع_والهيئات_الشرعية",
            "الأبحاث_الاقتصادية_والمعاملات_المالية",
            "الأبحاث_الطبية_والحيوية",
            "المؤلفات_المتخصصة_والأبحاث_العلمية",
        })
        for axis, bids in ls.LibraryIndex._NAWAZIL_SCHOOLS.items():
            self.assertTrue(bids, f"nawazil/{axis} فارغ")
            missing = [b for b in bids if b not in valid_ids]
            self.assertEqual(missing, [], f"أرقام كتب غير موجودة في books.csv داخل nawazil/{axis}: {missing}")
        missing_extra = [b for b in ls.LibraryIndex._NAWAZIL_TAKHRIJ_EXTRA_IDS if b not in valid_ids]
        self.assertEqual(missing_extra, [])

        # التحقق من أبرز المراجع المجمعية والاقتصادية والطبية والمتخصصة
        for bid in (2973, 5848, 2986, 5857, 2961):
            self.assertIn(bid, ls.LibraryIndex._NAWAZIL_SCHOOLS["قرارات_المجامع_والهيئات_الشرعية"])
        for bid in (5130, 1022, 1360, 4521, 5427, 1744):
            self.assertIn(bid, ls.LibraryIndex._NAWAZIL_SCHOOLS["الأبحاث_الاقتصادية_والمعاملات_المالية"])
        for bid in (660, 3951, 5441, 5849):
            self.assertIn(bid, ls.LibraryIndex._NAWAZIL_SCHOOLS["الأبحاث_الطبية_والحيوية"])
        for bid in (364, 4278, 3931, 1576, 4564, 5710):
            self.assertIn(bid, ls.LibraryIndex._NAWAZIL_SCHOOLS["المؤلفات_المتخصصة_والأبحاث_العلمية"])

        # التسجيل في MCP وserver.py
        self.assertTrue(hasattr(ls.LibraryIndex, "dossier_nawazil"))
        self.assertTrue(hasattr(slm, "nawazil_dossier"))
        spec_names = {t["function"]["name"] for t in slm.SHAMELA_MCP_TOOLS_SPEC}
        self.assertIn("nawazil_dossier", spec_names)
        self.assertIn("nawazil_dossier", slm.INTERNAL_SEARCH_TOOL_NAMES)
        self.assertIn("nawazil_dossier", srv._MCP_INDEX_DEPENDENT_TOOLS)
        self.assertIn("nawazil_dossier", srv._PLAN_TOOL_AR_LABELS)
        self.assertIn("nawazil_dossier", srv.ALMOGHNI_MCP_GUIDE)
        fiqh_disc_enum = next(
            t["function"]["parameters"]["properties"]["discipline"]["enum"]
            for t in slm.SHAMELA_MCP_TOOLS_SPEC if t["function"]["name"] == "fiqh_dossier"
        )
        self.assertIn("nawazil", fiqh_disc_enum)

        # اختبار وظيفي محكوم ببيانات محاكاة للتأكد من بناء الطبقات المقارنة والتخريج وإرفاق النصوص وcitation_markdown
        fake_hits = {
            2973: {"book_id": 2973, "title": "مجلة مجمع الفقه الإسلامي", "author": "مجموعة من المؤلفين", "part": "1", "page_num": 120, "score": 9.5},
            5130: {"book_id": 5130, "title": "المعاملات المالية أصالة ومعاصرة", "author": "دبيان الدبيان", "part": "3", "page_num": 44, "score": 9.2},
            3951: {"book_id": 3951, "title": "أحكام الجراحة الطبية والآثار المترتبة عليها", "author": "الشنقيطي", "part": "1", "page_num": 88, "score": 8.8},
            364:  {"book_id": 364,  "title": "الفقه الإسلامي وأدلته للزحيلي", "author": "وهبة الزحيلي", "part": "5", "page_num": 210, "score": 8.7},
            1852: {"book_id": 1852, "title": "المبسوط للسرخسي", "author": "السرخسي", "author_death_hijri": 483, "part": "13", "page_num": 30, "score": 8.0},
            5844: {"book_id": 5844, "title": "فتح القدير للكمال بن الهمام", "author": "ابن الهمام", "author_death_hijri": 861, "part": "6", "page_num": 11, "score": 7.9},
            2437: {"book_id": 2437, "title": "المغني لابن قدامة", "author": "ابن قدامة", "author_death_hijri": 620, "part": "4", "page_num": 55, "score": 8.4},
            5103: {"book_id": 5103, "title": "التخريج عند الفقهاء والأصوليين", "author": "يعقوب الباحسين", "part": "1", "page_num": 90, "score": 7.7},
            4281: {"book_id": 4281, "title": "الموافقات", "author": "الشاطبي", "author_death_hijri": 790, "part": "2", "page_num": 18, "score": 7.6},
        }

        class _StubIdx(ls.LibraryIndex):
            def __init__(self):
                pass
            def search(self, query, mode="phrase", book_ids=None, **kwargs):
                bset = set(book_ids or [])
                rows = [dict(h) for bid, h in fake_hits.items() if (not bset or bid in bset)]
                return {"results": rows}
            def search_headings(self, query, **kwargs):
                return {"results": [{"book_id": 2973, "title": "مجلة مجمع الفقه الإسلامي", "part": "1", "page_num": 120, "heading": "قرار التأمين"}]}

        orig_get_index = ls.get_index
        orig_get_page = slm.get_page
        try:
            slm._DOSSIER_CACHE.clear()
            ls.get_index = lambda: _StubIdx()
            slm.get_page = lambda book, page_num, part=None: {
                "book": {"book_id": int(book), "title": f"كتاب {book}"},
                "page": {
                    "part": str(part or "1"),
                    "page_num": int(page_num),
                    "body": f"نص فقهي موثق في مسألة التأمين التجاري والتخريج الفقهي من كتاب {book} صفحة {page_num}.",
                },
            }
            out = slm.fiqh_dossier(topic="التأمين التجاري", discipline="nawazil", brief=True)
            self.assertEqual(out.get("status"), "ok")
            self.assertEqual(out.get("discipline"), "nawazil")
            self.assertGreaterEqual(out.get("texts_attached", 0), 5)
            self.assertIn("قرارات_المجامع_والهيئات_الشرعية", out.get("schools") or {})
            self.assertIn("الأبحاث_الاقتصادية_والمعاملات_المالية", out.get("schools") or {})
            self.assertIn("حنفي", out.get("fiqh_comparative_layers") or {})
            hanafi_tiers = {h.get("tier") for h in out["fiqh_comparative_layers"]["حنفي"]}
            self.assertIn("المتقدمون", hanafi_tiers)
            self.assertIn("المتوسطون", hanafi_tiers)
            takhrij = out.get("fiqh_takhrij") or {}
            self.assertTrue(takhrij.get("khilaf_and_shuruh"))
            self.assertTrue(takhrij.get("qawaid_usul_maqasid"))
            sub_axes = {h.get("sub_axis") for h in takhrij["qawaid_usul_maqasid"]}
            self.assertTrue(any("التخريج" in (ax or "") or "المقاصد" in (ax or "") for ax in sub_axes))
            majami_hit = out["schools"]["قرارات_المجامع_والهيئات_الشرعية"]["hits"][0]
            self.assertIn("#almoghni-book/2973/", majami_hit.get("citation_markdown", ""))
        finally:
            ls.get_index = orig_get_index
            slm.get_page = orig_get_page
            slm._DOSSIER_CACHE.clear()

    def test_checklist_web_year_depth_options_1_10_977(self):
        """عقد الخيارات الثلاثة الجديدة في قائمة تحديد الوكلاء وضبطها خادميًا (1.10.977):
        1) «بحث في الشبكة» (Tavily) — يكتب فقط «بحث في الشبكة» ويُلحق أداة search_web في حلقة MCP.
        2) «المصادر الى عام» — حقل عام وفاة آخر عالم يُفرض حتميًا في death_max على جميع أدوات البحث والدوسيهات.
        3) «مستوى البحث» (مختصر / متوسط / موسع) — يضبط توجيه النموذج وإعادة صياغة السؤال والتوكنات وbrief=True."""
        import types
        from pathlib import Path
        import server as srv

        root = Path(srv.__file__).resolve().parent
        html = (root / "templates" / "index.html").read_text(encoding="utf-8")
        js = (root / "static" / "js" / "chat.js").read_text(encoding="utf-8")

        # 1) التحقق من النصوص والعناصر في الواجهة
        self.assertIn("<span>بحث في الشبكة</span>", html)
        self.assertIn("<span>المصادر الى عام</span>", html)
        self.assertIn('id="chatDeathMaxYearInput"', html)
        self.assertIn('id="chatResearchDepthGroup"', html)
        for lbl in ("مختصر", "متوسط", "موسع"):
            self.assertIn(f">{lbl}<", html)
        for sym in ("chatChecklistDeathMax", "setChatChecklistDeathMaxYear", "chatResearchDepth", "setChatResearchDepth", "research_depth:"):
            self.assertIn(sym, js)

        # 2) تطبيع مستويات البحث والتوجيهات الذكائية
        self.assertEqual(srv._normalize_research_depth("مختصر"), "brief")
        self.assertEqual(srv._normalize_research_depth("متوسط"), "medium")
        self.assertEqual(srv._normalize_research_depth("موسع"), "detailed")
        self.assertIsNone(srv._normalize_research_depth(None))

        base = dict(research_anchors=False, print_format=False, plan_indexes=False, tools_manager=False)
        self.assertEqual(srv._mcp_guidance_system(types.SimpleNamespace(**base)), "")
        g_all = srv._mcp_guidance_system(types.SimpleNamespace(
            **base, death_max=500, web_search=True, research_depth="brief"
        ))
        self.assertIn("500هـ", g_all)
        self.assertIn("search_web", g_all)
        self.assertIn("مختصر", g_all)
        self.assertIn("التوكنات", g_all)

        # 3) التحقق التنفيذي داخل _mcp_model_loop: فرض death_max + brief=True + تنفيذ search_web (Tavily)
        dispatched = []
        tavily_calls = []
        seen_payloads = []
        call_round = {"n": 0}

        def fake_read(payload):
            call_round["n"] += 1
            seen_payloads.append(dict(payload))
            if call_round["n"] == 1:
                return {"choices": [{"message": {"content": "", "tool_calls": [
                    {"id": "c1", "function": {"name": "m0_fiqh_dossier", "arguments": '{"topic": "البيع", "death_max": 900}'}},
                    {"id": "c2", "function": {"name": "search_web", "arguments": '{"query": "حكم المسألة المعاصرة"}'}},
                ]}}]}
            return {"choices": [{"message": {"content": "إجابة مختصرة موثقة."}}]}

        orig_dispatch = srv._mcp_dispatch
        orig_tavily = srv._tavily_search_sync
        try:
            def fake_dispatch(name, args, request):
                dispatched.append((name, dict(args)))
                return {"status": "ok", "hits": 1}

            def fake_tavily(query, key, max_results=5, include_domains=None, timeout=35, search_depth="advanced"):
                tavily_calls.append({"query": query, "key": key, "max_results": max_results, "search_depth": search_depth})
                return {"answer": "خلاصة ويب", "results": [{"title": "مصدر", "url": "https://example.com", "content": "نص"}]}

            srv._mcp_dispatch = fake_dispatch
            srv._tavily_search_sync = fake_tavily
            out = srv._mcp_model_loop(
                key="k", model="anthropic/claude-sonnet-4.5", request=None,
                messages=[{"role": "user", "content": "ما حكم البيع؟"}],
                tools=[{"type": "function", "function": {"name": "m0_fiqh_dossier"}}, srv._tavily_mcp_tool_spec()],
                mapping={
                    "m0_fiqh_dossier": {"name": "fiqh_dossier", "url": ""},
                    "search_web": {"name": "search_web", "kind": "tavily", "url": ""},
                },
                thinking_level="none",
                guidance=g_all,
                enforced_death_max=500,
                research_depth="brief",
                tavily_key="tvly-test-key",
                read_fn=fake_read,
            )
            self.assertEqual(out["text"], "إجابة مختصرة موثقة.")
            self.assertEqual(len(dispatched), 1)
            dname, dargs = dispatched[0]
            self.assertEqual(dname, "fiqh_dossier")
            self.assertEqual(dargs.get("death_max"), 500, "لم يُقيد death_max حتميًا بالسقف 500 عند تمرير 900")
            self.assertIs(dargs.get("brief"), True, "لم يُفرض brief=True تلقائيًا في مستوى البحث المختصر")
            self.assertEqual(len(tavily_calls), 1)
            self.assertEqual(tavily_calls[0]["key"], "tvly-test-key")
            self.assertEqual(tavily_calls[0]["search_depth"], "basic")
            self.assertGreater(seen_payloads[0]["max_tokens"], 0)
        finally:
            srv._mcp_dispatch = orig_dispatch
            srv._tavily_search_sync = orig_tavily

    def test_strict_death_max_enforcement_all_tools_1_10_978(self):
        """الإصدار 1.10.978: فرض حتمي صارم لسقف الوفاة (المصادر إلى عام) عبر كل الأدوات:
        - hadith_dossier / ayah_dossier / word_dossier / creed_issue / madhhab_authorities
        - منع فتح أو قراءة أو فهرسة أو التحقق من كتب بعد السقف في read_pages_batch / get_page / get_book_toc
        - إصلاح _death_passes في shamela_search لحالة death==0 أو معاصر
        - الطبقة البعدية _prune_mcp_result_by_death_max"""
        import sys, os
        sys.path.insert(0, os.path.join(ROOT, "web_ui"))
        import server as srv
        import shamela_search as ss
        import library_search as ls
        import shamela_local_mcp as slm

        # 1) فحص _death_passes في shamela_search (بما في ذلك death==0 ومعاصر و99999)
        self.assertTrue(ss._death_passes(256, death_max=300))
        self.assertTrue(ss._death_passes(300, death_max=300))
        self.assertFalse(ss._death_passes(301, death_max=300))
        self.assertFalse(ss._death_passes(804, death_max=300))
        self.assertFalse(ss._death_passes(804, death_max=300, include_alive=True))
        self.assertFalse(ss._death_passes(0, death_max=300))
        self.assertFalse(ss._death_passes("0", death_max=300))
        self.assertFalse(ss._death_passes(None, death_max=300))
        self.assertFalse(ss._death_passes(99999, death_max=300))
        self.assertTrue(ss._death_passes(0, death_max=300, include_alive=True))
        self.assertTrue(ss._death_passes(0, death_max=None))

        # 2) شمول _MCP_DEATH_MAX_TOOLS لكل الدوسيهات والأدوات البحثية
        for tool_name in (
            "hadith_dossier", "ayah_dossier", "word_dossier", "fiqh_dossier",
            "hadith_loci", "ayah_loci", "attestations", "lugha_search",
            "creed_issue", "madhhab_authorities", "authority_books",
        ):
            self.assertIn(tool_name, srv._MCP_DEATH_MAX_TOOLS)

        # 3) فحص madhhab_authorities مع death_max=300 (يستبعد كل ما بعد 300هـ)
        ma300 = ls.madhhab_authorities("الحنبلي", death_max=300)
        self.assertEqual(ma300.get("status"), "ok")
        self.assertEqual(ma300.get("death_max"), 300)
        for lyr in (ma300.get("layers") or []):
            for bk in (lyr.get("books") or []):
                d = bk.get("death") or bk.get("author_death_hijri")
                self.assertIsNotNone(d)
                self.assertLessEqual(int(d), 300)

        # 4) فحص حارس القراءة والفتح _enforce_mcp_call_death_max (محاكاة البخاري 256هـ vs ابن الملقن 804هـ)
        orig_lookup = srv._mcp_book_death_hijri
        try:
            def fake_death_lookup(bref):
                s = str(bref or "").strip().lstrip("#")
                return {"1228": 256, "1481": 261, "4946": 804, "9999": 0}.get(s)

            srv._mcp_book_death_hijri = fake_death_lookup

            # أ) read_pages_batch لكتاب واحد بعد السقف (#4946 ت 804هـ) -> حجب كامل فوري
            a1, blocked_resp, blocked_items = srv._enforce_mcp_call_death_max(
                "read_pages_batch", {"items": [{"book": "4946", "page_num": 105, "part": "9"}]}, 300
            )
            self.assertIsNotNone(blocked_resp)
            self.assertEqual(blocked_resp.get("status"), "blocked_by_death_max")
            self.assertEqual(len(blocked_items), 1)
            self.assertEqual(a1["items"], [])

            # ب) read_pages_batch مختلط (البخاري 256هـ + ابن الملقن 804هـ + معاصر 0) -> يبقي البخاري فقط
            a2, blocked_resp2, blocked_items2 = srv._enforce_mcp_call_death_max(
                "read_pages_batch",
                {"items": [
                    {"book": "1228", "page_num": 10},
                    {"book": "4946", "page_num": 105},
                    {"book": "9999", "page_num": 1},
                ]},
                300,
            )
            self.assertIsNone(blocked_resp2)
            self.assertEqual([x["book"] for x in a2["items"]], ["1228"])
            self.assertEqual(len(blocked_items2), 2)

            # ج) get_page / get_book_toc لكتاب بعد السقف -> حجب فوري
            _, blk_toc, _ = srv._enforce_mcp_call_death_max("get_book_toc", {"book": "4946"}, 300)
            self.assertIsNotNone(blk_toc)
            self.assertEqual(blk_toc.get("status"), "blocked_by_death_max")

            # د) hadith_dossier -> يحقن death_max=300
            a_hd, blk_hd, _ = srv._enforce_mcp_call_death_max(
                "hadith_dossier", {"text": "إن الله خلق آدم على صورته"}, 300
            )
            self.assertIsNone(blk_hd)
            self.assertEqual(a_hd.get("death_max"), 300)

            # هـ) الطبقة البعدية _prune_mcp_result_by_death_max تحذف أي مصدر متأخر متسرب
            raw_res = {
                "status": "ok",
                "loci_groups": {
                    "أصول": [
                        {"book_id": 1228, "title": "صحيح البخاري", "author_death_hijri": 256},
                        {"book_id": 1481, "title": "صحيح مسلم", "author_death_hijri": 261},
                    ],
                    "شروح": [
                        {"book_id": 4946, "title": "التوضيح لشرح الجامع الصحيح", "author_death_hijri": 804},
                    ],
                },
                "gradings_auto": [
                    {"book_id": 4946, "title": "التوضيح", "author_death_hijri": 804, "verdict": "صحيح"},
                ],
            }
            pruned, dropped_n = srv._prune_mcp_result_by_death_max(raw_res, 300)
            self.assertEqual(dropped_n, 2)
            self.assertEqual(len(pruned["loci_groups"]["أصول"]), 2)
            self.assertEqual(len(pruned["loci_groups"]["شروح"]), 0)
            self.assertEqual(len(pruned["gradings_auto"]), 0)
        finally:
            srv._mcp_book_death_hijri = orig_lookup

        # 5) التأكد من وجود death_max في تواقيع الدوسيهات الأساسية
        import inspect
        for fn in (slm.hadith_dossier, slm._hadith_dossier_single, slm.ayah_dossier, slm.word_dossier):
            self.assertIn("death_max", inspect.signature(fn).parameters)
        for meth in ("hadith_loci", "ayah_loci", "attestations", "qawaid_search",
                     "creed_search", "creed_issue", "lugha_search", "tarikh_search", "fiqh_topic_locations"):
            self.assertIn("death_max", inspect.signature(getattr(ls.LibraryIndex, meth)).parameters)

    def test_harsh_referee_lab_upgrade_hydration_checklist_and_official_amendment_1_15_67(self):
        """الإصدار 1.15.67: ترقية «مختبر نقد مسودّتك» الشاملة:
        1) استخلاص إحالات المسودة من HTML (cit-src) لفتحها عبر read_pages_batch + heading_chain.
        2) استخلاص البنود الانتقائية ```hrl_items ... ``` وحذفها من التقرير المعروض، مع احتياطي ماركداون.
        3) واجهة اختيار نموذج محكّم مغاير + تفعيل MCP الحي + Checkboxes + إرسال رسمي للاستدراك
           عبر triggerChatCompletion بوسم isAmendment + riskControl.audit_items + amendmentParentIdx."""
        from pathlib import Path
        import server as srv

        # 1) استخلاص إحالات المسودة من وسوم cit-src
        sample_html = (
            '<p>جاء في <span class="cit-src" data-book="طبقات فحول الشعراء" data-book-id="2371" '
            'data-part="1" data-page="137">طبقات فحول الشعراء (1-137)</span> أن طرفة في الطبقة الثانية.</p>'
        )
        cits = srv._extract_hrl_draft_citations(sample_html, "طبقات فحول الشعراء (1-137)")
        self.assertEqual(len(cits), 1)
        self.assertEqual(cits[0]["book"], 2371)
        self.assertEqual(cits[0]["part"], "1")
        self.assertEqual(cits[0]["page_num"], 137)

        # 2) فصل كتلة hrl_items وتنظيف التقرير + الاحتياطي الحتمي
        raw_md = (
            "## 📚 ثانيًا: محاكمة مسودّتك أمام نصوص الشاملة\n"
            "- أخطأت المسودة بجعل طرفة في الطبقة الثانية وهو في الرابعة.\n\n"
            "```hrl_items\n"
            '[{"category": "source_error", "severity": "عالي", "title": "خطأ طبقة طرفة", '
            '"directive": "صحّح طبقة طرفة في طبقات فحول الشعراء (1-137) من الثانية إلى الرابعة."}]\n'
            "```"
        )
        clean_md, items = srv._parse_hrl_actionable_items(raw_md)
        self.assertNotIn("hrl_items", clean_md)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["category"], "source_error")
        self.assertIn("الرابعة", items[0]["directive"])

        # احتياطي عند غياب كتلة JSON
        _, fallback_items = srv._parse_hrl_actionable_items(
            "## 📚 ثانيًا: محاكمة مسودّتك أمام نصوص الشاملة\n"
            "- أخطأت المسودة بجعل طرفة في الطبقة الثانية بدل الرابعة في طبقات فحول الشعراء (1-137).\n"
        )
        self.assertEqual(len(fallback_items), 1)
        self.assertEqual(fallback_items[0]["category"], "source_error")

        # 3) فحص الدمج داخل لوحة تدقيق البحث بعد «التعقب العلمي المحكّم» وإلغاء النافذة المكررة
        root = Path(srv.__file__).resolve().parent
        hrl_js = (root / "static" / "js" / "harsh_referee_lab.js").read_text(encoding="utf-8")
        idx_html = (root / "templates" / "index.html").read_text(encoding="utf-8")
        for sym in (
            "hrlModelSelect",
            "hrlLiveMcpToggle",
            "hrlChecklistWrap",
            "hrlSendOfficialAmendment",
            "isAmendment: true",
            "audit_items: selected",
            "amendmentParentIdx",
            "draft_html:",
            "_raInitHarshRefereeTab",
        ):
            self.assertIn(sym, hrl_js, f"ينقص رمز الترقية {sym} في harsh_referee_lab.js")
        self.assertNotIn("harshRefereeLabModal", hrl_js, "يجب إلغاء النافذة العائمة المكررة بعد الدمج في researchAuditModal")
        i_crit = idx_html.find('data-ra-tab="critique"')
        i_hrl = idx_html.find('data-ra-tab="harsh_referee"')
        i_cc = idx_html.find('data-ra-tab="critical_compare"')
        self.assertGreater(i_hrl, i_crit, "يجب أن يأتي تبويب التحكيم القاسي مباشرةً بعد التعقب العلمي المحكّم")
        self.assertLess(i_hrl, i_cc, "يجب أن يسبق تبويب التحكيم القاسي تبويب المقارنة النقدية")
        self.assertIn('data-ra-panel="harsh_referee"', idx_html)
        self.assertIn("hrlSendFullReportAmendment", hrl_js)
        self.assertIn("hrlSendFullReportAmendment()", idx_html)
        self.assertIn("160000", hrl_js)

        # 4) التحقق من التكميل التلقائي لأسئلة المناقشة + ختم «وانظر أيضًا: (ج-ص)» + منع خصم الجداول عند allow_tables=True (v1.15.71)
        _, items_q = srv._parse_hrl_actionable_items(
            "### أقسى 5 أسئلة يجب أن يجهّز الباحث أجوبتها:\n"
            "1. السؤال الأول: كيف نسبت لابن قتيبة نصًا ملفقًا في الشعر والشعراء (1-185)؟\n\n"
            "```hrl_items\n"
            '[{"category": "source_error", "severity": "عالي", "title": "خلل نصي", "directive": "صحّح النص في الشعر والشعراء (1-185)."}]\n'
            "```"
        )
        self.assertTrue(any(it.get("category") == "discussion_question" for it in items_q))

        aud_ok = srv._build_research_audit(
            '<p>نص.<sup id="r1"><small>(١)</small></sup></p><table class="academic-table"><tr><td>أ</td></tr></table>'
            '<hr><ol><li id="fn1"><sup><small>(١)</small></sup> '
            '<span class="cit-src" data-book="لسان العرب" data-book-id="1462" data-part="1" data-page="10">لسان العرب (1-10)</span>.</li></ol>',
            round_log=[
                {"round": 1, "tools": ["bayt_panorama", "interdisciplinary_radar", "arabic_root_atlas"], "tool_errors": 0, "round_sec": 12.0},
                {"round": 2, "tools": ["read_pages_batch"], "tool_errors": 0, "round_sec": 8.0},
            ],
        )
        self.assertFalse(any("وجود جدول" in (w.get("title") or "") for w in (aud_ok.get("warnings") or [])))
        self.assertFalse(any("لم يبدأ البحث بدوسيه" in (w.get("title") or "") for w in (aud_ok.get("warnings") or [])))

        # 5) حماية عناوين الماركداون داخل تقرير «التحقق والتحكيم» + إيقاف المحكّم القاسي قبل العرض (v1.15.72)
        md_preserved = srv._stamp_hrl_markdown_preserving_headings(
            "### ١. مغالطة دمج الصحاح (2-468)\n"
            "### ٢. وهم تعدد الشواهد في شرح المعلقات التسع (ص 65)\n"
            "- النص في الصحاح تاج اللغة وصحاح العربية (2-468) يختلف.",
            [],
        )
        self.assertIn("### ١. مغالطة دمج الصحاح (2-468)", md_preserved)
        self.assertIn("### ٢. وهم تعدد الشواهد في شرح المعلقات التسع (ص 65)", md_preserved)
        eng_src = (root / "unified_mcp_engine.py").read_text(encoding="utf-8")
        self.assertIn("want_harsh_referee = False", eng_src)

        # 6) التحقق من تبويب «دراسة ونقد» الجديد بمساراته الثلاثة وشارتاته وجدول حفظه (v1.15.73)
        self.assertIn("<span>دراسة ونقد</span>", idx_html)
        self.assertIn("scExtractShamela", idx_html)
        self.assertIn("scRunStep2Critique", idx_html)
        self.assertIn("scRunStep3Referee", idx_html)
        self.assertIn("scExportPdf", idx_html)
        self.assertIn("scSavedTableBody", idx_html)
        sc_js = (root / "static" / "js" / "study_critique.js").read_text(encoding="utf-8")
        for sym in ("scExtractShamela", "scWebSearchOrFetch", "scUploadSelectedFile", "_pollConvertAndEmbed", "scRunStep2Critique", "scRunStep3Referee", "scExportPdf", "scSaveCurrentStudy"):
            self.assertIn(sym, sc_js, f"ينقص رمز {sym} في study_critique.js")
        parsed_sc = srv._sc_parse_critique_json(
            '```json\n{"scientific_score": 88, "axes_scores": {"methodology": 90, "reasoning": 85, "documentation": 92, "coverage": 84, "attribution": 87, "originality": 86}, "discipline_detected": "lugha", "verdict": "بحث محرر.", "summary_executive": "خلاصة.", "strengths": ["قوة"], "gaps": ["فجوة"], "attribution_notes": [], "actionable_steps": ["خطوة"]}\n```'
        )
        self.assertTrue(parsed_sc.get("parsed_ok"))
        self.assertEqual(parsed_sc.get("scientific_score"), 88)
        self.assertEqual(parsed_sc["axes_scores"]["documentation"], 92)

        # 7) التحقق من نطاق الصفحات والنتيجة النهائية المدمجة ومنع تسرب <span داخل backticks (v1.15.74)
        self.assertEqual(srv._sc_format_scope_label("all"), "البحث كاملًا")
        self.assertEqual(srv._sc_format_scope_label("page", 15), "ص 15")
        self.assertEqual(srv._sc_format_scope_label("range", 20, 35, 2), "ج2 · ص 20–35")
        self.assertIn("scScopeMode", idx_html)
        self.assertIn("scRunStep4Synthesize", sc_js)
        self.assertIn("_renderStampedMarkdownSafe", sc_js)
        cleaned_bt = srv._stamp_hrl_markdown_preserving_headings(
            "- راجع `مجموع الفتاوى (20-211)` في المسألة.",
            [],
        )
        self.assertNotIn("`<span", cleaned_bt)
        self.assertNotIn("</span>`", cleaned_bt)
        syn_ok = srv._sc_parse_synthesis_json(
            '```json\n{"final_score": 81, "final_decision": "صالح للنشر بعد تعديلات يسيرة", "integrated_summary": "خلاصة مدمجة.", "convergence_points": ["اتفاق 1"], "priority_fixes": [{"priority": "عالي", "area": "التوثيق", "source_tag": "التعقب + الشاملة", "action": "صحح الإحالة."}], "preserved_merits": ["ميزة"], "verdict_for_reader": "توصية."}\n```'
        )
        self.assertTrue(syn_ok.get("parsed_ok"))
        self.assertEqual(syn_ok.get("final_score"), 81)

        # 8) التحقق من أزرار وألوان النمط وقائمة اختيار النماذج المستنسخة من المحادثات بافتراضي Gemini 4 Neon (v1.15.75)
        pane_start = idx_html.index('id="paneCompare"')
        pane_end = idx_html.index('id="paneArchive"', pane_start)
        pane_html = idx_html[pane_start:pane_end]
        self.assertNotIn("btn-primary-gradient", pane_html)
        self.assertIn("btn-flat-primary sc-primary-btn", pane_html)
        self.assertIn("scCritiqueModelWrapper", pane_html)
        self.assertIn("scRefereeModelWrapper", pane_html)
        self.assertIn("scCritiqueModelSearchInput", pane_html)
        self.assertIn("scRefereeModelSearchInput", pane_html)
        self.assertIn("DEFAULT_SC_MODEL = 'google/gemini-4-neon'", sc_js)
        self.assertIn("scToggleModelDropdown", sc_js)
        self.assertIn("custom-model-item", sc_js)
        css_text = Path(ROOT, "web_ui", "static", "css", "claude_theme.css").read_text(encoding="utf-8")
        sc_css = css_text[css_text.index(".sc-shell {"):]
        self.assertNotIn("#0f766e", sc_css)
        self.assertIn("var(--btn-bg, var(--accent-clay))", sc_css)

        # 9) التحقق من رسم الأعمدة الحي للتكلفة والتوكنات لكل نموذج بلون مغاير في رحلة الطلب (v1.15.76)
        self.assertIn('id="ltChartModelsBar"', idx_html)
        self.assertIn('id="ltModelsColorLegend"', idx_html)
        chat_js = Path(ROOT, "web_ui", "static", "js", "chat.js").read_text(encoding="utf-8")
        self.assertIn("function _ltAggregateModelMetrics", chat_js)
        self.assertIn("function _ltRenderModelsBarChart", chat_js)
        self.assertIn("_LT_MODEL_COLORS", chat_js)

        # 10) التحقق من عناوين البحوث وفلترة سجل المحادثات وإزالة شارات الاقتباس (v1.15.77)
        self.assertIn('id="chatHistoryFilterInput"', idx_html)
        self.assertIn("function resolveChatDisplayTitle", chat_js)
        self.assertIn("function filterChatHistorySidebar", chat_js)
        self.assertNotIn("من كلام العلماء", chat_js)
        self.assertNotIn("حديث شريف", chat_js)
        self.assertNotIn("آية كريمة", chat_js)
        self.assertNotIn("scholar-quote-label\">", chat_js)

        # 11) التحقق من موازنة النسبة المئوية للبحث: 90% لجودة البحث + 10% لإشكالات الحواشي والشكل (v1.15.78)
        stamps_html = "".join(
            f'<li id="fn{i}"><sup><small>({i})</small></sup> '
            f'<span class="cit-src" data-book="كتاب رقم {(i % 8) + 1}" data-book-id="{100 + (i % 8)}" data-part="1" data-page="{i}"'
            + (' data-verify="mismatch"' if i <= 3 else '')
            + f'>كتاب رقم {(i % 8) + 1} (1-{i})</span>.</li>'
            for i in range(1, 31)
        )
        body_paras = "".join(
            f'<p>فقرة علمية تحليلية محققة فيها استدلال وتفصيل وتخريج وموازنة بين أقوال الأئمة والمحققين من أهل العلم في هذه المسألة العلمية الدقيقة رقم {i} مع بيان الراجح بالدليل والنظر الصحيح.<sup id="r{i}"><small>({i})</small></sup></p>'
            for i in range(1, 31)
        )
        aud_balanced = srv._build_research_audit(
            f"{body_paras}<hr><ol>{stamps_html}</ol>",
            round_log=[{"round": 1, "tools": ["fiqh_dossier"], "tool_errors": 0, "round_sec": 10.0}],
        )
        self.assertEqual(aud_balanced.get("version"), 3)
        self.assertIn("research_quality", aud_balanced["scores"])
        self.assertIn("footnote_formal", aud_balanced["scores"])
        self.assertGreaterEqual(aud_balanced["scores"]["overall"], 88,
                                "لا يجوز إسقاط بحث قوي بـ 30 إحالة و8 كتب إلى 74% لمجرد 3 إشكالات حواشٍ!")
        self.assertIn("critScore * 0.90 + refScore * 0.10", sc_js)

        # 12) التحقق من إصلاح استحضار الكتب من الشاملة عبر الجسر السحابي والمحلي (v1.15.79–v1.15.80)
        srv_text = Path(ROOT, "web_ui", "server.py").read_text(encoding="utf-8")
        rem_text = Path(ROOT, "web_ui", "shamela_remote_client.py").read_text(encoding="utf-8")
        self.assertNotIn("get_book_toc(book=book_id, max_entries=", srv_text)
        self.assertIn("get_book_toc(book=book_id, limit=120)", srv_text)
        self.assertIn("def _w_get_book_toc(book: Any, query: str = \"\", limit: int = 200", rem_text)
        self.assertIn('DEFAULT_REMOTE_SHAMELA_URL = "https://mcp.almoghni.ai"', rem_text)
        self.assertIn("def _can_fallback_to_official_cloud(", rem_text)
        self.assertIn('book_info.get("death_hijri") or book_info.get("death_year")', srv_text)

        import shamela_remote_client as _src
        orig_url = _src._STATE.get("url")
        try:
            _src._STATE["url"] = "https://mcp.khizanat-almaarif.com"
            self.assertTrue(_src._can_fallback_to_official_cloud("/v1/tool", 404))
            self.assertFalse(_src._can_fallback_to_official_cloud("/v1/tool", 500))
            _src._STATE["url"] = "https://mcp.almoghni.ai"
            self.assertFalse(_src._can_fallback_to_official_cloud("/v1/tool", 404))
        finally:
            _src._STATE["url"] = orig_url

        # 13) التحقق من دمج وإخفاء رابط سيرفر المغني السحابي وإظهار حالته في صحة الموارد والأيقونة العلوية (v1.15.81)
        self.assertNotIn('id="remoteShamelaUrl"', idx_html)
        self.assertNotIn('id="remoteShamelaToken"', idx_html)
        self.assertIn('id="cardCloudServer"', idx_html)
        self.assertIn('id="badgeCloudServerStatus"', idx_html)
        self.assertIn('id="statCloudServerState"', idx_html)
        self.assertEqual(_src._normalize_managed_url(""), "https://mcp.almoghni.ai")
        self.assertEqual(_src._normalize_managed_url("https://mcp.khizanat-almaarif.com"), "https://mcp.almoghni.ai")
        self.assertTrue(callable(getattr(_src, "get_cloud_server_status", None)))
        app_js = Path(ROOT, "web_ui", "static", "js", "app.js").read_text(encoding="utf-8")
        link_js = Path(ROOT, "web_ui", "static", "js", "shamela_link.js").read_text(encoding="utf-8")
        self.assertIn("function renderCloudServerCard", app_js)
        self.assertIn("_syncRemoteShamelaCloudStatus", link_js)
        self.assertNotIn("remoteShamelaUrl", link_js)
        self.assertNotIn("remoteShamelaToken", link_js)

        # 14) التحقق من أيقونتَي تحديثات المغني ورادار النماذج الجديدة في OpenRouter (v1.15.82)
        self.assertIn('id="appUpdateHeaderBtn"', idx_html)
        self.assertIn('id="appUpdateBadge"', idx_html)
        self.assertIn('id="appUpdateModal"', idx_html)
        self.assertIn('id="appUpdateCurrentVer"', idx_html)
        self.assertIn('id="appUpdateLatestVer"', idx_html)
        self.assertIn('id="appUpdateChangelogLinkBtn"', idx_html)
        self.assertIn('id="appUpdateDownloadBtn"', idx_html)
        self.assertIn('id="appUpdateProgressBar"', idx_html)
        self.assertIn('id="appUpdateRestartBtn"', idx_html)
        self.assertIn('id="newModelsHeaderBtn"', idx_html)
        self.assertIn('id="newModelsBadge"', idx_html)
        self.assertIn('id="newModelsModal"', idx_html)
        self.assertIn('id="newModelsScrollList"', idx_html)
        radar_js = Path(ROOT, "web_ui", "static", "js", "updates_radar.js").read_text(encoding="utf-8")
        self.assertIn("2 * 60 * 60 * 1000", radar_js)
        self.assertIn("/api/openrouter/new-models/mark-seen", radar_js)
        self.assertIn("new-model-work-card", radar_js)
        self.assertTrue(srv._parse_semver("1.15.83") > srv._parse_semver("1.15.82"))
        self.assertFalse(srv._parse_semver("1.15.82") > srv._parse_semver("1.15.82"))
        ar_name = srv._arabic_model_display_name("OpenAI: GPT-5 Mini Preview", "openai/gpt-5-mini-preview")
        self.assertIn("أوبن إيه آي", ar_name)
        self.assertIn("معاينة", ar_name)

        # 15) التحقق من تضمين شعار المغني أعلى تقرير PDF وإصلاح شارة الاكتمال الخضراء وزر النتيجة المدمجة وإزالة الخط المتقطع أسفل التحذيرات في «دراسة ونقد» (v1.15.83–v1.15.86)
        self.assertIn("async function _loadBrandLogoDataUrl()", sc_js)
        self.assertIn('class="pdf-brand-logo"', sc_js)
        self.assertIn("/static/brand-mark.png", sc_js)
        self.assertIn("const stopTick = () => {", sc_js)
        self.assertIn('class="sc-done-check"', sc_js)
        self.assertIn(".sc-progress-box.is-done", css_text)
        self.assertIn("function _syncSynthesizeBtn()", sc_js)
        self.assertIn("نتيجة مدمجة", sc_js)
        self.assertIn(".btn-flat-secondary.is-merged", css_text)
        self.assertIn(".sc-referee-md .cit-unresolved", css_text)
        self.assertIn(".cit-unresolved { color: #b45309; text-decoration: none !important; border-bottom: none !important; }", sc_js)
        self.assertNotIn(
            "underline dashed",
            srv._stamp_hrl_markdown_preserving_headings(
                '- **الانتقائية في معيار التدليس:** احتججت بكتاب تعريف أهل التقديس (ص 21–23)',
                [],
            ),
        )
        # 16) التحقق من تخطيط نافذة تحديثات تطبيق المغني الأفقي وانحناء 6px لحاوية الحالة + ترويسة تقرير PDF (v1.15.87–v1.15.88)
        self.assertIn(".modal-window.upd-modal-window", css_text)
        self.assertIn("#appUpdateModal .modal-body", css_text)
        self.assertIn("border-radius: 6px;", css_text)
        self.assertIn("flex-direction: row;", css_text)
        self.assertIn("<h1>تقرير «دراسة ونقد»</h1>", sc_js)
        self.assertNotIn("<h1>تقرير «دراسة ونقد» — المغني</h1>", sc_js)
        self.assertIn("ar-SA-u-ca-islamic-umalqura", sc_js)
        self.assertIn("height: 76px;", sc_js)
        self.assertIn("pdf-banner-text", sc_js)
        # 17) التحقق من أزرار وتاريخ جدول الدراسات المحفوظة وتثبيت التمرير عند PDF والمشاركة (v1.15.89–v1.15.90)
        self.assertNotIn("👁 عرض", sc_js)
        self.assertNotIn("📄 PDF", sc_js)
        self.assertIn("function _formatHijriGregorian(", sc_js)
        self.assertIn("async function scExportSavedStudyPdf(", sc_js)
        self.assertIn("async function scShareSavedStudyPdf(", sc_js)
        self.assertIn("function _preserveAnchorScroll(", sc_js)
        self.assertIn("{ noScroll: true, anchorEl: triggerBtn }", sc_js)
        self.assertIn("sc-trash-btn", sc_js)
        self.assertIn(".sc-date-hijri", css_text)
        # 18) التحقق من اكتمال دائرة الشارت 100% في PDF ومنع تداخل وسيلة الإيضاح (v1.15.91)
        self.assertIn("Object.assign({ animation: false }, option)", sc_js)
        self.assertIn("el.setAttribute('dir', 'ltr')", sc_js)
        self.assertIn("inst.setOption({ animation: false })", sc_js)
        # 19) التحقق من تطابق حاوية «هندسة المخطوطات» مع حاوية «هندسة الأبحاث الجديدة» وإصلاح إعادة التشغيل التلقائي للتحديث (v1.15.92–v1.15.93)
        self.assertIn('<div class="gateway-pillar-card is-primary" onclick="openManuscriptEngineer()">', idx_html)
        srv_text = Path(ROOT, "web_ui", "server.py").read_text(encoding="utf-8")
        self.assertIn("hdiutil attach -nobrowse -noverify -noautoopen", srv_text)
        self.assertIn("/almoghni\\\\.app/Contents/MacOS/almoghni", srv_text)
        self.assertIn("update_apply.log", srv_text)
        self.assertIn("pollReconnect", radar_js)
        # 20) التحقق من مزامنة مجموعات تحقيق المخطوطات الجديدة فورًا في «مجموعة التحقيق النشطة» (v1.15.94)
        ms_js = Path(ROOT, "web_ui", "static", "js", "manuscripts.js").read_text(encoding="utf-8")
        ms_eng_js = Path(ROOT, "web_ui", "static", "js", "manuscript_engineer.js").read_text(encoding="utf-8")
        self.assertIn("window.msLoadGroup = msLoadGroup;", ms_js)
        self.assertIn("window.msLoadGroups = msLoadGroup;", ms_js)
        self.assertIn("typeof msLoadGroup === 'function'", ms_eng_js)
        self.assertIn("await msLoadGroup();", ms_js)


if __name__ == "__main__":
    unittest.main()
