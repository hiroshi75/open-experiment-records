"""Small local reference CLI for Open Experiment Records v0.1–v0.3.

Also importable: append_record(root, record, shard=None, if_absent=False) and load_records(root, current=False).
Cross-project reads use the user's source registry: search_sources(), find_record(), add_source().
"""
import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path
import sys
import tempfile
import unicodedata
import uuid

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError

SCHEMAS = Path(os.environ.get("OER_SCHEMA_DIR") or Path(__file__).resolve().parents[1] / "schema")
VERSIONS = ("0.1", "0.2", "0.3")
LATEST_VERSION = VERSIONS[-1]
STATUSES = ("planned", "completed", "failed", "aborted", "paused")
OUTCOMES = ("positive", "negative", "mixed", "inconclusive")
OUTCOME_BASES = ("criterion", "reported")
REPLACEMENT_RELATIONS = ("supersedes", "revises")


def reject_constant(value):
    raise ValueError(f"Non-JSON numeric constant: {value}")


def parse(text):
    return json.loads(text, parse_constant=reject_constant)


def read_json(path):
    return parse(path.read_text(encoding="utf-8"))


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


_VALIDATORS = {}


def validator(name, version="0.1"):
    """Schema validator for a record/manifest of the given format_version (version-aware reader, spec §9)."""
    if version not in VERSIONS:
        raise ValueError(f"Unsupported format_version: {version!r}")
    key = (name, version)
    if key not in _VALIDATORS:
        schema = read_json(SCHEMAS / f"{name}-{version}.schema.json")
        Draft202012Validator.check_schema(schema)
        _VALIDATORS[key] = Draft202012Validator(schema, format_checker=FormatChecker())
    return _VALIDATORS[key]


def record_validator(record):
    return validator("record", record.get("format_version") if isinstance(record, dict) else "0.1")


def check(validator_, value, label):
    try:
        validator_.validate(value)
    except ValidationError as exc:
        where = ".".join(str(part) for part in exc.absolute_path)
        raise ValueError(f"{label}{'.' + where if where else ''}: {exc.message}") from exc


def shard_path(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"Shard escapes record root: {name}")
    return path


def load_manifest(root):
    value = read_json(root / "manifest.json")
    check(validator("manifest", value.get("format_version", "0.1") if isinstance(value, dict) else "0.1"), value, "manifest")
    return value


@contextlib.contextmanager
def locked(root):
    """One project-wide advisory lock for cooperating CLI writers; never silently disable locking."""
    lock_path = root / ".oer.lock"
    if not lock_path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Lock file escapes record root")
    with lock_path.open("a+b") as lock:
        if os.name == "posix":
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)
        elif os.name == "nt":  # Windows byte-range lock
            import msvcrt
            lock.seek(0, 2)
            if lock.tell() == 0:
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            raise ValueError("Unsupported OS for safe concurrent writes")


def check_version(record, manifest, label):
    version = record.get("format_version")
    if version not in VERSIONS:
        raise ValueError(f"{label}: unsupported record version {version!r}")
    if VERSIONS.index(version) > VERSIONS.index(manifest["format_version"]):
        raise ValueError(f"{label}: record version exceeds manifest version; upgrade explicitly")


def check_record(record, manifest, label):
    check_version(record, manifest, label)
    check(record_validator(record), record, label)
    if record["project_id"] != manifest["project_id"]:
        raise ValueError(f"{label}: project_id differs from manifest")
    if record["format_version"] in ("0.2", "0.3"):
        if "started_at" in record and "ended_at" in record:
            start, end = record["started_at"], record["ended_at"]
            if len(start) == 10 and len(end) == 10:
                backwards = dt.date.fromisoformat(start) > dt.date.fromisoformat(end)
            elif len(start) != 10 and len(end) != 10:
                backwards = parse_time(start) > parse_time(end)
            else:
                # A calendar date lacks timezone and clock time: do not invent either.
                backwards = False
            if backwards:
                raise ValueError(f"{label}: started_at must not be after ended_at")
        for metric in record.get("metrics", []):
            if "ci_low" in metric and metric["ci_low"] > metric["ci_high"]:
                raise ValueError(f"{label}: ci_low must not exceed ci_high")
        for link in record.get("links", []):
            if link["target"] == record["id"]:
                raise ValueError(f"{label}: relation must not target its own record")
    if record["format_version"] == "0.3":
        imported = record.get("provenance", {}).get("import", {})
        if "namespace" in imported:
            expected = str(uuid.uuid5(uuid.UUID(imported["namespace"]), imported["key"]))
            if expected != record["id"]:
                raise ValueError(f"{label}: ID does not match provenance.import UUIDv5 namespace and key")


def iter_records(root, manifest, *, validate=False):
    for name in manifest["record_files"]:
        with shard_path(root, name).open(encoding="utf-8") as handle:
            for line_no, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                label = f"{name}:{line_no}"
                try:
                    record = parse(line)
                except ValueError as exc:
                    raise ValueError(f"{label}: {exc}") from exc
                if not isinstance(record, dict):
                    raise ValueError(f"{label}: expected a JSON object")
                check_version(record, manifest, label)
                if validate:
                    check_record(record, manifest, label)
                if record.get("project_id") != manifest["project_id"]:
                    raise ValueError(f"{label}: project_id differs from manifest")
                yield record


