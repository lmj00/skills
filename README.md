# Agent Skills

**English** · [Korean](README.ko.md)

A collection of [Agent Skills](https://agentskills.io/specification) for software development, team coordination, and research. Each skill can be installed on its own.

## Skills

| Skill | What it helps you do |
|---|---|
| [branch-overlap](skills/branch-overlap/SKILL.md) | See which side changed a shared file since your last review. [Example and checks](tests/branch-overlap/README.md) |
| [contract-sync](skills/contract-sync/SKILL.md) | Find mismatches between an API specification, the server, and its clients. |
| [dashboard-prototype](skills/dashboard-prototype/SKILL.md) | Prototype a dashboard that shows which tasks need a decision and which can resume on their own. |
| [diagnose-stalled-tasks](skills/diagnose-stalled-tasks/SKILL.md) | Check logs for stalled work, retry loops, and evidence of recovery. [See the comparison](tests/diagnose-stalled-tasks/README.md). |
| [experiment-verdict](skills/experiment-verdict/SKILL.md) | Check whether a benchmark gain survives a simple alternative and the removal of any one workload. [Two examples with CSV files](tests/experiment-verdict/README.md) |
| [session-coordinator](skills/session-coordinator/SKILL.md) | Divide work across people and agents and flag overlapping edits or competing resource requests. |
| [session-handoff](skills/session-handoff/SKILL.md) | Give the next session the current revision, unfinished changes, and the next check to run. |
| [shared-test-turn](skills/shared-test-turn/SKILL.md) | Take turns running local tests that share a database, port, or GPU. |
| [trace-decision-loss](skills/trace-decision-loss/SKILL.md) | Trace missing actions through source code and existing logs. Separate blocked decisions from missing evidence. [Raw log examples](tests/trace-decision-loss/README.md) |

## Choose how to use the skills

- **Plain chat** — Provide the relevant `SKILL.md` and redacted inputs. Try [comparing change lists](tests/branch-overlap/README.md). A chat without tools can only evaluate the data you provide.
- **Terminal or CI** — For skills with scripts, follow the instructions in the skill folder. The example below requires only Python 3.9+.
- **Agent Skills clients** — Install individual skills using the instructions below.

```sh
python3 skills/branch-overlap/scripts/overlap.py --input skills/branch-overlap/examples/after.json --previous skills/branch-overlap/examples/before.json
```

Run from the repository root. Both snapshots have three shared paths. Only one changed on the API side. Exit code `1` indicates current overlap.

```text
CHANGED 'contracts/export.json' by api
SAME 'docs/export.md'
SAME 'examples/users.csv'
```

## Install

From your project directory, use the [skills CLI](https://github.com/vercel-labs/skills) with Node.js to choose skills and target agents.

```sh
npx skills@1.12.2 add lmj00/skills
```

Append `--list` to preview the collection or `--skill <name>` to select a skill from the table. To install from a local copy, replace `lmj00/skills` with its path.

## Supported tools

For manual installation, copy the entire folder for each selected skill from [skills/](skills/) into the project's skill directory.

| Tool | Project directory |
|---|---|
| [Codex](https://learn.chatgpt.com/docs/build-skills), [Gemini CLI](https://geminicli.com/docs/cli/skills/), [GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/agent-skills) | `.agents/skills/` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/` |

Other Agent Skills clients may use different directories. Check each skill's instructions for optional scripts and runtime requirements.

## Contributing

Include a reproducible example, the expected result, and a test for changes to scripts. Use synthetic data and omit credentials, private paths, and raw logs.

```sh
python3 -B -m unittest discover -s tests -v
npx skills@1.12.2 add . --list
```

## License

[MIT License](LICENSE)
