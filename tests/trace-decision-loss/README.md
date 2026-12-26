# Same success count, different next check

**English** · [한국어](README.ko.md) · [Skill](../../skills/trace-decision-loss/SKILL.md) · [Tests](../test_trace_decision_loss.py)

## Try asking

> Notifications rarely arrive. Check the code and logs to find where most requests stop.

The agent locates the checks in code and links events for each request. Use existing files. If evidence is incomplete, the agent should explain which part is observable and what would resolve the gap.

Both synthetic examples have one confirmed success in ten decisions. To reproduce the counts, run from the repository root with Python 3.9+.

## Recommendations

```sh
python3 -B skills/trace-decision-loss/scripts/trace.py skills/trace-decision-loss/examples/recommendations.json \
  --id item_id --stage eligible=policy.visible --stage shortlisted=rank:kept:dropped \
  --stage displayed=rendered --expected 10
```

[Input](../../skills/trace-decision-loss/examples/recommendations.json) · Exit 0. All ten outcomes are accounted for.

| Stage | Reached | Passed | Blocked | Unknown |
|---|---:|---:|---:|---:|
| Eligible | 10 | 4 | 6 | 0 |
| Shortlisted | 4 | 2 | 2 | 0 |
| Displayed | 2 | 1 | 1 | 0 |

Six recommendations were excluded before ranking. Check the eligibility reasons against the product requirements. If all six exclusions were intended, the first place to investigate among eligible items is the shortlist.

## Tool calls

```sh
python3 -B skills/trace-decision-loss/scripts/trace.py \
  skills/trace-decision-loss/examples/agent.jsonl skills/trace-decision-loss/examples/executor.log \
  --id turn --event event --start requested --stage available=available:disabled \
  --stage selected=selected:skipped --stage started=started:rejected \
  --stage succeeded=done:failed --expected 10 --json
```

[Agent events](../../skills/trace-decision-loss/examples/agent.jsonl) + [Execution log](../../skills/trace-decision-loss/examples/executor.log) · Exit 3. Two results are unresolved.

| Stage | Reached | Passed | Blocked | Unknown |
|---|---:|---:|---:|---:|
| Available | 10 | 9 | 1 | 0 |
| Selected | 9 | 8 | 1 | 0 |
| Started | 8 | 7 | 1 | 0 |
| Succeeded | 7 | 1 | 4 | 2 |

The executor started seven calls. Among the five with known results, four failed. Reconcile the two unresolved calls with the executor log. With only the supplied data, between one and three calls could have succeeded.
