# Is the task making progress?

**English** · [Korean](README.ko.md) · [Skill](../../skills/diagnose-stalled-tasks/SKILL.md) · [Sample observations](../../skills/diagnose-stalled-tasks/examples/tasks.jsonl)

A job can refresh its status every five minutes and still make no progress. A healthy job can also take an hour to produce its first output. What evidence separates the two?

## Try it with your own records

Give the agent a small, redacted log excerpt or the location of a run summary it can read. A simple request works across clients.

> Use diagnose-stalled-tasks to tell me which jobs to inspect first. Separate retries from scheduled waits. Check whether the last restart produced a new result.

The skill accepts plain text. Without shell access or Python, the agent can compare the observations directly. For example, a CI job was failing, the worker reconnected, and there is still no artifact for that run. Report recovery as unconfirmed. A successful reconnect alone does not establish that the build succeeded.

## Reproduce the comparison

From the repository root, run the [replay](replay.py) and [regression tests](../test_diagnose_stalled_tasks.py) with Python 3.9 or later. The helper has no third-party dependencies. On Windows, use `py -3` or the installed Python command in place of `python3`.

```text
python3 -B tests/diagnose-stalled-tasks/replay.py
python3 -B -m unittest discover -s tests -p "test_diagnose_stalled_tasks.py" -v
```

The replay samples eight synthetic tasks every five minutes for an hour. The baseline checks whether the last heartbeat is more than 45 minutes old. The diagnostic checks whether verified work has advanced within that interval. It also compares the operation, input version, and outcome of distinct attempts.

| Scenario | Heartbeats only | Diagnosis |
|---|---|---|
| `steady` A new result every five minutes | No alert | No alert |
| `stuck` Only heartbeats until minute 60 | No alert | Alert at 50, recovered at 60 |
| `restart` Heartbeats resume at 55, new result at 60 | Alert at 50, recovered at 55 | Alert at 50, recovered at 60 |
| `missing` A previously saved result disappears at 10 | No alert | Alert at 10, recovered at 60 |
| `long` A healthy hour-long task has no intermediate evidence | No alert | **False alarm at 50**, recovered at 60 |
| `steps` The same task reports work completed along the way | No alert | No alert |
| `retry` Six identical attempts | No alert | Loop suspected at 15, recovered at 35 |
| `cycle` Test and replan alternate three times | No alert | Loop suspected at 30, recovered at 35 |

The evidence in `stuck` and `long` is identical. Use a defensible task-specific idle limit, record intermediate work, or report uncertainty. The 45-minute bound is a fixture setting. There is no built-in timeout.

This checks the rules on synthetic data. Real-world detection rates, model accuracy, and cost savings remain unmeasured.
