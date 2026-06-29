.PHONY: setup build test rq1 rq2 rq3 all clean

# ── Setup ─────────────────────────────────────────────────────────────────────
setup:
	bash scripts/setup.sh

# ── Solidity build ────────────────────────────────────────────────────────────
build:
	forge build

# ── Tests ─────────────────────────────────────────────────────────────────────
test:
	forge test -vvv

test-rq1:
	forge test --match-contract RQ1_GasLowerBound -vvv

test-rq2:
	forge test --match-contract RQ2_BudgetSelector -vvv

test-rq3:
	forge test --match-contract RQ3_Adversarial -vvv

# ── Experiments ───────────────────────────────────────────────────────────────
rq1:
	bash scripts/run_rq1.sh

rq2:
	bash scripts/run_rq2.sh

rq3:
	bash scripts/run_rq3.sh

all:
	bash scripts/run_all.sh

# ── Analysis only (không cần RPC) ────────────────────────────────────────────
selector:
	source .venv/bin/activate && python analysis/budget_selector.py

stats:
	source .venv/bin/activate && python analysis/statistical_analysis.py

read-set:
	source .venv/bin/activate && python analysis/read_set_analyzer.py \
		contracts/src/mocks/MockTarget.sol

# ── Dry run (không cần RPC/anvil) ────────────────────────────────────────────
dry-run:
	source .venv/bin/activate && \
	python analysis/gas_measurer.py --dry-run && \
	python analysis/adversarial_search.py --dry-run && \
	python analysis/statistical_analysis.py

# ── Clean ─────────────────────────────────────────────────────────────────────
clean:
	rm -rf contracts/out contracts/cache
	rm -f results/rq1/*.csv results/rq1/*.log
	rm -f results/rq2/*.csv results/rq2/*.json results/rq2/*.log
	rm -f results/rq3/*.csv results/rq3/*.log
	rm -f plots/*.png

clean-all: clean
	rm -rf .venv lib
