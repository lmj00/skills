# 상태는 정상인데 작업이 멈췄다면?

[English](README.md) · **한국어** · [스킬 지침](../../skills/diagnose-stalled-tasks/SKILL.md) · [예시 기록](../../skills/diagnose-stalled-tasks/examples/tasks.jsonl)

작업이 5분마다 상태를 갱신해도 매번 같은 결과만 기록할 수 있다. 반대로 한 회차가 60분 걸리는 정상 작업도 한동안 완료 번호가 그대로다. 둘을 구별하려면 무엇을 더 봐야 할까?

## 내 프로젝트에서 물어보기

[Agent Skills](https://agentskills.io/specification)를 지원하는 도구에서는 `skills/diagnose-stalled-tasks` 폴더를 통째로 해당 도구의 스킬 경로에 넣는다. 새 세션에서 로그 위치와 결과가 저장되는 곳을 함께 알려준다.

| 도구 | 프로젝트에서 사용할 수 있는 경로 |
|---|---|
| [Codex](https://learn.chatgpt.com/docs/build-skills) · [Gemini CLI](https://geminicli.com/docs/cli/skills/) · [GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/agent-skills) | `.agents/skills/diagnose-stalled-tasks/SKILL.md` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/diagnose-stalled-tasks/SKILL.md` |

`agents/openai.yaml`은 OpenAI 도구의 표시 설정이다. 다른 도구에서도 핵심 지침은 `SKILL.md`에서 읽을 수 있다.

**일반 대화형 AI에서도 쓸 수 있는 예시**

스킬을 불러오는 기능이 없으면 `SKILL.md` 내용과 민감한 값을 제거한 관측 기록을 함께 전달한다. 파일 접근이나 Python 실행 없이도 아래 기록에서 확인되는 범위까지 비교할 수 있다.

```text
첨부한 Diagnose Stalled Tasks 지침에 따라 실제 복구가 확인됐는지 판단해 줘.
작업 A의 정상 진척 기준은 20분이야.
12시 00분 완료 번호 42
12시 35분 완료 번호 42, 중간 진척 없음
12시 40분 재시작, 상태 갱신 성공, 완료 번호 42
```

이 경우 재시작은 확인됐지만 완료 번호가 42에 머물러 있어 복구 판정은 보류한다.

**완료 번호가 없는 경우**

- 파일 처리량이 38건에서 87건으로 늘었다면 중간 진척이 있다. 같은 파일을 다시 읽은 횟수는 제외한다.
- CI 작업이 재접속했다면 해당 실행에서 생성된 결과물을 확인한다. 성공을 검증한 뒤에만 `done`을 기록한다.
- 도구 호출은 실제로 끝난 시도마다 한 번씩 센다. 같은 로그를 여러 번 조회해도 시도 횟수는 늘지 않는다.

예를 들어 테스트와 재계획이 반복됐다면 다음처럼 보고한다.

> **13시 기준으로 빌드 작업을 점검하세요.** 12시 10분부터 6번 실행했지만 완료 번호는 42입니다. 같은 코드로 테스트 실패와 재계획을 세 차례 반복했습니다. 다음 재시도 전에 첫 실패의 원인이 바뀌었는지 확인하세요.

## 같은 시간표로 두 방식 비교하기

[재현 코드](replay.py)는 0분부터 60분까지 5분 간격으로 가상 작업 8개를 관측한다. 기준선은 상태 갱신이 45분 넘게 끊기면 경고하고 다음 갱신 때 복구로 처리한다. [Diagnose Stalled Tasks](../../skills/diagnose-stalled-tasks/SKILL.md)은 완료 번호와 중간 진척에 같은 45분 기준을 적용한다. 실행을 반복한 경우에는 시도별 행동, 입력 버전, 결과를 비교한다.

저장소 루트에서 Python 3.9 이상으로 실행한다. 외부 서비스와 모델 호출은 필요 없다. Windows에서는 `python3` 대신 설치된 환경에 맞춰 `py -3` 또는 `python`을 사용한다.

```sh
python3 -B tests/diagnose-stalled-tasks/replay.py
python3 -B -m unittest discover -s tests -p "test_diagnose_stalled_tasks.py" -v
```

시간은 작업 시작부터 지난 분이다. 표의 각 행은 [회귀 테스트](../test_diagnose_stalled_tasks.py)에서 확인한다.

| 가상 작업 | 상태 갱신만 확인 | Diagnose Stalled Tasks |
|---|---|---|
| `steady` 5분마다 새 회차 완료 | 경고 없음 | 경고 없음 |
| `stuck` 상태만 갱신하고 60분에 새 회차 완료 | 경고 없음 | 50분 경고, 60분 복구 |
| `restart` 55분에 상태 갱신 재개, 60분에 새 회차 완료 | 50분 경고, **55분 복구** | 50분 경고, **60분 복구** |
| `missing` 10분에 기존 결과가 사라짐 | 경고 없음 | 10분 경고, 60분 복구 |
| `long` 정상 처리에 60분 소요, 중간 기록 없음 | 경고 없음 | **50분 오경보**, 60분 복구 |
| `steps` 같은 60분 작업에 처리량도 기록 | 경고 없음 | 경고 없음 |
| `retry` 같은 테스트를 같은 입력으로 6회 실행 | 경고 없음 | 15분에 세 번째 시도에서 반복 감지, 35분 복구 |
| `cycle` 테스트와 계획을 번갈아 3회씩 실행 | 경고 없음 | 30분에 세 번째 순환 감지, 35분 복구 |

## 실제 작업에 적용할 때

- `stuck`과 `long`은 관측값이 같다. 정상 처리 시간이나 검증 가능한 중간 결과가 없으면 두 작업을 구별할 수 없다. 45분은 이 실험의 설정값이다. 스킬에는 시간 기본값이 없다.
- 같은 로그를 세 번 읽는 것과 모델을 세 번 호출하는 것은 다르다. 시도 번호가 늘고 입력과 결과가 그대로일 때 반복을 의심한다. 계획된 재시도인지 확인하고 조치한다.
- 이 비교로 확인한 범위는 진단 규칙의 동작이다. 운영 환경의 탐지율, 토큰 절감량, Claude Code와 Codex의 진단 정확도는 측정하지 않았다.
