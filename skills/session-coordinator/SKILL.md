---
name: session-coordinator
description: Coordinate people and coding agents across sessions or repositories. Use to split work, onboard another contributor, reconcile a shared task board, or find overlapping edits and competing resource requests.
---

# Coordinate work across sessions

Start with **who can safely do what right now?** Compare the existing board with the actual changes in each workspace. If you lack permission or tools to launch sessions, prepare assignments that participants can copy and mark them as planned. Report a session as running only when you have verified it.

## Choose the scope

Reply in the user's language and perform only the requested actions. The workflow below works without a separate server or additional skills.

| Request | What to check |
|---|---|
| Split new work | State the goal and completion criteria in one line, then prepare a brief for each owner. For a small edit, first consider whether one person or session can handle it. |
| Add a contributor | Preserve existing ownership. Assign only unclaimed work or work whose owner agreed to hand it over. |
| Summarize progress | Lead with pending decisions, then flag overlapping edits and resource conflicts. List what can proceed independently. When revisiting an agreed decision, include its rationale and who would be affected. |
| Hand off or integrate | Check the base revision, local changes, verification evidence, and next action. Distinguish each contributor's results from the combined result. |

Use related skills for separate tasks only when already installed. Use `branch-overlap` for committed changes in the same repository, `session-handoff` for handoffs across tools, `shared-test-turn` for serializing tests on one machine, and `contract-sync` for API differences between providers and consumers. Install skills or invoke other agents only when requested.

## Define ownership

- Divide the user's goal into verifiable outcomes. A change in role names does not prevent two people from editing the same file.
- For each task, identify the repository, branch or workspace, writable paths, read-only paths, and evidence of completion. Two terminals in the same checkout share a workspace.
- Assign a single writer for overlapping files, migration numbers, generated code, and shared configuration. Schedule access to shared ports, databases, and GPUs even across different repositories.
- Check whether a dependency requires the **entire upstream task** to finish. If a sample response or agreed interface is enough, start independent work as soon as it is available.

Give each owner a single brief. Mark unresolved conditions as open.

```text
Goal / pass condition
Repository and base revision / workspace
Writable paths / read-only paths
Pending decisions and shared resources / work possible while waiting
Where to leave results / next owner and verification method
```

## Maintain the board

Read the [shared board guide](references/board.md) when several people share a board or the user asks for automated checks. If per-task JSON cards already exist, inspect them with [board.py](scripts/board.py). Keep examples separate from real work. For a short summary without cards, use the existing format or the table below.

The coordinator maintains the summary. Each session updates evidence only for its own task. Record the base revision because copies of the same file on separate branches do not sync automatically.

| Task | Owner and write scope | State | Next action or resume condition | Evidence |
|---|---|---|---|---|
| Export API | API · `server/export` | Needs a decision | User selects the file format | Open question in the issue |
| Download button | Web · `web/members` | Working | Test an empty list with a mock response | Component test |
| Integration check | QA · read-only | Waiting for a resource | Check availability after the test database is released | Active test run ID |

For each waiting task, say **who needs to change what**. If updates stop, mark the status as unknown and include the last observation time and how to check again. Group pending decisions into a single request that lists each option's impact and the tasks it blocks.

## Before integration

Compare each contribution with its base revision. Report individual checks separately from integration checks and run the required combined checks. Return failures to the responsible owner with the conditions and reproduction steps. If the same failure recurs under identical conditions, stop rerunning it until new evidence appears. Leave merges or deployments outside the authorized scope for a separate task.
