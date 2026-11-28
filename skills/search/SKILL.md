---
description: Search this project's Open Experiment Records for prior attempts, failed runs, negative results and findings before planning or re-running an experiment.
argument-hint: "<terms> [--kind experiment|run|finding] [--status failed] [--outcome negative] [--tag t]"
---

Search the project's experiment memory for: $ARGUMENTS

1. Run `"${CLAUDE_PLUGIN_ROOT}/scripts/oer" search $ARGUMENTS --limit 0` (case-insensitive AND substring search,
   JSONL output). If there are many hits, narrow with `--kind`, `--status`, `--outcome` or `--tag`. If the CLI
   supports them (`search --help`), `--where key.path=value`, `--since` and `--current` are also available.
2. Also check, when relevant to a planned experiment:
   - failed executions (`--status failed`) — fixes may already be known;
   - negative / mixed outcomes for the same idea;
   - findings (`--kind finding`) that already answer the question.
3. Summarize what was tried, under which conditions (data, split, model, parameters), with what result, and cite
   record titles/IDs and their evidence paths. Do not treat similar wording or equal metric names as comparable
   conditions.
4. Conclude: is the planned work new, an intentional replication (say why), or an unnecessary repeat?
If no `experiment-records/manifest.json` exists, say so and suggest `/open-experiment-records:init`.
