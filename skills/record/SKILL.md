---
description: Record an experiment, run or failure in this project's Open Experiment Records (successes and failures alike), with metrics and references to evidence.
argument-hint: "[what to record]"
---

Record in the project's experiment memory: $ARGUMENTS (if empty, record the meaningful experimental work done in this
session that is not yet recorded — search first to avoid duplicates).

Rules (Open Experiment Records):
- One self-contained `experiment` record per meaningful attempt (`status`: planned / completed / failed / aborted).
  Add `run` records (with a `run_of` link to the experiment ID) only when individual executions matter.
- `outcome` (positive / negative / mixed / inconclusive) only when the intended test completed and a stated hypothesis
  or criterion was assessed. A crash, OOM or timeout is `status: failed` with `failure_type` (implementation,
  numerical, resource, data, environment, other) — never a negative outcome.
- Metrics: real measured values only, with `unit` and `context` (dataset/split, n, baseline, uncertainty).
- Evidence: reference existing files by project-relative `path` (or `uri`) with a `role`
  (code, data, log, report, environment, model, other); do not copy artifacts. Add `provenance`
  (agent, model, code_commit, …) when known. Never include secrets, credentials or private data.
- Corrections are new records with a `supersedes` link; never edit existing lines.

Steps:
1. Write the JSON object (omit `id`, `project_id`, `format_version`, `created_at`; the CLI fills them) and append it:
   `"${CLAUDE_PLUGIN_ROOT}/scripts/oer" append - <<'JSON'` … `JSON`. The command prints the new ID; use it for links.
2. Run `"${CLAUDE_PLUGIN_ROOT}/scripts/oer" validate` and report the saved titles and IDs.
