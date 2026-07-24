"""
budget_selector.py
==================
Algorithm 1: Bộ chọn tập bất biến tối đa theo ngân sách B.

Bài toán:
  Cho tập bất biến Φ = {phi_1, ..., phi_n}, mỗi phi_j có:
    - read_set R_j ⊆ Slots
    - protection_weight w_j ∈ ℝ≥0

  Hàm chi phí: cost(S) = C_R * |⋃_{j∈S} R_j|   (số slot phân biệt × C_R)

  Mục tiêu: S* = argmax_{S ⊆ Φ, cost(S) ≤ B} Σ_{j∈S} w_j

Thuật toán: Greedy xấp xỉ theo tỉ số w_j / |R_j \ R_current|
  (phủ ngân sách → ratio const approximation)

Đầu ra:
  - Tập S* các bất biến được chọn
  - Union read set R(S*)
  - Cận dưới gas: C_R * |R(S*)|
  - File JSON kết quả cho từng giá trị B
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent.parent
GUARDS_CONFIG = ROOT / "config" / "guards.json"
EXPERIMENT_CONFIG = ROOT / "config" / "experiment.json"
RESULTS_DIR = ROOT / "results" / "rq2"

C_R = 2100  # cost per cold SLOAD (EIP-2929)


# ── Data model ────────────────────────────────────────────────────────────────

@dataclass
class Invariant:
    id: str
    label: str
    read_set: set[str]
    weight: float


@dataclass
class SelectionResult:
    budget: int
    selected: list[str]           # ids của bất biến được chọn
    union_read_set: set[str]
    total_weight: float
    lower_bound_gas: int
    cost_per_read: int = C_R

    def to_dict(self) -> dict[str, Any]:
        return {
            "budget": self.budget,
            "selected_invariants": self.selected,
            "union_read_set": sorted(self.union_read_set),
            "union_read_set_size": len(self.union_read_set),
            "total_weight": self.total_weight,
            "lower_bound_gas": self.lower_bound_gas,
            "cost_per_read": self.cost_per_read,
            "budget_utilization": self.lower_bound_gas / self.budget if self.budget > 0 else 0.0,
        }


# ── Algorithm 1 ───────────────────────────────────────────────────────────────

def greedy_budget_selector(
    invariants: list[Invariant],
    budget: int,
    cost_per_read: int = C_R,
) -> SelectionResult:
    """
    Greedy bộ chọn theo ngân sách.

    Mỗi bước chọn bất biến phi_j chưa chọn có tỉ số:
        ratio_j = w_j / max(|R_j \ R_current|, 1)
    cao nhất, miễn là cost(S_current ∪ {phi_j}) ≤ budget.

    Trả về SelectionResult.
    """
    selected: list[Invariant] = []
    union_rs: set[str] = set()
    remaining = list(invariants)

    while remaining:
        # Tính marginal gain và cost cho từng ứng viên
        best: Invariant | None = None
        best_ratio = -1.0

        for phi in remaining:
            marginal_slots = phi.read_set - union_rs
            new_cost = cost_per_read * (len(union_rs) + len(marginal_slots))

            if new_cost > budget:
                continue  # vượt ngân sách → bỏ qua

            marginal_denom = max(len(marginal_slots), 1)
            ratio = phi.weight / marginal_denom

            if ratio > best_ratio:
                best_ratio = ratio
                best = phi

        if best is None:
            break  # không còn ứng viên nào vừa ngân sách

        selected.append(best)
        union_rs |= best.read_set
        remaining.remove(best)

    total_weight = sum(phi.weight for phi in selected)
    lb_gas = cost_per_read * len(union_rs)

    return SelectionResult(
        budget=budget,
        selected=[phi.id for phi in selected],
        union_read_set=union_rs,
        total_weight=total_weight,
        lower_bound_gas=lb_gas,
        cost_per_read=cost_per_read,
    )


# ── Sweep nhiều mức B ─────────────────────────────────────────────────────────

def sweep_budgets(
    invariants: list[Invariant],
    budgets: list[int],
    cost_per_read: int = C_R,
) -> list[SelectionResult]:
    """Chạy bộ chọn cho nhiều mức ngân sách B."""
    results = []
    for B in budgets:
        r = greedy_budget_selector(invariants, B, cost_per_read)
        results.append(r)
        utilization = r.lower_bound_gas / B if B > 0 else 0.0
        print(f"  B={B:>8,}: chọn {len(r.selected)} bất biến, "
              f"weight={r.total_weight:.2f}, "
              f"lb_gas={r.lower_bound_gas:,}, "
              f"util={utilization:.1%}")
    return results


# ── Load config ───────────────────────────────────────────────────────────────

def load_invariants(guards_json: Path, contract_id: str | None) -> list[Invariant]:
    with open(guards_json) as f:
        cfg = json.load(f)

    contracts = cfg.get("contracts", [])
    if not contracts:
        raise ValueError("guards.json không chứa contract nào")

    resolved_contract_id = contract_id or contracts[0]["id"]

    for contract in contracts:
        if contract["id"] == resolved_contract_id:
            return [
                Invariant(
                    id=inv["id"],
                    label=inv["label"],
                    read_set=set(inv["read_set"]),
                    weight=inv["protection_weight"],
                )
                for inv in contract["invariants"]
            ]
    raise ValueError(f"Contract '{resolved_contract_id}' không tìm thấy trong guards.json")


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Algorithm 1: Budget Selector")
    parser.add_argument("--contract", default=None, help="contract id trong guards.json")
    parser.add_argument("--budget", type=int, nargs="+", default=None,
                        help="Danh sách ngân sách B (gas). Mặc định lấy từ experiment.json")
    args = parser.parse_args()

    # Load budgets từ experiment.json nếu không truyền CLI
    with open(EXPERIMENT_CONFIG) as f:
        exp_cfg = json.load(f)
    budgets = args.budget or exp_cfg["budget_selector"]["budgets_to_sweep"]

    with open(GUARDS_CONFIG) as f:
        guard_cfg = json.load(f)
    default_contract_id = guard_cfg["contracts"][0]["id"] if guard_cfg.get("contracts") else None
    resolved_contract_id = args.contract or default_contract_id

    print(f"\n=== Budget Selector (Algorithm 1) — {resolved_contract_id} ===")
    invariants = load_invariants(GUARDS_CONFIG, resolved_contract_id)
    print(f"Tổng {len(invariants)} bất biến, sweep {len(budgets)} mức B\n")

    results = sweep_budgets(invariants, budgets)

    # Xuất kết quả
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RESULTS_DIR / f"budget_sweep_{resolved_contract_id}.json"
    with open(out_path, "w") as f:
        json.dump([r.to_dict() for r in results], f, indent=2)
    print(f"\n✓ Kết quả lưu tại: {out_path}")

    # In Pareto frontier
    print("\n── Pareto frontier (weight, lb_gas) ──")
    for r in results:
        print(f"  weight={r.total_weight:.2f}  gas_lb={r.lower_bound_gas:,}  "
              f"slots={len(r.union_read_set)}")


if __name__ == "__main__":
    main()
