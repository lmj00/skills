# Local reader

Run [trace.py](../scripts/trace.py) relative to the installed skill directory with Python 3.9+ and the standard library. Use absolute paths for project inputs. Choose the mapping from the producer code. The script reads only the named sources. It reports counts without IDs or payloads.

## One record per opportunity

Use ordered `--stage` arguments for the path you verified. Read multiple files as one cohort, or use `-` for stdin.

```sh
python3 -B scripts/trace.py examples/recommendations.json --id item_id \
  --stage eligible=policy.visible --stage shortlisted=rank:kept:dropped \
  --stage displayed=rendered --expected 10
```

- Each stage is `name=field`, or just `name` for a matching field. Choose at least two distinct lowercase names. Use dots for nested JSON fields. The default ID field is `id`.
- Boolean flags, 1/0 and pass/fail are recognized. For other labels use `name=field:pass_value:fail_value` with exact spelling. Other values require checking the schema. A missing field or null at the next stage is unresolved. Leave downstream fields absent or null after a stop. If a writer uses false as a default for skipped checks, verify that behavior and exclude those defaults in a local query.
- Read JSON objects, arrays, one object per line, or space-separated key=value fields with optional quoted values. Use `--records data.items` for a nested JSON array. For ambiguous inputs choose `--format json`, `jsonl` or `logfmt`. Use a local parser for free text.
- For one local SQLite table use `python3 -B scripts/trace.py app.db --table decisions --id request_id --stage eligible --stage sent`. This reads the entire table in read-only mode. For selected columns, joins or time filters use a scoped read-only query instead.

## Events spread across files

Use one upstream event to anchor each opportunity. Assign each later event to one stage. Supply both success and stop names. If the producer emits no negative signal for a stage, use a verified unused placeholder for that label and leave missing outcomes unknown.

```sh
python3 -B scripts/trace.py examples/agent.jsonl examples/executor.log \
  --id turn --event event --start requested \
  --stage available=available:disabled --stage selected=selected:skipped \
  --stage started=started:rejected --stage succeeded=done:failed \
  --expected 10 --json
```

The reader joins on the decision key across files regardless of arrival order. Check time order separately when it matters. Inspect unmatched event types for missing mappings. Repeated stages, missing starts and later outcomes after a stop or gap require reconciling the evidence. Use a unique attempt key for retries. Split very large inputs into cohorts with disjoint keys, keeping all events for each key together.

## Results and compatibility

Use `--expected N` only with an upstream count of distinct opportunities. Without it, missing coverage is unchecked. Exit 0 means observed decisions reconcile, even with zero completions. Exit 3 indicates unknown outcomes or missing rows. Exit 2 means invalid input. Use `--json` for machine-readable counts.

Existing normalized CSV still works without `--stage`. The first column is `id`, followed by distinct ordered stage names. Use `pass`, `fail`, `unknown` and `-` for unreached stages after a stop. See [the equivalent recommendation records](../examples/recommendations.csv).
