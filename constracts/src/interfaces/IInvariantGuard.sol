// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @notice Giao diện chung cho mọi guard bất biến.
/// Guard được gắn vào một hàm mục tiêu và kiểm tra
/// tập bất biến S được chọn trước khi (và/hoặc sau khi)
/// thực thi hàm đó.
interface IInvariantGuard {
    /// @notice Kiểm tra tập bất biến đã được cấu hình.
    /// @param target Địa chỉ hợp đồng mục tiêu cần kiểm tra.
    /// @return ok     True nếu mọi bất biến đều thoả.
    /// @return gasUsed Gas tiêu thụ cho việc kiểm tra (đo trong hàm).
    function check(address target) external returns (bool ok, uint256 gasUsed);

    /// @notice Trả về tập slot lưu trữ mà guard này đọc.
    ///         Dùng cho phân tích read-set (RQ1, RQ3).
    function readSet() external view returns (bytes32[] memory slots);

    /// @notice Gas ước tính tối thiểu = c_r * |R(S)|.
    function lowerBoundGas() external view returns (uint256);
}
