# Proposal 0003 — retrospective verdicts, commit-only evidence, value-only search

Status: **proposed** (not normative). The reference-tool fixes in the same PR change no format. This document puts
three further items up for discussion. It does not repeat the candidates in proposal 0002 (#4): `paused`, `revises`,
the import-key extension, evidence `fragment`, metric `labels`, `capture` / `time_precision`, and directory paths.

## Where these came from

A third adoption: a computational research project whose agents had kept two free-text Markdown logs, a dated
experiment log (about 50 entries) and a findings log for a paper (about 70 entries). Both logs were converted
deterministically into v0.2 records (UUIDv5 from the source file and the entry's first line). Each record is linked
to the source lines, the commit and the reports cited. New work is recorded live.

## B1. Verdicts stated by the source: `outcome_basis`

**Problem.**
- Converted entries often state a verdict: "failed", "no improvement over the baseline", "not significant".
- They rarely state a separate hypothesis or criterion.
- §5 ties `outcome` to "the record's stated hypothesis or success criterion". An honest importer therefore omits
  `outcome`.
- As a result, `search --outcome negative` cannot find any of the converted history. Avoiding repeats of failed ideas
  is the main reason to import that history in the first place.
- The adopter fell back to a lexical tag, `reports-negative-or-failure`. Generic tools cannot interpret it.

**Why existing fields are not enough.**
- Writing a hypothesis after the fact invents a criterion the original authors did not record.
- A v0.2 finding with `assesses` + `outcome` is a new judgment. It is not a faithful transcription of the source's
  own verdict, and one finding per entry doubles the record count.

**Proposal.**
- Add an optional `outcome_basis` field, allowed only together with `outcome`:
  - `criterion` (the default when absent): assessed against the stated hypothesis or criterion, as today;
  - `reported`: transcribed from the source's own verdict and not re-assessed by the writer.
- The summary SHOULD quote or paraphrase the verdict.
- `search --outcome` matches both bases. Table output marks reported outcomes, for example `own=negative(r)`.

**Cost.**
- One additive enum field.
- v0.2 readers would treat reported outcomes as criterion-based, so this needs a version bump.

## B2. A commit as evidence

**Problem.**
- Preregistration and freeze steps are often a single commit, for example "the analysis plan committed before the
  data was read".
- The commit is the evidence. No single file is.
- An evidence entry requires exactly one of `path` or `uri`. The adopter therefore put commit hashes in an extension,
  where readers do not look for evidence.

**Why existing fields are not enough.**
- `path: "."` with `git_commit` validates, but its meaning ("the whole tree at this commit") is undocumented.
- A forge URI ties the record to one hosting service and to network access, and is not available for local-only
  repositories.

**Proposal.**
- Document `path: "."` (the project root) with `git_commit` as "the repository state at that commit". Optionally give
  it a role such as `code` or `other`.
- No schema change.
- Readers MAY render it as a commit reference.

**Cost.** Documentation only. Note the interaction with 0002 A7 (directory paths, no `sha256`).

## B3. Default term search should match values, not key names

**Problem.**
- Term search runs over the serialized record, including JSON keys.
- Terms that are also field names therefore match almost every record. Examples: `status`, `summary`, `metrics`,
  `evidence`, and `role` with every evidence entry.
- Searching for prior work on, say, "evidence calibration" returns every record that has an `evidence` array.

**Why existing options are not enough.** `--in` (#4) narrows the search to chosen fields. The default whole-record
search still matches key names.

**Proposal (tooling only).**
- The default term search matches string values and numbers rendered as text, at every depth, and never keys.
- `--where` remains the structural filter.
- This depends on the `_search` refactor in #4 and would follow it.

**Cost.** Results change for queries that relied on matching key names. That behaviour is unlikely to be intended.

## Maintainer review

B1 merits versioned source-reported verdicts without confusing execution failures with scientific outcomes. B2 is adopted as a clarification. B3 is appropriate for the next tools version with a compatibility option. The union merge driver is opt-in; the hook path can be disabled.

## Reference-tool fixes originally proposed (no format change)

1. `--where` resolves keys containing dots. §3 recommends dotted extension namespaces such as `org.example.ml`, but
   `--where extensions.org.example.ml.seed=42` previously split the namespace and matched nothing, silently.
2. `init` writes `.gitignore` (`.oer.lock`) and `.gitattributes` (`records/**/*.jsonl merge=union`).
   - Without the attributes file, appends on two branches always conflict at the end of the shard.
   - This happens routinely when parallel agents work in worktrees.
3. `validate` reports whether a duplicate ID has identical content (e.g. the same import appended on both sides of a
   merge) or conflicting content.
4. The SessionStart hook prints the shell-usable launcher path.
   - `${CLAUDE_PLUGIN_ROOT}` exists only inside plugin skills and hooks.
   - Agents' ordinary Bash calls could not find the versioned CLI without searching the plugin cache.
5. Documentation of the default shard (`record_files[0]`), the per-checkout scope of the lock, and a project wrapper.

Tests: `tests/test_tooling_feedback.py` (synthetic fixtures only). It includes a real two-branch Git merge, which
conflicts without the attributes file.