def init(args):
    root = args.root
    path = root / "manifest.json"
    name = "records/0001.jsonl"
    shard = shard_path(root, name)
    if path.exists() or shard.exists():
        raise ValueError("Manifest or initial shard already exists; refusing to overwrite")
    manifest = {
        "format_version": args.format_version,
        "project_id": str(uuid.uuid4()),
        "title": args.title,
        "record_files": [name],
        "indexing": "none",
    }
    check(validator("manifest", args.format_version), manifest, "manifest")
    shard.parent.mkdir(parents=True, exist_ok=True)
    with shard.open("x", encoding="utf-8"):
        pass
    with path.open("x", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(path)
    if args.git_files:
        names = [".gitignore"]
        if args.git_union_merge:
            names.append(".gitattributes")
        for name in names:
            target = root / name
            try:
                with target.open("x", encoding="utf-8") as handle:
                    handle.write(GIT_FILES[name])
            except FileExistsError:
                continue
            print(target)


# Written by init (never overwritten). Shards are append-only JSONL, so a union merge keeps the records appended
# on both sides of a branch; run validate after merging (an identical record appended on both sides is reported).
GIT_FILES = {
    ".gitignore": "# Open Experiment Records: advisory lock file used by the CLI (not a record)\n.oer.lock\n",
    ".gitattributes": "# Open Experiment Records: shards are append-only; keep lines appended on both sides of a merge.\n"
                      "# Run `validate` after merging.\nrecords/**/*.jsonl merge=union\n",
}


def record_digest(record):
    canonical = json.dumps(record, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).digest()


def checked_records(root, manifest):
    seen = {}
    for record in iter_records(root, manifest, validate=True):
        rid = record["id"]
        digest = record_digest(record)
        if rid in seen:
            reason = "identical content; keep one unchanged copy" if seen[rid] == digest else "conflicting content; investigate"
            raise ValueError(f"Duplicate record ID: {rid} ({reason})")
        seen[rid] = digest
        yield record


def validate(args):
    manifest = load_manifest(args.root)
    count = sum(1 for _ in checked_records(args.root, manifest))
    print(f"Valid: {count} records in {len(manifest['record_files'])} shard(s)")


def append_record(root, record, *, shard=None, if_absent=False):
    """Validate and append one record under the project lock; return its ID.

    Stable library entry point for tools that record automatically (trainers, CI, job queues).
    Fills format_version, id, project_id and created_at when absent. With if_absent=True the record
    must carry an explicit (stable) ID; an identical existing record is accepted without writing and
    conflicting content is rejected.
    """
    root = Path(root)
    if not isinstance(record, dict):
        raise ValueError("Append expects a JSON object")
    value = dict(record)
    if if_absent and "id" not in value:
        raise ValueError("--if-absent requires an explicit stable record id")
    supplied_time = "created_at" in value
    supplied_version = "format_version" in value
    with locked(root):
        manifest = load_manifest(root)
        value.setdefault("format_version", manifest["format_version"])
        value.setdefault("id", str(uuid.uuid4()))
        value.setdefault("project_id", manifest["project_id"])
        value.setdefault("created_at", dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
        name = shard or manifest["record_files"][0]
        if name not in manifest["record_files"]:
            raise ValueError("Shard must be listed in manifest.record_files")
        path = shard_path(root, name)
        for record in iter_records(root, manifest):
            if record.get("id") == value["id"]:
                if not if_absent:
                    raise ValueError(f"Duplicate record ID: {value['id']}")
                if not supplied_time:
                    value["created_at"] = record["created_at"]
                if not supplied_version:
                    value["format_version"] = record["format_version"]
                check_record(value, manifest, "record")
                canonical = lambda obj: json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False)
                if canonical(record) != canonical(value):
                    raise ValueError(f"Conflicting content for record ID: {value['id']}")
                return value["id"]
        check_record(value, manifest, "record")
        encoded = (dump(value) + "\n").encode("utf-8")
        with path.open("r+b") as handle:
            handle.seek(0, 2)
            if handle.tell():
                handle.seek(-1, 2)
                if handle.read(1) != b"\n":
                    handle.write(b"\n")
            handle.write(encoded)
    return value["id"]


def load_records(root, *, current=False, validate=False):
    """Return records as a list. current=True drops superseded targets.

    validate=True checks every record and duplicate IDs before filtering.
    Requires a quiescent project or a stable snapshot for a consistent read.
    """
    root = Path(root)
    manifest = load_manifest(root)
    records = list(checked_records(root, manifest) if validate else iter_records(root, manifest))
    if current:
        superseded = superseded_ids(records)
        records = [record for record in records if record["id"] not in superseded]
    return records


def superseded_ids(records):
    return {link["target"] for record in records for link in record.get("links", [])
            if link.get("relation") in REPLACEMENT_RELATIONS}


def replacements(records):
    """Map replaced record ID -> sorted list of (replacing ID, relation) from supersedes/revises links."""
    out = {}
    for record in records:
        for link in record.get("links", []):
            if link.get("relation") in REPLACEMENT_RELATIONS:
                out.setdefault(link["target"], set()).add((record["id"], link["relation"]))
    return {k: sorted(v) for k, v in out.items()}


def resolve_current(root, record_id, *, records=None):
    """Follow supersedes/revises links forward from record_id; return the sorted IDs that are current.

    Supported Python entry point. An unreplaced record resolves to itself. Several IDs mean the record was
    replaced along independent branches (e.g. two corrections); readers must not pick one silently.
    An empty list means no current endpoint can be reached, for example in a closed cycle.
    The record_id need not exist locally (links may point outside the project)."""
    if records is None:
        records = load_records(root)
    repl = replacements(records)
    current, seen, todo = set(), set(), [record_id]
    while todo:
        rid = todo.pop()
        if rid in seen:
            continue
        seen.add(rid)
        nxt = [r for r, _ in repl.get(rid, [])]
        if nxt:
            todo.extend(nxt)
        else:
            current.add(rid)
    return sorted(current)


def stale_links(root, *, records=None):
    """Links from current records to records that have since been superseded or revised.

    Supported Python entry point. Returns dicts with record, title, relation, target and current (the IDs the
    target resolves to). Replacement links themselves are not reported. A stale link is not an error: the target
    stays valid history. Review whether the linking record should be amended to cite the current statement."""
    if records is None:
        records = load_records(root)
    repl = replacements(records)
    out = []
    for record in records:
        if record["id"] in repl:
            continue
        for link in record.get("links", []):
            if link.get("relation") in REPLACEMENT_RELATIONS or link["target"] not in repl:
                continue
            out.append({"record": record["id"], "title": record.get("title", ""), "relation": link["relation"],
                        "target": link["target"],
                        "current": resolve_current(root, link["target"], records=records)})
    return out


def format_table(root, records, *, all_records=None):
    """Return the compact one-line table for records (supported Python entry point; same as search --format table).

    Assessed outcomes come from non-replaced assessing findings in the whole project (all_records, default: load)."""
    if all_records is None:
        all_records = load_records(root)
    judged = assessed_outcomes(all_records, superseded_ids(all_records))
    return [table_line(record, judged) for record in records]


def _edit_parts(path):
    """Object keys for an amend path: dotted (a.b.c) or an RFC 6901 JSON Pointer (/a/b.c) for keys containing dots."""
    if path.startswith("/"):
        tokens = path[1:].split("/")
        if any(re.search(r"~(?![01])", token) for token in tokens):
            raise ValueError(f"Invalid JSON Pointer escape: {path!r}")
        return [token.replace("~1", "/").replace("~0", "~") for token in tokens]
    parts = path.split(".")
    if not all(parts):
        raise ValueError(f"Invalid field path: {path!r}")
    return parts


def _set_path(obj, path, value):
    parts = _edit_parts(path)
    for part in parts[:-1]:
        if not isinstance(obj.get(part, {}), dict):
            raise ValueError(f"Cannot set {path!r}: {part!r} is not an object (lists are replaced whole)")
        obj = obj.setdefault(part, {})
    obj[parts[-1]] = value


def _unset_path(obj, path):
    parts = _edit_parts(path)
    for part in parts[:-1]:
        obj = obj.get(part)
        if not isinstance(obj, dict):
            raise ValueError(f"Cannot unset {path!r}: path does not exist")
    if parts[-1] not in obj:
        raise ValueError(f"Cannot unset {path!r}: path does not exist")
    del obj[parts[-1]]


def amend_record(root, target_id, *, set_fields=None, unset=(), relation="supersedes", note=None, id=None,
                 if_absent=False, shard=None):
    """Append a full replacement of target_id with only the given changes; return its ID.

    Supported Python entry point. Records stay immutable: the result is a new, complete record (readers need no
    overlay logic) that links to the target with `supersedes` (correction) or `revises` (0.3+: new evidence or
    conditions). Copied: every field except id, created_at, format_version (the manifest's is used) and
    provenance.import (whose key identified the target). set_fields maps paths to new values (a whole
    list such as links is replaced as a unit); unset lists paths to remove. Paths are dotted (a.b) or, for keys
    containing dots such as extension namespaces, JSON Pointers (/extensions/org.example/key). Use a stable id with
    if_absent=True for repeatable migrations."""
    if relation not in REPLACEMENT_RELATIONS:
        raise ValueError(f"relation must be one of {REPLACEMENT_RELATIONS}")
    records = load_records(root)
    target = next((r for r in records if r["id"] == target_id), None)
    if target is None:
        raise ValueError(f"Record not found: {target_id}")
    value = json.loads(json.dumps(target))
    for key in ("id", "created_at", "format_version"):
        value.pop(key, None)
    if isinstance(value.get("provenance"), dict):
        value["provenance"].pop("import", None)
        if not value["provenance"]:
            del value["provenance"]
    for path in unset:
        _unset_path(value, path)
    for path, new in (set_fields or {}).items():
        _set_path(value, path, new)
    link = {"relation": relation, "target": target_id}
    if note:
        link["note"] = note
    links = value.get("links", [])
    if not isinstance(links, list) or any(not isinstance(link, dict) for link in links):
        raise ValueError("links must be an array of objects")
    value["links"] = [l for l in links if l.get("target") != target_id
                      or l.get("relation") not in REPLACEMENT_RELATIONS] + [link]
    if id is not None:
        value["id"] = id
    return append_record(root, value, shard=shard, if_absent=if_absent)


def resolve(args):
    records = None
    if not args.local and load_registry():
        targets, _ = plan_sources(args.root, "all")
        records = []
        for info, source_root, manifest in targets:
            try:
                records.extend(iter_records(source_root, manifest))
            except (OSError, ValueError):
                if info["local"]:
                    raise
    current = resolve_current(args.root, args.id, records=records)
    if not current:
        raise ValueError(f"No current replacement can be reached for {args.id}")
    for rid in current:
        print(rid)


def stale(args):
    rows = stale_links(args.root)
    for row in rows:
        current = ",".join(row["current"]) or "(no current endpoint)"
        print(f"{row['record']}  {row['relation']:<13} {row['target']} -> {current}  "
              f"{' '.join(str(row['title']).split())[:80]}")
    if not rows:
        print("No links to replaced records")


def amend(args):
    sets = {key: value for key, value in parse_where(args.set)}
    print(amend_record(args.root, args.target, set_fields=sets, unset=args.unset or (), relation=args.relation,
                       note=args.note, id=args.id, if_absent=args.if_absent))


def append(args):
    value = parse(sys.stdin.read()) if args.file == "-" else read_json(Path(args.file))
    if not isinstance(value, dict):
        raise ValueError("Append expects a JSON object")
    print(append_record(args.root, value, shard=args.shard, if_absent=args.if_absent))


def upgrade(args):
    """Explicitly upgrade the manifest; preserve every existing record and its ID."""
    with locked(args.root):
        manifest = load_manifest(args.root)
        for _ in checked_records(args.root, manifest):
            pass
        version = args.to
        if VERSIONS.index(version) < VERSIONS.index(manifest["format_version"]):
            raise ValueError("Manifest downgrade is not supported")
        if manifest["format_version"] == version:
            print(f"Manifest already at {version}")
            return
        manifest["format_version"] = version
        check(validator("manifest", version), manifest, "manifest")
        target = args.root / "manifest.json"
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.root,
                                             prefix=".manifest-", delete=False) as handle:
                temporary = Path(handle.name)
                json.dump(manifest, handle, ensure_ascii=False, indent=2, allow_nan=False)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temporary, target.stat().st_mode & 0o777)
            os.replace(temporary, target)
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()
    print(f"Manifest upgraded to {version}; existing records preserved")


