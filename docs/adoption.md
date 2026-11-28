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

NS = uuid.UUID("...")  # one fixed namespace per project
rid = str(uuid.uuid5(NS, "run:eval:exp-12:dev:2026-11-28T17:01:02Z"))   # stable key → idempotent retries
oer.append_record("experiment-records", {"id": rid, "kind": "run", "title": "exp-12 on dev", "status": "completed",
                                         "summary": "...", "links": [{"relation": "run_of", "target": exp_id}]},
                  if_absent=True)
current = oer.load_records("experiment-records", current=True)
```

`append_record` validates against the record's own version, takes the project-wide lock shared with the CLI, fills
generated fields and returns the ID; with `if_absent=True` an identical retry is a no-op and conflicting content is an
error. `load_records(..., current=True)` drops superseded records.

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
