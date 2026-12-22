"""Compare a heartbeat-only rule against the bundled CLI on synthetic observations."""

import json
import subprocess
import sys
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "skills/diagnose-stalled-tasks/scripts/diagnose.py"
)


def observations():
    for minute in range(0, 61, 5):
        for task in (
            "steady",
            "stuck",
            "restart",
            "missing",
            "long",
            "steps",
            "retry",
            "cycle",
        ):
            heartbeat = 0 if task == "restart" and minute < 55 else minute
            count = 50 + (minute // 5 if task == "steady" else int(minute == 60))
            if task == "missing" and 10 <= minute < 60:
                count = None
            item = dict(task=task, at=minute * 60, max_idle_s=2700, completed=count)
            if task == "restart" and minute == 55:
                item.update(state="restarting", until=56 * 60)
            if task == "steps":
                item["step"] = minute % 60
            if task in ("retry", "cycle") and minute >= 35:
                item["completed"] = 51
            if task in ("retry", "cycle") and 0 < minute <= 30:
                action = "test" if task == "retry" or minute % 10 else "plan"
                item.update(
                    attempt=minute // 5, action=action, input="v1", result="unchanged"
                )
            yield heartbeat * 60, item


def compare():
    heartbeat_events, lines, alerted = {}, [], set()
    for heartbeat, row in observations():
        events = heartbeat_events.setdefault(row["task"], [])
        stale = row["at"] - heartbeat > row["max_idle_s"]
        task = row["task"]
        if stale and task not in alerted:
            events.append([row["at"] // 60, "stale"])
            alerted.add(task)
        elif not stale and task in alerted:
            events.append([row["at"] // 60, "recovered"])
            alerted.remove(task)
        lines.append(json.dumps(row))
    result = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), "-", "--json"],
        input="\n".join(lines),
        check=True,
        text=True,
        capture_output=True,
    )
    return {
        row["task"]: {
            "heartbeat": heartbeat_events[row["task"]],
            "diagnosis": [[e["at"] // 60, e["event"]] for e in row["events"]],
        }
        for row in json.loads(result.stdout)
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
