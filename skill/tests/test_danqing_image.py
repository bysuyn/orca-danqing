"""Offline tests for danqing_image.py and cli_run.py.

No network calls, no real image generation, no quota use.
Run (from the skill/ directory): python -m unittest discover -s tests -v
"""
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
import uuid
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import danqing_image as dq  # noqa: E402


def fake_png(width=1024, height=1024):
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = (
        struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">II", width, height)
        + b"\x08\x06\x00\x00\x00"
        + b"\x00\x00\x00\x00"
    )
    return sig + ihdr


class SizeTests(unittest.TestCase):
    def test_final_six_options_and_order(self):
        self.assertEqual(dq.SIZE_ORDER, ("auto", "1:1", "3:4", "4:3", "16:9", "9:16"))
        for option in dq.SIZE_ORDER:
            self.assertEqual(dq.normalize_size(option), option)
        self.assertEqual(dq.size_to_pixel("auto"), "auto")
        self.assertEqual(dq.size_to_pixel("1:1"), "1024x1024")
        self.assertEqual(dq.size_to_pixel("3:4"), "960x1280")
        self.assertEqual(dq.size_to_pixel("4:3"), "1280x960")
        self.assertEqual(dq.size_to_pixel("16:9"), "1536x864")
        self.assertEqual(dq.size_to_pixel("9:16"), "864x1536")

    def test_pixel_aliases_and_unicode(self):
        self.assertEqual(dq.normalize_size("1024x1024"), "1:1")
        self.assertEqual(dq.normalize_size("960X1280"), "3:4")
        self.assertEqual(dq.normalize_size("960×1280"), "3:4")
        self.assertEqual(dq.normalize_size("1280*960"), "4:3")
        self.assertEqual(dq.normalize_size(" 16 : 9 "), "16:9")
        self.assertEqual(dq.normalize_size("864x1536"), "9:16")
        self.assertEqual(dq.normalize_size("AUTO"), "auto")

    def test_unsupported_sizes_are_rejected(self):
        for value in ("3:2", "2:3", "1536x1024", "1024x1536", "2048x2048", "3840x2160", "1:2"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    dq.normalize_size(value)


class PromptTests(unittest.TestCase):
    def test_compose_prefix_refs_ratio_prompt_order(self):
        refs = [str(Path(tempfile.gettempdir()) / "a.png"), str(Path(tempfile.gettempdir()) / "b.png")]
        text = dq.compose_antigravity_prompt("一只绿毛小狐狸", refs, "3:4")
        self.assertTrue(text.startswith(dq.PROMPT_PREFIX))
        self.assertIn("Use these reference image files as input:", text)
        self.assertEqual(text.count('"'), 4)
        self.assertIn("Use a 3:4 aspect ratio.", text)
        self.assertTrue(text.endswith("一只绿毛小狐狸"))
        self.assertLess(text.index("reference image"), text.index("aspect ratio"))
        self.assertLess(text.index("aspect ratio"), text.index("一只绿毛小狐狸"))

    def test_auto_omits_ratio_and_text_only_omits_refs(self):
        text = dq.compose_antigravity_prompt("cat", [], "auto")
        self.assertEqual(text, dq.PROMPT_PREFIX + " cat")
        self.assertNotIn("aspect ratio", text)
        self.assertNotIn("reference image", text)

    def test_prompt_limit_checks_happen_before_agy_probe(self):
        with self.assertRaises(dq.GenError) as too_long:
            dq.generate_antigravity("x" * 15001, [], "auto")
        self.assertEqual(too_long.exception.code, "too-long")
        with self.assertRaises(dq.GenError) as too_many:
            dq.generate_antigravity("ok", ["a", "b", "c", "d"], "auto")
        self.assertEqual(too_many.exception.code, "too-many-refs")
        with self.assertRaises(dq.GenError) as empty:
            dq.generate_antigravity("   ", [], "auto")
        self.assertEqual(empty.exception.code, "empty-prompt")


class NdjsonTests(unittest.TestCase):
    def test_parse_ids_and_nested_error_text(self):
        cid = str(uuid.uuid4())
        sub = str(uuid.uuid4())
        stdout = "\n".join(
            [
                "not json",
                json.dumps({"conversation_id": cid}),
                json.dumps(
                    {
                        "result": {
                            "status": "SUCCESS",
                            "conversation_id": cid,
                            "response": "HTTP 429 RESOURCE_EXHAUSTED quota",
                        }
                    }
                ),
                json.dumps({"step_update": {"subagent_info": {"subagents": [{"conversation_id": sub}]}}}),
                json.dumps({"event": "error", "message": "boom"}),
            ]
        )
        self.assertEqual(dq.parse_ids(stdout), [cid, sub])
        error_text = dq.collect_error_text(stdout, "stderr text")
        self.assertIn("RESOURCE_EXHAUSTED", error_text)
        self.assertIn("boom", error_text)
        self.assertIn("stderr text", error_text)
        self.assertTrue(dq.QUOTA_RE.search("HTTP 429 RESOURCE_EXHAUSTED quota"))
        self.assertTrue(dq.QUOTA_RE.search("usage limit reached"))
        self.assertTrue(dq.AUTH_RE.search("401 Unauthorized"))
        self.assertTrue(dq.AUTH_RE.search("not signed in"))
        self.assertFalse(dq.QUOTA_RE.search("all good"))

    def test_pick_newest_image_and_filters(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cid = str(uuid.uuid4())
            folder = root / cid
            folder.mkdir(parents=True)
            now = time.time()
            old = folder / "old.png"
            old.write_bytes(fake_png())
            os.utime(old, (now - 100, now - 100))
            hidden = folder / ".hidden" / "hidden.png"
            hidden.parent.mkdir()
            hidden.write_bytes(fake_png())
            big = folder / "big.png"
            big.write_bytes(b"x" * (10 * 1024 * 1024 + 1))
            newest = folder / "nested" / "newest.webp"
            newest.parent.mkdir()
            newest.write_bytes(b"RIFF0000WEBP")
            os.utime(newest, (now, now))
            picked = dq.pick_image(root, [cid], int(now * 1000))
            self.assertEqual(picked, newest)
            self.assertIsNone(dq.pick_image(root, [str(uuid.uuid4())], int(now * 1000)))


class AntigravityTests(unittest.TestCase):
    def _setup_home(self, td):
        home = Path(td) / "home"
        brain = home / ".gemini" / "antigravity-cli" / "brain"
        conv = home / ".gemini" / "antigravity-cli" / "conversations"
        brain.mkdir(parents=True)
        conv.mkdir(parents=True)
        existing = str(uuid.uuid4())
        (brain / existing).mkdir()
        (conv / (existing + ".db")).write_bytes(b"old")
        fake_agy = home / "agy.exe"
        fake_agy.write_bytes(b"")
        return home, brain, conv, existing, fake_agy

    def test_generate_parses_saves_and_cleans_only_new_sessions(self):
        with tempfile.TemporaryDirectory() as td:
            home, brain, conv, existing, fake_agy = self._setup_home(td)
            new_id = str(uuid.uuid4())
            sub_id = str(uuid.uuid4())
            captured = {}

            def fake_run(exe, text, timeout, print_timeout, cwd):
                captured["text"] = text
                captured["cwd"] = cwd
                folder = brain / new_id
                folder.mkdir()
                (folder / "generated.png").write_bytes(fake_png(960, 1280))
                (conv / (new_id + ".db")).write_bytes(b"new")
                stdout = "\n".join(
                    [
                        json.dumps({"conversation_id": new_id}),
                        json.dumps(
                            {
                                "step_update": {
                                    "subagent_info": {"subagents": [{"conversation_id": sub_id}]}
                                }
                            }
                        ),
                    ]
                )
                return subprocess.CompletedProcess([], 0, stdout.encode(), b"")

            with mock.patch.object(dq.Path, "home", return_value=home), mock.patch.object(
                dq, "find_agy", return_value=str(fake_agy)
            ), mock.patch.object(dq, "_run_agy", side_effect=fake_run):
                result = dq.generate_antigravity("画一只绿毛狐狸", [], "3:4")

            self.assertEqual(result["image"], fake_png(960, 1280))
            self.assertEqual(result["ext"], ".png")
            self.assertEqual(result["conversation_id"], new_id)
            self.assertIn("Use a 3:4 aspect ratio.", captured["text"])
            self.assertEqual(dq.image_info(result["image"]), ("png", 960, 1280))
            self.assertFalse((brain / new_id).exists())
            self.assertFalse((conv / (new_id + ".db")).exists())
            self.assertTrue((brain / existing).exists())
            self.assertTrue((conv / (existing + ".db")).exists())
            self.assertFalse(Path(captured["cwd"]).exists())

    def test_nested_429_maps_to_usage_limit_and_cleans(self):
        with tempfile.TemporaryDirectory() as td:
            home, brain, conv, _, fake_agy = self._setup_home(td)
            new_id = str(uuid.uuid4())

            def fake_run(exe, text, timeout, print_timeout, cwd):
                (brain / new_id).mkdir()
                stdout = json.dumps(
                    {
                        "conversation_id": new_id,
                        "result": {
                            "status": "SUCCESS",
                            "conversation_id": new_id,
                            "response": "HTTP 429 RESOURCE_EXHAUSTED quota",
                        },
                    }
                )
                return subprocess.CompletedProcess([], 0, stdout.encode(), b"")

            with mock.patch.object(dq.Path, "home", return_value=home), mock.patch.object(
                dq, "find_agy", return_value=str(fake_agy)
            ), mock.patch.object(dq, "_run_agy", side_effect=fake_run):
                with self.assertRaises(dq.GenError) as caught:
                    dq.generate_antigravity("画一只猫", [], "auto")
            self.assertEqual(caught.exception.code, "usage-limit")
            self.assertIn("429", caught.exception.message)
            self.assertFalse((brain / new_id).exists())

    def test_keep_conversation_retains_new_session(self):
        with tempfile.TemporaryDirectory() as td:
            home, brain, _, _, fake_agy = self._setup_home(td)
            new_id = str(uuid.uuid4())

            def fake_run(exe, text, timeout, print_timeout, cwd):
                folder = brain / new_id
                folder.mkdir()
                (folder / "out.png").write_bytes(fake_png())
                stdout = json.dumps({"conversation_id": new_id})
                return subprocess.CompletedProcess([], 0, stdout.encode(), b"")

            with mock.patch.object(dq.Path, "home", return_value=home), mock.patch.object(
                dq, "find_agy", return_value=str(fake_agy)
            ), mock.patch.object(dq, "_run_agy", side_effect=fake_run):
                dq.generate_antigravity("画一只猫", [], "auto", keep_conversation=True)
            self.assertTrue((brain / new_id).exists())


class OutputTests(unittest.TestCase):
    def test_write_output_dir_file_exists_and_env(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            png = fake_png(1280, 960)
            path, info = dq.write_output(png, str(root / "out"))
            self.assertEqual(path.parent, root / "out")
            self.assertTrue(path.name.startswith("danqing-"))
            self.assertTrue(path.name.endswith(".png"))
            self.assertEqual(info, ("png", 1280, 960))

            explicit = root / "nested" / "edit.png"
            path2, _ = dq.write_output(png, str(explicit))
            self.assertEqual(path2, explicit)
            self.assertEqual(explicit.read_bytes(), png)
            with self.assertRaises(dq.GenError) as exists:
                dq.write_output(png, str(explicit))
            self.assertEqual(exists.exception.code, "output-exists")

            dq.write_output(b"changed", str(explicit), force=True)
            self.assertEqual(explicit.read_bytes(), b"changed")

            env_dir = root / "envout"
            with mock.patch.dict(os.environ, {"DANQING_OUT_DIR": str(env_dir)}):
                path4, info4 = dq.write_output(png)
            self.assertEqual(path4.parent, env_dir)
            self.assertEqual(info4, ("png", 1280, 960))

    def test_image_info_detects_png_jpeg_webp(self):
        self.assertEqual(dq.image_info(fake_png(16, 32)), ("png", 16, 32))
        jpeg = b"\xff\xd8" + b"\xff\xc0" + struct.pack(">H", 17) + b"\x08" + struct.pack(">HH", 24, 48) + b"\x01" * 8
        self.assertEqual(dq.image_info(jpeg), ("jpeg", 48, 24))
        self.assertEqual(dq.image_info(b"RIFF0000WEBPxxxx"), ("webp", None, None))
        self.assertEqual(dq.image_info(b"plain"), (None, None, None))


class OpenAiTests(unittest.TestCase):
    def test_error_helpers(self):
        rejected = (
            "openai.NotFoundError: Error code: 404 - "
            "{'error': {'code': 'model_not_found', 'message': 'model gpt-image-2.6-sunburst does not exist'}}"
        )
        self.assertTrue(dq.model_rejected(rejected, "gpt-image-2.6-sunburst"))
        self.assertFalse(
            dq.model_rejected(
                "openai.BadRequestError: Error code: 400 - size must be one of 1024x1024",
                "gpt-image-2.6-sunburst",
            )
        )
        unavailable = (
            "openai.InternalServerError: Error code: 503 - "
            "{'error': {'message': 'No available compatible accounts'}}"
        )
        self.assertTrue(dq.service_unavailable(unavailable))
        self.assertFalse(dq.service_unavailable("openai.InternalServerError: Error code: 503 - overloaded"))
        self.assertIn("中转暂无可用账号", dq.map_openai_error(unavailable).message)
        self.assertIn("限流或额度不足", dq.map_openai_error("openai.RateLimitError: Error code: 429 - quota").message)
        self.assertIn("认证失败", dq.map_openai_error("openai.AuthenticationError: Error code: 401 - bad key").message)
        self.assertIn("拒绝了请求", dq.map_openai_error("openai.PermissionDeniedError: Error code: 403 - no").message)

    def test_auto_model_falls_back_only_on_explicit_model_rejection(self):
        png = fake_png(960, 1280)
        calls = []

        def fake_cli(cli, wrapper, model, subcmd, prompt_path, pixel_size, refs, out_file, timeout, base, key):
            calls.append((model, subcmd, pixel_size, base, key))
            if model == "gpt-image-2.6-sunburst":
                return subprocess.CompletedProcess(
                    [],
                    1,
                    b"",
                    b"openai.NotFoundError: Error code: 404 - {'error': {'code': 'model_not_found', 'message': 'model gpt-image-2.6-sunburst does not exist'}}",
                )
            out_file.write_bytes(png)
            return subprocess.CompletedProcess([], 0, b"", b"")

        with mock.patch.object(
            dq,
            "_get_config",
            side_effect=lambda name: "https://relay.example/v1" if name == "OPENAI_BASE_URL" else "test-key",
        ), mock.patch.object(dq, "find_imagegen_cli", return_value="fake/image_gen.py"), mock.patch.object(
            dq, "discover_openai_models", return_value=["gpt-image-2.5-sunburst", "gpt-image-2.6-sunburst"]
        ), mock.patch.object(dq, "_run_openai_cli", side_effect=fake_cli):
            result = dq.generate_openai("画一只狐狸", [], "3:4", model="auto")

        self.assertEqual(result["model"], "gpt-image-2.5-sunburst")
        self.assertTrue(result["fallback"])
        self.assertIn("已自动改用 gpt-image-2.5-sunburst 生成。", result["notice"])
        self.assertEqual(result["image"], png)
        self.assertEqual(calls[0][0], "gpt-image-2.6-sunburst")
        self.assertEqual(calls[0][1], "generate")
        self.assertEqual(calls[0][2], "960x1280")
        self.assertEqual(calls[0][3:], ("https://relay.example/v1", "test-key"))
        self.assertEqual(calls[1][0], "gpt-image-2.5-sunburst")

    def test_manual_model_does_not_fall_back(self):
        def fake_cli(cli, wrapper, model, subcmd, prompt_path, pixel_size, refs, out_file, timeout, base, key):
            self.assertEqual(model, "gpt-image-2.6-sunburst")
            return subprocess.CompletedProcess(
                [],
                1,
                b"",
                b"openai.NotFoundError: Error code: 404 - {'error': {'code': 'model_not_found', 'message': 'model gpt-image-2.6-sunburst does not exist'}}",
            )

        with mock.patch.object(
            dq,
            "_get_config",
            side_effect=lambda name: "https://relay.example/v1" if name == "OPENAI_BASE_URL" else "test-key",
        ), mock.patch.object(dq, "find_imagegen_cli", return_value="fake/image_gen.py"), mock.patch.object(
            dq, "_run_openai_cli", side_effect=fake_cli
        ) as mocked:
            with self.assertRaises(dq.GenError) as caught:
                dq.generate_openai("画一只狐狸", [], "1:1", model="gpt-image-2.6-sunburst")
        self.assertEqual(caught.exception.code, "openai-failed")
        self.assertIn("未找到请求的资源", caught.exception.message)
        self.assertEqual(mocked.call_count, 1)

    def test_503_maps_to_service_unavailable(self):
        def fake_cli(cli, wrapper, model, subcmd, prompt_path, pixel_size, refs, out_file, timeout, base, key):
            return subprocess.CompletedProcess(
                [],
                1,
                b"",
                b"openai.InternalServerError: Error code: 503 - {'error': {'message': 'No available compatible accounts'}}",
            )

        with mock.patch.object(
            dq,
            "_get_config",
            side_effect=lambda name: "https://relay.example/v1" if name == "OPENAI_BASE_URL" else "test-key",
        ), mock.patch.object(dq, "find_imagegen_cli", return_value="fake/image_gen.py"), mock.patch.object(
            dq, "discover_openai_models", return_value=["gpt-image-2.5-sunburst"]
        ), mock.patch.object(dq, "_run_openai_cli", side_effect=fake_cli):
            with self.assertRaises(dq.GenError) as caught:
                dq.generate_openai("画一只狐狸", [], "16:9", model="auto")
        self.assertEqual(caught.exception.code, "service-unavailable")
        self.assertIn("中转暂无可用账号", caught.exception.message)


class MainTests(unittest.TestCase):
    def test_dry_run_shows_routes_without_calling_agy(self):
        buf = io.StringIO()
        with mock.patch.object(dq, "find_agy", return_value=None), mock.patch.object(
            dq, "find_imagegen_cli", return_value=None
        ), mock.patch.object(dq, "_run_agy", side_effect=AssertionError("must not run")), redirect_stdout(buf):
            code = dq.main(["--dry-run", "--prompt", "测试画面", "--size", "16:9", "--json"])
        self.assertEqual(code, 0)
        plan = json.loads(buf.getvalue())
        self.assertTrue(plan["dry_run"])
        self.assertEqual(plan["size"], "16:9")
        self.assertEqual(plan["pixel_size"], "1536x864")
        self.assertEqual([route["provider"] for route in plan["routes"]], ["antigravity", "openai"])
        self.assertIn("Use a 16:9 aspect ratio.", plan["routes"][0]["prompt_text"])
        self.assertTrue(plan["routes"][0]["prompt_text"].endswith("测试画面"))

    def test_invalid_size_exits_2(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = dq.main(["--dry-run", "--prompt", "x", "--size", "2:3", "--json"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(buf.getvalue())["error"], "invalid-size")

    def test_auto_falls_back_to_openai_after_antigravity_429(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "home"
            brain = home / ".gemini" / "antigravity-cli" / "brain"
            conv = home / ".gemini" / "antigravity-cli" / "conversations"
            brain.mkdir(parents=True)
            conv.mkdir(parents=True)
            fake_agy = home / "agy.exe"
            fake_agy.write_bytes(b"")
            cid = str(uuid.uuid4())
            png = fake_png(864, 1536)

            def fake_run(exe, text, timeout, print_timeout, cwd):
                (brain / cid).mkdir()
                stdout = json.dumps(
                    {
                        "conversation_id": cid,
                        "result": {
                            "status": "SUCCESS",
                            "conversation_id": cid,
                            "response": "HTTP 429 RESOURCE_EXHAUSTED quota",
                        },
                    }
                )
                return subprocess.CompletedProcess([], 0, stdout.encode(), b"")

            def fake_openai(cli, wrapper, model, subcmd, prompt_path, pixel_size, refs, out_file, timeout, base, key):
                out_file.write_bytes(png)
                return subprocess.CompletedProcess([], 0, b"", b"")

            out_path = Path(td) / "result.png"
            argv = ["--prompt", "绿毛狐狸", "--size", "9:16", "--out", str(out_path), "--json"]
            stdout = io.StringIO()
            stderr = io.StringIO()
            with mock.patch.object(dq.Path, "home", return_value=home), mock.patch.object(
                dq, "find_agy", return_value=str(fake_agy)
            ), mock.patch.object(
                dq, "check_antigravity_availability", return_value={"available": True, "reason": None}
            ), mock.patch.object(dq, "_run_agy", side_effect=fake_run), mock.patch.object(
                dq,
                "_get_config",
                side_effect=lambda name: "https://relay.example/v1" if name == "OPENAI_BASE_URL" else "test-key",
            ), mock.patch.object(dq, "find_imagegen_cli", return_value="fake/image_gen.py"), mock.patch.object(
                dq, "discover_openai_models", return_value=["gpt-image-2.5-sunburst"]
            ), mock.patch.object(
                dq, "_run_openai_cli", side_effect=fake_openai
            ), mock.patch.dict(
                os.environ, {"DANQING_PROVIDER": "auto", "DANQING_MODEL": ""}, clear=False
            ), redirect_stdout(stdout), redirect_stderr(stderr):
                code = dq.main(argv)

            self.assertEqual(code, 0, stderr.getvalue())
            payload = json.loads(stdout.getvalue().strip().splitlines()[-1])
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["provider"], "openai")
            self.assertEqual(payload["model"], "gpt-image-2.5-sunburst")
            self.assertEqual(payload["size"], "9:16")
            self.assertEqual(payload["pixel_size"], "864x1536")
            self.assertIn("Antigravity 生成失败", payload["notice"])
            self.assertIn("429", payload["notice"])
            self.assertEqual(payload["width"], 864)
            self.assertEqual(payload["height"], 1536)
            self.assertEqual(out_path.read_bytes(), png)
            self.assertFalse((brain / cid).exists())

    def test_auto_reports_both_failures_when_fallback_also_fails(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "home"
            (home / ".gemini" / "antigravity-cli" / "brain").mkdir(parents=True)
            (home / ".gemini" / "antigravity-cli" / "conversations").mkdir(parents=True)
            fake_agy = home / "agy.exe"
            fake_agy.write_bytes(b"")

            def fake_run(exe, text, timeout, print_timeout, cwd):
                return subprocess.CompletedProcess([], 0, b"", b"")

            def fake_openai(cli, wrapper, model, subcmd, prompt_path, pixel_size, refs, out_file, timeout, base, key):
                return subprocess.CompletedProcess([], 1, b"", b"openai.InternalServerError: Error code: 503 - No available compatible accounts")

            stdout = io.StringIO()
            stderr = io.StringIO()
            with mock.patch.object(dq.Path, "home", return_value=home), mock.patch.object(
                dq, "find_agy", return_value=str(fake_agy)
            ), mock.patch.object(
                dq, "check_antigravity_availability", return_value={"available": True, "reason": None}
            ), mock.patch.object(dq, "_run_agy", side_effect=fake_run), mock.patch.object(
                dq,
                "_get_config",
                side_effect=lambda name: "https://relay.example/v1" if name == "OPENAI_BASE_URL" else "test-key",
            ), mock.patch.object(dq, "find_imagegen_cli", return_value="fake/image_gen.py"), mock.patch.object(
                dq, "discover_openai_models", return_value=["gpt-image-2.5-sunburst"]
            ), mock.patch.object(
                dq, "_run_openai_cli", side_effect=fake_openai
            ), mock.patch.dict(
                os.environ, {"DANQING_PROVIDER": "auto", "DANQING_MODEL": ""}, clear=False
            ), redirect_stdout(stdout), redirect_stderr(stderr):
                code = dq.main(["--prompt", "x", "--size", "auto", "--out", str(Path(td) / "out.png"), "--json"])
            self.assertEqual(code, 1)
            payload = json.loads(stdout.getvalue())
            self.assertFalse(payload["ok"])
            self.assertEqual(payload["error"], "all-failed")
            self.assertIn("Antigravity", payload["message"])
            self.assertIn("OpenAI 中转", payload["message"])
            self.assertEqual(len(payload["attempts"]), 2)


class CliRunWrapperTests(unittest.TestCase):
    def test_wrapper_allows_flexible_sizes_for_relay_models(self):
        wrapper = SCRIPTS / "cli_run.py"
        fake_cli_source = textwrap.dedent(
            """\
            ALLOWED_LEGACY_SIZES = {"auto", "1024x1024", "1536x1024", "1024x1536"}

            def _validate_gpt_image_2_size(size):
                if size == "auto":
                    return
                width, height = (int(v) for v in size.split("x"))
                if width % 16 or height % 16:
                    raise SystemExit("bad multiple")
                if max(width, height) > 3840:
                    raise SystemExit("too big")
                if max(width, height) / min(width, height) > 3:
                    raise SystemExit("bad ratio")

            def _validate_size(size, model):
                if model == "gpt-image-2":
                    _validate_gpt_image_2_size(size)
                    return
                if size not in ALLOWED_LEGACY_SIZES:
                    raise SystemExit("legacy rejected")

            def main():
                import sys
                model = sys.argv[sys.argv.index("--model") + 1]
                size = sys.argv[sys.argv.index("--size") + 1]
                _validate_size(size, model)
                print("OK", model, size)
            """
        )
        with tempfile.TemporaryDirectory() as td:
            fake_cli = Path(td) / "image_gen.py"
            fake_cli.write_text(fake_cli_source, encoding="utf-8")

            def run(model, size):
                return subprocess.run(
                    [sys.executable, str(wrapper), str(fake_cli), "--model", model, "--size", size],
                    capture_output=True,
                    text=True,
                )

            for model, size in (
                ("gpt-image-2.5-sunburst", "960x1280"),
                ("gpt-image-2.6-sunburst", "1536x864"),
                ("gpt-image-2.5", "1280x960"),
                ("gpt-image-2.6-flare", "864x1536"),
                ("gpt-image-2.5-sunburst", "1024x1024"),
                ("gpt-image-2.5-sunburst", "auto"),
            ):
                with self.subTest(model=model, size=size):
                    result = run(model, size)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("OK", result.stdout)

            invalid = run("gpt-image-2.5-sunburst", "1537x864")
            self.assertNotEqual(invalid.returncode, 0)
            self.assertIn("bad multiple", invalid.stderr)

            legacy = run("gpt-image-1.5", "960x1280")
            self.assertNotEqual(legacy.returncode, 0)
            self.assertIn("legacy rejected", legacy.stderr)


if __name__ == "__main__":
    unittest.main()
