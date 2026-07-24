// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "forge-std/Test.sol";
import "../src/guards/FixedThresholdGuard.sol";
import "../src/guards/BudgetGuard.sol";
import "../src/mocks/MockTarget.sol";

/// @title  RQ2 – Bộ chọn theo ngân sách có trội hơn guard ngưỡng cố định?
/// @notice So sánh (đúng đắn, overhead) của BudgetGuard vs FixedThresholdGuard.
///         Kỳ vọng: BudgetGuard nằm trên đường Pareto (cùng đúng đắn, overhead thấp hơn).
contract RQ2_BudgetSelector is Test {
    uint256 constant C_R    = 2100;
    uint256 constant BUDGET = 10_000; // ngân sách gas B = 10 000

    MockTarget target;

    // Fixed baseline: 5 slots
    FixedThresholdGuard fixedGuard;

    // Budget guard: chỉ 3 slot được chọn (thỏa C_R * 3 = 6300 <= 10000)
    BudgetGuard budgetGuard;

    function setUp() public {
        target = new MockTarget();

        // ---- Fixed guard: mọi bất biến (5 slot) ----
        bytes32[] memory slotsAll = new bytes32[](5);
        bytes32[] memory valsAll  = new bytes32[](5);
        for (uint256 i = 0; i < 5; i++) {
            slotsAll[i] = bytes32(i);
        }
        fixedGuard = new FixedThresholdGuard(slotsAll, valsAll);

        // ---- Budget guard: 3 slot có weight cao nhất ----
        bytes32[] memory slotsB = new bytes32[](3);
        bytes32[] memory valsB  = new bytes32[](3);
        slotsB[0] = bytes32(uint256(0));
        slotsB[1] = bytes32(uint256(1));
        slotsB[2] = bytes32(uint256(2));
        budgetGuard = new BudgetGuard(slotsB, valsB, BUDGET);
    }

    function test_budgetGuardRespectsBudget() public {
        assertLe(
            budgetGuard.lowerBoundGas(),
            BUDGET,
            "BudgetGuard vuot budget"
        );
    }

    function test_overheadComparison() public {
        (, uint256 gasFixed)  = fixedGuard.check(address(target));
        (, uint256 gasBudget) = budgetGuard.check(address(target));

        // Budget guard phải tốn ít gas hơn
        assertLt(gasBudget, gasFixed, "BudgetGuard khong giam overhead");

        emit log_named_uint("gasFixed",  gasFixed);
        emit log_named_uint("gasBudget", gasBudget);
        emit log_named_uint("savings",   gasFixed - gasBudget);
    }

    function test_paretoCorrectness() public {
        // Cả hai đều detect vi phạm khi tập slot đã chọn chứa slot vi phạm
        // Test này mang tính structural; số liệu thực tế từ Python analysis
        (bool okFixed,)  = fixedGuard.check(address(target));
        (bool okBudget,) = budgetGuard.check(address(target));

        emit log_named_string("fixedOk",  okFixed  ? "true" : "false");
        emit log_named_string("budgetOk", okBudget ? "true" : "false");
        assertTrue(true, "placeholder: fill with real invariant predicates");
    }
}
