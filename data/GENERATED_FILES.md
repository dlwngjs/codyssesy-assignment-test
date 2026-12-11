# data/generated/ 파일 설명

`python3 module1_data/build_inputs.py --seed 20260811 --equipment 5 --periods 60`이 만드는 세 파일이다. 금액 단위는 만원이다. 파일 바이트와 SHA-256 해시를 고정해야 하므로 파일 안에는 주석을 넣지 않고 이 문서에 설명한다.

## equipment.csv

설비별 정비 소요 시간이다. 5행(E1~E5)이다.

| 열 | 뜻 |
|---|---|
| `equipment_id` | 설비 번호 |
| `maintenance_hours` | 예방정비 1회에 걸리는 정지 시간(시간). 2, 3, 4, 5, 6 |
| `repair_hours` | 고장 수리 1회에 걸리는 정지 시간(시간). 8, 10, 12, 14, 16 |

## lives.csv

설비별 베어링 수명 순서이다. 설비마다 60행, 모두 300행이다.

| 열 | 뜻 |
|---|---|
| `equipment_id` | 설비 번호 |
| `life_index` | 그 설비에 장착되는 N번째 베어링(1~60). 고장이나 정비로 교체될 때마다 다음 번호로 넘어간다. |
| `unit` | N번째 수명에 사용할 입력 기록의 베어링 이름. SHA-256(`{seed}:{equipment_id}:{life_index}:life`)의 앞 8자리 16진수로 정한다. 이 베어링의 고장까지 기록과 예측값을 시뮬레이션에 쓴다. |

## costs.json

비용 구조이다. 키 이름 오름차순의 한 줄 JSON이다.

| 키 | 값 | 뜻 |
|---|---|---|
| `cycles_per_period` | 8 | 한 기간의 운전 주기 수. 가장 짧은 베어링 수명 97을 12로 나눈 몫 |
| `downtime_cost_per_hour` | 10 | 정지 1시간당 손실 비용 |
| `failure_repair_cost` | 200 | 고장 수리 1회 비용 |
| `inspection_cost` | 1 | 점검 1회 비용 |
| `preventive_budget` | 600 | 60기간 전체에서 쓸 수 있는 예방정비 예산 |
| `preventive_cost` | 50 | 예방정비 1회 비용 |

## resources.json

`python3 module3_plan/build_resources.py`가 만드는 자원 값이다. 키 이름 오름차순의 한 줄 JSON이다.

| 키 | 값 | 뜻 |
|---|---|---|
| `initial_parts` | 4 | 처음 가진 부품 개수 |
| `parts_per_preventive` | 1 | 예방정비 1회에 쓰는 부품 수(소모된다) |
| `parts_per_repair` | 2 | 고장수리 1회에 쓰는 부품 수(소모된다) |
| `crew_per_period` | 2 | 기간마다 쓸 수 있는 정비 인원(다음 기간에 다시 쓴다) |
| `crew_per_preventive` | 1 | 예방정비 1회에 쓰는 인원 |
| `crew_per_repair` | 2 | 고장수리 1회에 쓰는 인원 |
| `order_quantity` | 6 | 발주 1회로 들어오는 부품 수 |
| `order_lead_periods` | 3 | 발주 후 입고까지 걸리는 기간 수 |
| `order_cost` | 30 | 발주 1회 비용(만원) |
| `delay_cost_per_period` | 40 | 수리를 기다리는 설비 1대의 기간당 지연 비용(만원) |

## disruptions.csv

돌발 상황 2행이다.

| 열 | 뜻 |
|---|---|
| `disruption_id` | 돌발 상황 번호 |
| `trigger` | 발동 조건. `second_order_placed`는 두 번째 발주를 낸 기간, `first_failure`는 처음 고장이 난 기간 |
| `type` | 종류. `receipt_delay`는 입고 지연, `crew_out`은 인원 결원 |
| `periods` | 지속 기간 수(`D1`은 0이며 `value`만큼 입고가 늦어진다) |
| `value` | `D1`은 늦어지는 기간 수 3, `D2`는 줄어드는 인원 1 |

`D2`는 고장이 난 기간의 다음 기간부터 `periods`(3)기간 동안 `crew_per_period`에서 `value`(1)를 뺀다.
