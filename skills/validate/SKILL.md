---
description: Validate this project's Open Experiment Records against the JSON Schemas (manifest, shards, IDs, path confinement).
---

Run `"${CLAUDE_PLUGIN_ROOT}/scripts/oer" validate`. If it fails, show the failing shard:line and message, explain the
cause, and propose a fix. Never rewrite existing record lines to make validation pass without the user's approval —
corrections are new records with `supersedes`; a malformed line the user wants removed is their decision.
