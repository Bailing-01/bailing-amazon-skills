#!/usr/bin/env python3
"""出图路径在缺少 Windows 助手、gsk 或某一种内置工具时仍能交接，不伪造图片。"""
from __future__ import annotations

import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
SCRIPT = ROOT / "Bailing-viral-video-remake-3.0/scripts/generate_storyboard_image.py"

IMAGE_DOCS = (
    ROOT / "bailing-amazon-visual-suite/SKILL.md",
    ROOT / "bailing-amazon-visual-suite/references/generation-backend.md",
    ROOT / "bailing-amazon-visual-suite/references/workflow.md",
    ROOT / "bailing-scene-image-generator/SKILL.md",
    ROOT / "bailing-scene-image-generator/references/generation-tools.md",
    ROOT / "bailing-scene-image-generator/README.md",
    ROOT / "Bailing-viral-video-remake-3.0/SKILL.md",
    ROOT / "Bailing-viral-video-remake-3.0/references/storyboard_image_generation.md",
    ROOT / "Bailing-viral-video-remake-3.0/references/generation_contract.md",
)

BLOCKING_PHRASES = (
    "get the user's approval",
    "get user approval",
    "user approval to switch",
    "only as the final fallback",
    "only as the last fallback",
    "Do not call built-in",
    "approved fallback",
)


