// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../interfaces/IInvariantGuard.sol";

/// @title  BudgetGuard
/// @notice Guard được trang bị với tập bất biến S* do Algorithm 1 chọn,
///         sao cho gas ước tính ≤ budget B.
///         Nhận vào danh sách slot và vị từ đã được lọc từ Python.
contract BudgetGuard is IInvariantGuard {
    uint256 public constant C_R = 2100;

    bytes32[] private _slots;         // Union R(S*) sau khi budget selector chạy
    bytes32[] private _expectedValues;
    uint256   private _budget;

    event InvariantViolation(uint256 slotIndex, bytes32 actual, bytes32 expected);

    constructor(
        bytes32[] memory slots_,
        bytes32[] memory expectedValues_,
        uint256 budget_
    ) {
        require(slots_.length == expectedValues_.length, "length mismatch");
        require(C_R * slots_.length <= budget_, "exceeds budget");
        _slots = slots_;
        _expectedValues = expectedValues_;
        _budget = budget_;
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
            if (actual != _expectedValues[i]) {
                ok = false;
                emit InvariantViolation(i, actual, _expectedValues[i]);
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

    function budget() external view returns (uint256) {
        return _budget;
    }
}
