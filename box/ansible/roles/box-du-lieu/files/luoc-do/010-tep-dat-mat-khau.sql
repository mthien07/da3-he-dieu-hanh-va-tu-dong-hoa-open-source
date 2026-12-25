-- SPDX-License-Identifier: MIT
-- Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
-- Kho tệp: thêm trạng thái ENCRYPTED cho tệp đặt mật khẩu. ClamAV không đọc được bên trong nên không được ghi là CLEAN.
ALTER TABLE onebee.tep_dinh_kem
  DROP CONSTRAINT tep_dinh_kem_trang_thai_quet_check,
  ADD CONSTRAINT tep_dinh_kem_trang_thai_quet_check
    CHECK (trang_thai_quet IN ('PENDING_SCAN', 'CLEAN', 'ENCRYPTED', 'INFECTED'));
