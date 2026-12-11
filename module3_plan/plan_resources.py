"""부품과 인력이 모자란 상황에서 정비 계획을 세우고, 돌발 상황이 생기면 다시 계획한다.

규칙은 시뮬레이션_기준값.md 의 5~6절을 따른다. 정책 후보 규칙은 모듈 2(compare_policies.py)의 값을 그대로 쓴다.
직접 정한 규칙은 아래 두 가지이다.
  - 우선순위: 같은 기간에 수리를 먼저 처리한다(고장 난 순서, 같으면 equipment_id 순). 남은 자원으로 예방정비 후보 1위를 처리한다.
              수리가 자원 부족으로 기다려도 그 수리를 위해 자원을 따로 남겨 두지 않으므로 예방정비가 남은 자원을 쓸 수 있다.
              --priority preventive_first 는 비교용으로 순서를 뒤집는다(docs/PLAN_NOTES.md 4절).
  - 발주: 기간 끝에 (부품 재고 + 입고 예정 수량)이 REORDER_POINT 이하이면 order_quantity 개를 발주한다.
요약 한 줄과 로그 3개를 만들고, 저장한 로그 파일을 다시 읽어 센 값과 대조한다.

사용: python3 module3_plan/plan_resources.py --policy periodic --scenario 기준 --disruptions on
"""
import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "module2_policy"))
from compare_policies import AGE_LIMIT, POLICIES, RUL_LIMIT, SCENARIOS, load  # noqa: E402

PERIODS = 60
REORDER_POINT = 2  # 수리 1건이 쓰는 부품 수(parts_per_repair). 이 이하로 내려가면 수리 한 건도 감당하기 어렵다.
PRIORITIES = ("repair_first", "preventive_first")
ADOPTED = ("periodic", "기준", "on")  # 제출 로그 조건: DECISION_REPORT.md 4절의 채택 정책, 기준 시나리오, 돌발 상황 on
RESOURCE_COLUMNS = ["period", "parts_stock_start", "parts_arrived", "parts_used", "parts_stock_end",
                    "crew_available", "crew_used", "orders_in_flight", "disruption_active"]
PLAN_COLUMNS = ["period", "equipment_id", "job_type", "planned_period", "executed_period", "delay_periods",
                "parts_used", "crew_used", "parts_stock_after", "crew_available", "status"]
