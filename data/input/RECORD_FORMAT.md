# RECORD_FORMAT (견본)

예측 기록이 없는 팀이 대신 쓰는 견본의 형식 설명이다. 값은 형식을 보이려고 만든 합성 값이며 공개 베어링 데이터에서 나온 값도, 실제 예측 모델의 출력도 아니다.

| 열 | 뜻 |
|---|---|
| unit | 시험 베어링 이름 |
| cycle | 스냅샷 순번(1부터) |
| true_rul | 실제 잔존수명(스냅샷 수) |
| predicted_rul | 예측 잔존수명 |
| rul_low | 예측 구간 하한 |
| rul_high | 예측 구간 상한 |
| fail_prob | horizon(20) 스냅샷 안에 고장 날 확률 |
| horizon | fail_prob 의 기준 스냅샷 수 |
| anomaly_score | 이상 점수(0에서 1 사이) |
| health_index | 건강 지수(0에서 100 사이, 100 건강, 0 고장) |
| status | 정상, 주의, 경고, 위험 가운데 하나(견본에는 정상, 경고, 위험만 있음) |
| split | test 만 둔다(예측 모델 학습에 쓰지 않은 베어링) |

견본의 `status`는 `health_index` 구간으로 정한 값이 아니다.
