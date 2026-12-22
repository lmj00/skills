"""Read-only replay of normalized job observations. Python 3.9+, standard library."""

import argparse
import json
import re
import sys
from collections import deque
from contextlib import nullcontext
from pathlib import Path

ATTEMPT = {"attempt", "action", "input", "result"}
FIELDS = ATTEMPT | {"task", "at", "completed", "step", "state", "until", "max_idle_s"}
STATES = ("running", "waiting", "restarting", "failed", "done")
PROBLEMS = {
    "loop": "possible retry loop",
    "stalled": "idle limit exceeded",
    "missing": "expected result unavailable",
    "rollback": "completion counter decreased",
    "failed": "failure recorded",
    "overdue": "wait deadline passed",
}
LABELS = {
    "progress": "progress confirmed",
    "observing": "observing",
    "waiting": "waiting",
    "restarting": "restarting",
    "done": "completion confirmed",
    "unknown": "insufficient evidence",
    "unconfirmed": "recovery unconfirmed",
    "attention": "needs attention",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "duplicate key")
    return data


def parse(line):
    row = json.loads(line, object_pairs_hook=unique)
    require(isinstance(row, dict) and not row.keys() - FIELDS, "unsupported field")
    require({"task", "at"} <= row.keys(), "task and at required")
    require(
        isinstance(row["task"], str)
        and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}", row["task"]),
        "invalid task alias",
    )
    state = row.setdefault("state", "running")
    require(state in STATES, "invalid state")
    require(
        "until" not in row or state in ("waiting", "restarting"),
        "until requires waiting or restarting",
    )
    for key in ("at", "completed", "step", "attempt", "until", "max_idle_s"):
        if key not in row or (key == "completed" and row[key] is None):
            continue
        require(
            type(row[key]) is int and row[key] >= 0,
            f"{key} must be a nonnegative integer",
        )
    require(row.get("max_idle_s", 1) > 0, "max_idle_s must be positive")
    if ATTEMPT.intersection(row):
        require(
            ATTEMPT <= row.keys(), "supply attempt, action, input and result together"
        )
        for key in ("action", "input", "result"):
            require(
                isinstance(row[key], str)
                and 0 < len(row[key]) <= 128
                and row[key].strip(),
                f"invalid {key} identifier",
            )
    return row


class Job:
    def __init__(self, repeats):
        self.now = -1
        self.high = self.step = self.limit = None
        self.idle = 0
        self.pause = self.deadline = None
        self.last_attempt = self.signature = None
        self.window = deque(maxlen=2 * repeats)
        self.repeats = repeats
        self.incident = set()
        self.events = []

    def record_attempt(self, row, advanced):
        if advanced:
            self.window.clear()
        if "attempt" not in row:
            return False
        n = row["attempt"]
        signature = (row["action"], row["input"], row["result"])
        if self.last_attempt is not None:
            require(n >= self.last_attempt, "out-of-order attempt")
            if n == self.last_attempt:
                require(
                    signature == self.signature,
                    "conflicting content for the same attempt",
                )
                return False
            if n != self.last_attempt + 1:
                self.window.clear()
        self.last_attempt, self.signature = n, signature
        if not advanced:
            self.window.append(signature)
        return True

    def period(self):
        history = list(self.window)
        for width in (1, 2):
            n = width * self.repeats
            if len(history) >= n and history[-n:] == history[-width:] * self.repeats:
                return width
        return None

    def advance_clock(self, at):
        require(at >= self.now, "out-of-order observation")
        if self.now >= 0:
            # Exclude only the documented portion of a scheduled wait.
            resume = max(self.now, self.deadline or 0)
            self.idle += max(0, at - resume)
        self.now = at

    def measure(self, row, issues):
        """Return whether the current result and any measurable work advanced."""
        count = row.get("completed")
        if "completed" in row:
            if count is None:
                issues.append("missing")
                return False, False
            if self.high is not None and count < self.high:
                issues.append("rollback")
                return False, False
            if self.high is None or count > self.high:
                improved = self.high is not None
                self.high, self.step = count, row.get("step")
                self.idle = 0
                return improved, improved

        if "step" in row:
            value = row["step"]
            if self.step is None:
                self.step = value
                if self.high is None:
                    self.idle = 0
            elif value > self.step:
                self.step = value
                self.idle = 0
                return False, True
        return False, False

    def observe(self, row):
        at, count, state = row["at"], row.get("completed"), row["state"]
        self.advance_clock(at)
        if "max_idle_s" in row:
            require(
                self.limit in (None, row["max_idle_s"]),
                "inconsistent max_idle_s within task",
            )
            self.limit = row["max_idle_s"]
        issues = []
        completed, advanced = self.measure(row, issues)
        # Only use "done" for a validated one-off artifact in an unnumbered task.
        one_off_done = (
            state == "done"
            and self.high is None
            and "completed" not in row
            and "missing" not in self.incident
        )
        measurable = count is not None or "step" in row
        if one_off_done:
            self.idle = 0
        attempted = self.record_attempt(row, advanced or one_off_done)
        if state in ("waiting", "restarting"):
            # A repeated status update cannot extend its own deadline.
            if self.pause != state or self.deadline is None or advanced or attempted:
                self.deadline = row.get("until")
            self.pause = state
            if self.deadline is not None and at > self.deadline:
                issues.append("overdue")
        else:
            self.pause = self.deadline = None
        if state == "failed":
            issues.append("failed")
        if (
            state == "running"
            and measurable
            and not issues
            and self.limit
            and self.idle > self.limit
        ):
            issues.append("stalled")
        width = self.period()
        if width and state != "done":
            issues.append("loop")

        if self.incident and (completed or one_off_done) and not issues:
            self.events.append(dict(at=at, event="recovered", completed=count))
            self.incident.clear()
        for issue in issues:
            if issue not in self.incident:
                self.events.append(dict(at=at, event=issue, completed=count))
                self.incident.add(issue)

        if issues:
            status = "attention"
        elif self.incident:
            status = "unconfirmed"
        elif state == "done":
            status = "done" if count is not None or one_off_done else "unknown"
        elif self.pause:
            status = state if self.deadline is not None else "unknown"
        elif advanced:
            status = "progress"
        else:
            status = "observing" if self.limit and measurable else "unknown"
        self.summary = dict(
            task=row["task"],
            at=at,
            status=status,
            completed=count,
            step=row.get("step"),
            high_water=self.high,
            idle_s=self.idle,
            max_idle_s=self.limit,
            until=self.deadline,
            issues=issues,
            events=self.events,
        )
        if "loop" in issues:
            self.summary["loop"] = dict(
                period=width,
                repeats=self.repeats,
                first_attempt=self.last_attempt - width * self.repeats + 1,
                last_attempt=self.last_attempt,
            )


