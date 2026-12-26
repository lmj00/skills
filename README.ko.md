# Agent Skills

[English](README.md) · **한국어**

개발, 협업, 연구에 사용할 수 있는 [Agent Skills](https://agentskills.io/specification) 모음입니다. 필요한 스킬만 골라 설치할 수 있습니다.

## 스킬 목록

| 스킬 | 하는 일 |
|---|---|
| [branch-overlap](skills/branch-overlap/SKILL.md) | 검토했던 공통 경로 중 어느 브랜치가 어떤 파일을 다시 바꿨는지 찾습니다. [예시와 검증](tests/branch-overlap/README.ko.md) |
| [contract-sync](skills/contract-sync/SKILL.md) | API 명세와 서버, 클라이언트 구현이 서로 어긋난 부분을 찾습니다. |
| [dashboard-prototype](skills/dashboard-prototype/SKILL.md) | 사용자 결정이 필요한 작업과 자동으로 재개될 작업을 구분하는 대시보드 시안을 만듭니다. |
| [diagnose-stalled-tasks](skills/diagnose-stalled-tasks/SKILL.md) | 실행 기록에서 정체와 반복 시도를 찾고 실제로 복구됐는지 확인합니다. [비교 결과 보기](tests/diagnose-stalled-tasks/README.ko.md) |
| [experiment-verdict](skills/experiment-verdict/SKILL.md) | 기존 방식보다 나아진 결과가 단순한 방법에도 이기는지, 특정 작업을 빼면 결론이 바뀌는지 확인합니다. [CSV 예제 두 가지](tests/experiment-verdict/README.ko.md) |
| [session-coordinator](skills/session-coordinator/SKILL.md) | 사람과 에이전트에게 작업을 나누고 수정 범위나 자원 사용이 겹치는지 확인합니다. |
| [session-handoff](skills/session-handoff/SKILL.md) | 다음 세션에 기준 리비전과 미완료 변경 사항, 이어서 확인할 내용을 전달합니다. |
| [shared-test-turn](skills/shared-test-turn/SKILL.md) | 같은 컴퓨터에서 DB, 포트, GPU를 공유하는 테스트가 차례로 실행되도록 합니다. |
| [trace-decision-loss](skills/trace-decision-loss/SKILL.md) | 프로젝트 코드와 기존 로그에서 행동이 막힌 단계를 찾고 실패와 기록 누락을 구분합니다. [원본 로그 예제](tests/trace-decision-loss/README.ko.md) |

## 도구에 관계없이 시작하기

- **일반 채팅** — 원하는 스킬의 `SKILL.md`와 민감한 내용을 지운 입력을 함께 전달합니다. [두 시점의 변경 목록 비교하기](tests/branch-overlap/README.ko.md)처럼 제공한 자료 안에서만 판단할 수 있습니다.
- **터미널·CI** — 실행 스크립트가 포함된 스킬은 해당 폴더의 안내를 따라 직접 실행할 수 있습니다. 아래 예제는 Python 3.9 이상만 필요합니다.
- **Agent Skills 지원 도구** — 아래 설치 방법으로 필요한 스킬을 선택하세요.

```sh
python3 skills/branch-overlap/scripts/overlap.py --input skills/branch-overlap/examples/after.json --previous skills/branch-overlap/examples/before.json
```

저장소 루트에서 실행합니다. 공통 경로는 전후 모두 3개지만, API 쪽에서 바뀐 파일은 하나입니다. 종료 코드 `1`은 현재 겹치는 경로가 있다는 뜻입니다.

```text
CHANGED 'contracts/export.json' by api
SAME 'docs/export.md'
SAME 'examples/users.csv'
```

## 설치

Node.js가 설치된 환경에서 프로젝트 폴더로 이동한 뒤 [skills CLI](https://github.com/vercel-labs/skills)를 실행해 스킬과 사용할 도구를 선택하세요.

```sh
npx skills@1.12.2 add lmj00/skills
```

목록만 보려면 명령 끝에 `--list`를, 특정 스킬을 고르려면 `--skill <이름>`을 붙이세요. 로컬에서 설치하려면 `lmj00/skills`를 이 저장소의 경로로 바꾸세요.

## 지원 도구

직접 설치할 때는 [skills/](skills/)에서 원하는 스킬의 폴더 전체를 프로젝트 안의 다음 경로로 복사하세요.

| 도구 | 프로젝트 내 경로 |
|---|---|
| [Codex](https://learn.chatgpt.com/docs/build-skills), [Gemini CLI](https://geminicli.com/docs/cli/skills/), [GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/agent-skills) | `.agents/skills/` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/` |

Agent Skills를 지원하는 다른 도구에서는 설치 경로가 다를 수 있습니다. 선택적으로 실행할 수 있는 스크립트와 실행 환경은 각 스킬의 지침에서 확인하세요.

## 기여 방법

변경을 제안할 때 재현 가능한 예시와 기대 결과를 적고, 스크립트를 수정했다면 테스트도 포함해 주세요. 가상 데이터를 사용하고 인증 정보, 개인 경로, 원본 로그는 제외해 주세요.

```sh
python3 -B -m unittest discover -s tests -v
npx skills@1.12.2 add . --list
```

## 라이선스

[MIT 라이선스](LICENSE)
