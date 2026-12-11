# 정비 정책 비교

예측 기록으로 정비 정책을 비교하고 자원 제약 안에서 정비 계획을 세우는 과제 저장소이다. 지금은 모듈 1(데이터 확보와 검증), 모듈 2(정책 비교), 모듈 3의 자원 제약 정비 계획(요구사항 7)까지 완료했다. 요구사항 8의 제약 충돌 결정 근거(`docs/PLAN_NOTES.md`)까지 작성했다.

## 진행 상황

| 요구사항 | 내용 | 상태 | 산출물 |
|---|---|---|---|
| 1 | 예측 기록 확보와 검증 | 완료 | `data/input/`, `data/DATA_CARD.md`, `module1_data/validate_data.py` |
| 2 | 이벤트 시퀀스와 비용 구조 생성 | 완료 | `data/generated/`, `module1_data/build_inputs.py` |
| 3 | 입력 예측값 확인 | 완료 | `module1_data/evaluate_rul.py`, `docs/DECISION_REPORT.md` 1절 |
| 4 | 세 정비 정책 실행 | 완료 | `module2_policy/compare_policies.py`, `docs/logs/policy_log.csv`, `docs/logs/c.log` |
| 5 | 예측오차 시나리오 비교와 비용 조건 변경 | 완료 | `docs/POLICY_TABLE.md`, `docs/logs/cost_options/` |
| 6 | 결정 보고서 | 완료 | `docs/DECISION_REPORT.md`, `docs/POLICY_TABLE.md` 4절 |
| 7 | 자원 제약 정비 계획과 재계획 | 완료 | `module3_plan/`, `data/generated/resources.json`, `data/generated/disruptions.csv`, `docs/logs/resource_log.csv`, `docs/logs/plan_log.csv`, `docs/logs/replan_log.csv` |
| 8 | 제약 충돌 결정 근거 | 완료 | `docs/PLAN_NOTES.md`, `module3_plan/plan_resources.py`의 `--priority` |
| 보너스 | 승인 로그, 우선순위 규칙 비교 | 미착수 | |

## 환경 설정

- Python 3.14 (3.14.7에서 실행해 확인했다)
- 패키지 설치: `pip install -r requirements.txt` (pandas 3.1.2, numpy 2.5.5, matplotlib 3.11.2)
- matplotlib은 비용 조건별 그림(`module2_policy/plot_policy_costs.py`)을 만들 때만 필요하다.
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

2. 이벤트 시퀀스와 비용 구조를 만든다. 결과는 `data/generated/`에 저장된다. 파일의 열과 키의 뜻은 `data/GENERATED_FILES.md`에 있다.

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
- 시나리오 하나만 고르거나 비용 옵션, 기준값 옵션을 쓰면 제출 로그를 덮어쓰지 않도록 다른 파일에 저장한다. 시나리오 하나만 고른 로그는 `docs/logs/policy_log_<시나리오>.csv`, 비용 옵션 실행은 `docs/logs/cost_options/`, 기준값 옵션 실행은 `docs/logs/limit_neighbors/`이다.

비용 조건을 하나씩 바꿔 다시 실행한 결과이다. 기준값(`age_limit`=112, `rul_limit`=32)은 그대로 쓰고, 옵션 값은 직접 정했다. 수리비 200과 정지 비용 10은 기본값이라 위의 `c.log`가 해당한다.

```
python3 module2_policy/compare_policies.py --scenario all --failure-repair-cost 50 > docs/logs/cost_options/c_repair50.log
python3 module2_policy/compare_policies.py --scenario all --failure-repair-cost 100 > docs/logs/cost_options/c_repair100.log
python3 module2_policy/compare_policies.py --scenario all --failure-repair-cost 300 > docs/logs/cost_options/c_repair300.log
python3 module2_policy/compare_policies.py --scenario all --failure-repair-cost 400 > docs/logs/cost_options/c_repair400.log
python3 module2_policy/compare_policies.py --scenario all --downtime-cost-per-hour 1 > docs/logs/cost_options/c_down1.log
python3 module2_policy/compare_policies.py --scenario all --downtime-cost-per-hour 5 > docs/logs/cost_options/c_down5.log
python3 module2_policy/compare_policies.py --scenario all --downtime-cost-per-hour 15 > docs/logs/cost_options/c_down15.log
python3 module2_policy/compare_policies.py --scenario all --downtime-cost-per-hour 20 > docs/logs/cost_options/c_down20.log
```

