import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
CLI = BASE / "tools" / "records.py"
EXAMPLE = BASE / "examples" / "decision-model" / "experiment-records"


def cli(root, *args, input=None):
    return subprocess.run(
        [sys.executable, str(CLI), "--root", str(root), *args],
        input=input, text=True, capture_output=True, encoding="utf-8")


class TestRecords(unittest.TestCase):
    def test_examples(self):
        result = cli(EXAMPLE, "validate")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("4 records", result.stdout)
        result = cli(EXAMPLE, "search", "contrastive", "--outcome", "negative")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 2)
        result = cli(EXAMPLE, "search", "--status", "failed")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["failure_type"], "resource")

    def test_roundtrip_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "experiment-records"
            result = cli(root, "init", "--title", "Local test")
            self.assertEqual(result.returncode, 0, result.stderr)
            record = {"kind": "experiment", "title": "Test α・実験", "summary": "No gain",
                      "status": "completed", "outcome": "negative"}
            result = cli(root, "append", "-", input=json.dumps(record, ensure_ascii=False))
            self.assertEqual(result.returncode, 0, result.stderr)
            record_id = result.stdout.strip()
            result = cli(root, "show", record_id)
            self.assertEqual(result.returncode, 0, result.stderr)
            saved = json.loads(result.stdout)
            self.assertEqual(saved["title"], "Test α・実験")
            self.assertEqual(cli(root, "validate").returncode, 0)
            self.assertNotEqual(cli(root, "append", "-", input=json.dumps(saved)).returncode, 0)
            record["status"] = "failed"  # Failed execution is not a negative outcome.
            self.assertNotEqual(cli(root, "append", "-", input=json.dumps(record)).returncode, 0)
            self.assertNotEqual(cli(root, "init", "--title", "Overwrite").returncode, 0)

    def test_finding_and_run_require_evidence_or_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(cli(root, "init", "--title", "Test").returncode, 0)
            for record in [
                {"kind": "finding", "title": "Unsupported", "summary": "No evidence"},
                {"kind": "run", "title": "No parent", "summary": "Executed", "status": "completed"},
            ]:
                self.assertNotEqual(cli(root, "append", "-", input=json.dumps(record)).returncode, 0)

    def test_path_traversal_is_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(cli(root, "init", "--title", "Test").returncode, 0)
            path = root / "manifest.json"
            manifest = json.loads(path.read_text())
            manifest["record_files"] = ["records/../outside.jsonl"]
            path.write_text(json.dumps(manifest))
            self.assertNotEqual(cli(root, "validate").returncode, 0)


if __name__ == "__main__":
    unittest.main()