def replay(lines, repeats=3):
    require(2 <= repeats <= 100, "repeats must be between 2 and 100")
    jobs = {}
    for i, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = parse(line)
            key = row["task"]
            if key not in jobs:
                jobs[key] = Job(repeats)
            jobs[key].observe(row)
        except (json.JSONDecodeError, RecursionError):
            raise ValueError(f"line {i} - invalid JSON") from None
        except ValueError as exc:
            raise ValueError(f"line {i} - {exc}") from None
    require(jobs, "no observations")
    return [job.summary for job in jobs.values()]


def display(row):
    parts = [row["task"], LABELS[row["status"]], f"at {row['at']}"]
    if row["high_water"] is not None:
        parts.append(f"highest completion {row['high_water']}")
    if row["step"] is not None:
        parts.append(f"step {row['step']}")
    if row["until"] is not None:
        parts.append(f"until {row['until']}")
    parts.extend(PROBLEMS[issue] for issue in row["issues"])
    if "loop" in row:
        loop = row["loop"]
        parts.append(
            f"attempts {loop['first_attempt']}-{loop['last_attempt']}, period {loop['period']}"
        )
    if "stalled" in row["issues"]:
        parts.append(f"idle {row['idle_s']}s, limit {row['max_idle_s']}s")
    print(" | ".join(parts))
    for event in row["events"]:
        label = PROBLEMS.get(event["event"], "new result confirmed")
        print(f"  {event['at']} | {label}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="UTF-8 JSONL file or - for standard input")
    parser.add_argument(
        "--repeats", type=int, default=3, help="number of cycles to flag (default 3)"
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if args.file == "-" and hasattr(sys.stdin, "reconfigure"):
            sys.stdin.reconfigure(encoding="utf-8-sig", errors="strict")
        source = (
            nullcontext(sys.stdin)
            if args.file == "-"
            else Path(args.file).open(encoding="utf-8-sig")
        )
        with source as stream:
            rows = replay(stream, args.repeats)
    except (OSError, UnicodeError):
        parser.error("cannot read input. Check the path and UTF-8 encoding.")
    except ValueError as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(rows, ensure_ascii=False))
    else:
        for row in rows:
            display(row)
    if any(r["status"] in ("attention", "unconfirmed") for r in rows):
        return 1
    return 3 if any(r["status"] == "unknown" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
