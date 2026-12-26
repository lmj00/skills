"""Read local decision records or join event logs without writing intermediate files."""

import json
import shlex
import sqlite3
import sys
from contextlib import closing, nullcontext
from pathlib import Path


def unique_object(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("duplicate field in input")
        data[key] = value
    return data


def field(record, path):
    for key in path.split("."):
        if record is None:
            return None
        if not isinstance(record, dict):
            raise ValueError("expected an object along the mapped field path")
        record = record.get(key)
    return record


def database(path, table, fields):
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA query_only = ON")
        db.execute("PRAGMA trusted_schema = OFF")
        found = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
        if not found:
            raise ValueError("table not found")

        def quote(name):
            return '"' + name.replace('"', '""') + '"'

        db.row_factory = sqlite3.Row
        names = [row[1] for row in db.execute(f"PRAGMA table_info({quote(table)})")]
        if not fields.issubset(names):
            raise ValueError("a mapped column is missing from the table")
        columns = ", ".join(quote(name) for name in sorted(fields))
        for row in db.execute(f"SELECT {columns} FROM {quote(table)}"):
            yield dict(row)


def read_source(path, args, fields):
    if args.table:
        if path == "-" or args.format != "auto":
            raise ValueError("use --table with a database file and no --format")
        yield from database(path, args.table, fields)
        return
    source = (
        nullcontext(sys.stdin) if path == "-" else Path(path).open(encoding="utf-8-sig")
    )
    with source as stream:
        fmt = args.format
        for line_no, line in enumerate(stream, 1):
            line = line.lstrip("\ufeff").strip()
            if not line:
                continue
            if fmt == "auto":
                if line.startswith("[") or (
                    line.startswith("{") and not line.endswith("}")
                ):
                    fmt = "json"
                elif line.startswith("{"):
                    fmt = "jsonl"
                else:
                    fmt = "logfmt"
            if fmt == "logfmt":
                if args.records:
                    raise ValueError("--records is only for JSON")
                items = (s.split("=", 1) for s in shlex.split(line) if "=" in s)
                yield unique_object(items)
                continue
            if fmt == "json":
                line += "\n" + stream.read()
            try:
                data = json.loads(line, object_pairs_hook=unique_object)
            except json.JSONDecodeError:
                raise ValueError(f"invalid JSON near line {line_no}") from None
            if args.records:
                data = field(data, args.records)
                if not isinstance(data, list):
                    raise ValueError("--records must locate an array")
            if isinstance(data, list):
                yield from data
            else:
                yield data


def decisions(args, stats, fields):
    for path in args.inputs:
        for record in read_source(path, args, fields):
            stats["records"] += 1
            if not isinstance(record, dict):
                raise ValueError("expected an object per record")
            yield record


def identity(record, path):
    key = field(record, path)
    if (
        type(key) not in (str, int)
        or not str(key).strip()
        or not str(key).isprintable()
    ):
        raise ValueError("missing or invalid decision ID, check --id")
    return str(key).strip()


def parse_stages(specs, events):
    names, mappings = [], []
    for spec in specs:
        name, _, source = spec.partition("=")
        parts = (source if "=" in spec else name).split(":")
        if not all(parts) or len(parts) not in ((2,) if events else (1, 3)):
            raise ValueError("check --stage syntax for record or event mode")
        if len(parts) > 1 and parts[-2] == parts[-1]:
            raise ValueError("pass and fail must differ")
        names.append(name)
        mappings.append(parts)
    return names, mappings


def record_rows(records, args, mappings):
    for n, record in enumerate(records, 1):
        values = []
        for path, *labels in mappings:
            v = field(record, path)
            if v is None:
                outcome = None
            elif type(v) not in (str, int, bool):
                raise ValueError(f"record {n} needs a scalar stage value")
            elif labels:
                value = str(v).lower() if isinstance(v, bool) else str(v)
                outcome = dict(zip(labels, ("pass", "fail"))).get(value)
            else:
                token = str(v).lower()
                outcome = {
                    "pass": "pass",
                    "true": "pass",
                    "1": "pass",
                    "fail": "fail",
                    "false": "fail",
                    "0": "fail",
                    "unknown": "unknown",
                    "-": "-",
                }.get(token)
            if v is not None and outcome is None:
                raise ValueError(f"unmapped value at record {n}, check --stage")
            values.append(outcome)
        yield n, identity(record, args.id), values


def event_rows(records, args, mappings, stats):
    # Use the declared path, never the order in which services flushed logs.
    signals = {args.start: (0, "pass")}
    for index, labels in enumerate(mappings, 1):
        for label, outcome in zip(labels, ("pass", "fail")):
            if label in signals:
                raise ValueError("each event name must be unique")
            signals[label] = (index, outcome)
    groups = {}
    for n, record in enumerate(records, 1):
        event = field(record, args.event)
        if not isinstance(event, str) or event not in signals:
            stats["unmatched"] += 1
            continue
        key = identity(record, args.id)
        if key not in groups:
            groups[key] = (n, [None] * (1 + len(mappings)))
        _, values = groups[key]
        index, outcome = signals[event]
        if values[index] is not None:
            raise ValueError(
                f"repeated stage at record {n}, check retries and ID scope"
            )
        values[index] = outcome
    for key, (n, values) in groups.items():
        if not values[0]:
            raise ValueError(f"missing start for record {n}, check cohort and window")
        yield n, key, values[1:]


def mapped(args, stats):
    if bool(args.event) != bool(args.start):
        raise ValueError("use --event and --start together")
    if args.records and args.table:
        raise ValueError("--records is only for JSON")
    names, mappings = parse_stages(args.stage, bool(args.event))
    fields = (
        {args.id, args.event} if args.event else {args.id, *(m[0] for m in mappings)}
    )
    records = decisions(args, stats, fields)
    if args.event:
        return names, event_rows(records, args, mappings, stats)
    return names, record_rows(records, args, mappings)
