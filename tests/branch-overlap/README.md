# Three paths still overlap. Which one changed since review?

[English](README.md) · [Korean](README.ko.md) · [Skill](../../skills/branch-overlap/SKILL.md) · [Regression tests](../test_branch_overlap.py)

Two branches touched a contract, a sample, and a guide. After the first review, the API owner revised only the contract. The list of three paths has not changed. Comparing each branch's file versions across time identifies the edit to inspect first.

## Compare two snapshots

From the repository root, compare the synthetic [earlier](../../skills/branch-overlap/examples/before.json) and [later](../../skills/branch-overlap/examples/after.json) inputs. For chat without tools, supply both inputs with the skill instructions.

```sh
python3 skills/branch-overlap/scripts/overlap.py --input skills/branch-overlap/examples/after.json --previous skills/branch-overlap/examples/before.json
```

```text
api (3) / web (3) | base release-17 | shared 3
  CHANGED 'contracts/export.json' by api
  SAME 'docs/export.md'
  SAME 'examples/users.csv'
```

The UI owner can inspect the changed response fields first. Path lists identify three shared files. File versions identify one changed side on one path. This example does not measure review time or establish approval.

For real Git work, save the first reviewed `--json` output yourself outside the worktree. Later use the same branch labels with `--previous prior.json`. The script writes no snapshots. Git versions combine file mode and object ID. For list inputs, use stable per-file identifiers that change whenever the file changes.

- Continuing overlap with missing versions or a changed base is `RECHECK`. Path names alone cannot establish unchanged content.
- `NEW` and `DROPPED` describe membership in the intersection. `SAME` describes endpoint versions. These labels establish neither intervening history nor reviewer approval.
- Compare snapshots from the same repository and input mode. Review paths and identifiers before sharing output.

## Why not just compare the tips?

Two contributors independently make the same fix. Comparing the tips shows no difference, even though both changed the same path. Conversely, two unrelated edits can produce two differences with no shared path.

For each pair, compare each tip to its merge base separately, then intersect the two sets of paths. Use the result to decide **what to review together**. Identical edits may merge cleanly, and edits to different files can still break a contract.

## Try it in plain chat

Paste this exercise into any chat without repository access.

```text
These are net changes in one repository since release-17.
For each pair, find exact paths changed on both sides and suggest a next check.
Keep paths in different directories distinct.
export-api     api/export.py, contracts/export.json
download-ui    ui/download.ts, contracts/export.json
docs           docs/export.md
```

Expect just `contracts/export.json` for `export-api` and `download-ui`. Have the owners compare their changes to the response fields. Both pairs involving `docs` have empty intersections.

## Reproduce locally

From this repository root, use Python 3.9+ (or `py -3` on Windows). The first command reads [synthetic changes](../../skills/branch-overlap/examples/changes.json). It needs no Git, API key or model.

```sh
python3 skills/branch-overlap/scripts/overlap.py --input skills/branch-overlap/examples/changes.json --json
```

The example intentionally exits 1 for overlap. Exit 0 means no common paths. Exit 2 means invalid input or unavailable history.

For real commits, run the script from the repository you want to inspect. Replace the example script path and refs with local ones.

```sh
python3 /path/to/branch-overlap/scripts/overlap.py HEAD feature-a feature-b --json
```

Three refs produce three comparisons, each with its own merge base. The command does not fetch or switch branches. It excludes uncommitted changes and edits reverted before a tip. Paths are case-sensitive UTF-8. A rename counts as removing the old path and adding the new path. Include both in supplied lists.

## What the tests cover

| Synthetic history | Expected result |
|---|---|
| Identical edits on two branches | One shared path despite identical tips |
| Different files changed | No common path |
| Rename on one side, delete and recreate under the new name on the other | Both old and new paths |
| Change reverted to the common base on one side | No overlap for that path |
| No common base or multiple best bases | No verdict, exit 2 |

```sh
python3 -B -m unittest discover -s tests -p "test_branch_overlap.py" -v
```

The tests build temporary Git histories and check that the worktree and index stay intact. History tests skip when Git is unavailable. These checks exercise the path comparison logic. They do not measure model accuracy or time saved by a team.
