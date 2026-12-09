"""비용 조건별 정책 비교 그래프 4개를 docs/figures/ 에 만든다. 값은 docs/logs/c.log 와 docs/logs/cost_options/c_*.log 출력 줄에서 읽는다.

사용: python3 module2_policy/plot_policy_costs.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # 화면 없이 파일로만 저장
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "docs" / "logs"
OUT = ROOT / "docs" / "figures"
# 값(만원) -> 로그 파일. 200과 10은 옵션 없이 실행한 기본값이다.
REPAIR = {50: "cost_options/c_repair50", 100: "cost_options/c_repair100", 200: "c",
          300: "cost_options/c_repair300", 400: "cost_options/c_repair400"}
DOWN = {1: "cost_options/c_down1", 5: "cost_options/c_down5", 10: "c",
        15: "cost_options/c_down15", 20: "cost_options/c_down20"}
# shortcut: Malgun Gothic 은 Windows 글꼴이다. 다른 OS 에서는 한글이 깨지므로 그 OS 의 한글 글꼴로 바꾼다.
plt.rcParams.update({"font.family": "Malgun Gothic", "axes.unicode_minus": False, "font.size": 8})


# 그림이 달라도 같은 대상은 같은 색으로 그린다. condition_based 는 시나리오로 구분한다.
COLORS = {"reactive": "#1f77b4", "periodic": "#ff7f0e",
          "기준": "#2ca02c", "과대예측": "#d62728", "과소예측": "#9467bd"}


COLORS_SCENARIOS = ("기준", "과대예측", "과소예측")


def read(name):
    """로그 한 파일에서 {(시나리오, 정책): 총비용} 을 읽는다."""
    out = {}
    for line in (LOGS / f"{name}.log").read_text(encoding="utf-8").splitlines():
        if line.startswith("scenario="):
            kv = dict(x.split("=") for x in line.split())
            out[(kv["scenario"], kv["policy"])] = int(kv["total_cost_manwon"])
    return out


def draw(path, xs, series, xlabel, ylabel, title):
    fig, ax = plt.subplots(figsize=(4.2, 3.6), dpi=150)
    for label, (ys, color) in series.items():  # series: 선 이름 -> (값 목록, COLORS 의 키)
        ax.plot(xs, ys, marker="o", markersize=4, linewidth=1.3, color=COLORS[color], label=label)
    ax.set(xlabel=xlabel, ylabel=ylabel, title=title, xticks=xs)
    ax.grid(alpha=0.3)
    # 범례는 선과 겹치지 않도록 그래프 아래에 둔다.
    ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2)
    fig.tight_layout()
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / path)
    plt.close(fig)


def main():
    for tag, conds, xlabel in (("repair", REPAIR, "고장 수리비(만원)"), ("down", DOWN, "시간당 정지 비용(만원)")):
        xs = list(conds)
        data = [read(conds[x]) for x in xs]
        total = {"reactive": ([d[("기준", "reactive")] for d in data], "reactive"),
                 "periodic": ([d[("기준", "periodic")] for d in data], "periodic")}
        for sc in COLORS_SCENARIOS:
            total[f"condition_based({sc})"] = ([d[(sc, "condition_based")] for d in data], sc)
        draw(f"total_{tag}.png", xs, total, xlabel, "총비용(만원)", "정책별 총비용")
        gap = {"reactive - periodic": ([d[("기준", "reactive")] - d[("기준", "periodic")] for d in data],
                                       "reactive")}
        for sc in COLORS_SCENARIOS:
            gap[f"condition_based - periodic({sc})"] = (
                [d[(sc, "condition_based")] - d[(sc, "periodic")] for d in data], sc)
        draw(f"gap_{tag}.png", xs, gap, xlabel, "격차(만원)", "정책 간 총비용 격차")


if __name__ == "__main__":
    main()
