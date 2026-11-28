# Changelog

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
