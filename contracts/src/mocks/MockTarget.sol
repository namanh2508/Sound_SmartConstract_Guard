// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title MockTarget
/// @notice Hợp đồng tổng hợp dùng trong test.
///         Cố ý chứa một lỗi có thể vi phạm bất biến totalSupply >= sumBalances.
contract MockTarget {
    uint256 public totalSupply;                      // slot 0
    address public owner;                            // slot 1
    mapping(address => uint256) public balanceOf;    // slot 2+

    constructor() {
        owner = msg.sender;
        totalSupply = 1_000_000e18;
        balanceOf[msg.sender] = 1_000_000e18;
    }

    /// @notice Hàm bình thường — không vi phạm bất biến.
    function transfer(address to, uint256 amount) external returns (bool) {
        require(balanceOf[msg.sender] >= amount, "insufficient");
        balanceOf[msg.sender] -= amount;
        balanceOf[to]         += amount;
        return true;
    }

    /// @notice Hàm lỗi — mint không cập nhật totalSupply → vi phạm bất biến.
    ///         Dùng cho RQ3 adversarial test.
    function buggyMint(address to, uint256 amount) external {
        require(msg.sender == owner, "only owner");
        balanceOf[to] += amount; // BUG: thiếu totalSupply += amount
    }

    /// @notice Đọc trực tiếp một slot tuỳ ý (dùng trong test đo gas read set).
    function readSlot(bytes32 slot) external view returns (bytes32 val) {
        // solhint-disable-next-line no-inline-assembly
        assembly {
            val := sload(slot)
        }
    }
}
