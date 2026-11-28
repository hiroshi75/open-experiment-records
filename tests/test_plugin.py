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
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project_dir), "OER_SESSION_SUMMARY": "1"}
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

    def test_summary_is_bounded_and_does_not_emit_titles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "experiment-records"
            root.mkdir()
            (root / "manifest.json").write_text(json.dumps({"record_files": ["records.jsonl"]}))
            (root / "records.jsonl").write_text(
                json.dumps({"kind": "experiment", "title": "SENSITIVE TITLE", "status": "failed"}) + "\n"
                + '{"kind":"run","title":"' + "x" * (2 * 1024 * 1024) + '"}\n')
            result = hook(tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Partial scan", result.stdout)
            self.assertNotIn("SENSITIVE TITLE", result.stdout)
            self.assertIn("at least 1 records", result.stdout)

    def test_launcher_finds_root(self):
        result = subprocess.run([str(BASE / "scripts" / "oer"), "validate"], cwd=EXAMPLE_PROJECT,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("4 records", result.stdout)


if __name__ == "__main__":
    unittest.main()
