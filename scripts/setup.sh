#!/usr/bin/env bash
# setup.sh — Cài đặt toàn bộ môi trường thí nghiệm
# Chạy từ gốc dự án: bash scripts/setup.sh

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "=== Gas Guard Experiment Setup ==="

# ── 1. Kiểm tra / cài Foundry ────────────────────────────────────────────────
echo ""
echo "[1/4] Kiểm tra Foundry..."
if ! command -v forge &>/dev/null; then
  echo "  → Cài đặt Foundry..."
  curl -L https://foundry.paradigm.xyz | bash
  # shellcheck source=/dev/null
  source "$HOME/.bashrc" 2>/dev/null || source "$HOME/.zshrc" 2>/dev/null || true

  FOUNDRY_BIN_DIR="$HOME/.foundry/bin"
  export PATH="$FOUNDRY_BIN_DIR:$PATH"

  if [ -x "$FOUNDRY_BIN_DIR/foundryup" ]; then
    "$FOUNDRY_BIN_DIR/foundryup"
  elif command -v foundryup >/dev/null 2>&1; then
    foundryup
  else
    echo "  ✗ Không tìm thấy foundryup sau khi cài. Hãy chạy: $FOUNDRY_BIN_DIR/foundryup"
    exit 1
  fi
else
  echo "  ✓ Foundry đã có: $(forge --version)"
fi

# ── 2. Cài thư viện Foundry (forge-std) ──────────────────────────────────────
echo ""
echo "[2/4] Cài thư viện Solidity..."
if [ ! -d "lib/forge-std" ]; then
  forge install foundry-rs/forge-std
  echo "  ✓ forge-std đã cài"
else
  echo "  ✓ forge-std đã có"
fi

# ── 3. Tạo môi trường Python ──────────────────────────────────────────────────
echo ""
echo "[3/4] Chuẩn bị Python venv..."
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
  echo "  ✓ Tạo .venv"
fi
# shellcheck source=/dev/null
source .venv/bin/activate

pip install --upgrade pip -q
pip install -r requirements.txt -q
echo "  ✓ Python packages đã cài"

# ── 4. Tạo file .env mẫu ─────────────────────────────────────────────────────
echo ""
echo "[4/4] Kiểm tra .env..."
if [ ! -f ".env" ]; then
  cat > .env << 'EOF'
# Điền RPC URL của bạn (Alchemy / Infura / local node)
MAINNET_RPC_URL=https://eth-mainnet.g.alchemy.com/v2/YOUR_KEY_HERE
ETHERSCAN_API_KEY=YOUR_ETHERSCAN_KEY_HERE
EOF
  echo "  ✓ Tạo .env mẫu — HÃY điền MAINNET_RPC_URL trước khi chạy thí nghiệm"
else
  echo "  ✓ .env đã tồn tại"
fi

echo ""
echo "=== Setup hoàn tất ==="
echo "Bước tiếp theo:"
echo "  1. Điền MAINNET_RPC_URL trong .env"
echo "  2. Điền thông tin hợp đồng thực vào config/guards.json"
echo "  3. bash scripts/run_all.sh"
