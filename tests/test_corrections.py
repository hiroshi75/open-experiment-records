"""resolve_current(), stale_links(), format_table() and amend_record() (synthetic fixtures only)."""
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


class TestCorrections(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "experiment-records"
        self.assertEqual(cli(self.root, "init", "--title", "corr").returncode, 0)
        add = lambda rec: records.append_record(self.root, rec)
        self.exp = add({"kind": "experiment", "title": "Pilot", "summary": "s", "status": "completed",
                        "metrics": [{"name": "valid", "value": 4, "unit": "records"}]})
        self.run = add({"kind": "run", "title": "Round 0", "summary": "stopped awaiting input", "status": "aborted",
                        "links": [{"relation": "run_of", "target": self.exp}]})
        self.j1 = add({"kind": "finding", "title": "Hold", "summary": "4 < 5", "outcome": "negative",
                       "evidence": [{"role": "report", "path": "r.md"}],
                       "links": [{"relation": "assesses", "target": self.exp}]})
        self.claim = add({"kind": "finding", "title": "Claim", "summary": "uses the hold",
                          "links": [{"relation": "supported_by", "target": self.j1}]})

    def test_amend_json_pointer_for_dotted_keys(self):
        old = records.append_record(self.root, {"kind": "experiment", "title": "E", "summary": "s",
                                                "status": "completed",
                                                "extensions": {"org.example": {"key": "k1", "keep": 1}}})
        new = records.amend_record(self.root, old, set_fields={"/extensions/org.example/key": "k2"},
                                   unset=["/extensions/org.example/keep"])
        rec = next(r for r in records.load_records(self.root) if r["id"] == new)
        self.assertEqual(rec["extensions"], {"org.example": {"key": "k2"}})
        done = cli(self.root, "amend", new, "--unset", "/extensions/org.example")
        self.assertEqual(done.returncode, 0, done.stderr)
        rec = next(r for r in records.load_records(self.root) if r["id"] == done.stdout.strip())
        self.assertEqual(rec["extensions"], {})
        with self.assertRaises(ValueError):    # dotted form splits the namespace
            records.amend_record(self.root, old, unset=["extensions.org.example"])
        with self.assertRaises(ValueError):
            records.amend_record(self.root, old, set_fields={"/extensions/~2": 1})

    def test_amend_json_pointer_escapes_and_empty_key(self):
        path = "/extensions/org.example/~1~0/"
        new = records.amend_record(self.root, self.exp, set_fields={path: 1})
        record = next(r for r in records.load_records(self.root) if r["id"] == new)
        self.assertEqual(record["extensions"], {"org.example": {"/~": {"": 1}}})
        result = cli(self.root, "amend", new, "--unset", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        record = next(r for r in records.load_records(self.root) if r["id"] == result.stdout.strip())
        self.assertEqual(record["extensions"], {"org.example": {"/~": {}}})

    def tearDown(self):
        self.tmp.cleanup()

    def test_amend_status_with_full_copy(self):
        new = records.amend_record(self.root, self.run, set_fields={"status": "paused"},
                                   note="0.2 could not express a pause")
        rec = next(r for r in records.load_records(self.root) if r["id"] == new)
        self.assertEqual(rec["status"], "paused")
        self.assertEqual(rec["summary"], "stopped awaiting input")          # copied, not retyped
        self.assertIn({"relation": "run_of", "target": self.exp}, rec["links"])
        self.assertIn({"relation": "supersedes", "target": self.run, "note": "0.2 could not express a pause"},
                      rec["links"])
        self.assertEqual(records.resolve_current(self.root, self.run), [new])
        self.assertEqual(cli(self.root, "validate").returncode, 0)

    def test_amend_unset_and_idempotent_id(self):
        sid = str(uuid.uuid5(uuid.NAMESPACE_URL, "example:fix"))
        a = records.amend_record(self.root, self.exp, unset=["metrics"], id=sid, if_absent=True)
        b = records.amend_record(self.root, self.exp, unset=["metrics"], id=sid, if_absent=True)
        self.assertEqual(a, b)
        rec = next(r for r in records.load_records(self.root) if r["id"] == a)
        self.assertNotIn("metrics", rec)
        with self.assertRaises(ValueError):
            records.amend_record(self.root, self.exp, unset=["no.such"])
        with self.assertRaises(ValueError):
            records.amend_record(self.root, str(uuid.uuid4()), set_fields={"title": "x"})

    def test_revise_chain_branches_and_stale_links(self):
        j2 = records.amend_record(self.root, self.j1, relation="revises", set_fields={"summary": "0 < 5 after round 2"})
        j3 = records.amend_record(self.root, j2, set_fields={"title": "Skip"})
        self.assertEqual(records.resolve_current(self.root, self.j1), [j3])
        stale = records.stale_links(self.root)
        self.assertEqual([(s["record"], s["target"], s["current"]) for s in stale], [(self.claim, self.j1, [j3])])
        out = cli(self.root, "stale").stdout
        self.assertIn(self.claim, out)
        self.assertIn(j3, out)
        other = records.amend_record(self.root, self.j1, set_fields={"title": "Parallel fix"})
        self.assertEqual(records.resolve_current(self.root, self.j1), sorted([j3, other]))
        self.assertEqual(cli(self.root, "resolve", self.j1).stdout.split(), sorted([j3, other]))
        unknown = str(uuid.uuid4())
        self.assertEqual(records.resolve_current(self.root, unknown), [unknown])

    def test_closed_replacement_cycle_has_no_current_endpoint(self):
        other = str(uuid.uuid4())
        first = records.amend_record(self.root, self.j1, set_fields={
            "links": [{"relation": "assesses", "target": self.exp},
                      {"relation": "supersedes", "target": other}],
        })
        records.amend_record(self.root, first, id=other, set_fields={
            "links": [{"relation": "assesses", "target": self.exp}],
        })
        self.assertEqual(records.resolve_current(self.root, first), [])
        self.assertEqual(records.stale_links(self.root)[0]["current"], [])
        result = cli(self.root, "resolve", first)
        self.assertEqual(result.returncode, 1)
        self.assertIn("No current replacement", result.stderr)
        self.assertIn("(no current endpoint)", cli(self.root, "stale").stdout)

    def test_amend_reports_invalid_links(self):
        result = cli(self.root, "amend", self.run, "--set", "links=[null]")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr.strip(), "error: links must be an array of objects")
        self.assertEqual(records.resolve_current(self.root, self.run), [self.run])

    def test_format_table_matches_cli(self):
        rows = records.search_records(self.root, kind="experiment")
        lines = records.format_table(self.root, rows)
        self.assertEqual(lines, cli(self.root, "search", "--kind", "experiment", "--format", "table").stdout.splitlines())
        self.assertIn("assessed=negative", lines[0])

    def test_cli_amend(self):
        out = cli(self.root, "amend", self.run, "--set", "status=paused", "--note", "pause")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(records.resolve_current(self.root, self.run), [out.stdout.strip()])
        bad = cli(self.root, "amend", self.run, "--set", "status=paused", "--set", "outcome=negative")
        self.assertNotEqual(bad.returncode, 0)                                 # schema still enforced


if __name__ == "__main__":
    unittest.main()
