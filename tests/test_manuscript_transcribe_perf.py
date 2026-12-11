import asyncio
import json
import pathlib
import sys
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
WEB_UI = ROOT / "web_ui"
if str(WEB_UI) not in sys.path:
    sys.path.insert(0, str(WEB_UI))

import server  # noqa: E402


class _FakeHTTPResp:
    def __init__(self, obj):
        self._data = json.dumps(obj).encode("utf-8")

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _FakeHTTPError(Exception):
    def __init__(self, code: int):
        super().__init__(f"HTTP {code}")
        self.code = code


class TestManuscriptTranscribePerf(unittest.TestCase):
    def test_vision_timeout_is_bounded(self):
        self.assertLessEqual(server.MS_VISION_TIMEOUT, 150)

    def test_post_vision_completion_falls_back_to_low_reasoning_before_removing(self):
        seen_payloads = []

        def fake_urlopen(req, timeout=0):
            body = json.loads(req.data.decode("utf-8"))
            seen_payloads.append((body.get("reasoning"), timeout))
            if body.get("reasoning") == {"enabled": False}:
                raise _FakeHTTPError(400)
            return _FakeHTTPResp({"choices": [{"message": {"content": "نص تجريبي"}}]})

        with mock.patch.object(server.urllib.request, "urlopen", side_effect=fake_urlopen):
            res = server._ms_post_vision_completion(
                {"model": "google/gemini-4-carbon", "messages": []},
                "test-key",
                "Test",
                timeout=99,
            )
        self.assertEqual(res["choices"][0]["message"]["content"], "نص تجريبي")
        self.assertEqual(
            seen_payloads,
            [
                ({"enabled": False}, 99),
                ({"effort": "low", "exclude": True}, 99),
            ],
        )

    def test_auditor_empty_triggers_backup_auditor(self):
        calls = []

        def fake_transcribe(model, b64, key):
            return {"model": model, "text": f"نص من {model}", "seconds": 0.1, "cost": 0.001}

        def fake_audit(model, b64, a, b, key, text_c=""):
            calls.append(model)
            if len(calls) == 1:
                raise RuntimeError("أرجع المدقق ردًا فارغًا")
            return {"model": model, "text": "نص مدقق احتياطي", "notes": "", "seconds": 0.1, "cost": 0.001}

        with mock.patch.object(server, "_ms_transcribe_one", side_effect=fake_transcribe), \
             mock.patch.object(server, "_ms_audit_one", side_effect=fake_audit):
            out = server._ms_transcribe_folio_sync(
                pathlib.Path("/tmp/x.jpg"),
                "data:image/jpeg;base64,AA==",
                "k",
                "m1",
                "m2",
                "m3",
                "google/gemini-4-hydrogen",
            )
        self.assertEqual(calls, ["google/gemini-4-hydrogen", "google/gemini-4-argon"])
        self.assertTrue(out["auditor"].get("fallback"))
        self.assertEqual(out["auditor"].get("text"), "نص مدقق احتياطي")

    def test_transcribe_endpoint_does_not_block_event_loop(self):
        def slow_sync(*args, **kwargs):
            time.sleep(0.25)
            return {
                "primary": {"model": "m1", "text": "أ"},
                "checker": {"model": "m2", "text": "أ"},
                "auditor": {"model": "m3", "text": "أ", "notes": ""},
                "disputes": [],
                "agreement": 100.0,
                "agreements": {"r1_r2": 100.0},
            }

        async def run():
            ticks = 0

            async def ticker():
                nonlocal ticks
                for _ in range(5):
                    await asyncio.sleep(0.03)
                    ticks += 1

            fake_path = server.UPLOADS_BUCKET_DIR / "admin" / "_unit_test_folio.jpg"
            fake_path.parent.mkdir(parents=True, exist_ok=True)
            fake_path.write_bytes(b"\xff\xd8\xff\xd9")
            try:
                fake_req = mock.MagicMock()
                with mock.patch.object(server, "current_owner_id", return_value="admin"), \
                     mock.patch.object(server, "owner_openrouter_key", return_value="k"), \
                     mock.patch.object(server, "extract_text_from_file", return_value=("", True, "data:image/jpeg;base64,AA==")), \
                     mock.patch.object(server, "_ms_transcribe_folio_sync", side_effect=slow_sync):
                    res, _ = await asyncio.gather(
                        server.transcribe_manuscript_folio(fake_req, {"file_path": str(fake_path)}),
                        ticker(),
                    )
                return res, ticks
            finally:
                if fake_path.exists():
                    fake_path.unlink()

        res, ticks = asyncio.run(run())
        self.assertEqual(res["agreement"], 100.0)
        self.assertEqual(ticks, 5)

    def test_frontend_uses_parallel_folio_queue_and_immediate_save(self):
        js = (WEB_UI / "static" / "js" / "manuscripts.js").read_text(encoding="utf-8")
        self.assertIn("const concurrency = Math.min(2, queue.length);", js)
        self.assertIn("await msSaveNow();", js)
        self.assertIn("sc2.agree > sc.agree || (sc2.agree >= sc.agree - 3 && sc2.unread < sc.unread)", js)


if __name__ == "__main__":
    unittest.main()
