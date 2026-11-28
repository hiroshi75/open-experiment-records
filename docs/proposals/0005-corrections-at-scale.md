# Proposal 0005 — living with corrections: resolution, stale support, low-cost amendments, semantic migration

Status: **proposed**. This PR ships reference-tool additions (§B) that need no format change. §A asks for small
wording changes to the specification, for discussion only.

## Where these came from

The same private data-curation adoption as proposal 0002 moved from v0.2 to v0.3. The manifest upgrade itself was
trivial. The work was in re-expressing v0.2-era records whose meaning 0.3 can now state precisely:

- 6 replacements that were really revisions (`supersedes` → `revises`);
- 1 execution recorded as `aborted` that was really `paused`;
- 1 continuation that needed a `resumes` link.

The adopter had to write its own migration code for this. Every later adopter of every future version will need the
same thing.

## Problems observed

### P1. Support links silently point at replaced records

After the migration, `stale` (added in this PR) reports **5 of 59 records** whose `supported_by` links point to records
that have since been superseded or revised. Here is how that happens: a finding cites the round-1 judgement, the
judgement is later revised, and the finding still cites the old version.

- Nothing in the specification or the tools surfaces this.
- `search --current` hides the replaced target, but the finding that depends on it still looks current.
- The adopter had to write its own "which record currently stands for X" resolver.

### P2. A metadata-only correction costs a full manual copy

Records are immutable, and a correction is a complete new record. That is the right model, and readers need no
overlay logic. But in practice most corrections change one field: a status, a relation type or a unit. In this
migration, 8 full records (metrics, evidence, summaries) were rebuilt by hand-written code to change one field each.
Hand-copying invites drift between the original and its replacement, for example a re-derived summary that no longer
matches the original.

### P3. Semantic migration has no tooling or guidance

`upgrade` deliberately changes only the manifest. The specification does not say how to re-express old records under
new semantics. Two questions are left open: whether this should be done at all, and with which relation. The answer
that worked was a new record that supersedes the old one, because the old record was not wrong under its own
version. That answer is not written down anywhere.

### P4. The table view was not a supported entry point

Programs that show the compact table, such as a planning step that lists prior attempts, had to call
`table_line` / `assessed_outcomes`.

### Non-problem (measured): append cost

The adopter suspected that `append_record(..., if_absent=True)` scales poorly, because it scans every shard per
append. Measured with the reference implementation on synthetic records, one append took about 1 ms at 500 records,
2 ms at 1,000 and 3 ms at 2,000. The cost is linear but small. At 10⁵ records a large sync would be noticeable, so a
batch append or an ID index can wait for a real need. No change is proposed.

## A. Specification wording (discussion only)

1. §3/§7 (P1), add: "A link whose target has been superseded or revised still refers to that historical record.
   Readers presenting a finding's support SHOULD resolve such targets to their current replacement(s) and show that
   the cited version was replaced. Writers MAY amend the citing record. Multiple current replacements MUST be shown
   as distinct, not merged."
2. §3 (P3), add: "When a new format version can state an old record's meaning more precisely, a writer MAY emit a
   replacement record that `supersedes` it with a note naming the reason (for example 're-expressed under 0.3: pause
   rather than abort'). The original remains valid under its own version. A writer that does not do this is still
   conformant. Do not use `revises` for this, because no evidence changed."
3. No overlay or patch record kind is proposed (P2). Keeping every record self-contained is worth more than smaller
   corrections. Tooling solves the cost (B3).

## B. Reference tools in this PR

1. **`resolve_current(root, id)` and `resolve <id>`.** These follow `supersedes`/`revises` forward and return the
   current ID(s).
   - Branches return several IDs.
   - Traversal stops at cycles. If no current endpoint is reachable, the API returns an empty list and the CLI reports an error.
   - Unknown or external IDs resolve to themselves.
2. **`stale_links(root)` and `stale`.** These list links from current records to replaced targets, together with
   their current replacement(s). Replacement links themselves are excluded. A stale link is reported for review; it
   is not a validation error.
3. **`amend_record(root, target, set_fields=, unset=, relation=, note=, id=, if_absent=)` and `amend TARGET --set
   path=value --unset path --relation supersedes|revises --note …`.**
   - The command appends a *complete* replacement: a copy of the target with only the stated changes, plus the
     replacement link.
   - The new record gets a new `id`, `created_at` and the manifest's `format_version`.
   - `provenance.import` is not copied, because its key identified the target.
   - A list such as `links` is replaced as a unit.
   - The schema is enforced as usual. With a stable `id` and `if_absent=True` the command is a repeatable migration
     step.
4. **`format_table(root, records)`.** This is the supported equivalent of `search --format table` for programs.

Tests: `tests/test_corrections.py`, with synthetic fixtures only. They cover amend via the API and the CLI, unset,
idempotent ids, revision chains, branching replacements, stale links and table parity with the CLI.
