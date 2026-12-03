"""예측 기록(equipment_predictions.csv) 검증.

입력_기준값.md 의 '1. 예측 기록 검증' 조건을 확인해 [Pass] 줄을 출력한다.
모두 통과하면 종료 코드 0, 하나라도 실패하면 [Fail] 줄과 함께 종료 코드 1.

사용: python3 module1_data/validate_data.py [CSV 경로]
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

COLUMNS = ["unit", "cycle", "true_rul", "predicted_rul", "rul_low", "rul_high",
           "fail_prob", "horizon", "anomaly_score", "health_index", "status", "split"]
DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "input" / "equipment_predictions.csv"


def check_file(path):
    """파일 검증. 성공하면 [Pass] 줄, 실패하면 ValueError."""
    df = pd.read_csv(path, encoding="utf-8-sig")  # BOM 이 있어도 읽는다
    if list(df.columns) != COLUMNS:
        raise ValueError(f"열이 {COLUMNS} 순서가 아님: {list(df.columns)}")

    missing = int(df.isna().sum().sum())
    if missing:
        raise ValueError(f"결측 {missing}개")
    duplicates = int(df.duplicated(["unit", "cycle"]).sum())
    if duplicates:
        raise ValueError(f"unit, cycle 중복 {duplicates}쌍")

    df = df.sort_values(["unit", "cycle"])
    if not (df["cycle"] == df.groupby("unit").cumcount() + 1).all():
        raise ValueError("cycle 이 베어링별로 1부터 끊김 없이 이어지지 않음")

    life = df["cycle"] + df["true_rul"]
    lives = life.groupby(df["unit"])
    if (lives.nunique() != 1).any():
        raise ValueError("cycle 과 true_rul 의 합이 베어링 안에서 일정하지 않음")

    if not df["fail_prob"].between(0, 1).all():
        raise ValueError("fail_prob 가 0 이상 1 이하가 아님")
    if not ((df["rul_low"] <= df["predicted_rul"]) & (df["predicted_rul"] <= df["rul_high"])).all():
        raise ValueError("rul_low <= predicted_rul <= rul_high 가 아닌 행이 있음")

    min_life, max_life = np.min(lives.first()), np.max(lives.first())
    return (f"[Pass] file={path} rows={len(df)} cols={df.shape[1]} units={df['unit'].nunique()} "
            f"missing=0 duplicates=0 min_life={min_life:g} max_life={max_life:g} contiguous_cycles=yes"), df


def check_split(df):
    """모든 행이 test 인지 확인한다. 성공하면 [Pass] 줄, 실패하면 ValueError."""
    bad = int((df["split"] != "test").sum())
    if bad:
        raise ValueError(f"test_units={df.loc[df['split'] == 'test', 'unit'].nunique()} non_test_rows={bad}")
    return f"[Pass] split test_units={df['unit'].nunique()} non_test_rows=0"


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH
    try:
        line, df = check_file(path)
    except (OSError, ValueError, KeyError, TypeError, pd.errors.ParserError) as e:
        print(f"[Fail] file={path} {e}")
        return 1
    print(line)
    try:
        print(check_split(df))
    except ValueError as e:
        print(f"[Fail] split {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
