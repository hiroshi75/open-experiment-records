"""SessionStart hook: if the project has experiment records, tell the session what is there (read-only, stdlib only).

Prints nothing when no experiment-records/manifest.json is found, so the plugin is silent in other projects.
"""
from collections import Counter
import json
import os
from pathlib import Path
import sys

MAX_RECENT = 5


def find_root(start):
    for directory in [start, *start.parents]:
        candidate = directory / "experiment-records" / "manifest.json"
        if candidate.is_file():
            return candidate.parent
    return None


def main():
    start = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()
    root = find_root(start)
    if root is None:
        return 0
    try:
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        records = []
        for name in manifest.get("record_files", []):
            path = (root / name).resolve()
            if not path.is_relative_to(root.resolve()) or not path.is_file():
                continue
            for line in path.open(encoding="utf-8"):
                if line.strip():
                    try:
                        records.append(json.loads(line))
                    except ValueError:
                        pass
    except (OSError, ValueError) as exc:
        print(f"Open Experiment Records: could not read {root}/manifest.json ({exc}).")
        return 0
    kinds = Counter(r.get("kind") for r in records)
    failed = sum(r.get("status") == "failed" for r in records)
    outcomes = Counter(r.get("outcome") for r in records if r.get("outcome"))
    recent = sorted(records, key=lambda r: str(r.get("created_at", "")))[-MAX_RECENT:]
    rel = os.path.relpath(root, start)
    lines = [
        f"Open Experiment Records: this project keeps experiment memory in {rel}/ "
        f"({len(records)} records: {kinds.get('experiment', 0)} experiments, {kinds.get('run', 0)} runs, "
        f"{kinds.get('finding', 0)} findings; {failed} failed executions; outcomes "
        + (", ".join(f"{k} {v}" for k, v in sorted(outcomes.items())) or "none") + ").",
        f"Indexing: {manifest.get('indexing', 'none')} (records are local; nothing is published by this plugin).",
        "Prior attempts and failures can be searched with /open-experiment-records:search before planning new work; "
        "results can be recorded with /open-experiment-records:record.",
    ]
    if recent:
        lines.append("Most recent records:")
        lines += [f"- {r.get('created_at', '?')[:10]} {r.get('kind')}: {str(r.get('title', ''))[:100]}"
                  + (f" [{r['status']}]" if r.get("status") else "") + (f" ({r['outcome']})" if r.get("outcome") else "")
                  for r in reversed(recent)]
    print("\n".join(lines)[:9000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
