# Synthetic assessment example (v0.2)

All values are invented. This example distinguishes a baseline, a plan, a completed execution, and an independent later judgment. The completed execution has no outcome; the finding records an inconclusive judgment with `assesses` and `supported_by` links. The marginal confidence intervals do not establish uncertainty of the paired difference.

```sh
python tools/records.py --root examples/assessment/experiment-records validate
python tools/records.py --root examples/assessment/experiment-records search --kind finding --outcome inconclusive
```
