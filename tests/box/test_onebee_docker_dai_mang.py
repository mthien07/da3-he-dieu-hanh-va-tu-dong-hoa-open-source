#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm thử dải mạng riêng cho Docker trên Box: không trùng mạng LAN thường gặp, bộ cài dừng khi trùng mạng Box đang nối,
giữ cấu hình Docker quản trị đã đặt và chỉ tạo lại mạng khi dải đổi. Chạy: python3 -m unittest"""
import ipaddress
import json
import os
import subprocess
import sys
import unittest

import jinja2
import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
ROLE = os.path.join(ROOT, "box/ansible/roles/docker")
KIEM = os.path.join(ROLE, "files/onebee-kiem-dai-mang.py")


def doc_yaml(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return yaml.safe_load(f)


BIEN = doc_yaml("box/ansible/group_vars/all.yml")


def cong(ten, *dia_chi):
    return {"ifname": ten, "addr_info": [{"family": "inet", "local": a.split("/")[0], "prefixlen": int(a.split("/")[1])} for a in dia_chi]}


class DaiMacDinh(unittest.TestCase):
    def test_khong_trung_mang_lan_thuong_gap(self):
        dai = ipaddress.ip_network(BIEN["onebee_box_docker_dai"])
        cau = ipaddress.ip_interface(BIEN["onebee_box_docker_cau"]).network
        for lan in ("172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10"):   # điện thoại phát wifi, router, mạng riêng ảo
            for mang in (dai, cau):
                self.assertFalse(mang.overlaps(ipaddress.ip_network(lan)), f"{mang} trùng {lan}")
        self.assertFalse(dai.overlaps(cau))
        self.assertLessEqual(dai.prefixlen, 20)   # đủ chỗ cho nhiều mạng /24

    def test_samba_van_cho_phep_dai_docker(self):
        dau = str(ipaddress.ip_network(BIEN["onebee_box_docker_dai"])).split(".")[0] + "."
        self.assertIn(dau, BIEN["onebee_box_samba_hosts_allow"].split())


class KiemTrungMang(unittest.TestCase):
    def chay(self, cac_cong, dai="10.213.0.0/16", cau="10.212.0.1/24"):
        return subprocess.run([sys.executable, KIEM, dai, cau, "--stdin"], input=json.dumps(cac_cong), capture_output=True, text=True)

    def test_mang_lan_cua_dien_thoai_khong_trung(self):
        r = self.chay([cong("lo", "127.0.0.1/8"), cong("ens33", "172.20.10.2/28")])
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_mang_box_dang_noi_trung_dai_thi_dung_kem_cach_sua(self):
        r = self.chay([cong("ens33", "10.213.5.2/24")])
        self.assertNotEqual(r.returncode, 0)
        for y in ("ens33", "10.213.5.0/24", "onebee_box_docker_dai"):
            self.assertIn(y, r.stderr)

    def test_trung_dia_chi_cau_cung_dung(self):
        r = self.chay([cong("ens33", "10.212.0.50/24")])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("onebee_box_docker_cau", r.stderr)

    def test_mang_lan_rong_bao_trum_dai_cung_dung(self):
        self.assertNotEqual(self.chay([cong("ens33", "10.0.0.9/8")]).returncode, 0)

    def test_bo_qua_cong_do_docker_tao(self):
        r = self.chay([cong("docker0", "10.212.0.1/24"), cong("br-1a2b3c4d5e6f", "10.213.0.1/24"), cong("veth12ab", "10.213.1.1/24")])
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_cau_mang_do_quan_tri_tao_van_duoc_tinh(self):
        self.assertNotEqual(self.chay([cong("br0", "10.213.9.4/24")]).returncode, 0)

    def test_dai_khai_sai_dang_thi_bao_loi_ro(self):
        r = self.chay([], dai="abc")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("abc", r.stderr)


class TacVu(unittest.TestCase):
    def setUp(self):
        self.viec = doc_yaml("box/ansible/roles/docker/tasks/main.yml")

    def tim(self, chuoi):
        ds = [i for i, v in enumerate(self.viec) if chuoi in json.dumps(v, ensure_ascii=False)]
        self.assertTrue(ds, chuoi)
        return ds[0], self.viec[ds[0]]

    def test_kiem_trung_mang_truoc_khi_doi_cau_hinh(self):
        i_kiem, v = self.tim("onebee-kiem-dai-mang.py")
        self.assertIs(v["changed_when"], False)
        self.assertLess(i_kiem, self.tim("/etc/docker/daemon.json")[0])

    def test_cau_hinh_giu_khoa_quan_tri_da_dat_va_dat_dai_mang(self):
        _, v = self.tim("onebee_docker_moi")
        bieu_thuc = v["ansible.builtin.set_fact"]["onebee_docker_moi"]
        env = jinja2.Environment()
        env.filters["combine"] = lambda a, b: {**a, **b}
        cu = {"log-driver": "journald", "bip": "172.17.0.1/16"}
        ra = env.compile_expression(bieu_thuc.strip()[2:-2].strip())(onebee_docker_cu=cu, **BIEN)
        self.assertEqual(ra["log-driver"], "journald")
        self.assertEqual(ra["bip"], BIEN["onebee_box_docker_cau"])
        self.assertEqual(ra["default-address-pools"], [{"base": BIEN["onebee_box_docker_dai"], "size": 24}])

    def test_chi_dung_dich_vu_va_khoi_dong_lai_docker_khi_dai_doi(self):
        i_dung, dung = self.tim("docker compose down")
        i_ghi, ghi = self.tim('"dest": "/etc/docker/daemon.json"')
        i_lai, lai = self.tim('"state": "restarted"')
        self.assertLess(i_dung, i_ghi)   # dừng trước khi ghi: lỗi giữa chừng thì lần chạy sau vẫn làm lại
        self.assertLess(i_ghi, i_lai)
        for v in (dung, ghi):
            self.assertIn("onebee_docker_moi != onebee_docker_cu", str(v["when"]))
        self.assertIn("onebee_docker_ghi is changed", str(lai["when"]))
        self.assertNotIn("-v", dung["ansible.builtin.command"].split())   # không xóa dữ liệu


if __name__ == "__main__":
    unittest.main()
