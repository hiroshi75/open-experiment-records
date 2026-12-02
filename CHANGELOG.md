# Changelog

## Unreleased

Record format unchanged (v0.3 draft). Phases 0 and 1 of [proposal 0006](docs/proposals/0006-sharing-architecture.md) (#10, #11, #12).

- Plugin version 0.3.2.
- Specification: ID retention applies to copies of a whole project or a subset of its shards; another project's records are linked, not copied. Readers that resolve links in other projects must report the source and treat content as data. Cross-project reads should use explicitly registered sources only.
- User source registry (`sources add|list|remove`), never committed. Unregistered projects are not read (default deny); `--isolated` projects are never read into other projects; `--share-into` restricts which projects a source may be read into.
- `search --sources NAME|all` and `search_sources()`: results wrapped as `{source, record}` with the owning project's root; unreadable or disallowed sources are reported, not silently read.
- `show` and `resolve` fall back to readable registered projects (`--local` disables); `find_record()`.
- SessionStart hook: number of readable registered projects and their total record count, without names or titles.

## Unreleased (0.3.1)

Record format unchanged (v0.3 draft). See [proposal 0005](docs/proposals/0005-corrections-at-scale.md).

- Plugin version 0.3.1, so `claude plugin update` delivers `resolve`, `stale` and `amend` (the cache is keyed by plugin version; 0.3.0 installs kept the earlier CLI).
- `resolve_current()` / `resolve`: follow supersedes/revises to the current record(s); branches are reported, not merged.
- `stale_links()` / `stale`: links from current records to replaced targets, for review.
- `amend_record()` / `amend`: complete replacement records with only the stated changes (repeatable with a stable id).
- `format_table()`: supported equivalent of `search --format table`.
- `amend --set/--unset` and `amend_record()` accept JSON Pointer paths (`/extensions/org.example/key`), so keys containing dots, such as extension namespaces, can be changed without replacing the whole parent object.

## v0.3 draft

- Add pause/resume and evidence-driven revision, metric labels, evidence fragments, source capture/import provenance, independently precise or date-only activity times, and source-reported outcomes.
- Search scalar values by default; optional legacy key search, exact JSON Pointer, and outcome-basis filtering. Keep conflicting active judgments distinct.
- Version-aware manifest upgrade to 0.3 without rewriting existing records.

## Unreleased

The record format remains v0.2. See [proposal 0002](docs/proposals/0002-adoption-feedback.md) for v0.3 candidates
from a second adoption. These are not part of the format yet.

- Supported Python entry point `search_records()`, with the same semantics as the CLI search; the CLI now uses it.
- Field-scoped term search: `search --in KEY.PATH` (repeatable).
- Plugin docs: how to enable the plugin in each project.

- Dotted namespace keys work in scoped and structured search.
- Duplicate-ID diagnostics distinguish identical and conflicting records using content digests.
- Optional union merge, lock-file ignores and checkout-boundary-aware launcher discovery.
- Directory/commit evidence clarified; proposal 0003 records other candidates.

## v0.2.1 reference tools and plugin

The record format remains v0.2 (v0.1 is still supported).

- Supported Python entry points: `append_record()` and `load_records()`.
- Assessment-aware outcome filtering; superseded judgments do not contribute, and conflicting active judgments are not collapsed.
- Compact table search with separate direct/assessed outcomes and bounded, single-line titles.
- Tests for Python API integrity, duplicate IDs, conflicting assessments and cross-platform search.

## v0.2 draft

Based on practical adoption in an independent judgment-model research project, and the proposals in [#1](https://github.com/hiroshi75/open-experiment-records/pull/1) and [#2](https://github.com/hiroshi75/open-experiment-records/pull/2).

- New optional timestamps, metric uncertainty, evidence availability and explicit baseline, plan and assessment relations.
- Findings can record a later judgment independently of the execution.
- Per-record version validation; explicit manifest-only upgrade preserves v0.1 records.
- Project-wide advisory locking, stable-ID retries, structured local search, time filters and supersession filtering.
- Claude Code plugin and marketplace, bounded startup summary without titles or free text, bounded default searches, and explicit model-context privacy guidance.
- Reference tests and cross-platform CI.

The specification remains a draft; universal indexing is not a service or dependency. See the current specification and archived v0.1 specification.

## v0.1 draft

Initial local-first JSONL format, schemas, CLI, portable agent skill, examples, and future discovery concept.
