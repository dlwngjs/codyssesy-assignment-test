"""이벤트 시퀀스(설비별 베어링 수명 순서)와 비용 구조 파일을 만든다.

입력_기준값.md 의 '2. 이벤트 시퀀스와 비용 구조' 규칙으로 data/generated/ 에
equipment.csv, lives.csv, costs.json 을 쓴다. 같은 seed 면 파일 바이트와 SHA-256 이 같다.

사용: python3 module1_data/build_inputs.py --seed 20260811 --equipment 5 --periods 60
"""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CYCLE_DIVISOR = 12  # 가장 짧은 베어링 수명을 12로 나눈 몫이 한 기간의 운전 주기 수
COSTS = {"inspection_cost": 1, "preventive_cost": 50, "failure_repair_cost": 200,
         "downtime_cost_per_hour": 10, "preventive_budget": 600}  # 만원


def bearing_index(seed, equipment_id, life_index, n_units):
    """SHA-256 앞 8자리 16진수 / 2^32 * 베어링 수 를 내림한 위치(정수 연산이라 오차 없음)."""
    digest = hashlib.sha256(f"{seed}:{equipment_id}:{life_index}:life".encode()).hexdigest()
    return int(digest[:8], 16) * n_units // 2**32


def write_text(path, lines):
    """UTF-8, LF, 마지막 줄바꿈 1개. 운영체제와 무관하게 바이트가 같도록 바이트로 쓴다."""
    path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--equipment", type=int, required=True)
    ap.add_argument("--periods", type=int, required=True)
    ap.add_argument("--input", type=Path, default=ROOT / "data" / "input" / "equipment_predictions.csv")
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "generated")
    args = ap.parse_args()

    df = pd.read_csv(args.input, encoding="utf-8-sig", usecols=["unit", "cycle", "true_rul"])
    life = (df["cycle"] + df["true_rul"]).groupby(df["unit"]).first()
    units = sorted(life.index)  # 베어링 이름 문자열 오름차순
    cycles_per_period = max(1, int(life.min()) // CYCLE_DIVISOR)

    equipment_ids = [f"E{i}" for i in range(1, args.equipment + 1)]
    args.out.mkdir(parents=True, exist_ok=True)

    write_text(args.out / "equipment.csv", ["equipment_id,maintenance_hours,repair_hours"] + [
        f"{e},{1 + i},{6 + 2 * i}" for i, e in enumerate(equipment_ids, 1)])  # 2~6시간, 8~16시간

    write_text(args.out / "lives.csv", ["equipment_id,life_index,unit"] + [
        f"{e},{k},{units[bearing_index(args.seed, e, k, len(units))]}"
        for e in equipment_ids for k in range(1, args.periods + 1)])

    costs = {"cycles_per_period": cycles_per_period, **COSTS}
    write_text(args.out / "costs.json", [json.dumps(costs, sort_keys=True, separators=(",", ":"))])

    for name in ("equipment.csv", "lives.csv", "costs.json"):
        print(f"{name} sha256={hashlib.sha256((args.out / name).read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
