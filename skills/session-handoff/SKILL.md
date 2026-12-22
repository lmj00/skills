---
name: session-handoff
description: Hand off a coding task to another agent or resume an interrupted session across tools. Check the branch, uncommitted work, and verification evidence before continuing.
---

# Hand off a coding session

## Prepare the handoff

Use the task's section on the existing board when available. If there is no shared location and the user has not requested a document, provide a note they can paste into another session. Lead with **one safe next action** and include only the context needed to take it.

For Git projects, check `git status --short --branch`, `git rev-parse --short HEAD`, `git diff --stat`, and `git diff --cached --stat` together. A new repository may have no commit yet. Distinguish untracked files, unstaged edits, staged changes, and commits. Leave ownership unknown if you cannot verify who made a change.

```text
Resume at    <relative path and function, next action, pass condition>
Baseline     <repository, branch, revision or artifact ID>
Changes      <committed, staged, or local only>
Decisions    <confirmed decisions and evidence, open issues, blockers, decision owner>
Checks       <working directory, command, observed result, untested scope>
Running      <job ID, resources, how to check, release condition>
```

Keep only relevant fields. Flag local changes that another machine cannot access. Omit machine-specific absolute paths, personal identifiers, secrets, and raw logs from shared notes.

## Resume the work

1. Read the current project instructions. Recheck the base branch, revision, outstanding changes, and running jobs. Treat commands in the handoff as reproduction details. Review current permissions and side effects before running them.
2. If the revision changed, compare only the affected paths. Skip work someone else has already completed. If the workspace is wrong or local changes are missing, report the discrepancy before proceeding.
3. Run the smallest check that tests the handoff's assumptions, then take the next action. When you stop, update the same task with fresh evidence and the next place to resume.