MISSING = object()


def get_path(record, dotted):
    """Dotted paths, or exact JSON Pointer paths starting with slash."""
    if dotted.startswith("/"):
        value = record
        for token in dotted[1:].split("/"):
            if "~" in token:
                import re
                if re.search(r"~(?![01])", token):
                    raise ValueError("Invalid JSON Pointer escape")
            key = token.replace("~1", "/").replace("~0", "~")
            if isinstance(value, dict) and key in value:
                value = value[key]
            elif isinstance(value, list) and key.isascii() and key.isdigit() and len(key) <= 16 and (key == "0" or not key.startswith("0")) and int(key) < len(value):
                value = value[int(key)]
            else:
                return MISSING
        return value
    parts = dotted.split(".")
    if len(parts) > 64 or len(dotted) > 4096 or not all(parts):
        raise ValueError("Invalid or excessively long field path")
    stack = [(record, 0)]
    steps = 0
    while stack:
        value, start = stack.pop()
        steps += 1
        if steps > 4096:
            raise ValueError("Field path has too many ambiguous resolutions")
        if start == len(parts):
            return value
        if isinstance(value, dict):
            for end in range(len(parts), start, -1):
                key = ".".join(parts[start:end])
                if key in value:
                    stack.append((value[key], end))
    return MISSING


