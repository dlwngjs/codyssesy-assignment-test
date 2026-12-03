"""입력 예측 기록의 잔존수명(RUL) 예측값을 확인한다.

입력_기준값.md 의 '3. 입력 예측값 확인' 대로 model=input_record 로 시작하는 한 줄을 출력한다.
정책이 개입하는 잔존수명 구간은 cycles_per_period(data/generated/costs.json)의 12배, 5배 이하이다.

사용: python3 module1_data/evaluate_rul.py   (먼저 build_inputs.py 로 costs.json 을 만든다)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "data" / "input" / "equipment_predictions.csv"
COSTS = ROOT / "data" / "generated" / "costs.json"


def main():
    if not COSTS.exists():
        print(f"[Fail] {COSTS} 가 없음: 먼저 build_inputs.py 를 실행한다")
        return 1
    cpp = json.loads(COSTS.read_text(encoding="utf-8"))["cycles_per_period"]
    df = pd.read_csv(INPUT, encoding="utf-8-sig")

    err = (df["true_rul"] - df["predicted_rul"]).abs()
    covered = (df["rul_low"] <= df["true_rul"]) & (df["true_rul"] <= df["rul_high"])

    parts = [f"model=input_record mae_all={err.mean():.2f}"]
    for k in (12, 5):
        m = (df["true_rul"] <= cpp * k).to_numpy()
        parts.append(f"rows_rul_le_{k}p={m.sum()} mae_rul_le_{k}p={err[m].mean():.2f}")
    parts.append(f"coverage_rul_le_5p={covered[(df['true_rul'] <= cpp * 5).to_numpy()].mean():.2f}")
    print(" ".join(parts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
