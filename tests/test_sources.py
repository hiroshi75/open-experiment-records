"""Cross-project reads through the user's source registry (proposal 0006, phase 1). Synthetic fixtures only."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
CLI = BASE / "tools" / "records.py"
spec = importlib.util.spec_from_file_location("records", CLI)
records = importlib.util.module_from_spec(spec)
spec.loader.exec_module(records)


class TestSources(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.registry = self.base / "config" / "sources.json"
        self.env = mock.patch.dict(os.environ, {"OER_SOURCES": str(self.registry)})
        self.env.start()
        self.roots = {}
        self.ids = {}
        for name in ("alpha", "beta", "gamma"):
            root = self.base / name / "experiment-records"
            self.assertEqual(self.cli(root, "init", "--title", name).returncode, 0)
            self.roots[name] = root
            self.ids[name] = records.append_record(root, {
                "kind": "experiment", "title": f"{name} tokenizer sweep", "summary": "Shared topic.",
                "status": "completed", "outcome": "negative",
                "evidence": [{"role": "report", "path": f"reports/{name}.md"}]})

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def cli(self, root, *args):
        env = {**os.environ, "OER_SOURCES": str(self.registry)}
        return subprocess.run([sys.executable, str(CLI), "--root", str(root), *args], text=True,
                              capture_output=True, encoding="utf-8", env=env)

    def project_id(self, name):
        return records.load_manifest(self.roots[name])["project_id"]

    def test_default_deny_without_registry(self):
        result = records.search_sources(self.roots["alpha"], ["tokenizer"])
        self.assertEqual([r["source"]["name"] for r in result["results"]], ["local"])
        self.assertFalse(self.registry.exists())
        # Plain search output is unchanged (unwrapped records).
        out = self.cli(self.roots["alpha"], "search", "tokenizer")
        self.assertEqual(json.loads(out.stdout)["id"], self.ids["alpha"])

    def test_registered_sources_are_searched_and_wrapped(self):
        for name in ("alpha", "beta"):
            self.assertEqual(self.cli(self.roots[name], "sources", "add").returncode, 0)
        out = self.cli(self.roots["alpha"], "search", "tokenizer", "--sources", "all")
        self.assertEqual(out.returncode, 0, out.stderr)
        rows = [json.loads(line) for line in out.stdout.splitlines()]
        self.assertEqual([r["source"]["name"] for r in rows], ["alpha", "beta"])
        self.assertTrue(rows[0]["source"]["local"])
        beta = rows[1]
        self.assertEqual(beta["record"]["id"], self.ids["beta"])
        self.assertEqual(beta["source"]["project_id"], self.project_id("beta"))
        self.assertEqual(Path(beta["source"]["project_root"]), self.roots["beta"].parent.resolve())
        # The stored record is returned unchanged.
        stored = records.load_records(self.roots["beta"])[0]
        self.assertEqual(beta["record"], stored)
        table = self.cli(self.roots["alpha"], "search", "tokenizer", "--sources", "beta", "--format", "table")
        self.assertEqual(table.returncode, 0, table.stderr)
        self.assertEqual([line.split()[0] for line in table.stdout.splitlines()], ["alpha", "beta"])

    def test_isolated_source_is_never_read_elsewhere(self):
        records.add_source(self.roots["alpha"])
        records.add_source(self.roots["beta"], isolated=True)
        result = records.search_sources(self.roots["alpha"], ["tokenizer"])
        self.assertEqual([r["source"]["name"] for r in result["results"]], ["alpha"])
        self.assertEqual(result["skipped"], [{"name": "beta", "reason": "isolated"}])
        out = self.cli(self.roots["alpha"], "search", "tokenizer", "--sources", "beta")
        self.assertEqual(out.returncode, 1)
        self.assertIn("isolated", out.stderr)
        self.assertEqual(self.cli(self.roots["alpha"], "show", self.ids["beta"]).returncode, 1)
        # Inside its own project an isolated source is read normally.
        own = records.search_sources(self.roots["beta"], ["tokenizer"])
        self.assertEqual([r["source"]["name"] for r in own["results"]], ["beta", "alpha"])

    def test_share_into_restricts_by_name_or_id(self):
        records.add_source(self.roots["alpha"])
        records.add_source(self.roots["gamma"])
        records.add_source(self.roots["beta"], share_into=["alpha"])
        names = lambda project: [r["source"]["name"] for r in records.search_sources(
            self.roots[project], ["tokenizer"])["results"]]
        self.assertIn("beta", names("alpha"))
        self.assertNotIn("beta", names("gamma"))
        records.add_source(self.roots["beta"], share_into=[self.project_id("gamma")])
        self.assertIn("beta", names("gamma"))
        self.assertNotIn("beta", names("alpha"))

    def test_unregistered_context_only_sees_unrestricted_sources(self):
        records.add_source(self.roots["beta"])
        records.add_source(self.roots["gamma"], share_into=["beta"])
        names = [r["source"]["name"] for r in records.search_sources(self.roots["alpha"], ["tokenizer"])["results"]]
        self.assertEqual(names, ["local", "beta"])

    def test_show_and_resolve_fall_back_to_sources(self):
        records.add_source(self.roots["beta"])
        out = self.cli(self.roots["alpha"], "show", self.ids["beta"])
        self.assertEqual(out.returncode, 0, out.stderr)
        shown = json.loads(out.stdout)
        self.assertEqual((shown["source"]["name"], shown["record"]["id"]), ("beta", self.ids["beta"]))
        self.assertEqual(self.cli(self.roots["alpha"], "show", "--local", self.ids["beta"]).returncode, 1)
        # Local records are still printed unwrapped.
        self.assertEqual(json.loads(self.cli(self.roots["alpha"], "show", self.ids["alpha"]).stdout)["id"],
                         self.ids["alpha"])
        new = records.amend_record(self.roots["beta"], self.ids["beta"], set_fields={"summary": "Corrected."})
        out = self.cli(self.roots["alpha"], "resolve", self.ids["beta"])
        self.assertEqual(out.stdout.split(), [new])
        out = self.cli(self.roots["alpha"], "resolve", "--local", self.ids["beta"])
        self.assertEqual(out.stdout.split(), [self.ids["beta"]])

    def test_registry_management(self):
        out = self.cli(self.roots["beta"], "sources", "add", "--name", "b")
        self.assertEqual(out.returncode, 0, out.stderr)
        # Re-registering the same project (e.g. a moved checkout) updates it, keyed by project_id.
        moved = self.base / "moved" / "experiment-records"
        moved.parent.mkdir()
        self.roots["beta"].rename(moved)
        out = self.cli(moved, "sources", "list")
        self.assertIn("unreadable", out.stdout)
        out = self.cli(moved, "sources", "add", "--name", "b", "--isolated")
        self.assertIn("Updated", out.stdout)
        registry = json.loads(self.registry.read_text())["sources"]
        self.assertEqual(len(registry), 1)
        self.assertEqual((registry[0]["root"], registry[0]["isolated"]), (str(moved.resolve()), True))
        self.assertIn("isolated", self.cli(moved, "sources", "list").stdout)
        # Name clash with a different project.
        out = self.cli(self.roots["alpha"], "sources", "add", "--name", "b")
        self.assertEqual(out.returncode, 1)
        self.assertIn("already registered", out.stderr)
        for bad in ("all", "local", "../x"):
            self.assertEqual(self.cli(self.roots["alpha"], "sources", "add", "--name", bad).returncode, 1)
        self.assertEqual(self.cli(moved, "sources", "remove", "b").returncode, 0)
        self.assertEqual(json.loads(self.registry.read_text())["sources"], [])
        self.assertEqual(self.cli(moved, "sources", "remove", "b").returncode, 1)

    def test_unknown_and_broken_sources(self):
        records.add_source(self.roots["beta"])
        out = self.cli(self.roots["alpha"], "search", "--sources", "nope")
        self.assertEqual(out.returncode, 1)
        self.assertIn("Unknown source", out.stderr)
        # A source whose root now holds a different project is skipped with a note, not read.
        other = self.roots["gamma"]
        records.add_source(other)
        registry = json.loads(self.registry.read_text())
        registry["sources"][1]["project_id"] = registry["sources"][0]["project_id"].replace(
            registry["sources"][0]["project_id"][:8], "00000000")
        self.registry.write_text(json.dumps(registry))
        out = self.cli(self.roots["alpha"], "search", "tokenizer", "--sources", "all")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual({json.loads(l)["source"]["name"] for l in out.stdout.splitlines()}, {"local", "beta"})
        self.assertIn("project_id at root differs", out.stderr)
        self.registry.write_text('{"sources": [{"name": "x"}]}')
        self.assertEqual(self.cli(self.roots["alpha"], "search", "--sources", "all").returncode, 1)

    def test_session_hook_reports_counts_without_names(self):
        records.add_source(self.roots["alpha"])
        records.add_source(self.roots["beta"])
        records.add_source(self.roots["gamma"], isolated=True)
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.roots["alpha"].parent), "OER_SESSION_SUMMARY": "1",
               "OER_SOURCES": str(self.registry)}
        result = subprocess.run([sys.executable, str(BASE / "scripts" / "session_start.py")], env=env,
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Other registered projects readable from here: 1 (1 records)", result.stdout)
        for secret in ("beta", "gamma", "tokenizer"):
            self.assertNotIn(secret, result.stdout)


if __name__ == "__main__":
    unittest.main()
