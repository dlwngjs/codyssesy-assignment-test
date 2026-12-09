# 정비 정책 비교

예측 기록으로 정비 정책을 비교하고 자원 제약 안에서 정비 계획을 세우는 과제 저장소이다. 지금은 모듈 1(데이터 확보와 검증)과 모듈 2(정책 비교)까지 완료했다. 모듈 3(자원 제약 정비 계획)은 아직 구현하지 않았다.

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

### 모듈 2: 정책 비교

`age_limit`과 `rul_limit`은 설정용 seed 5개(20260101, 20261209, 20040105, 20220911, 20261231)의 시퀀스에서 평균 총비용이 가장 낮은 값으로 골랐다. 정책 비교는 설정용 seed에 들어 있지 않은 seed 20260811 시퀀스로 한다.

```
python3 module2_policy/compare_policies.py --tune-seed 20260101 20261209 20040105 20220911 20261231
age_limit=112 mean_total_cost_manwon=2612 mean_failures=4.8 seeds=5
rul_limit=32 mean_total_cost_manwon=2288 mean_failures=2.8 seeds=5
```

- 설정용 시퀀스: `data/tuning/seed_<seed>/` (`data/generated/`를 덮어쓰지 않는다)
- seed별 후보 결과와 평균(`seed=mean` 행): `docs/logs/tuning_results.csv`
- 선택은 평균 총비용으로 하고, 보조 지표인 후회(`regret_manwon`, `max_regret_manwon` 열)를 `docs/DECISION_REPORT.md` 3.7절에 보고한다.
- 선택 규칙과 고른 값: `docs/DECISION_REPORT.md` 3절

시나리오 3개와 정책 3개를 비교한다. 출력 줄의 합계는 저장한 로그를 다시 읽어 센 합계와 대조하며, 다르면 종료한다.

```
python3 module2_policy/compare_policies.py --scenario all > docs/logs/c.log
```

```
scenario=기준 policy=reactive total_cost_manwon=3820 failures=12 downtime_hours=142 preventive_count=0 inspection_count=0 wasted_cycles=0 deferred_by_budget=0
scenario=기준 policy=periodic total_cost_manwon=1730 failures=2 downtime_hours=73 preventive_count=12 inspection_count=0 wasted_cycles=566 deferred_by_budget=14
scenario=기준 policy=condition_based total_cost_manwon=2030 failures=2 downtime_hours=73 preventive_count=12 inspection_count=300 wasted_cycles=572 deferred_by_budget=12
scenario=과대예측 policy=reactive total_cost_manwon=3820 failures=12 downtime_hours=142 preventive_count=0 inspection_count=0 wasted_cycles=0 deferred_by_budget=0
scenario=과대예측 policy=periodic total_cost_manwon=1730 failures=2 downtime_hours=73 preventive_count=12 inspection_count=0 wasted_cycles=566 deferred_by_budget=14
scenario=과대예측 policy=condition_based total_cost_manwon=1950 failures=2 downtime_hours=70 preventive_count=11 inspection_count=300 wasted_cycles=262 deferred_by_budget=0
scenario=과소예측 policy=reactive total_cost_manwon=3820 failures=12 downtime_hours=142 preventive_count=0 inspection_count=0 wasted_cycles=0 deferred_by_budget=0
scenario=과소예측 policy=periodic total_cost_manwon=1730 failures=2 downtime_hours=73 preventive_count=12 inspection_count=0 wasted_cycles=566 deferred_by_budget=14
scenario=과소예측 policy=condition_based total_cost_manwon=2390 failures=3 downtime_hours=89 preventive_count=12 inspection_count=300 wasted_cycles=716 deferred_by_budget=20
[Pass] log=docs/logs/policy_log.csv rows=1094 출력 줄과 로그의 합계 일치
```

- 정책 로그: `docs/logs/policy_log.csv` (옵션 없이 `--scenario all`로 실행한 결과)
- 출력 줄: `docs/logs/c.log`
- 시나리오 하나만 고르거나 비용 옵션을 쓰면 `docs/logs/policy_log_<시나리오>_...csv`에 저장해 제출 로그를 덮어쓰지 않는다.

비용 조건을 하나씩 바꿔 다시 실행한 결과이다. 기준값(`age_limit`=112, `rul_limit`=32)은 그대로 쓰고, 옵션 값은 직접 정했다. 수리비 200과 정지 비용 10은 기본값이라 위의 `c.log`가 해당한다.

```
python3 module2_policy/compare_policies.py --scenario all --failure-repair-cost 50 > docs/logs/c_repair50.log
python3 module2_policy/compare_policies.py --scenario all --failure-repair-cost 100 > docs/logs/c_repair100.log
python3 module2_policy/compare_policies.py --scenario all --failure-repair-cost 300 > docs/logs/c_repair300.log
python3 module2_policy/compare_policies.py --scenario all --failure-repair-cost 400 > docs/logs/c_repair400.log
python3 module2_policy/compare_policies.py --scenario all --downtime-cost-per-hour 1 > docs/logs/c_down1.log
python3 module2_policy/compare_policies.py --scenario all --downtime-cost-per-hour 5 > docs/logs/c_down5.log
python3 module2_policy/compare_policies.py --scenario all --downtime-cost-per-hour 15 > docs/logs/c_down15.log
python3 module2_policy/compare_policies.py --scenario all --downtime-cost-per-hour 20 > docs/logs/c_down20.log
```

| 조건 | 출력 줄 | 정책 로그 |
|---|---|---|
| 고장 수리비 50만원 | `docs/logs/c_repair50.log` | `docs/logs/policy_log_repair50.csv` |
| 고장 수리비 100만원 | `docs/logs/c_repair100.log` | `docs/logs/policy_log_repair100.csv` |
| 고장 수리비 300만원 | `docs/logs/c_repair300.log` | `docs/logs/policy_log_repair300.csv` |
| 고장 수리비 400만원 | `docs/logs/c_repair400.log` | `docs/logs/policy_log_repair400.csv` |
| 시간당 정지 비용 1만원 | `docs/logs/c_down1.log` | `docs/logs/policy_log_down1.csv` |
| 시간당 정지 비용 5만원 | `docs/logs/c_down5.log` | `docs/logs/policy_log_down5.csv` |
| 시간당 정지 비용 15만원 | `docs/logs/c_down15.log` | `docs/logs/policy_log_down15.csv` |
| 시간당 정지 비용 20만원 | `docs/logs/c_down20.log` | `docs/logs/policy_log_down20.csv` |

- 비용 조건별 그림은 `python3 module2_policy/plot_policy_costs.py`로 `docs/figures/`에 만든다(matplotlib 사용, 한글 글꼴은 Windows의 Malgun Gothic).
- 시나리오 3개와 정책 3개의 9줄은 `docs/POLICY_TABLE.md`의 표로 옮겼고, 같은 문서에 비용 조건별 순위와 격차의 변화, 과대예측과 과소예측의 해석을 적었다.
