"""Audit matched runs against the previous version and a simple alternative."""

import argparse
import csv
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path
import re
import sys

FIELDS = {"group", "run", "variant", "value"}
CONTROLS = ("baseline", "naive")
ARMS = (*CONTROLS, "candidate")
EXIT = {"ADOPT": 0, "REJECT": 1, "DEFER": 3}


def number(text):
    """Compare decimal inputs before rounding values for display."""
    if len(text) > 100 or not re.fullmatch(
        r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?", text
    ):
        raise ValueError("expected a finite decimal number")
    value = Decimal(text)
    if abs(value.adjusted()) > 100:
        raise ValueError("expected a decimal exponent between -100 and 100")
    return Fraction(value)


def read_runs(stream):
    rows = csv.DictReader(stream, strict=True)
    if (
        not rows.fieldnames
        or len(rows.fieldnames) != 4
        or set(rows.fieldnames) != FIELDS
    ):
        raise ValueError("expected CSV columns group,run,variant,value")
    runs = defaultdict(dict)
    for row in rows:
        line = rows.line_num
        if None in row or None in row.values():
            raise ValueError(f"line {line} has the wrong number of fields")
        group, run, arm, text = (
            row[k].strip() for k in ("group", "run", "variant", "value")
        )
        if not all(s and s.isprintable() for s in (group, run)) or arm not in ARMS:
            raise ValueError(
                f"line {line} needs a group, run and baseline, candidate or naive variant"
            )
        pair = runs[group, run]
        if arm in pair:
            raise ValueError(
                f"line {line} repeats {arm} for group {group!r}, run {run!r}"
            )
        try:
            pair[arm] = None if text in ("", "failed") else number(text)
        except ValueError as err:
            raise ValueError(f"line {line} {err}") from None
    return runs


def compare(runs, control, sign, minimum):
    def passes(gain):
        return gain > 0 and gain >= minimum

    # Accumulate once. Omitting a group then takes constant time.
    groups = defaultdict(lambda: [0, Fraction(0)])
    gains = []
    for (group, _), values in runs.items():
        gain = sign * (values["candidate"] - values[control])
        gains.append(gain)
        groups[group][0] += 1
        groups[group][1] += gain
    n = len(gains)
    total = sum(gains)
    mean = total / n
    equal_groups = sum(subtotal / count for count, subtotal in groups.values()) / len(
        groups
    )
    reference = sum(row[control] for row in runs.values()) / n
    candidate = sum(row["candidate"] for row in runs.values()) / n
    sensitive = []
    for group, (count, subtotal) in sorted(groups.items()):
        if count < n:
            remaining = (total - subtotal) / (n - count)
            if passes(remaining) != passes(mean):
                sensitive.append(
                    dict(group=group, remaining_pairs=n - count, gain=float(remaining))
                )
    return dict(
        reference_mean=float(reference),
        candidate_mean=float(candidate),
        gain=float(mean),
        gain_pct=float(100 * mean / reference)
        if reference > 0 and candidate >= 0
        else None,
        gain_range=[float(min(gains)), float(max(gains))],
        wins=sum(g > 0 for g in gains),
        ties=gains.count(0),
        losses=sum(g < 0 for g in gains),
        passes=passes(mean),
        equal_group_gain=float(equal_groups),
        weighting_flip=passes(mean) != passes(equal_groups),
        omission_flips=sensitive,
    )


def evaluate(runs, expected, direction, minimum):
    issues = []
    for (group, run), values in sorted(runs.items()):
        for arm in ARMS:
            if values.get(arm) is None:
                issues.append(
                    dict(
                        group=group,
                        run=run,
                        variant=arm,
                        problem="failed" if arm in values else "missing",
                    )
                )
    complete = sum(all(row.get(k) is not None for k in ARMS) for row in runs.values())
    groups = len({group for group, _ in runs})
    result = dict(
        direction=direction,
        min_gain=float(minimum),
        expected=expected,
        observed=len(runs),
        complete=complete,
        groups=groups,
        issues=issues,
    )
    if issues or len(runs) != expected:
        return dict(result, verdict="DEFER", reason="incomplete_or_unexpected_runs")
    comparisons = {
        k: compare(runs, k, 1 if direction == "higher" else -1, minimum)
        for k in CONTROLS
    }
    result["comparisons"] = comparisons
    failed = [k for k, row in comparisons.items() if not row["passes"]]
    if failed:
        return dict(result, verdict="REJECT", reason="missed_" + "_and_".join(failed))
    if groups < 2:
        return dict(result, verdict="DEFER", reason="only_one_group")
    if any(
        row["weighting_flip"] or row["omission_flips"] for row in comparisons.values()
    ):
        return dict(result, verdict="DEFER", reason="group_sensitive")
    return dict(result, verdict="ADOPT", reason="passed_screen")


def display(report):
    reasons = {
        "incomplete_or_unexpected_runs": "Reconcile missing, failed or unexpected runs.",
        "missed_baseline": "The candidate misses the target against the baseline.",
        "missed_naive": "The candidate misses the target against the simple rule.",
        "missed_baseline_and_naive": "The candidate misses both targets.",
        "only_one_group": "One group cannot show whether the gain is robust across groups.",
        "group_sensitive": "The result depends on which groups count or how much they weigh.",
        "passed_screen": "Both comparisons pass the supplied metric checks.",
    }
    print(f"{report['verdict']}  {reasons[report['reason']]}")
    print(
        f"Complete {report['complete']}/{report['expected']} planned cases, "
        f"{report['observed']} observed, {report['groups']} groups"
    )
    for gap in report["issues"]:
        print(
            f"  {gap['problem']} {gap['variant']} in {gap['group']!r}, run {gap['run']!r}"
        )
    for arm, row in report.get("comparisons", {}).items():
        pct = row["gain_pct"]
        change = "" if pct is None else f" ({pct:+.2f}%)"
        print(
            f"Candidate vs {arm}  {row['candidate_mean']:.7g} vs {row['reference_mean']:.7g}"
            f"  gain {row['gain']:+.6g}{change}  wins {row['wins']}/{report['complete']}, ties {row['ties']}"
        )
        if row["weighting_flip"]:
            print(
                f"  Equal weight per group flips this comparison, gain {row['equal_group_gain']:+.6g}"
            )
        for flip in row["omission_flips"]:
            print(
                f"  Without {flip['group']!r} gain {flip['gain']:+.6g} across "
                f"{flip['remaining_pairs']} cases, comparison flips"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("csv", help="UTF-8 CSV or - for stdin")
    parser.add_argument("--direction", choices=("lower", "higher"), required=True)
    parser.add_argument(
        "--expected",
        type=int,
        required=True,
        help="planned number of (group, run) pairs",
    )
    parser.add_argument(
        "--min-gain",
        default="0",
        help="minimum improvement in metric units over each control",
    )
    parser.add_argument("--json", action="store_true", help="report details as JSON")
    args = parser.parse_args()
    try:
        minimum = number(args.min_gain)
        if minimum < 0 or args.expected < 1:
            raise ValueError("need --expected >= 1 and --min-gain >= 0")
        if args.csv == "-":
            runs = read_runs(sys.stdin)
        else:
            with Path(args.csv).open(encoding="utf-8-sig", newline="") as f:
                runs = read_runs(f)
        report = evaluate(runs, args.expected, args.direction, minimum)
    except (ValueError, OSError, csv.Error) as err:
        parser.error(str(err))
    if args.json:
        print(json.dumps(report, allow_nan=False))
    else:
        display(report)
    return EXIT[report["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
