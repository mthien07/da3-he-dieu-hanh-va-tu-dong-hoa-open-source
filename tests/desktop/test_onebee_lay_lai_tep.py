#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm hai lệnh nhân viên chạy qua pkexec không cần mật khẩu quản trị: onebee-lay-lai-tep (lấy lại tệp của chính mình) và
onebee-kich-hoat-tu-xa (nút Kích hoạt bằng mã), cùng chính sách polkit của chúng.
- Kiểm đầu vào: chạy bằng người dùng thường, restic / onebee-cong-tac giả.
- Lấy lại tệp thật (đổi chủ, chép bằng setpriv dưới danh tính người dùng, chống liên kết mềm): cần root + useradd + setpriv
  (chạy trong container Ubuntu 24.04 / Mint 22.3; máy khác tự bỏ qua).
Chạy: python3 -m unittest tests.desktop.test_onebee_lay_lai_tep"""
import json
import os
import pwd
import shutil
import stat
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
ROLES = os.path.join(ROOT, "desktop/ansible/roles")
LAY_LAI = os.path.join(ROLES, "backup-client/files/onebee-lay-lai-tep")
KICH_HOAT = os.path.join(ROLES, "ket-noi-box/files/onebee-kich-hoat-tu-xa")
PY = shutil.which("python3") or "python3"
NHAN_VIEN = "nvthu"

# restic giả: snapshots / ls / restore theo dữ liệu mẫu trong ${RESTIC_GIA}; ghi lại tham số dòng lệnh
RESTIC_GIA = r'''#!/usr/bin/env bash
echo "$*" >> "${RESTIC_GIA_LOG:-/dev/null}"
case "$1" in
  snapshots)
    a='{"id":"aaaaaaaa11111111","time":"2026-11-28T05:00:00.123456789Z"}'; b='{"id":"bbbbbbbb22222222","time":"2026-11-29T05:00:00Z"}'
    case "$3" in aaaa*) echo "[$a]" ;; bbbb*) echo "[$b]" ;; *) echo "[$a,$b]" ;; esac ;;
  ls)
    # Như restic thật: không có --recursive thì chỉ liệt kê mục nằm ngay trong thư mục đã chỉ
    nha="${*: -1}"; de_quy=0
    for a in "$@"; do [[ "$a" == --recursive ]] && de_quy=1; done
    echo '{"struct_type":"snapshot","id":"x"}'
    for p in "Tai lieu" "Tai lieu/bao-cao.docx" "Tai lieu/Bao Cao Quy.xlsx" ".cache/rac" ".local/share/Trash/files/x"; do
      [[ ${de_quy} == 1 || "$p" != */* ]] || continue
      t=file; [[ "$p" == "Tai lieu" ]] && t=dir
      printf '{"name":"%s","type":"%s","path":"%s/%s","size":10,"mtime":"2026-11-27T10:00:00Z"}\n' "${p##*/}" "$t" "$nha" "$p"
    done
    echo '{"name":"khac","type":"file","path":"/home/nguoi-khac/bi-mat.txt","size":1}'
    ;;
  restore)
    shift 2; [[ "$1" == --target ]] && dich="$2"; shift 2
    while [[ $# -gt 0 ]]; do
      [[ "$1" == --include ]] && { mkdir -p "$(dirname "${dich}$2")"; echo "noi dung cu cua $2" > "${dich}$2"; }
      shift 2
    done ;;
esac
'''


def chay(lenh, env, *args):
    r = subprocess.run([PY, lenh, *args], env=env, capture_output=True, text=True, timeout=60)
    return r.returncode, (json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}), r.stderr


class ChinhSachPolkit(unittest.TestCase):
    def kiem(self, tep, action, exec_path):
        goc = ET.parse(tep).getroot()
        a = goc.find("action")
        self.assertEqual(a.get("id"), action)
        mac_dinh = a.find("defaults")
        self.assertEqual((mac_dinh.findtext("allow_any"), mac_dinh.findtext("allow_inactive"), mac_dinh.findtext("allow_active")),
                         ("no", "no", "yes"))
        self.assertEqual([x.text for x in a.findall("annotate") if x.get("key") == "org.freedesktop.policykit.exec.path"], [exec_path])

    def test_hai_chinh_sach_chi_cho_nguoi_dang_ngoi_tai_may(self):
        self.kiem(os.path.join(ROLES, "backup-client/files/vn.onebee.lay-lai-tep.policy"), "vn.onebee.lay-lai-tep",
                  "/usr/local/bin/onebee-lay-lai-tep")
        self.kiem(os.path.join(ROLES, "ket-noi-box/files/vn.onebee.kich-hoat-tu-xa.policy"), "vn.onebee.kich-hoat-tu-xa",
                  "/usr/local/bin/onebee-kich-hoat-tu-xa")

    def test_bo_cai_dat_dung_cho_va_khong_mo_onebee_cong_tac(self):
        bc = open(os.path.join(ROLES, "backup-client/tasks/main.yml"), encoding="utf-8").read()
        self.assertIn("dest: /usr/share/polkit-1/actions/vn.onebee.lay-lai-tep.policy", bc)
        self.assertIn("dest: /usr/local/bin/onebee-lay-lai-tep", bc)
        kn = open(os.path.join(ROLES, "ket-noi-box/tasks/main.yml"), encoding="utf-8").read()
        self.assertIn("dest: /usr/share/polkit-1/actions/vn.onebee.kich-hoat-tu-xa.policy", kn)
        self.assertIn("onebee-kich-hoat-tu-xa]", kn)
        for f in os.listdir(os.path.join(ROLES, "ket-noi-box/files")):
            if f.endswith(".policy"):
                self.assertNotIn("/usr/local/bin/onebee-cong-tac<", open(os.path.join(ROLES, "ket-noi-box/files", f), encoding="utf-8").read())


class LayLaiTepKiemDauVao(unittest.TestCase):
    """Không cần root: các đường từ chối xảy ra trước khi đụng tới tệp nào."""

    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.t)
        open(f"{self.t}/restic", "w").write(RESTIC_GIA)
        os.chmod(f"{self.t}/restic", 0o755)
        open(f"{self.t}/may-tram.env", "w").write('MAY_TRAM=kt-01\nRESTIC_REPOSITORY=rest:http://x/kt-01/\nRESTIC_PASSWORD="mk"\n')
        self.env = dict(os.environ, ONEBEE_LAY_LAI_CONF=f"{self.t}/may-tram.env", ONEBEE_RESTIC=f"{self.t}/restic",
                        ONEBEE_LAY_LAI_GOC_NHA=os.path.dirname(pwd.getpwuid(os.getuid()).pw_dir), RESTIC_GIA_LOG=f"{self.t}/restic.log")

    def test_khong_co_pkexec_uid_hoac_tai_khoan_he_thong_thi_tu_choi(self):
        env = dict(self.env)
        env.pop("PKEXEC_UID", None)
        ma, kq, _ = chay(LAY_LAI, env, "ban")
        self.assertEqual((ma, kq["loi"]), (1, "Công cụ này chỉ chạy từ Trung tâm OneBee."))
        for uid in ("0", "999", "abc", ""):
            ma, kq, _ = chay(LAY_LAI, dict(self.env, PKEXEC_UID=uid), "ban")
            self.assertEqual(ma, 1, uid)
        self.assertFalse(os.path.exists(f"{self.t}/restic.log"))

    @unittest.skipUnless(os.getuid() >= 1000, "cần tài khoản thường uid ≥ 1000 (hoặc chạy bài kiểm bằng root trong container)")
    def test_danh_sach_ban_va_tim_chi_trong_thu_muc_nha(self):
        env = dict(self.env, PKEXEC_UID=str(os.getuid()))
        ma, kq, _ = chay(LAY_LAI, env, "ban")
        self.assertEqual(ma, 0)
        self.assertEqual([b["ma"] for b in kq["ban"]], ["bbbbbbbb22222222", "aaaaaaaa11111111"])
        ma, kq, _ = chay(LAY_LAI, env, "tim", "bbbbbbbb22222222", "bao")
        self.assertEqual([m["duong"] for m in kq["muc"]], ["Tai lieu/bao-cao.docx", "Tai lieu/Bao Cao Quy.xlsx"])
        ma, kq, _ = chay(LAY_LAI, env, "tim", "bbbbbbbb22222222")
        self.assertNotIn(".cache/rac", [m["duong"] for m in kq["muc"]])
        self.assertFalse(any("nguoi-khac" in m["duong"] for m in kq["muc"]))

    @unittest.skipUnless(os.getuid() >= 1000, "cần tài khoản thường uid ≥ 1000")
    def test_duong_dan_va_ma_ban_sai_bi_tu_choi_truoc_khi_khoi_phuc(self):
        env = dict(self.env, PKEXEC_UID=str(os.getuid()))
        for args in (("lay", "bbbbbbbb22222222", "../nguoi-khac/x"), ("lay", "bbbbbbbb22222222", "/etc/shadow"),
                     ("lay", "bbbbbbbb22222222", "a/../../b"), ("lay", "bbbbbbbb22222222", "a//b"), ("lay", "bbbbbbbb22222222", "."),
                     ("lay", "bbbbbbbb22222222", "a\nb"), ("lay", "latest", "a"), ("lay", "bbbbbbbb22222222;id", "a"),
                     ("tim", "--path=/", "x"), ("lay", "bbbbbbbb22222222", *["a"] * 201)):
            ma, kq, _ = chay(LAY_LAI, env, *args)
            self.assertEqual(ma, 1, args)
            self.assertIn("loi", kq)
        log = open(f"{self.t}/restic.log").read() if os.path.exists(f"{self.t}/restic.log") else ""
        self.assertNotIn("restore", log)


@unittest.skipUnless(os.geteuid() == 0 and shutil.which("useradd") and shutil.which("setpriv"), "cần root + useradd + setpriv")
class LayLaiTepThat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.mkdtemp()
        os.chmod(cls.t, 0o755)
        os.makedirs(f"{cls.t}/home")
        os.chmod(f"{cls.t}/home", 0o755)
        subprocess.run(["useradd", "-m", "-d", f"{cls.t}/home/{NHAN_VIEN}", "-s", "/usr/sbin/nologin", NHAN_VIEN], check=True)
        cls.pw = pwd.getpwnam(NHAN_VIEN)
        open(f"{cls.t}/restic", "w").write(RESTIC_GIA)
        os.chmod(f"{cls.t}/restic", 0o755)
        open(f"{cls.t}/may-tram.env", "w").write('RESTIC_REPOSITORY=rest:http://x/kt-01/\nRESTIC_PASSWORD="mk"\n')
        os.makedirs(f"{cls.t}/tam")
        cls.env = dict(os.environ, ONEBEE_LAY_LAI_CONF=f"{cls.t}/may-tram.env", ONEBEE_RESTIC=f"{cls.t}/restic",
                       ONEBEE_LAY_LAI_GOC_NHA=f"{cls.t}/home", ONEBEE_LAY_LAI_TAM=f"{cls.t}/tam", PKEXEC_UID=str(cls.pw.pw_uid))

    @classmethod
    def tearDownClass(cls):
        subprocess.run(["userdel", NHAN_VIEN], check=False)
        shutil.rmtree(cls.t)

    def setUp(self):
        dich = f"{self.pw.pw_dir}/Đã lấy lại"
        if os.path.islink(dich):
            os.unlink(dich)
        shutil.rmtree(dich, ignore_errors=True)

    def test_lay_lai_ve_thu_muc_rieng_dung_chu_khong_ghi_de(self):
        dich = f"{self.pw.pw_dir}/Đã lấy lại/2026-11-29 {self.gio()}/Tai lieu"
        os.makedirs(dich)
        open(f"{dich}/bao-cao.docx", "w").write("ban dang sua")
        subprocess.run(["chown", "-R", f"{NHAN_VIEN}:", f"{self.pw.pw_dir}/Đã lấy lại"], check=True)
        ma, kq, loi = chay(LAY_LAI, self.env, "lay", "bbbbbbbb22222222", "Tai lieu/bao-cao.docx", "Tai lieu/Bao Cao Quy.xlsx")
        self.assertEqual(ma, 0, (kq, loi))
        self.assertEqual(open(f"{dich}/bao-cao.docx").read(), "ban dang sua")              # không ghi đè tệp đang có
        self.assertIn("noi dung cu", open(f"{dich}/Bao Cao Quy.xlsx").read())
        self.assertEqual(os.stat(f"{dich}/Bao Cao Quy.xlsx").st_uid, self.pw.pw_uid)       # tệp thuộc nhân viên, không phải root
        self.assertEqual(os.listdir(f"{self.t}/tam"), [])                                  # thư mục tạm của root đã dọn

    def test_lien_ket_mem_tro_ra_ngoai_khong_ghi_duoc(self):
        cam = f"{self.t}/cua-root"
        os.makedirs(cam, exist_ok=True)
        os.chmod(cam, 0o755)
        os.symlink(cam, f"{self.pw.pw_dir}/Đã lấy lại")
        ma, kq, _ = chay(LAY_LAI, self.env, "lay", "bbbbbbbb22222222", "Tai lieu/bao-cao.docx")
        self.assertEqual(ma, 1)
        self.assertEqual(os.listdir(cam), [])                                              # không gì lọt vào thư mục của root
        self.assertEqual(os.listdir(f"{self.t}/tam"), [])

    def gio(self):
        import datetime
        return datetime.datetime(2026, 11, 29, 5, 0, tzinfo=datetime.timezone.utc).astimezone().strftime("%H%M")


class KichHoatTuXa(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.t)
        os.makedirs(f"{self.t}/run")
        open(f"{self.t}/cong-tac", "w").write('#!/usr/bin/env bash\necho "$*" > "$(dirname "$0")/goi.log"\ncp "$3" "$(dirname "$0")/khoa-nhan"\n'
                                              'rm -f "$3"\nexit 0\n')
        os.chmod(f"{self.t}/cong-tac", 0o755)
        self.env = dict(os.environ, PKEXEC_UID=str(os.getuid()), ONEBEE_LENH_CONG_TAC=f"{self.t}/cong-tac",
                        ONEBEE_KICH_HOAT_RUN=f"{self.t}/run")

    def tep_ma(self, noi_dung="abcDEF123-456_=.xyz", mode=0o600):
        p = f"{self.t}/ma"
        open(p, "w").write(noi_dung + "\n")
        os.chmod(p, mode)
        return p

    def chay(self, *args, env=None):
        return subprocess.run([PY, KICH_HOAT, *args], env=env or self.env, capture_output=True, text=True, timeout=30)

    def test_kich_hoat_chuyen_ma_qua_tep_cua_root_roi_xoa(self):
        p = self.tep_ma()
        r = self.chay("--khoa-tep", p, "--box-tu-xa", "100.92.1.5")
        self.assertEqual(r.returncode, 0, r.stderr)
        goi = open(f"{self.t}/goi.log").read().split()
        self.assertEqual((goi[0], goi[1], goi[3], goi[4]), ("bat", "--khoa-tep", "--box-tu-xa", "100.92.1.5"))
        self.assertTrue(goi[2].startswith(f"{self.t}/run/onebee-setup-key."))
        self.assertEqual(open(f"{self.t}/khoa-nhan").read(), "abcDEF123-456_=.xyz\n")
        self.assertFalse(os.path.exists(p))
        self.assertEqual(os.listdir(f"{self.t}/run"), [])

    def test_tu_choi_dau_vao_sai(self):
        p = self.tep_ma()
        for args in (("bat", "--khoa-tep", p), ("--khoa-tep", p, "--box-tu-xa", "192.168.1.2"), ("--khoa-tep", p, "--box-tu-xa", "100.92.1.5;id"),
                     ("--khoa", "abcdefgh123", "--box-tu-xa", "100.92.1.5"), ("--khoa-tep", p, "--box-tu-xa", "100.92.1.5", "--them")):
            self.assertNotEqual(self.chay(*args).returncode, 0, args)
        env = dict(self.env)
        env.pop("PKEXEC_UID")
        self.assertNotEqual(self.chay("--khoa-tep", p, "--box-tu-xa", "100.92.1.5", env=env).returncode, 0)
        self.assertFalse(os.path.exists(f"{self.t}/goi.log"))

    def test_chi_nhan_tep_rieng_0600_khong_phai_lien_ket_mem(self):
        p = self.tep_ma(mode=0o644)
        self.assertNotEqual(self.chay("--khoa-tep", p, "--box-tu-xa", "100.92.1.5").returncode, 0)
        os.chmod(p, 0o600)
        os.symlink(p, f"{self.t}/lien-ket")
        self.assertNotEqual(self.chay("--khoa-tep", f"{self.t}/lien-ket", "--box-tu-xa", "100.92.1.5").returncode, 0)
        self.assertNotEqual(self.chay("--khoa-tep", p, "--box-tu-xa", "100.92.1.5", env=dict(self.env, PKEXEC_UID="12345")).returncode, 0)
        self.assertNotEqual(self.chay("--khoa-tep", self.tep_ma("co dau cach va ;"), "--box-tu-xa", "100.92.1.5").returncode, 0)
        self.assertFalse(os.path.exists(f"{self.t}/goi.log"))


if __name__ == "__main__":
    unittest.main()
