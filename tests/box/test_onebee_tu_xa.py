#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm lệnh duyệt / thu hồi / hết hạn máy trạm đi công tác (ADR 0008) mà KHÔNG cần Box thật:
dựng onebee-box từ mẫu .j2 (như check-diagnosis.sh), thay netbird/tailscale/conntrack/smbcontrol/onebee-tuong-lua/logger/htpasswd/apt-get
bằng lệnh GIẢ ghi lại lời gọi; openssl + CA riêng là THẬT. Chạy: python3 -m unittest tests.box.test_onebee_tu_xa"""
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest

import jinja2
import yaml

# Windows: system32 có bash.exe của WSL, CreateProcess ưu tiên nó trước PATH → chọn bash đúng bằng đường đầy đủ
BASH = shutil.which("bash") or "bash"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))

IP_BOX_VPN = "100.92.1.5"
IP_MAY = "100.92.1.7"
HOSTS_ALLOW_GOC = "127. 10. 172.16.0.0/12 192.168."
IP_KY_THUAT = "100.92.9.9"


def may_nb(ten="ketoan-01", ip=IP_MAY, **them):
    """Một mục trong peers.details của "netbird status --json"."""
    return dict({"fqdn": f"{ten}.netbird.cloud", "netbirdIp": ip, "status": "Connected",
                 "lastStatusUpdate": "2026-11-17T01:00:00Z"}, **them)


def nb_status(*may, **them):
    """Kết quả "netbird status --json" của Box: netbirdIp kèm /prefix, trường peers.details[]."""
    return dict({"netbirdIp": f"{IP_BOX_VPN}/16", "fqdn": "box.netbird.cloud", "management": {"connected": True},
                 "sshServer": {"enabled": False, "sessions": []},
                 "peers": {"total": len(may), "connected": len(may), "details": list(may)}}, **them)


NB_STATUS = nb_status(may_nb())


class TuXa(unittest.TestCase):
    DUYET = ("duyet-tu-xa", "ketoan-01")

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = cls.t = cls.tmp.name.replace("\\", "/")   # đường dẫn vào văn bản script — bash nuốt dấu \
        for d in ("lib", "bin", "secrets", "ssh", "box", "data", "log", "sim", "tu-xa", "apt", "mnt/onebee-sao-luu"):
            os.makedirs(f"{t}/{d}", exist_ok=True)
        cls.env = dict(os.environ, PATH=f"{t}/bin{os.pathsep}{os.environ['PATH']}", SIM=f"{t}/sim",
                       ONEBEE_AI_RAG_DB=f"{t}/data/ai-rag.sqlite3", PYTHONUTF8="1",
                       MSYS2_ARG_CONV_EXCL="*")   # Windows: Git-bash tự đổi "-subj /O=..." thành đường dẫn — tắt đi (Linux: vô hại)
        cls.dung_lenh()
        shutil.copy(f"{ROOT}/box/ansible/roles/box-stack/files/onebee-ca.sh", f"{t}/lib/onebee-ca.sh")
        shutil.copy(f"{ROOT}/box/ansible/roles/box-fleet/files/onebee-may-tram.py", f"{t}/lib/onebee-may-tram.py")
        shutil.copy(f"{ROOT}/box/ansible/roles/box-ai/files/onebee-ai-rag.py", f"{t}/lib/onebee-ai-rag.py")
        subprocess.run([BASH, f"{t}/lib/onebee-ca.sh", f"{t}/secrets/ca", "kiem-thu", "127.0.0.1"],
                       capture_output=True, env=cls.env, check=True)
        open(f"{t}/ssh/quan-tri.pub", "w").write("ssh-ed25519 AAAAtest-key quan-tri@box")
        # Lệnh giả ghi lại lời gọi vào ${SIM}/*.log
        gia = lambda ten, than: (open(f"{t}/bin/{ten}", "w", encoding="utf-8").write(f"#!/usr/bin/env bash\n{than}\n"),
                                 os.chmod(f"{t}/bin/{ten}", 0o755))
        # netbird giả: không có ${SIM}/nb-status.json = daemon không chạy (bản thật in lỗi và thoát 1)
        gia("netbird", 'case "$*" in\n'
                       '  "status --json") cat "${SIM}/nb-status.json" 2>/dev/null || { echo "Error: failed to connect to daemon" >&2; exit 1; } ;;\n'
                       '  *) exit 2 ;;\nesac')
        gia("tailscale", 'echo "$*" >> "${SIM}/tailscale.log"')
        gia("apt-get", 'echo "$*" >> "${SIM}/apt.log"; [[ "$1" != purge ]] || rm -f "${SIM}/ts-da-cai"')
        gia("dpkg-query", '[[ -e "${SIM}/ts-da-cai" ]] && printf "install ok installed" || exit 1')
        # ip giả: "route get <ip>" in cổng mạng từ ${SIM}/duong-<ip> (mặc định eth0); "addr show dev tailscale0" in dòng trong ${SIM}/ts0-addr
        gia("ip", 'if [[ "$*" == "route get "* ]]; then d=eth0; [[ ! -s "${SIM}/duong-$3" ]] || d="$(cat "${SIM}/duong-$3")"\n'
                  '  echo "$3 dev ${d} src 192.168.1.10 uid 0"; exit 0; fi\n'
                  'if [[ "$*" == *"addr show dev tailscale0"* ]]; then cat "${SIM}/ts0-addr" 2>/dev/null; exit 0; fi\nexit 0')
        # conntrack giả: ${SIM}/conntrack-rong = không có mục nào khớp (bản thật in ra stderr và thoát 1)
        gia("conntrack", 'echo "$*" >> "${SIM}/conntrack.log"; echo "conntrack $*" >> "${SIM}/thu-tu.log"\n'
                         'if [[ -e "${SIM}/conntrack-rong" ]]; then echo "conntrack v1.4.8 (conntrack-tools): 0 flow entries have been deleted." >&2; exit 1; fi\n'
                         'echo "conntrack v1.4.8 (conntrack-tools): 1 flow entries have been deleted." >&2')
        gia("smbcontrol", 'exit 0')
        gia("logger", 'echo "$*" >> "${SIM}/logger.log"')
        gia("systemctl", 'echo "$*" >> "${SIM}/systemctl.log"; u="${!#}"; [[ -e "${SIM}/dung-${u}" ]] && exit 3; exit 0')
        gia("onebee-tuong-lua", 'echo "$*" >> "${SIM}/tuong-lua.log"; echo "tuong-lua $*" >> "${SIM}/thu-tu.log"')
        gia("htpasswd", 'echo "$*" >> "${SIM}/htpasswd.log"')
        gia("flock", 'exit 0')
        gia("docker", 'exit 0')
        # install giả: msys từ chối chmod/chown trên thư mục (Linux thật dùng install gốc)
        gia("install", 'd=0; a=()\n'
                       'while [[ $# -gt 0 ]]; do case "$1" in\n'
                       '  -d) d=1 ;; -m) shift ;; -[ogp]) shift ;; -*) ;;\n'
                       '  *) a+=("$1") ;; esac; shift; done\n'
                       'if [[ $d == 1 ]]; then mkdir -p "${a[@]}"; else cp "${a[0]}" "${a[1]}"; fi')
        gia("chown", 'exit 0')   # msys không có nhóm 1000 (Linux thật vẫn dùng chown gốc)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def dung_lenh(cls):
        """Dựng lệnh onebee-box từ mẫu (như bộ cài Ansible), đường dẫn máy thật → thư mục tạm, bỏ kiểm quyền root."""
        tpl = f"{ROOT}/box/ansible/roles/box-stack/templates"
        v = yaml.safe_load(open(f"{ROOT}/box/ansible/group_vars/all.yml", encoding="utf-8"))
        v.update(onebee_box_secrets=f"{cls.t}/secrets", onebee_box_ssh_dir=f"{cls.t}/ssh", onebee_box_data=f"{cls.t}/data",
                 onebee_box_dir=f"{cls.t}/box", onebee_box_backup_repo=f"{cls.t}/mnt/onebee-sao-luu/restic-box",
                 onebee_box_ip="127.0.0.1", onebee_box_ma_don_vi="kiem-thu", onebee_box_vpn_ky_thuat=[IP_KY_THUAT])
        env = jinja2.Environment(keep_trailing_newline=True)
        env.filters.update(to_json=lambda x: json.dumps(x, ensure_ascii=False), quote=shlex_quote, bool=bool)
        t = cls.t

        def sua(s):
            return (s.replace("#!/usr/bin/env bash\n", f'#!/usr/bin/env bash\nexport PATH="{t}/bin:$PATH"\n', 1)
                     .replace("/usr/local/lib/onebee-box", f"{t}/lib")
                     .replace("/var/log/onebee-box", f"{t}/log")
                     .replace("/run/onebee-box-tu-xa.lock", f"{t}/lock-tu-xa")
                     .replace("/run/onebee-box.lock", f"{t}/lock")
                     .replace("/etc/onebee-box/tu-xa", f"{t}/tu-xa")
                     .replace("/etc/onebee-box/tuong-lua-tu-xa.conf", f"{t}/tuong-lua-tu-xa.conf")
                     .replace("/etc/onebee-box/samba-tu-xa.conf", f"{t}/samba-tu-xa.conf")
                     .replace("/usr/local/sbin/onebee-tuong-lua", f"{t}/bin/onebee-tuong-lua")
                     .replace("/etc/apt/sources.list.d/tailscale.list", f"{t}/apt/tailscale.list")
                     .replace("/usr/share/keyrings/tailscale-archive-keyring.gpg", f"{t}/apt/tailscale-archive-keyring.gpg")
                     .replace("[[ ${EUID} -eq 0 ]] ||", "[[ 1 -eq 1 ]] ||"))

        for src, dst in (("onebee-box-common.sh.j2", "lib/common.sh"), ("onebee-box-sao-luu.sh.j2", "lib/sao-luu.sh"),
                         ("onebee-box-tu-xa.sh.j2", "lib/tu-xa.sh"), ("onebee-box-chan-doan.sh.j2", "lib/chan-doan.sh"),
                         ("onebee-box.sh.j2", "bin/onebee-box")):
            duong = f"{tpl}/{src}"
            if not os.path.exists(duong):
                continue   # mẫu chưa viết (bài kiểm đang trượt) — onebee-box vẫn dựng được phần còn lại
            out = sua(env.from_string(open(duong, encoding="utf-8").read()).render(**v))
            open(f"{t}/{dst}", "w", encoding="utf-8").write(out)
        os.chmod(f"{t}/bin/onebee-box", 0o755)

    def setUp(self):
        # Xoá mọi trạng thái bài trước có thể làm bài sau thấy "không đổi": sim, lượt duyệt, hai tệp conf, dấu thu hồi, danh sách máy
        for d in ("sim", "tu-xa", "data/may-da-cap", "secrets/thu-hoi", "secrets/ca-da-dong-bo"):
            shutil.rmtree(f"{self.t}/{d}", ignore_errors=True)
        os.makedirs(f"{self.t}/sim", exist_ok=True)
        for f in ("tuong-lua-tu-xa.conf", "samba-tu-xa.conf"):
            duong = f"{self.t}/{f}"
            os.path.exists(duong) and os.remove(duong)
        for ten in os.listdir(f"{self.t}/secrets"):
            if ten.startswith("may-") or ten == "https-da-bat":
                os.remove(f"{self.t}/secrets/{ten}")

    def tep(self, *p):
        return os.path.join(self.t, *p)

    def chay(self, *args, stdin=None, env=None):
        stdin_tep = None
        if stdin is not None:
            stdin_tep = tempfile.TemporaryFile()
            stdin_tep.write(stdin.encode("utf-8"))   # ghi nhị phân: text mode của Windows dịch \n thành \r\n
            stdin_tep.seek(0)
        try:
            return subprocess.run([BASH, self.tep("bin/onebee-box"), *args], stdin=stdin_tep, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", env=env or self.env, cwd=self.t, timeout=180)
        finally:
            if stdin_tep is not None:
                stdin_tep.close()

    def tao_may(self, ten="ketoan-01", nb=None):
        open(self.tep("secrets", f"may-{ten}-http"), "w").write(f"pw-http-{ten}")
        open(self.tep("secrets", f"may-{ten}-repo"), "w").write(f"pw-repo-{ten}")
        open(self.tep("secrets", "https-da-bat"), "w").write("")
        json.dump(nb if nb is not None else NB_STATUS, open(self.tep("sim/nb-status.json"), "w"))

    def dat_luot(self, ten="ketoan-01", ip=IP_MAY, het_han=0, duyet_luc=None, nguoi="quantri"):
        os.makedirs(self.tep("tu-xa"), exist_ok=True)
        duyet_luc = int(time.time()) if duyet_luc is None else duyet_luc
        open(self.tep("tu-xa", ten), "w").write(f"IP={ip}\nHET_HAN={het_han}\nDUYET_LUC={duyet_luc}\nNGUOI_DUYET={nguoi}\n")

    def dung_truoc_cat(self):
        """Lần dựng lại tường lửa đầu tiên đứng trước lần cắt kết nối đầu tiên (thu-tu.log ghi cả hai theo thứ tự gọi)."""
        tt = self.log("thu-tu")
        dung = [i for i, x in enumerate(tt) if x == "tuong-lua bat"]
        cat = [i for i, x in enumerate(tt) if x.startswith("conntrack -D")]
        self.assertTrue(dung and cat, tt)
        return dung[0] < cat[0]

    def gia_lenh(self, ten, than):
        """Thay lệnh giả $ten bằng bản khác trong riêng bài này (trả lại bản cũ khi bài xong)."""
        duong = self.tep("bin", ten)
        cu = open(duong, encoding="utf-8").read()
        open(duong, "w", encoding="utf-8").write(f"#!/usr/bin/env bash\n{than}\n")
        self.addCleanup(lambda: open(duong, "w", encoding="utf-8").write(cu))

    def log(self, ten):
        duong = self.tep("sim", f"{ten}.log")
        return open(duong, encoding="utf-8").read().splitlines() if os.path.exists(duong) else []

    def test_duyet_ip_ghi_trang_thai_va_sinh_hai_tep(self):
        self.tao_may()
        r = self.chay(*self.DUYET, "--ip", IP_MAY, "--ngay", "1", "--dong-y")
        self.assertEqual(r.returncode, 0, r.stderr)
        dong = dict(x.split("=", 1) for x in open(self.tep("tu-xa/ketoan-01"), encoding="utf-8").read().splitlines())
        self.assertEqual(set(dong), {"IP", "HET_HAN", "DUYET_LUC", "NGUOI_DUYET"})
        self.assertEqual(dong["IP"], IP_MAY)
        self.assertAlmostEqual(int(dong["HET_HAN"]), time.time() + 86400, delta=120)
        self.assertAlmostEqual(int(dong["DUYET_LUC"]), time.time(), delta=120)
        self.assertEqual(dong["NGUOI_DUYET"], "onebee")
        self.assertEqual(open(self.tep("tuong-lua-tu-xa.conf"), encoding="utf-8").read(), f'TU_XA_CHO_PHEP="{IP_MAY}"\n')
        self.assertEqual(open(self.tep("samba-tu-xa.conf"), encoding="utf-8").read(),
                         f"hosts allow = {HOSTS_ALLOW_GOC} {IP_KY_THUAT} {IP_MAY}\n")
        self.assertIn(f"sudo onebee-cong-tac bat --box-tu-xa {IP_BOX_VPN}", r.stdout)
        self.assertEqual(self.log("conntrack"), [])   # duyệt không đụng conntrack
        self.assertEqual(self.log("tuong-lua"), ["bat"])

    def test_duyet_theo_ten_may(self):
        self.tao_may()
        r = self.chay(*self.DUYET, "--dong-y")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"IP={IP_MAY}", open(self.tep("tu-xa/ketoan-01"), encoding="utf-8").read())
        # không có thiết bị nào tên đúng → dừng, đòi --ip, không ghi gì
        self.tao_may("may-trong", nb=nb_status())
        r = self.chay("duyet-tu-xa", "may-trong", "--dong-y")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--ip", r.stderr)
        self.assertFalse(os.path.exists(self.tep("tu-xa/may-trong")))
        # hai thiết bị trùng tên → dừng (tránh duyệt nhầm)
        self.tao_may("ketoan-02", nb=nb_status(may_nb("ketoan-02"), may_nb("ketoan-02", "100.92.1.8", fqdn="ketoan-02.htx.example")))
        r = self.chay("duyet-tu-xa", "ketoan-02", "--dong-y")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(self.tep("tu-xa/ketoan-02")))

    def test_tu_choi_cac_truong_hop(self):
        self.tao_may()
        khong_tep = lambda: self.assertFalse(os.path.exists(self.tep("tu-xa/ketoan-01")))
        # máy chưa cấp
        r = self.chay("duyet-tu-xa", "may-chua-cap", "--ip", IP_MAY, "--dong-y")
        self.assertNotEqual(r.returncode, 0)
        # HTTPS chưa bật
        os.remove(self.tep("secrets/https-da-bat"))
        r = self.chay(*self.DUYET, "--ip", IP_MAY, "--dong-y")
        self.assertNotEqual(r.returncode, 0)
        khong_tep()
        open(self.tep("secrets/https-da-bat"), "w").write("")
        # IP ngoài dải NetBird, IP của chính Box, IP của máy kỹ thuật
        for ip_sai in ("192.168.1.55", IP_BOX_VPN, IP_KY_THUAT, "100.64.0.999.1"):
            r = self.chay(*self.DUYET, "--ip", ip_sai, "--dong-y")
            self.assertNotEqual(r.returncode, 0, ip_sai)
            khong_tep()
        # IP đã duyệt cho máy khác
        self.dat_luot("may-02", "100.64.0.8")
        r = self.chay(*self.DUYET, "--ip", "100.64.0.8", "--dong-y")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("may-02", r.stderr)
        khong_tep()
        # --ngay ngoài 0..365 (0 = không hạn)
        for ngay in ("366", "abc", "-1", "014x"):
            r = self.chay(*self.DUYET, "--ip", IP_MAY, "--ngay", ngay, "--dong-y")
            self.assertNotEqual(r.returncode, 0, ngay)
            khong_tep()

    def test_hoi_xac_nhan(self):
        self.tao_may()
        r = self.chay(*self.DUYET, "--ip", IP_MAY, stdin="duyet\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(self.tep("tu-xa/ketoan-01")))
        r = self.chay(*self.DUYET, "--ip", IP_MAY, stdin="khong\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue(os.path.exists(self.tep("tu-xa/ketoan-01")))   # lượt trước vẫn nguyên

    def test_khong_nem_ngay_thi_mac_dinh_14_ngay(self):
        self.tao_may()
        r = self.chay(*self.DUYET, "--ip", IP_MAY, "--dong-y")
        self.assertEqual(r.returncode, 0, r.stderr)
        dong = dict(x.split("=", 1) for x in open(self.tep("tu-xa/ketoan-01"), encoding="utf-8").read().splitlines())
        self.assertAlmostEqual(int(dong["HET_HAN"]), time.time() + 14 * 86400, delta=120)
        self.assertIn("Hạn: đến", r.stdout)
        self.assertNotIn("không hạn", r.stdout)

    def test_ngay_0_la_khong_han(self):
        self.tao_may()
        r = self.chay(*self.DUYET, "--ip", IP_MAY, "--ngay", "0", "--dong-y")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("HET_HAN=0", open(self.tep("tu-xa/ketoan-01"), encoding="utf-8").read())
        self.assertIn("Hạn: không hạn", r.stdout)
        r = self.chay("tu-xa-ap-dung")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(self.tep("tu-xa/ketoan-01")))
        self.assertEqual(self.log("conntrack"), [])

    def test_duyet_in_trang_thai_truc_tuyen_de_doc(self):
        """Máy đang nối mà lastStatusUpdate = 0001-01-01…: không in ngày vô nghĩa đó ra màn hình xác nhận."""
        self.tao_may(nb=nb_status(may_nb(lastStatusUpdate="0001-01-01T00:00:00Z")))
        r = self.chay(*self.DUYET, "--dong-y")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("đang trực tuyến", r.stdout)
        self.assertNotIn("0001-01-01", r.stdout)

    def test_duyet_lai_cung_may_de_doi_han(self):
        """Duyệt lại chính máy đó (đổi hạn, hoặc từ có hạn sang không hạn bằng --ngay 0) không bị chặn bởi kiểm "IP đã thuộc máy khác"."""
        self.tao_may()
        self.dat_luot(het_han=int(time.time()) + 3600)
        r = self.chay(*self.DUYET, "--ip", IP_MAY, "--ngay", "0", "--dong-y")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("HET_HAN=0", open(self.tep("tu-xa/ketoan-01"), encoding="utf-8").read())
        self.assertEqual(self.log("conntrack"), [])                       # cùng IP: không cắt gì
        # Đổi sang IP mới: kết nối của IP cũ bị cắt, sau khi tường lửa đã dựng lại
        r = self.chay(*self.DUYET, "--ip", "100.64.0.9", "--dong-y")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"-D -s {IP_MAY}", " ".join(self.log("conntrack")))
        tt = self.log("thu-tu")
        self.assertLess(max(i for i, x in enumerate(tt) if x == "tuong-lua bat"),
                        max(i for i, x in enumerate(tt) if x.startswith("conntrack -D")), tt)
        r = self.chay(*self.DUYET, "--ip", IP_MAY, "--dong-y")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # Máy KHÁC xin đúng IP đó vẫn bị từ chối
        self.tao_may("ketoan-02")
        r = self.chay("duyet-tu-xa", "ketoan-02", "--ip", IP_MAY, "--dong-y")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("đã được duyệt cho máy ketoan-01", r.stdout + r.stderr)

    def test_thu_hoi(self):
        self.tao_may()
        self.dat_luot(het_han=int(time.time()) + 3600)
        r = self.chay("thu-hoi-tu-xa", "ketoan-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(self.tep("tu-xa/ketoan-01")))
        self.assertIn(f"-D -s {IP_MAY}", " ".join(self.log("conntrack")))
        self.assertEqual(self.log("tuong-lua"), ["bat"])
        self.assertTrue(self.dung_truoc_cat())
        self.assertIn("Đã thu hồi quyền từ xa", r.stdout)
        self.assertNotIn("Không chạy được conntrack", r.stderr + r.stdout)
        # thu hồi lần nữa: không có gì, thoát 0
        r = self.chay("thu-hoi-tu-xa", "ketoan-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("không có gì để thu hồi", r.stdout)

    def test_thu_hoi_may_thu_hoi_luon_tu_xa(self):
        self.tao_may()
        self.dat_luot(het_han=int(time.time()) + 3600)
        r = self.chay("thu-hoi-may", "ketoan-01", "--dong-y")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(self.tep("tu-xa/ketoan-01")))
        self.assertIn(f"-D -s {IP_MAY}", " ".join(self.log("conntrack")))

    def test_het_han_tu_thu_hoi(self):
        self.tao_may()
        self.dat_luot(het_han=int(time.time()) - 100)
        r = self.chay("tu-xa-ap-dung")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("đã đổi", r.stdout)
        self.assertFalse(os.path.exists(self.tep("tu-xa/ketoan-01")))
        self.assertIn(f"-D -s {IP_MAY}", " ".join(self.log("conntrack")))
        # Cắt kết nối TRƯỚC khi dựng lại tường lửa thì gói kế tiếp tạo lại mục conntrack mà luật cũ (còn IP) vẫn cho qua
        self.assertTrue(self.dung_truoc_cat())

    def test_thu_hoi_khi_khong_co_ket_noi_khong_bao_loi_conntrack(self):
        """conntrack -D không tìm thấy mục nào thì thoát 1 — đó không phải lỗi, không được in cảnh báo."""
        self.tao_may()
        self.dat_luot(het_han=int(time.time()) + 3600)
        open(self.tep("sim/conntrack-rong"), "w").write("")
        r = self.chay("thu-hoi-tu-xa", "ketoan-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Không chạy được conntrack", r.stderr + r.stdout)

    def test_thu_hoi_bao_khi_thieu_lenh_conntrack(self):
        self.tao_may()
        self.dat_luot(het_han=int(time.time()) + 3600)
        os.rename(self.tep("bin/conntrack"), self.tep("bin/conntrack.tat"))
        self.addCleanup(os.rename, self.tep("bin/conntrack.tat"), self.tep("bin/conntrack"))
        env = dict(self.env, PATH=f"{self.t}/bin:/usr/bin:/bin")   # conntrack thật của máy chạy kiểm (nếu có) không được lọt vào
        r = subprocess.run([BASH, self.tep("bin/onebee-box"), "thu-hoi-tu-xa", "ketoan-01"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env, cwd=self.t, timeout=180)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Không chạy được conntrack", r.stderr + r.stdout)

    def test_ap_dung_hai_lan_khong_doi(self):
        self.tao_may()
        self.dat_luot(het_han=int(time.time()) + 3600)
        r = self.chay("tu-xa-ap-dung")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("đã đổi", r.stdout)
        r = self.chay("tu-xa-ap-dung")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("đã đổi", r.stdout)
        self.assertEqual(self.log("tuong-lua"), ["bat"])

    def test_in_cau_hinh_may(self):
        self.tao_may()
        r = self.chay("them-may", "ketoan-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("BOX_IP_TU_XA", r.stdout)
        # HTTPS bật: kho theo TÊN Box ngay cả khi chưa có lượt đi công tác (không đổi địa chỉ khi chuyển đường)
        self.assertIn(f"@box.kiem-thu.onebee.internal:8000/ketoan-01/", r.stdout)
        self.assertNotIn(f"@127.0.0.1:8000/ketoan-01/", r.stdout)
        # máy có lượt duyệt còn hạn: in thêm địa chỉ từ xa, kho vẫn theo TÊN Box
        self.dat_luot(het_han=int(time.time()) + 3600)
        r = self.chay("them-may", "ketoan-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"BOX_IP_TU_XA={IP_BOX_VPN}", r.stdout)
        self.assertIn(f"@box.kiem-thu.onebee.internal:8000/ketoan-01/", r.stdout)
        # lượt hết hạn thì coi như không có
        self.dat_luot(het_han=int(time.time()) - 10)
        r = self.chay("them-may", "ketoan-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("BOX_IP_TU_XA", r.stdout)
        self.assertIn(f"@box.kiem-thu.onebee.internal:8000/ketoan-01/", r.stdout)

    # ---- Đọc "netbird status --json" ----
    def box_ip_in_ra(self, nb):
        """Chạy duyệt với trạng thái NetBird cho trước; trả (kết quả, IP Box lấy được từ dòng hướng dẫn máy trạm)."""
        self.tao_may(nb=nb)
        r = self.chay(*self.DUYET, "--ip", IP_MAY, "--dong-y")
        trich = [x.split()[-1] for x in r.stdout.splitlines() if "onebee-cong-tac bat --box-tu-xa" in x]
        return r, (trich[0] if trich else "")

    def test_ip_box_cat_prefix_hoac_khong_co_prefix(self):
        for gia_tri in (f"{IP_BOX_VPN}/16", IP_BOX_VPN, f" {IP_BOX_VPN}/32 "):
            r, ip = self.box_ip_in_ra(nb_status(may_nb(), netbirdIp=gia_tri))
            self.assertEqual(r.returncode, 0, (gia_tri, r.stderr))
            self.assertEqual(ip, IP_BOX_VPN, gia_tri)
            os.remove(self.tep("tu-xa/ketoan-01"))

    def test_trang_thai_netbird_thieu_truong_hoac_sai_kieu_khong_vo_lenh(self):
        """Box chưa nối (hoặc JSON lạ): duyệt dừng với lời nhắc nối NetBird, không in lỗi Python, không ghi lượt."""
        sai = [{}, [], "chuoi", {"netbirdIp": 5}, {"netbirdIp": None}, {"netbirdIp": "khong-phai-ip/16"}, {"netbirdIp": ["100.92.1.5"]},
               {"peers": "abc"}, {"peers": {"details": "abc"}}]
        for nb in sai:
            self.tao_may(nb=nb)
            r = self.chay(*self.DUYET, "--ip", IP_MAY, "--dong-y")
            self.assertNotEqual(r.returncode, 0, nb)
            self.assertIn("NetBird", r.stderr, nb)
            self.assertNotIn("Traceback", r.stderr + r.stdout, nb)
            self.assertFalse(os.path.exists(self.tep("tu-xa/ketoan-01")), nb)
        # văng giữa chừng / không phải JSON
        for nd in ("", "khong phai json {", "null"):
            self.tao_may()
            open(self.tep("sim/nb-status.json"), "w").write(nd)
            r = self.chay(*self.DUYET, "--ip", IP_MAY, "--dong-y")
            self.assertNotEqual(r.returncode, 0, nd)
            self.assertNotIn("Traceback", r.stderr + r.stdout, nd)
        # daemon không chạy (netbird thoát 1)
        self.tao_may()
        os.remove(self.tep("sim/nb-status.json"))
        r = self.chay(*self.DUYET, "--ip", IP_MAY, "--dong-y")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("NetBird", r.stderr)

    def test_may_trong_danh_sach_thieu_truong_hoac_sai_kieu_bi_bo_qua(self):
        """Mục peers.details thiếu netbirdIp / fqdn / status hoặc sai kiểu không làm vỡ parser và không bao giờ khớp nhầm."""
        hong = [None, "abc", 7, {}, {"fqdn": "ketoan-01.netbird.cloud"}, {"netbirdIp": IP_MAY}, {"fqdn": 5, "netbirdIp": IP_MAY},
                {"fqdn": "ketoan-01.netbird.cloud", "netbirdIp": ["x"]}, {"fqdn": ["ketoan-01"], "netbirdIp": IP_MAY}]
        self.tao_may(nb=nb_status(*hong))
        r = self.chay(*self.DUYET, "--dong-y")                      # tìm theo tên: không có mục hợp lệ nào
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("--ip", r.stderr)
        # có thêm một mục hợp lệ giữa đống mục hỏng → vẫn tìm đúng
        self.tao_may(nb=nb_status(*hong, may_nb()))
        r = self.chay(*self.DUYET, "--dong-y")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"IP={IP_MAY}", open(self.tep("tu-xa/ketoan-01"), encoding="utf-8").read())
        # thiếu status / lastStatusUpdate: vẫn duyệt được (chỉ không có chú thích trạng thái)
        os.remove(self.tep("tu-xa/ketoan-01"))
        self.tao_may(nb=nb_status({"fqdn": "ketoan-01.netbird.cloud", "netbirdIp": IP_MAY}))
        r = self.chay(*self.DUYET, "--dong-y")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_doi_chieu_ten_may_bang_ten_ngan_voi_moi_hau_to(self):
        """Tên ngắn = phần trước dấu chấm đầu của fqdn: đúng cả với .netbird.cloud, tên miền tự host, không hậu tố, và không phân biệt hoa thường."""
        for fqdn in ("ketoan-01.netbird.cloud", "ketoan-01.vpn.htx.example", "ketoan-01", "KeToan-01.NetBird.Cloud"):
            self.tao_may(nb=nb_status(may_nb(fqdn=fqdn)))
            r = self.chay(*self.DUYET, "--dong-y")
            self.assertEqual(r.returncode, 0, (fqdn, r.stdout + r.stderr))
            self.assertIn(f"IP={IP_MAY}", open(self.tep("tu-xa/ketoan-01"), encoding="utf-8").read())
            os.remove(self.tep("tu-xa/ketoan-01"))
        # tên ngắn khác (chỉ trùng phần đầu hoặc phần đuôi) thì không khớp
        for fqdn in ("ketoan-011.netbird.cloud", "xketoan-01.netbird.cloud", "may.ketoan-01.netbird.cloud"):
            self.tao_may(nb=nb_status(may_nb(fqdn=fqdn)))
            r = self.chay(*self.DUYET, "--dong-y")
            self.assertNotEqual(r.returncode, 0, fqdn)
            self.assertFalse(os.path.exists(self.tep("tu-xa/ketoan-01")), fqdn)
        # hai thiết bị cùng tên ngắn dưới hậu tố khác nhau → dừng (tránh duyệt nhầm)
        self.tao_may(nb=nb_status(may_nb(), may_nb(ip="100.92.1.8", fqdn="ketoan-01.htx.example")))
        r = self.chay(*self.DUYET, "--dong-y")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(self.tep("tu-xa/ketoan-01")))

    def test_trang_thai_thiet_bi_ngoai_tuyen_va_chua_tung_thay(self):
        self.tao_may(nb=nb_status(may_nb(status="Disconnected", lastStatusUpdate="2026-11-17T01:00:00Z")))
        r = self.chay(*self.DUYET, "--dong-y")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("thấy lần cuối 2026-11-17T01:00:00Z", r.stdout)
        os.remove(self.tep("tu-xa/ketoan-01"))
        self.tao_may(nb=nb_status(may_nb(status="Disconnected", lastStatusUpdate="0001-01-01T00:00:00Z")))
        r = self.chay(*self.DUYET, "--ip", IP_MAY, "--dong-y")        # theo --ip: cùng cách đọc trạng thái
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("chưa thấy kết nối", r.stdout)
        self.assertNotIn("0001-01-01", r.stdout)

    def test_trang_thai_idle_la_san_sang_khong_phai_ngoai_tuyen(self):
        """NetBird nối lười: peer chưa có lưu lượng báo status "Idle" kèm lastStatusUpdate 0001-… — vẫn nằm trong mạng, không phải ngoại tuyến."""
        self.tao_may(nb=nb_status(may_nb(status="Idle", lastStatusUpdate="0001-01-01T07:06:30+07:06")))
        r = self.chay(*self.DUYET, "--dong-y")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("sẵn sàng", r.stdout)
        self.assertNotIn("thấy lần cuối", r.stdout)
        self.assertNotIn("0001-01-01", r.stdout)
        os.remove(self.tep("tu-xa/ketoan-01"))
        r = self.chay(*self.DUYET, "--ip", IP_MAY, "--dong-y")       # theo --ip: cùng cách đọc
        self.assertIn("sẵn sàng", r.stdout)

    def test_ba_trang_thai_peer_connected_idle_va_ngoai_tuyen(self):
        mong = {"Connected": "đang trực tuyến", "Idle": "sẵn sàng", "Disconnected": "thấy lần cuối 2026-11-17T01:00:00Z",
                "Connecting": "thấy lần cuối 2026-11-17T01:00:00Z"}
        for status, cau in mong.items():
            self.tao_may(nb=nb_status(may_nb(status=status, lastStatusUpdate="2026-11-17T01:00:00Z")))
            r = self.chay(*self.DUYET, "--dong-y")
            self.assertEqual(r.returncode, 0, (status, r.stdout + r.stderr))
            self.assertIn(cau, r.stdout, status)
            os.remove(self.tep("tu-xa/ketoan-01"))

    # ---- Mẫu "netbird status --json" thật (NetBird 0.84.0) ----
    def netbird_doc(self, *args, mau="netbird-status-that.json"):
        """Chạy hàm netbird_doc của thư viện dựng từ mẫu, với netbird giả trả đúng tệp mẫu thật."""
        shutil.copy(f"{ROOT}/tests/box/fixtures/{mau}", self.tep("sim/nb-status.json"))
        return subprocess.run([BASH, "-c", f'. "{self.t}/lib/common.sh"; netbird_doc "$@"', "x", *args], capture_output=True, text=True,
                              encoding="utf-8", env=self.env, cwd=self.t, timeout=60)

    def test_netbird_doc_tren_mau_json_that(self):
        r = self.netbird_doc("ip-box")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "100.119.152.205"), r.stderr)
        r = self.netbird_doc("tim", "ketoan-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("100.119.236.134 sẵn sàng"), r.stdout)
        r = self.netbird_doc("thiet-bi", "100.119.236.134")
        self.assertEqual((r.returncode, r.stdout.startswith("sẵn sàng")), (0, True), r.stdout)
        self.assertEqual(self.netbird_doc("ket-noi").returncode, 0)             # management.connected true, daemonStatus Connected
        self.assertEqual(self.netbird_doc("ssh").returncode, 1)                 # sshServer.enabled false
        self.assertEqual(self.netbird_doc("tim", "khong-co").returncode, 1)

    def test_netbird_doc_ket_noi_phu_thuoc_daemon_status(self):
        mau = json.load(open(f"{ROOT}/tests/box/fixtures/netbird-status-that.json", encoding="utf-8"))
        for ds, mong in (("Connected", 0), ("NeedsLogin", 1), ("Connecting", 1), ("LoginFailed", 1)):
            json.dump(dict(mau, daemonStatus=ds), open(self.tep("sim/nb-status.json"), "w"))
            r = subprocess.run([BASH, "-c", f'. "{self.t}/lib/common.sh"; netbird_doc ket-noi'], capture_output=True, text=True,
                               env=self.env, cwd=self.t, timeout=60)
            self.assertEqual(r.returncode, mong, ds)
        mau["management"]["connected"] = False
        json.dump(mau, open(self.tep("sim/nb-status.json"), "w"))
        r = subprocess.run([BASH, "-c", f'. "{self.t}/lib/common.sh"; netbird_doc ket-noi'], capture_output=True, text=True,
                           env=self.env, cwd=self.t, timeout=60)
        self.assertEqual(r.returncode, 1)

    def test_duyet_may_tren_mau_json_that(self):
        self.tao_may()
        shutil.copy(f"{ROOT}/tests/box/fixtures/netbird-status-that.json", self.tep("sim/nb-status.json"))
        r = self.chay(*self.DUYET, "--dong-y")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("IP=100.119.236.134", open(self.tep("tu-xa/ketoan-01"), encoding="utf-8").read())
        self.assertIn("sudo onebee-cong-tac bat --box-tu-xa 100.119.152.205", r.stdout)
        self.assertIn("sẵn sàng", r.stdout)
        b = self.chay("tu-xa")
        self.assertIn("ketoan-01", b.stdout)

    def test_ip_cua_chinh_box_va_dai_netbird(self):
        self.tao_may()
        for ip_sai in (IP_BOX_VPN, "100.128.0.1", "100.63.255.1"):
            r = self.chay(*self.DUYET, "--ip", ip_sai, "--dong-y")
            self.assertNotEqual(r.returncode, 0, ip_sai)
        r = self.chay(*self.DUYET, "--ip", "100.127.255.254", "--dong-y")           # biên trên của 100.64.0.0/10
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_thong_bao_nhac_netbird_khong_nhac_tailscale(self):
        self.tao_may()
        r = self.chay(*self.DUYET, "--ip", IP_MAY, "--dong-y")
        self.assertIn("qua NetBird", r.stdout)
        r = self.chay("thu-hoi-tu-xa", "ketoan-01")
        self.assertIn("NetBird", r.stdout)
        self.assertNotIn("Tailscale", r.stdout + r.stderr)

    # ---- Gỡ Tailscale cũ ----
    def moi_truong_phien(self, ssh_connection=None):
        env = {k: v for k, v in self.env.items() if k != "SSH_CONNECTION"}
        if ssh_connection is not None:
            env["SSH_CONNECTION"] = ssh_connection
        return env

    def dat_tailscale_da_cai(self):
        open(self.tep("sim/ts-da-cai"), "w").close()
        for f in ("tailscale.list", "tailscale-archive-keyring.gpg"):
            open(self.tep("apt", f), "w").write("x")

    def test_don_tailscale_tu_choi_khi_phien_di_qua_tailscale0(self):
        """Nguồn SSH có đường về qua tailscale0 → từ chối, không đụng gì (gỡ lúc này là tự cắt phiên của mình)."""
        self.dat_tailscale_da_cai()
        open(self.tep("sim/duong-100.64.1.2"), "w").write("tailscale0")
        r = self.chay("don-tailscale", env=self.moi_truong_phien("100.64.1.2 55555 100.64.0.1 22"))
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("tailscale0", r.stderr)
        for log in ("tailscale", "apt", "systemctl", "tuong-lua"):
            self.assertEqual(self.log(log), [], log)
        self.assertTrue(os.path.exists(self.tep("apt/tailscale.list")))
        self.assertTrue(os.path.exists(self.tep("sim/ts-da-cai")))

    def test_don_tailscale_tu_choi_khi_dich_la_dia_chi_box_tren_tailscale0(self):
        """Nguồn đi vòng (đường về không phải tailscale0) nhưng phiên vào đúng địa chỉ của Box trên tailscale0."""
        self.dat_tailscale_da_cai()
        open(self.tep("sim/ts0-addr"), "w").write("7: tailscale0    inet 100.64.0.1/32 scope global tailscale0\n")
        r = self.chay("don-tailscale", env=self.moi_truong_phien("192.0.2.9 55555 100.64.0.1 22"))
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.log("apt"), [])

    def test_don_tailscale_chay_khi_phien_khong_qua_tailscale_va_chay_lai_khong_loi(self):
        self.dat_tailscale_da_cai()
        env = self.moi_truong_phien("192.168.1.50 55555 192.168.1.10 22")
        r = self.chay("don-tailscale", env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.log("tailscale"), ["logout"])
        self.assertIn("disable --now tailscaled", " ".join(self.log("systemctl")))
        self.assertEqual(self.log("apt"), ["purge -y tailscale"])
        self.assertFalse(os.path.exists(self.tep("apt/tailscale.list")))
        self.assertFalse(os.path.exists(self.tep("apt/tailscale-archive-keyring.gpg")))
        self.assertEqual(self.log("tuong-lua"), ["bat"])                 # dựng lại tường lửa → gỡ chuỗi cũ
        # lần hai: không còn gói, không còn tệp kho — vẫn thoát 0, không gỡ gói lần nữa
        r = self.chay("don-tailscale", env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.log("apt"), ["purge -y tailscale"])

    def test_don_tailscale_khi_chua_tung_cai_tailscale(self):
        r = self.chay("don-tailscale", env=self.moi_truong_phien())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.log("apt"), [])

    def test_don_tailscale_bao_loi_khi_go_goi_that_bai(self):
        self.dat_tailscale_da_cai()
        self.gia_lenh("apt-get", 'echo "$*" >> "${SIM}/apt.log"; exit 100')
        r = self.chay("don-tailscale", env=self.moi_truong_phien())
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("tailscale", r.stderr)

    def test_don_tailscale_co_trong_tro_giup(self):
        r = self.chay("khong-co-lenh-nay")
        self.assertIn("don-tailscale", r.stdout + r.stderr)

    def test_bang_tu_xa(self):
        r = self.chay("tu-xa")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(r.stdout.strip().splitlines()), 1)
        self.tao_may()
        self.dat_luot(het_han=int(time.time()) + 3600)
        r = self.chay("tu-xa")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ketoan-01", r.stdout)
        self.assertIn(IP_MAY, r.stdout)


def shlex_quote(s):
    import shlex
    return shlex.quote(s)


if __name__ == "__main__":
    unittest.main()
