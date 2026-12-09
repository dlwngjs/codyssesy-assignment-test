"""세 정비 정책(reactive, periodic, condition_based)을 같은 이벤트 시퀀스에서 비교한다.

규칙은 시뮬레이션_기준값.md 의 1~4절을 따른다. 시나리오마다 정책별 요약 한 줄을 출력하고, 결정마다 한 행을
정책 로그 CSV 에 남긴다. 출력 줄의 합계는 저장한 로그를 다시 읽어 센 합계와 대조한다.

사용: python3 module2_policy/compare_policies.py --scenario all
      python3 module2_policy/compare_policies.py --tune-seed 20260101 20260811 20040105 20220911 20261231
                                                       (seed 5개 평균으로 age_limit, rul_limit 후보 실행)
"""
import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

# 저장소 루트. 이 파일이 module2_policy/ 안에 있으므로 부모의 부모가 루트이다.
ROOT = Path(__file__).resolve().parent.parent
POLICIES = ("reactive", "periodic", "condition_based")
# 시나리오 이름 -> 정책이 "예측 남은 수명"으로 읽을 예측 기록의 열.
# 기준은 예측값 그대로, 과대예측은 상한(rul_high), 과소예측은 하한(rul_low)을 쓴다.
SCENARIOS = {"기준": "predicted_rul", "과대예측": "rul_high", "과소예측": "rul_low"}
PERIODS = 60  # 시뮬레이션 길이(기간 수). 한 기간 = cycles_per_period(8) 운전 주기
# 정책 로그 CSV 의 열 순서. 결정(점검, 정비, 수리, 보류)마다 한 행을 남긴다.
LOG_COLUMNS = ["scenario", "policy", "period", "equipment_id", "life_index", "unit", "age_before",
               "predicted_rul", "fail_prob", "action", "reason", "cost_type", "cost_manwon",
               "downtime_hours", "preventive_budget_remaining_manwon", "true_remaining_cycles"]
# 정책마다 출력하는 요약 값의 키와 순서. 로그를 다시 읽어 센 값과 대조할 때도 같은 키를 쓴다.
#   total_cost_manwon: 점검, 예방정비, 수리, 정지 손실을 모두 더한 총비용(만원)
#   failures: 고장 수리 횟수 / downtime_hours: 정비와 수리로 설비가 멈춘 시간 합계
#   preventive_count: 예방정비 횟수 / inspection_count: 점검 횟수(condition_based만 발생)
#   wasted_cycles: 예방정비로 버린 남은 수명(운전 주기) 합계 / deferred_by_budget: 예산 부족으로 보류한 횟수
SUMMARY_KEYS = ["total_cost_manwon", "failures", "downtime_hours", "preventive_count",
                "inspection_count", "wasted_cycles", "deferred_by_budget"]
# 설정용 seed 5개의 평균 비용에서 docs/DECISION_REPORT.md 3절의 규칙으로 고른 값(docs/logs/tuning_results.csv)
AGE_LIMIT = 112
RUL_LIMIT = 32
# 정책별로 기준값을 고를 때 시험할 후보 값. 정책 하나에 기준값 하나가 대응한다.
TUNING = {"periodic": ("age_limit", (48, 64, 80, 96, 112, 128, 144)),
          "condition_based": ("rul_limit", (16, 24, 32, 40, 48, 64, 80))}


