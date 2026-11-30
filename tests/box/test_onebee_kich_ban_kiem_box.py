#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm tĩnh kịch bản kiểm thử Box: lỗi gõ sai trong kịch bản chỉ lộ sau gần một giờ chạy bộ kiểm đầy đủ. Chạy: python3 -m unittest"""
import os
import re
import unittest

KICH_BAN = os.path.join(os.path.dirname(__file__), "run-box-test-in-systemd-container.sh")


class CongMangMayXa(unittest.TestCase):
    def test_moi_cong_dung_trong_may_xa_deu_da_duoc_tao(self):
        with open(KICH_BAN, encoding="utf-8") as f:
            s = f.read()
        da_tao = set(re.findall(r"ip link add \S+ type veth peer name (\S+)", s)) | {"lo"}
        da_dung = set(re.findall(r"ip netns exec may-xa ip addr (?:add|del) \S+ dev (\S+)", s))
        da_dung |= set(re.findall(r"ip netns exec may-xa ip link set (\S+)", s))
        self.assertTrue(da_dung)
        self.assertEqual(da_dung - da_tao, set(), "cổng mạng được dùng trong may-xa nhưng không được tạo")


if __name__ == "__main__":
    unittest.main()
