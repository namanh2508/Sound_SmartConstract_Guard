#!/usr/bin/env bash
# run_all.sh — Chạy toàn bộ thí nghiệm theo thứ tự
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

START_TIME=$(date +%s)
echo "╔══════════════════════════════════════════════╗"
echo "║       Gas Guard Experiment — Full Run        ║"
echo "╚══════════════════════════════════════════════╝"
echo "Bắt đầu: $(date)"
echo ""

bash scripts/run_rq1.sh
echo ""
bash scripts/run_rq2.sh
echo ""
bash scripts/run_rq3.sh
echo ""

# Tổng hợp thống kê
source .venv/bin/activate 2>/dev/null || true
python analysis/statistical_analysis.py

END_TIME=$(date +%s)
ELAPSED=$((END_TIME - START_TIME))
echo ""
echo "╔════════════════════════════════════════════════════╗"
echo "║  Hoàn tất sau ${ELAPSED}s. Xem results/ và plots/  ║"
echo "╚════════════════════════════════════════════════════╝"