def load(gen_dir, predictions_path):
    """생성 파일과 예측 기록을 읽는다. 예측은 (unit, cycle)로 찾고, 수명 끝은 cycle+true_rul 이다."""
    # costs: 비용 구조 딕셔너리 (cycles_per_period, preventive_cost, preventive_budget 등)
    costs = json.loads((gen_dir / "costs.json").read_text(encoding="utf-8"))
    # hours: 설비 번호 -> (예방정비 시간, 고장 수리 시간). 예: "E1" -> (2, 8)
    with open(gen_dir / "equipment.csv", encoding="utf-8", newline="") as f:
        hours = {r["equipment_id"]: (int(r["maintenance_hours"]), int(r["repair_hours"]))
                 for r in csv.DictReader(f)}
    # lives: (설비 번호, 몇 번째 수명) -> 그 수명에 쓰는 베어링 이름. 예: ("E1", 3) -> "Bearing2_4"
    lives = {}
    with open(gen_dir / "lives.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            lives[(r["equipment_id"], int(r["life_index"]))] = r["unit"]
    # pred: (베어링, cycle) -> 그 시점의 예측 행. 정책이 "현재 나이의 예측"을 찾을 때 쓴다.
    # end: 베어링 -> 수명의 마지막 cycle. cycle 과 true_rul 의 합은 베어링 안에서 같으므로
    #      행을 읽을 때마다 같은 값으로 덮어써도 결과가 같다. 고장 시점 판단에 쓴다.
    pred, end = {}, {}
    # utf-8-sig: 파일 맨 앞에 BOM 이 있어도 첫 열 이름이 깨지지 않게 읽는다.
    with open(predictions_path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            c, t = int(r["cycle"]), int(r["true_rul"])
            pred[(r["unit"], c)] = {"predicted_rul": float(r["predicted_rul"]),
                                    "rul_low": float(r["rul_low"]), "rul_high": float(r["rul_high"]),
                                    "fail_prob": float(r["fail_prob"]), "true_rul": t}
            end[r["unit"]] = c + t
    return {"costs": costs, "hours": hours, "lives": lives, "pred": pred, "end": end}


def num(x):
    """로그에 쓸 숫자 문자열. 값이 없으면 빈 칸, 있으면 불필요한 소수점 0 을 뺀다(40.0 -> 40)."""
    return "" if x is None else f"{x:g}"


def simulate(data, policy, scenario, age_limit=AGE_LIMIT, rul_limit=RUL_LIMIT,
             repair_cost=None, down_cost=None):
    """정책 하나를 한 시나리오에서 60기간 실행한다. (로그 행 목록, 실행 중 센 요약)을 돌려준다."""
    c = data["costs"]
    step = c["cycles_per_period"]  # 한 기간에 설비 나이가 늘어나는 운전 주기 수(8)
    # 비용 옵션(--failure-repair-cost 등)이 없으면 costs.json 의 값을 쓴다. 민감도 분석용 인자이다.
    repair_cost = c["failure_repair_cost"] if repair_cost is None else repair_cost
    down_cost = c["downtime_cost_per_hour"] if down_cost is None else down_cost
    ids = sorted(data["hours"])  # ["E1", ..., "E5"]. 정렬해 두면 실행할 때마다 처리 순서가 같다.
    life = dict.fromkeys(ids, 1)  # 설비별 현재 몇 번째 수명(베어링)을 쓰는지. 1에서 시작
    age = dict.fromkeys(ids, 0)   # 설비별 현재 베어링이 지나온 운전 주기 수. 교체 직후 0
    budget = c["preventive_budget"]  # 남은 예방정비 예산. 예방정비를 할 때만 줄어든다.
    # rows: 정책 로그에 남길 행 목록 / tot: 요약 값 누적(SUMMARY_KEYS 를 모두 0으로 시작)
    rows, tot = [], dict.fromkeys(SUMMARY_KEYS, 0)

    def log(period, e, action, reason, cost_type, cost, hours, p=None, true_rem=None):
        """결정 하나를 로그 행으로 남기고, 같은 값을 요약(tot)에도 더한다.

        action: inspect(점검) / preventive_maintenance(예방정비) / repair(고장 수리) / defer(보류)
        p: 정책이 본 예측 행(없으면 None). true_rem: 그 시점의 실제 남은 수명(운전 주기).
        life[e], age[e], budget 은 호출한 시점의 값이 그대로 기록된다. 그래서 age_before 는
        교체나 증가가 일어나기 전의 나이이다.
        """
        rows.append({"scenario": scenario, "policy": policy, "period": period, "equipment_id": e,
                     "life_index": life[e], "unit": data["lives"][(e, life[e])], "age_before": age[e],
                     "predicted_rul": num(p["value"] if p else None),
                     "fail_prob": num(p["fail_prob"] if p else None), "action": action,
                     "reason": reason, "cost_type": cost_type, "cost_manwon": cost,
                     "downtime_hours": hours, "preventive_budget_remaining_manwon": budget,
                     "true_remaining_cycles": num(true_rem)})
        # 요약 값 누적: 비용과 정지 시간은 모든 행에서 더하고, 횟수는 action 에 맞는 키에 1을 더한다.
        tot["total_cost_manwon"] += cost
        tot["downtime_hours"] += hours
        tot[{"repair": "failures", "preventive_maintenance": "preventive_count",
             "inspect": "inspection_count", "defer": "deferred_by_budget"}[action]] += 1
        if action == "preventive_maintenance":
            # 예방정비로 교체한 베어링이 아직 더 쓸 수 있었던 운전 주기. 클수록 일찍 교체한 것이다.
            tot["wasted_cycles"] += true_rem

    def seen(e):
        """설비의 현재 나이와 같은 cycle 의 예측 행. 나이 0 이면 행이 없다."""
        # 입력 기록은 cycle 1부터 있어서 교체 직후(나이 0)에는 찾을 수 없고 None 이 된다.
        r = data["pred"].get((data["lives"][(e, life[e])], age[e]))
        # value: 시나리오가 정한 열(predicted_rul, rul_high, rul_low)의 값. 정책은 이 값만 읽는다.
        return None if r is None else {**r, "value": r[SCENARIOS[scenario]]}

    for period in range(1, PERIODS + 1):
        # ---- 1단계: 기간 시작에 정책이 예방정비 후보를 정한다 ----
        # 각 원소는 (정렬 키, 설비 번호). 튜플 비교에서 작은 키가 우선이므로
        # 큰 값을 먼저 하고 싶은 항목은 부호를 바꿔(-) 넣는다. 마지막 항목 e 는 동점일 때 번호 순이다.
        candidates = []
        for e in ids:
            r = seen(e)
            if policy == "condition_based":
                # 매 기간 5대를 모두 점검한다(점검비 발생). 나이 0 이면 예측이 없어 점검비만 낸다.
                # r and r["true_rul"]: r 이 None 이면 None, 아니면 실제 남은 수명(로그용)
                log(period, e, "inspect", "age_zero" if r is None else "rul_check", "inspection",
                    c["inspection_cost"], 0, r, r and r["true_rul"])
                # 예측 남은 수명이 rul_limit 이하이면 후보. 고장 확률이 큰 순, 같으면 예측 수명이 작은 순
                if r and r["value"] <= rul_limit:
                    candidates.append(((-r["fail_prob"], r["value"], e), e))
            elif policy == "periodic" and age[e] >= age_limit:
                # periodic 은 예측을 보지 않고 나이만 본다. 나이가 큰 설비가 우선
                candidates.append(((-age[e], e), e))
            # reactive 는 후보를 만들지 않는다. 고장이 난 뒤에만 수리한다.

        # ---- 2단계: 후보 중 우선순위 1위 한 대만 예방정비한다(기간당 최대 1대) ----
        done = None  # 이 기간에 예방정비한 설비. 없으면 None
        if candidates:
            e = min(candidates)[1]  # 정렬 키가 가장 작은 후보의 설비 번호
            r = seen(e)
            if budget < c["preventive_cost"]:
                # 예산이 부족하면 실행하지 않고 보류 행만 남긴다. 나머지 후보는 로그에 남기지 않는다.
                log(period, e, "defer", "budget", "none", 0, 0)
            else:
                h = data["hours"][e][0]  # 이 설비의 예방정비 시간
                budget -= c["preventive_cost"]  # 예산에서는 정비비만 차감(정지 손실과 점검비는 제외)
                shown = r if policy == "condition_based" else None  # 다른 정책은 예측을 보지 않는다
                # 비용 = 정비비 + 정지 시간 x 시간당 정지 비용. true_rem 은 버린 남은 수명(wasted_cycles)
                log(period, e, "preventive_maintenance", "rul_limit" if shown else "age_limit",
                    "preventive", c["preventive_cost"] + h * down_cost, h, shown, r["true_rul"])
                done = e

        # ---- 3단계: 기간이 끝나며 설비마다 상태를 갱신한다 ----
        for e in ids:
            if e == done:
                # 예방정비한 설비: 다음 수명(새 베어링)으로 바꾸고 나이를 0으로 되돌린다.
                life[e] += 1
                age[e] = 0
            elif age[e] + step >= data["end"][data["lives"][(e, life[e])]]:
                # 정비하지 않았고 이번 기간에 나이가 수명의 끝에 닿으면 고장. 같은 기간에 즉시 수리한다.
                h = data["hours"][e][1]  # 이 설비의 고장 수리 시간
                r = seen(e)
                log(period, e, "repair", "failure", "repair", repair_cost + h * down_cost, h,
                    r if policy == "condition_based" else None, r and r["true_rul"])
                life[e] += 1
                age[e] = 0
            else:
                # 아무 일도 없으면 한 기간만큼 나이가 늘어난다.
                age[e] += step
    return rows, tot


def line(scenario, policy, s):
    """요약 값을 `scenario=... policy=... key=value ...` 한 줄 문자열로 만든다(c.log 의 한 줄)."""
    return f"scenario={scenario} policy={policy} " + " ".join(f"{k}={s[k]}" for k in SUMMARY_KEYS)


def sums_from_log(path):
    """저장한 로그 CSV 에서 (scenario, policy)별 요약 값을 센다. 출력 줄과 대조하는 데 쓴다."""
    # simulate 의 log 함수와 같은 규칙을 파일 기준으로 다시 적용한다. 두 계산이 같으면 로그가 정확하다.
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            s = out.setdefault((r["scenario"], r["policy"]), dict.fromkeys(SUMMARY_KEYS, 0))
            s["total_cost_manwon"] += int(r["cost_manwon"])
            s["downtime_hours"] += int(r["downtime_hours"])
            key = {"repair": "failures", "preventive_maintenance": "preventive_count",
                   "inspect": "inspection_count", "defer": "deferred_by_budget"}[r["action"]]
            s[key] += 1
            if r["action"] == "preventive_maintenance":
                s["wasted_cycles"] += int(r["true_remaining_cycles"])
    return out


def tune(seeds, predictions_path, out_path):
    """설정용 seed 여러 개의 시퀀스를 data/tuning/ 에 만들고, 기준 시나리오의 평균 비용으로 값을 고른다."""
    # 1) seed 마다 시퀀스 파일을 data/tuning/seed_<seed>/ 에 만든다. data/generated/ 는 건드리지 않는다.
    datas = {}
    for seed in seeds:
        gen = ROOT / "data" / "tuning" / f"seed_{seed}"
        subprocess.run([sys.executable, str(ROOT / "module1_data" / "build_inputs.py"), "--seed", str(seed),
                        "--equipment", "5", "--periods", "60", "--out", str(gen)],
                       check=True, stdout=subprocess.DEVNULL)
        datas[seed] = load(gen, predictions_path)
    table = []  # tuning_results.csv 에 저장할 행: seed 별 결과 + seed=mean 평균 행
    # 2) 정책별로 후보 값을 하나씩 바꿔 가며 seed 마다 기준 시나리오에서 실행한다.
    for policy, (name, values) in TUNING.items():
        per_seed = []  # 이 정책의 seed 별 결과 행(후보 x seed)
        means = []
        for v in values:
            sums = dict.fromkeys(SUMMARY_KEYS, 0)  # 후보 v 의 seed 합계. 평균은 이 합계를 seed 수로 나눈 값
            for seed in seeds:
                # 시험 중인 기준값(name)만 후보 v 로 바꾸고 다른 기준값은 현재 상수를 쓴다.
                limits = {"age_limit": AGE_LIMIT, "rul_limit": RUL_LIMIT, name: v}
                _, s = simulate(datas[seed], policy, "기준", **limits)
                per_seed.append({"seed": seed, "policy": policy, "limit_name": name, "limit_value": v,
                                 **s, "selected": "", "regret_manwon": "", "max_regret_manwon": ""})
                for k in SUMMARY_KEYS:
                    sums[k] += s[k]
            means.append({"seed": "mean", "policy": policy, "limit_name": name, "limit_value": v,
                          **{k: sums[k] / len(seeds) for k in SUMMARY_KEYS}, "selected": "",
                          "regret_manwon": "", "max_regret_manwon": ""})
        # 보조 지표(선택에는 쓰지 않는다): 후회 = 그 seed 에서 가장 낮은 총비용 후보와의 비용 차이.
        # seed 행에는 그 seed 의 후회, 평균 행에는 후회의 평균과 최댓값을 적는다.
        best_cost = {sd: min(r["total_cost_manwon"] for r in per_seed if r["seed"] == sd) for sd in seeds}
        for r in per_seed:
            r["regret_manwon"] = r["total_cost_manwon"] - best_cost[r["seed"]]
        for m in means:
            rg = [r["regret_manwon"] for r in per_seed if r["limit_value"] == m["limit_value"]]
            m["regret_manwon"], m["max_regret_manwon"] = sum(rg) / len(rg), max(rg)
        # 3) 선택 규칙: 평균 총비용이 가장 작은 후보, 같으면 평균 고장이 적은 후보, 그래도 같으면 값이 작은 후보
        best = min(means, key=lambda r: (r["total_cost_manwon"], r["failures"], r["limit_value"]))
        best["selected"] = "yes"
        table += per_seed + means
        print(f"{name}={best['limit_value']} mean_total_cost_manwon={best['total_cost_manwon']:g} "
              f"mean_failures={best['failures']:g} seeds={len(seeds)}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(table)


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # Windows 콘솔에서도 한글 출력이 깨지지 않게 한다.
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", choices=list(SCENARIOS) + ["all"])
    ap.add_argument("--failure-repair-cost", type=int, help="고장 수리비(만원)")
    ap.add_argument("--downtime-cost-per-hour", type=int, help="시간당 정지 비용(만원)")
    ap.add_argument("--age-limit", type=int, help="periodic 의 age_limit. 없으면 상수 AGE_LIMIT 을 쓴다")
    ap.add_argument("--rul-limit", type=int, help="condition_based 의 rul_limit. 없으면 상수 RUL_LIMIT 을 쓴다")
    ap.add_argument("--tune-seed", type=int, nargs="+",
                    help="설정용 seed 목록(공백으로 구분). 주면 기준값 후보만 실행한다")
    ap.add_argument("--generated", type=Path, default=ROOT / "data" / "generated")
    ap.add_argument("--input", type=Path, default=ROOT / "data" / "input" / "equipment_predictions.csv")
    ap.add_argument("--log", type=Path, help="정책 로그 경로. 없으면 아래 규칙으로 정한다")
    args = ap.parse_args()

    # --tune-seed 가 있으면 기준값 후보 실행만 하고 끝낸다(정책 비교는 하지 않는다).
    if args.tune_seed is not None:
        return tune(args.tune_seed, args.input, ROOT / "docs" / "logs" / "tuning_results.csv")
    if args.scenario is None:
        ap.error("--scenario 또는 --tune-seed 가 필요하다")

    # 제출 로그는 옵션 없이 --scenario all 로 실행한 policy_log.csv 이다. 다른 조건은 덮어쓰지 않는다.
    name = "policy_log"
    if args.scenario != "all":
        name += f"_{args.scenario}"
    if args.failure_repair_cost is not None:
        name += f"_repair{args.failure_repair_cost}"
    if args.downtime_cost_per_hour is not None:
        name += f"_down{args.downtime_cost_per_hour}"
    if args.age_limit is not None:
        name += f"_age{args.age_limit}"
    if args.rul_limit is not None:
        name += f"_rul{args.rul_limit}"
    # 기준값을 바꾼 실행은 limit_neighbors/, 비용 옵션 실행은 cost_options/ 에 모은다. 그 밖에는 docs/logs/ 이다.
    folder = ("limit_neighbors" if args.age_limit is not None or args.rul_limit is not None
              else "cost_options" if args.failure_repair_cost is not None or args.downtime_cost_per_hour is not None
              else "")
    log_path = args.log or ROOT / "docs" / "logs" / folder / f"{name}.csv"

    data = load(args.generated, args.input)
    scenarios = list(SCENARIOS) if args.scenario == "all" else [args.scenario]
    # rows: 모든 (시나리오, 정책) 실행의 로그 행 / totals: (시나리오, 정책) -> 요약 값
    rows, totals = [], {}
    for sc in scenarios:  # 시나리오 3개 x 정책 3개 = 9번 실행(all 일 때)
        for pol in POLICIES:
            r, totals[(sc, pol)] = simulate(
                data, pol, sc, age_limit=AGE_LIMIT if args.age_limit is None else args.age_limit,
                rul_limit=RUL_LIMIT if args.rul_limit is None else args.rul_limit,
                repair_cost=args.failure_repair_cost, down_cost=args.downtime_cost_per_hour)
            rows += r
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LOG_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    # 저장한 로그를 다시 읽어 센 합계와 실행 중 센 합계를 대조한다. 하나라도 다르면 실패로 종료한다.
    from_log = sums_from_log(log_path)
    for key, s in totals.items():
        print(line(*key, s))
        if from_log[key] != s:
            sys.exit(f"[Fail] 출력 줄과 로그의 합계가 다르다: {key} {s} != {from_log[key]}")
    print(f"[Pass] log={log_path.relative_to(ROOT).as_posix()} rows={len(rows)} 출력 줄과 로그의 합계 일치")


if __name__ == "__main__":
    main()
