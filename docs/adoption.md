# Adoption: start local

The goal is to become useful before a network exists.

## For individuals

Add experiment-records/ to an existing project, privately. Record a few meaningful attempts and have the next agent session search them. Start with one experiment per meaningful test; use runs and findings only when useful. The format can sit alongside notebooks, scripts, MLflow, DVC or a hand-written lab notebook without replacing them.

The best adoption test is whether another session can answer "what did we already try?" with evidence, without rereading an entire terminal transcript.

## For tool authors

Export the core record envelope and use extensions for domain-specific data. Reuse existing artifact storage; never silently upload or change licenses. Start with a JSONL exporter and a local query command. SDKs, adapters for MLflow/Optuna/DVC, and MCP adapters are possible later; none are dependencies of v0.1.

### Recording from Python

Tools that record automatically (trainers, evaluation harnesses, CI, job queues) can import the reference
implementation instead of shelling out or re-implementing validation and locking:

```python
import importlib.util, uuid
spec = importlib.util.spec_from_file_location("oer_records", "path/to/tools/records.py")
oer = importlib.util.module_from_spec(spec); spec.loader.exec_module(oer)

from pathlib import Path
import json

# Initialize the project with the CLI first. Keep the script and schema directory together.
root = Path("experiment-records")
ns = uuid.UUID(json.loads((root / "manifest.json").read_text(encoding="utf-8"))["project_id"])
exp_id = str(uuid.uuid5(ns, "example:exp-12"))
oer.append_record(root, {"id": exp_id, "kind": "experiment", "title": "Example evaluation",
                         "status": "planned", "summary": "Illustrative plan, not real evidence."},
                  if_absent=True)
# A stable key identifies the same execution, never different executions or content.
rid = str(uuid.uuid5(ns, "example:run:exp-12:dev:1"))
oer.append_record(root, {"id": rid, "kind": "run", "title": "Synthetic example run",
                         "status": "completed", "summary": "Illustrative completion, not a real measurement.",
                         "links": [{"relation": "run_of", "target": exp_id}]},
                  if_absent=True)
current = oer.load_records(root, current=True, validate=True)
```

`append_record` validates against the record's own version, takes the project-wide lock shared with the CLI, fills
generated fields and returns the ID; with `if_absent=True` an identical retry is a no-op and conflicting content is an
error. The input dictionary is not modified. These two functions are the supported Python entry points; other helpers are implementation details. `load_records(..., current=True)` drops superseded records; `validate=True` checks schema, semantic constraints and duplicate IDs before filtering. It returns a list, not a streaming iterator. For consistent reads, use a stable snapshot or pause writers. The reference API is available from a checkout (not yet a separately distributed Python package).

## Branches, worktrees and the default shard

- `append` writes to the first entry of `record_files` unless `--shard` is given. Keep the shard for new records first,
  and list imported or archived shards after it.
- Shards are append-only, so two branches that both append to the same shard always conflict at the end of the file in
  Git. `init` writes `experiment-records/.gitattributes` with `records/**/*.jsonl merge=union`, which keeps the lines
  from both sides. For an existing project, add that line yourself. `init` also writes `.gitignore` for the `.oer.lock`
  file. Use `--no-git-files` to skip both.
- Run `validate` after every merge. A union merge can produce a duplicate ID when the same record, for example an
  idempotent import, was appended on both branches. `validate` says whether the copies are identical, in which case
  keep one, or conflicting.
- The advisory lock covers one checkout. Writers in different worktrees do not coordinate through it; they rely on
  unique IDs and the merge rule above.
- `--where` paths are split on dots. A key that itself contains dots, such as the extension namespace
  `org.example.ml`, still resolves: `--where extensions.org.example.ml.seed=42`.

## For agent developers

Distribute the portable skill or equivalent instructions. Record important attempts consistently, including unsuccessful ones. Integrate with the existing execution loop rather than relying on a human to fill a form. Avoid high-volume low-value logs.

## For voluntary sharing

Only after review, keep public metadata in the same project or in a separate public record repository. If desired, use the GitHub topic open-experiment-records and opt into discovery in the manifest with a metadata license. An external search index is not required.

Share real examples or implementation feedback via issues or pull requests. We want practical evidence about missing fields, excess complexity and actual reuse. No registration gate, central data upload, token, or mandatory service.

## Suggested early indicators

- Independent projects writing valid records and using them across sessions.
- Time to first useful record.
- Past attempts found and avoidable reruns prevented.
- Fraction of meaningful failed or negative attempts retained.
- Evidence references that a later user can resolve.

Counts alone are not success metrics. Avoid incentivizing agents to generate useless records just to inflate adoption.
