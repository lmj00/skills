---
name: shared-test-turn
description: Coordinate local test runs that need exclusive access to the same database, fixed port, or GPU across terminals or worktrees. Use to prevent overlapping runs and track when the resource becomes available.
---

# Take turns using a shared test resource

1. Identify the actual shared resource. Two servers on different ports can still reset the same test database. Isolate resources when possible.
2. Prefer the project's existing reservation system or CI lock. Verify which job holds the resource and who owns it. Quiet output alone is no reason to kill a process or reset a database.
3. Serialize only the steps that need exclusive access. Run independent checks while waiting.

## Optional local lock

With Python 3.9 or later, use [scripts/turn.py](scripts/turn.py) to wrap an authorized foreground command. Replace `<skill-dir>` with the directory containing this SKILL.md. Run the command from the project under test.

```sh
python3 "<skill-dir>/scripts/turn.py" integration-db -- python3 -m unittest discover
python3 "<skill-dir>/scripts/turn.py" integration-db --wait 60 -- python3 -m unittest discover
```

- All sessions must use **the same OS account, resource name, and wrapper**. Name the resource independently of the branch. If a database and port always go together, use one name for the pair.
- By default the wrapper checks immediately. If the resource is busy, it prints `BUSY` and skips the command. `--wait` sets the maximum number of seconds to wait. The lock does not guarantee first-come, first-served access.
- The wrapper prints `ACQUIRED` when it gets the lock and returns the command's exit code. `RELEASED` confirms only that the lock was released. Check the command result to determine whether the tests passed.
- Leave the lock file in place. Deleting it can allow overlapping runs. The wrapper does not interpret shell operators, so use an existing test script for compound commands.
- Use the wrapper only for synchronous commands. Its lock does not cover other machines, separate containers, unwrapped jobs, or background services. If the wrapper was forcibly stopped, check whether its child process is still running before reusing the resource.

If Python or execution permission is unavailable, record the current holder, next task, and evidence of release on the board. Label this as a manual reservation. It provides no enforced lock.
