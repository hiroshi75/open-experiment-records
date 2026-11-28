# Proposal 0002 — feedback from a second adoption: candidates for v0.3 and reference-tool fixes

Status: **proposed** (not normative). This PR ships only the reference-tool changes in §B. They do not change the
record format. The format changes in §A are put up for discussion. If they are accepted, they would become a v0.3
draft with schemas, tests and examples, following CONTRIBUTING.

## Where these came from

A second, independent project adopted v0.2. It is a private, agent-driven data-curation pipeline. The pipeline keeps
its own SQLite registry of versioned entities: pilots, selection decisions, releases, learning snapshots and durable
tasks. It also has a run log and a budget ledger. Its staged releases are rebuildable.

Adoption had three parts:

- converting about a day of history into ~50 records, by deterministic derivation from the registry plus hand-written
  records for events the registry does not hold;
- syncing after every pipeline command, so that every result is recorded, success or failure;
- searching before planning, so that unnecessary repeats are avoided.

Everything worked within v0.2. The items below are the places where the adopter fell back to free text, to
`extensions`, or to reference-tool internals.

Each format item follows CONTRIBUTING: the user problem, why the existing fields cannot represent it, and the cost to
existing readers. Every proposed change is **additive and optional**. New enum values, relations and fields would be
rejected under `format_version` 0.1 and 0.2, so older readers are never surprised.

## A. Format candidates (v0.3)

### A1. Status for paused executions: `paused`

**Problem.** Pipelines that wait for a human or agent decision stop part-way through and resume later. One pilot
round, for example, wrote its metrics before any extraction answer arrived, then stopped at "needs decision". The
adopter recorded it as `aborted`. But nobody intentionally stopped it, and it was not a failure.

**Why existing fields are not enough.**
- `planned` claims that nothing ran.
- `failed` implies an error and invites a `failure_type`.
- `aborted` means "intentionally stopped".

None of them says "suspended, awaiting input; may resume". That distinction matters for search. An agent that sees
`aborted` may conclude that the idea was given up.

**Proposal.**
- Add `paused` to `status` for experiment and run records.
- `outcome` and `failure_type` are not allowed with `paused`.
- When work resumes, it is a new record linked with `extends` (or `executes` if the paused record was a plan). The
  paused record is never mutated.

**Cost.** A new enum value requires a version bump. Readers that switch on `status` need a branch for it.

### A2. Distinguish revision from correction: `revises`

**Problem.** Registry entities get new versions for two different reasons:

- *correction*: the earlier version was wrong, e.g. a bug decided it;
- *revision*: the earlier version was right given its evidence, and new evidence changed the decision, e.g.
  "hold" after round 1 became "skip" after round 2.

Both are currently expressed with `supersedes`. Then `search --current` hides the round-1 judgement, and an auditor
counting errors cannot tell a corrected mistake from a normal update.

**Why existing fields are not enough.**
- `supersedes` is defined as "corrects or replaces", and the difference is only in a free-text link `note`.
- `extends` does not say that the target is no longer the current judgement.

**Proposal.**
- Add the relation `revises`: "replaces the target as the current statement because of new evidence or changed
  conditions; the target was not wrong for its own evidence."
- `--current` hides targets of both `supersedes` and `revises`.
- Table output may mark them differently, e.g. `corrected` vs `revised`.
- Keep `supersedes` for corrections.

**Cost.**
- A new relation value.
- v0.2 readers that do not know it would show revised records as current, so it needs a version bump.

### A3. A conventional place for the import key

**Problem.** §3 recommends UUIDv5 from a project-controlled stable key for repeatable imports. But the key itself has
no home. Without it, a reader cannot go from a record back to the source entity it was derived from, such as
"registry Decision X, version 2". A re-importer cannot check which keys are already present without recomputing every
UUID.

**Why existing fields are not enough.**
- `extensions` works, and the adopter used `extensions["<its namespace>"].key`.
- But each adopter will invent a different namespace, so generic tools cannot use the key.

**Proposal (extensions-first, as CONTRIBUTING asks).** Document a reserved, optional extension:

```json
"extensions": {"org.openexperimentrecords.import": {"key": "decision:dec-42:v2", "source": "registry"}}
```

- `key` is the exact string hashed into the UUIDv5.
- `source` is a free-text label.

If adoption shows it is used everywhere, promote it to a core field later.

**Cost.** None for the format; this is documentation only. The reference CLI could later add `show --key`.

### A4. Locating a part of an evidence artifact: `fragment`

**Problem.** Evidence often lives *inside* a file:

- one row of a SQLite database;
- a section of a report;
- a line range of a log;
- a table cell in a release.

