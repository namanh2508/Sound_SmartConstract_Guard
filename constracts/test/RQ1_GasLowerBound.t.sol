// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "forge-std/Test.sol";
import "../src/guards/FixedThresholdGuard.sol";
import "../src/mocks/MockTarget.sol";

/// @title  RQ1 – Gas đo được có khớp cận dưới dự đoán không?
/// @notice Với mỗi bất biến phi_j và tập bất biến S:
///           ratio = gasUsed / (C_R * |R(S)|)
///         Kỳ vọng: ratio ≈ 1.0 với khoảng cách hằng nhỏ.
contract RQ1_GasLowerBound is Test {
    uint256 constant C_R = 2100;

    MockTarget         target;
    FixedThresholdGuard guard;

    bytes32[] slots;
    bytes32[] expectedValues;

    function setUp() public {
        target = new MockTarget();

        // Tập slot của phi_1: totalSupply (slot 0) và owner (slot 1)
        slots.push(bytes32(uint256(0)));
        slots.push(bytes32(uint256(1)));

        // Giá trị kỳ vọng tại block cố định (điền từ fork)
        expectedValues.push(bytes32(uint256(1_000_000e18)));
        expectedValues.push(bytes32(uint256(uint160(address(this)))));

        guard = new FixedThresholdGuard(slots, expectedValues);
    }

    function test_gasRatioNearOne() public {
        uint256 lowerBound = guard.lowerBoundGas();

        (, uint256 gasUsed) = guard.check(address(target));

        // ratio phải >= 1.0 (guard phải đọc ít nhất C_R * |R| gas)
        assertGe(gasUsed, lowerBound, "gas < lower bound: vi pham dinh ly");

        // ratio phải <= 1.0 + epsilon; cho phép overhead 50% do vị từ ngoài read
        uint256 epsilon = lowerBound / 2;
        assertLe(gasUsed, lowerBound + epsilon, "overhead qua lon");

        emit log_named_uint("lowerBound", lowerBound);
        emit log_named_uint("gasUsed",    gasUsed);
        emit log_named_uint("ratio_ppm",  (gasUsed * 1_000_000) / lowerBound);
    }

    function test_lowerBoundFormula() public {
        // Kiểm tra công thức: lowerBound = C_R * |R(S)|
        assertEq(guard.lowerBoundGas(), C_R * slots.length);
    }

    function test_readSetConsistency() public {
        bytes32[] memory rs = guard.readSet();
        assertEq(rs.length, slots.length, "readSet length mismatch");
    }
}
