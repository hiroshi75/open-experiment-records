# Contributing

Open issues with real experiments (remove confidential data), use cases, schema ambiguities, or suggestions for simplifying adoption. Examples from other fields are particularly welcome.

Prefer small interoperable changes. Explain the user problem, why existing fields cannot represent it, and the cost to existing readers. Domain-specific data belongs in namespaced extensions before it becomes core.

For the reference implementation:
```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python tools/records.py --root examples/decision-model/experiment-records validate
```

Do not upload personal, proprietary, restricted or unlicensed datasets. Synthetic fixtures must be identified as synthetic. A new field should have a schema change, documentation and a test/example. This is a draft; please propose versioned migrations for breaking changes.

Contributions are accepted under the repository's MIT license. Data in adopting projects remains governed by its own rights and terms.