The adopter wrote locators such as "registry entity Decision/dec-…, version 2" into `description`. That text cannot be
used by machines. `uri` fragments work only when the evidence is a URI, and a project-relative `path` has no fragment
syntax.

**Proposal.**
- Add an optional `fragment` string to the evidence entry.
- It is an artifact-specific locator, interpreted relative to the artifact, for example `#section-4`, `L120-L180`,
  `table=entities;kind=Decision;id=dec-42;version=2` or `sheet=HEA;row=17`.
- The specification gives no grammar. Writers SHOULD explain non-obvious locators in `description`.
- `sha256` still refers to the whole artifact.

**Cost.** One additive optional string.

### A5. Dimensions on metrics: `labels`

**Problem.** A learning snapshot reports the same quantities for several items. Here those were prior, posterior and
actual yield per candidate. With only `name`, the adopter encoded the dimension into the name, as in
`posterior_valid:<candidate>`. That breaks grouping and search by metric name. Searching by `--where
metrics.name=...` no longer finds the family.

**Why existing fields are not enough.**
- `context` is free text.
- `parameters` belongs to the whole record, not to one metric.

**Proposal.**
- Add an optional `labels` object to the metric entry, mapping strings to strings, for example
  `{"candidate": "c-17", "split": "dev"}`.
- Same `name` plus different `labels` means the same quantity for different units of analysis.
- Labels do not establish comparability; §6 still applies.

**Cost.** One additive optional object.

### A6. Retrospective capture and time precision

**Problem.** When a history is converted, `created_at` is the conversion time. `started_at` / `ended_at` are often
known only to the minute or the day, or are reconstructed from logs. Some converted records summarise events that
were never captured live. Readers cannot tell a live record from a reconstruction.

**Proposal.**
- Add the optional `provenance.capture` field: `live` (written during or right after the activity) or `retrospective`
  (reconstructed later from logs, notes or other records).
- Add the optional `time_precision` field: `exact`, `minute`, `day` or `approximate`. It applies to `started_at` and
  `ended_at`.

**Cost.** Additive optional fields.

### A7. Clarification (no schema change): directory paths as evidence

Adopters naturally cite directories, such as a `tests/` folder or an audit directory. The specification does not say
whether `path` may name a directory. Proposed wording for §6: "A `path` MAY name a directory; `sha256` then MUST NOT be
given."

## B. Reference-tool changes in this PR (no format change)

1. **Supported `search_records()` Python entry point.** Adopters that search from code had to import implementation
   details (`superseded_ids`, `assessed_outcomes`, `table_line`).
   - `search_records(root, query, *, kind, status, outcome, tag, where, since, current, assessed, fields, limit)`
     returns unchanged records as a list, with exactly the CLI's semantics.
   - The CLI now uses the same code path.
2. **Field-scoped term search: `search --in KEY.PATH`** (repeatable).
   - Whole-record substring search matched incidental text. For example, a release run whose stored use-task question
     contained "room temperature" matched a search for temperature findings.
   - `--in title --in summary` restricts where the terms must occur.
   - The default is unchanged.
3. **Plugin documentation: enabling per project.**
   - A project-scoped install enables the plugin only in the project where it was installed.
   - A second project must be enabled with `.claude/settings.json`, which the adopter discovered by inspection.
   - The docs now show the snippet.

Tests: `tests/test_search_api.py`, with synthetic fixtures only.

## Maintainer disposition (review of proposal, not normative)

- A1 paused: defer pending evidence across more projects. The execution log is not a workflow scheduler; first define whether resumed attempts are separate executions and how active state is determined.
- A2 revises: promising for separating a correction from a change in judgment; defer schema change until replacement scope, competing revisions, and cycles are defined.
- A3 import key: trial as an optional documented extension, never required; avoid exposing sensitive source keys.
- A4 evidence fragment and A5 metric labels: promising optional candidates for v0.3; collect independent examples and define interoperability semantics before changing the core schema.
- A6 capture/time precision: useful for historical imports. Prefer per-timestamp precision or omission of unknown timestamps over invented times; design in a separate proposal.
- A7 directory evidence: documentation clarification is appropriate. Commit-level evidence is discussed in proposal 0003.

The current merge concerns the reference tools only. No new v0.3 fields or enum values are accepted into the format.

## C. Observations that need no change

- Deterministic derivation from an existing registry worked well. Each new entity version became a record that
  supersedes the previous one, and retries were idempotent through `append --if-absent`. Item A2 is the only friction.
- Assessment findings with `assesses` + `outcome` cleanly separated a capacity decision from a quality judgement: the
  candidate met its criteria but was held for lack of a build slot.
- Execution failures recorded as `failed` / `aborted` with `failure_type` were never confused with negative outcomes.
