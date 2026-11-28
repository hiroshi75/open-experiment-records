"""search_records() Python entry point and field-scoped term search (--in)."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
CLI = BASE / "tools" / "records.py"
spec = importlib.util.spec_from_file_location("records", CLI)
records = importlib.util.module_from_spec(spec)
spec.loader.exec_module(records)


def cli(root, *args):
    return subprocess.run([sys.executable, str(CLI), "--root", str(root), *args], text=True,
                          capture_output=True, encoding="utf-8")


class TestSearchApi(unittest.TestCase):
    """Synthetic fixtures only."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "experiment-records"
        self.assertEqual(cli(self.root, "init", "--title", "search").returncode, 0)
        self.a = records.append_record(self.root, {
            "kind": "experiment", "title": "Temperature sweep", "summary": "Varied temperature.",
            "status": "completed", "tags": ["sweep"]})
        # Mentions the term only inside parameters, not in title/summary.
        self.b = records.append_record(self.root, {
            "kind": "experiment", "title": "Use-task run", "summary": "Compared values.", "status": "completed",
            "parameters": {"question": "values at room temperature"}})
        self.f = records.append_record(self.root, {
            "kind": "finding", "title": "Sweep judged", "summary": "Criterion not met.", "outcome": "negative",
            "evidence": [{"role": "report", "path": "reports/sweep.md"}],
            "links": [{"relation": "assesses", "target": self.a}]})

    def tearDown(self):
        self.tmp.cleanup()

    def ids(self, rows):
        return [r["id"] for r in rows]

    def test_whole_record_vs_field_scoped(self):
        self.assertEqual(self.ids(records.search_records(self.root, ["temperature"])), [self.a, self.b])
        self.assertEqual(self.ids(records.search_records(self.root, "temperature", fields=["title", "summary"])),
                         [self.a])
        out = cli(self.root, "search", "temperature", "--in", "title", "--in", "summary").stdout.splitlines()
        self.assertEqual(len(out), 1)
        self.assertIn(self.a, out[0])

    def test_filters_match_cli(self):
        rows = records.search_records(self.root, kind="experiment", outcome="negative", assessed=True)
        self.assertEqual(self.ids(rows), [self.a])
        self.assertEqual(self.ids(records.search_records(self.root, tag="SWEEP")), [self.a])
        self.assertEqual(len(records.search_records(self.root, limit=2)), 2)
        self.assertEqual(self.ids(records.search_records(self.root, where=["parameters.question=values at room temperature"])),
                         [self.b])

    def test_invalid_field_path(self):
        with self.assertRaises(ValueError):
            records.search_records(self.root, "x", fields=["title..x"])
