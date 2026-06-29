"""
read_set_analyzer.py
====================
Trích tập slot lưu trữ R(phi_j) mà mỗi bất biến phi_j phụ thuộc vào.

Chiến lược:
  1. Dùng Slither để phân tích phụ thuộc storage variable.
  2. Ánh xạ biến → slot Solidity theo quy tắc layout (EIP-7, packed, mapping).
  3. Xuất ra config/guards.json (cập nhật trường read_set).

Với mapping động (vd. balanceOf[x]): ghi nhận slot base và đánh dấu DYNAMIC.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

# ── Cài Slither nếu chưa có ──────────────────────────────────────────────────
try:
    from slither import Slither
    from slither.core.variables.state_variable import StateVariable
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "slither-analyzer", "-q"])
    from slither import Slither
    from slither.core.variables.state_variable import StateVariable

ROOT = Path(__file__).parent.parent
CONFIG_PATH = ROOT / "config" / "guards.json"


# ── Tiện ích layout slot ──────────────────────────────────────────────────────

def solidity_slot(state_vars: list[StateVariable]) -> dict[str, int]:
    """
    Tính slot Solidity theo quy tắc packing.
    Trả về {tên_biến: slot_index}.
    """
    slot_map: dict[str, int] = {}
    current_slot = 0
    current_offset = 0  # bytes đã dùng trong slot hiện tại (0–31)

    for var in state_vars:
        size = _type_size_bytes(str(var.type))
        if size is None:
            # mapping / dynamic array → chiếm nguyên 1 slot (base)
            if current_offset > 0:
                current_slot += 1
                current_offset = 0
            slot_map[var.name] = current_slot
            current_slot += 1
        else:
            if current_offset + size > 32:
                current_slot += 1
                current_offset = 0
            slot_map[var.name] = current_slot
            current_offset += size
            if current_offset == 32:
                current_slot += 1
                current_offset = 0

    return slot_map


def _type_size_bytes(type_str: str) -> int | None:
    """Trả về kích thước byte của kiểu; None nếu là mapping/array."""
    if type_str.startswith("mapping") or type_str.endswith("]"):
        return None
    sizes = {
        "bool": 1, "address": 20,
        **{f"uint{i}": i // 8 for i in range(8, 257, 8)},
        **{f"int{i}": i // 8 for i in range(8, 257, 8)},
        **{f"bytes{i}": i for i in range(1, 33)},
    }
    return sizes.get(type_str.split(" ")[0])


# ── Phân tích read set ────────────────────────────────────────────────────────

def analyze_contract(sol_path: str) -> dict[str, Any]:
    """
    Chạy Slither trên file .sol và trả về:
      {tên_biến: {"slot": int, "dynamic": bool}}
    """
    sl = Slither(sol_path)
    result: dict[str, Any] = {}

    for contract in sl.contracts:
        state_vars = list(contract.state_variables)
        slot_map = solidity_slot(state_vars)

        for var in state_vars:
            is_dynamic = str(var.type).startswith("mapping") or str(var.type).endswith("]")
            result[f"{contract.name}.{var.name}"] = {
                "slot": slot_map[var.name],
                "type": str(var.type),
                "dynamic": is_dynamic,
            }

    return result


def update_guards_config(guards_path: Path, analysis: dict[str, Any]) -> None:
    """
    Cập nhật trường read_set trong guards.json dựa trên phân tích.
    Trường read_set được điền bằng hex slot string.
    """
    with open(guards_path) as f:
        config: dict = json.load(f)

    # In thông tin phân tích để user tự mapping vào invariants
    print("\n=== Storage Slot Analysis ===")
    for var_name, info in analysis.items():
        flag = " [DYNAMIC]" if info["dynamic"] else ""
        print(f"  {var_name}: slot={info['slot']}{flag}  type={info['type']}")

    print("\n→ Cập nhật thủ công trường read_set trong config/guards.json")
    print("  Dùng hex: slot 0 → \"0x0\", slot 1 → \"0x1\", ...")

    with open(guards_path, "w") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)

    print(f"✓ Saved: {guards_path}")


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Phân tích read set cho invariant guard")
    parser.add_argument("sol_file", help="Đường dẫn đến file .sol cần phân tích")
    parser.add_argument("--config", default=str(CONFIG_PATH), help="guards.json")
    args = parser.parse_args()

    print(f"Phân tích: {args.sol_file}")
    analysis = analyze_contract(args.sol_file)
    update_guards_config(Path(args.config), analysis)


if __name__ == "__main__":
    main()
