# Open Experiment Records — v0.1 draft

The key words MUST, SHOULD and MAY distinguish requirements, recommendations and options. The JSON Schemas in schema/ define the structural constraints for this version. The prose defines additional semantic requirements. An example being valid does not mean its scientific claims are true.

## 1. Goals

Enable inexpensive, local, machine-readable research memory. Support heterogeneous experiments and meaningful failures without imposing a domain ontology, storage provider, centralized registry or discovery service. Record important attempts rather than every internal event. This version primarily targets computational work.

## 2. Layout and encoding

A project SHOULD use experiment-records/manifest.json and one or more record shards under experiment-records/records/. The directory is called the record root. The manifest declares every shard path relative to the record root. Paths MUST be normalized relative paths; absolute paths, traversal and escapes from the root via symlinks are forbidden. A listed shard MUST exist.

All files MUST use UTF-8 JSON; shards use JSON Lines (one complete JSON object per line). Readers MAY ignore blank lines; writers SHOULD end records with a newline. Non-finite numbers are not JSON. Keep summaries concise and attach or reference verbose evidence separately. Use multiple shards for independent writers and rotate growing shards; the reference CLI assumes one writer per project and does not coordinate concurrent processes.

A manifest contains format_version ("0.1"), project_id (UUID), title and record_files (unique relative paths). Optional description, indexing and metadata_license fields describe the project. Missing indexing means "none". A public-indexing opt-in requires a metadata_license (prefer a recognized SPDX expression or a clear license URL). A public repository alone is not consent to indexing. Nothing in this format performs an upload.

## 3. Record envelope

Every record MUST contain:

| Field | Meaning |
| --- | --- |
| format_version | "0.1" |
| id | Globally unique, canonical lower-case UUID for this immutable record |
| project_id | UUID matching the manifest |
| kind | experiment, run or finding |
| created_at | RFC 3339 date-time with timezone |
| title | Short human-readable label |
| summary | Concise observation, attempt or conclusion in natural language |

Generate UUIDs independently of URLs; retain IDs when copying or mirroring records. Identical IDs MUST identify identical record content. A correction creates a new ID with a supersedes link to the old record. Do not silently revise meaning under the same ID. Readers should distinguish superseded and original records. The reference CLI searches history as written and does not yet resolve corrections automatically.

Optional common fields: question, hypothesis, method, tags, limitations, metrics, parameters, evidence, links, provenance and extensions. Use plain strings for narrative text. Use JSON objects for parameters and extensions. For extension keys, prefer a namespace controlled by the extension author (e.g. org.example.ml). Unknown fields at the core level are rejected; new domain-specific fields belong in extensions. A new core version requires a version-aware reader.

## 4. Record kinds

- **experiment:** a meaningful attempt, hypothesis or experimental plan. It can be self-contained; no separate project or run record is required.
- **run:** an individual execution, including parameter values and metrics when available. MUST link to an experiment using run_of. It need not duplicate the experiment's narrative.
- **finding:** an interpretation of one or more attempts. MUST reference evidence or at least one supported_by link. It is a claim, not proof. It has no execution status or outcome field.

The experiment and run kinds MUST have status. Planned attempts are allowed but do not imply a result. When a planned attempt is executed, emit a new record, optionally linked to the plan by supersedes or derived_from; do not mutate a previously shared record.

## 5. Execution status versus scientific outcome

| status | Meaning |
| --- | --- |
| planned | Not yet executed |
| completed | Execution or investigation completed |
| failed | Execution failed before completing the intended test |
| aborted | Intentionally stopped before completing the intended test |

An optional outcome is valid only for completed records. It expresses the relationship to the record's stated hypothesis or success criterion:

- positive: supports the stated hypothesis or criterion;
- negative: does not support or provides evidence against it (explain which);
- mixed: outcomes differ by conditions or criteria;
- inconclusive: evidence is insufficient to decide.

Omission means no outcome was assessed. A timeout, crash or out-of-memory error is not a negative scientific result. For failed/aborted records, failure_type MAY identify implementation, numerical, resource, data, environment or other failures; explain the reason in summary. A failed execution can be informative about feasibility without testing the scientific hypothesis.

## 6. Quantitative results and evidence

A metric contains name and numeric value; unit and context are optional. Writers SHOULD include units, measurement conditions, dataset/split, baseline, uncertainty and evaluation procedure when relevant. Context is free text; rich measurement protocols can be referenced or placed in an extension. Equal metric names or units do not establish comparability.

An evidence entry contains a role (code, data, log, report, environment, model, other) and exactly one of path or uri. A path is relative to the project root (the parent of experiment-records/ in the conventional layout). A URI may point to an external artifact. Optional sha256 and git_commit pin evidence content when known; optional description explains the artifact. Do not include credentials in URIs or record secrets. The validator checks syntax, not artifact existence, access permissions, hashes or reproducibility.

The optional provenance object records agent, model, software, environment, code_commit and dataset as applicable. References SHOULD identify immutable versions, seeds, code commits, environments and dataset versions whenever needed for reuse. No particular provider is required.

## 7. Relations

A link contains relation, target (record UUID), optional uri for cross-repository resolution, and optional note. Relations are directed from the current record to its target:

| relation | Meaning |
| --- | --- |
| run_of | The target experiment was executed |
| supported_by | The target contributes evidence for this finding |
| replicates | Attempts to reproduce the target |
| contradicts | Claims disagreement under described conditions |
| extends | Extends scope or conditions |
| improves | Claims improvement against the target |
| derived_from | Uses the target as an input or inspiration |
| supersedes | Corrects or replaces the target record |

Links may refer to records outside the current project. Links are publisher assertions, not independently validated facts. Do not use replicates to mean successful replication without reporting the outcome. Multiple links are permitted; the application should not treat linked records as statistically independent merely because they have different IDs.

## 8. Privacy, publication and corrections

Keep records private by default. Before committing to a public repository, review summaries, paths, logs, artifacts and licensing. Never record API keys, tokens, private data, confidential code or unpublished material without authorization. The format does not confer a license to evidence. In a public manifest, metadata_license applies only to the published metadata for which the publisher has rights. External artifacts retain their own terms.

indexing: public is voluntary permission to harvest the declared metadata, subject to its license; it does not itself make a private repository public. Publishers may withdraw permission or remove records. External indices SHOULD honor changes, show stale/unavailable sources and support removals, although copies already made may persist. Git history may retain removed content; secrets require separate incident handling.

## 9. Conformance

A conforming project satisfies both schemas, consistent project IDs, unique record IDs within the manifest, and path confinement. Across copies, identical IDs refer to identical records. Unknown versions MUST be rejected or handled by a version-aware reader. Structural conformance is separate from evidence quality, scientific validity and reproducibility. Reference tooling is illustrative, not the sole permitted implementation.

Future version work should be driven by adoption, not a requirement to support every possible domain on day one.
