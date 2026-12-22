---
name: experiment-verdict
description: Compare a candidate against a baseline across matched seeds or repeated runs. Use for forward validation or to document a reproducible decision to adopt, reject, or defer a change.
---

# Reach one decision across repeated experiments

Establish whether the user wants to design an experiment or assess existing results. Start long training jobs or additional runs only when requested.

## Before reviewing results

- State the decision the experiment could change in one sentence. Specify the baseline, candidate, single factor to vary, unit of evaluation, primary metric and preferred direction, acceptable regressions, sample requirements, and stopping rule.
- For forward validation, set a data cutoff and reserve a period that tuning will never use. Record the criteria in advance using the project's usual process and retain their identifier. Label criteria chosen after seeing the results as exploratory.
- Record the code revision, input identifiers or checksums, configuration, time range, and seeds. Use the project's existing artifact tracker and formats when available.

## Evaluate matched runs

Pair runs under identical conditions. Count comparable pairs, missing runs, failures, and duplicates first. Repeated runs of the same seed do not count as independent samples. If you exclude failures from performance metrics, report the failure rate and how the exclusion affects the comparison.

For example, with baseline seeds 1, 2, 3 and candidate seeds 2, 3, 4, only seeds 2 and 3 form pairs. Report the missing seed 1 and the extra seed 4. If the plan required three pairs, defer the decision.

Report the difference in the primary metric together with its variance or range. A failed mandatory check takes precedence over an improved average. If prior criteria or raw data are missing, separate what you measured from what you cannot conclude.

## Record the decision

```text
Question and verdict   Adopt, reject, or defer, with one sentence of evidence
Criteria and change    Location of the original criteria, matched conditions, differences
Reproduction           Working directory, command, input IDs, code revision
Results                Valid pairs / planned pairs, metric change, failures, exceptions
Limitations            Confounders, unverified cases, conditions for the next decision
```

Group rounds that address the same question under one decision. Include only the identifiers needed for reproduction in the shared summary. Keep ledgers, detailed logs, and checkpoints in their designated storage.
