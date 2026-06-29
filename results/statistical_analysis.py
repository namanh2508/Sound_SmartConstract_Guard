"""
statistical_analysis.py
========================
Kiểm định thống kê và vẽ biểu đồ cho cả 3 RQ.

  RQ1: Bootstrap 95% CI cho ratio gas/lower_bound.
  RQ2: Wilcoxon signed-rank test overhead BudgetGuard vs FixedThreshold.
       Vẽ đường cong Pareto (đúng đắn × overhead).
  RQ3: Tỉ lệ bypass + CI.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import seaborn as sns
from scipy import stats

ROOT = Path(__file__).parent.parent
RESULTS = ROOT / "results"
PLOTS   = ROOT / "plots"
PLOTS.mkdir(exist_ok=True)

# ── Tiện ích bootstrap ────────────────────────────────────────────────────────

def bootstrap_ci(
    data: np.ndarray,
    stat_fn=np.mean,
    n: int = 10_000,
    ci: float = 0.95,
    seed: int = 42,
) -> tuple[float, float, float]:
    """Trả về (point_estimate, lower, upper)."""
    rng = np.random.default_rng(seed)
    bootstraps = [
        stat_fn(rng.choice(data, size=len(data), replace=True))
        for _ in range(n)
    ]
    lo = np.percentile(bootstraps, (1 - ci) / 2 * 100)
    hi = np.percentile(bootstraps, (1 + ci) / 2 * 100)
    return float(stat_fn(data)), float(lo), float(hi)


# ── RQ1: Gas ratio analysis ───────────────────────────────────────────────────

def analyze_rq1() -> None:
    csv_path = RESULTS / "rq1" / "gas_vs_lower_bound.csv"
    if not csv_path.exists():
        print("⚠ RQ1 CSV chưa có — chạy gas_measurer.py trước")
        return

    df = pd.read_csv(csv_path)
    ratios = df["ratio"].to_numpy()

    mean, lo, hi = bootstrap_ci(ratios)
    print(f"\n=== RQ1: Gas ratio ===")
    print(f"  Mean ratio:  {mean:.4f}")
    print(f"  95% CI:      [{lo:.4f}, {hi:.4f}]")
    print(f"  Min:         {ratios.min():.4f}")
    print(f"  Max:         {ratios.max():.4f}")

    # Histogram
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(ratios, bins=20, color="#4C72B0", edgecolor="white", alpha=0.85)
    ax.axvline(mean, color="red", linewidth=1.5, label=f"mean={mean:.3f}")
    ax.axvline(lo,   color="red", linewidth=1,   linestyle="--", alpha=0.6, label=f"95% CI")
    ax.axvline(hi,   color="red", linewidth=1,   linestyle="--", alpha=0.6)
    ax.set_xlabel("gas_used / lower_bound")
    ax.set_ylabel("Số lượng")
    ax.set_title("RQ1: Phân phối tỉ lệ gas đo / cận dưới")
    ax.legend()
    plt.tight_layout()
    fig.savefig(PLOTS / "rq1_gas_ratio.png", dpi=150)
    print(f"  ✓ Plot: plots/rq1_gas_ratio.png")
    plt.close()


# ── RQ2: Pareto + Wilcoxon ────────────────────────────────────────────────────

def analyze_rq2() -> None:
    csv_path = RESULTS / "rq2" / "pareto_overhead.csv"
    sweep_paths = list((RESULTS / "rq2").glob("budget_sweep_*.json"))

    if not sweep_paths and not csv_path.exists():
        print("⚠ RQ2 data chưa có — chạy budget_selector.py và gas_measurer.py trước")
        _plot_rq2_synthetic()
        return

    print(f"\n=== RQ2: Pareto Analysis ===")

    # Load từ budget_sweep JSON nếu có
    if sweep_paths:
        records = []
        for p in sweep_paths:
            contract_id = p.stem.replace("budget_sweep_", "")
            with open(p) as f:
                rows = json.load(f)
            for r in rows:
                records.append({
                    "contract_id":     contract_id,
                    "budget":          r["budget"],
                    "total_weight":    r["total_weight"],
                    "lower_bound_gas": r["lower_bound_gas"],
                    "n_slots":         r["union_read_set_size"],
                    "utilization":     r["budget_utilization"],
                })
        df = pd.DataFrame(records)

        # Wilcoxon: overhead BudgetGuard (lb_gas) vs max lb (FixedThreshold)
        max_lb = df.groupby("contract_id")["lower_bound_gas"].max()
        for cid, group in df.groupby("contract_id"):
            overheads_budget = group["lower_bound_gas"].to_numpy()
            overhead_fixed = np.full(len(overheads_budget), max_lb[cid])
            stat, p = stats.wilcoxon(overheads_budget, overhead_fixed, alternative="less")
            print(f"  [{cid}] Wilcoxon overhead_budget < overhead_fixed: "
                  f"stat={stat:.2f}, p={p:.4f} {'✓ sig' if p < 0.05 else '✗ not sig'}")

        # Pareto plot
        _plot_pareto(df)
    else:
        _plot_rq2_synthetic()


def _plot_pareto(df: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(8, 5))
    for cid, group in df.groupby("contract_id"):
        group_sorted = group.sort_values("lower_bound_gas")
        ax.plot(group_sorted["lower_bound_gas"], group_sorted["total_weight"],
                marker="o", label=cid)

    ax.set_xlabel("Gas overhead (lower bound)")
    ax.set_ylabel("Total protection weight")
    ax.set_title("RQ2: Pareto frontier — Đúng đắn × Overhead")
    ax.legend()
    plt.tight_layout()
    fig.savefig(PLOTS / "rq2_pareto_curve.png", dpi=150)
    print("  ✓ Plot: plots/rq2_pareto_curve.png")
    plt.close()


def _plot_rq2_synthetic() -> None:
    """Vẽ đường cong Pareto với số tổng hợp để kiểm tra pipeline."""
    budgets = [5000, 10000, 20000, 50000, 100000]
    weights = [0.5, 1.3, 2.1, 2.8, 3.0]
    gas_lbs = [4200, 8400, 16800, 42000, 63000]

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(gas_lbs, weights, marker="o", color="#4C72B0", label="BudgetGuard (synthetic)")
    ax.axhline(weights[-1], color="gray", linestyle="--", label="FixedThreshold")
    ax.set_xlabel("Gas overhead (lower bound)")
    ax.set_ylabel("Total protection weight")
    ax.set_title("RQ2: Pareto frontier (SYNTHETIC — thay bằng số thực)")
    ax.legend()
    plt.tight_layout()
    fig.savefig(PLOTS / "rq2_pareto_curve.png", dpi=150)
    print("  ✓ Plot (synthetic): plots/rq2_pareto_curve.png")
    plt.close()


# ── RQ3: Bypass rate ──────────────────────────────────────────────────────────

def analyze_rq3() -> None:
    csv_path = RESULTS / "rq3" / "bypass_attempts.csv"
    if not csv_path.exists():
        print("⚠ RQ3 CSV chưa có — chạy adversarial_search.py trước")
        return

    df = pd.read_csv(csv_path)
    is_bypass = df["is_bypass"].to_numpy().astype(float)

    rate, lo, hi = bootstrap_ci(is_bypass, stat_fn=np.mean)
    bypass_total = int(is_bypass.sum())
    total = len(is_bypass)

    print(f"\n=== RQ3: Bypass Rate ===")
    print(f"  Bypass count: {bypass_total}/{total}")
    print(f"  Bypass rate:  {rate:.4%}")
    print(f"  95% CI:       [{lo:.4%}, {hi:.4%}]")
    print(f"  Kết luận:     {'✗ Có bypass!' if bypass_total > 0 else '✓ Không có bypass'}")

    # Bar chart per seed
    seed_stats = df.groupby("seed")["is_bypass"].mean().reset_index()
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(seed_stats["seed"].astype(str), seed_stats["is_bypass"],
           color="#DD8452", edgecolor="white")
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.set_xlabel("Seed")
    ax.set_ylabel("Bypass rate")
    ax.set_title("RQ3: Tỉ lệ bypass theo seed")
    plt.tight_layout()
    fig.savefig(PLOTS / "rq3_bypass_rate.png", dpi=150)
    print(f"  ✓ Plot: plots/rq3_bypass_rate.png")
    plt.close()


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    analyze_rq1()
    analyze_rq2()
    analyze_rq3()
    print("\n✓ Phân tích hoàn tất. Xem thư mục plots/")


if __name__ == "__main__":
    main()
