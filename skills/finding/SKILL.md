---
description: Record a finding that synthesizes several experiments (with supported_by links, evidence, scope and uncertainty) in Open Experiment Records.
argument-hint: "<claim to record>"
---

Record a finding: $ARGUMENTS

1. Search the records for the experiments/runs that bear on the claim (`"${CLAUDE_PLUGIN_ROOT}/scripts/oer" search …`),
   including contradicting ones.
2. Write a `kind: finding` record: concise `summary` stating the claim, its scope (conditions, data, models), the size
   of the effect with uncertainty, and contradicting observations; `links` with `relation: supported_by` to each
   supporting record (and `contradicts` where appropriate); `evidence` paths to reports/tables. A finding has no
   `status`.
3. Append it with `"${CLAUDE_PLUGIN_ROOT}/scripts/oer" append -`, validate, and report the ID.
A finding is a claim, not proof — do not overstate it.
