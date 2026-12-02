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

### Enable it in each project

A project-scoped install enables the plugin only for the project in which it was installed. To use the installed
plugin in another project, enable it there in `.claude/settings.json` (commit this file if collaborators should get
the plugin too), then restart Claude Code in that project:

```json
{
  "extraKnownMarketplaces": {
    "open-experiment-records": {"source": {"source": "github", "repo": "hiroshi75/open-experiment-records"}}
  },
  "enabledPlugins": {"open-experiment-records@open-experiment-records": true}
}
```

Alternatively, run `/plugin install open-experiment-records@open-experiment-records` again from that project, or
install it at user scope to enable it everywhere. Enabling the plugin does not create `experiment-records/`; use
`/open-experiment-records:init`.

## What it adds

| Component | Purpose |
| --- | --- |
| Skill `open-experiment-records` | The portable procedure: search before experiments, record after, distinguish failures from negative outcomes, link findings to evidence, never publish |
| `/open-experiment-records:init [title]` | Create `experiment-records/` (user-invoked only; refuses to overwrite) |
| `/open-experiment-records:search <terms>` | Look up prior attempts, failed runs, negative results and findings before planning |
| `/open-experiment-records:record [what]` | Append experiment / run / failure records |
| `/open-experiment-records:finding <claim>` | Record a cross-experiment finding with `supported_by` links |
| `/open-experiment-records:validate` | Validate against the schemas |
| SessionStart hook | Read-only. If the project has `experiment-records/manifest.json`, adds aggregate counts (no titles or free text) to the session context. A bounded scan of up to 64 shards, 2 MiB and approximately 2 s may be partial. If the user's source registry lists other projects that may be read into this one, adds their number and total record count (no names, titles or free text; bounded to 16 projects and about 3 s). Silent otherwise. Standard library only; 10 s hook timeout |
| `scripts/oer` | Launcher for `tools/records.py`: finds the nearest `experiment-records/`, then uses a Python that already has `jsonschema`, else `uv run --with`, else a private venv in `${OER_HOME:-~/.cache/open-experiment-records}` |

## Calling the CLI from a shell or worktree

The SessionStart hook can report the installed launcher path (Bash-quoted). This may disclose a local username or directory to the model context; set OER_SESSION_CLI_PATH=0 in the hook environment to omit it. Do not interpolate untrusted strings into shell code.

Use an explicitly configured checkout or installed launcher and pass --root /path/to/experiment-records before the subcommand. Discovery stops at the nearest Git checkout boundary, including a worktree's .git file.

## Privacy

The plugin stores records locally and does not push, publish, enable indexing or set a metadata license. Initialization and recording commands do write local files. The SessionStart summary and optional launcher path enter Claude's session context; explicit searches and agent reads can expose record content to the configured model provider under its data policies. Set OER_SESSION_SUMMARY=0 in the hook environment to disable the summary. The launcher may download dependencies or Python from package repositories if not already installed. Review your model provider and dependency policy before use with sensitive projects. The format's indexing setting is not a model-context privacy control. Cross-project reads (`search --sources`, the `show`/`resolve` fallback) only use projects the user has registered in `${XDG_CONFIG_HOME:-~/.config}/open-experiment-records/sources.json` (override with OER_SOURCES); register a sensitive project with `--isolated`, or not at all, to keep its records out of other projects' sessions.

## Updating and using v0.3

Refresh the marketplace and update the installed plugin using Claude Code's plugin management interface. Restart or reload Claude Code as required by your version.

Claude Code caches an installed plugin by the `version` in `.claude-plugin/plugin.json`. Maintainers: bump that version in every change that alters a shipped file (skills, hooks, `scripts/`, `tools/records.py`, `schema/`); otherwise `claude plugin update` reports the plugin as already up to date and keeps the old cached copy, and users do not receive the change.

New projects use v0.3 by default. Existing v0.1 and v0.2 projects continue to work without migration. To opt into v0.3, run the bundled launcher with `upgrade` (or use `python tools/records.py --root /path/to/experiment-records upgrade` from a checkout). The command validates existing records and changes only the manifest version. The agent must not upgrade an existing project without permission.

## Project-specific automation

The plugin is generic. Projects with their own trainers or job queues can call the CLI (`append -`) or write JSONL
directly from their code; use UUIDv5 from a stable key and `append --if-absent -` to retry identical records without duplication. Conflicting content is rejected. Concurrent direct writers must coordinate; the CLI uses a project-level advisory lock and leaves a .oer.lock file, which should be ignored in Git.
