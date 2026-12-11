"""자원 값(resources.json)과 돌발 상황(disruptions.csv)을 만든다.

입력_기준값.md 의 '4. 자원 값과 돌발 상황' 값을 data/generated/ 에 쓴다. 값이 고정이라 실행할 때마다 바이트가 같다.

사용: python3 module3_plan/build_resources.py
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "module1_data"))
from build_inputs import write_text  # noqa: E402  (UTF-8, LF, 마지막 줄바꿈 1개로 저장하는 함수)

# 부품 개수, 인원, 기간, 만원 단위. 열 이름 옆 설명은 data/GENERATED_FILES.md 에 있다.
RESOURCES = {"initial_parts": 4, "parts_per_preventive": 1, "parts_per_repair": 2,
             "crew_per_period": 2, "crew_per_preventive": 1, "crew_per_repair": 2,
             "order_quantity": 6, "order_lead_periods": 3, "order_cost": 30, "delay_cost_per_period": 40}
DISRUPTIONS = ["disruption_id,trigger,type,periods,value",
               "D1,second_order_placed,receipt_delay,0,3",  # 두 번째 발주분의 입고가 3기간 늦어진다
               "D2,first_failure,crew_out,3,1"]  # 처음 고장 다음 기간부터 3기간 동안 인원 1명 감소


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "generated")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    write_text(args.out / "resources.json", [json.dumps(RESOURCES, sort_keys=True, separators=(",", ":"))])
    write_text(args.out / "disruptions.csv", DISRUPTIONS)
    for name in ("resources.json", "disruptions.csv"):
        print(f"{name} sha256={hashlib.sha256((args.out / name).read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
