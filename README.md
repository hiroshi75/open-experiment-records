# Open Experiment Records

**Record what you tried. Reuse what you learned.**

A lightweight, local-first, open format for computational experiment records, designed for humans and AI agents.

When an agent runs hundreds of experiments, the important question is not only *what worked?* It is also *what did we already try, why did it fail, and what should we do differently next time?* These answers often disappear into terminal logs, chat histories and isolated tracking tools.

Open Experiment Records provides a simple, portable way to keep them with your own project. It works without an account, a server, a vector database, or a particular AI provider.

> **Status:** v0.3 draft. v0.1 and v0.2 records remain supported. Feedback and real-world adoption will guide the specification.

## Why use it?

- Give your next agent session a searchable memory of previous attempts.
- Record negative results, implementation failures, abandoned runs and uncertainty without mixing them up.
- Preserve concise conclusions with links back to the evidence.
- Avoid repeating expensive experiments merely because an agent lost context.
- Keep your records under your control, in Git or any ordinary storage.

## Quick start

The format is just JSON and JSON Lines. No software is required to write compatible records. The optional reference CLI uses Python 3.10+ and JSON Schema validation.

```sh
git clone https://github.com/hiroshi75/open-experiment-records.git
cd open-experiment-records
python -m pip install -r requirements.txt

# Explore the included synthetic example.
python tools/records.py --root examples/decision-model/experiment-records validate
python tools/records.py --root examples/decision-model/experiment-records search contrastive --outcome negative
python tools/records.py --root examples/decision-model/experiment-records search --status failed
```

Use the CLI from your own research project (replace /path/to/open-experiment-records with the cloned location):

```sh
python /path/to/open-experiment-records/tools/records.py init --title "My research"
python /path/to/open-experiment-records/tools/records.py append - <<'JSON'
{"kind":"experiment","title":"Test a new objective","status":"completed","outcome":"negative","summary":"The new objective reduced held-out accuracy relative to the baseline.","tags":["training"]}
JSON
python /path/to/open-experiment-records/tools/records.py search objective
python /path/to/open-experiment-records/tools/records.py validate
```

The append command generates the record ID, project ID, version and timestamp if absent. It prints the saved ID. You can also write the files directly with any language. New projects default to v0.3.

### Upgrade an existing v0.1 or v0.2 project

Pull the latest implementation, then run the following in your research project:

```sh
python /path/to/open-experiment-records/tools/records.py validate
python /path/to/open-experiment-records/tools/records.py upgrade
python /path/to/open-experiment-records/tools/records.py validate
```

Only the manifest version changes. Existing records and their IDs stay unchanged. New records default to v0.3 after upgrade. The manifest may list all earlier record versions. Older readers cannot read newer records; use `--format-version 0.1` or `0.2` when needed.

The new version supports experiment start/end times, uncertainty in metrics, explicit evidence availability, control and plan links, and judgments recorded separately as findings. See [the v0.2 example](examples/assessment/) and [changelog](CHANGELOG.md).

For local reuse, the CLI supports `search --where parameters.seed=42`, `--since` (RFC 3339 timestamp), and `--current` (exclude superseded records). For repeated imports, use a stable UUID and `append --if-absent -` to avoid duplicates without overwriting conflicting data.

### Search across your own projects

If you keep several projects on one machine, register them once and search them together. Nothing is read from a project you have not registered. The registry is your own config file (`${XDG_CONFIG_HOME:-~/.config}/open-experiment-records/sources.json`, or `$OER_SOURCES`), never committed to a repository.

```bash
python tools/records.py --root ~/work/proj-a/experiment-records sources add
python tools/records.py --root ~/work/client-x/experiment-records sources add --isolated   # never read elsewhere
python tools/records.py --root ~/work/proj-b/experiment-records sources add --share-into proj-a
python tools/records.py --root ~/work/proj-a/experiment-records search tokenizer --sources all --format table
```

