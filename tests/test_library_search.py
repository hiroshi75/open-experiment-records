"""Library entry points and assessment-aware / table search."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid

BASE = Path(__file__).resolve().parents[1]
CLI = BASE / "tools" / "records.py"
spec = importlib.util.spec_from_file_location("records", CLI)
records = importlib.util.module_from_spec(spec)
spec.loader.exec_module(records)


def cli(root, *args):
    return subprocess.run([sys.executable, str(CLI), "--root", str(root), *args], text=True,
                          capture_output=True, encoding="utf-8")


class TestLibraryAndSearch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "experiment-records"
        self.assertEqual(cli(self.root, "init", "--title", "lib").returncode, 0)

    def tearDown(self):
        self.tmp.cleanup()

    def test_append_record_and_load(self):
        stable = str(uuid.uuid5(uuid.NAMESPACE_URL, "example:exp-1"))
        rec = {"id": stable, "kind": "experiment", "title": "E1", "summary": "s", "status": "completed",
               "created_at": "2026-01-01T00:00:00Z"}
        before = dict(rec)
        self.assertEqual(records.append_record(self.root, record=rec, if_absent=True), stable)
        self.assertEqual(rec, before)  # caller-owned input is unchanged
        self.assertEqual(records.append_record(self.root, rec, if_absent=True), stable)   # idempotent retry
        with self.assertRaises(ValueError):
            records.append_record(self.root, {**rec, "summary": "changed"}, if_absent=True)
        with self.assertRaises(ValueError):
            records.append_record(self.root, rec)                                          # plain duplicate
        fix = records.append_record(self.root, {"kind": "experiment", "title": "E1 fixed", "summary": "s2",
                                                "status": "completed",
                                                "links": [{"relation": "supersedes", "target": stable}]})
        self.assertEqual(len(records.load_records(self.root)), 2)
        self.assertEqual([r["id"] for r in records.load_records(self.root, current=True)], [fix])
        self.assertEqual(cli(self.root, "validate").returncode, 0)

    def test_api_rejects_nonobject_and_validated_load_rejects_duplicates(self):
        with self.assertRaises(ValueError):
            records.append_record(self.root, [("kind", "experiment")])
        records.append_record(self.root, {"kind": "experiment", "title": "Test", "summary": "s",
                                          "status": "completed"})
        path = self.root / "records/0001.jsonl"
        line = path.read_text(encoding="utf-8")
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line)
        with self.assertRaisesRegex(ValueError, "Duplicate record ID"):
            records.load_records(self.root, current=True, validate=True)

    def test_conflicting_assessments_and_failed_targets(self):
        exp = records.append_record(self.root, {"kind": "experiment", "title": "conflict\n\x1b[31m" + "x" * 200,
                                                "summary": "s", "status": "completed", "outcome": "positive"})
        failed = records.append_record(self.root, {"kind": "experiment", "title": "failed",
                                                   "summary": "s", "status": "failed"})
        for target, outcome in [(exp, "negative"), (exp, "inconclusive"), (failed, "negative")]:
            records.append_record(self.root, {"kind": "finding", "title": "judgment", "outcome": outcome,
                                              "summary": "s", "links": [
                                                  {"relation": "assesses", "target": target},
                                                  {"relation": "supported_by", "target": target}]})
        result = cli(self.root, "search", "--kind", "experiment", "--outcome", "negative",
                     "--assessed", "--current", "--format", "table")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 1)
        self.assertIn(exp, result.stdout)
        self.assertNotIn(failed, result.stdout)
        self.assertIn("own=positive", result.stdout)
        self.assertIn("assessed=inconclusive,negative", result.stdout)
        self.assertNotIn("\x1b", result.stdout)
        self.assertNotIn("x" * 121, result.stdout)
        self.assertTrue(result.stdout.rstrip().endswith("..."))
        raw = cli(self.root, "search", "--kind", "experiment", "--outcome", "negative", "--assessed")
        self.assertEqual(raw.returncode, 0, raw.stderr)
        self.assertEqual(json.loads(raw.stdout)["outcome"], "positive")  # raw record is not rewritten

    def test_assessed_outcome_and_table(self):
        exp = records.append_record(self.root, {"kind": "experiment", "title": "Try contrastive loss",
                                                "summary": "auto-recorded", "status": "completed"})
        old = records.append_record(self.root, {"kind": "finding", "title": "First judgement", "outcome": "positive",
                                                "summary": "looked better", "links": [
                                                    {"relation": "assesses", "target": exp},
                                                    {"relation": "supported_by", "target": exp}]})
        records.append_record(self.root, {"kind": "finding", "title": "Corrected judgement", "outcome": "negative",
                                          "summary": "gain within noise", "links": [
                                              {"relation": "assesses", "target": exp},
                                              {"relation": "supported_by", "target": exp},
                                              {"relation": "supersedes", "target": old}]})
        ids = lambda out: [json.loads(l)["id"] for l in out.splitlines()]
        self.assertNotIn(exp, ids(cli(self.root, "search", "--outcome", "negative").stdout))
        self.assertIn(exp, ids(cli(self.root, "search", "--outcome", "negative", "--assessed").stdout))
        # the superseded positive judgement no longer counts
        self.assertNotIn(exp, ids(cli(self.root, "search", "--kind", "experiment", "--outcome", "positive",
                                      "--assessed").stdout))
        table = cli(self.root, "search", "contrastive", "--format", "table").stdout.splitlines()
        self.assertEqual(len(table), 1)
        self.assertIn("negative", table[0])
        self.assertIn(exp, table[0])
        self.assertIn("Try contrastive loss", table[0])


if __name__ == "__main__":
    unittest.main()
