# Open Experiment Records — v0.2 draft

For legacy projects, see [v0.1](docs/specification-0.1.md). v0.2 adds optional fields and relations; it does not require rewriting existing records.

The key words MUST, SHOULD and MAY distinguish requirements, recommendations and options. The JSON Schemas in schema/ define the structural constraints for this version. The prose defines additional semantic requirements. An example being valid does not mean its scientific claims are true.

## 1. Goals

Enable inexpensive, local, machine-readable research memory. Support heterogeneous experiments and meaningful failures without imposing a domain ontology, storage provider, centralized registry or discovery service. Record important attempts rather than every internal event. This version primarily targets computational work.

## 2. Layout and encoding

A project SHOULD use experiment-records/manifest.json and one or more record shards under experiment-records/records/. The directory is called the record root. The manifest declares every shard path relative to the record root. Paths MUST be normalized relative paths; absolute paths, traversal and escapes from the root via symlinks are forbidden. A listed shard MUST exist.

All files MUST use UTF-8 JSON; shards use JSON Lines (one complete JSON object per line). Readers MAY ignore blank lines; writers SHOULD end records with a newline. Non-finite numbers are not JSON. Keep summaries concise and attach or reference verbose evidence separately. Use multiple shards for independent writers and rotate growing shards; the reference CLI uses one project-wide advisory lock for appends and manifest upgrades on POSIX and Windows. Every concurrent writer MUST cooperate with that lock or use separately coordinated shards and unique IDs. Direct file writes, concurrent manifest edits, multi-host/network filesystems and readers during active writes are not guaranteed safe by the CLI. Readers requiring a stable view should use a quiescent snapshot. The persistent .oer.lock file is not a record; ignore it in Git and do not delete it while writers are active.

A manifest contains format_version ("0.1" or "0.2"), project_id (UUID), title and record_files (unique relative paths). Optional description, indexing and metadata_license fields describe the project. Missing indexing means "none". A public-indexing opt-in requires a metadata_license (prefer a recognized SPDX expression or a clear license URL). A public repository alone is not consent to indexing. Nothing in this format performs an upload. The manifest version is the maximum supported record version for the project: a 0.1 manifest MUST contain only 0.1 records; a 0.2 manifest MAY contain both 0.1 and 0.2 records. Each record is validated with its own version. A reader MUST NOT silently accept or skip an unsupported version. The CLI defaults new projects to 0.2; use init --format-version 0.1 for compatibility, or upgrade to explicitly advance an existing manifest after validation. The upgrade does not rewrite records or change IDs.

## 3. Record envelope

Every record MUST contain:

| Field | Meaning |
| --- | --- |
| format_version | "0.1" or "0.2", identifying the record schema |
| id | Globally unique, canonical lower-case UUID for this immutable record |
| project_id | UUID matching the manifest |
| kind | experiment, run or finding |
| created_at | RFC 3339 date-time with timezone; for 0.2, the time the record was written |
| title | Short human-readable label |
| summary | Concise observation, attempt or conclusion in natural language |

Generate UUIDs independently of URLs; retain IDs when copying or mirroring records. Identical IDs MUST identify identical record content. A correction creates a new ID with a supersedes link to the old record. Do not silently revise meaning under the same ID. Readers should distinguish superseded and original records. The reference CLI searches history by default; search --current hides targets of supersedes links in the local manifest. It does not resolve competing judgments or external supersession. Supersedes links SHOULD be acyclic and MUST NOT self-reference in v0.2. For repeatable imports and hooks, UUIDv5 with a project-controlled namespace and stable, unique key is recommended. Do not reuse a key for different content. The CLI's append --if-absent requires an explicit ID and succeeds without writing if the existing content is identical (object key order ignored); it reuses the stored created_at and format_version if omitted on retry, and rejects conflicting content. Ordinary append still rejects duplicates.

Optional common fields: question, hypothesis, method, tags, limitations, metrics, parameters, evidence, links, provenance and extensions. v0.2 also allows started_at and ended_at (RFC 3339 timestamps for the represented activity, not the time of writing). If both are given, started_at MUST be at or before ended_at when interpreted as instants. For a finding these refer to the assessment activity, if recorded. Use plain strings for narrative text. Use JSON objects for parameters and extensions. For extension keys, prefer a namespace controlled by the extension author (e.g. org.example.ml). Unknown fields at the core level are rejected; new domain-specific fields belong in extensions. A new core version requires a version-aware reader.

## 4. Record kinds

- **experiment:** a meaningful attempt, hypothesis or experimental plan. It can be self-contained; no separate project or run record is required.
- **run:** an individual execution, including parameter values and metrics when available. MUST link to an experiment using run_of. It need not duplicate the experiment's narrative.
- **finding:** an interpretation of one or more attempts. MUST reference evidence or at least one supported_by link. It is a claim, not proof. It has no execution status. In v0.2 it MAY carry outcome only if it has at least one assesses link to the experiment or run whose criterion it judges; evidence or supported_by is still required. The finding records an interpretation, not another execution. If it assesses several targets, explain the shared criterion and scope.