Results are wrapped as `{"source": {...}, "record": {...}}` (a source column in table output); stored records are never changed. `show <id>` and `resolve <id>` fall back to readable registered projects (`--local` disables this). From Python use `search_sources()`, `find_record()` and `add_source()`. This is phase 1 of the [sharing architecture](docs/proposals/0006-sharing-architecture.md).

### Reuse records from code and search efficiently

Python trainers, evaluation harnesses and job queues can call the supported `append_record()`, `load_records()`, `search_records()`, `format_table()`, `resolve_current()`, `stale_links()` and `amend_record()` functions without launching a subprocess. See [Recording from Python](docs/adoption.md#recording-from-python).

```sh
python tools/records.py --root examples/assessment/experiment-records search --current --format table
python tools/records.py --root examples/assessment/experiment-records search --kind experiment --outcome inconclusive --assessed --current --format table
```

The compact table distinguishes a record's own outcome from outcomes of non-superseded assessing findings. Different assessments may disagree. With `--assessed`, an outcome filter matches the direct outcome **or** an active assessment of a completed experiment/run. JSONL remains the default and always returns the stored record unchanged; use `show <id>` and inspect the relevant findings and their evidence for details.

## What v0.3 adds

Optional paused/resumes and revises semantics, metric labels, evidence fragments, capture/import provenance, date-only or independently precise activity times, and source-reported verdicts with explicit outcome basis. Search matches values rather than field names by default (`--include-keys` restores legacy matching); use `--outcome-basis reported` or `criterion` and exact JSON Pointer paths such as `/metrics/0/labels/split`. See the [v0.3 specification](SPECIFICATION.md) and [example](examples/retrospective/).

## A small format, not a new tracking service

```text
my-project/
  experiment-records/
    manifest.json
    records/
      0001.jsonl
  src/
  ... your existing tools and artifacts ...
```

Each JSONL line is a self-contained record. Start with a single **experiment** record; add **run** records for individual executions and **finding** records for evidence-backed conclusions only when they help. Store large artifacts where they already live and reference them instead of duplicating them.

See [the specification](SPECIFICATION.md), [JSON Schemas](schema/), and [the synthetic example](examples/decision-model/).

### Use it with Claude Code (plugin)

```text
/plugin marketplace add hiroshi75/open-experiment-records
/plugin install open-experiment-records@open-experiment-records
```

The plugin adds the portable skill, commands (`/open-experiment-records:search`, `:record`, `:finding`, `:validate`,
`:init`) and a read-only, bounded SessionStart hook that reminds Claude to search prior attempts. The hook sends only aggregate counts (no titles or free text) to session context and may report a partial scan. The launcher may fetch Python dependencies; it does not publish records. Explicit searches can put record content into the model context. See [docs/claude-code-plugin.md](docs/claude-code-plugin.md).

### Use it with an AI agent

Give your agent the [portable skill](skills/open-experiment-records/SKILL.md), or copy the skill directory into the location supported by your agent. The skill instructs the agent to look up previous attempts before expensive work, record meaningful successes and failures, and connect conclusions to evidence. It never authorizes an external upload.

### Adoption and interoperability

Use the convention in any private or public repository. If you choose to share your records, consider the GitHub topic **open-experiment-records**, set an explicit metadata license and opt into public indexing in the manifest. No central registration is required. The records' licenses and permissions remain independent of this project's license.

See [contributing](CONTRIBUTING.md) and [adoption guidance](docs/adoption.md). Please open an issue with examples of real usage and schema limitations.

## Future possibility: a web of experiments

If independent projects adopt a common format, anyone could build a crawler, searchable index, or research graph over explicitly published records. The raw artifacts could stay where their owners host them. This is a possible ecosystem outcome, **not a prerequisite, not a hosted service, and not a promise to index every record**. See [future discovery](docs/future-discovery.md).

## What this does not replace

MLflow, DVC, notebooks, existing databases, artifact stores and research provenance standards remain useful. This format is a thin semantic layer over them. RO-Crate and W3C PROV are relevant interoperability targets; compatibility is not yet implemented or claimed.

## License

MIT for this repository's specification, examples and reference implementation. Adopting the format does not license or publish your experimental data.
