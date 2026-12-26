# 6번 모두 이겼는데도 교체하면 안 될까?

[English](README.md) · **한국어** · [스킬](../../skills/experiment-verdict/SKILL.md) · [테스트](../test_experiment_verdict.py)

저장소 루트에서 Python 3.9 이상으로 예제를 하나씩 실행한다. 두 예제 모두 가상 데이터다. 도구가 없는 채팅에서는 스킬 지침과 CSV를 첨부하고 값이 작을수록 좋은지, 몇 건을 비교하기로 했는지 알려주면 된다.

## 새 모델이 어제 수요를 그대로 쓰는 방법에 졌다

세 지역에서 난수 시드를 두 개씩 바꿔 수요를 예측했다. 지역별 평가 기간은 고정했다. 예측 수량과 실제 수요의 차이를 절댓값으로 계산해 평균을 냈다.

[수요 예측 CSV](../../skills/experiment-verdict/examples/forecast.csv)

```sh
python3 skills/experiment-verdict/scripts/verdict.py skills/experiment-verdict/examples/forecast.csv --direction lower --expected 6
```

| 예측 방법 | 평균 오차 | 새 모델이 이긴 횟수 |
| --- | ---: | ---: |
| 기존 모델 | 12.00개 | 6/6 |
| 새 모델 | 9.00개 | 해당 없음 |
| 어제 수요를 그대로 사용 | 7.67개 | 0/6 |

**기각(REJECT, 종료 코드 1)**. 새 모델의 오차는 기존 모델보다 25% 작지만 어제 수요를 그대로 쓸 때보다 17.39% 크다. 다음 학습 전에 어제 수요로 설명하기 어려운 날에 새 모델이 도움이 되는지 확인할 만하다.

## 평균 응답 시간은 43% 줄었는데 두 API는 느려졌다

같은 요청으로 기존 구현, 새 구현, 단순 조회를 비교한다. 세 구현이 같은 결과를 반환한다는 기능 검증은 마쳤다고 가정한다.

[응답 시간 CSV](../../skills/experiment-verdict/examples/latency.csv)

```sh
python3 skills/experiment-verdict/scripts/verdict.py skills/experiment-verdict/examples/latency.csv --direction lower --expected 3
```

| 비교 대상 | 기존 평균 | 새 평균 | 단축 시간 |
| --- | ---: | ---: | ---: |
| 검색, 내보내기, 목록 | 146.67ms | 83.33ms | +63.33ms |
| 검색, 목록 | 70.00ms | 80.00ms | -10.00ms |

**보류(DEFER, 종료 코드 3)**. 전체 평균은 43.18% 빨라졌다. 하지만 내보내기(`export`)를 빼면 평균 10ms 느려진다. 느려진 두 API를 점검하고 내보내기에만 변경을 적용하는 경우도 비교해 볼 수 있다. 이 예제는 API마다 같은 가중치를 줬다. 운영 환경의 효과를 추정하려면 실제 요청 비중을 확인해야 한다.

## 내 결과로 확인하기

한 파일에는 같은 단위의 지표 하나만 넣는다. 실패한 실행도 원래 묶음과 실행 ID를 유지한다. `--expected`에는 실험 전에 계획한 비교 건수를 넣는다. `--min-gain 5`는 두 기준보다 각각 최소 5단위 개선돼야 한다는 뜻이다. `--json`을 붙이면 어떤 묶음이 결과를 뒤집는지 비교 대상별로 볼 수 있다.

종료 코드 0은 해당 지표가 검사 기준을 통과했다는 뜻이다. 코드 2는 입력 오류다. 승리 횟수나 특정 묶음을 빼 본 결과만으로 통계적 유의성을 판단할 수는 없다.
