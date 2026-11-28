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
| SessionStart hook | Read-only. If the project has `experiment-records/manifest.json`, adds aggregate counts (no titles or free text) and the shell-usable launcher path to the session context. A bounded scan of up to 64 shards, 2 MiB and approximately 2 s may be partial. Silent otherwise. Standard library only; 10 s hook timeout |
| `scripts/oer` | Launcher for `tools/records.py`: finds the nearest `experiment-records/`, then uses a Python that already has `jsonschema`, else `uv run --with`, else a private venv in `${OER_HOME:-~/.cache/open-experiment-records}` |

## Calling the CLI from a shell or a worktree

`${CLAUDE_PLUGIN_ROOT}` is set only while a plugin skill or hook runs. An agent's ordinary Bash calls, project scripts
and worktrees do not see it, and the installed copy lives under a versioned cache path. The SessionStart hook therefore
also prints the absolute launcher path (`CLI for shell use: ".../scripts/oer"`). The path names the plugin's installed
files and carries no record content. For a fixed path inside your project, a small wrapper works:

```sh
#!/usr/bin/env bash
# scripts/oer in your project: run the newest installed plugin CLI on this checkout's records
set -euo pipefail
base="$HOME/.claude/plugins/cache/open-experiment-records/open-experiment-records"
oer="${CLAUDE_PLUGIN_ROOT:-$base/$(ls -1 "$base" | sort -V | tail -1)}/scripts/oer"
exec "$oer" --root "$(cd "$(dirname "$0")/.." && pwd)/experiment-records" "$@"
```

Pass `--root` explicitly as above when the wrapper may run from a nested directory or a worktree that sits inside the
main checkout. Otherwise the nearest `experiment-records/` found upward may belong to a different checkout.

## Privacy

The plugin stores records locally and does not push, publish, enable indexing or set a metadata license. Initialization and recording commands do write local files. The SessionStart summary enters Claude's session context; explicit searches and agent reads can expose record content to the configured model provider under its data policies. Set OER_SESSION_SUMMARY=0 in the hook environment to disable the summary. The launcher may download dependencies or Python from package repositories if not already installed. Review your model provider and dependency policy before use with sensitive projects. The format's indexing setting is not a model-context privacy control.

## Updating and using v0.2

Refresh the marketplace and update the installed plugin using Claude Code's plugin management interface. Restart or reload Claude Code as required by your version.

New projects use v0.2 by default. Existing v0.1 projects continue to work without migration. To opt into v0.2, run the bundled launcher with `upgrade` (or use `python tools/records.py --root /path/to/experiment-records upgrade` from a checkout). The command validates existing records and changes only the manifest version. The agent must not upgrade an existing project without permission.

## Project-specific automation

The plugin is generic. Projects with their own trainers or job queues can call the CLI (`append -`) or write JSONL
directly from their code; use UUIDv5 from a stable key and `append --if-absent -` to retry identical records without duplication. Conflicting content is rejected. Concurrent direct writers must coordinate; the CLI uses a project-level advisory lock and leaves a .oer.lock file, which should be ignored in Git.
