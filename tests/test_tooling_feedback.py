"""Reference-tool fixes from adoption feedback: namespaced extension paths, branch merges, hook CLI path.

All fixtures are synthetic.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
CLI = BASE / "tools" / "records.py"


def cli(root, *args, input=None, cwd=None):
    return subprocess.run([sys.executable, str(CLI), "--root", str(root), *args], input=input, text=True,
                          capture_output=True, encoding="utf-8", cwd=cwd)


def append(root, record, cwd=None):
    result = cli(root, "append", "-", input=json.dumps(record), cwd=cwd)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return result.stdout.strip()


def exp(title, **extra):
    return {"kind": "experiment", "title": title, "summary": f"Synthetic {title}.", "status": "completed", **extra}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = Path(self.tmp.name)
        self.root = self.project / "experiment-records"

    def tearDown(self):
        self.tmp.cleanup()

    def init(self, *args):
        result = cli(self.root, "init", "--title", "synthetic", *args)
        self.assertEqual(result.returncode, 0, result.stderr)


class TestNamespacedWhere(Base):
    def test_dotted_extension_namespace(self):
        self.init()
        rid = append(self.root, exp("a", extensions={"org.example.ml": {"seed": 3, "split": "dev"}}))
        append(self.root, exp("b", extensions={"org.example.ml": {"seed": 4}}))
        result = cli(self.root, "search", "--where", "extensions.org.example.ml.seed=3")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([json.loads(line)["id"] for line in result.stdout.splitlines()], [rid])

    def test_plain_nested_paths_unchanged(self):
        self.init()
        rid = append(self.root, exp("c", parameters={"model": {"depth": 2}}))
        result = cli(self.root, "search", "--where", "parameters.model.depth=2")
        self.assertEqual([json.loads(line)["id"] for line in result.stdout.splitlines()], [rid])
        self.assertEqual(cli(self.root, "search", "--where", "parameters.model.width=2").stdout, "")

    def test_split_falls_back_when_shorter_key_does_not_resolve(self):
        self.init()
        # Both "a" and "a.b" exist; only the dotted key leads to "c".
        rid = append(self.root, exp("d", parameters={"a": {"x": 1}, "a.b": {"c": 5}}))
        result = cli(self.root, "search", "--where", "parameters.a.b.c=5")
        self.assertEqual([json.loads(line)["id"] for line in result.stdout.splitlines()], [rid])


@unittest.skipIf(shutil.which("git") is None, "git not available")
class TestBranchMerge(Base):
    def git(self, *args):
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
        result = subprocess.run(["git", *args], cwd=self.project, capture_output=True, text=True, env=env)
        return result

    def test_init_writes_git_files(self):
        self.init()
        self.assertIn(".oer.lock", (self.root / ".gitignore").read_text(encoding="utf-8"))
        self.assertFalse((self.root / ".gitattributes").exists())
        self.assertEqual(cli(self.root, "validate").returncode, 0)

    def test_no_git_files(self):
        self.init("--no-git-files")
        self.assertFalse((self.root / ".gitignore").exists())
        self.assertFalse((self.root / ".gitattributes").exists())

    def test_appends_on_two_branches_merge_cleanly(self):
        self.init("--git-union-merge")
        self.assertEqual(self.git("init", "-q", "-b", "main").returncode, 0)
        attr = self.git("check-attr", "merge", "experiment-records/records/0001.jsonl").stdout
        self.assertIn("merge: union", attr)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "init")
        append(self.root, exp("base"))
        self.git("commit", "-qam", "base")
        self.git("checkout", "-q", "-b", "side")
        side = append(self.root, exp("side"))
        self.git("commit", "-qam", "side")
        self.git("checkout", "-q", "main")
        main = append(self.root, exp("main"))
        self.git("commit", "-qam", "main")
        merged = self.git("merge", "-q", "--no-edit", "side")
        self.assertEqual(merged.returncode, 0, merged.stdout + merged.stderr)
        self.assertEqual(cli(self.root, "validate").returncode, 0)
        ids = {json.loads(line)["id"] for line in cli(self.root, "search", "--limit", "0").stdout.splitlines()}
        self.assertTrue({side, main} <= ids)
        self.assertEqual(self.git("ls-files", "experiment-records/.oer.lock").stdout, "")

    def test_identical_duplicate_is_explained(self):
        self.init()
        rid = append(self.root, exp("dup"))
        shard = self.root / "records" / "0001.jsonl"
        line = shard.read_text(encoding="utf-8").splitlines()[0]
        with shard.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
        result = cli(self.root, "validate")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(rid, result.stderr)
        self.assertIn("identical content", result.stderr)
        record = json.loads(line)
        record["summary"] = "Conflicting content"
        shard.write_text(line + "\n" + json.dumps(record) + "\n", encoding="utf-8")
        result = cli(self.root, "validate")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("conflicting content", result.stderr)


class TestSessionHookCliPath(Base):
    def test_hook_prints_shell_launcher(self):
        self.init()
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.project), "OER_SESSION_SUMMARY": "1", "OER_SESSION_CLI_PATH": "1"}
        result = subprocess.run([sys.executable, str(BASE / "scripts" / "session_start.py")], env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        import shlex
        self.assertIn(shlex.quote(str((BASE / "scripts" / "oer").resolve())), result.stdout)
        env["OER_SESSION_CLI_PATH"] = "0"
        result = subprocess.run([sys.executable, str(BASE / "scripts" / "session_start.py")], env=env,
                                capture_output=True, text=True)
        self.assertNotIn("CLI for shell use", result.stdout)

    def test_hook_stops_at_nested_checkout(self):
        self.init()
        nested = self.project / "nested"
        nested.mkdir()
        (nested / ".git").touch()
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(nested), "OER_SESSION_SUMMARY": "1"}
        result = subprocess.run([sys.executable, str(BASE / "scripts" / "session_start.py")], env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
