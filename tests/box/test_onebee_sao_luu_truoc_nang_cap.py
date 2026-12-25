#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Sao lưu trước nâng cấp (box/onebee-sao-luu-truoc-nang-cap.sh) với restic THẬT và lệnh onebee-box giả. Chạy: python3 -m unittest"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")
LENH_GIA = """#!/bin/bash
set -e
echo "$*" >> {t}/lenh.log
echo "${{RESTIC_PASSWORD_FILE-}}${{RESTIC_REPOSITORY-}}" >> {t}/bien-lot.log
export RESTIC_REPOSITORY={t}/sao-luu/restic-box RESTIC_PASSWORD=mk-kho
[[ ! -e {t}/loi ]] || {{ echo "LỖI: Ổ dữ liệu Box đã dùng 95%" >&2; exit 1; }}
[[ ! -e {t}/khong-chup ]] || exit 0
date +%s%N > {t}/du-lieu/csdl/tep; date +%s%N > {t}/du-lieu/chung/tep
restic backup -q --tag onebee-box --tag csdl {t}/du-lieu/csdl
[[ -e {t}/thieu-chung ]] || restic backup -q --tag onebee-box --tag chung {t}/du-lieu/chung
restic backup -q --tag onebee-box --tag phong-ke-toan {t}/du-lieu/phong
restic forget -q --tag onebee-box --keep-tag truoc-nang-cap --prune --keep-daily 1
"""


