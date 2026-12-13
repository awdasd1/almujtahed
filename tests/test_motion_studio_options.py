import io
import os
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB_UI = ROOT / "web_ui"
if str(WEB_UI) not in sys.path:
    sys.path.insert(0, str(WEB_UI))

import motion_sfx_assets as msa
import hyperframes_studio as hfs


class MotionStudioOptionsTests(unittest.TestCase):
    def test_eleven_motion_styles_registered_including_cinematic_video_bg(self):
        ids = set(msa.MOTION_STYLES.keys())
        expected = {
            "flat_kinetic_mix",
            "flat_2d",
            "minimal",
            "kinetic_typography",
            "animated_infographics",
            "character_based",
            "motion_3d",
            "collage_cutout",
            "whiteboard",
            "ui_saas",
            "cinematic_video_bg",
        }
        self.assertEqual(ids, expected)
        for st in msa.MOTION_STYLES.values():
            self.assertTrue(st["name_ar"])
            self.assertTrue(st["prompt_directive"])
            self.assertTrue(msa.build_motion_style_css(st["id"]))
        for am in msa.VISUAL_ASSET_MODES.values():
            self.assertTrue(am["name_ar"])
            self.assertTrue(am.get("icon"))
        self.assertIn("ai_video_bg", msa.VISUAL_ASSET_MODES)

    def test_asset_mode_resolution(self):
        self.assertEqual(msa.resolve_asset_mode("auto", "collage_cutout"), "ai_cutout")
        self.assertEqual(msa.resolve_asset_mode("auto", "character_based"), "ai_cutout")
        self.assertEqual(msa.resolve_asset_mode("auto", "motion_3d"), "ai_realistic")
        self.assertEqual(msa.resolve_asset_mode("auto", "flat_2d"), "vector_svg")
        self.assertEqual(msa.resolve_asset_mode("auto", "ui_saas"), "icons_cards")
        self.assertEqual(msa.resolve_asset_mode("auto", "cinematic_video_bg"), "ai_video_bg")
        self.assertEqual(msa.resolve_asset_mode("ai_video_bg", "flat_2d"), "ai_video_bg")
        self.assertEqual(msa.resolve_asset_mode("ai_realistic", "flat_2d"), "ai_realistic")
        self.assertEqual(msa.resolve_asset_mode("vector_svg", "motion_3d"), "vector_svg")

    def test_cutout_removes_white_background_and_supports_sticker_border(self):
        from PIL import Image, ImageDraw

        img = Image.new("RGB", (240, 240), (255, 255, 255))
        draw = ImageDraw.Draw(img)
        draw.ellipse((60, 60, 180, 180), fill=(16, 140, 100))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        raw = buf.getvalue()

        cut_plain = msa.cutout_image_to_rgba_png(raw, sticker_border=False)
        out_plain = Image.open(io.BytesIO(cut_plain)).convert("RGBA")
        # الركن الخارجي يجب أن يصبح شفافًا والمركز ممتلئًا
        self.assertEqual(out_plain.getpixel((0, 0))[3], 0)
        cx, cy = out_plain.size[0] // 2, out_plain.size[1] // 2
        self.assertGreater(out_plain.getpixel((cx, cy))[3], 230)

        cut_sticker = msa.cutout_image_to_rgba_png(raw, sticker_border=True)
        out_sticker = Image.open(io.BytesIO(cut_sticker)).convert("RGBA")
        self.assertEqual(out_sticker.getpixel((0, 0))[3], 0)
        self.assertGreater(out_sticker.size[0], out_plain.size[0])
        # التأكد من قبول المعامل الموضعي كذلك حتى لا يتعطل الاستدعاء عبر asyncio.to_thread
        cut_pos = msa.cutout_image_to_rgba_png(raw, True)
        self.assertGreater(len(cut_pos), 100)

    def test_sfx_folder_discovery_priority_and_wav_mixing(self):
        builtin_dir = msa.ensure_builtin_sfx_folder()
        self.assertTrue(builtin_dir.is_dir())
        with tempfile.TemporaryDirectory() as td:
            user_dir = Path(td) / "user_sfx"
            custom_dir = Path(td) / "custom_sfx"
            user_dir.mkdir()
            custom_dir.mkdir()
            # انسخ ملف whoosh مخصّص باسم مختلف داخل مجلد المستخدم المخصّص للتحقق من أولويته
            src_wav = builtin_dir / "whoosh_transition.wav"
            custom_wav = custom_dir / "my_custom_whoosh.wav"
            custom_wav.write_bytes(src_wav.read_bytes())

            listing = msa.list_sfx_folder(user_dir, str(custom_dir))
            self.assertGreaterEqual(listing["count"], 11)
            self.assertTrue(any(f["name"] == "my_custom_whoosh.wav" and f["scope"] == "custom" for f in listing["files"]))

            out_wav = Path(td) / "mixed.wav"
            cues = [(0.1, "whoosh"), (0.7, "pop"), (1.2, "stamp")]
            res = msa.mix_sfx_from_folder(
                cues,
                2.5,
                str(out_wav),
                user_sfx_dir=user_dir,
                custom_folder=str(custom_dir),
                motion_style="collage_cutout",
            )
            self.assertTrue(res["ok"])
            self.assertTrue(out_wav.is_file())
            self.assertGreater(out_wav.stat().st_size, 44100)
            self.assertIn("my_custom_whoosh.wav", res["used_files"])
            with wave.open(str(out_wav), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 1)
                self.assertEqual(wf.getframerate(), 44100)

    def test_collect_image_jobs_and_hyperframes_project_portrait_with_cutout_and_sfx(self):
        script = hfs.build_sujud_studio_script()
        self.assertEqual(hfs.collect_image_jobs(script, motion_style="flat_2d", asset_mode="vector_svg", aspect="16:9"), [])

        jobs_cutout = hfs.collect_image_jobs(script, motion_style="collage_cutout", asset_mode="ai_cutout", aspect="9:16")
        self.assertTrue(jobs_cutout)
        self.assertTrue(all(j.get("cutout") for j in jobs_cutout))
        self.assertTrue(all(j.get("sticker_border") for j in jobs_cutout))

        jobs_real_vert = hfs.collect_image_jobs(script, motion_style="motion_3d", asset_mode="ai_realistic", aspect="9:16")
        hero_jobs = [j for j in jobs_real_vert if j["key"] == "hero_bg"]
        self.assertTrue(hero_jobs)
        self.assertEqual(hero_jobs[0]["size"], "1024x1536")

        with tempfile.TemporaryDirectory() as td:
            proj_dir = Path(td) / "proj"
            proj_dir.mkdir()
            # وضع صورة قصاصة تجريبية للمشهد 0
            (proj_dir / "scene_cutout_0.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            info = hfs.build_hyperframes_project(
                script,
                proj_dir,
                aspect="9:16",
                theme="emerald_gold",
                with_sfx=True,
                assets_map={"scene_cutout_0": "scene_cutout_0.png"},
                motion_style="collage_cutout",
                asset_mode="ai_cutout",
            )
            self.assertEqual(info["width"], 1080)
            self.assertEqual(info["height"], 1920)
            self.assertTrue(info["has_sfx"])
            self.assertEqual(info["motion_style"], "collage_cutout")
            self.assertEqual(info["asset_mode"], "ai_cutout")
            self.assertTrue((proj_dir / "sfx.wav").is_file())
            html = (proj_dir / "preview.html").read_text(encoding="utf-8")
            self.assertIn('data-motion-style="collage_cutout"', html)
            self.assertIn("scene-hero-media", html)
            self.assertIn("scene_cutout_0.png", html)
            self.assertIn(".pillar-st-card", html)
            self.assertIn("الكولاج والقصاصات", html)
            self.assertNotIn("· HyperFrames Studio", html)
            # التحقق من اختلاف ملف حركة GSAP بين الأنماط (مثلاً السبورة البيضاء تستخدم clipPath)
            wb_profile = msa.get_style_gsap_profile("whiteboard")
            self.assertIn("clipPath", wb_profile["card_from"])
            m3d_profile = msa.get_style_gsap_profile("motion_3d")
            self.assertIn("rotationX", m3d_profile["card_from"])

    def test_frontend_and_server_routes_wired(self):
        chat_js = (WEB_UI / "static" / "js" / "chat.js").read_text(encoding="utf-8")
        server_py = (WEB_UI / "server.py").read_text(encoding="utf-8")
        for marker in (
            "mgStyleSel",
            "mgAssetModeSel",
            "mgSfxUploadInp",
            "mgSfxCustomFolderInp",
            "mg-aspect-btn",
            "/api/chat/motion-graphics/options",
            "/api/chat/motion-graphics/sfx/upload",
            "/api/chat/motion-graphics/sfx/folder",
        ):
            self.assertIn(marker, chat_js)
        for route in (
            "/api/chat/motion-graphics/options",
            "/api/chat/motion-graphics/sfx/folder",
            "/api/chat/motion-graphics/sfx/upload",
            "/api/chat/motion-graphics/sfx/{filename}",
            "/api/chat/motion-graphics/sfx/preview/{scope}/{filename}",
        ):
            self.assertIn(route, server_py)
        self.assertIn("motion_styles_studio", chat_js)
        self.assertIn("motion_styles_studio", server_py)

    def test_independent_motion_styles_studio_all_ten_styles_zero_legacy_chrome(self):
        import motion_styles_studio as mss

        raw_script = {
            "title": "حكاية حكم الزيادة في الصلاة",
            "discipline": "الفقه الإسلامي",
            "scenes": [
                {
                    "kicker": "الجريدة العلمية",
                    "headline": "سجود السهو بعد السلام",
                    "highlight_phrase": "السجود بعد السلام دائمًا",
                    "annotation": "حكم فاصل!",
                    "caption": "وثيقة فقهية محرّرة",
                    "stat_value": "سجدتان",
                    "stat_label": "بعد السلام",
                    "bullets": ["تذكر أثناء الزيادة", "تذكر في التشهد", "تذكر بعد التسليم"],
                    "icon": "mosque",
                    "image_prompt": "Vintage archival courtyard mosque in Cairo, warm sepia",
                    "narration": "السجود للزيادة يكون بعد السلام دائمًا",
                    "duration": 8.0,
                }
            ],
        }
        for style_id in msa.MOTION_STYLES.keys():
            script = mss.validate_styles_script(raw_script, motion_style=style_id)
            with tempfile.TemporaryDirectory() as td:
                proj = Path(td) / style_id
                aspect = "9:16" if style_id in ("collage_cutout", "kinetic_typography") else "16:9"
                info = mss.build_styles_motion_project(
                    script, proj, motion_style=style_id, aspect=aspect, asset_mode="vector_svg", with_sfx=True
                )
                self.assertEqual(info["engine"], "motion_styles_studio")
                self.assertTrue(info["has_sfx"])
                self.assertTrue((proj / "sfx.wav").is_file())
                html = (proj / "preview.html").read_text(encoding="utf-8")
                # ضمان الاستقلال التام عن القالب القديم (بلا hud-top ولا sub-bar ولا pillar-st-card)
                self.assertNotIn("hud-top", html)
                self.assertNotIn("sub-bar", html)
                self.assertNotIn("pillar-st-card", html)
                self.assertIn(f'data-motion-style="{style_id}"', html)
                if style_id == "collage_cutout":
                    self.assertTrue((proj / "kraft_bg.jpg").is_file())
                    self.assertIn("cl-photo-frame", html)
                    self.assertIn("cl-paper-clipping", html)
                    self.assertIn("cl-stamp-wrap", html)
                    self.assertIn("red-circle-svg", html)
                    self.assertIn("Aref Ruqaa", html)
                elif style_id == "ui_saas":
                    self.assertIn("ui-window", html)
                    self.assertIn("ui-cursor", html)
                elif style_id == "whiteboard":
                    self.assertIn("wb-sketch-box", html)
                    self.assertIn("wb-hl-bar", html)
                elif style_id == "kinetic_typography":
                    self.assertIn("kt-word", html)

        # اختبار استخراج مهام الصور والقصاصات ثلاثية الطبقات (Vox) للنمط المستقل
        collage_script = mss.validate_styles_script(raw_script, motion_style="collage_cutout")
        jobs = mss.collect_style_image_jobs(collage_script, motion_style="collage_cutout", asset_mode="ai_cutout", aspect="16:9")
        self.assertTrue(any(j["key"] == "scene_fg_0" and j["cutout"] and j["sticker_border"] and not j.get("halftone") for j in jobs))
        self.assertTrue(any(
            j["key"] == "scene_mid_0" and j["cutout"] and j["sticker_border"] and j.get("halftone") and j.get("accent_stroke_color") == (204, 34, 34)
            for j in jobs
        ))

    def test_five_stage_ai_director_pipeline_no_20pct_stop(self):
        import motion_director_pipeline as mdp

        # المرحلة 1: البريف
        brief = mdp.validate_brief(
            {
                "project_title": "قواعد الاستنباط في أصول الفقه",
                "discipline": "أصول الفقه",
                "target_audience": "طلبة العلم والباحثون",
                "core_message": "الأصول ميزان الفهم السليم للنصوص الشرعية",
                "goal": "تبسيط قواعد الاستنباط بصريًا",
                "tone": "تحريري مشوّق ووقور",
                "target_duration_sec": 40,
            },
            motion_style="collage_cutout",
            aspect="16:9",
            asset_mode="ai_cutout",
            user_brief_notes="تنوع كامل بين المشاهد دون تكرار طابع بريدي أو بولارويد موحد",
        )
        brief_md = mdp.render_brief_markdown(brief)
        self.assertIn("قواعد الاستنباط", brief_md)
        self.assertIn("المسموح والمطلوب", brief_md)
        self.assertIn("الممنوع", brief_md)

        # المرحلة 2: المشاهد وتزامن الفويس أوفر
        sb = mdp.validate_storyboard(
            {
                "scenes": [
                    {
                        "role": "hook",
                        "layout_archetype": "torn_editorial_banner",
                        "headline": "كيف يستنبط الفقيه الحكم؟",
                        "subline": "من النص إلى القاعدة الكلية",
                        "key_callout": "ميزان الاستنباط",
                        "narration": "كيف ينتقل الفقيه من النص الشرعي إلى الحكم العملي بدقة منهجية راسخة؟",
                        "sfx_cues": [{"offset_ratio": 0.1, "cue_type": "paper"}],
                        "image_asset": {"needed": True, "kind": "cutout", "prompt_en": "Antique brass balance scale on clean white studio backdrop"},
                    },
                    {
                        "role": "concept",
                        "layout_archetype": "split_magazine_clipping",
                        "headline": "مراتب الأدلة الأربعة",
                        "subline": "القرآن والسنة والإجماع والقياس",
                        "key_callout": "ترتيب محكم",
                        "bullets": ["الكتاب العزيز", "السنة النبوية", "الإجماع والقياس"],
                        "narration": "تقوم أصول الفقه على مراتب محكمة تبدأ بالكتاب ثم السنة فالإجماع ثم القياس.",
                        "sfx_cues": [{"offset_ratio": 0.12, "cue_type": "marker"}],
                        "image_asset": {"needed": False},
                    },
                ]
            },
            brief,
        )
        self.assertEqual(len(sb["scenes"]), 2)
        self.assertNotEqual(sb["scenes"][0]["layout_archetype"], sb["scenes"][1]["layout_archetype"])
        mdp.apply_exact_audio_durations(sb, [6.5, 7.5])
        self.assertAlmostEqual(sb["total_duration"], 14.0, places=2)
        self.assertAlmostEqual(sb["scenes"][1]["start_sec"], 6.5, places=2)

        # المرحلة 3 و4 و5: الخامات + البرومبت الهندسي + تجميع الكود والمراجعة
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "dir_proj"
            proj.mkdir()
            textures = mdp.prepare_style_textures(proj, "collage_cutout", 1920, 1080)
            self.assertTrue(any("paper_kraft.jpg" in t["path"] for t in textures))
            self.assertTrue((proj / "assets" / "paper_kraft.jpg").is_file())

            img_jobs = mdp.collect_director_image_jobs(sb, brief, "ai_cutout", "16:9")
            self.assertEqual(len(img_jobs), 1)
            self.assertTrue(img_jobs[0]["cutout"])

            has_sfx, sfx_info = mdp.mix_director_sfx(sb, proj, "collage_cutout")
            self.assertTrue(has_sfx)
            self.assertTrue((proj / "sfx.wav").is_file())

            manifest = mdp.build_assets_manifest(proj, textures, [], [], False, "", has_sfx, sfx_info)
            prompt = mdp.synthesize_master_production_prompt(brief, sb, manifest, 1920, 1080)
            self.assertIn("NO 20% SAMPLE", prompt)
            self.assertIn("Do NOT force a Polaroid photo frame", prompt)
            self.assertIn("./assets/paper_kraft.jpg", prompt)
            self.assertIn("كيف يستنبط الفقيه الحكم؟", prompt)
            self.assertIn("مراتب الأدلة الأربعة", prompt)

            sample_llm_html = """```html
<!DOCTYPE html><html lang="ar" dir="rtl"><head><style>
#root { background: url("./assets/paper_kraft.jpg") center/cover no-repeat; font-family: "Cairo", sans-serif; }
.scene { position: absolute; inset: 0; opacity: 0; display: flex; align-items: center; justify-content: center; }
</style></head><body>
<div id="root" data-composition-id="root" data-width="1920" data-height="1080" data-fps="30" data-start="0" data-duration="14.00">
  <section class="scene" id="scene_1"><div class="wrap"><h1>كيف يستنبط الفقيه الحكم؟</h1><p>ميزان الاستنباط</p><svg width="120" height="20"><line x1="0" y1="10" x2="120" y2="10" stroke="#b91c1c" stroke-width="5"/></svg></div></section>
  <section class="scene" id="scene_2"><div class="wrap"><h1>مراتب الأدلة الأربعة</h1><p>ترتيب محكم</p><ul><li>الكتاب العزيز</li><li>السنة النبوية</li></ul></div></section>
</div>
<script>
const tl = gsap.timeline({ paused: true });
tl.set("#scene_1", { opacity: 1 }, 0);
tl.to("#scene_1", { opacity: 0, duration: 0.3 }, 6.2);
tl.set("#scene_2", { opacity: 1 }, 6.5);
tl.to({}, { duration: 0.01 }, 14.0);
window.__timelines = window.__timelines || {};
window.__timelines["root"] = tl;
</script></body></html>
```"""
            parts = mdp.extract_generated_html_parts(sample_llm_html)
            mdp.assemble_director_project(
                parts=parts,
                project_dir=proj,
                brief=brief,
                storyboard=sb,
                width=1920,
                height=1080,
                has_narration=False,
                narr_filename="",
                has_sfx=has_sfx,
            )
            self.assertTrue((proj / "index.html").is_file())
            self.assertTrue((proj / "preview.html").is_file())
            audit = mdp.audit_director_project(
                parts=parts,
                project_dir=proj,
                storyboard=sb,
                width=1920,
                height=1080,
                run_browser_check=False,
            )
            self.assertTrue(audit["passed"], msg=f"Audit issues: {audit['issues']}")

            # التحقق من ربط الخادم والواجهة بمسار الإخراج الاحترافي الـ 5 والمراجع والوثائق
            server_py = (ROOT / "web_ui" / "server.py").read_text(encoding="utf-8")
            chat_js = (ROOT / "web_ui" / "static" / "js" / "chat.js").read_text(encoding="utf-8")
            for ep in (
                "/api/chat/motion-graphics/reference/upload",
                "/api/chat/motion-graphics/reference/{filename}",
                "/api/chat/motion-graphics/artifacts/{motion_id}",
            ):
                self.assertIn(ep, server_py)
            self.assertIn("ai_director", server_py)
            self.assertIn("openMotionPipelineArtifacts", chat_js)

    def test_resilient_json_parser_repairs_unescaped_arabic_quotes_and_truncation(self):
        import motion_director_pipeline as mdp

        broken_quotes = (
            '```json\n'
            '{\n'
            '  "scenes": [\n'
            '    {"scene_id": "scene_1", "headline": "حكم الزيادة", "visual_direction": "تظهر عبارة "قبل السلام" بخط واضح مع سهم أحمر",},\n'
            '  ]\n'
            '}\n'
            '```'
        )
        parsed = mdp.extract_json_resilient(broken_quotes)
        self.assertEqual(len(parsed["scenes"]), 1)
        self.assertIn("قبل السلام", parsed["scenes"][0]["visual_direction"])

        truncated = '{"scenes": [{"scene_id": "scene_1", "headline": "مشهد مكتمل"}, {"scene_id": "scene_2", "headline": "مشهد مقطو'
        rescued = mdp.extract_json_resilient(truncated)
        self.assertEqual(len(rescued["scenes"]), 1)
        self.assertEqual(rescued["scenes"][0]["headline"], "مشهد مكتمل")

    def test_cinematic_video_bg_style_and_mandatory_back_view_rule(self):
        import motion_director_pipeline as mdp
        import motion_styles_studio as mss

        # 1) فحص صمام الأمان الحتمي: إزالة أي عبارات تصوير أمامي/وجه وفرض التصوير من الخلف حتمًا
        risky_prompt = (
            "Dark curling smoke rising over knotted ropes in a barren arid desert, "
            "a front-facing traveler looking at the camera with close-up face portrait"
        )
        enforced = msa.enforce_video_bg_prompt_rules(risky_prompt)
        low = enforced.lower()
        body_part, rule_part = low.split("mandatory strict camera", 1)
        self.assertNotIn("front-facing", body_part)
        self.assertNotIn("looking at the camera", body_part)
        self.assertNotIn("close-up face", body_part)
        self.assertIn("strictly from behind", rule_part)
        self.assertIn("rear back-view only", rule_part)
        self.assertIn("never show any front view", rule_part)
        self.assertIn("silent pure visual footage only", rule_part)
        self.assertIn("no music", rule_part)
        self.assertIn("no on-screen text", rule_part)

        # 2) فحص مسار الإخراج الاحترافي (ai_director) مع النمط الجديد
        brief = mdp.validate_brief(
            {
                "project_title": "حقيقة السحر والتحذير منه",
                "discipline": "العقيدة الإسلامية",
                "target_audience": "العموم والباحثون",
                "core_message": "بيان حقيقة السحر وبطلانه وسبل التحصن الشرعي منه",
                "goal": "التوعية العلمية بأسلوب وثائقي سينمائي",
                "tone": "وقور وعميق",
                "target_duration_sec": 30,
            },
            motion_style="cinematic_video_bg",
            aspect="16:9",
            asset_mode="auto",
        )
        self.assertEqual(brief["motion_style"], "cinematic_video_bg")
        self.assertEqual(brief["asset_mode"], "ai_video_bg")

        sb_sys = mdp.build_storyboard_system_prompt(brief)
        self.assertIn("video_bg", sb_sys)
        self.assertIn("من الخلف", sb_sys)

        sb = mdp.validate_storyboard(
            {
                "scenes": [
                    {
                        "role": "hook",
                        "layout_archetype": "bottom_editorial_band",
                        "headline": "ظلمات السحر والعقد",
                        "subline": "أدخنة وحبال معقدة في وادٍ قاحل",
                        "key_callout": "باطل لا يفلح",
                        "narration": "السحر من كبائر الذنوب الموبقات التي حذّر الشرع منها أشد التحذير.",
                        "video_bg": {
                            "needed": True,
                            "prompt_en": "Thick dark curling smoke over knotted hemp ropes in a barren arid desert dusk, dimly lit ancient stone ruin",
                        },
                    },
                    {
                        "role": "concept",
                        "layout_archetype": "centered_cinematic_title",
                        "headline": "التحصن بالذكر والقرآن",
                        "subline": "سكينة النور تبدّد الظلام",
                        "key_callout": "حصن المسلم",
                        "narration": "ويكون التحصن الشرعي بصدق التوكل على الله والمواظبة على الأذكار النبوية.",
                    },
                ]
            },
            brief,
        )
        v_jobs = mdp.collect_director_video_bg_jobs(sb, brief, "ai_video_bg", "16:9")
        self.assertEqual(len(v_jobs), 2)
        for vj in v_jobs:
            self.assertIn("strictly from behind", vj["prompt"].lower())
            self.assertTrue(vj["filename"].startswith("assets/") and vj["filename"].endswith("_bg.mp4"))

        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "vbg_proj"
            (proj / "assets").mkdir(parents=True, exist_ok=True)
            (proj / "assets" / "scene_1_bg.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42")
            (proj / "assets" / "scene_2_bg.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42")

            manifest = mdp.build_assets_manifest(
                proj,
                [],
                [],
                [],
                False,
                "",
                False,
                {},
                generated_video_entries=[
                    {"scene_id": "scene_1", "path": "./assets/scene_1_bg.mp4", "start_sec": 0.0, "scene_duration": 6.0, "description": "Smoke and knotted ropes"},
                    {"scene_id": "scene_2", "path": "./assets/scene_2_bg.mp4", "start_sec": 6.0, "scene_duration": 6.0, "description": "Dawn over desert dunes"},
                ],
            )
            self.assertEqual(len(manifest["scene_videos"]), 2)
            m_prompt = mdp.synthesize_master_production_prompt(brief, sb, manifest, 1920, 1080)
            self.assertIn("./assets/scene_1_bg.mp4", m_prompt)
            self.assertIn("<video class=\"bg-video\"", m_prompt)

            # 3) فحص محرك الأنماط السريع (_render_cinematic_video_bg) ومزامنة الفيديو في preview.html
            st_script = mss.validate_styles_script(
                {
                    "title": "حقيقة السحر",
                    "discipline": "العقيدة",
                    "scenes": [
                        {
                            "headline": "ظلمات السحر والعقد",
                            "highlight_phrase": "لا يفلح الساحر حيث أتى",
                            "bullets": ["أدخنة وحبال معقدة", "صحراء قاحلة وأماكن مظلمة"],
                            "video_bg_prompt": "Dark smoke over knotted ropes in a barren desert night, lone traveler walking away",
                            "narration": "السحر باطل وظلمات.",
                            "duration": 6.0,
                        }
                    ],
                },
                motion_style="cinematic_video_bg",
            )
            st_jobs = mss.collect_style_video_bg_jobs(st_script, motion_style="cinematic_video_bg", asset_mode="auto", aspect="9:16")
            self.assertEqual(len(st_jobs), 1)
            self.assertEqual(st_jobs[0]["aspect"], "9:16")
            self.assertIn("strictly from behind", st_jobs[0]["prompt"].lower())

            proj2 = Path(td) / "vbg_fast"
            (proj2 / "assets").mkdir(parents=True, exist_ok=True)
            (proj2 / "assets" / "scene_1_bg.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42")
            info = mss.build_styles_motion_project(
                st_script,
                proj2,
                motion_style="cinematic_video_bg",
                aspect="9:16",
                asset_mode="ai_video_bg",
                assets_map={"scene_video_0": "assets/scene_1_bg.mp4"},
                with_sfx=True,
            )
            self.assertEqual(info["motion_style"], "cinematic_video_bg")
            self.assertEqual(info["asset_mode"], "ai_video_bg")
            prev_html = (proj2 / "preview.html").read_text(encoding="utf-8")
            self.assertIn("<video class=\"cvb-video\" src=\"./assets/scene_1_bg.mp4\"", prev_html)
            self.assertIn("function syncBgVideos", prev_html)

        # 4) فحص ربط الخادم والواجهة بنموذج الفيديو والخيار الجديد
        server_py = (ROOT / "web_ui" / "server.py").read_text(encoding="utf-8")
        chat_js = (ROOT / "web_ui" / "static" / "js" / "chat.js").read_text(encoding="utf-8")
        self.assertIn("_generate_bg_video_clip_sync", server_py)
        self.assertIn("MOTION_VIDEO_BG_MODELS", server_py)
        self.assertIn("black-forest-labs/flux-3-1-video", server_py)
        self.assertIn("enforce_video_bg_prompt_rules", server_py)
        self.assertIn("cinematic_video_bg", chat_js)
        self.assertIn("black-forest-labs/flux-3-1-video", chat_js)
        self.assertIn("mgVideoModelSel", chat_js)
        self.assertIn("ai_videos_count", chat_js)

    def test_omni_all_in_one_video_studio_segmentation_back_view_and_ffmpeg_concat(self):
        import shutil
        import subprocess
        import omni_video_studio as ovs

        # 1) فحص دقة أقصى مدة للنماذج الشاملة
        m_omni = ovs.resolve_omni_model_meta("google/gemini-omni-1.2-flash")
        self.assertEqual(m_omni["max_clip_sec"], 15)
        m_flux = ovs.resolve_omni_model_meta("black-forest-labs/flux-3-1-video")
        self.assertEqual(m_flux["max_clip_sec"], 20)

        # 2) فحص تقسيم السيناريو وبناء برومبت كل جزء + صمام الأمان الحتمي للتصوير من الخلف
        raw_sc = {
            "title": "حقيقة السحر وبطلانه",
            "discipline": "العقيدة",
            "parts": [
                {
                    "title_ar": "ظلمات السحر والعقد",
                    "onscreen_text_ar": "أدخنة وحبال معقدة وصحراء قاحلة",
                    "narration_ar": "السحر من أعظم الموبقات التي حذّر الشرع منها، فهو ظلمات وأوهام لا تفلح.",
                    "visual_scene_en": "Thick dark smoke rising over knotted ropes in a barren arid desert dusk, front-facing traveler looking at the camera",
                    "duration_sec": 25,  # يجب تقليصه تلقائيًا إلى 15 لـ gemini-omni-1.2-flash
                },
                {
                    "title_ar": "التحصن بالقرآن والذكر",
                    "onscreen_text_ar": "الأذكار الشرعية حصن المسلم",
                    "narration_ar": "ويتحصن المسلم بالتوكل الصادق على الله والمواظبة على أذكار الصباح والمساء.",
                    "visual_scene_en": "Warm golden dawn light breaking over calm desert horizon, solitary robed scholar walking away into the light",
                    "duration_sec": 14,
                },
            ],
        }
        sc = ovs.validate_omni_scenario(raw_sc, max_clip_sec=15, aspect="16:9", omni_model="google/gemini-omni-1.2-flash")
        self.assertEqual(len(sc["parts"]), 2)
        self.assertEqual(sc["parts"][0]["duration_sec"], 15)
        self.assertEqual(sc["parts"][1]["duration_sec"], 14)

        p1 = ovs.build_omni_clip_prompt(sc["parts"][0], sc["style_bible"], aspect="16:9", total_parts=2)
        body_part, rule_part = p1.lower().split("mandatory strict camera", 1)
        self.assertNotIn("front-facing", body_part)
        self.assertNotIn("looking at the camera", body_part)
        self.assertIn("strictly from behind", rule_part)
        self.assertIn("completely silent video only", rule_part)
        self.assertIn("no background music", rule_part)
        self.assertIn("strictly zero on-screen text", rule_part)
        # التأكد من عدم حقن النص العربي أو التعليق داخل برومبت الفيديو حتى لا يكتب النموذج نصوصًا مشوّهة أو يقرأ بالعربية
        self.assertNotIn("ظلمات السحر والعقد", p1)
        self.assertNotIn("السحر من أعظم الموبقات", p1)
        # بينما تبقى الكتابة العربية والتعليق محفوظة للتركيب الدقيق وصوت Algieba
        self.assertEqual(sc["parts"][0]["headline"], "ظلمات السحر والعقد")
        self.assertIn("السحر من أعظم الموبقات", sc["parts"][0]["narration"])

        # 3) فحص نزع المسار الصوتي/الموسيقي نهائيًا من MP4 وتجميع مقاطع صامتة عبر FFmpeg
        ffmpeg_exe = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
        if ffmpeg_exe and Path(ffmpeg_exe).is_file():
            with tempfile.TemporaryDirectory() as td:
                td_p = Path(td)
                c1 = td_p / "part_01.mp4"
                c2 = td_p / "part_02.mp4"
                subprocess.run(
                    [
                        ffmpeg_exe, "-y",
                        "-f", "lavfi", "-i", "testsrc2=size=320x180:duration=2:rate=30",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(c1),
                    ],
                    check=True, capture_output=True, timeout=30,
                )
                self.assertTrue(ovs._probe_has_audio(ffmpeg_exe, c1))
                self.assertTrue(ovs.strip_video_audio_track(c1, ffmpeg_exe))
                self.assertFalse(ovs._probe_has_audio(ffmpeg_exe, c1))

                subprocess.run(
                    [
                        ffmpeg_exe, "-y",
                        "-f", "lavfi", "-i", "testsrc2=size=320x180:duration=2:rate=30",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(c2),
                    ],
                    check=True, capture_output=True, timeout=30,
                )
                out_mp4 = td_p / "merged.mp4"
                ok, total_dur, part_durs, err = ovs.concat_mp4_clips(
                    [c1, c2], out_mp4, ffmpeg_exe, width=320, height=180, silent=True
                )
                self.assertTrue(ok, msg=f"FFmpeg concat failed: {err}")
                self.assertTrue(out_mp4.is_file())
                self.assertGreater(total_dur, 3.5)
                self.assertEqual(len(part_durs), 2)
                self.assertFalse(ovs._probe_has_audio(ffmpeg_exe, out_mp4))

        # 4) التحقق من الربط في server.py و chat.js
        server_py = (ROOT / "web_ui" / "server.py").read_text(encoding="utf-8")
        chat_js = (ROOT / "web_ui" / "static" / "js" / "chat.js").read_text(encoding="utf-8")
        self.assertIn("_run_omni_all_in_one_pipeline", server_py)
        self.assertIn("google/gemini-omni-1.2-flash", server_py)
        self.assertIn("omni_all_in_one", chat_js)
        self.assertIn("google/gemini-omni-1.2-flash", chat_js)
        self.assertIn("mgOmniPanel", chat_js)
        self.assertIn("mgOmniModelSel", chat_js)

    def test_local_fonts_bundled_inside_project_and_disciplined_cvb_typography(self):
        """التحقق من تضمين خطوط .woff2 محليًا داخل project_dir/assets/fonts بلا file:// (لحفظ الخطوط عند التصدير لـ MP4) ومن جودة وانضباط واكتمال الكتابة فوق الفيديو الصامت."""
        import motion_styles_studio as mss

        script = mss.validate_styles_script(
            {
                "title": "ضوابط الفتوى ومقاصدها",
                "discipline": "أصول الفقه",
                "total_duration": 36.0,
                "scenes": [
                    {
                        "start_sec": 0.0, "end_sec": 12.0, "duration": 12.0,
                        "kicker": "المحور الأول",
                        "headline": "مفهوم الفتوى الشرعية ومكانتها",
                        "highlight_phrase": "الإخبار عن حكم الله تعالى بدليله المعتبر",
                        "bullets": ["نقطة أولى في المشهد الافتتاحي", "نقطة ثانية في المشهد الافتتاحي"],
                        "narration": "الفتوى إخبار عن حكم الله تعالى بدليله المعتبر، وهي منصب عظيم يتطلب علمًا وتثبتًا.",
                    },
                    {
                        "start_sec": 12.0, "end_sec": 24.0, "duration": 12.0,
                        "kicker": "المحور الثاني",
                        "headline": "شروط المفتي وأهليته العلمية",
                        "highlight_phrase": "الجمع بين فقه النصوص وفقه الواقع",
                        "bullets": ["إحاطة بالكتاب والسنة والإجماع", "معرفة مقاصد الشريعة وقواعدها", "فهم دقيق لأحوال المستفتي"],
                        "stat_value": "٣ شروط",
                        "stat_label": "ركائز الأهلية",
                        "narration": "لا يتصدر للفتوى إلا من جمع بين العلم بالنصوص الشرعية وفهم الواقع المعيش بدقة.",
                    },
                    {
                        "start_sec": 24.0, "end_sec": 36.0, "duration": 12.0,
                        "kicker": "الخلاصة",
                        "headline": "أثر الفتوى المنضبطة في المجتمع",
                        "highlight_phrase": "تحقيق الاستقرار الشرعي ورفع الحرج",
                        "bullets": ["صيانة الدين من القول بلا علم", "تيسير منضبط بالأدلة الصحيحة"],
                        "narration": "وبانضباط الفتوى يستقر المجتمع ويُصان الدين من الفوضى والقول على الله بغير علم.",
                    },
                ],
            },
            "cinematic_video_bg",
        )

        with tempfile.TemporaryDirectory() as td:
            # 1) فحص أنماط متعددة للتأكد من وجود ملفات .woff2 النسبية وعدم وجود file:// إطلاقًا
            for style_id, expected_font in (
                ("collage_cutout", "Aref Ruqaa"),
                ("kinetic_typography", "Lalezar"),
                ("cinematic_video_bg", "Amiri"),
            ):
                pdir = Path(td) / style_id
                mss.build_styles_motion_project(
                    script,
                    pdir,
                    motion_style=style_id,
                    aspect="16:9",
                    asset_mode="ai_video_bg" if style_id == "cinematic_video_bg" else "svg_only",
                    with_sfx=False,
                    assets_map={"scene_video_0": "assets/v0.mp4"} if style_id == "cinematic_video_bg" else {},
                )
                idx_txt = (pdir / "index.html").read_text(encoding="utf-8")
                self.assertNotIn("file://", idx_txt, msg=f"file:// leaked in {style_id}")
                self.assertIn('data-almoghni-local-fonts="1"', idx_txt)
                self.assertIn("./assets/fonts/", idx_txt)
                self.assertIn("font-display: block;", idx_txt)
                self.assertIn(f"font-family: '{expected_font}'", idx_txt)
                font_files = list((pdir / "assets" / "fonts").glob("*.woff2"))
                self.assertGreater(len(font_files), 0, msg=f"No woff2 copied for {style_id}")

                if style_id == "cinematic_video_bg":
                    # كتابة حرة تمامًا فوق الفيديو الصامت بلا أي حاويات أو خلفيات بطاقات + مؤثرات حركية وصوتية + منع الفصل/المشهد
                    self.assertIn("cvb-free-hero", idx_txt)
                    self.assertIn("cvb-free-side", idx_txt)
                    self.assertNotIn("cvb-card", idx_txt)
                    self.assertNotIn("cvb-topbar", idx_txt)
                    self.assertIn("cvb-caption-pill", idx_txt)
                    self.assertIn("cvbProgFill", idx_txt)
                    self.assertNotIn("text-align: left", idx_txt)
                    self.assertNotIn("المحور الأول", idx_txt)
                    self.assertNotIn("المحور الثاني", idx_txt)
                    self.assertNotIn("الفصل الأول", idx_txt)
                    # التأكد من حضور المؤثرات الحركية للكتابة (سقوط/اهتزاز/تكبير/تظليل/خط/دائرة)
                    self.assertIn("kfx-word", idx_txt)
                    self.assertIn("bounce.out", idx_txt)
                    self.assertIn("keyframes:", idx_txt)
                    self.assertIn("kfx-ul-svg", idx_txt)
                    self.assertIn("kfx-hl-sweep", idx_txt)
                    self.assertIn("kfx-circ-svg", idx_txt)
                    # التأكد من عدم حذف أي نقطة من أي مشهد!
                    for sc in script["scenes"]:
                        for b in sc["bullets"]:
                            self.assertIn(b, idx_txt)
                else:
                    # التأكد من حضور مؤثرات الإبراز الحركية للكتابة في باقي الأنماط أيضًا
                    self.assertTrue(
                        ("kfx-emph-wrap" in idx_txt) or ("red-circle-svg" in idx_txt),
                        msg=f"Missing kinetic text emphasis in {style_id}",
                    )

            # 2) فحص صمام الأمان لمنع كتابة الفصل/المشهد/المحور/الجزء/الشريحة في جميع أنواع الموشن
            self.assertEqual(msa.strip_meta_scene_labels("الفصل الأول"), "")
            self.assertEqual(msa.strip_meta_scene_labels("المشهد ٢"), "")
            self.assertEqual(msa.strip_meta_scene_labels("المحور الأول · حقيقة السحر"), "حقيقة السحر")
            self.assertEqual(msa.strip_meta_scene_labels("١ / ٤ · الفصل الثاني: أركان البيع"), "أركان البيع")
            self.assertEqual(msa.strip_meta_scene_labels("الجزء 3"), "")
            self.assertEqual(msa.strip_meta_scene_labels("Scene 1: Introduction"), "Introduction")
            self.assertEqual(msa.strip_meta_scene_labels("حقيقة السحر الشرعية"), "حقيقة السحر الشرعية")

            # 3) فحص الترقية التلقائية لمشروع قديم يحتوي file:// قبل تصدير MP4
            legacy_dir = Path(td) / "legacy_proj"
            legacy_dir.mkdir()
            legacy_html = (
                '<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"/>'
                '<style>/* Cairo (arabic) */\n@font-face{font-family:\'Cairo\';src:url(file:///tmp/bad/cairo.woff2) format(\'woff2\');}</style>'
                '<style>body{font-family:"Aref Ruqaa","Cairo",serif;}</style>'
                '</head><body><div id="root">تجربة</div></body></html>'
            )
            (legacy_dir / "index.html").write_text(legacy_html, encoding="utf-8")
            upgraded = mss.ensure_project_local_fonts_for_export(legacy_dir)
            self.assertTrue(upgraded)
            new_idx = (legacy_dir / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("file://", new_idx)
            self.assertIn("./assets/fonts/", new_idx)
            self.assertIn("font-family: 'Aref Ruqaa'", new_idx)
            self.assertTrue(any((legacy_dir / "assets" / "fonts").glob("aref-ruqaa-*.woff2")))

    def test_vox_three_layer_collage_halftone_and_five_archetypes(self):
        """التحقق من التحسينات الخمسة بأسلوب Vox لنمط الكولاج والقصاصات: Halftone + ظل أحمر مُزاح + 3 طبقات + 5 قوالب + توجيه المخرج."""
        from PIL import Image, ImageDraw
        import motion_styles_studio as mss
        import motion_director_pipeline as mdp

        # 1) فحص فلتر Halftone أبيض وأسود + الظل الأحمر الحاد المُزاح خلف القصاصة
        img = Image.new("RGB", (260, 260), (255, 255, 255))
        draw = ImageDraw.Draw(img)
        draw.ellipse((65, 65, 195, 195), fill=(30, 120, 200))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        raw = buf.getvalue()

        vox_mid_bytes = msa.cutout_image_to_rgba_png(
            raw,
            sticker_border=True,
            halftone=True,
            accent_stroke_color=(204, 34, 34),
            accent_offset=(-14, 12),
        )
        vox_im = Image.open(io.BytesIO(vox_mid_bytes)).convert("RGBA")
        # الزاوية الخارجية شفافة تمامًا
        self.assertEqual(vox_im.getpixel((0, 0))[3], 0)
        # التأكد من وجود بكسلات الظل الأحمر القاني المُزاح (R > 180, G < 70, B < 70)
        px = vox_im.load()
        red_offset_hits = 0
        for y in range(0, vox_im.size[1], 2):
            for x in range(0, vox_im.size[0], 2):
                r, g, b, a = px[x, y]
                if a > 200 and r > 180 and g < 65 and b < 65:
                    red_offset_hits += 1
        self.assertGreater(red_offset_hits, 40)

        # 2) فحص تنوّع التراكيب الخمسة في مشروع كولاج من 5 مشاهد + ثبات خلفية الورق + حركية الكتابة
        raw_script = {
            "title": "تحوّلات الاقتصاد العالمي",
            "discipline": "الاقتصاد والتاريخ",
            "scenes": [
                {
                    "kicker": "جذور التحوّل",
                    "headline": "مقدمة ثلاثية الطبقات",
                    "highlight_phrase": "عمق بصري حي",
                    "annotation": "طبقة فوق طبقة!",
                    "caption": "مشهد افتتاحي",
                    "stat_value": "٣ طبقات",
                    "stat_label": "عمق بصري",
                    "bullets": ["مقدمة ملونة", "طبقة وسطى نقطية"],
                    "narration": "تبدأ الحكاية ببروز المعالم على الورق.",
                    "duration": 6.5,
                },
                {
                    "kicker": "أرقام صاعدة",
                    "headline": "قفزة الأسعار العالمية",
                    "highlight_phrase": "١١٦ دولارًا للبرميل",
                    "stat_value": "١١٦$",
                    "stat_label": "سعر البرميل",
                    "bullets": ["ارتفاع سريع", "تضخم متصاعد"],
                    "narration": "قفزت الأسعار سريعًا في الأسواق.",
                    "duration": 6.5,
                },
                {
                    "kicker": "أرشيف الصحافة",
                    "headline": "وثائق المرحلة الحرجة",
                    "highlight_phrase": "شهادة موثقة",
                    "annotation": "ملاحظة حمراء",
                    "caption": "لقطة أرشيفية نادرة",
                    "stat_value": "١٩٧١",
                    "stat_label": "عام التحول",
                    "bullets": ["تغير النظام النقدي", "تبدل الموازين"],
                    "narration": "وثقت الصحافة لحظة التحول الكبرى.",
                    "duration": 6.5,
                },
                {
                    "kicker": "خريطة المسار",
                    "headline": "تقاطع طرق التجارة",
                    "highlight_phrase": "مضيق استراتيجي",
                    "bullets": ["المسار الشرقي", "المسار الغربي"],
                    "narration": "تتقاطع خطوط الإمداد عند المضائق.",
                    "duration": 6.5,
                },
                {
                    "kicker": "الخلاصة الفاصلة",
                    "headline": "نهاية الإمبراطوريات بالديون",
                    "highlight_phrase": "الفاتورة المؤجلة",
                    "bullets": ["الدين يتجاوز الناتج", "فوائد تفوق الدفاع"],
                    "narration": "لا تنتهي الإمبراطوريات بالحروب بل بالديون.",
                    "duration": 6.5,
                },
            ],
        }
        script = mss.validate_styles_script(raw_script, motion_style="collage_cutout")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "vox_collage"
            mss.build_styles_motion_project(
                script, proj, motion_style="collage_cutout", aspect="16:9", asset_mode="vector_svg", with_sfx=True
            )
            html = (proj / "index.html").read_text(encoding="utf-8")
            for marker in (
                'data-vox-archetype="vox_three_layer"',
                'data-vox-archetype="vox_data_chart"',
                'data-vox-archetype="vox_editorial_spread"',
                'data-vox-archetype="vox_map_compare"',
                'data-vox-archetype="vox_verdict_climax"',
                "cl-vox-fg",
                "cl-vox-mid",
                "cl-chart-svg",
                "cl-map-svg",
                "cl-verdict-banner",
                "kfx-word",
            ):
                self.assertIn(marker, html)
            self.assertNotIn("العدد ٠1", html)

        # 3) فحص خط المخرج الخماسي لـ collage_cutout (Halftone + Dual-Layer + عقد Vox)
        brief = mdp.validate_brief(
            {"project_title": "التحول النقدي"},
            motion_style="collage_cutout",
            aspect="16:9",
            asset_mode="ai_cutout",
        )
        sb = mdp.validate_storyboard(
            {
                "scenes": [
                    {
                        "headline": "مقدمة المشهد",
                        "narration": "شرح افتتاحي موجز.",
                        "image_asset": {
                            "needed": True,
                            "kind": "cutout",
                            "layer": "foreground",
                            "prompt_en": "Historic stone treasury building",
                            "midground_prompt_en": "Vintage gold scale editorial silhouette",
                        },
                    }
                ]
            },
            brief,
        )
        dir_jobs = mdp.collect_director_image_jobs(sb, brief, "ai_cutout", "16:9")
        self.assertEqual(len(dir_jobs), 2)
        self.assertEqual(dir_jobs[0]["layer_role"], "foreground")
        self.assertFalse(dir_jobs[0]["halftone"])
        self.assertEqual(dir_jobs[1]["layer_role"], "midground_halftone")
        self.assertTrue(dir_jobs[1]["halftone"])
        self.assertEqual(dir_jobs[1]["accent_stroke_color"], (204, 34, 34))

        master_prompt = mdp.synthesize_master_production_prompt(brief, sb, {"textures": [], "scene_images": []}, 1920, 1080)
        self.assertIn("Mandatory Vox-Style 3-Layer Collage Choreography Rules", master_prompt)


if __name__ == "__main__":
    unittest.main()