REPLAN_COLUMNS = ["period", "trigger", "affected_equipment", "previous_plan", "new_plan", "reason"]
SUMMARY_KEYS = ["total_cost_manwon", "failures", "preventive_count", "deferred_jobs",
                "repair_wait_periods", "stockout_periods", "orders", "replans"]


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def simulate(data, res, dis, policy, scenario, disruptions_on, priority="repair_first"):
    """60기간을 실행해 (자원 로그 행, 계획 로그 행, 재계획 로그 행, 요약)을 돌려준다."""
    c = data["costs"]
    step, down = c["cycles_per_period"], c["downtime_cost_per_hour"]
    ids = sorted(data["hours"])
    life, age = dict.fromkeys(ids, 1), dict.fromkeys(ids, 0)
    broken = {}      # 고장 나 수리를 기다리는 설비 -> 고장이 난 기간
    cand_since = {}  # 예방정비 후보 설비 -> 후보가 된 첫 기간(후보에서 빠지면 지운다)
    stock, budget = res["initial_parts"], c["preventive_budget"]
    arrivals = []    # 입고 예정인 발주분의 입고 기간
    crew_cut = None  # D2 로 인원이 줄어드는 (시작 기간, 끝 기간)
    d1_window = None  # D1 로 입고가 늦어지는 (시작 기간, 끝 기간)
    resource_rows, plan_rows, replan_rows = [], [], []
    tot = dict.fromkeys(SUMMARY_KEYS, 0)

    def seen(e):
        r = data["pred"].get((data["lives"][(e, life[e])], age[e]))  # 나이 0 이면 행이 없다
        return None if r is None else {**r, "value": r[SCENARIOS[scenario]]}

    for t in range(1, PERIODS + 1):
        # 1. 입고
        stock_start = stock
        arrived = res["order_quantity"] * arrivals.count(t)
        arrivals = [a for a in arrivals if a != t]
        stock += arrived
        crew = res["crew_per_period"]
        if crew_cut and crew_cut[0] <= t <= crew_cut[1]:
            crew -= dis["D2"]["value"]
        crew_start, parts_used, crew_used = crew, 0, 0
        active = [d for d, w in (("D1", d1_window), ("D2", crew_cut)) if w and w[0] <= t <= w[1]]

        # 2. 점검: condition_based 는 고장으로 멈춘 설비까지 5대를 모두 점검한다. 정비 후보는 가동 중인 설비에서 고른다.
        if policy == "condition_based":
            tot["total_cost_manwon"] += c["inspection_cost"] * len(ids)
        cands = {}  # 설비 -> 정렬 키(작을수록 우선)
        for e in ids:
            if e in broken:
                continue
            r = seen(e)
            if policy == "periodic" and age[e] >= AGE_LIMIT:
                cands[e] = (-age[e], e)
            elif policy == "condition_based" and r and r["value"] <= RUL_LIMIT:
                cands[e] = (-r["fail_prob"], r["value"], e)
        cand_since = {e: cand_since.get(e, t) for e in cands}

        def add(e, job, planned, executed, used_parts, used_crew, status):
            plan_rows.append({"period": t, "equipment_id": e, "job_type": job, "planned_period": planned,
                              "executed_period": executed, "delay_periods": t - planned,
                              "parts_used": used_parts, "crew_used": used_crew, "parts_stock_after": stock,
                              "crew_available": crew, "status": status})

        # 3. priority 순서로 처리한다. 수리는 고장 난 다음 기간부터 대상이고, 예방정비는 후보 1위 한 대만 처리한다.
        renew = set()
        for job in (("repair", "preventive") if priority == "repair_first" else ("preventive", "repair")):
            if job == "repair":
                for planned, e in sorted((f + 1, e) for e, f in broken.items() if f < t):
                    if stock < res["parts_per_repair"]:
                        status = "waiting_parts"
                    elif crew < res["crew_per_repair"]:
                        status = "waiting_crew"
                    else:
                        stock -= res["parts_per_repair"]
                        crew -= res["crew_per_repair"]
                        parts_used += res["parts_per_repair"]
                        crew_used += res["crew_per_repair"]
                        tot["total_cost_manwon"] += c["failure_repair_cost"] + data["hours"][e][1] * down
                        add(e, "repair", planned, t, res["parts_per_repair"], res["crew_per_repair"], "executed")
                        renew.add(e)
                        del broken[e]
                        continue
                    tot["total_cost_manwon"] += res["delay_cost_per_period"]
                    tot["repair_wait_periods"] += 1
                    tot["stockout_periods"] += status == "waiting_parts"
                    add(e, "repair", planned, "", 0, 0, status)
            elif cands:
                e = min(cands, key=cands.get)
                planned = cand_since[e]
                if budget < c["preventive_cost"]:
                    status = "deferred_budget"
                elif stock < res["parts_per_preventive"]:
                    status = "deferred_parts"
                elif crew < res["crew_per_preventive"]:
                    status = "deferred_crew"
                else:
                    status = "executed"
                if status == "executed":
                    stock -= res["parts_per_preventive"]
                    crew -= res["crew_per_preventive"]
                    parts_used += res["parts_per_preventive"]
                    crew_used += res["crew_per_preventive"]
                    budget -= c["preventive_cost"]
                    tot["total_cost_manwon"] += c["preventive_cost"] + data["hours"][e][0] * down
                    tot["preventive_count"] += 1
                    add(e, "preventive", planned, t, res["parts_per_preventive"], res["crew_per_preventive"], status)
                    renew.add(e)
                else:
                    tot["deferred_jobs"] += 1
                    add(e, "preventive", planned, "", 0, 0, status)

        # 4. 고장 판정: 이번 기간에 정비나 수리한 설비와 이미 멈춘 설비는 제외한다. 멈춘 설비는 나이가 늘지 않는다.
        for e in ids:
            if e in renew:
                life[e] += 1
                age[e] = 0
            elif e in broken:
                continue
            elif age[e] + step >= data["end"][data["lives"][(e, life[e])]]:
                broken[e] = t
                tot["failures"] += 1
                if disruptions_on and "D2" in dis and tot["failures"] == 1:
                    d = dis["D2"]
                    crew_cut = (t + 1, t + d["periods"])
                    replan_rows.append({
                        "period": t, "trigger": "D2", "affected_equipment": e,
                        "previous_plan": f"{e} 수리 period {t + 1} (인원 {res['crew_per_period']}명)",
                        "new_plan": f"period {crew_cut[0]}~{crew_cut[1]} 인원 {res['crew_per_period'] - d['value']}명, "
                                    f"수리에 {res['crew_per_repair']}명이 필요해 period {crew_cut[1] + 1}까지 수리 대기",
                        "reason": f"최초 고장으로 {d['periods']}기간 동안 정비 인력 {d['value']}명 결원"})
            else:
                age[e] += step

        # 5. 발주 판단: 재고와 입고 예정 수량의 합이 REORDER_POINT 이하이면 발주한다.
        if stock + res["order_quantity"] * len(arrivals) <= REORDER_POINT:
            tot["orders"] += 1
            tot["total_cost_manwon"] += res["order_cost"]
            arrive = t + res["order_lead_periods"]
            if disruptions_on and "D1" in dis and tot["orders"] == 2:
                d1_window = (arrive, arrive + dis["D1"]["value"] - 1)
                replan_rows.append({
                    "period": t, "trigger": "D1", "affected_equipment": "-",
                    "previous_plan": f"두 번째 발주분 period {arrive} 입고",
                    "new_plan": f"period {arrive + dis['D1']['value']} 입고",
                    "reason": f"입고 {dis['D1']['value']}기간 지연으로 재고 {stock}개로 {dis['D1']['value']}기간을 더 버텨야 함"})
                arrive += dis["D1"]["value"]
            arrivals.append(arrive)
            add("-", "order", t, t, 0, 0, "ordered")
        resource_rows.append({
            "period": t, "parts_stock_start": stock_start, "parts_arrived": arrived, "parts_used": parts_used,
            "parts_stock_end": stock, "crew_available": crew_start, "crew_used": crew_used,
            "orders_in_flight": len(arrivals), "disruption_active": "+".join(active) or "none"})
    tot["replans"] = len(replan_rows)
    return resource_rows, plan_rows, replan_rows, tot