| 조건 | 출력 줄 | 정책 로그 |
|---|---|---|
| 고장 수리비 50만원 | `docs/logs/cost_options/c_repair50.log` | `docs/logs/cost_options/policy_log_repair50.csv` |
| 고장 수리비 100만원 | `docs/logs/cost_options/c_repair100.log` | `docs/logs/cost_options/policy_log_repair100.csv` |
| 고장 수리비 300만원 | `docs/logs/cost_options/c_repair300.log` | `docs/logs/cost_options/policy_log_repair300.csv` |
| 고장 수리비 400만원 | `docs/logs/cost_options/c_repair400.log` | `docs/logs/cost_options/policy_log_repair400.csv` |
| 시간당 정지 비용 1만원 | `docs/logs/cost_options/c_down1.log` | `docs/logs/cost_options/policy_log_down1.csv` |
| 시간당 정지 비용 5만원 | `docs/logs/cost_options/c_down5.log` | `docs/logs/cost_options/policy_log_down5.csv` |
| 시간당 정지 비용 15만원 | `docs/logs/cost_options/c_down15.log` | `docs/logs/cost_options/policy_log_down15.csv` |
| 시간당 정지 비용 20만원 | `docs/logs/cost_options/c_down20.log` | `docs/logs/cost_options/policy_log_down20.csv` |

기준값을 바꿔 다시 실행한 결과이다. 고른 값(`age_limit`=112, `rul_limit`=32)의 앞뒤 값에서 정책 순위가 유지되는지 확인하는 용도이며, 옵션을 주면 `docs/logs/policy_log.csv`를 덮어쓰지 않고 아래 파일에 저장한다. 한 기준값을 바꿀 때 다른 기준값은 고른 값을 쓴다.

```
python3 module2_policy/compare_policies.py --scenario all --age-limit 96 > docs/logs/limit_neighbors/c_age96.log
python3 module2_policy/compare_policies.py --scenario all --rul-limit 16 > docs/logs/limit_neighbors/c_rul16.log
```

| 기준값 | 바꾼 값 | 출력 줄 | 정책 로그 |
|---|---|---|---|
| `age_limit` | 96, 104, 120, 128 | `docs/logs/limit_neighbors/c_age<값>.log` | `docs/logs/limit_neighbors/policy_log_age<값>.csv` |
| `rul_limit` | 16, 24, 40, 48 | `docs/logs/limit_neighbors/c_rul<값>.log` | `docs/logs/limit_neighbors/policy_log_rul<값>.csv` |

- 결과 표는 `docs/POLICY_TABLE.md` 4절에 있다. 112와 32는 기본 실행(`c.log`)이다.

비용 조건별 그림은 아래 명령으로 만든다. 값은 위의 `c.log`와 `docs/logs/cost_options/`의 출력 줄에서 읽는다.

```
python3 module2_policy/plot_policy_costs.py
```

- 그림 4개는 `docs/figures/`에 저장되고 `docs/POLICY_TABLE.md` 3절에 들어 있다. 한글 글꼴은 Windows의 Malgun Gothic이다.

### 모듈 2의 결과 문서

| 문서 | 내용 |
|---|---|
| `docs/POLICY_TABLE.md` | 시나리오 3개와 정책 3개의 9줄 표, 과대예측과 과소예측 해석, 비용 조건별 순위와 격차, 기준값 앞뒤 값의 순위 |
| `docs/DECISION_REPORT.md` | 입력 예측값 확인, 기준값을 고른 규칙과 근거, 정책 채택과 기각 이유, 실패 사례, 승인 구분, 예측과 계산의 한계, 비교의 한계 |

