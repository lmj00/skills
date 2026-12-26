"""Count the first observed stop of each decision in a single ordered path."""

import argparse
import csv
import json
import re
import sqlite3
import sys
from pathlib import Path

from sources import mapped


def analyze(stream, expected=None):
    reader = csv.reader(stream, strict=True)
    header = next(reader, [])
    if header:
        header[0] = header[0].lstrip("\ufeff")
    if header[:1] != ["id"]:
        raise ValueError("CSV needs an id header or use --stage for logs")

    def rows():
        for row in reader:
            if row:
                yield reader.line_num, row[0].strip(), [x.strip() for x in row[1:]]

    return summarize(header[1:], rows(), expected)


def summarize(names, rows, expected):
    if (
        len(names) < 2
        or "id" in names
        or len(set(names)) != len(names)
        or any(not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", s) for s in names)
    ):
        raise ValueError("use at least two distinct lowercase stage names")
    if expected is not None and expected < 1:
        raise ValueError("expected must be positive")
    stages = [dict(name=n, reached=0, passed=0, blocked=0, unknown=0) for n in names]
    seen = set()
    for line, key, values in rows:
        if len(values) != len(names):
            raise ValueError(f"record {line} has the wrong column count")
        if not key or not key.isprintable() or key in seen:
            raise ValueError(f"record {line} needs a unique nonempty id")
        seen.add(key)
        active = True
        for stage, token in zip(stages, values):
            if token is None:
                token = "unknown" if active else "-"
            if not active:
                if token != "-":
                    raise ValueError(f"record {line} must use - after a stop")
                continue
            if token not in ("pass", "fail", "unknown"):
                raise ValueError(
                    f"record {line} needs pass, fail or unknown at a reached stage"
                )
            stage["reached"] += 1
            if token == "pass":
                stage["passed"] += 1
            else:
                stage["blocked" if token == "fail" else "unknown"] += 1
                active = False
    observed = len(seen)
    if not observed:
        raise ValueError("no decisions supplied")
    if expected is not None and observed > expected:
        raise ValueError("more unique decisions than expected, check the cohort")
    missing = expected - observed if expected is not None else None
    unknown = sum(s["unknown"] for s in stages)
    completed = stages[-1]["passed"]
    blocked = sum(s["blocked"] for s in stages)
    if completed + blocked + unknown != observed:
        raise RuntimeError("decision totals do not reconcile")
    for s in stages:
        known = s["reached"] - s["unknown"]
        s["blocked_rate_known"] = s["blocked"] / known if known else None
    highest = max(s["blocked"] for s in stages)
    return dict(
        status="incomplete" if missing or unknown else "accounted",
        expected=expected,
        observed=observed,
        missing=missing,
        completed=completed,
        blocked=blocked,
        unknown=unknown,
        stages=stages,
        largest_observed_stops=[
            s["name"] for s in stages if highest and s["blocked"] == highest
        ],
    )


def render(result):
    missing = result["missing"] if result["missing"] is not None else "unchecked"
    print(
        f"{result['status'].upper()}  observed {result['observed']}  missing {missing}"
    )
    print(
        f"Completed {result['completed']}  blocked {result['blocked']}  unknown {result['unknown']}"
    )
    if "source" in result:
        source = result["source"]
        print(
            f"Source records {source['records']}  unmatched events {source['unmatched']}"
        )
    for s in result["stages"]:
        rate = s["blocked_rate_known"]
        pct = "n/a" if rate is None else f"{rate:.1%}"
        print(
            f"{s['name']}  reached {s['reached']}  passed {s['passed']}  "
            f"blocked {s['blocked']}  unknown {s['unknown']}  blocked among known {pct}"
        )
    print(
        "Most observed stops by count  "
        + (", ".join(result["largest_observed_stops"]) or "none")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("inputs", nargs="+", help="local files, or - for stdin")
    parser.add_argument("--id", help="decision ID field, defaults to id")
    parser.add_argument(
        "--stage",
        action="append",
        help="ordered NAME=FIELD[:PASS:FAIL] or NAME=PASS_EVENT:FAIL_EVENT",
    )
    parser.add_argument(
        "--event", help="event name field for multiple records per decision"
    )
    parser.add_argument("--start", help="event identifying each upstream opportunity")
    parser.add_argument("--records", help="field path to a JSON array")
    parser.add_argument("--table", help="read a local SQLite table in read-only mode")
    parser.add_argument(
        "--format", choices=["auto", "json", "jsonl", "logfmt"], default="auto"
    )
    parser.add_argument("--expected", type=int, help="number of planned decision IDs")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if args.stage:
            if args.inputs.count("-") > 1:
                raise ValueError("stdin can only be read once")
            args.id = args.id or "id"
            stats = dict(records=0, unmatched=0)
            names, rows = mapped(args, stats)
            result = summarize(names, rows, args.expected)
            result["source"] = stats
        elif len(args.inputs) != 1 or any(
            (
                args.id,
                args.table,
                args.records,
                args.event,
                args.start,
                args.format != "auto",
            )
        ):
            raise ValueError("supply ordered --stage arguments for raw sources")
        elif args.inputs[0] == "-":
            result = analyze(sys.stdin, args.expected)
        else:
            with Path(args.inputs[0]).open(
                "r", encoding="utf-8-sig", newline=""
            ) as stream:
                result = analyze(stream, args.expected)
    except sqlite3.Error:
        parser.error("cannot read SQLite table")
    except OSError:
        parser.error("cannot open or read the input file")
    except UnicodeError:
        parser.error("expected UTF-8 input")
    except (ValueError, csv.Error) as e:
        parser.error(str(e))
    if args.json:
        print(json.dumps(result, allow_nan=False))
    else:
        render(result)
    return 3 if result["status"] == "incomplete" else 0


if __name__ == "__main__":
    sys.exit(main())
