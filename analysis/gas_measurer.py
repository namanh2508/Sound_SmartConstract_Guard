"""
gas_measurer.py
===============
Replay các lời gọi hợp đồng trên Foundry fork (read-only) và đo gas thực tế.

Quy trình:
  1. Khởi động anvil fork tại block cố định.
  2. Với mỗi hợp đồng trong guards.json:
      a. Deploy guard tương ứng.
      b. Replay replay_call (eth_call — không gửi tx).
      c. Đo gasUsed từ response.
      d. Tính ratio = gasUsed / lowerBound.
  3. Lưu kết quả vào results/rq1/gas_vs_lower_bound.csv

Nguyên tắc: chỉ dùng eth_call (read-only), không gửi giao dịch thực.
"""

from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from eth_abi import encode

from web3.exceptions import ContractLogicError

try:
    from web3 import Web3
except ImportError:
    Web3 = None  # type: ignore

ROOT = Path(__file__).parent.parent
GUARDS_CONFIG = ROOT / "config" / "guards.json"
EXPERIMENT_CONFIG = ROOT / "config" / "experiment.json"
RESULTS_DIR = ROOT / "results" / "rq1"


def resolve_anvil_executable() -> str:
    """Return the Anvil executable path, preferring the Foundry install directory."""
    candidates = ["anvil", "anvil.exe"]
    for name in candidates:
        if shutil.which(name):
            return name

    foundry_bin = Path.home() / ".foundry" / "bin" / "anvil.exe"
    if foundry_bin.exists():
        return str(foundry_bin)

    return "anvil"


def load_environment_variables(env_path: Path | None = None) -> None:
    """Load environment variables from the project .env file.

    This works even when python-dotenv is not installed or when the script is
    launched from a different working directory.
    """
    env_file = env_path or ROOT / ".env"
    if not env_file.exists():
        return

    try:
        from dotenv import load_dotenv
    except ImportError:
        for raw_line in env_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
        return

    load_dotenv(dotenv_path=env_file, override=False)


load_environment_variables()

C_R = 2100  # cold SLOAD


# ── Khởi động anvil ───────────────────────────────────────────────────────────

def start_anvil(block_number: int, rpc_url: str, port: int = 8545) -> subprocess.Popen:
    """Khởi động anvil fork tại block_number."""
    cmd = [
        resolve_anvil_executable(),
        "--fork-url", rpc_url,
        "--fork-block-number", str(block_number),
        "--port", str(port),
        "--no-mining",          # deterministic
        "--silent",
    ]
    print(f"→ Khởi động anvil fork tại block {block_number}...")
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)  # Chờ anvil sẵn sàng
    return proc


# ── Đo gas ───────────────────────────────────────────────────────────────────

def measure_gas_eth_call(
    w3: Web3,
    to: str,
    calldata: str,
    block: int | str = "latest",
) -> int:
    """
    Đo gas của eth_call (không tạo tx).
    Dùng eth_estimateGas trên fork read-only để lấy gas ước tính.
    """
    result = w3.eth.estimate_gas({
        "to": Web3.to_checksum_address(to),
        "data": calldata,
    }, block_identifier=block)
    return result


def resolve_replay_target(w3: Web3, contract: dict[str, Any]) -> tuple[str, str]:
    """Build calldata for the guard's public check(address) entry point."""
    to = contract.get("address", "")
    calldata = "0x"

    try:
        target = contract.get("address", "")
        calldata = "0x" + encode(["address"], [target]).hex()
        print(f"  ↳ Dùng calldata cho check(address) -> {to}")
    except Exception as exc:  # pragma: no cover - only a fallback
        print(f"  ⚠ Không tạo được calldata check(address): {exc}")

    return to, calldata


def lower_bound(read_set: list[str], cost_per_read: int = C_R) -> int:
    """Cận dưới = C_R * |R(S)|."""
    return cost_per_read * len(set(read_set))


# ── Chạy RQ1 ─────────────────────────────────────────────────────────────────

def run_rq1(dry_run: bool = False) -> list[dict[str, Any]]:
    """
    Chạy toàn bộ đo gas cho RQ1.
    dry_run=True: không cần anvil, dùng số giả để test pipeline.
    """
    with open(GUARDS_CONFIG) as f:
        guards_cfg = json.load(f)
    with open(EXPERIMENT_CONFIG) as f:
        exp_cfg = json.load(f)

    block = exp_cfg["fork"]["block_number"]
    rpc_url = os.getenv(exp_cfg["fork"]["rpc_env_var"], "")

    rows: list[dict[str, Any]] = []

    if not dry_run:
        if not rpc_url:
            raise EnvironmentError(
                f"Biến môi trường {exp_cfg['fork']['rpc_env_var']} chưa được đặt. "
                "Thêm vào file .env hoặc export trực tiếp."
            )
        anvil = start_anvil(block, rpc_url)
        w3 = Web3(Web3.HTTPProvider(f"http://127.0.0.1:8545"))
        assert w3.is_connected(), "Không kết nối được anvil"
        print(f"✓ Anvil kết nối: block {w3.eth.block_number}")
    else:
        print("⚠ DRY RUN — dùng số giả, không cần anvil/RPC")
        anvil = None
        w3 = None

    try:
        for contract in guards_cfg["contracts"]:
            for inv in contract["invariants"]:
                rs = inv["read_set"]
                lb = lower_bound(rs)

                if dry_run:
                    # Số giả: gas = lb + overhead ngẫu nhiên nhỏ
                    import random
                    gas_used = lb + random.randint(0, int(lb * 0.3))
                else:
                    to, calldata = resolve_replay_target(w3, contract)
                    try:
                        gas_used = measure_gas_eth_call(
                            w3,
                            to,
                            calldata,
                            block=block,
                        )
                    except ContractLogicError as exc:
                        print(f"  ⚠ {contract['id']}/{inv['id']} reverted: {exc}")
                        gas_used = 0

                ratio = gas_used / lb if lb > 0 else float("inf")
                row = {
                    "contract_id":     contract["id"],
                    "invariant_id":    inv["id"],
                    "invariant_label": inv["label"],
                    "read_set_size":   len(set(rs)),
                    "lower_bound_gas": lb,
                    "gas_used":        gas_used,
                    "ratio":           round(ratio, 4),
                    "block":           block,
                }
                rows.append(row)
                print(f"  {contract['id']}/{inv['id']}: lb={lb}, gas={gas_used}, ratio={ratio:.4f}")

    finally:
        if anvil:
            anvil.terminate()
            print("→ Anvil đã dừng")

    return rows


def save_results(rows: list[dict[str, Any]]) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RESULTS_DIR / "gas_vs_lower_bound.csv"
    if not rows:
        print("Không có kết quả để lưu")
        return out_path

    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n✓ Kết quả lưu tại: {out_path}")
    return out_path


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="RQ1: Đo gas và so với cận dưới")
    parser.add_argument("--dry-run", action="store_true",
                        help="Chạy với số giả (không cần RPC/anvil)")
    args = parser.parse_args()

    print("\n=== RQ1: Gas Measurement ===")
    rows = run_rq1(dry_run=args.dry_run)
    save_results(rows)

    if rows:
        ratios = [r["ratio"] for r in rows]
        print(f"\nTóm tắt ratio gas/lower_bound:")
        print(f"  min={min(ratios):.4f}  max={max(ratios):.4f}  "
              f"mean={sum(ratios)/len(ratios):.4f}")


if __name__ == "__main__":
    main()
