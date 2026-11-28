---
description: Record an experiment, run or failure in this project's Open Experiment Records (successes and failures alike), with metrics and references to evidence.
argument-hint: "[what to record]"
---

Record in the project's experiment memory: $ARGUMENTS (if empty, record the meaningful experimental work done in this
session that is not yet recorded — search first to avoid duplicates).

Rules (Open Experiment Records):
- Read the manifest first. Write records supported by its format version (0.1, 0.2 or 0.3). Never upgrade without user approval.
- One self-contained `experiment` record per meaningful attempt (`status`: planned / completed / failed / aborted; paused in 0.3).
  Add `run` records (with a `run_of` link to the experiment ID) only when individual executions matter.
- `outcome` (positive / negative / mixed / inconclusive) only when the intended test completed and a stated hypothesis
  or criterion was assessed. A crash, OOM or timeout is `status: failed` with `failure_type` (implementation,
  numerical, resource, data, environment, other) — never a negative outcome.
- Metrics: real measured values only, with `unit` and `context` (dataset/split, baseline, method). In 0.2 and later, use `n`, `stderr` and the complete `ci_low`/`ci_high`/`ci_level` group when available, and describe the uncertainty method. Use `started_at`/`ended_at` for actual activity times if known.
- Evidence: reference existing files by project-relative `path` (or `uri`) with a `role`
  (code, data, log, report, environment, model, other); do not copy artifacts. Add `provenance`
  (agent, model, code_commit, …) when known. Never include secrets, credentials or private data.
- In 0.2, link a baseline with `compares_with` and a plan with `executes` when applicable. For late outcome judgments, use a finding with `assesses` and supporting evidence, not a replacement execution record.
- In 0.3, use resumes for continuation after a pause, revises for a changed judgment, metric labels for dimensions, evidence fragment for a part of an artifact, and provenance.capture/import for retrospective records. Do not invent timestamps; date-only values are supported. A source-reported scientific verdict requires outcome_basis=reported and direct evidence.
- Corrections are new records with a `supersedes` link (`revises` in 0.3 when new evidence changed a judgment); never edit existing lines. `"${CLAUDE_PLUGIN_ROOT}/scripts/oer" amend <id> --set path=value [--relation revises] --note "why"` writes the complete replacement for you. Afterwards run `… stale` and amend findings that should cite the current record. For deterministic imports, use a stable UUID and `append --if-absent -`.

Steps:
1. Write the JSON object (omit `id`, `project_id`, `format_version`, `created_at`; the CLI fills them) and append it:
   `"${CLAUDE_PLUGIN_ROOT}/scripts/oer" append - <<'JSON'` … `JSON`. The command prints the new ID; use it for links.
2. Run `"${CLAUDE_PLUGIN_ROOT}/scripts/oer" validate` and report the saved titles and IDs.