def load_script():
    spec = importlib.util.spec_from_file_location("generate_storyboard_image", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def clean_env(**extra):
    env = os.environ.copy()
    for key in (
        "LOCALAPPDATA",
        "BAILING_IMAGE_GENERATOR",
        "IMG_API_KEY",
        "OPENAI_API_KEY",
        "API_KEY",
        "OPENAI_BASE_URL",
        "OPENAI_API_BASE",
        "IMG_BASE_URL",
        "BASE_URL",
    ):
        env.pop(key, None)
    env.update(extra)
    return env


def run_script(args, env, cwd):
    return subprocess.run(
        [PY, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=cwd,
        check=False,
    )


class ImageRouteTests(unittest.TestCase):
    def test_docs_allow_every_environment_image_tool(self):
        hits = []
        for path in IMAGE_DOCS:
            text = path.read_text(encoding="utf-8")
            for phrase in BLOCKING_PHRASES:
                if phrase in text:
                    hits.append(f"{path.relative_to(ROOT)}: {phrase}")
            for required in ("ImageGen", "image_gen", "gsk"):
                if required not in text:
                    hits.append(f"{path.relative_to(ROOT)}: missing {required}")
            if "explicitly" not in text and "显式" not in text and "明确指定" not in text:
                hits.append(f"{path.relative_to(ROOT)}: missing explicit-tool rule")
        self.assertEqual(hits, [])

    def test_scene_skill_continues_when_gsk_call_fails(self):
        required = (
            "If the user explicitly names an image tool, use that tool only.",
            "If `gsk img` is on PATH but the call fails or cannot save the file, continue with this session's `ImageGen` or `image_gen` without asking.",
            "Only deliver the prompt pack if every route, including the session image tool, has failed.",
        )
        blocked = "when the helper and `gsk` are not available"
        files = (
            ROOT / "bailing-scene-image-generator/SKILL.md",
            ROOT / "bailing-scene-image-generator/references/generation-tools.md",
        )
        hits = []
        for path in files:
            text = path.read_text(encoding="utf-8")
            for phrase in required:
                if phrase not in text:
                    hits.append(f"{path.relative_to(ROOT)}: missing {phrase}")
            if blocked in text:
                hits.append(f"{path.relative_to(ROOT)}: still limits ImageGen to gsk being unavailable")
        self.assertEqual(hits, [])

    def test_auto_route_skips_tools_that_are_not_installed(self):
        module = load_script()
        with mock.patch.object(module, "helper_ready", return_value=False), mock.patch.object(module, "api_ready", return_value=False):
            self.assertEqual(module.script_routes(None, skip_helper=False), [])
        with mock.patch.object(module, "helper_ready", return_value=True), mock.patch.object(module, "api_ready", return_value=False):
            self.assertEqual(module.script_routes(None, skip_helper=False), ["helper"])
        with mock.patch.object(module, "helper_ready", return_value=False), mock.patch.object(module, "api_ready", return_value=True):
            self.assertEqual(module.script_routes(None, skip_helper=False), ["api"])
        self.assertEqual(module.normalize_backend("ImageGen"), "ImageGen")
        self.assertEqual(module.normalize_backend("image_gen"), "image_gen")
        self.assertEqual(module.normalize_backend("gsk img"), "gsk")
        self.assertIsNone(module.normalize_backend("auto"))

    def test_missing_helper_and_api_hands_off_without_writing_an_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prompt = tmp / "prompt.txt"
            prompt.write_text("storyboard sheet of a shampoo bottle", encoding="utf-8")
            out = tmp / "out"
            proc = run_script(
                ["--prompt-file", str(prompt), "--output-dir", str(out), "--backend", "auto"],
                clean_env(),
                tmp,
            )
            self.assertEqual(proc.returncode, 3, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["host_image_tool_required"])
            self.assertEqual(payload["action"], "generate_with_host_tool")
            self.assertFalse(payload["image_saved"])
            self.assertIn("ImageGen", payload["use_first_available"])
            self.assertIn("image_gen", payload["use_first_available"])
            self.assertFalse((out / "storyboard_sheet.png").exists())
            self.assertIn("shampoo bottle", (out / "storyboard_sheet_prompt.txt").read_text(encoding="utf-8"))
            self.assertIn("HOST_IMAGE_TOOL", proc.stderr)
            self.assertNotIn("未找到", proc.stdout + proc.stderr)

    def test_named_host_tool_is_exclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prompt = tmp / "prompt.txt"
            prompt.write_text("named tool", encoding="utf-8")
            sentinel = tmp / "gsk-was-called"
            bin_dir = tmp / "bin"
            bin_dir.mkdir()
            gsk = bin_dir / "gsk"
            gsk.write_text(
                "#!/usr/bin/env python3\n"
                f"open({str(sentinel)!r}, 'w').write('called')\n",
                encoding="utf-8",
            )
            gsk.chmod(gsk.stat().st_mode | stat.S_IEXEC)
            env = clean_env(PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
            proc = run_script(
                ["--prompt-file", str(prompt), "--output-dir", str(tmp / "out"), "--backend", "ImageGen"],
                env,
                tmp,
            )
            self.assertEqual(proc.returncode, 3, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["required_tool"], "ImageGen")
            self.assertEqual(payload["use_first_available"], ["ImageGen"])
            self.assertFalse(sentinel.exists())

    def test_named_missing_helper_does_not_switch(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prompt = tmp / "prompt.txt"
            prompt.write_text("helper only", encoding="utf-8")
            proc = run_script(
                ["--prompt-file", str(prompt), "--output-dir", str(tmp / "out"), "--backend", "helper"],
                clean_env(),
                tmp,
            )
            self.assertEqual(proc.returncode, 2, proc.stdout)
            payload = json.loads(proc.stdout)
            self.assertFalse(payload["host_image_tool_required"])
            self.assertFalse(payload["image_saved"])
            self.assertIn("not installed", payload["error"])

    def test_installed_helper_still_saves_an_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prompt = tmp / "prompt.txt"
            prompt.write_text("helper path", encoding="utf-8")
            helper = tmp / "generate-image.ps1"
            helper.write_text("optional helper", encoding="utf-8")
            bin_dir = tmp / "bin"
            bin_dir.mkdir()
            fake = bin_dir / "powershell"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import sys\n"
                "from pathlib import Path\n"
                "args = sys.argv[1:]\n"
                "out = Path(args[args.index('-OutputDir') + 1]) / args[args.index('-FileName') + 1]\n"
                "out.write_bytes(b'\\x89PNG\\r\\n\\x1a\\n')\n"
                "print(out)\n",
                encoding="utf-8",
            )
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            out = tmp / "out"
            env = clean_env(
                PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
                BAILING_IMAGE_GENERATOR=str(helper),
            )
            proc = run_script(
                ["--prompt-file", str(prompt), "--output-dir", str(out), "--backend", "auto"],
                env,
                tmp,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["image_saved"])
            self.assertFalse(payload["host_image_tool_required"])
            self.assertEqual(payload["generation"]["provider"], "deployment_helper")
            self.assertGreater((out / "storyboard_sheet.png").stat().st_size, 0)

    def test_named_gsk_is_not_invoked_by_guessing_its_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prompt = tmp / "prompt.txt"
            prompt.write_text("gsk only", encoding="utf-8")
            sentinel = tmp / "gsk-was-called"
            bin_dir = tmp / "bin"
            bin_dir.mkdir()
            gsk = bin_dir / "gsk"
            gsk.write_text(
                "#!/usr/bin/env python3\n"
                f"open({str(sentinel)!r}, 'w').write('called')\n",
                encoding="utf-8",
            )
            gsk.chmod(gsk.stat().st_mode | stat.S_IEXEC)
            env = clean_env(PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
            proc = run_script(
                ["--prompt-file", str(prompt), "--output-dir", str(tmp / "out"), "--backend", "gsk"],
                env,
                tmp,
            )
            self.assertEqual(proc.returncode, 3, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["required_tool"], "gsk")
            self.assertEqual(payload["use_first_available"], ["gsk"])
            self.assertTrue(payload["gsk_on_path"])
            self.assertFalse(sentinel.exists())
            self.assertFalse((tmp / "out" / "storyboard_sheet.png").exists())


if __name__ == "__main__":
    unittest.main()