The experiment and run kinds MUST have status. Planned attempts are allowed but do not imply a result. When a planned attempt is executed, emit a new record, linked to the plan by executes in v0.2 (derived_from may be used in v0.1); reserve supersedes for corrections; do not mutate a previously shared record.

## 5. Execution status versus scientific outcome

| status | Meaning |
| --- | --- |
| planned | Not yet executed |
| completed | Execution or investigation completed |
| failed | Execution failed before completing the intended test |
| aborted | Intentionally stopped before completing the intended test |

For experiment and run records, an optional outcome is valid only when status is completed. A v0.2 finding can separately assess the outcome of a completed test; an execution failure by itself does not support a negative scientific outcome. It expresses the relationship to the record's stated hypothesis or success criterion:

- positive: supports the stated hypothesis or criterion;
- negative: does not support or provides evidence against it (explain which);
- mixed: outcomes differ by conditions or criteria;
- inconclusive: evidence is insufficient to decide.

Omission means no outcome was assessed. A timeout, crash or out-of-memory error is not a negative scientific result. For failed/aborted records, failure_type MAY identify implementation, numerical, resource, data, environment or other failures; explain the reason in summary. A failed execution can be informative about feasibility without testing the scientific hypothesis.

## 6. Quantitative results and evidence

A metric contains name and numeric value; unit and context are optional. Writers SHOULD include units, measurement conditions, dataset/split, baseline, uncertainty and evaluation procedure when relevant. Context is free text; rich measurement protocols can be referenced or placed in an extension. Equal metric names or units do not establish comparability. In v0.2, optional n is the nonnegative integer number of evaluated units, stderr is a nonnegative standard error in the metric's units, and ci_low, ci_high and ci_level represent a confidence interval (all three required together; ci_level is a probability strictly between 0 and 1, ci_low MUST be at or below ci_high). Explain the interval/standard-error method, sampling units, dependence and evaluation protocol in context. A confidence interval alone does not establish comparability or significance of a difference.

An evidence entry contains a role (code, data, log, report, environment, model, other) and exactly one of path or uri. A path is relative to the project root (the parent of experiment-records/ in the conventional layout). A URI may point to an external artifact. A path MAY name a directory; do not give a file sha256 for a directory. The special path "." with git_commit identifies the project-root tree at that commit (the whole repository tree only if the project root is the repository root). The commit identifies versioned content, not untracked files, external artifacts or a guarantee of reproducibility. Optional sha256 and git_commit pin evidence content when known; optional description explains the artifact. Do not include credentials in URIs or record secrets. The validator checks syntax, not artifact existence, access permissions, hashes or reproducibility. v0.2 adds an optional primary availability hint: ephemeral (not retained), restricted (requires authorization), local (only in the original environment), versioned (retained in project version control), external (stored elsewhere). Where multiple descriptions apply, use the first applicable value in that order and describe further details in description. Missing means unspecified; this hint is not a verified access guarantee.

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
| compares_with (0.2) | Identifies the control or baseline used for comparison |
| executes (0.2) | Links an executed attempt to its plan |
| assesses (0.2) | Links a finding to the experiment or run it judges |

Links may refer to records outside the current project. Links are publisher assertions, not independently validated facts. Do not use replicates to mean successful replication without reporting the outcome. Multiple links are permitted; the application should not treat linked records as statistically independent merely because they have different IDs.

## 8. Privacy, publication and corrections

Keep records private by default. Before committing to a public repository, review summaries, paths, logs, artifacts and licensing. Never record API keys, tokens, private data, confidential code or unpublished material without authorization. The format does not confer a license to evidence. In a public manifest, metadata_license applies only to the published metadata for which the publisher has rights. External artifacts retain their own terms.

indexing: public is voluntary permission to harvest the declared metadata, subject to its license; it does not itself make a private repository public. Publishers may withdraw permission or remove records. External indices SHOULD honor changes, show stale/unavailable sources and support removals, although copies already made may persist. Git history may retain removed content; secrets require separate incident handling.

## 9. Conformance

A conforming project satisfies the applicable manifest and per-record schemas, the manifest version rule, consistent project IDs, unique record IDs within the manifest, path confinement and the semantic requirements above. The reference validator checks timestamp/interval ordering and self-links for v0.2 in addition to JSON Schema; it does not prove scientific comparability, verify link targets across repositories, or detect every possible relation cycle. Across copies, identical IDs refer to identical records. Unknown versions MUST be rejected or handled by a version-aware reader. Structural conformance is separate from evidence quality, scientific validity and reproducibility. Reference tooling is illustrative, not the sole permitted implementation.

Future version work should be driven by adoption, not a requirement to support every possible domain on day one.