- 기준 시나리오에서 `periodic`이 총비용 1730으로 가장 낮고 `condition_based`(2030), `reactive`(3820)가 뒤를 잇는다. 이 순위는 비교용 시퀀스 하나의 결과이며, 설정용 seed 5개의 평균에서는 `condition_based`가 더 낮았다. 자세한 내용은 `docs/DECISION_REPORT.md` 9절에 있다.

### 모듈 3: 자원 제약 정비 계획

1. 자원 값과 돌발 상황을 만든다. 두 번 실행한 출력을 `docs/logs/r1.txt`와 `docs/logs/r2.txt`에 저장해 비교했고, 두 파일의 SHA-256 해시가 같다. 파일의 키와 열의 뜻은 `data/GENERATED_FILES.md`에 있다.

```
python3 module3_plan/build_resources.py > docs/logs/r1.txt
python3 module3_plan/build_resources.py > docs/logs/r2.txt
cmp docs/logs/r1.txt docs/logs/r2.txt
```

2. 정비 계획을 세운다. 정책, 시나리오, 돌발 상황 on/off를 고른다. 요약 한 줄은 `docs/logs/p.log`에 저장했고, 저장한 로그 파일을 다시 읽어 센 값과 대조해 다르면 종료한다.

```
python3 module3_plan/plan_resources.py --policy periodic --scenario 기준 --disruptions on > docs/logs/p.log
```

```
policy=periodic scenario=기준 disruptions=on priority=repair_first total_cost_manwon=2020 failures=2 preventive_count=12 deferred_jobs=14 repair_wait_periods=5 stockout_periods=0 orders=3 replans=2
[Pass] log=docs/logs 요약 줄과 로그에서 다시 센 값 일치
```

- 제출 로그 3개(`docs/logs/resource_log.csv`, `plan_log.csv`, `replan_log.csv`)는 채택 정책(`periodic`), 기준 시나리오, 돌발 상황 on으로 실행한 결과이다.
- 다른 조합은 덮어쓰지 않도록 `docs/logs/plan_runs/<정책>_<시나리오>_<on 또는 off>/`에 저장한다. `--out-dir`로 폴더를 바꿀 수 있다.
- `total_cost_manwon`은 계획 로그에서 상태가 `executed`, `ordered`, `waiting_parts`, `waiting_crew`인 행의 비용에 `condition_based`의 점검비를 더해 다시 계산한 값과 일치한다. `failures`는 로그로 검증되지 않아 대조에서 제외한다. 고장은 다음 기간부터 수리 작업 행으로 나타나므로(기준값 문서 5절), 기간 60에 난 고장은 로그에 행이 없다. 제출 로그와 `plan_runs/`의 기준 시나리오 6개 조합에서는 서로 다른 수리 작업 수와 `failures`가 일치함을 확인했지만, 과대예측과 과소예측 시나리오는 확인하지 않았다. 나중에 대조 범위를 넓히거나(수리 작업 수 이상, 그 수 + 1 이하) 로그 형식을 바꿀지 결정해야 한다.
- 직접 정한 규칙: 같은 기간에는 수리를 먼저 처리하고(고장 난 순서, 같으면 `equipment_id` 순) 남은 자원으로 예방정비 후보 1위를 처리한다. 발주는 기간 끝에 부품 재고와 입고 예정 수량의 합이 2 이하이면 6개를 낸다.
- `D1`은 두 번째 발주를 낸 기간(32기간)에, `D2`는 처음 고장이 난 기간(48기간)에 `replan_log.csv`로 기록된다.
- 같은 기간에 수리와 예방정비의 처리 순서를 바꿔 비교하려면 `--priority preventive_first`를 쓴다(기본값 `repair_first`). 이 옵션으로 실행하면 제출 로그를 덮어쓰지 않고 `plan_runs/<정책>_<시나리오>_<on 또는 off>_preventive_first/`에 저장한다. 18개 조합 모두 요약 줄이 같았고, 까닭과 충돌 사례는 `docs/PLAN_NOTES.md`에 있다.
