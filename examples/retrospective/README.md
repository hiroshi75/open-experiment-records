# Synthetic v0.3 historical import example

All observations and measurements are fictional. This example shows a paused execution, resumption, source-reported verdict, metric labels, evidence fragments, capture/import provenance and revision. The source verdict remains separate from a later criterion-based assessment.

```sh
python tools/records.py --root examples/retrospective/experiment-records validate
python tools/records.py --root examples/retrospective/experiment-records search --current --format table
python tools/records.py --root examples/retrospective/experiment-records search --outcome negative --outcome-basis reported --assessed
```