def recompute(out_dir, gen_dir, policy):
    """저장한 로그와 입력 파일에서 총비용과 횟수를 다시 센다. failures 는 기간 60에 난 고장이 로그에 없어 센 값에서 뺀다."""
    res = json.loads((gen_dir / "resources.json").read_text(encoding="utf-8"))
    c = json.loads((gen_dir / "costs.json").read_text(encoding="utf-8"))
    hours = {r["equipment_id"]: (int(r["maintenance_hours"]), int(r["repair_hours"]))
             for r in read_csv(gen_dir / "equipment.csv")}
    resource_rows, plan_rows = read_csv(out_dir / "resource_log.csv"), read_csv(out_dir / "plan_log.csv")
    s = dict.fromkeys(SUMMARY_KEYS, 0)
    s["replans"] = len(read_csv(out_dir / "replan_log.csv"))
    if policy == "condition_based":
        s["total_cost_manwon"] += c["inspection_cost"] * len(hours) * len(resource_rows)
    for r in plan_rows:
        st, e = r["status"], r["equipment_id"]
        if st == "executed" and r["job_type"] == "preventive":
            s["total_cost_manwon"] += c["preventive_cost"] + hours[e][0] * c["downtime_cost_per_hour"]
            s["preventive_count"] += 1
        elif st == "executed":
            s["total_cost_manwon"] += c["failure_repair_cost"] + hours[e][1] * c["downtime_cost_per_hour"]
        elif st == "ordered":
            s["total_cost_manwon"] += res["order_cost"]
            s["orders"] += 1
        elif st.startswith("waiting_"):
            s["total_cost_manwon"] += res["delay_cost_per_period"]
            s["repair_wait_periods"] += 1
            s["stockout_periods"] += st == "waiting_parts"
        elif st.startswith("deferred_"):
            s["deferred_jobs"] += 1
    # 부품 수지: 기간마다 시작 재고 + 입고 - 사용 = 끝 재고이고, 사용량의 합이 계획 로그와 같아야 한다.
    for r in resource_rows:
        assert int(r["parts_stock_start"]) + int(r["parts_arrived"]) - int(r["parts_used"]) == int(r["parts_stock_end"])
    assert sum(int(r["parts_used"]) for r in resource_rows) == sum(int(r["parts_used"]) for r in plan_rows)
    return s


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", choices=POLICIES, required=True)
    ap.add_argument("--scenario", choices=list(SCENARIOS), required=True)
    ap.add_argument("--disruptions", choices=("on", "off"), required=True)
    ap.add_argument("--priority", choices=PRIORITIES, default=PRIORITIES[0],
                    help="같은 기간에 자원을 두고 겹칠 때 먼저 처리할 작업. 기본값은 직접 정한 수리 먼저")
    ap.add_argument("--generated", type=Path, default=ROOT / "data" / "generated")
    ap.add_argument("--input", type=Path, default=ROOT / "data" / "input" / "equipment_predictions.csv")
    ap.add_argument("--out-dir", type=Path, help="로그 폴더. 없으면 제출 조건은 docs/logs/, 나머지는 docs/logs/plan_runs/ 아래")
    args = ap.parse_args()

    # 제출 로그는 채택 정책, 기준 시나리오, 돌발 상황 on 의 실행이다. 다른 조합은 덮어쓰지 않고 폴더를 따로 쓴다.
    submitted = (args.policy, args.scenario, args.disruptions) == ADOPTED and args.priority == PRIORITIES[0]
    out_dir = args.out_dir or (ROOT / "docs" / "logs" if submitted else
                               ROOT / "docs" / "logs" / "plan_runs" / (f"{args.policy}_{args.scenario}_{args.disruptions}"
                                + ("" if args.priority == PRIORITIES[0] else f"_{args.priority}")))
    data = load(args.generated, args.input)
    res = json.loads((args.generated / "resources.json").read_text(encoding="utf-8"))
    dis = {r["disruption_id"]: {"periods": int(r["periods"]), "value": int(r["value"])}
           for r in read_csv(args.generated / "disruptions.csv")}
    resource_rows, plan_rows, replan_rows, tot = simulate(data, res, dis, args.policy, args.scenario,
                                                           args.disruptions == "on", args.priority)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, columns, rows in (("resource_log.csv", RESOURCE_COLUMNS, resource_rows),
                                ("plan_log.csv", PLAN_COLUMNS, plan_rows),
                                ("replan_log.csv", REPLAN_COLUMNS, replan_rows)):
        with open(out_dir / name, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)

    print(f"policy={args.policy} scenario={args.scenario} disruptions={args.disruptions} priority={args.priority} "
          + " ".join(f"{k}={tot[k]}" for k in SUMMARY_KEYS))
    again = recompute(out_dir, args.generated, args.policy)
    for k in SUMMARY_KEYS:
        if k != "failures" and again[k] != tot[k]:
            sys.exit(f"[Fail] 요약 줄과 로그의 {k} 가 다르다: {tot[k]} != {again[k]}")
    shown = out_dir.relative_to(ROOT) if out_dir.is_relative_to(ROOT) else out_dir  # --out-dir 이 저장소 밖일 수 있다
    print(f"[Pass] log={shown.as_posix()} 요약 줄과 로그에서 다시 센 값 일치")


if __name__ == "__main__":
    main()
