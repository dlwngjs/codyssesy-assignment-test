# 정비 정책 비교

예측 기록으로 정비 정책을 비교하고 자원 제약 안에서 정비 계획을 세우는 과제 저장소이다. 지금은 모듈 1(데이터 확보와 검증)까지 완료했다.

## 환경 설정

- Python 3.14 (3.14.7에서 실행해 확인했다)
- 패키지 설치: `pip install -r requirements.txt` (pandas 3.1.2, numpy 2.5.5)
- 명령어는 저장소 루트에서 실행한다.

## 모듈별 담당자

| 모듈 | 폴더 | 담당자 |
|---|---|---|
| 모듈 1 | `module1_data/` | 이주헌 |
| 모듈 2 | `module2_policy/` | 이주헌 |
| 모듈 3 | `module3_plan/` | 이주헌 |

## 데이터 출처 표기

입력 기록 `data/input/equipment_predictions.csv`는 제공받은 견본이다. 견본은 형식을 보이려고 만든 합성 값이라 원천 데이터가 없고, 이용 조건과 출처 표기 요청도 없다. 자세한 내용은 `data/DATA_CARD.md`에 있다.

## 실행 순서

### 모듈 1: 데이터 확보와 검증

1. 예측 기록을 검증한다. 모두 통과하면 종료 코드 0이다.

```
python3 module1_data/validate_data.py
[Pass] file=...\data\input\equipment_predictions.csv rows=952 cols=12 units=6 missing=0 duplicates=0 min_life=97 max_life=245 contiguous_cycles=yes
[Pass] split test_units=6 non_test_rows=0
```

2. 이벤트 시퀀스와 비용 구조를 만든다. 결과는 `data/generated/`에 저장된다.

```
python3 module1_data/build_inputs.py --seed 20260811 --equipment 5 --periods 60
equipment.csv sha256=37f16cc49d85916787a5d4668dd46ca5fcf7b876342af70da43f2846bd3c721f
lives.csv sha256=075ea12791709d8ccbf256c9d3d0de111f1d1b91918ea510dd81b850667b0c83
costs.json sha256=4a0bef69a971be50c3babb274170503318af25f1d087273b7d92a2f75f213982
```

같은 seed로 두 번 실행한 출력을 `docs/logs/h1.txt`와 `docs/logs/h2.txt`에 저장해 비교했고, 세 파일의 SHA-256 해시가 모두 같다.

```
python3 module1_data/build_inputs.py --seed 20260811 --equipment 5 --periods 60 > docs/logs/h1.txt
python3 module1_data/build_inputs.py --seed 20260811 --equipment 5 --periods 60 > docs/logs/h2.txt
cmp docs/logs/h1.txt docs/logs/h2.txt
```

`cmp`가 아무것도 출력하지 않으면 같은 것이다.

3. 입력 예측값을 확인한다. 먼저 2번을 실행해 `costs.json`을 만들어야 한다.

```
python3 module1_data/evaluate_rul.py
model=input_record mae_all=30.30 rows_rul_le_12p=582 mae_rul_le_12p=24.32 rows_rul_le_5p=246 mae_rul_le_5p=13.91 coverage_rul_le_5p=0.52
```

결과 해석은 `docs/DECISION_REPORT.md`에 있다.
