# Changelog

## Unreleased (reference tools; no format change)

- `--where` (and the internal path lookup) resolves keys that contain dots, so namespaced extensions such as
  `extensions.org.example.ml.seed` can be filtered. Before, such paths silently matched nothing.
- `init` writes `.gitignore` (`.oer.lock`) and `.gitattributes` (`merge=union` for shards) in the record root;
  `--no-git-files` opts out. Appends on two branches now merge without conflict.
- `validate` explains duplicate IDs as identical (e.g. after a merge; keep one copy) or conflicting.
- The SessionStart hook prints the shell-usable launcher path; docs show a project wrapper for shells and worktrees.
- Proposal 0003 (discussion): source-stated verdicts for retrospective records, and commit-only evidence.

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
