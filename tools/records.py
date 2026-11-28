"""Small local reference CLI for Open Experiment Records v0.1."""
import argparse
import contextlib
import datetime as dt
import json
import os
from pathlib import Path
import sys
import uuid

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError

SCHEMAS = Path(os.environ.get("OER_SCHEMA_DIR") or Path(__file__).resolve().parents[1] / "schema")
VERSIONS = ("0.1", "0.2")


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
def locked(path):
    """Advisory exclusive lock for appends (POSIX); several processes may append to one shard safely."""
    try:
        import fcntl
    except ImportError:  # pragma: no cover - non-POSIX
        yield
        return
    with open(path.with_name(path.name + ".lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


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
                if validate:
                    check(record_validator(record), record, label)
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
    check(validator("manifest", "0.2" if args.format_version == "0.2" else "0.1"), manifest, "manifest")
    shard.parent.mkdir(parents=True, exist_ok=True)
    with shard.open("x", encoding="utf-8"):
        pass
    with path.open("x", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(path)


def validate(args):
    manifest = load_manifest(args.root)
    ids = set()
    for record in iter_records(args.root, manifest, validate=True):
        if record["id"] in ids:
            raise ValueError(f"Duplicate record ID: {record['id']}")
        ids.add(record["id"])
    print(f"Valid: {len(ids)} records in {len(manifest['record_files'])} shard(s)")


def append(args):
    manifest = load_manifest(args.root)
    value = parse(sys.stdin.read()) if args.file == "-" else read_json(Path(args.file))
    if not isinstance(value, dict):
        raise ValueError("Append expects a JSON object")
    value.setdefault("format_version", manifest.get("format_version", "0.1"))
    value.setdefault("id", str(uuid.uuid4()))
    value.setdefault("project_id", manifest["project_id"])
    value.setdefault("created_at", dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
    check(record_validator(value), value, "record")
    if value["project_id"] != manifest["project_id"]:
        raise ValueError("Record project_id differs from manifest")
    name = args.shard or manifest["record_files"][0]
    if name not in manifest["record_files"]:
        raise ValueError("Shard must be listed in manifest.record_files")
    path = shard_path(args.root, name)
    # Advisory lock around the duplicate check and the write. No implicit network or git writes.
    with locked(path):
        for record in iter_records(args.root, manifest):
            if record.get("id") == value["id"]:
                raise ValueError(f"Duplicate record ID: {value['id']}")
        with path.open("r+b") as handle:
            handle.seek(0, 2)
            if handle.tell():
                handle.seek(-1, 2)
                if handle.read(1) != b"\n":
                    handle.write(b"\n")
            handle.write((dump(value) + "\n").encode("utf-8"))
    print(value["id"])


def get_path(record, dotted):
    value = record
    for part in dotted.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def parse_where(items):
    out = []
    for item in items or []:
        if "=" not in item:
            raise ValueError(f"--where expects key.path=value, got {item!r}")
        key, raw = item.split("=", 1)
        try:
            expected = parse(raw)
        except ValueError:
            expected = raw
        out.append((key, expected))
    return out


def matches_where(record, conditions):
    for key, expected in conditions:
        actual = get_path(record, key)
        if isinstance(actual, list):
            if expected not in actual and str(expected) not in [str(a) for a in actual]:
                return False
        elif actual != expected and str(actual) != str(expected):
            return False
    return True


def parse_time(text):
    value = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    return value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)


def search(args):
    manifest = load_manifest(args.root)
    terms = [part.casefold() for term in args.query for part in term.split()]
    conditions = parse_where(args.where)
    since = parse_time(args.since) if args.since else None
    records = list(iter_records(args.root, manifest))
    superseded = {link["target"] for record in records for link in record.get("links", [])
                  if link.get("relation") == "supersedes"} if args.current else set()
    count = 0
    for record in records:
        if record["id"] in superseded:
            continue
        if conditions and not matches_where(record, conditions):
            continue
        if since and parse_time(record["created_at"]) < since:
            continue
        if any(getattr(args, key) is not None and record.get(key) != getattr(args, key)
               for key in ("kind", "status", "outcome")):
            continue
        if args.tag and args.tag.casefold() not in [tag.casefold() for tag in record.get("tags", [])]:
            continue
        searchable = dump(record).casefold()
        if not all(term in searchable for term in terms):
            continue
        print(dump(record))
        count += 1
        if args.limit and count >= args.limit:
            break


def show(args):
    manifest = load_manifest(args.root)
    for record in iter_records(args.root, manifest):
        if record.get("id") == args.id:
            print(json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False))
            return
    raise ValueError(f"Record not found: {args.id}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("experiment-records"),
                        help="Record directory (default: experiment-records/)")
    parser.add_argument("--schema-dir", type=Path,
                        help="Directory with the JSON Schemas (default: $OER_SCHEMA_DIR or ../schema next to this file)")
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("init", help="Initialize a new local record directory")
    command.add_argument("--title", required=True)
    command.add_argument("--format-version", choices=VERSIONS, default="0.1",
                         help="Format version for the manifest and new records (0.2 is a draft)")
    command.set_defaults(func=init)
    command = sub.add_parser("append", help="Append a record from JSON file or stdin (-)")
    command.add_argument("file")
    command.add_argument("--shard", help="Existing shard listed in the manifest")
    command.set_defaults(func=append)
    command = sub.add_parser("validate", help="Check structural validity and local IDs")
    command.set_defaults(func=validate)
    command = sub.add_parser("search", help="Local case-insensitive AND substring search; JSONL output")
    command.add_argument("query", nargs="*")
    command.add_argument("--kind", choices=("experiment", "run", "finding"))
    command.add_argument("--status", choices=("planned", "completed", "failed", "aborted"))
    command.add_argument("--outcome", choices=("positive", "negative", "mixed", "inconclusive"))
    command.add_argument("--tag")
    command.add_argument("--limit", type=int, default=20, help="0 means unlimited")
    command.add_argument("--where", action="append", metavar="KEY.PATH=VALUE",
                         help="Field condition, e.g. parameters.seed=42 or tags=baseline (repeatable; AND)")
    command.add_argument("--since", metavar="DATETIME", help="Only records created at or after this RFC 3339 time")
    command.add_argument("--current", action="store_true",
                         help="Hide records that another record supersedes")
    command.set_defaults(func=search)
    command = sub.add_parser("show", help="Print one record by UUID")
    command.add_argument("id")
    command.set_defaults(func=show)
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
    sys.exit(main())
