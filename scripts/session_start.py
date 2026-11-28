"""Bounded, read-only SessionStart hint. No record titles or free text are emitted."""
from collections import Counter
import json
import os
import shlex
from pathlib import Path
import sys
import time

MAX_MANIFEST_BYTES = 256 * 1024
MAX_RECORD_BYTES = 2 * 1024 * 1024
MAX_SHARDS = 64
MAX_SECONDS = 2.0
KINDS = {"experiment", "run", "finding"}
OUTCOMES = {"positive", "negative", "mixed", "inconclusive"}


def find_root(start):
    for directory in (start, *start.parents):
        candidate = directory / "experiment-records" / "manifest.json"
        if candidate.is_file():
            return candidate.parent
        if (directory / ".git").exists():
            break
    return None


def summarize(root):
    deadline = time.monotonic() + MAX_SECONDS
    with (root / "manifest.json").open("rb") as handle:
        raw = handle.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES:
        return None
    manifest = json.loads(raw)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("record_files"), list):
        return None
    names = manifest["record_files"]
    indexing = manifest.get("indexing", "none")
    if indexing not in ("none", "public"):
        indexing = "unknown"
    kinds, outcomes = Counter(), Counter()
    count = failed = 0
    budget = MAX_RECORD_BYTES
    partial = len(names) > MAX_SHARDS
    for name in names[:MAX_SHARDS]:
        if budget <= 0 or time.monotonic() >= deadline:
            partial = True
            break
        if not isinstance(name, str):
            partial = True
            continue
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            partial = True
            continue
        try:
            with path.open("rb") as handle:
                while budget > 0 and time.monotonic() < deadline:
                    raw = handle.readline(budget + 1)
                    if not raw:
                        break
                    if len(raw) > budget:
                        budget = 0
                        partial = True
                        break
                    budget -= len(raw)
                    if not raw.strip():
                        continue
                    try:
                        record = json.loads(raw)
                        if not isinstance(record, dict):
                            raise ValueError("Expected record object")
                        kind = record.get("kind")
                        outcome = record.get("outcome")
                        if not isinstance(kind, str) or kind not in KINDS:
                            raise ValueError("Unknown kind")
                        if outcome is not None and (not isinstance(outcome, str) or outcome not in OUTCOMES):
                            raise ValueError("Unknown outcome")
                    except (ValueError, UnicodeError, RecursionError):
                        partial = True
                        continue
                    count += 1
                    kinds[kind] += 1
                    failed += record.get("status") == "failed"
                    if outcome:
                        outcomes[outcome] += 1
                else:
                    partial = True
        except OSError:
            partial = True
    label = "at least " if partial else ""
    detail = (
        f"{label}{count} records observed: {kinds['experiment']} experiments, "
        f"{kinds['run']} runs, {kinds['finding']} findings; {failed} failed executions; "
        "outcomes " + (", ".join(f"{k} {v}" for k, v in sorted(outcomes.items())) or "none")
    )
    if partial:
        detail += ". Partial scan (bounded or unreadable records); use explicit search for details"
    return detail, indexing


def main():
    if os.environ.get("OER_SESSION_SUMMARY") == "0":
        return 0
    start = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()
    root = find_root(start)
    if root is None:
        return 0
    try:
        summary = summarize(root)
    except (OSError, ValueError, TypeError, RecursionError, RuntimeError):
        summary = None
    print("Open Experiment Records: experiment memory is available in this project.")
    if summary:
        detail, indexing = summary
        print(f"{detail}.")
        print(f"Indexing: {indexing} (the plugin does not publish records).")
    else:
        print("Summary unavailable; use explicit search or validation.")
    print("Search prior attempts before planning new experiments with /open-experiment-records:search; record meaningful results with /open-experiment-records:record.")
    # ${CLAUDE_PLUGIN_ROOT} is set only inside plugin skills; give the shell-usable launcher path for Bash calls.
    launcher = Path(__file__).resolve().parent / "oer"
    if os.environ.get("OER_SESSION_CLI_PATH") != "0" and "\n" not in str(launcher) and "\r" not in str(launcher):
        print(f"CLI for shell use (Bash): {shlex.quote(str(launcher))}; pass --root explicitly for worktrees.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
