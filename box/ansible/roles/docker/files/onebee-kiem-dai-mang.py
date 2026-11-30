#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Dừng bộ cài khi dải mạng chọn cho Docker trùng một mạng Box đang nối (trùng thì máy trong mạng đó không vào được Box).

Cách dùng: onebee-kiem-dai-mang.py <dải-mạng-docker> <địa-chỉ-cầu-docker0> [--stdin]
Đọc địa chỉ các cổng mạng bằng `ip -j -4 addr` (hoặc từ đầu vào chuẩn khi có --stdin, dùng để kiểm thử).
"""
import ipaddress
import json
import subprocess
import sys

BIEN = ("onebee_box_docker_dai", "onebee_box_docker_cau")
CONG_CUA_DOCKER = ("docker", "br-", "veth")   # cầu mạng quản trị tự tạo (br0, br1) vẫn được tính là mạng đang nối


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    dai = []
    for ten_bien, gia_tri in zip(BIEN, argv[:2]):
        try:
            dai.append((ten_bien, ipaddress.ip_network(gia_tri, strict=False)))
        except ValueError:
            sys.exit(f"{ten_bien} không phải địa chỉ mạng hợp lệ: {gia_tri}")
    if "--stdin" in argv:
        du_lieu = sys.stdin.read()
    else:
        du_lieu = subprocess.run(["ip", "-j", "-4", "addr"], capture_output=True, text=True, check=True).stdout
    trung = []
    for cong in json.loads(du_lieu or "[]"):
        ten = cong.get("ifname", "")
        if ten == "lo" or ten.startswith(CONG_CUA_DOCKER):
            continue
        for a in cong.get("addr_info", []):
            if "local" not in a:
                continue
            mang = ipaddress.ip_interface(f"{a['local']}/{a['prefixlen']}").network
            trung += [f"cổng {ten} đang ở mạng {mang}, trùng {ten_bien}={d}" for ten_bien, d in dai if mang.overlaps(d)]
    if trung:
        sys.exit("Dải mạng của Docker trùng mạng Box đang nối: " + "; ".join(trung)
                 + ". Đổi biến đó trong box/ansible/group_vars/all.yml sang một dải mạng đơn vị không dùng rồi chạy lại bộ cài.")


if __name__ == "__main__":
    main(sys.argv[1:])