def doc(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def ghi(p, nd, quyen=0o644):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(nd)
    os.chmod(p, quyen)


@unittest.skipUnless(shutil.which("restic") and shutil.which("mountpoint"), "cần restic và mountpoint (Linux)")
class SaoLuuTruocNangCap(unittest.TestCase):
    def setUp(self):
        tam = tempfile.TemporaryDirectory()
        self.addCleanup(tam.cleanup)
        t = self.t = tam.name
        sh = doc(f"{ROOT}/box/onebee-sao-luu-truoc-nang-cap.sh")
        for cu, moi in (("/usr/local/lib/onebee-box", f"{t}/lib"), ("/usr/local/sbin/onebee-box", f"{t}/onebee-box"),
                        ("/var/lib/onebee-box", f"{t}/varlib"), ("/etc/systemd/system/", f"{t}/systemd/")):
            self.assertIn(cu, sh)
            sh = sh.replace(cu, moi)
        self.sh = f"{t}/kho/box/onebee-sao-luu-truoc-nang-cap.sh"
        ghi(self.sh, sh)
        ghi(f"{t}/kho/desktop/ansible/roles/a.yml", "a: 1\n")
        self.phien_ban("2.3.4")
        for d in ("csdl", "chung", "phong"):
            ghi(f"{t}/du-lieu/{d}/tep", d)
        self.kho = f"{t}/sao-luu/restic-box"
        ghi(f"{t}/lib/common.sh", f'die() {{ exit 9; }}\nBACKUP_O_NGOAI="false"\nBACKUP_REPO="{self.kho}"\nSECRETS="{t}/bi-mat"\n')
        ghi(f"{t}/systemd/onebee-box-sao-luu.timer", "")
        ghi(f"{t}/bi-mat/restic-box", "mk-kho")
        ghi(f"{t}/onebee-box", LENH_GIA.format(t=t), 0o755)
        ghi(f"{t}/bin/logger", f'#!/bin/sh\necho "$*" >> {t}/logger.log\n', 0o755)
        self.env = dict(os.environ, PATH=f"{t}/bin:{os.environ['PATH']}", RESTIC_CACHE_DIR=f"{t}/cache")
        self.env.pop("ONEBEE_BO_QUA_SAO_LUU", None)
        self.restic("init")

    def cai_xong(self):
        """onebee-box-install.sh làm việc này khi Ansible chạy xong."""
        os.remove(f"{self.t}/varlib/ap-dung-do-dang")

    def phien_ban(self, v):
        ghi(f"{self.t}/kho/box/ansible/group_vars/all.yml", f'onebee_box_version: "{v}"\n')

    def restic(self, *a):
        return subprocess.run(["restic", *a], env=dict(self.env, RESTIC_REPOSITORY=self.kho, RESTIC_PASSWORD="mk-kho"),
                              check=True, capture_output=True, text=True).stdout

    def chay(self, ma=0, **env):
        r = subprocess.run(["bash", self.sh], env=dict(self.env, **env), capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, ma, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def co_the(self, the="truoc-nang-cap"):
        return json.loads(self.restic("snapshots", "--json", "--tag", the)) or []

    def lan_sao_luu(self):
        p = f"{self.t}/lenh.log"
        return len(doc(p).splitlines()) if os.path.exists(p) else 0

    def da_ghi_van_tay(self):
        return os.path.exists(f"{self.t}/varlib/truoc-nang-cap")

    def test_gan_the_cho_du_ban_moi_va_khong_dong_toi_ban_cu(self):
        self.restic("backup", "-q", "--tag", "onebee-box", "--tag", "csdl", "--time", "2020-01-01 00:00:00", f"{self.t}/du-lieu/csdl")
        self.chay()
        ban = self.co_the()
        self.assertEqual({x for b in ban for x in b["tags"] if not x.startswith("nang-cap-")},
                         {"onebee-box", "csdl", "chung", "phong-ke-toan", "truoc-nang-cap"})
        self.assertEqual(len(ban), 3)
        self.assertFalse([b for b in ban if b["time"].startswith("2020")])
        self.assertEqual(os.stat(f"{self.t}/varlib/truoc-nang-cap").st_mode & 0o777, 0o600)
        # Biến kho của Box lọt sang thì kho từng máy trạm bị mở bằng sai mật khẩu → báo nhầm máy bị giả mạo
        self.assertEqual(doc(f"{self.t}/bien-lot.log"), "\n")

    def test_chay_lai_cung_ban_khong_sao_luu_nua_doi_tep_thi_sao_luu(self):
        self.chay()
        self.assertIn("không đổi", self.chay())
        self.assertEqual(self.lan_sao_luu(), 1)
        self.cai_xong()
        ghi(f"{self.t}/kho/desktop/ansible/roles/a.yml", "a: 2\n")                   # bộ cài Box dùng cả vai trò của desktop
        self.chay()
        self.assertEqual(self.lan_sao_luu(), 2)

    def test_ban_co_the_song_qua_lan_don_va_khoi_phuc_duoc(self):
        self.chay()
        ban = next(b for b in self.co_the() if "csdl" in b["tags"])
        cu = doc(f"{self.t}/du-lieu/csdl/tep")
        env = dict(self.env, RESTIC_REPOSITORY=self.kho, RESTIC_PASSWORD="mk-kho")
        subprocess.run([f"{self.t}/onebee-box", "sao-luu"], env=env, check=True, capture_output=True)   # keep-daily 1: chỉ thẻ mới giữ được
        self.assertIn(ban["id"], [b["id"] for b in self.co_the()])
        self.restic("restore", ban["id"], "--target", f"{self.t}/ra")
        self.assertEqual(doc(f"{self.t}/ra{self.t}/du-lieu/csdl/tep"), cu)

    def test_chi_giu_the_cua_ba_lan_nang_cap_gan_nhat(self):
        for i in range(4):
            self.phien_ban(f"3.0.{i}")
            self.chay()
            self.cai_xong()
            time.sleep(1.1)                                                           # thẻ của mỗi lần tính theo giây
        lan = {x for b in self.co_the() for x in b["tags"] if x.startswith("nang-cap-")}
        self.assertEqual(len(lan), 3)
        self.assertEqual(len(self.co_the()), 9)

    def test_sao_luu_loi_hoac_thieu_ban_thi_dung_va_khong_ghi_van_tay(self):
        for co, chu in (("loi", "không thành công"), ("khong-chup", "không có đủ bản mới"), ("thieu-chung", "không có đủ bản mới")):
            with self.subTest(co):
                ghi(f"{self.t}/{co}", "")
                ra = self.chay(1)
                self.assertIn(chu, ra)
                self.assertIn("ONEBEE_BO_QUA_SAO_LUU=1", ra)
                self.assertFalse(self.da_ghi_van_tay())
                os.remove(f"{self.t}/{co}")

    def test_restic_tag_khong_gan_duoc_ma_van_bao_thanh_cong_thi_dung(self):
        that = shutil.which("restic")
        ghi(f"{self.t}/bin/restic", f'#!/bin/sh\n[ "$1" != tag ] || exit 0\nexec {that} "$@"\n', 0o755)
        self.assertIn("chưa mang thẻ", self.chay(1))
        self.assertFalse(self.da_ghi_van_tay())

    def test_box_chua_cai_chi_ghi_van_tay(self):
        os.remove(f"{self.t}/systemd/onebee-box-sao-luu.timer")
        self.chay()
        self.assertEqual(self.lan_sao_luu(), 0)
        self.assertTrue(self.da_ghi_van_tay())

    def test_chua_co_kho_thi_canh_bao_va_di_tiep(self):
        shutil.rmtree(self.kho)
        self.assertIn("CHƯA có kho", self.chay())
        self.assertEqual(self.lan_sao_luu(), 0)
        self.assertFalse(self.da_ghi_van_tay())

    def test_o_ngoai_chua_gan_thi_dung_ke_ca_ban_cu_chua_co_bien_o_ngoai(self):
        nd = doc(f"{self.t}/lib/common.sh")
        for moi in ('BACKUP_O_NGOAI="true"\n', ""):
            with self.subTest(moi):
                ghi(f"{self.t}/lib/common.sh", re.sub(r"BACKUP_O_NGOAI=.*\n", moi, nd))
                self.assertIn("Chưa gắn ổ", self.chay(1))
                self.assertEqual(self.lan_sao_luu(), 0)

    def test_cai_hong_roi_sua_va_chay_lai_thi_giu_nguyen_ban_tot(self):
        self.chay()
        tot = {b["id"] for b in self.co_the()}
        for i in range(4):                                                             # Ansible hỏng, kỹ thuật sửa cấu hình rồi chạy lại
            self.phien_ban(f"2.4.{i}")
            self.assertIn("chưa xong", self.chay())
        self.assertEqual(self.lan_sao_luu(), 1)
        self.assertEqual({b["id"] for b in self.co_the()}, tot)
        # Để quá một ngày mới cài lại: chụp thêm nhưng chưa gỡ thẻ của lần nào
        for i in range(4):
            os.utime(f"{self.t}/varlib/ap-dung-do-dang", (time.time() - 90000,) * 2)
            self.phien_ban(f"2.5.{i}")
            time.sleep(1.1)
            self.chay()
        self.assertLessEqual(tot, {b["id"] for b in self.co_the()})

    def test_cai_lan_dau_hong_roi_sua_cau_hinh_van_cai_tiep_duoc(self):
        os.remove(f"{self.t}/systemd/onebee-box-sao-luu.timer")
        self.chay()
        ghi(f"{self.t}/systemd/onebee-box-sao-luu.timer", "")
        ghi(f"{self.t}/loi", "")                                                       # dịch vụ chưa dựng xong nên chưa sao lưu được
        self.phien_ban("2.3.5")
        self.chay()
        self.assertEqual(self.lan_sao_luu(), 0)

    def test_lenh_box_dang_ap_dung_goi_bo_cai_thi_khong_sao_luu(self):
        """xoay-khoa… giữ khóa sao lưu lúc gọi bộ cài; lệnh bản cũ không báo gì cho bộ cài nên phải tự nhận ra."""
        ghi(f"{self.t}/onebee-box", f"#!/usr/bin/env bash\necho x >> {self.t}/lenh.log\nbash {self.sh} 2>&1 | cat\nexit ${{PIPESTATUS[0]}}\n", 0o755)
        for lenh in ("xoay-khoa", "tat-sso-tam", "bat-sso-lai"):
            r = subprocess.run([f"{self.t}/onebee-box", lenh, "--box"], env=self.env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn(f"onebee-box {lenh}", r.stdout)
            self.assertEqual(doc(f"{self.t}/varlib/ap-dung-do-dang"), lenh + "\n")
            self.assertFalse(self.da_ghi_van_tay())
            self.cai_xong()
        ghi(f"{self.t}/onebee-box", LENH_GIA.format(t=self.t), 0o755)
        self.chay()                                                                    # người chạy tay sau đó: sao lưu bình thường
        self.assertEqual(len(self.co_the()), 3)

    def test_bien_bo_qua_chi_nhan_gia_tri_1(self):
        self.chay(1, ONEBEE_BO_QUA_SAO_LUU="0")
        self.assertIn("BỎ QUA", self.chay(ONEBEE_BO_QUA_SAO_LUU="1"))
        self.assertIn("bỏ qua sao lưu", doc(f"{self.t}/logger.log"))
        self.assertEqual(self.lan_sao_luu(), 0)
        self.assertFalse(self.da_ghi_van_tay())


class BoCaiGoiSaoLuu(unittest.TestCase):
    def test_sao_luu_dung_truoc_ansible_va_loi_thi_dung_bo_cai(self):
        nd = doc(f"{ROOT}/box/onebee-box-install.sh")
        goi = re.search(r'^bash "\$\{SCRIPT_DIR\}/onebee-sao-luu-truoc-nang-cap\.sh" .*\|\| die ', nd, re.M)
        self.assertTrue(goi)
        self.assertLess(goi.start(), nd.index("ansible-playbook site.yml"))
        self.assertIn("set -euo pipefail", nd)                                        # lỗi không bị "| tee" nuốt

    def test_kho_may_tram_khong_theo_the(self):
        """Thẻ do máy trạm tự đặt được: nếu kho máy trạm cũng giữ theo thẻ thì máy bị chiếm có thể làm đầy ổ Box."""
        nd = doc(f"{ROOT}/box/ansible/roles/box-stack/templates/onebee-box-sao-luu.sh.j2")
        self.assertEqual(re.findall(r"^.*restic forget.*--keep-tag.*$", nd, re.M),
                         ['  restic forget --retry-lock 5m --tag onebee-box --keep-tag truoc-nang-cap --prune "${KEEP_BOX[@]}"'])


if __name__ == "__main__":
    unittest.main()
