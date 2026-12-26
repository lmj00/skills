# 성공 횟수는 같아도 확인할 곳은 다릅니다

[English](README.md) · **한국어** · [스킬](../../skills/trace-decision-loss/SKILL.md) · [테스트](../test_trace_decision_loss.py)

## 이렇게 물어보세요

> 알림이 거의 안 가. 코드와 기존 로그를 확인해서 어떤 단계에서 가장 많이 막히는지 찾아줘.

에이전트가 코드에서 조건을 확인하고 로그에서 같은 요청을 연결합니다. 파일을 미리 정리할 필요가 없습니다. 기록이 부족하면 확인 가능한 구간과 추가로 필요한 증거를 알려 줍니다.

아래 두 예제는 가상 데이터입니다. 성공은 모두 10건 중 1건이지만 원인은 다릅니다. 직접 재현하려면 저장소 루트에서 다음 명령을 실행하세요. Python 3.9 이상이면 됩니다.

## 추천 상품이 보이지 않는 경우

```sh
python3 -B skills/trace-decision-loss/scripts/trace.py skills/trace-decision-loss/examples/recommendations.json \
  --id item_id --stage eligible=policy.visible --stage shortlisted=rank:kept:dropped \
  --stage displayed=rendered --expected 10
```

[입력 파일](../../skills/trace-decision-loss/examples/recommendations.json) · 종료 코드 0은 10건의 결과를 모두 확인했다는 뜻입니다.

| 단계 | 도달 | 통과 | 중단 | 미확인 |
|---|---:|---:|---:|---:|
| 추천 자격 | 10 | 4 | 6 | 0 |
| 후보 선정 | 4 | 2 | 2 | 0 |
| 화면 표시 | 2 | 1 | 1 | 0 |

6건은 순위를 계산하기 전에 제외됐습니다. 먼저 제외 사유가 서비스 정책과 일치하는지 확인합니다. 모두 의도대로 처리했다면 자격을 충족한 4건 중 2건이 후보에서 빠진 이유를 살펴봅니다.

## 에이전트의 도구 호출이 성공하지 않는 경우

```sh
python3 -B skills/trace-decision-loss/scripts/trace.py \
  skills/trace-decision-loss/examples/agent.jsonl skills/trace-decision-loss/examples/executor.log \
  --id turn --event event --start requested --stage available=available:disabled \
  --stage selected=selected:skipped --stage started=started:rejected \
  --stage succeeded=done:failed --expected 10 --json
```

[에이전트 로그](../../skills/trace-decision-loss/examples/agent.jsonl) + [실행기 로그](../../skills/trace-decision-loss/examples/executor.log) · 종료 코드 3은 결과가 미확인된 건이나 누락된 행이 있다는 뜻입니다.

| 단계 | 도달 | 통과 | 중단 | 미확인 |
|---|---:|---:|---:|---:|
| 도구 사용 가능 | 10 | 9 | 1 | 0 |
| 도구 선택 | 9 | 8 | 1 | 0 |
| 실행 시작 | 8 | 7 | 1 | 0 |
| 실행 성공 | 7 | 1 | 4 | 2 |

도구 실행 7건 중 결과가 확인된 5건에서 4건이 실패했습니다. 결과가 없는 2건은 실행 서버 기록과 대조해야 합니다. 현재 자료로 알 수 있는 성공 횟수는 최소 1건, 최대 3건입니다.
