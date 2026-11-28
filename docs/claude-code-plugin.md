# Claude Code plugin

This repository is also a Claude Code plugin marketplace. The plugin root is the repository root, so the plugin's
skill, specification, schemas and CLI are the same files as everywhere else — nothing is duplicated.

## Install

```text
/plugin marketplace add hiroshi75/open-experiment-records
/plugin install open-experiment-records@open-experiment-records
```

From a shell: `claude plugin marketplace add hiroshi75/open-experiment-records` then
`claude plugin install open-experiment-records@open-experiment-records`. For a local checkout during development:
`claude --plugin-dir /path/to/open-experiment-records`.

## What it adds

| Component | Purpose |
| --- | --- |
| Skill `open-experiment-records` | The portable procedure: search before experiments, record after, distinguish failures from negative outcomes, link findings to evidence, never publish |
| `/open-experiment-records:init [title]` | Create `experiment-records/` (user-invoked only; refuses to overwrite) |
| `/open-experiment-records:search <terms>` | Look up prior attempts, failed runs, negative results and findings before planning |
| `/open-experiment-records:record [what]` | Append experiment / run / failure records |
| `/open-experiment-records:finding <claim>` | Record a cross-experiment finding with `supported_by` links |
| `/open-experiment-records:validate` | Validate against the schemas |
| SessionStart hook | Read-only. If the project has `experiment-records/manifest.json`, adds a short summary (counts, failures, outcomes, five most recent titles) to the session context. Silent otherwise. Standard library only; 10 s timeout |
| `scripts/oer` | Launcher for `tools/records.py`: finds the nearest `experiment-records/`, then uses a Python that already has `jsonschema`, else `uv run --with`, else a private venv in `${OER_HOME:-~/.cache/open-experiment-records}` |

## Privacy

The plugin reads local files only. It never pushes, uploads, enables indexing or sets a metadata licence; the skill
tells the agent to ask before doing any of these. Records remain wherever the project keeps them.

## Project-specific automation

The plugin is generic. Projects with their own trainers or job queues can call the CLI (`append -`) or write JSONL
directly from their code; deterministic IDs (UUIDv5 from a stable key) make such hooks idempotent.
