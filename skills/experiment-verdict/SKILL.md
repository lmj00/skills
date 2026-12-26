---
name: experiment-verdict
description: Review repeated experiments or benchmark results, compare matched runs against the incumbent and a simple rule, and find which dataset or workload can reverse the decision. Use for adoption decisions, forward validation and performance claims.
---

# Would the improvement survive a simpler comparison?

Lead with **ADOPT**, **REJECT** or **DEFER** in the user's language. Give the decisive comparison and the smallest follow-up that could change the verdict. If the user is still designing an experiment, specify the decision rule before scoring. Start new runs only when requested.

## Establish what would change the decision

- Identify the proposed change, current baseline, primary metric, direction, minimum useful gain, required checks and planned cases. Keep the original criteria. Label any check added after seeing results as exploratory.
- Find the simplest credible alternative available at decision time. For a forecast try the last observed value, for an agent try a static lookup, for a service try the simplest implementation meeting the same correctness requirements. Verify it used the same inputs and evaluation window. Never invent a score or assume zero is a fair comparator.
- Match by dataset or workload **and** run ID under the same conditions. Keep repeated seeds from one dataset together. Check the planned IDs, duplicates, failures and missing cases before computing a mean. Do not silently keep only successful pairs.
- For forward validation, preserve the cutoff, untouched period, stopping rule and recorded criteria. Reusing the evaluation set for tuning makes the result exploratory.

## Check what drives the average

For each comparator report the mean paired gain in the metric's units, its range and candidate wins, ties and losses. Positive gain favors the candidate. Count the groups separately from the runs.

1. Does the candidate clear the agreed target against each required alternative?
2. Would giving each group equal weight change either comparison?
3. Remove each whole group in turn, including all its seeds. Name any group whose omission changes a comparison and quantify the remaining gain. Keep the group in the final result.

A missed mandatory check blocks adoption. If a required comparison is missing or the gain depends on a single group, explain what evidence would settle it. A sensitivity check alone cannot establish statistical significance. Distinguish an exploratory warning from a failure of the original decision rule.

## Optional offline check

Apply the same questions directly to pasted results. For one numeric metric with **two controls**, [verdict.py](scripts/verdict.py) implements the screening rule below. Run with Python 3.9+ from the skill directory or use absolute paths. No packages, model calls or network access are needed.

```sh
python3 scripts/verdict.py examples/forecast.csv --direction lower --expected 6
python3 scripts/verdict.py examples/latency.csv --direction lower --expected 3 --json
```

Use UTF-8 CSV or `-` for stdin. See the [forecast](examples/forecast.csv) and [latency](examples/latency.csv) inputs. Each planned case has three rows in any order.

| Column | Meaning |
| --- | --- |
| `group` | Dataset, period or workload to withhold as a unit |
| `run` | Matched seed, trial or case identifier within the group |
| `variant` | `baseline` for the incumbent, `candidate` for the change, `naive` for the simple alternative |
| `value` | One finite score in shared units. Leave blank or use `failed` on failure. |

Set `--expected` to the planned number of distinct `(group, run)` cases, before exclusions. It checks the count. Verify case identities against the plan separately. Set `--direction lower` for errors or latency, `higher` for scores. Optional `--min-gain` uses absolute metric units. A tie never passes, even at the default of zero. The percentage compares means and is omitted for a nonpositive reference or negative candidate mean.

| Exit | Meaning in order of evaluation |
| --- | --- |
| 2 | Invalid data or duplicate key. Resolve conflicting retries before scoring. |
| 3 | DEFER if coverage differs from the plan or any required score is missing or failed. |
| 1 | REJECT if the mean gain across matched cases misses the target against either control. |
| 3 | DEFER if only one group exists, equal group weights flip a comparison, or dropping a group flips one. |
| 0 | ADOPT for this metric under these checks. Verify all other requirements separately. |

Use `--json` for the per-control gain range, counts, group sensitivity and missing evidence. If the project uses another weighting scheme, only one control or a different adoption rule, evaluate that rule directly. Do not turn the script's diagnostic into a new release requirement.

## Leave a reproducible decision

Record the criteria identifier, code revision, input IDs, metric and units, run command, complete versus planned cases, failed checks and limitations. Group repeated rounds under one decision. Keep raw records and checkpoints in the project's private storage.
