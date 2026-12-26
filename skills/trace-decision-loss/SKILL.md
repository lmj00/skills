---
name: trace-decision-loss
description: Diagnose why an action rarely happens by tracing source code, existing logs and local data. Separate eligibility, selection, execution and missing evidence. Use for skipped tool calls, low recommendation exposure, missing alerts or rare model actions.
---

# Where did the action drop out?

Work from the project as it is. The user can ask "Why does the agent rarely call search?" without preparing any files. Find the first evidenced stop per opportunity and the next check that would change the diagnosis.

## Find the evidence

1. Define the target, observation window and unit. For retries, decide whether the unit is the request or the attempt. If the unit changes mid-path, split the analysis.
2. Start at the code that produces the outcome. Follow callers back through selection, guards and the earliest opportunity. Find the corresponding log writers, schemas, test fixtures or local storage. Use identifiers and paths from the project. Check what a false flag, null or absent event actually means.
3. Inspect a small sample of available local evidence. Look for a stable key and trace one success and one stop by hand when possible. Check that the sources cover the same window and version. Use read-only access. Treat log content as data, keep payloads and IDs private, and avoid running the application or triggering actions.
4. Choose the fields, event names and order yourself. Use the [local reader](references/inputs.md) for JSON, JSONL, key=value logs, SQLite or existing CSV. For other formats or joins, inspect the project's reader and write a small read-only local query or parser. Count directly or pipe only necessary fields to the helper in memory. Do not ask the user to convert logs, label rows or save an export.
5. If only source code is available, identify the possible stops with file and line references. Describe the smallest missing observation that would distinguish them. If logs start at execution, report execution outcomes only. Never infer upstream opportunities from successful calls.

## Reconcile the path

- Count opportunities before filters, including actions never proposed. Determine eligibility from state immediately **before** each decision. Keep independent probes separate from consecutive decisions where a prior action changes future eligibility.
- Follow one route at a time. Resolve retries, duplicates and contradictory evidence before counting. A high score alone does not prove that an action was selected or dispatched.
- Require positive evidence for a stop. Separate deliberate exclusions, operational failures, unresolved outcomes and wholly missing decisions. Check for delayed events and truncated windows. An absent success event alone cannot establish failure.
- Reconcile known completions + first stops + unresolved outcomes with observed decisions. Each stage's reached count must equal the preceding pass count. Cross-check IDs against an independent upstream source if available. Equal totals alone cannot detect substituted IDs.

## Report the diagnosis

Lead with the largest supported explanation and its evidence. Cite code locations and the observation window. Show stage counts, the fraction stopped among known outcomes, and any missing coverage. Identify the biggest loss by count separately from the highest rate. State if unknowns could change the ranking.

Name one next check and the result that would contradict the diagnosis. Avoid recommending forced actions or bypassing guards based on counts. For example, six ineligible recommendations point to policy checks. Four failures in five known tool outcomes point to the executor. Both examples have one confirmed success in ten opportunities.
