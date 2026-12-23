# 어제 본 세 파일 중 오늘 다시 확인할 파일은?

[English](README.md) · [한국어](README.ko.md) · [스킬 지침](../../skills/branch-overlap/SKILL.md) · [회귀 테스트](../test_branch_overlap.py)

두 브랜치가 계약, 예시 데이터, 문서를 함께 수정했다. 첫 검토가 끝난 뒤 API 담당자가 계약 파일만 갱신했다. 양쪽에서 수정한 파일 이름은 여전히 세 개다. 이전에 검토한 파일의 버전을 브랜치별로 보관하면 그중 어떤 변경을 먼저 확인할지 알 수 있다.

## 두 시점 비교

저장소 루트에서 [이전 입력](../../skills/branch-overlap/examples/before.json)과 [이후 입력](../../skills/branch-overlap/examples/after.json)을 비교한다. 예시의 버전은 가상 데이터다. 일반 채팅에서도 두 자료와 스킬 지침을 주고 같은 판단을 요청할 수 있다.

```sh
python3 skills/branch-overlap/scripts/overlap.py --input skills/branch-overlap/examples/after.json --previous skills/branch-overlap/examples/before.json
```

```text
api (3) / web (3) | base release-17 | shared 3
  CHANGED 'contracts/export.json' by api
  SAME 'docs/export.md'
  SAME 'examples/users.csv'
```

이 경우 화면 담당자가 응답 필드의 변화를 먼저 확인한다. 파일 목록만으로는 공통 경로 3개를 알 수 있다. 버전까지 비교하면 API 쪽 파일 1개가 이전과 다르다는 사실을 확인할 수 있다. 실제 검토 시간이 3분의 1로 줄었다는 뜻은 아니다.

실제 Git 비교에서는 처음 검토할 때 `--json` 출력을 작업 트리 밖의 신뢰할 수 있는 위치에 직접 저장하고, 다음번에 같은 브랜치 이름과 `--previous 이전결과.json`을 전달한다. 스크립트는 저장소나 파일을 수정하지 않는다. Git 모드에서 파일 버전은 모드와 객체 ID를 묶은 값이다. 목록 모드에서는 각 파일이 달라질 때마다 바뀌는 식별자를 사용한다.

- 경로가 계속 겹치는데 기준이 바뀌었거나 버전 정보가 빠졌으면 `RECHECK`다. 이름만 같은 파일을 변경 없음으로 분류하지 않는다.
- 새로 겹치면 `NEW`, 더는 겹치지 않으면 `DROPPED`다. `SAME`은 두 시점의 파일 버전이 같다는 뜻이다. 중간 수정 이력이나 담당자 승인 여부는 판정하지 않는다.
- Git 비교와 제공 목록 비교를 섞지 않는다. 결과물에는 경로와 식별자가 있으므로 외부에 공유하기 전 확인한다.

## 왜 브랜치 끝의 차이만 보면 안 될까?

두 사람이 각자 같은 버그를 똑같이 고쳤다. 두 브랜치 끝의 파일 내용을 비교하면 차이가 없다. 하지만 두 사람 모두 그 파일을 수정했다. 반대로 서로 다른 파일을 하나씩 고쳤다면 끝 상태는 다르지만 함께 수정한 경로는 없다.

그래서 각 브랜치의 마지막 커밋을 공통 조상과 따로 비교한 뒤 두 파일 목록의 교집합을 구한다. 결과는 **공동 검토할 경로**다. 겹친 경로가 있어도 자동 병합은 성공할 수 있고, 서로 다른 파일을 수정해도 API 호환성이 깨질 수 있다.

## 채팅에서 해 보기

아래 내용을 일반 채팅에 복사할 수 있다. 저장소 접근이나 도구 설치가 필요 없다.

```text
같은 저장소의 release-17을 기준으로 각 작업의 최종 변경 파일을 정리했다.
작업을 두 개씩 짝지어 양쪽이 함께 변경한 경로만 찾고 다음 확인 사항을 알려 줘.
파일명이 같아도 디렉터리가 다르면 별개로 취급해 줘.
export-api     api/export.py, contracts/export.json
download-ui    ui/download.ts, contracts/export.json
docs           docs/export.md
```

기대 결과는 `export-api`와 `download-ui`가 함께 바꾼 `contracts/export.json` 한 곳이다. 두 담당자가 변경한 응답 필드를 함께 확인한다. `docs`가 포함된 두 쌍에는 공통 경로가 없다.

## 직접 실행하기

이 저장소의 루트에서 Python 3.9 이상으로 실행한다. Windows에서는 환경에 따라 `py -3`을 쓴다. 첫 명령은 [가상 변경 목록](../../skills/branch-overlap/examples/changes.json)을 읽는다. Git이나 모델 호출이 필요 없다.

```sh
python3 skills/branch-overlap/scripts/overlap.py --input skills/branch-overlap/examples/changes.json --json
```

이 예제는 겹침이 있어 종료 코드가 `1`이다. `0`은 공통 경로 없음, `2`는 잘못된 입력이나 확인할 수 없는 이력이다. 검토가 필요한지와 실행 오류를 구별한다.

실제 Git 저장소에서는 검사할 저장소에서 스크립트 위치와 로컬에 존재하는 브랜치 이름을 지정한다. 아래 경로와 이름은 예시다.

```sh
python3 /path/to/branch-overlap/scripts/overlap.py HEAD feature-a feature-b --json
```

세 브랜치이면 세 쌍을 각각의 공통 조상과 비교한다. 원격 변경을 가져오거나 체크아웃하지 않는다. 현재 작업 폴더의 미커밋 변경과 중간에 되돌린 수정은 집계하지 않는다. 파일 경로는 UTF-8로 읽고 대소문자를 구분한다. 이름 변경은 이전 경로 삭제와 새 경로 추가로 센다. 입력 목록을 제공할 때도 두 경로를 모두 적는다.

## 검증 범위

| 합성 상황 | 기대하는 판단 |
|---|---|
| 두 브랜치가 같은 파일을 똑같이 수정 | 끝 상태의 차이가 없어도 공통 경로 1개 |
| 서로 다른 파일을 하나씩 수정 | 공통 경로 0개 |
| 한쪽이 이름 변경, 다른 쪽이 원본 삭제와 새 이름으로 추가 | 이전·새 경로 모두 표시 |
| 한쪽이 수정 후 공통 조상과 같은 내용으로 복원 | 해당 쌍의 교집합에서 제외 |
| 공통 조상이 없거나 하나로 정해지지 않음 | 판정 보류, 종료 코드 2 |

```sh
python3 -B -m unittest discover -s tests -p "test_branch_overlap.py" -v
```

테스트는 임시 Git 저장소에서 이력을 만들고 작업 폴더와 스테이징 상태 보존도 확인한다. Git이 없으면 이력 검사를 건너뛴다. 검증 대상은 경로 비교 로직이다. 모델의 판단 정확도나 팀의 개발 시간 절감률은 측정하지 않았다.