def parse_where(items):
    out = []
    for item in items or []:
        if "=" not in item:
            raise ValueError(f"--where expects key.path=value, got {item!r}")
        key, raw = item.split("=", 1)
        if not key.startswith("/") and not all(key.split(".")):
            raise ValueError(f"Invalid field path: {key!r}")
        try:
            expected = parse(raw)
        except ValueError:
            expected = raw
        out.append((key, expected))
    return out


def equal_value(actual, expected):
    # JSON booleans are not numbers; numeric 1 and 1.0 compare equal.
    if isinstance(actual, bool) or isinstance(expected, bool):
        return type(actual) is type(expected) and actual == expected
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(equal_value(a, b) for a, b in zip(actual, expected))
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(equal_value(actual[k], expected[k]) for k in actual)
    return actual == expected


def matches_where(record, conditions):
    for key, expected in conditions:
        actual = get_path(record, key)
        if actual is MISSING:
            return False
        if isinstance(actual, list) and not isinstance(expected, list):
            if not any(equal_value(item, expected) for item in actual):
                return False
        elif not equal_value(actual, expected):
            return False
    return True


def parse_time(text):
    if not isinstance(text, str) or not FormatChecker().conforms(text, "date-time"):
        raise ValueError(f"Expected an RFC 3339 date-time with timezone: {text!r}")
    value = dt.datetime.fromisoformat(text.upper().replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("Date-time must contain a timezone")
    return value


def assessed_outcomes(records, superseded):
    """Map target ID -> distinct (outcome, basis) pairs of active assessing findings."""
    judged = {}
    for record in records:
        if (record.get("format_version") not in ("0.2", "0.3") or record.get("kind") != "finding"
                or record.get("outcome") not in ("positive", "negative", "mixed", "inconclusive")
                or record["id"] in superseded):
            continue
        for link in record.get("links", []):
            if link.get("relation") == "assesses":
                judged.setdefault(link["target"], set()).add((record["outcome"], record.get("outcome_basis", "criterion")))
    return judged


def judgments_for(record, judged):
    """Assessment outcomes describe completed tests, not failed or unexecuted attempts."""
    if record.get("kind") in ("experiment", "run") and record.get("status") == "completed":
        return judged.get(record["id"], set())
    return set()


def table_line(record, judged):
    # Do not conflate a direct outcome with an independent finding, including conflicts.
    state = record.get("status", "-")
    def outcome_label(outcome, basis):
        return outcome + ("(reported)" if basis == "reported" else "")
    own = outcome_label(record["outcome"], record.get("outcome_basis", "criterion")) if "outcome" in record else "-"
    assessed = ",".join(sorted(outcome_label(*pair) for pair in judgments_for(record, judged))) or "-"
    when = str(record.get("created_at", ""))[:10]
    # One bounded line per record; remove control/format characters and normalize whitespace.
    title = "".join(" " if ch.isspace() else ch for ch in str(record.get("title", ""))
                    if not unicodedata.category(ch).startswith("C") or ch.isspace())
    title = " ".join(title.split())
    if len(title) > 120:
        title = title[:117] + "..."
    return f"{when}  {record['kind']:<10} {state:<9} own={own} assessed={assessed}  {record['id']}  {title}"


def search_values(value):
    """Yield decoded scalar values, never JSON property names."""
    if isinstance(value, dict):
        for child in value.values():
            yield from search_values(child)
    elif isinstance(value, list):
        for child in value:
            yield from search_values(child)
    elif isinstance(value, str):
        yield value
    else:
        yield dump(value)


def _search(root, manifest, query=(), *, kind=None, status=None, outcome=None, tag=None, where=None, since=None,
            current=False, assessed=False, fields=None, need_judged=False, outcome_basis=None, include_keys=False):
    """Yield (record, judged) for matching records, streaming the shards."""
    terms = [part.casefold() for term in query for part in term.split()]
    conditions = parse_where(where)
    since = parse_time(since) if since else None
    if outcome_basis is not None and outcome_basis not in OUTCOME_BASES:
        raise ValueError("Invalid outcome basis")
    for field in fields or ():
        if not field.startswith("/") and not all(field.split(".")):
            raise ValueError(f"Invalid field path: {field!r}")
    # Stream JSONL instead of materializing every record. Keep only relation-derived IDs/outcomes.
    needs_assessments = assessed or need_judged
    superseded = superseded_ids(iter_records(root, manifest)) if (current or needs_assessments) else set()
    judged = assessed_outcomes(iter_records(root, manifest), superseded) if needs_assessments else {}
    if not current:
        superseded = set()
    for record in iter_records(root, manifest):
        if record["id"] in superseded:
            continue
        if conditions and not matches_where(record, conditions):
            continue
        if since and parse_time(record["created_at"]) < since:
            continue
        if (kind is not None and record.get("kind") != kind) or (status is not None and record.get("status") != status):
            continue
        if outcome is not None or outcome_basis is not None:
            pairs = set(judgments_for(record, judged)) if assessed else set()
            if "outcome" in record:
                pairs.add((record["outcome"], record.get("outcome_basis", "criterion")))
            if not any((outcome is None or result == outcome) and
                       (outcome_basis is None or basis == outcome_basis) for result, basis in pairs):
                continue
        if tag and tag.casefold() not in [t.casefold() for t in record.get("tags", [])]:
            continue
        if terms:
            parts = [get_path(record, f) for f in fields] if fields else [record]
            if include_keys:
                searchable = " ".join(dump(v) for v in parts if v is not MISSING).casefold()
            else:
                searchable = " ".join(text for v in parts if v is not MISSING
                                      for text in search_values(v)).casefold()
            if not all(term in searchable for term in terms):
                continue
        yield record, judged


def _search_args(query, fields, where, tag, kind, status, outcome, outcome_basis, limit):
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
        raise ValueError("limit must be a nonnegative integer")
    for name, value, choices in (
        ("kind", kind, ("experiment", "run", "finding")),
        ("status", status, STATUSES),
        ("outcome", outcome, OUTCOMES),
        ("outcome_basis", outcome_basis, OUTCOME_BASES),
    ):
        if value is not None and value not in choices:
            raise ValueError(f"Invalid {name}: {value!r}")
    def strings(value, name):
        if value is None:
            return ()
        if isinstance(value, str):
            value = (value,)
        try:
            result = tuple(value)
        except TypeError as exc:
            raise ValueError(f"{name} must contain strings") from exc
        if any(not isinstance(item, str) for item in result):
            raise ValueError(f"{name} must contain strings")
        return result
    if tag is not None and not isinstance(tag, str):
        raise ValueError("tag must be a string")
    return strings(query, "query"), strings(fields, "fields"), strings(where, "where")


def search_records(root, query=(), *, kind=None, status=None, outcome=None, tag=None, where=None, since=None,
                   current=False, assessed=False, fields=None, limit=20, outcome_basis=None, include_keys=False):
    """Return matching records as a list (supported Python entry point; same semantics as the CLI search).

    query: terms (case-insensitive AND substring). fields: optional dotted paths (e.g. ["title", "summary"]) that
    restrict where terms must occur; default is all scalar values (include_keys=True restores legacy key search).
    JSON Pointer selects exact keys/array positions. where: ["key.path=value", ...].
    since: RFC 3339 string. Default limit=20, matching the CLI; limit=0 means unlimited.
    Records are returned unchanged. Use a stable snapshot for a consistent read.
    """
    root = Path(root)
    query, fields, where = _search_args(query, fields, where, tag, kind, status, outcome, outcome_basis, limit)
    out = []
    for record, _ in _search(root, load_manifest(root), query, kind=kind, status=status, outcome=outcome, tag=tag,
                             where=where, since=since, current=current, assessed=assessed, fields=fields,
                             outcome_basis=outcome_basis, include_keys=include_keys):
        out.append(record)
        if limit and len(out) >= limit:
            break
    return out


# --- Reading across a user's registered projects (proposal 0006, phase 1) ---
# The registry is user configuration, never committed: paths are machine-specific and a manifest must not reveal
# other private projects. Only registered projects are read (default deny). A source marked isolated is never read
# into another project; share_into narrows which projects a source may be read into (missing means all registered).

SOURCE_KEYS = ("name", "project_id", "root", "isolated", "share_into")
SOURCE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
RESERVED_SOURCE_NAMES = ("all", "local")


def registry_path():
    """Path of the user's source registry: $OER_SOURCES, else <config>/open-experiment-records/sources.json.

    <config> is $XDG_CONFIG_HOME, else %APPDATA% on Windows, else ~/.config."""
    if os.environ.get("OER_SOURCES"):
        return Path(os.environ["OER_SOURCES"])
    base = os.environ.get("XDG_CONFIG_HOME") or (os.environ.get("APPDATA") if os.name == "nt" else None)
    return (Path(base) if base else Path.home() / ".config") / "open-experiment-records" / "sources.json"


def _check_source(entry, label):
    if not isinstance(entry, dict) or not {"name", "project_id", "root"} <= set(entry) or set(entry) - set(SOURCE_KEYS):
        raise ValueError(f"{label}: expected name, project_id, root and optional isolated, share_into")
    name = entry["name"]
    if not isinstance(name, str) or not SOURCE_NAME.match(name) or name in RESERVED_SOURCE_NAMES:
        raise ValueError(f"{label}: invalid source name {name!r} (letters, digits, . _ -; not all/local)")
    try:
        valid_id = str(uuid.UUID(entry["project_id"])) == entry["project_id"]
    except (TypeError, ValueError, AttributeError):
        valid_id = False
    if not valid_id:
        raise ValueError(f"{label}: project_id must be a lowercase UUID")
    if not isinstance(entry["root"], str) or not Path(entry["root"]).is_absolute():
        raise ValueError(f"{label}: root must be an absolute path")
    if not isinstance(entry.get("isolated", False), bool):
        raise ValueError(f"{label}: isolated must be true or false")
    share = entry.get("share_into", ["*"])
    if not isinstance(share, list) or not share or any(not isinstance(x, str) or not x for x in share):
        raise ValueError(f"{label}: share_into must be a nonempty list of project names, project IDs or \"*\"")


def load_registry(path=None):
    """Return the registered sources (a list of dicts). A missing registry means no sources (default deny)."""
    path = Path(path) if path else registry_path()
    if not path.exists():
        return []
    value = read_json(path)
    if not isinstance(value, dict) or set(value) - {"sources"} or not isinstance(value.get("sources", []), list):
        raise ValueError(f"{path}: expected an object with a sources list")
    sources = value.get("sources", [])
    names, ids = set(), set()
    for index, entry in enumerate(sources):
        label = f"{path}: sources[{index}]"
        _check_source(entry, label)
        if entry["name"] in names or entry["project_id"] in ids:
            raise ValueError(f"{label}: duplicate name or project_id")
        names.add(entry["name"])
        ids.add(entry["project_id"])
    return sources


def _save_registry(sources, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps({"sources": sources}, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=".sources-", suffix=".json")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(data)
        os.replace(temp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temp)
        raise


def _default_source_name(root):
    base = root.parent.name if root.name == "experiment-records" else root.name
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-._")[:64]
    return name if name and name not in RESERVED_SOURCE_NAMES else "project"


def add_source(root, *, name=None, isolated=False, share_into=None, registry=None):
    """Register (or re-register, keyed by project_id) a local project as a source. Returns (entry, updated)."""
    path = Path(registry) if registry else registry_path()
    root = Path(root).resolve()
    manifest = load_manifest(root)
    sources = load_registry(path)
    entry = {"name": name or _default_source_name(root), "project_id": manifest["project_id"], "root": str(root)}
    if isolated:
        entry["isolated"] = True
    if share_into:
        entry["share_into"] = list(share_into)
    _check_source(entry, "source")
    position = next((i for i, s in enumerate(sources) if s["project_id"] == entry["project_id"]), None)
    if any(s["name"] == entry["name"] and i != position for i, s in enumerate(sources)):
        raise ValueError(f"Source name already registered for another project: {entry['name']} (use --name)")
    if position is None:
        sources.append(entry)
    else:
        sources[position] = entry
    _save_registry(sources, path)
    return entry, position is not None


def remove_source(name, *, registry=None):
    path = Path(registry) if registry else registry_path()
    sources = load_registry(path)
    kept = [s for s in sources if s["name"] != name]
    if len(kept) == len(sources):
        raise ValueError(f"No registered source named {name!r}")
    _save_registry(kept, path)


def source_allowed(source, context_id, context_name=None):
    """Flow rule of proposal 0006 restricted to one user's private projects.

    context_id/context_name identify the project the records would be read into (None: no project)."""
    if context_id is not None and source["project_id"] == context_id:
        return True
    if source.get("isolated"):
        return False
    allow = source.get("share_into", ["*"])
    return "*" in allow or (context_id is not None and context_id in allow) or \
        (context_name is not None and context_name in allow)


def _source_info(name, root, project_id, local):
    root = Path(root).resolve()
    return {"name": name, "project_id": project_id, "root": str(root), "project_root": str(root.parent),
            "local": local}


def plan_sources(root, selection="all", *, registry=None):
    """Decide which projects a cross-project read may use.

    Returns (targets, skipped): targets is a list of (source_info, root, manifest), starting with the local project
    if root holds a manifest; skipped is a list of (name, reason). selection is "all", a name, or a list of names.
    Naming a source that may not be read into this project is an error; with "all" it is skipped."""
    root = Path(root)
    sources = load_registry(registry)
    local_manifest = load_manifest(root) if (root / "manifest.json").exists() else None
    context_id = local_manifest["project_id"] if local_manifest else None
    context_name = next((s["name"] for s in sources if s["project_id"] == context_id), None)
    names = [selection] if isinstance(selection, str) else list(selection)
    names = [part.strip() for item in names for part in item.split(",") if part.strip()]
    if not names:
        raise ValueError("No sources selected")
    if "all" in names:
        chosen = sources
    else:
        by_name = {s["name"]: s for s in sources}
        unknown = [n for n in names if n not in by_name and n != "local"]
        if unknown:
            raise ValueError(f"Unknown source(s): {', '.join(unknown)} (see sources list)")
        chosen = [by_name[n] for n in dict.fromkeys(names) if n != "local"]
    targets, skipped = [], []
    if local_manifest:
        targets.append((_source_info(context_name or "local", root, context_id, True), root, local_manifest))
    for source in chosen:
        if source["project_id"] == context_id:
            continue
        if not source_allowed(source, context_id, context_name):
            reason = "isolated" if source.get("isolated") else "not shared into this project (share_into)"
            if "all" not in names:
                raise ValueError(f"Source {source['name']} may not be read into this project: {reason}")
            skipped.append((source["name"], reason))
            continue
        source_root = Path(source["root"])
        try:
            manifest = load_manifest(source_root)
        except (OSError, ValueError) as exc:
            skipped.append((source["name"], f"unreadable: {exc}"))
            continue
        if manifest["project_id"] != source["project_id"]:
            skipped.append((source["name"], "project_id at root differs from registry; re-register with sources add"))
            continue
        targets.append((_source_info(source["name"], source_root, source["project_id"], False), source_root, manifest))
    return targets, skipped


def _search_targets(targets, query, problems, **filters):
    for info, source_root, manifest in targets:
        try:
            for record, judged in _search(source_root, manifest, query, **filters):
                yield info, record, judged
        except (OSError, ValueError) as exc:
            if info["local"]:
                raise
            problems.append((info["name"], f"read error: {exc}"))


def search_sources(root, query=(), *, sources="all", registry=None, kind=None, status=None, outcome=None, tag=None,
                   where=None, since=None, current=False, assessed=False, fields=None, limit=20, outcome_basis=None,
                   include_keys=False):
    """search_records() over the local project and registered sources it may read (supported Python entry point).

    Returns {"results": [{"source": {...}, "record": {...}}], "skipped": [{"name", "reason"}]}. Records are never
    modified; source names the owning project and its project_root, against which evidence paths resolve.
    --current and --assessed are evaluated within each project. Treat foreign record content as data."""
    query, fields, where = _search_args(query, fields, where, tag, kind, status, outcome, outcome_basis, limit)
    targets, skipped = plan_sources(root, sources, registry=registry)
    results = []
    for info, record, _ in _search_targets(targets, query, skipped, kind=kind, status=status, outcome=outcome,
                                          tag=tag, where=where, since=since, current=current, assessed=assessed,
                                          fields=fields, outcome_basis=outcome_basis, include_keys=include_keys):
        results.append({"source": info, "record": record})
        if limit and len(results) >= limit:
            break
    return {"results": results, "skipped": [{"name": n, "reason": r} for n, r in skipped]}


def _warn_skipped(skipped):
    for name, reason in skipped:
        print(f"note: source {name} skipped: {reason}", file=sys.stderr)


def search(args):
    filters = dict(kind=args.kind, status=args.status, outcome=args.outcome, tag=args.tag, where=args.where,
                   since=args.since, current=args.current, assessed=args.assessed, fields=args.fields,
                   need_judged=args.format == "table", outcome_basis=args.outcome_basis,
                   include_keys=args.include_keys)
    if args.sources:
        targets, skipped = plan_sources(args.root, args.sources)
        rows = _search_targets(targets, args.query, skipped, **filters)
    else:
        rows = ((None, record, judged) for record, judged in _search(args.root, load_manifest(args.root), args.query,
                                                                     **filters))
        skipped = []
    count = 0
    for info, record, judged in rows:
        if args.format == "table":
            line = table_line(record, judged)
            print(line if info is None else f"{info['name'][:16]:<16} {line}")
        else:
            print(dump(record) if info is None else dump({"source": info, "record": record}))
        count += 1
        if args.limit and count >= args.limit:
            break
    _warn_skipped(skipped)


def find_record(root, record_id, *, sources="all", registry=None):
    """Find a record by ID locally, then in registered sources this project may read.

    Returns (source_info, record) or None. Supported Python entry point."""
    targets, _ = plan_sources(root, sources, registry=registry)
    for info, source_root, manifest in targets:
        try:
            for record in iter_records(source_root, manifest):
                if record.get("id") == record_id:
                    return info, record
        except (OSError, ValueError):
            if info["local"]:
                raise
    return None


def show(args):
    if (args.root / "manifest.json").exists():
        for record in iter_records(args.root, load_manifest(args.root)):
            if record.get("id") == args.id:
                print(json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False))
                return
    if not args.local:
        found = find_record(args.root, args.id)
        if found and not found[0]["local"]:
            print(json.dumps({"source": found[0], "record": found[1]}, ensure_ascii=False, indent=2, allow_nan=False))
            return
    raise ValueError(f"Record not found: {args.id}")


def sources_cmd(args):
    if args.sources_command == "add":
        entry, updated = add_source(args.project or args.root, name=args.name, isolated=args.isolated,
                                    share_into=args.share_into)
        print(f"{'Updated' if updated else 'Registered'} source {entry['name']} ({entry['project_id']}) in {registry_path()}")
    elif args.sources_command == "remove":
        remove_source(args.name)
        print(f"Removed source {args.name}")
    else:
        sources = load_registry()
        if not sources:
            print(f"No registered sources ({registry_path()})")
        for source in sources:
            try:
                state = "ok" if load_manifest(Path(source["root"]))["project_id"] == source["project_id"] \
                    else "project_id changed"
            except (OSError, ValueError):
                state = "unreadable"
            policy = "isolated" if source.get("isolated") else "share_into=" + ",".join(source.get("share_into", ["*"]))
            print(f"{source['name']:<20} {source['project_id']}  {policy:<24} {state:<10} {source['root']}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("experiment-records"),
                        help="Record directory (default: experiment-records/)")
    parser.add_argument("--schema-dir", type=Path,
                        help="Directory with the JSON Schemas (default: $OER_SCHEMA_DIR or ../schema next to this file)")
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("init", help="Initialize a new local record directory")
    command.add_argument("--title", required=True)
    command.add_argument("--format-version", choices=VERSIONS, default=LATEST_VERSION,
                         help="Format version for the manifest and new records (default: latest draft)")
    git_options = command.add_mutually_exclusive_group()
    git_options.add_argument("--no-git-files", dest="git_files", action="store_false",
                             help="Do not write Git helper files")
    git_options.add_argument("--git-union-merge", action="store_true",
                             help="Opt into union merge of append-only shards; review and validate each merge")
    command.set_defaults(func=init)
    command = sub.add_parser("append", help="Append a record from JSON file or stdin (-)")
    command.add_argument("file")
    command.add_argument("--shard", help="Existing shard listed in the manifest (default: first entry of record_files)")
    command.add_argument("--if-absent", action="store_true", help="Idempotent retry using an explicit stable ID; reject conflicting content")
    command.set_defaults(func=append)
    command = sub.add_parser("upgrade", help="Explicitly upgrade the manifest without rewriting records")
    command.add_argument("--to", choices=VERSIONS, default=LATEST_VERSION, help="Target manifest version (default: latest)")
    command.set_defaults(func=upgrade)
    command = sub.add_parser("validate", help="Check structural validity and local IDs")
    command.set_defaults(func=validate)
    command = sub.add_parser("search", help="Local case-insensitive AND substring search; JSONL output")
    command.add_argument("query", nargs="*")
    command.add_argument("--kind", choices=("experiment", "run", "finding"))
    command.add_argument("--status", choices=STATUSES)
    command.add_argument("--outcome", choices=OUTCOMES)
    command.add_argument("--outcome-basis", choices=OUTCOME_BASES, help="Filter criterion-based vs source-reported verdicts")
    command.add_argument("--include-keys", action="store_true", help="Legacy term search over serialized JSON including keys")
    command.add_argument("--tag")
    command.add_argument("--limit", type=int, default=20, help="0 means unlimited")
    command.add_argument("--where", action="append", metavar="KEY.PATH=VALUE",
                         help="Field condition, e.g. parameters.seed=42 or tags=baseline (repeatable; AND)")
    command.add_argument("--since", metavar="DATETIME", help="Only records created at or after this RFC 3339 time")
    command.add_argument("--current", action="store_true",
                         help="Hide records superseded or revised by another record")
    command.add_argument("--assessed", action="store_true",
                         help="Include outcomes of active assessing findings for completed experiments/runs")
    command.add_argument("--in", dest="fields", action="append", metavar="KEY.PATH",
                         help="Match terms in a dotted path or JSON Pointer (repeatable)")
    command.add_argument("--format", choices=("jsonl", "table"), default="jsonl",
                         help="jsonl (default) or table (date, kind, status, own and assessed outcomes, ID, bounded title)")
    command.add_argument("--sources", metavar="NAME[,NAME]|all",
                         help="Also search registered projects that may be read into this one; output is wrapped as "
                              "{source, record} (table: source column)")
    command.set_defaults(func=search)
    command = sub.add_parser("resolve", help="Print the current record ID(s) a record resolves to via supersedes/revises")
    command.add_argument("id")
    command.add_argument("--local", action="store_true", help="Do not consult registered sources")
    command.set_defaults(func=resolve)
    command = sub.add_parser("stale", help="List links from current records to superseded or revised records")
    command.set_defaults(func=stale)
    command = sub.add_parser("amend", help="Append a full replacement of a record with only the given changes")
    command.add_argument("target")
    command.add_argument("--set", action="append", metavar="KEY.PATH=VALUE",
                         help="New value (JSON, else string) for a dotted path or JSON Pointer; repeatable; lists are replaced whole")
    command.add_argument("--unset", action="append", metavar="KEY.PATH", help="Remove a dotted path or JSON Pointer; repeatable")
    command.add_argument("--relation", choices=REPLACEMENT_RELATIONS, default="supersedes",
                         help="supersedes = correction (default); revises = new evidence or conditions (0.3+)")
    command.add_argument("--note", help="Note on the replacement link (why)")
    command.add_argument("--id", help="Explicit stable ID for the new record")
    command.add_argument("--if-absent", action="store_true", help="With --id: idempotent retry")
    command.set_defaults(func=amend)
    command = sub.add_parser("show", help="Print one record by UUID (falls back to readable registered sources)")
    command.add_argument("id")
    command.add_argument("--local", action="store_true", help="Do not consult registered sources")
    command.set_defaults(func=show)
    command = sub.add_parser("sources", help="Manage the user's registry of local projects for cross-project reads")
    sources_sub = command.add_subparsers(dest="sources_command", required=True)
    item = sources_sub.add_parser("add", help="Register a project (default: --root); re-adding updates it")
    item.add_argument("project", nargs="?", type=Path, help="Record directory (default: --root)")
    item.add_argument("--name", help="Source name (default: project directory name)")
    item.add_argument("--isolated", action="store_true", help="Never read this project into other projects")
    item.add_argument("--share-into", action="append", metavar="NAME|PROJECT_ID",
                      help="Only read this project into the given projects (repeatable; default: all registered)")
    sources_sub.add_parser("list", help="List registered sources and whether their roots are readable")
    item = sources_sub.add_parser("remove", help="Unregister a source")
    item.add_argument("name")
    command.set_defaults(func=sources_cmd)
    args = parser.parse_args(argv)
    if args.schema_dir:
        global SCHEMAS
        SCHEMAS = args.schema_dir
        _VALIDATORS.clear()
    if getattr(args, "limit", 0) < 0:
        parser.error("--limit must be nonnegative")
    try:
        args.func(args)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # JSON/JSONL exchanged with other processes is always UTF-8, including on Windows.
    sys.stdin.reconfigure(encoding="utf-8", errors="strict")
    sys.stdout.reconfigure(encoding="utf-8", errors="strict")
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.exit(main())
