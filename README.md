# Gas Guard Experiment

Khung thí nghiệm cho 3 câu hỏi nghiên cứu về **gas guard bất biến** trên smart contract.

## Cấu trúc thư mục

```
gas-guard-experiment/
├── config/
│   ├── experiment.json      # Tham số thí nghiệm (block, seed, budget)
│   └── guards.json          # Hợp đồng + bất biến + read set + trọng số
│
├── contracts/
│   ├── src/
│   │   ├── interfaces/IInvariantGuard.sol   # Interface chung
│   │   ├── guards/
│   │   │   ├── FixedThresholdGuard.sol      # Baseline: mọi bất biến
│   │   │   └── BudgetGuard.sol              # Algorithm 1 output
│   │   └── mocks/MockTarget.sol             # Hợp đồng tổng hợp có lỗi
│   └── test/
│       ├── RQ1_GasLowerBound.t.sol
│       ├── RQ2_BudgetSelector.t.sol
│       └── RQ3_Adversarial.t.sol
│
├── analysis/
│   ├── read_set_analyzer.py   # Trích slot phụ thuộc (Slither)
│   ├── budget_selector.py     # Algorithm 1: greedy budget selector
│   ├── gas_measurer.py        # Đo gas trên anvil fork (RQ1)
│   ├── adversarial_search.py  # Tìm kiếm đối kháng (RQ3)
│   └── statistical_analysis.py # Bootstrap CI, Wilcoxon, Pareto plot
│
├── scripts/
│   ├── setup.sh     # Cài Foundry + Python
│   ├── run_rq1.sh
│   ├── run_rq2.sh
│   ├── run_rq3.sh
│   └── run_all.sh
│
├── results/
│   ├── rq1/gas_vs_lower_bound.csv
│   ├── rq2/pareto_overhead.csv + budget_sweep_*.json
│   └── rq3/bypass_attempts.csv
│
├── plots/
│   ├── rq1_gas_ratio.png
│   ├── rq2_pareto_curve.png
│   └── rq3_bypass_rate.png
│
├── foundry.toml
├── requirements.txt
└── Makefile
```

## Cài đặt nhanh

```bash
# 1. Clone / vào thư mục dự án
cd gas-guard-experiment

# 2. Cài toàn bộ
make setup

# 3. Điền RPC URL
echo 'MAINNET_RPC_URL=https://eth-mainnet.g.alchemy.com/v2/YOUR_KEY' >> .env

# 4. Điền hợp đồng thực vào config/guards.json

# 5. Chạy tất cả
make all
```

## Chạy từng RQ

```bash
make rq1   # RQ1: Gas vs lower bound
make rq2   # RQ2: Budget selector Pareto
make rq3   # RQ3: Adversarial bypass search
```

## Dry run (không cần RPC)

```bash
make dry-run
```

## Checklist điền số thực

- [ ] `config/guards.json`: điền `address`, `replay_call`, `read_set` từ hợp đồng thực
- [ ] `config/experiment.json`: điền `block_number` và phiên bản client
- [ ] `contracts/src/guards/FixedThresholdGuard.sol`: thay placeholder predicate bằng vị từ thực
- [ ] `contracts/src/guards/BudgetGuard.sol`: tương tự
- [ ] `analysis/gas_measurer.py`: thay `calldata` bằng ABI-encoded `guard.check(target)`
- [ ] `analysis/adversarial_search.py`: inject `w3` thực, thay heuristic bằng trace thực

## Thống kê

| Kiểm định | Dùng cho | Mức ý nghĩa |
|-----------|----------|-------------|
| Bootstrap 95% CI | Ratio gas/lb (RQ1), bypass rate (RQ3) | — |
| Wilcoxon signed-rank | Overhead BudgetGuard vs Fixed (RQ2) | α = 0.05 |
