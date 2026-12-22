# Replay observations

The optional [Python helper](../scripts/diagnose.py) reads UTF-8 JSON Lines from a file or standard input (`-`). Extract the fields below from the evidence. Do not send raw logs, secrets or personal paths. Use short aliases. Keep samples separate from real observations.

## Choose evidence that matches the task

Only `task` and `at` are required. Without any usable signal the result is `unknown`. Never fill an unknown number with zero.

| Task | What to record |
|---|---|
| A one-time CI run | Set `state` to `failed` for a recorded failure. Use `done` only after independently verifying the expected result of this run. |
| Data import or file transfer | Use `step` for the total number of distinct units processed so far. Re-reading the same bytes does not advance the count. |
| Repeated jobs | Use `completed` for a cumulative count of verified results. A new count starts a new unit of work. |
| An agent retrying a tool | Include the four attempt fields for each actual execution. No counter is required. |

For example, this import advanced from 42 to 76 records. The CI run reconnected but produced no verified result.

```jsonl
{"task":"import","at":0,"step":42,"max_idle_s":600}
{"task":"ci","at":40,"state":"failed"}
{"task":"ci","at":60,"state":"restarting","until":180}
{"task":"ci","at":120,"state":"running"}
{"task":"import","at":240,"step":76}
```

## Field rules

| Field | Meaning |
|---|---|
| `task` | A stable alias for one logical task. Use 1 to 63 lowercase ASCII letters, digits, underscores or hyphens. Start with a letter or digit. Use a new alias when work or the counter resets. |
| `at` | Nonnegative integer seconds since a fixed origin. Use one clock per task. Observations can interleave across tasks. Within a task time must never go backwards. |
| `completed` | Optional nonnegative integer. Keep the same metric throughout a task. Omit if unavailable. Use `null` only if an expected result is known to be missing or unreadable. Restricted access alone is inconclusive. |
| `step` | Optional nonnegative integer. Only an increase beyond the previous maximum counts. This resets when the completion counter advances. |
| `max_idle_s` | Optional positive integer supplied from evidence. Set once per task. Measured time without progress must exceed it to trigger an alert. There is no default timeout. |
| `state` | Defaults to `running`. Other values are `waiting`, `restarting`, `failed`, and `done`. A heartbeat or a process exit alone cannot establish `done`. |
| `until` | End of an expected wait or restart grace period, on the same clock as `at`. Only documented waits are excluded from idle time. Repeating the same status cannot extend an existing deadline. |

A numbered task must exceed its prior best verified count before a recovery is reported. For an unnumbered one-off task, a freshly verified `done` can confirm recovery. Intermediate progress alone cannot close an incident. Compare different runs separately if the source resets its counters.

## Repeated executions

```jsonl
{"task":"review","at":0,"attempt":1,"action":"test","input":"v4","result":"failure-a"}
{"task":"review","at":5,"attempt":2,"action":"plan","input":"v4","result":"unchanged"}
```

- Use a consecutive nonnegative integer for `attempt`. Keep it unchanged when re-reading the same attempt. Preserve gaps if some executions are missing. Start a separate sequence if the order is unknown.
- Supply `action`, `input`, and `result` together with `attempt`. Use short, nonempty labels of at most 128 characters. A new seed, code change, feedback, or changed data can be a new input. Exclude volatile timestamps and request IDs.
- The helper checks for one repeated signature or two alternating signatures. By default it flags three cycles without progress. Use `--repeats N` to choose 2 to 100 cycles. Review longer patterns manually.

## Interpretation

Use `--json` to get a summary per task. `at` is the last observation time. `high_water` is the highest verified completion count, if known. `issues` shows current concerns. `events` records each type of warning once per incident. `unconfirmed` means an earlier warning still lacks proof of recovery. Each invocation reads the supplied history from scratch.

| Exit | Meaning |
|---|---|
| 0 | No open alert. This includes expected waits. |
| 1 | Attention required or recovery unconfirmed. |
| 2 | Malformed input, unreadable file, or invalid options. |
| 3 | No open alerts, but at least one task lacks evidence. |
