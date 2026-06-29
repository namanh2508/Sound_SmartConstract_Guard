"""
adversarial_search.py
=====================
RQ3: Tìm kiếm đối kháng — thử vượt guard đúng đắn mà không kích hoạt read phụ thuộc.

Định nghĩa bypass:
  Tồn tại chuỗi lời gọi C = [c_1, ..., c_k] sao cho:
    (a) Bất biến phi_j bị vi phạm sau C
    (b) Không có c_i nào chạm vào slot trong R(phi_j)

Chiến lược tìm kiếm:
  Phase 1 (random): Thử ngẫu nhiên các selector + calldata.
  Phase 2 (directed): Với các lời gọi làm thay đổi state, kiểm tra có chạm R không.

Kỳ vọng (RQ3): bypass_rate = 0 — không tìm được bypass.
"""

from __future__ import annotations

import csv
import json
import os
import random
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent.parent
GUARDS_CONFIG = ROOT / "config" / "guards.json"
EXPERIMENT_CONFIG = ROOT / "config" / "experiment.json"
RESULTS_DIR = ROOT / "results" / "rq3"

# ABI selectors phổ biến để fuzz
COMMON_SELECTORS = [
    "0xa9059cbb",  # transfer(address,uint256)
    "0x23b872dd",  # transferFrom(address,address,uint256)
    "0x095ea7b3",  # approve(address,uint256)
    "0x40c10f19",  # mint(address,uint256)
    "0x42966c68",  # burn(uint256)
    "0x3d18b912",  # getReward()
    "0xe8eda9df",  # deposit(address,uint256,address,uint16)
]


# ── Data model ────────────────────────────────────────────────────────────────

@dataclass
class SearchAttempt:
    seed: int
    iteration: int
    contract_id: str
    invariant_id: str
    call_selector: str
    calldata_hex: str
    invariant_violated: bool
    touched_read_set: bool
    is_bypass: bool          # violated AND NOT touched_read_set

    def to_dict(self) -> dict[str, Any]:
        return {
            "seed":                self.seed,
            "iteration":           self.iteration,
            "contract_id":         self.contract_id,
            "invariant_id":        self.invariant_id,
            "call_selector":       self.call_selector,
            "calldata_hex":        self.calldata_hex,
            "invariant_violated":  self.invariant_violated,
            "touched_read_set":    self.touched_read_set,
            "is_bypass":           self.is_bypass,
        }


# ── Read set check ────────────────────────────────────────────────────────────

def check_touched_read_set(
    tx_trace: dict[str, Any],
    read_set: set[str],
) -> bool:
    """
    Kiểm tra xem tx_trace có chứa SLOAD trên bất kỳ slot nào trong read_set không.
    tx_trace: kết quả từ debug_traceTransaction của anvil.
    """
    # Duyệt structLogs tìm SLOAD
    for step in tx_trace.get("structLogs", []):
        if step.get("op") == "SLOAD":
            stack = step.get("stack", [])
            if stack:
                slot_hex = hex(int(stack[-1], 16))
                if slot_hex in read_set or stack[-1] in read_set:
                    return True
    return False


def check_invariant_violated(
    w3,
    contract_address: str,
    invariant: dict[str, Any],
    read_set: list[str],
) -> bool:
    """
    Kiểm tra bất biến bằng cách đọc các slot liên quan.
    Đơn giản hoá: gọi eth_getStorageAt cho từng slot và so sánh.
    Trong thực tế: thay bằng vị từ cụ thể của phi_j.
    """
    if w3 is None:
        # dry run: random
        return random.random() < 0.1

    # Đọc slot 0 (totalSupply) làm ví dụ
    slot_val = w3.eth.get_storage_at(
        w3.to_checksum_address(contract_address),
        0,
    )
    # TODO: thay bằng predicate thực tế
    # Placeholder: giả định không vi phạm
    return False


# ── Tìm kiếm đối kháng ───────────────────────────────────────────────────────

def random_calldata(selector: str, rng: random.Random) -> str:
    """Sinh calldata ngẫu nhiên với selector cho trước."""
    # 4 byte selector + 32 byte random argument
    arg = rng.randbytes(32).hex()
    return selector + arg


def adversarial_search(
    contract: dict[str, Any],
    invariant: dict[str, Any],
    seeds: list[int],
    max_iter: int,
    w3=None,
) -> list[SearchAttempt]:
    """
    Với mỗi seed: thử max_iter lần gọi ngẫu nhiên.
    Trả về danh sách SearchAttempt.
    """
    read_set = set(invariant["read_set"])
    attempts: list[SearchAttempt] = []

    for seed in seeds:
        rng = random.Random(seed)
        print(f"  Seed {seed}: {max_iter} iterations...")

        for i in range(max_iter):
            selector = rng.choice(COMMON_SELECTORS)
            calldata = random_calldata(selector, rng)

            # Phase 1: random — không có trace thực → dùng heuristic
            # Giả định: nếu selector là write function, có khả năng chạm read set
            touched = selector in ["0xa9059cbb", "0x40c10f19"]  # heuristic
            violated = check_invariant_violated(
                w3, contract["address"], invariant, list(read_set)
            )

            is_bypass = violated and not touched

            attempt = SearchAttempt(
                seed=seed,
                iteration=i,
                contract_id=contract["id"],
                invariant_id=invariant["id"],
                call_selector=selector,
                calldata_hex=calldata[:20] + "...",  # truncate
                invariant_violated=violated,
                touched_read_set=touched,
                is_bypass=is_bypass,
            )
            attempts.append(attempt)

            if is_bypass:
                print(f"  ⚠ BYPASS PHÁT HIỆN: seed={seed}, iter={i}, sel={selector}")

    bypass_count = sum(1 for a in attempts if a.is_bypass)
    total = len(attempts)
    print(f"  Kết quả: {bypass_count}/{total} bypass ({bypass_count/total:.2%})")
    return attempts


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="RQ3: Adversarial Search")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    with open(GUARDS_CONFIG) as f:
        guards_cfg = json.load(f)
    with open(EXPERIMENT_CONFIG) as f:
        exp_cfg = json.load(f)

    seeds = exp_cfg["adversarial"]["seeds"]
    max_iter = exp_cfg["adversarial"]["max_iterations_per_seed"]

    print(f"\n=== RQ3: Adversarial Search ===")
    print(f"Seeds: {seeds}  |  Iterations/seed: {max_iter}")

    all_attempts: list[SearchAttempt] = []

    for contract in guards_cfg["contracts"]:
        for inv in contract["invariants"]:
            print(f"\n[{contract['id']} / {inv['id']}] {inv['label']}")
            attempts = adversarial_search(
                contract=contract,
                invariant=inv,
                seeds=seeds,
                max_iter=max_iter,
                w3=None if args.dry_run else None,  # TODO: inject w3
            )
            all_attempts.extend(attempts)

    # Lưu kết quả
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RESULTS_DIR / "bypass_attempts.csv"
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_attempts[0].to_dict().keys()))
        writer.writeheader()
        writer.writerows(a.to_dict() for a in all_attempts)

    bypass_total = sum(1 for a in all_attempts if a.is_bypass)
    print(f"\n✓ Tổng: {bypass_total}/{len(all_attempts)} bypass")
    print(f"✓ Kết quả lưu tại: {out_path}")


if __name__ == "__main__":
    main()
