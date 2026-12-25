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
[[ "$1" == sao-luu ]] || {{ bash {t}/kho/box/onebee-sao-luu-truoc-nang-cap.sh 2>&1 | cat; exit "${{PIPESTATUS[0]}}"; }}
set -e
echo "$*" >> {t}/lenh.log
echo "${{RESTIC_PASSWORD_FILE-}}${{RESTIC_REPOSITORY-}}" >> {t}/bien-lot.log
export RESTIC_REPOSITORY={t}/sao-luu/restic-box RESTIC_PASSWORD=mk-kho
[[ ! -e {t}/loi ]] || {{ echo "LỖI: Ổ dữ liệu Box đã dùng 95%" >&2; exit 1; }}
[[ ! -e {t}/khong-chup ]] || exit 0
date +%s%N > {t}/du-lieu/csdl/tep; date +%s%N > {t}/du-lieu/chung/tep
restic backup -q --tag onebee-box --tag csdl {t}/du-lieu/csdl
[[ -e {t}/thieu-chung ]] || restic backup -q --tag onebee-box --tag chung {t}/du-lieu/chung
[[ -e {t}/thieu-phong ]] || restic backup -q --tag onebee-box --tag phong-ke-toan {t}/du-lieu/phong
restic forget -q --tag onebee-box --keep-tag truoc-nang-cap --prune --keep-daily 7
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
        ghi(f"{t}/lib/common.sh", f'die() {{ exit 9; }}\nBACKUP_O_NGOAI="false"\nBACKUP_REPO="{self.kho}"\nSECRETS="{t}/bi-mat"\n'
            f'PHONG_DIR="{t}/phong-ban"\nds_ma_phong() {{ echo ke-toan; echo chua-co-thu-muc; }}\n')
        os.makedirs(f"{t}/phong-ban/ke-toan")
        ghi(f"{t}/lib/sao-luu.sh", "# ban 2.3.4\n")
        ghi(f"{t}/systemd/onebee-box-sao-luu.timer", "")
        ghi(f"{t}/bi-mat/restic-box", "mk-kho")
        ghi(f"{t}/onebee-box", LENH_GIA.format(t=t), 0o755)
        ghi(f"{t}/bin/logger", f'#!/bin/sh\necho "$*" >> {t}/logger.log\n', 0o755)
        self.env = dict(os.environ, PATH=f"{t}/bin:{os.environ['PATH']}", RESTIC_CACHE_DIR=f"{t}/cache")
        self.env.pop("ONEBEE_BO_QUA_SAO_LUU", None)
        self.restic("init")

    def cai_xong(self):
        """Phần onebee-box-install.sh làm khi Ansible chạy xong."""
        self.chay_script("cai-xong")

    def dau(self):
        p = f"{self.t}/varlib/ap-dung-do-dang"
        return dict(d.split("=", 1) for d in doc(p).splitlines()) if os.path.exists(p) else {}

    def lui_dau(self, giay):
        p = f"{self.t}/varlib/ap-dung-do-dang"
        ghi(p, re.sub(r"bat-dau=(\d+)", lambda m: f"bat-dau={int(m[1]) - giay}", doc(p)))

    def chup_dem(self, truoc_gio, phong=True):
        """Bộ bản sao lưu đêm đã có sẵn trong kho, chụp cách đây truoc_gio giờ."""
        luc = time.time() - truoc_gio * 3600
        for i, d in enumerate(("csdl", "chung", "phong")[:3 if phong else 2]):
            self.restic("backup", "-q", "--tag", "onebee-box", "--tag", "phong-ke-toan" if d == "phong" else d,
                        "--time", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(luc + i)), f"{self.t}/du-lieu/{d}")
        return {b["id"] for b in json.loads(self.restic("snapshots", "--json"))}

    def goc(self, the="truoc-nang-cap"):
        return {b.get("original") or b["id"] for b in self.co_the(the)}

    def goi_qua_lenh_box(self, lenh):
        """xoay-khoa… giữ khóa sao lưu lúc gọi bộ cài; lệnh bản cũ không báo gì cho bộ cài nên script phải tự nhận ra."""
        r = subprocess.run([f"{self.t}/onebee-box", lenh, "--box"], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def phien_ban(self, v):
        ghi(f"{self.t}/kho/box/ansible/group_vars/all.yml", f'onebee_box_version: "{v}"\n')

    def restic(self, *a):
        return subprocess.run(["restic", *a], env=dict(self.env, RESTIC_REPOSITORY=self.kho, RESTIC_PASSWORD="mk-kho"),
                              check=True, capture_output=True, text=True).stdout

    def chay(self, ma=0, **env):
        return self.chay_script(ma=ma, **env)

    def chay_script(self, *ts, ma=0, **env):
        r = subprocess.run(["bash", self.sh, *ts], env=dict(self.env, **env), capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, ma, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def co_the(self, the="truoc-nang-cap"):
        return json.loads(self.restic("snapshots", "--json", "--tag", the)) or []

    def lan_sao_luu(self):
        p = f"{self.t}/lenh.log"
        return len(doc(p).splitlines()) if os.path.exists(p) else 0

    def lan_nang_cap(self):
        return sorted({x for b in self.co_the() for x in b["tags"] if x.startswith("nang-cap-")})

    def test_gan_the_cho_du_ban_moi_va_khong_dong_toi_ban_cu(self):
        self.restic("backup", "-q", "--tag", "onebee-box", "--tag", "csdl", "--time", "2020-01-01 00:00:00", f"{self.t}/du-lieu/csdl")
        self.chay()
        ban = self.co_the()
        self.assertEqual({x for b in ban for x in b["tags"] if not x.startswith("nang-cap-")},
                         {"onebee-box", "csdl", "chung", "phong-ke-toan", "truoc-nang-cap"})
        self.assertEqual(len(ban), 3)
        self.assertFalse([b for b in ban if b["time"].startswith("2020")])
        self.assertEqual(os.stat(f"{self.t}/varlib/ap-dung-do-dang").st_mode & 0o777, 0o600)
        # Biến kho của Box lọt sang thì kho từng máy trạm bị mở bằng sai mật khẩu → báo nhầm máy bị giả mạo
        self.assertEqual(doc(f"{self.t}/bien-lot.log"), "\n")

    def test_cai_xong_roi_chay_lai_cung_ban_thi_thoi_doi_tep_thi_sao_luu(self):
        self.chay()
        self.cai_xong()
        self.assertEqual(self.dau(), {})
        self.assertIn("không đổi", self.chay())
        self.cai_xong()
        self.assertIn("không đổi", self.chay())
        self.assertEqual(self.lan_sao_luu(), 1)
        self.cai_xong()
        ghi(f"{self.t}/kho/desktop/ansible/roles/a.yml", "a: 2\n")                   # bộ cài Box dùng cả vai trò của desktop
        self.chay()
        self.assertEqual(self.lan_sao_luu(), 2)

    def test_box_da_ve_ban_cu_roi_nang_lai_thi_sao_luu(self):
        self.chay()
        ghi(f"{self.t}/lib/sao-luu.sh", "# ban moi\n")
        self.cai_xong()
        ghi(f"{self.t}/lib/sao-luu.sh", "# ban 2.3.4\n")                              # bộ cài cũ không biết tệp ghi nhận của bản mới
        self.chay()
        self.assertEqual(self.lan_sao_luu(), 2)

    def test_ban_co_the_song_qua_lan_don_va_khoi_phuc_duoc(self):
        self.chay()
        ban = next(b for b in self.co_the() if "csdl" in b["tags"])
        cu = doc(f"{self.t}/du-lieu/csdl/tep")
        env = dict(self.env, RESTIC_REPOSITORY=self.kho, RESTIC_PASSWORD="mk-kho")
        subprocess.run([f"{self.t}/onebee-box", "sao-luu"], env=env, check=True, capture_output=True)   # mỗi ngày giữ bản cuối: chỉ thẻ mới giữ được
        self.assertIn(ban["id"], [b["id"] for b in self.co_the()])
        self.restic("restore", ban["id"], "--target", f"{self.t}/ra")
        self.assertEqual(doc(f"{self.t}/ra{self.t}/du-lieu/csdl/tep"), cu)

    def gan_lan_cu(self, ngay):
        lan = time.strftime("nang-cap-%Y%m%d-%H%M%S", time.localtime(time.time() - ngay * 86400))
        self.restic("backup", "-q", "--tag", f"onebee-box,csdl,truoc-nang-cap,{lan}", f"{self.t}/du-lieu/csdl")
        return lan

    def test_go_the_theo_tuoi_nhung_luon_giu_ba_lan_gan_nhat(self):
        cu = [self.gan_lan_cu(n) for n in (90, 80, 70, 60)]
        self.chay()
        moi = self.dau()["lan"]
        self.assertEqual(self.lan_nang_cap(), sorted([cu[2], cu[3], moi]))

    def test_sua_cau_hinh_nhieu_lan_khong_day_mat_ban_truoc_nang_cap(self):
        gan = [self.gan_lan_cu(n) for n in (20, 5, 4, 3, 2)]
        self.chay()
        self.assertEqual(self.lan_nang_cap(), sorted([*gan, self.dau()["lan"]]))

    def test_ban_mang_the_cua_ca_lan_cu_lan_moi_thi_khong_bi_go(self):
        cu = [self.gan_lan_cu(n) for n in (90, 3, 2, 1)]
        ban = self.co_the(cu[0])[0]["id"]
        self.restic("tag", "--add", time.strftime("nang-cap-%Y%m%d-000000"), ban)
        self.chay()
        self.assertIn(cu[0], self.lan_nang_cap())

    def test_sao_luu_loi_hoac_thieu_ban_thi_dung_va_khong_ghi_dau(self):
        for co, chu in (("loi", "không thành công"), ("khong-chup", "không có đủ bản mới"), ("thieu-chung", "không có đủ bản mới"),
                        ("thieu-phong", "Phòng ke-toan không có")):
            with self.subTest(co):
                ghi(f"{self.t}/{co}", "")
                ra = self.chay(1)
                self.assertIn(chu, ra)
                self.assertIn("ONEBEE_BO_QUA_SAO_LUU=1", ra)
                self.assertEqual(self.dau(), {})
                os.remove(f"{self.t}/{co}")

    def test_restic_tag_khong_gan_duoc_ma_van_bao_thanh_cong_thi_dung(self):
        that = shutil.which("restic")
        ghi(f"{self.t}/bin/restic", f'#!/bin/sh\n[ "$1" != tag ] || exit 0\nexec {that} "$@"\n', 0o755)
        self.assertIn("chưa mang thẻ", self.chay(1))
        self.assertEqual(self.dau(), {})

    def test_cai_lan_dau_hong_roi_sua_cau_hinh_van_cai_tiep_duoc(self):
        os.remove(f"{self.t}/systemd/onebee-box-sao-luu.timer")
        self.chay()
        ghi(f"{self.t}/systemd/onebee-box-sao-luu.timer", "")
        ghi(f"{self.t}/loi", "")                                                       # dịch vụ chưa dựng xong nên chưa sao lưu được
        for giay in (0, 90000):                                                        # kể cả để vài hôm mới cài tiếp
            self.lui_dau(giay)
            self.phien_ban(f"2.3.{giay}")
            self.chay()
        self.assertEqual(self.lan_sao_luu(), 0)
        self.cai_xong()
        self.assertIn("không đổi", self.chay())

    def test_cai_lan_dau_hong_o_buoc_cuoi_ma_box_van_dung_thi_van_sao_luu(self):
        os.remove(f"{self.t}/systemd/onebee-box-sao-luu.timer")
        self.chay()
        ghi(f"{self.t}/systemd/onebee-box-sao-luu.timer", "")
        self.chup_dem(30)                                                              # Box chạy thật, lịch sao lưu đêm vẫn đều
        self.lui_dau(60 * 86400)
        self.phien_ban("2.4.0")
        self.chay()
        self.assertEqual((self.lan_sao_luu(), len(self.goc())), (1, 3))

    def test_khoa_restic_mo_coi_khong_chan_nang_cap(self):
        bk = subprocess.Popen(["restic", "backup", "--stdin", "--tag", "x"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              env=dict(self.env, RESTIC_REPOSITORY=self.kho, RESTIC_PASSWORD="mk-kho"))
        for _ in range(100):
            if os.listdir(f"{self.kho}/locks"):
                break
            time.sleep(0.1)
        bk.kill()
        bk.communicate()
        self.assertTrue(os.listdir(f"{self.kho}/locks"))
        self.chay()
        self.assertEqual(len(self.goc()), 3)

    def test_chua_co_kho_thi_canh_bao_va_chay_lai_khong_bi_chan(self):
        shutil.rmtree(self.kho)
        self.assertIn("CHƯA có kho", self.chay())
        self.restic("init")                                                            # bộ cài kịp tạo kho rồi hỏng ở bước sau
        ghi(f"{self.t}/loi", "")
        self.assertIn("KHÔNG có bản sao lưu nào", self.chay())
        self.assertEqual(self.lan_sao_luu(), 0)

    def test_o_ngoai_chua_gan_thi_dung_ke_ca_ban_cu_chua_co_bien_o_ngoai(self):
        nd = doc(f"{self.t}/lib/common.sh")
        for moi in ('BACKUP_O_NGOAI="true"\n', ""):
            with self.subTest(moi):
                ghi(f"{self.t}/lib/common.sh", re.sub(r"BACKUP_O_NGOAI=.*\n", moi, nd))
                self.assertIn("Chưa gắn ổ", self.chay(1))
                self.assertEqual(self.lan_sao_luu(), 0)

    def test_cai_hong_roi_sua_va_chay_lai_thi_giu_nguyen_ban_tot(self):
        self.chay()
        tot, dau = self.goc(), self.dau()
        for i in range(3):                                                             # Ansible hỏng, kỹ thuật sửa cấu hình rồi chạy lại
            self.phien_ban(f"2.4.{i}")
            self.assertIn("còn nguyên", self.chay())
        self.assertEqual((self.lan_sao_luu(), self.goc()), (1, tot))
        self.assertEqual({k: self.dau()[k] for k in ("lan", "bat-dau")}, {k: dau[k] for k in ("lan", "bat-dau")})
        self.cai_xong()
        self.assertIn("không đổi", self.chay())                                        # ghi nhận đúng bản vừa cài xong, không phải bản đầu

    def test_cai_hong_de_qua_mot_ngay_thi_chup_lai_ke_ca_cung_ban(self):
        for n in (90, 80, 70, 60):
            self.gan_lan_cu(n)
        self.chup_dem(1)
        self.chay(ONEBEE_BO_QUA_SAO_LUU="1")
        self.lui_dau(90000)
        self.chay()
        self.assertEqual(self.lan_sao_luu(), 1)
        self.assertEqual(len(self.lan_nang_cap()), 5)                                  # còn dở nên chưa gỡ thẻ của lần nào

    def test_lich_don_ban_cu_xoa_mat_the_thi_gan_lai_cho_ban_dem_truoc_do(self):
        dem = self.chup_dem(30)
        self.chay()
        self.restic("forget", *[b["id"] for b in self.co_the()])                       # lệnh 2.3.4 dọn lúc 23:00, chưa biết giữ theo thẻ
        self.lui_dau(3600)
        self.restic("backup", "-q", "--tag", "onebee-box,csdl", f"{self.t}/du-lieu/csdl")   # bản chụp SAU khi đã cài dở
        self.restic("backup", "-q", "--tag", "onebee-box,chung", f"{self.t}/du-lieu/chung")
        ra = self.chay()
        self.assertNotIn("còn nguyên", ra)
        self.assertIn("bản sao lưu gần nhất trước đó", ra)
        self.assertEqual(self.goc(), dem)
        self.assertIn("còn nguyên", self.chay())
        self.assertEqual(self.lan_sao_luu(), 1)

    def test_kho_tam_vang_thi_khong_quen_ban_truoc_nang_cap(self):
        self.chup_dem(30)
        self.chay()
        dau, tot = self.dau(), self.goc()
        os.rename(self.kho, f"{self.kho}.vang")
        self.assertIn("KHÔNG chắc", self.chay())
        os.rename(f"{self.kho}.vang", self.kho)
        self.assertIn("còn nguyên", self.chay())
        self.assertEqual((self.dau()["lan"], self.goc()), (dau["lan"], tot))

    def test_bo_qua_roi_cai_hong_thi_khong_gan_the_cho_trang_thai_do(self):
        cu = self.chup_dem(30)
        dem = self.chup_dem(6) - cu
        self.chay(ONEBEE_BO_QUA_SAO_LUU="1")
        self.chay()
        self.assertEqual((self.goc(), self.lan_sao_luu()), (dem, 0))

    def test_lenh_box_dang_ap_dung_goi_bo_cai_moi_thi_gan_the_ban_dem(self):
        dem = self.chup_dem(8)
        for lenh in ("xoay-khoa", "tat-sso-tam", "bat-sso-lai"):
            self.phien_ban(f"2.4.0-{lenh}")
            self.assertIn(f"({lenh})", self.goi_qua_lenh_box(lenh))
            self.assertEqual((self.dau()["viec"], self.goc(), self.lan_sao_luu()), (lenh, dem, 0))
            self.cai_xong()
        # Lệnh áp dụng hỏng, lấy bản khác về chạy tay: vẫn trỏ tới bản tốt có thật, không báo suông
        self.phien_ban("2.5.0")
        self.goi_qua_lenh_box("xoay-khoa")
        self.phien_ban("2.6.0")
        self.assertIn("còn nguyên", self.chay())
        self.assertEqual((self.goc(), self.lan_sao_luu()), (dem, 0))

    def test_xoay_khoa_cung_ban_ma_hong_thi_lan_sua_sau_khong_bi_chan(self):
        self.chay()
        self.cai_xong()
        lan = self.lan_sao_luu()
        self.assertIn("không đổi", self.goi_qua_lenh_box("xoay-khoa"))
        self.assertEqual(self.dau()["viec"], "xoay-khoa")
        ghi(f"{self.t}/loi", "")                                                       # dịch vụ hỏng vì khóa mới chưa áp dụng xong
        self.phien_ban("2.3.5")
        self.chay()
        self.assertEqual(self.lan_sao_luu(), lan)

    def test_bien_bo_qua_chi_nhan_gia_tri_1(self):
        self.chay(1, ONEBEE_BO_QUA_SAO_LUU="0")
        self.assertIn("BỎ QUA", self.chay(ONEBEE_BO_QUA_SAO_LUU="1"))
        self.assertIn("bỏ qua sao lưu", doc(f"{self.t}/logger.log"))
        self.assertEqual((self.lan_sao_luu(), self.dau()["viec"]), (0, "bo-qua"))
        # Đang dở mà bỏ qua: không quên bản sao lưu đã có của lần dở
        self.lui_dau(90000)
        self.chay()
        lan = self.dau()["lan"]
        self.chay(ONEBEE_BO_QUA_SAO_LUU="1")
        self.assertEqual((self.dau()["viec"], self.dau()["lan"]), ("nang-cap", lan))


class BoCaiGoiSaoLuu(unittest.TestCase):
    def test_sao_luu_dung_truoc_ansible_va_loi_thi_dung_bo_cai(self):
        nd = doc(f"{ROOT}/box/onebee-box-install.sh")
        goi = re.search(r'^bash "\$\{SCRIPT_DIR\}/onebee-sao-luu-truoc-nang-cap\.sh" .*\|\| die ', nd, re.M)
        self.assertTrue(goi)
        self.assertLess(goi.start(), nd.index("ansible-playbook site.yml"))
        self.assertIn("set -euo pipefail", nd)                                        # lỗi không bị "| tee" nuốt
        xong = re.search(r'^if \[\[ \$\{status\} -eq 0 \]\]; then\n(.*?)^else', nd, re.M | re.S)
        self.assertIn('onebee-sao-luu-truoc-nang-cap.sh" cai-xong', xong[1])           # chỉ ghi nhận khi Ansible chạy xong
        self.assertEqual(nd.count("cai-xong"), 1)

    def test_kho_may_tram_khong_theo_the(self):
        """Thẻ do máy trạm tự đặt được: nếu kho máy trạm cũng giữ theo thẻ thì máy bị chiếm có thể làm đầy ổ Box."""
        nd = doc(f"{ROOT}/box/ansible/roles/box-stack/templates/onebee-box-sao-luu.sh.j2")
        self.assertEqual(re.findall(r"^.*restic forget.*--keep-tag.*$", nd, re.M),
                         ['  restic forget --retry-lock 5m --tag onebee-box --keep-tag truoc-nang-cap --prune "${KEEP_BOX[@]}"'])


if __name__ == "__main__":
    unittest.main()
