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

To search from code with the CLI's semantics (filters, `current`, `assessed`, field-scoped terms):

```python
rows = oer.search_records(root, ["timeout"], kind="run", status="failed", current=True)
hits = oer.search_records(root, "temperature", fields=["title", "summary"], limit=20)
print("\n".join(oer.format_table(root, hits)))           # same lines as search --format table
```

Corrections stay immutable full records; `amend_record` writes them for you, copying the target and changing only
what you name. `resolve_current` and `stale_links` find what currently stands for a record and which links still cite
a replaced one:

```python
new = oer.amend_record(root, old_id, set_fields={"status": "paused"}, note="0.2 could not express a pause",
                       id=str(uuid.uuid5(ns, "example:migrate:" + old_id)), if_absent=True)  # repeatable
oer.resolve_current(root, old_id)          # -> [new]
for s in oer.stale_links(root):            # findings still citing replaced records
    print(s["record"], s["relation"], s["target"], "->", s["current"])
```

When a new format version can state an old record's meaning more precisely, re-expressing it is optional; if you do,
amend with `supersedes` and a note naming the reason (no evidence changed, so not `revises`).

Paths in `set_fields`/`unset` (`--set`/`--unset`) are dotted (`provenance.capture`) or JSON Pointers for keys that
contain dots, such as extension namespaces: `--unset /extensions/org.example/key`. They address object keys; a list is
replaced as a whole.

`append_record` validates against the record's own version, takes the project-wide lock shared with the CLI, fills
generated fields and returns the ID; with `if_absent=True` an identical retry is a no-op and conflicting content is an
error. The input dictionary is not modified. `append_record`, `load_records`, `search_records`, `format_table`, `resolve_current`, `stale_links` and `amend_record` are the supported Python entry points; other helpers are implementation details. `load_records(..., current=True)` drops superseded records; `validate=True` checks schema, semantic constraints and duplicate IDs before filtering. It returns a list, not a streaming iterator. For consistent reads, use a stable snapshot or pause writers. The reference API is available from a checkout (not yet a separately distributed Python package). `search_records()` returns unchanged records as a list, defaults to 20 matches just like the CLI, and accepts `limit=0` for unlimited results. It validates filter arguments, not the scientific claims. Use an explicit limit for agent context.

## Branches, worktrees and the default shard

- Append writes to the first entry of record_files unless --shard is given.
- Init creates a record-root .gitignore for the lock without overwriting existing files. Opt into --git-union-merge to also create .gitattributes with records/**/*.jsonl merge=union. Prefer separate shards for independent worktrees. Union merge can silently combine incompatible edits; use it only on append-only shards.
- Review the merge diff and run validate after every merge. Verify expected IDs are retained. Identical duplicate records can be deduplicated; conflicting content requires investigation.
- The lock coordinates writers in one checkout, not different worktrees. Use unique IDs, coordinate manifest edits and pass --root explicitly.
- --where and --in resolve dotted keys such as extensions.org.example.ml.seed. Shorter splits have precedence when both fully resolve. Lookup does not automatically traverse arrays.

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

## Historical imports (v0.3)

Record reconstructed observations with provenance.capture=retrospective, date-only activity times when only the date is known, and provenance.import.key (optional namespace if asserting UUIDv5 derivation). A source-reported verdict needs outcome_basis=reported and direct evidence; do not infer a verdict from an ambiguous failure. For repeated imports choose stable keys and append --if-absent. Use an explicit migration to v0.3; do not rewrite existing record IDs.
