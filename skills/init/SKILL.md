---
description: Create a local experiment-records/ directory (manifest + first shard) in the current project. Private by default (indexing none).
argument-hint: "[project title]"
disable-model-invocation: true
---

Initialize Open Experiment Records in this project.

1. If `experiment-records/manifest.json` already exists here or in a parent directory, stop and report it — never overwrite.
2. Title: use `$ARGUMENTS` if given; otherwise derive a short title from the project (README, directory name) and say which you used.
3. Run: `"${CLAUDE_PLUGIN_ROOT}/scripts/oer" --root experiment-records init --title "<title>"`
4. Report the created paths and format version (new projects default to 0.3; explicitly select 0.1 or 0.2 if requested). Mention that records stay local (`indexing: none`) and that committing them to git is the
   user's choice; do not enable indexing or add a metadata licence unless the user explicitly asks.
5. If the project already has experiment history (logs, ledgers, result tables, notes), offer to convert what can be
   verified into records, referencing the existing files instead of copying them (see the
   open-experiment-records skill).
