"""Tests for the Claude Code plugin helpers (launcher and SessionStart hook)."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
EXAMPLE_PROJECT = BASE / "examples" / "decision-model"


def hook(project_dir):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project_dir)}
    return subprocess.run([sys.executable, str(BASE / "scripts" / "session_start.py")], env=env,
                          capture_output=True, text=True, encoding="utf-8")


class TestPlugin(unittest.TestCase):
    def test_manifests_are_consistent(self):
        plugin = json.loads((BASE / ".claude-plugin" / "plugin.json").read_text())
        market = json.loads((BASE / ".claude-plugin" / "marketplace.json").read_text())
        self.assertEqual([p["name"] for p in market["plugins"]], [plugin["name"]])
        hooks = json.loads((BASE / "hooks" / "hooks.json").read_text())
        self.assertIn("SessionStart", hooks["hooks"])
        for skill in (BASE / "skills").iterdir():
            text = (skill / "SKILL.md").read_text()
            self.assertTrue(text.startswith("---\n") and "\ndescription:" in text, skill)

    def test_session_hook_reports_records(self):
        result = hook(EXAMPLE_PROJECT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("4 records", result.stdout)
        self.assertIn("Indexing: none", result.stdout)

    def test_session_hook_silent_without_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = hook(tmp)
            self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_launcher_finds_root(self):
        result = subprocess.run([str(BASE / "scripts" / "oer"), "validate"], cwd=EXAMPLE_PROJECT,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("4 records", result.stdout)


if __name__ == "__main__":
    unittest.main()
