---
description: Record a finding that synthesizes several experiments (with supported_by links, evidence, scope and uncertainty) in Open Experiment Records.
argument-hint: "<claim to record>"
---

Record a finding: $ARGUMENTS

1. Search the records for the experiments/runs that bear on the claim (`"${CLAUDE_PLUGIN_ROOT}/scripts/oer" search …`),
   including contradicting ones.
2. Write a `kind: finding` record: concise `summary` stating the claim, its scope (conditions, data, models), the size
   of the effect with uncertainty, and contradicting observations; `links` with `relation: supported_by` to each
   supporting record (and `contradicts` where appropriate); `evidence` paths to reports/tables. A finding has no `status`. In 0.2 and later, it may carry `outcome` if it also has an `assesses` link to a completed experiment/run whose criterion is being judged. Keep evidence and judgment separate; do not add an outcome to an execution failure. In 0.3 a source-reported finding may carry outcome_basis=reported with direct evidence; do not imply independent evaluation. Use revises for new evidence changing a prior judgment. Respect the manifest version.
3. Link the specific records you used as evidence. Use `"${CLAUDE_PLUGIN_ROOT}/scripts/oer" resolve <id>` to discover replacements, and review their contents before citing them. If replacements disagree, explain the relevant disagreement.
4. Append it with `"${CLAUDE_PLUGIN_ROOT}/scripts/oer" append -`, validate, and report the ID.
A finding is a claim, not proof — do not overstate it.
