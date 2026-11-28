"""Synthetic v0.3 conformance and search regression tests."""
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
oer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oer)


def cli(root, *args, input=None):
    return subprocess.run([sys.executable, str(CLI), "--root", str(root), *args],
                          input=input, text=True, capture_output=True, encoding="utf-8")


class TestV03(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "experiment-records"
        r = cli(self.root, "init", "--title", "v0.3")
        self.assertEqual(r.returncode, 0, r.stderr)

    def tearDown(self):
        self.tmp.cleanup()

    def exp(self, **kw):
        return oer.append_record(self.root, {"kind": "experiment", "title": "trial", "summary": "synthetic",
                                             "status": "completed", **kw})

    def finding(self, target, outcome, **kw):
        return oer.append_record(self.root, {"kind": "finding", "title": "assessment", "summary": "synthetic",
                                             "outcome": outcome, "links": [{"relation": "assesses", "target": target},
                                             {"relation": "supported_by", "target": target}], **kw})

    def test_new_fields_and_versions(self):
        pid = json.loads((self.root / "manifest.json").read_text(encoding="utf-8"))["project_id"]
        key = "synthetic:v1"
        rid = str(uuid.uuid5(uuid.UUID(pid), key))
        self.exp(id=rid, started_at="2026-01-01", ended_at="2026-01-02", started_at_precision="day",
                 metrics=[{"name": "accuracy", "value": 0.8, "labels": {"split": "dev"}}],
                 evidence=[{"role": "log", "path": "log.md", "fragment": "L1-L2"}],
                 provenance={"capture": "retrospective", "import": {"key": key, "namespace": pid}})
        self.assertEqual(oer.search_records(self.root, where=["/metrics/0/labels/split=dev"])[0]["id"], rid)
        for bad in [
            {"format_version": "0.2", "started_at": "2026-01-01"},
            {"started_at": "2026-01-02", "ended_at": "2026-01-01"},
            {"started_at": "2026-01-01", "started_at_precision": "second"},
            {"ended_at_precision": "minute"},
            {"provenance": {"import": {"key": "wrong", "namespace": pid}}},
            {"status": "paused", "outcome": "negative"},
            {"status": "paused", "failure_type": "resource"},
            {"outcome_basis": "reported"},
            {"outcome": "negative", "outcome_basis": "reported"},
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.exp(**bad)
        self.assertEqual(cli(self.root, "validate").returncode, 0)

    def test_outcome_bases_and_revision(self):
        paused = self.exp(status="paused")
        exp = self.exp(outcome="negative", outcome_basis="reported",
                       evidence=[{"role": "log", "path": "history.md"}],
                       links=[{"relation": "resumes", "target": paused}])
        old = self.finding(exp, "positive")
        new = self.finding(exp, "inconclusive", links=[{"relation": "assesses", "target": exp},
                           {"relation": "supported_by", "target": exp}, {"relation": "revises", "target": old}])
        # Separate reported findings need source evidence, not an invented assesses relation.
        other = oer.append_record(self.root, {"kind": "finding", "title": "historical verdict", "summary": "synthetic",
                    "outcome": "negative", "outcome_basis": "reported", "evidence": [{"role": "log", "path": "log.md"}]})
        ids = lambda rows: {r["id"] for r in rows}
        self.assertEqual(ids(oer.search_records(self.root, current=True, limit=0)), {paused, exp, new, other})
        self.assertEqual(ids(oer.search_records(self.root, kind="experiment", outcome="negative",
                         outcome_basis="reported", assessed=True)), {exp})
        self.assertEqual(oer.search_records(self.root, kind="experiment", outcome="negative",
                         outcome_basis="criterion", assessed=True), [])
        self.assertEqual(ids(oer.search_records(self.root, kind="experiment", outcome="inconclusive",
                         outcome_basis="criterion", assessed=True)), {exp})
        self.assertEqual(oer.search_records(self.root, kind="experiment", outcome="positive", assessed=True), [])
        out = cli(self.root, "search", "--kind", "experiment", "--outcome", "negative", "--assessed", "--format", "table")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("own=negative(reported)", out.stdout)
        self.assertIn("assessed=inconclusive", out.stdout)
        self.assertEqual(cli(self.root, "validate").returncode, 0)

    def test_value_search_and_legacy_mode(self):
        rid = self.exp(extensions={"org.example.ml": {"seed": 42}})
        self.assertEqual(oer.search_records(self.root, "evidence"), [])
        self.assertEqual(oer.search_records(self.root, "summary"), [])
        self.assertEqual(oer.search_records(self.root, "summary", include_keys=True)[0]["id"], rid)
        self.assertEqual(oer.search_records(self.root, "42", fields=["/extensions/org.example.ml/seed"])[0]["id"], rid)

    def test_upgrade_preserves_prior_records(self):
        root = self.root.parent / "legacy"
        self.assertEqual(cli(root, "init", "--title", "old", "--format-version", "0.2").returncode, 0)
        old = oer.append_record(root, {"kind": "experiment", "title": "old", "summary": "old", "status": "completed"})
        shard = root / "records/0001.jsonl"
        original = shard.read_bytes()
        self.assertEqual(cli(root, "upgrade").returncode, 0)
        self.assertEqual(shard.read_bytes(), original)
        self.assertEqual(json.loads((root / "manifest.json").read_text())["format_version"], "0.3")
        oer.append_record(root, {"kind": "experiment", "title": "new", "summary": "new", "status": "paused"})
        self.assertEqual(oer.load_records(root, validate=True)[0]["id"], old)
        self.assertNotEqual(cli(root, "upgrade", "--to", "0.2").returncode, 0)


if __name__ == "__main__":
    unittest.main()
