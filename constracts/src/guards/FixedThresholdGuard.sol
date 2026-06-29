// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../interfaces/IInvariantGuard.sol";

/// @title  FixedThresholdGuard
/// @notice Baseline: kiểm tra TOÀN BỘ tập bất biến (ngưỡng cố định).
///         Dùng làm điểm so sánh với BudgetGuard trong RQ2.
contract FixedThresholdGuard is IInvariantGuard {
    // cost_per_slot = 2100 (cold SLOAD, EIP-2929)
    uint256 public constant C_R = 2100;

    bytes32[] private _slots;
    bytes32[] private _expectedValues; // giá trị mong đợi, điền từ config

    constructor(bytes32[] memory slots_, bytes32[] memory expectedValues_) {
        require(slots_.length == expectedValues_.length, "length mismatch");
        _slots = slots_;
        _expectedValues = expectedValues_;
    }

    /// @inheritdoc IInvariantGuard
    function check(address target)
        external
        override
        returns (bool ok, uint256 gasUsed)
    {
        uint256 gasBefore = gasleft();
        ok = true;
        for (uint256 i = 0; i < _slots.length; i++) {
            bytes32 actual;
            bytes32 slot = _slots[i];
            // solhint-disable-next-line no-inline-assembly
            assembly {
                actual := sload(slot)
            }
            // Ví dụ đơn giản: so sánh bằng; thực tế thay bằng vị từ thực
            if (actual != _expectedValues[i]) {
                ok = false;
            }
        }
        gasUsed = gasBefore - gasleft();
    }

    /// @inheritdoc IInvariantGuard
    function readSet() external view override returns (bytes32[] memory) {
        return _slots;
    }

    /// @inheritdoc IInvariantGuard
    function lowerBoundGas() external view override returns (uint256) {
        return C_R * _slots.length;
    }
}
