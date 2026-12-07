# DATA_CARD

대상 파일은 `data/input/equipment_predictions.csv`이고, 열의 뜻은 `data/input/RECORD_FORMAT.md`에 있다.

## 1. 입력 기록의 출처

견본을 사용했다. 예측 기록을 만든 저장소가 없어서 저장소 주소와 커밋은 적지 않는다. 값은 형식을 보이려고 만든 합성 값이며, 공개 베어링 데이터나 실제 예측 모델의 출력에서 나온 것이 아니다. 이 파일은 커밋 `4e112e0`에서 저장소에 넣었다.

## 2. 원천 데이터 이용 조건과 출처 표기 요청

없다. 견본은 합성 값이라 원천 데이터가 없다.

## 3. 받은 날짜

2026-12-03

## 4. 행 수

952행이다. 머리글은 세지 않았다.

## 5. 열 수

12열이다. unit, cycle, true_rul, predicted_rul, rul_low, rul_high, fail_prob, horizon, anomaly_score, health_index, status, split이다.

## 6. 베어링 수

6개이다. 과제로 받은 파일이라 split은 모두 test이다.

| 베어링 | 행 수 |
|---|---|
| Bearing1_3 | 123 |
| Bearing1_4 | 161 |
| Bearing2_3 | 97 |
| Bearing2_4 | 245 |
| Bearing3_3 | 184 |
| Bearing3_4 | 142 |

## 7. 가정으로 둔 값

- horizon은 20 스냅샷으로 두었다. 모든 행이 같은 값이고 fail_prob의 기준이 된다.
- 한 기간의 운전 주기 수(cycles_per_period)는 8로 두었다. 가장 짧은 베어링 수명 97을 12로 나눈 몫이다.
- 비용은 점검 1만원, 예방 정비 50만원, 고장 수리 200만원, 정지 시간당 10만원, 예방 정비 예산 600만원으로 두었다.
- 이벤트 시퀀스는 seed 20260811, 설비 5대, 60기간으로 만들었다(`module1_data/build_inputs.py`).

## 8. 알려진 한계

- 합성 값이라 실제 베어링의 고장 양상이나 실제 모델의 성능을 보여주지 못한다.
- 예측 오차가 크다. true_rul과 predicted_rul의 평균 절대 오차는 전체 30.30이고, true_rul 40 이하 구간에서는 13.91이다.
- 예측 구간이 실제 값을 포함하는 비율은 약 0.51이라, rul_low와 rul_high를 그대로 믿기 어렵다.
- 고장이 가까워져도 남은 수명을 길게 예측하는 경향이 있다. true_rul 40 이하 구간에서 predicted_rul이 평균 7.67 더 크다.
- status는 health_index 구간으로 정한 값이 아니다. 견본에는 정상, 경고, 위험만 있고 주의는 없다.
