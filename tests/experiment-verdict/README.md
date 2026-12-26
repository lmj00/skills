# Six wins in six runs. Would you switch?

**English** · [한국어](README.ko.md) · [Skill](../../skills/experiment-verdict/SKILL.md) · [Tests](../test_experiment_verdict.py)

Run each example separately from the repository root with Python 3.9+. The data is synthetic. For chat without tools, supply the skill and either CSV with the direction and planned case count.

## A better forecast still loses to yesterday's observation

A team wants to replace its demand forecast. They measure mean absolute error in units across three regions and two seeds per region. The simple alternative predicts yesterday's demand. Both seeds use the same evaluation period in each region.

[Forecast CSV](../../skills/experiment-verdict/examples/forecast.csv)

```sh
python3 skills/experiment-verdict/scripts/verdict.py skills/experiment-verdict/examples/forecast.csv --direction lower --expected 6
```

| Method | Mean error | Candidate wins against this method |
| --- | ---: | ---: |
| Current model | 12.00 | 6/6 |
| Candidate | 9.00 | N/A |
| Yesterday's demand | 7.67 | 0/6 |

**REJECT (exit 1).** The candidate cuts error by 25% compared with the current model but has 17.39% more error than yesterday's demand. Before spending another training run, check where repeating yesterday's value fails.

## One endpoint accounts for the entire speedup

A service team compares three implementations on the same requests. The simple reference is a direct query. All three implementations must return equivalent results. The example assumes that functional check has passed.

[Latency CSV](../../skills/experiment-verdict/examples/latency.csv)

```sh
python3 skills/experiment-verdict/scripts/verdict.py skills/experiment-verdict/examples/latency.csv --direction lower --expected 3
```

| Endpoints | Current mean | Candidate mean | Candidate gain |
| --- | ---: | ---: | ---: |
| Search, export, list | 146.67 ms | 83.33 ms | +63.33 ms |
| Search and list only | 70.00 ms | 80.00 ms | -10.00 ms |

**DEFER (exit 3).** Removing the export workload reverses the apparent 43.18% speedup. Check the two slower endpoints and compare an export-only change. The example weights endpoints equally. A claim about production latency would need the actual request mix.

## Try your own data

Use one CSV per metric. Keep the original group and run IDs, including failed runs. Set the planned count from the experiment plan. Add `--min-gain 5` to require at least 5 metric units of improvement over each control, or `--json` to inspect which groups flip each comparison.

Exit 0 means the supplied metric passed these checks. Exit 2 means the input was invalid. Neither a win count nor a sensitivity check establishes statistical significance.
