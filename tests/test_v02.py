"""Tests for the v0.2 draft additions (all optional, additive; v0.1 records stay valid)."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

BASE = Path(__file__).resolve().parents[1]
CLI = BASE / "tools" / "records.py"
EXAMPLE = BASE / "examples" / "decision-model" / "experiment-records"


def cli(root, *args, input=None, env=None):
    return subprocess.run([sys.executable, str(CLI), "--root", str(root), *args], input=input, text=True,
                          capture_output=True, encoding="utf-8", env=env)


def append(root, record):
    result = cli(root, "append", "-", input=json.dumps(record))
    return result


class TestV02(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "experiment-records"
        result = cli(self.root, "init", "--title", "v0.2 test", "--format-version", "0.2")
        self.assertEqual(result.returncode, 0, result.stderr)

    def tearDown(self):
        self.tmp.cleanup()

    def exp(self, **extra):
        record = {"kind": "experiment", "title": "Baseline", "summary": "Ran baseline", "status": "completed", **extra}
        result = append(self.root, record)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def test_v01_records_still_valid(self):
        self.assertEqual(cli(EXAMPLE, "validate").returncode, 0)
        rec = {"format_version": "0.1", "kind": "experiment", "title": "old", "summary": "old", "status": "planned"}
        self.assertEqual(append(self.root, rec).returncode, 0)
        self.assertEqual(cli(self.root, "validate").returncode, 0)

    def test_new_fields(self):
        self.exp(started_at="2026-01-01T10:00:00+09:00", ended_at="2026-01-01T12:00:00+09:00",
                 metrics=[{"name": "accuracy", "value": 0.81, "n": 1200, "ci_low": 0.79, "ci_high": 0.83, "ci_level": 0.95}],
                 evidence=[{"role": "model", "path": "runs/a/weights.safetensors", "availability": "local"}])
        self.assertEqual(cli(self.root, "validate").returncode, 0)
        bad = [{"metrics": [{"name": "acc", "value": 0.8, "ci_low": 0.7}]},            # CI bound without the rest
               {"metrics": [{"name": "acc", "value": 0.8, "ci_low": 0.7, "ci_high": 0.9, "ci_level": 95}]},
               {"evidence": [{"role": "log", "path": "x.log", "availability": "somewhere"}]},
               {"started_at": "yesterday"},
               {"started_at": "2026-01-01T12:00:00Z", "ended_at": "2026-01-01T11:00:00Z"},
               {"metrics": [{"name": "acc", "value": 0.8, "ci_low": 0.9, "ci_high": 0.7, "ci_level": 0.95}]}]
        for extra in bad:
            self.assertNotEqual(append(self.root, {"kind": "experiment", "title": "t", "summary": "s",
                                                   "status": "completed", **extra}).returncode, 0, extra)

    def test_new_fields_rejected_in_v01(self):
        rec = {"format_version": "0.1", "kind": "experiment", "title": "t", "summary": "s", "status": "completed",
               "started_at": "2026-01-01T10:00:00Z"}
        self.assertNotEqual(append(self.root, rec).returncode, 0)

    def test_relations_and_assessment(self):
        control = self.exp()
        treat = self.exp(title="Treatment", links=[{"relation": "compares_with", "target": control}])
        assessment = {"kind": "finding", "title": "Treatment assessed", "summary": "No gain over control",
                      "outcome": "negative", "links": [{"relation": "assesses", "target": treat}]}
        self.assertNotEqual(append(self.root, assessment).returncode, 0)   # needs evidence or supported_by
        assessment["links"].append({"relation": "supported_by", "target": treat})
        self.assertEqual(append(self.root, assessment).returncode, 0)
        no_target = {"kind": "finding", "title": "x", "summary": "x", "outcome": "positive",
                     "links": [{"relation": "supported_by", "target": treat}]}
        self.assertNotEqual(append(self.root, no_target).returncode, 0)    # outcome on finding requires assesses

    def test_search_where_since_current(self):
        old = self.exp(title="Old note", parameters={"seed": 1, "model": "small"}, tags=["baseline"])
        new = self.exp(title="Corrected note", parameters={"seed": 2, "model": "small"},
                       links=[{"relation": "supersedes", "target": old}])
        out = cli(self.root, "search", "--where", "parameters.seed=1").stdout.splitlines()
        self.assertEqual([json.loads(l)["id"] for l in out], [old])
        out = cli(self.root, "search", "--where", "parameters.model=small", "--current").stdout.splitlines()
        self.assertEqual([json.loads(l)["id"] for l in out], [new])
        out = cli(self.root, "search", "--where", "tags=baseline").stdout.splitlines()
        self.assertEqual(len(out), 1)
        self.assertEqual(cli(self.root, "search", "--since", "2999-01-01T00:00:00Z").stdout, "")
        self.assertNotEqual(cli(self.root, "search", "--where", "nokey").returncode, 0)

    def test_concurrent_appends(self):
        def worker(i):
            append(self.root, {"kind": "experiment", "title": f"w{i}", "summary": "s", "status": "completed"})
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(12)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        result = cli(self.root, "validate")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("12 records", result.stdout)

    def test_manifest_upgrade_preserves_records(self):
        root = Path(self.tmp.name) / "old"
        self.assertEqual(cli(root, "init", "--title", "Legacy", "--format-version", "0.1").returncode, 0)
        record = {"kind": "experiment", "title": "Old", "summary": "Old", "status": "completed"}
        self.assertEqual(append(root, record).returncode, 0)
        before = (root / "records/0001.jsonl").read_bytes()
        self.assertNotEqual(append(root, {**record, "format_version": "0.2"}).returncode, 0)
        self.assertEqual(cli(root, "upgrade", "--to", "0.2").returncode, 0)
        self.assertEqual((root / "records/0001.jsonl").read_bytes(), before)
        self.assertEqual(append(root, {**record, "started_at": "2026-01-01T00:00:00Z"}).returncode, 0)
        self.assertEqual(cli(root, "validate").returncode, 0)

    def test_idempotent_retry_and_collision_across_shards(self):
        import uuid
        from concurrent.futures import ThreadPoolExecutor

        manifest_path = self.root / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["record_files"].append("records/0002.jsonl")
        (self.root / "records/0002.jsonl").touch()
        manifest_path.write_text(json.dumps(manifest))
        record = {"kind": "experiment", "title": "Stable", "summary": "Same", "status": "completed",
                  "id": str(uuid.uuid5(uuid.UUID(manifest["project_id"]), "stable"))}
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda shard: cli(self.root, "append", "-", "--if-absent",
                                                      "--shard", shard, input=json.dumps(record)),
                                    manifest["record_files"]))
        self.assertTrue(all(r.returncode == 0 for r in results), [r.stderr for r in results])
        self.assertEqual(len(cli(self.root, "search").stdout.splitlines()), 1)
        changed = {**record, "summary": "Different"}
        self.assertNotEqual(cli(self.root, "append", "-", "--if-absent", input=json.dumps(changed)).returncode, 0)
        self.assertEqual(cli(self.root, "validate").returncode, 0)

    def test_where_distinguishes_missing_null_bool_and_number(self):
        absent = self.exp(title="Absent")
        null = self.exp(title="Null", parameters={"seed": None})
        boolean = self.exp(title="Bool", parameters={"seed": True})
        number = self.exp(title="Number", parameters={"seed": 1})
        for query, expected in [("parameters.seed=null", null), ("parameters.seed=true", boolean),
                                ("parameters.seed=1", number)]:
            result = cli(self.root, "search", "--where", query)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual([json.loads(line)["id"] for line in result.stdout.splitlines()], [expected])
        self.assertNotEqual(cli(self.root, "search", "--since", "2026-01-01").returncode, 0)

    def test_schema_dir(self):
        env = {**os.environ, "OER_SCHEMA_DIR": str(Path(self.tmp.name) / "missing")}
        self.assertNotEqual(cli(self.root, "validate", env=env).returncode, 0)
        self.assertEqual(cli(self.root, "--schema-dir", str(BASE / "schema"), "validate", env=env).returncode, 0)


if __name__ == "__main__":
    unittest.main()
