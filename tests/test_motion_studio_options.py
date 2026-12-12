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
    def test_ten_khater_academy_styles_registered(self):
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
        }
        self.assertEqual(ids, expected)
        for st in msa.MOTION_STYLES.values():
            self.assertTrue(st["name_ar"])
            self.assertTrue(st["prompt_directive"])
            self.assertTrue(msa.build_motion_style_css(st["id"]))
        for am in msa.VISUAL_ASSET_MODES.values():
            self.assertTrue(am["name_ar"])
            self.assertTrue(am.get("icon"))

    def test_asset_mode_resolution(self):
        self.assertEqual(msa.resolve_asset_mode("auto", "collage_cutout"), "ai_cutout")
        self.assertEqual(msa.resolve_asset_mode("auto", "character_based"), "ai_cutout")
        self.assertEqual(msa.resolve_asset_mode("auto", "motion_3d"), "ai_realistic")
        self.assertEqual(msa.resolve_asset_mode("auto", "flat_2d"), "vector_svg")
        self.assertEqual(msa.resolve_asset_mode("auto", "ui_saas"), "icons_cards")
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

        # اختبار استخراج مهام الصور والقصاصات للنمط المستقل
        collage_script = mss.validate_styles_script(raw_script, motion_style="collage_cutout")
        jobs = mss.collect_style_image_jobs(collage_script, motion_style="collage_cutout", asset_mode="ai_cutout", aspect="16:9")
        self.assertTrue(any(j["key"] == "scene_photo_0" and not j["cutout"] for j in jobs))
        self.assertTrue(any(j["key"] == "scene_cutout_0" and j["cutout"] and j["sticker_border"] for j in jobs))


if __name__ == "__main__":
    unittest.main()
