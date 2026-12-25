#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm lệnh duyệt / thu hồi / hết hạn máy trạm đi công tác (ADR 0008) mà KHÔNG cần Box thật:
dựng onebee-box từ mẫu .j2 (như check-diagnosis.sh), thay netbird/tailscale/conntrack/smbcontrol/onebee-tuong-lua/logger/htpasswd/apt-get
bằng lệnh GIẢ ghi lại lời gọi; openssl + CA riêng là THẬT. Chạy: python3 -m unittest tests.box.test_onebee_tu_xa"""
import http.server
import json
import os
import shutil
import socketserver
import stat
import subprocess
import tempfile
import threading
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
        for d in ("lib", "bin", "secrets", "ssh", "box", "data", "log", "sim", "tu-xa", "run", "apt", "mnt/onebee-sao-luu"):
            os.makedirs(f"{t}/{d}", exist_ok=True)
        cls.env = dict(os.environ, PATH=f"{t}/bin{os.pathsep}{os.environ['PATH']}", SIM=f"{t}/sim",
                       ONEBEE_AI_RAG_DB=f"{t}/data/ai-rag.sqlite3", PYTHONUTF8="1",
                       ONEBEE_TEST_RUN_DIR=f"{t}/run", ONEBEE_NETBIRD_API_CHO_PHEP_HTTP_LOCAL="1",
                       MSYS2_ARG_CONV_EXCL="*")   # Windows: Git-bash tự đổi "-subj /O=..." thành đường dẫn — tắt đi (Linux: vô hại)
        cls.dung_lenh()
        shutil.copy(f"{ROOT}/box/ansible/roles/box-stack/files/onebee-ca.sh", f"{t}/lib/onebee-ca.sh")
        shutil.copy(f"{ROOT}/box/ansible/roles/box-stack/files/onebee-netbird-api.py", f"{t}/lib/onebee-netbird-api.py")
        shutil.copy(f"{ROOT}/box/ansible/roles/box-fleet/files/onebee-may-tram.py", f"{t}/lib/onebee-may-tram.py")
        shutil.copy(f"{ROOT}/box/ansible/roles/box-ai/files/onebee-ai-rag.py", f"{t}/lib/onebee-ai-rag.py")
        subprocess.run([BASH, f"{t}/lib/onebee-ca.sh", f"{t}/secrets/ca", "kiem-thu", "127.0.0.1"],
                       capture_output=True, env=cls.env, check=True)
        open(f"{t}/ssh/quan-tri.pub", "w").write("ssh-ed25519 AAAAtest-key quan-tri@box")
        open(f"{t}/ssh/quan-tri", "w").write("dummy-key\n")
        os.chmod(f"{t}/ssh/quan-tri", 0o600)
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
                     .replace("/run/onebee-box-tu-xa-xu-ly.lock", f"{t}/lock-tu-xa-xu-ly")
                     .replace("/run/onebee-box-tu-xa.lock", f"{t}/lock-tu-xa")
                     .replace("/run/onebee-box.lock", f"{t}/lock").replace("/run/onebee-box-ssh.lock", f"{t}/ssh-lock")
                     .replace("/etc/onebee-box/tu-xa", f"{t}/tu-xa")
                     .replace("/etc/onebee-box/tuong-lua-tu-xa.conf", f"{t}/tuong-lua-tu-xa.conf")
                     .replace("/etc/onebee-box/samba-tu-xa.conf", f"{t}/samba-tu-xa.conf")
                     .replace("/usr/local/sbin/onebee-tuong-lua", f"{t}/bin/onebee-tuong-lua")
                     .replace("/etc/apt/sources.list.d/tailscale.list", f"{t}/apt/tailscale.list")
                     .replace("/usr/share/keyrings/tailscale-archive-keyring.gpg", f"{t}/apt/tailscale-archive-keyring.gpg")
                     .replace("[[ ${EUID} -eq 0 ]] ||", "[[ 1 -eq 1 ]] ||"))

        for src, dst in (("onebee-box-common.sh.j2", "lib/common.sh"), ("onebee-box-sao-luu.sh.j2", "lib/sao-luu.sh"),
                         ("onebee-box-tu-xa.sh.j2", "lib/tu-xa.sh"), ("onebee-box-chan-doan.sh.j2", "lib/chan-doan.sh"), ("onebee-box-doi-khoa.sh.j2", "lib/doi-khoa.sh"),
                         ("onebee-box.sh.j2", "bin/onebee-box")):
            duong = f"{tpl}/{src}"
            if not os.path.exists(duong):
                continue   # mẫu chưa viết (bài kiểm đang trượt) — onebee-box vẫn dựng được phần còn lại
            out = sua(env.from_string(open(duong, encoding="utf-8").read()).render(**v))
            open(f"{t}/{dst}", "w", encoding="utf-8").write(out)
        os.chmod(f"{t}/bin/onebee-box", 0o755)

    def setUp(self):
        # Xoá mọi trạng thái bài trước có thể làm bài sau thấy "không đổi": sim, lượt duyệt, hai tệp conf, dấu thu hồi, danh sách máy
        for d in ("sim", "tu-xa", "run", "log", "data/may-da-cap", "data/tinh-trang-may", "secrets/thu-hoi", "secrets/ca-da-dong-bo",
                  "data/tu-xa-yeu-cau", "data/tu-xa-trang-thai"):
            shutil.rmtree(f"{self.t}/{d}", ignore_errors=True)
        os.makedirs(f"{self.t}/sim", exist_ok=True)
        os.makedirs(f"{self.t}/run", exist_ok=True)
        for f in ("tuong-lua-tu-xa.conf", "samba-tu-xa.conf", "ssh/known_hosts"):
            duong = f"{self.t}/{f}"
            os.path.exists(duong) and os.remove(duong)
        for ten in os.listdir(f"{self.t}/secrets"):
            if ten.startswith("may-") or ten in ("https-da-bat", "netbird-api", "netbird-api.moi", "tinh-trang-key"):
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
        cu = open(duong, encoding="utf-8").read() if os.path.exists(duong) else None
        open(duong, "w", encoding="utf-8").write(f"#!/usr/bin/env bash\n{than}\n")
        os.chmod(duong, 0o755)
        if cu is not None:
            self.addCleanup(lambda p=duong, c=cu: open(p, "w", encoding="utf-8").write(c))
        else:
            self.addCleanup(lambda p=duong: os.path.exists(p) and os.remove(p))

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

    def test_in_cau_hinh_may_kem_han_luot_cong_tac(self):
        self.tao_may()
        r = self.chay("them-may", "ketoan-01")
        self.assertNotIn("TU_XA_HET_HAN", r.stdout)                     # chưa có lượt: không in
        het = int(time.time()) + 5 * 86400
        self.dat_luot(het_han=het)
        r = self.chay("them-may", "ketoan-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        dong = r.stdout.splitlines()
        self.assertIn(f"TU_XA_HET_HAN={het}", dong)
        self.assertLess(dong.index(f"BOX_IP_TU_XA={IP_BOX_VPN}"), dong.index(f"TU_XA_HET_HAN={het}"))
        self.dat_luot(het_han=0)                                         # --ngay 0: không hạn
        r = self.chay("them-may", "ketoan-01")
        self.assertIn("TU_XA_HET_HAN=0", r.stdout.splitlines())
        self.dat_luot(het_han=int(time.time()) - 10)                     # hết hạn: coi như không có lượt
        r = self.chay("them-may", "ketoan-01")
        self.assertNotIn("TU_XA_HET_HAN", r.stdout)
        self.assertNotIn("BOX_IP_TU_XA", r.stdout)
        # đọc lại bằng dong-bo-may dùng cùng hàm in: không có dòng nào chứa mã lạ
        self.dat_luot(het_han=het)
        r = self.chay("them-may", "ketoan-01")
        self.assertEqual([x for x in r.stdout.splitlines() if x.startswith("TU_XA_HET_HAN=")], [f"TU_XA_HET_HAN={het}"])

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

    # ---- xu-ly-tu-xa: yêu cầu làm việc từ xa từ Sổ điều hành ----
    def dat_yeu_cau(self, hanh_dong="DUYET", id_=None, may="ketoan-01", ghi_de=None, **them):
        """Ghi <id>.json như động cơ quy trình (không thêm gì nếu ghi_de là chuỗi: nội dung thô)."""
        id_ = id_ or os.urandom(16).hex()
        thu_muc = self.tep("data/tu-xa-yeu-cau")
        os.makedirs(thu_muc, exist_ok=True)
        yc = {"id": id_, "hanh_dong": hanh_dong, "may": may, "nguoi": "binh", "luc": int(time.time())}
        if hanh_dong == "DUYET":
            yc["ngay"] = 14
        if hanh_dong == "XIN":
            yc["ly_do"] = "Đi công tác Hà Nội"
        yc.update(them)
        with open(os.path.join(thu_muc, f"{id_}.json"), "w", encoding="utf-8") as f:
            f.write(ghi_de if isinstance(ghi_de, str) else json.dumps(yc, ensure_ascii=False))
        return id_

    def luot_con_lai(self):
        return sorted(os.listdir(self.tep("tu-xa"))) if os.path.isdir(self.tep("tu-xa")) else []

    def ket_qua(self, id_):
        duong = self.tep("data/tu-xa-yeu-cau", f"{id_}.ket-qua.json")
        return json.load(open(duong, encoding="utf-8")) if os.path.exists(duong) else None

    def trang_thai(self):
        return json.load(open(self.tep("data/tu-xa-trang-thai/trang-thai.json"), encoding="utf-8"))

    def xu_ly(self):
        r = self.chay("xu-ly-tu-xa")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def test_xu_ly_duyet_goi_dung_logic_duyet_tu_xa(self):
        self.tao_may()
        id_ = self.dat_yeu_cau("DUYET", ngay=7, nguoi="binh")
        self.xu_ly()
        kq = self.ket_qua(id_)
        self.assertTrue(kq["thanh_cong"], kq)
        self.assertEqual(kq["id"], id_)
        self.assertTrue(kq["thong_bao"].startswith("Đã duyệt máy ketoan-01"), kq)
        self.assertIn("kích hoạt bằng mã", kq["thong_bao"])      # máy chưa nhận được cấu hình (SSH không tới) → báo cách xử lý, không in lệnh sudo
        self.assertNotIn("sudo", kq["thong_bao"])
        dong = dict(x.split("=", 1) for x in open(self.tep("tu-xa/ketoan-01"), encoding="utf-8").read().splitlines())
        self.assertEqual((dong["IP"], dong["NGUOI_DUYET"]), (IP_MAY, "binh"))
        self.assertAlmostEqual(int(dong["HET_HAN"]), time.time() + 7 * 86400, delta=120)
        self.assertEqual(open(self.tep("tuong-lua-tu-xa.conf"), encoding="utf-8").read(), f'TU_XA_CHO_PHEP="{IP_MAY}"\n')
        self.assertEqual(self.log("tuong-lua"), ["bat"])
        # trạng thái xuất TRƯỚC kết quả: trang web nhận kết quả rồi tải lại bảng là thấy ngay máy vừa duyệt
        self.assertEqual([x["ten"] for x in self.trang_thai()["may"]], ["ketoan-01"])
        self.assertLessEqual(os.stat(self.tep("data/tu-xa-trang-thai/trang-thai.json")).st_mtime_ns,
                             os.stat(self.tep("data/tu-xa-yeu-cau", f"{id_}.ket-qua.json")).st_mtime_ns)

    def test_xu_ly_gia_han_la_duyet_lai_voi_so_ngay_moi(self):
        self.tao_may()
        self.dat_luot(het_han=int(time.time()) + 3600)
        id_ = self.dat_yeu_cau("DUYET", ngay=30)
        self.xu_ly()
        self.assertTrue(self.ket_qua(id_)["thanh_cong"])
        het = int(dict(x.split("=", 1) for x in open(self.tep("tu-xa/ketoan-01"), encoding="utf-8").read().splitlines())["HET_HAN"])
        self.assertAlmostEqual(het, time.time() + 30 * 86400, delta=120)

    def test_xu_ly_thu_hoi_dong_tuong_lua_truoc_roi_cat_ket_noi(self):
        self.tao_may()
        self.dat_luot(het_han=int(time.time()) + 3600)
        id_ = self.dat_yeu_cau("THU_HOI")
        self.xu_ly()
        kq = self.ket_qua(id_)
        self.assertTrue(kq["thanh_cong"], kq)
        self.assertTrue(kq["thong_bao"].startswith("Đã thu hồi quyền từ xa của ketoan-01"), kq)
        self.assertFalse(os.path.exists(self.tep("tu-xa/ketoan-01")))
        self.assertEqual(self.log("conntrack"), [f"-D -s {IP_MAY}"])
        self.assertTrue(self.dung_truoc_cat())                     # fail-closed: tường lửa dựng lại TRƯỚC khi cắt kết nối
        self.assertEqual(self.trang_thai()["may"], [])

    def test_xu_ly_thu_hoi_may_khong_co_luot_khong_loi(self):
        self.tao_may()
        id_ = self.dat_yeu_cau("THU_HOI")
        self.xu_ly()
        kq = self.ket_qua(id_)
        self.assertTrue(kq["thanh_cong"], kq)
        self.assertIn("không có lượt duyệt", kq["thong_bao"])

    def test_xu_ly_xin_ghi_nhan_roi_duyet_hoac_tu_choi_xoa_yeu_cau_cho(self):
        self.tao_may()
        self.tao_may("kho-02")
        a = self.dat_yeu_cau("XIN", nguoi="an", ly_do="  Đi công tác\n Hà Nội  ")
        b = self.dat_yeu_cau("XIN", may="kho-02", nguoi="thanh", ly_do="Làm ở nhà")
        self.xu_ly()
        for i in (a, b):
            kq = self.ket_qua(i)
            self.assertTrue(kq["thanh_cong"], kq)
            self.assertIn("chờ quản lý duyệt", kq["thong_bao"])
        cho = json.load(open(self.tep("data/tu-xa-trang-thai/cho/ketoan-01.json"), encoding="utf-8"))
        self.assertEqual((cho["may"], cho["nguoi"], cho["ly_do"]), ("ketoan-01", "an", "Đi công tác Hà Nội"))
        tt = self.trang_thai()
        self.assertEqual([(y["may"], y["nguoi"], y["ly_do"]) for y in sorted(tt["yeu_cau"], key=lambda y: y["may"])],
                         [("ketoan-01", "an", "Đi công tác Hà Nội"), ("kho-02", "thanh", "Làm ở nhà")])
        self.assertEqual(self.log("tuong-lua"), [])                # xin chưa mở gì
        self.assertFalse(os.path.exists(self.tep("tu-xa/ketoan-01")))
        # duyệt xong thì yêu cầu chờ của máy đó biến mất; từ chối cũng vậy
        self.dat_yeu_cau("DUYET", ngay=14)
        c = self.dat_yeu_cau("TU_CHOI", may="kho-02", ly_do="Chưa có lệnh công tác")
        self.xu_ly()
        self.assertTrue(self.ket_qua(c)["thanh_cong"])
        self.assertFalse(os.path.exists(self.tep("data/tu-xa-trang-thai/cho/ketoan-01.json")))
        self.assertFalse(os.path.exists(self.tep("data/tu-xa-trang-thai/cho/kho-02.json")))
        tt = self.trang_thai()
        self.assertEqual((tt["yeu_cau"], [m["ten"] for m in tt["may"]]), ([], ["ketoan-01"]))

    def test_xu_ly_tu_choi_khi_khong_co_yeu_cau_cho_bao_loi(self):
        self.tao_may()
        id_ = self.dat_yeu_cau("TU_CHOI")
        self.xu_ly()
        kq = self.ket_qua(id_)
        self.assertFalse(kq["thanh_cong"])
        self.assertIn("không có yêu cầu đang chờ", kq["thong_bao"])

    def test_xu_ly_tep_sai_khong_thuc_thi_gi_ca(self):
        """Tên máy lạ, hành động lạ, số ngày ngoài 1..365, JSON hỏng, ký tự shell: kết quả lỗi, không lượt, không tường lửa, không chạy lệnh."""
        self.tao_may()
        dau = self.tep("pwned")
        loi = {}
        loi["may_la"] = self.dat_yeu_cau("DUYET", may="may-chua-cap")
        loi["may_shell"] = self.dat_yeu_cau("DUYET", may="ketoan-01; touch " + dau)
        loi["may_lenh"] = self.dat_yeu_cau("THU_HOI", may="$(touch " + dau + ")")
        loi["may_backtick"] = self.dat_yeu_cau("DUYET", may="`touch " + dau + "`")
        loi["may_hoa"] = self.dat_yeu_cau("DUYET", may="Ketoan-01")
        loi["may_xuong_dong"] = self.dat_yeu_cau("DUYET", may="ketoan-01\nketoan-01")
        loi["may_ds"] = self.dat_yeu_cau("DUYET", may=["ketoan-01"])
        loi["hd_la"] = self.dat_yeu_cau("XOA")
        loi["hd_thuong"] = self.dat_yeu_cau("duyet")
        loi["hd_shell"] = self.dat_yeu_cau("DUYET; touch " + dau)
        loi["hd_ds"] = self.dat_yeu_cau(["DUYET"])
        loi["hd_thieu"] = self.dat_yeu_cau(None)
        for ten, ngay in (("ngay_0", 0), ("ngay_366", 366), ("ngay_am", -1), ("ngay_chuoi", "14"), ("ngay_thuc", 14.5),
                          ("ngay_bool", True), ("ngay_shell", "14; touch " + dau), ("ngay_null", None), ("ngay_ds", [14])):
            loi[ten] = self.dat_yeu_cau("DUYET", ngay=ngay)
        loi["nguoi_shell"] = self.dat_yeu_cau("DUYET", nguoi="binh; touch " + dau)
        loi["nguoi_lenh"] = self.dat_yeu_cau("DUYET", nguoi="$(touch " + dau + ")")
        loi["nguoi_thieu"] = self.dat_yeu_cau("DUYET", nguoi=None)
        loi["nguoi_dai"] = self.dat_yeu_cau("DUYET", nguoi="a" * 65)
        loi["xin_khong_ly_do"] = self.dat_yeu_cau("XIN", ly_do="  \n ")
        loi["xin_ly_do_ds"] = self.dat_yeu_cau("XIN", ly_do=["x"])
        loi["json_hong"] = self.dat_yeu_cau(ghi_de="{hỏng")
        loi["json_ds"] = self.dat_yeu_cau(ghi_de='["DUYET"]')
        loi["json_rong"] = self.dat_yeu_cau(ghi_de="")
        loi["json_lon"] = self.dat_yeu_cau(ghi_de=json.dumps({"x": "y" * 5000}))
        loi["json_long_sau"] = self.dat_yeu_cau(ghi_de="[" * 100000)
        loi["khac_id"] = self.dat_yeu_cau("DUYET", id_="a" * 32, **{"id": "b" * 32})
        self.xu_ly()
        for ten, id_ in loi.items():
            kq = self.ket_qua(id_)
            self.assertIsNotNone(kq, ten)
            self.assertFalse(kq["thanh_cong"], ten)
            self.assertTrue(kq["thong_bao"], ten)
            self.assertNotIn("touch", kq["thong_bao"], ten)              # không lặp lại chuỗi người dùng gửi lên
        self.assertFalse(os.path.exists(dau))
        self.assertEqual(self.luot_con_lai(), [])
        self.assertEqual(self.log("tuong-lua"), [])
        self.assertEqual(self.log("conntrack"), [])
        self.assertEqual(os.listdir(self.tep("data/tu-xa-trang-thai/cho")), [])

    def test_dich_vu_theo_doi_thu_muc_khong_bi_gioi_han_khoi_dong(self):
        # .path gọi dịch vụ dồn dập; giới hạn mặc định (5 lần/10 giây) làm .path hỏng luôn (start-limit-hit)
        for ten in ("onebee-tu-xa-xu-ly", "onebee-xin-vao"):
            with open(f"{ROOT}/box/ansible/roles/box-fleet/templates/{ten}.service.j2", encoding="utf-8") as f:
                muc_unit = f.read().split("[Service]")[0]
            self.assertIn("\nStartLimitIntervalSec=0\n", muc_unit, ten)

    def test_xu_ly_yeu_cau_toi_trong_luc_dang_xu_ly_duoc_lam_ngay(self):
        self.tao_may()
        self.dat_yeu_cau("DUYET")
        sau = self.dat_yeu_cau("DUYET", ghi_de="khong phai json")
        thu_muc = self.tep("data/tu-xa-yeu-cau")
        os.replace(os.path.join(thu_muc, f"{sau}.json"), self.tep("sim/den-sau.json"))
        # yêu cầu thứ hai "tới" đúng lúc yêu cầu đầu đang dựng lại tường lửa
        self.gia_lenh("onebee-tuong-lua", 'echo "$*" >> "${SIM}/tuong-lua.log"; echo "tuong-lua $*" >> "${SIM}/thu-tu.log"\n'
                      f'[[ ! -f "${{SIM}}/den-sau.json" ]] || mv "${{SIM}}/den-sau.json" "{thu_muc}/{sau}.json"')
        self.xu_ly()
        self.assertIsNotNone(self.ket_qua(sau), "yêu cầu tới lúc đang xử lý phải có kết quả ngay trong lần chạy này")

    def test_xu_ly_yeu_cau_khong_ghi_duoc_ket_qua_chi_thu_mot_lan_moi_luot(self):
        self.tao_may()
        id_ = self.dat_yeu_cau("DUYET")
        thu_vien = self.tep("lib/tu-xa.sh")
        cu = open(thu_vien, encoding="utf-8").read()
        self.addCleanup(lambda: open(thu_vien, "w", encoding="utf-8").write(cu))
        open(thu_vien, "a", encoding="utf-8").write('\nxu_ly_mot_tu_xa() { echo "$1" >> "${SIM}/da-thu.log"; }\n')
        self.xu_ly()
        self.assertEqual(self.log("da-thu"), [id_])

    def test_xu_ly_bo_qua_tep_la_va_lien_ket_mem(self):
        self.tao_may()
        thu_muc = self.tep("data/tu-xa-yeu-cau")
        os.makedirs(thu_muc, exist_ok=True)
        open(os.path.join(thu_muc, "khong-phai-id.json"), "w").write("{}")
        open(os.path.join(thu_muc, "A" * 32 + ".json"), "w").write("{}")
        id_ = "c" * 32
        os.symlink("/etc/passwd", os.path.join(thu_muc, f"{id_}.json"))
        self.xu_ly()
        self.assertEqual(sorted(x for x in os.listdir(thu_muc) if x.endswith(".ket-qua.json")), [])
        self.assertEqual(self.luot_con_lai(), [])

    def test_xu_ly_loi_tu_lenh_duyet_thanh_ket_qua_loi_va_yeu_cau_khac_van_chay(self):
        self.tao_may("may-trong", nb=nb_status())                        # NetBird không có thiết bị tên may-trong
        self.tao_may()
        json.dump(NB_STATUS, open(self.tep("sim/nb-status.json"), "w"))
        loi = self.dat_yeu_cau("DUYET", may="may-trong")
        tot = self.dat_yeu_cau("DUYET", may="ketoan-01")
        self.xu_ly()
        kq = self.ket_qua(loi)
        self.assertFalse(kq["thanh_cong"])
        self.assertIn("Không tìm thấy đúng MỘT thiết bị tên may-trong", kq["thong_bao"])
        self.assertNotIn("LỖI", kq["thong_bao"])
        self.assertTrue(self.ket_qua(tot)["thanh_cong"])
        self.assertEqual(self.luot_con_lai(), ["ketoan-01"])

    def test_xu_ly_chay_lai_khong_xu_ly_lai_yeu_cau_da_co_ket_qua(self):
        self.tao_may()
        id_ = self.dat_yeu_cau("DUYET")
        self.xu_ly()
        luc = os.stat(self.tep("data/tu-xa-yeu-cau", f"{id_}.ket-qua.json")).st_mtime_ns
        self.dat_luot("ketoan-01", IP_MAY, het_han=1)   # nếu bị xử lý lại thì lượt này bị ghi đè
        self.xu_ly()
        self.assertEqual(os.stat(self.tep("data/tu-xa-yeu-cau", f"{id_}.ket-qua.json")).st_mtime_ns, luc)
        self.assertIn("HET_HAN=1\n", open(self.tep("tu-xa/ketoan-01"), encoding="utf-8").read())

    def test_trang_thai_xuat_cho_web(self):
        self.tao_may()
        self.tao_may("kho-02")
        self.tao_may("ban-hang-03")
        self.tao_may("ngoai-04")
        self.tao_may("ngu-05")
        json.dump(nb_status(may_nb("ketoan-01"), may_nb("kho-02", "100.92.1.8", status="Idle"),
                            may_nb("ngoai-04", "100.92.1.10", status="Disconnected")), open(self.tep("sim/nb-status.json"), "w"))
        gio = int(time.time())
        self.dat_luot("ketoan-01", IP_MAY, het_han=gio + 5 * 86400, nguoi="binh")
        self.dat_luot("kho-02", "100.92.1.8", het_han=0, nguoi="thuy")
        self.dat_luot("ban-hang-03", "100.92.1.9", het_han=gio - 60, nguoi="binh")      # hết hạn nhưng chưa tới lượt thu hồi
        self.dat_luot("ngoai-04", "100.92.1.10", het_han=gio + 86400, nguoi="binh")
        self.xu_ly()
        tt = self.trang_thai()
        self.assertEqual(set(tt), {"cap_nhat_luc", "netbird_ket_noi", "netbird_api_san_sang", "may", "yeu_cau"})
        self.assertFalse(tt["netbird_api_san_sang"])
        self.assertAlmostEqual(tt["cap_nhat_luc"], gio, delta=120)
        self.assertTrue(tt["netbird_ket_noi"])
        m = {x["ten"]: x for x in tt["may"]}
        self.assertEqual(set(m), {"ketoan-01", "kho-02", "ban-hang-03", "ngoai-04"})
        self.assertEqual((m["ketoan-01"]["ip"], m["ketoan-01"]["trang_thai"], m["ketoan-01"]["nguoi_duyet"]), (IP_MAY, "truc_tuyen", "binh"))
        self.assertEqual(m["ketoan-01"]["het_han"], gio + 5 * 86400)
        self.assertFalse(m["ketoan-01"]["qua_han"])
        self.assertEqual((m["kho-02"]["trang_thai"], m["kho-02"]["het_han"], m["kho-02"]["qua_han"]), ("san_sang", 0, False))
        self.assertEqual((m["ban-hang-03"]["trang_thai"], m["ban-hang-03"]["qua_han"]), ("khong_thay", True))
        self.assertEqual(m["ngoai-04"]["trang_thai"], "ngoai_tuyen")
        self.assertEqual([x["ten"] for x in tt["may"]], sorted(m))
        # không chứa bí mật: chỉ tên máy, IP NetBird, hạn, người duyệt, tình trạng
        self.assertEqual(set(tt["may"][0]), {"ten", "ip", "het_han", "duyet_luc", "nguoi_duyet", "trang_thai", "qua_han"})
        self.assertEqual(os.stat(self.tep("data/tu-xa-trang-thai/trang-thai.json")).st_mode & 0o777, 0o640)

    def test_trang_thai_khi_netbird_khong_chay_khong_doan(self):
        self.tao_may()
        os.remove(self.tep("sim/nb-status.json"))
        self.dat_luot(het_han=int(time.time()) + 86400)
        self.xu_ly()
        tt = self.trang_thai()
        self.assertFalse(tt["netbird_ket_noi"])
        self.assertEqual(tt["may"][0]["trang_thai"], "khong_ro")

    def test_trang_thai_chi_giu_yeu_cau_cua_may_con_duoc_cap(self):
        self.tao_may()
        self.dat_yeu_cau("XIN")
        self.xu_ly()
        self.assertEqual(len(self.trang_thai()["yeu_cau"]), 1)
        os.makedirs(self.tep("secrets/thu-hoi"), exist_ok=True)
        open(self.tep("secrets/thu-hoi/ketoan-01"), "w").close()      # máy bị thu hồi khỏi Box
        self.xu_ly()
        self.assertEqual(self.trang_thai()["yeu_cau"], [])

    def test_don_tep_trao_doi_qua_1_gio_va_yeu_cau_cho_qua_14_ngay(self):
        self.tao_may()
        cu = self.dat_yeu_cau("DUYET")
        self.xu_ly()
        moi = self.dat_yeu_cau("THU_HOI")
        thu_muc = self.tep("data/tu-xa-yeu-cau")
        gia = time.time() - 7200
        for duoi in ("json", "ket-qua.json"):
            os.utime(os.path.join(thu_muc, f"{cu}.{duoi}"), (gia, gia))
        open(os.path.join(thu_muc, f"{'d' * 32}.json.1.ab.tam"), "w").write("{")
        os.utime(os.path.join(thu_muc, f"{'d' * 32}.json.1.ab.tam"), (gia, gia))
        self.dat_yeu_cau("XIN")
        self.xu_ly()
        self.assertFalse(os.path.exists(os.path.join(thu_muc, f"{cu}.json")))
        self.assertFalse(os.path.exists(os.path.join(thu_muc, f"{cu}.ket-qua.json")))
        self.assertFalse(os.path.exists(os.path.join(thu_muc, f"{'d' * 32}.json.1.ab.tam")))
        self.assertTrue(os.path.exists(os.path.join(thu_muc, f"{moi}.ket-qua.json")))   # mới xử lý: giữ cho động cơ quy trình đọc
        cho = self.tep("data/tu-xa-trang-thai/cho/ketoan-01.json")
        cu_14 = time.time() - 15 * 86400
        os.utime(cho, (cu_14, cu_14))
        self.xu_ly()
        self.assertFalse(os.path.exists(cho))

    def test_lenh_xu_ly_tu_xa_co_trong_tro_giup(self):
        r = self.chay("khong-co-lenh-nay")
        self.assertIn("xu-ly-tu-xa", r.stdout + r.stderr)

    # ---- P5: Tự động hóa NetBird REST API ----
    def bat_api_gia(self, peers=None, next_key="NB_KHOA_12345678"):
        thu_tu_log = self.tep("sim/thu-tu.log")

        class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
            daemon_threads = True

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def _ok(self, code, obj):
                b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def _auth(self):
                if self.headers.get("Authorization") != f"Token {self.server.token}":
                    self._ok(401, {"message": "unauthorized"})
                    return False
                return True

            def do_GET(self):
                if not self._auth():
                    return
                if self.path == "/api/groups":
                    self._ok(200, [{"id": "grp_ct", "name": "congtac"}])
                elif self.path == "/api/peers":
                    self._ok(200, self.server.peers)
                else:
                    self._ok(404, {})

            def do_POST(self):
                if not self._auth():
                    return
                n = int(self.headers.get("Content-Length") or "0")
                body = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
                self.server.setup_reqs.append(body)
                if self.server.fail_post:
                    self._ok(self.server.fail_post, {"message": "setup-key loi"})
                    return
                self._ok(200, {"id": "sk_1", "key": self.server.next_key})

            def do_DELETE(self):
                if not self._auth():
                    return
                pid = self.path.rsplit("/", 1)[-1]
                with open(thu_tu_log, "a", encoding="utf-8") as f:
                    f.write(f"api-delete {pid}\n")
                if self.server.fail_delete:
                    self._ok(self.server.fail_delete, {"message": "api loi"})
                    return
                self.server.deleted.append(pid)
                self.server.peers = [p for p in self.server.peers if p.get("id") != pid]
                self.send_response(204)
                self.end_headers()

        srv = Srv(("127.0.0.1", 0), Handler)
        srv.token = "nbp_test_token_123456"
        srv.peers = list(peers or [])
        srv.next_key = next_key
        srv.setup_reqs = []
        srv.deleted = []
        srv.fail_post = 0
        srv.fail_delete = 0
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        self.addCleanup(srv.server_close)
        url = f"http://127.0.0.1:{srv.server_port}"
        return srv, url

    def cau_hinh_api_qua_lenh(self, token="nbp_test_token_123456", nhom="grp_ct", url=""):
        return self.chay("dat-khoa-netbird", "--tu-stdin", stdin=f"{token}\n{nhom}\n{url}\n")

    def test_dat_khoa_netbird_tu_stdin_kiem_tra_va_xoa(self):
        srv, url = self.bat_api_gia()
        r = self.cau_hinh_api_qua_lenh(token=srv.token, nhom="grp_ct", url=url)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        conf = self.tep("secrets/netbird-api")
        self.assertTrue(os.path.exists(conf))
        self.assertEqual(stat.S_IMODE(os.stat(conf).st_mode), 0o600)
        self.assertNotIn(srv.token, r.stdout + r.stderr)
        self.assertTrue(self.trang_thai()["netbird_api_san_sang"])

        # Token sai không được ghi đè tệp hợp lệ đang có
        r_sai = self.cau_hinh_api_qua_lenh(token="nbp_sai_123456789", nhom="grp_ct", url=url)
        self.assertNotEqual(r_sai.returncode, 0)
        self.assertFalse(os.path.exists(conf + ".moi"))
        self.assertIn(srv.token, open(conf, encoding="utf-8").read())

        # --xoa gỡ tệp và cập nhật trang-thai.json
        r_xoa = self.chay("dat-khoa-netbird", "--xoa")
        self.assertEqual(r_xoa.returncode, 0, r_xoa.stderr)
        self.assertFalse(os.path.exists(conf))
        self.assertFalse(self.trang_thai()["netbird_api_san_sang"])

        # Trợ giúp có dat-khoa-netbird
        self.assertIn("dat-khoa-netbird", self.chay("khong-co-lenh-nay").stderr + self.chay("khong-co-lenh-nay").stdout)

    def test_duyet_tu_xa_qua_lan_tu_tao_va_day_setup_key_api(self):
        srv, url = self.bat_api_gia(peers=[{"id": "p_box", "name": "box", "ip": IP_BOX_VPN}],
                                    next_key="NB_LAN_KEY_98765432")
        self.tao_may(nb=nb_status())
        open(self.tep("secrets/tinh-trang-key"), "w", encoding="utf-8").write("khoa-tinh-trang-0123456789abcdef\n")
        self.assertEqual(self.cau_hinh_api_qua_lenh(srv.token, "grp_ct", url).returncode, 0)

        # Báo cáo tình trạng đã ký + SSH known_hosts + mock ssh & ansible-playbook thành công
        spec = __import__("importlib.util").util.spec_from_file_location("mt", self.tep("lib/onebee-may-tram.py"))
        mt = __import__("importlib.util").util.module_from_spec(spec)
        spec.loader.exec_module(mt)
        os.makedirs(self.tep("data/tinh-trang-may"), exist_ok=True)
        now = time.time()
        dl = json.dumps({"ten": "ketoan-01", "ip": "192.168.1.55", "gui_luc": now})
        json.dump({"ten": "ketoan-01", "dinh_dang": 2, "du_lieu": dl,
                   "ky": mt.ky_bao_cao("pw-repo-ketoan-01", dl), "nhan_luc": now},
                  open(self.tep("data/tinh-trang-may/ketoan-01.json"), "w"))
        open(self.tep("ssh/known_hosts"), "w").write("ketoan-01 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAItest\n")
        self.gia_lenh("ssh", 'echo "RESTIC_PASSWORD=pw-repo-ketoan-01"')

        nb_moi = json.dumps(NB_STATUS)
        self.gia_lenh("ansible-playbook", f'''
for a in "$@"; do
  echo "$a" >> "${{SIM}}/ansible-args.log"
  if [[ "$a" == onebee_cau_hinh_dir=* ]]; then
    cp "${{a#onebee_cau_hinh_dir=}}/ketoan-01.env" "${{SIM}}/pushed.env"
  elif [[ "$a" == onebee_tu_xa_khoa_tep=* ]]; then
    f="${{a#onebee_tu_xa_khoa_tep=}}"
    stat -c '%a' "$f" 2>/dev/null > "${{SIM}}/khoa-mode" || stat -f '%Lp' "$f" > "${{SIM}}/khoa-mode"
    cat "$f" > "${{SIM}}/khoa-pushed"
  fi
done
cat <<'JSON' > "${{SIM}}/nb-status.json"
{nb_moi}
JSON
exit 0
''')
        r = self.chay("duyet-tu-xa", "ketoan-01", "--ngay", "7", "--dong-y")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(srv.setup_reqs), 1)
        self.assertEqual(open(self.tep("sim/khoa-pushed"), encoding="utf-8").read().strip(), "NB_LAN_KEY_98765432")
        self.assertEqual(open(self.tep("sim/khoa-mode"), encoding="utf-8").read().strip(), "600")
        args_log = open(self.tep("sim/ansible-args.log"), encoding="utf-8").read()
        self.assertEqual(args_log.count("dong-bo-may-tram.yml"), 1)   # chỉ đẩy đúng 1 lần (không lặp sau khi đã đẩy kèm key)
        self.assertIn(f"onebee_tu_xa_box_ip={IP_BOX_VPN}", args_log)
        env_pushed = open(self.tep("sim/pushed.env"), encoding="utf-8").read()
        self.assertIn(f"BOX_IP_TU_XA={IP_BOX_VPN}", env_pushed)
        self.assertRegex(env_pushed, r"(?m)^TU_XA_HET_HAN=[1-9]\d*$")
        # Khóa tạm trong /run đã xóa, lượt duyệt & tường lửa đã mở
        self.assertEqual(os.listdir(self.tep("run")), [])
        self.assertTrue(os.path.exists(self.tep("tu-xa/ketoan-01")))
        self.assertIn(IP_MAY, open(self.tep("tuong-lua-tu-xa.conf"), encoding="utf-8").read())

    def test_xu_ly_duyet_ngoai_lan_tao_ma_kich_hoat_va_giu_yeu_cau_cho(self):
        srv, url = self.bat_api_gia(peers=[{"id": "p_box", "name": "box", "ip": IP_BOX_VPN}],
                                    next_key="NB_REMOTE_KEY_123456")
        self.tao_may(nb=nb_status())
        self.assertEqual(self.cau_hinh_api_qua_lenh(srv.token, "grp_ct", url).returncode, 0)
        self.dat_yeu_cau("XIN")
        self.xu_ly()
        id_ = self.dat_yeu_cau("DUYET", ngay=14)
        self.xu_ly()
        kq = self.ket_qua(id_)
        self.assertTrue(kq["thanh_cong"], kq)
        self.assertEqual(kq.get("ma_kich_hoat"), "NB_REMOTE_KEY_123456")
        self.assertEqual(kq.get("box_ip_vpn"), IP_BOX_VPN)
        self.assertIn("ngoài văn phòng", kq["thong_bao"])
        # Tuyệt đối không lộ key trong trang-thai.json hay mở tường lửa khi máy chưa nối, nhưng giữ yêu cầu chờ để bấm Duyệt lại
        self.assertFalse(os.path.exists(self.tep("tu-xa/ketoan-01")))
        self.assertEqual(self.log("tuong-lua"), [])
        self.assertTrue(os.path.exists(self.tep("data/tu-xa-trang-thai/cho/ketoan-01.json")))
        self.assertNotIn("NB_REMOTE_KEY_123456", open(self.tep("data/tu-xa-trang-thai/trang-thai.json"), encoding="utf-8").read())
        self.assertEqual(os.listdir(self.tep("run")), [])

        # Máy ngoài văn phòng nhập mã → xuất hiện trong NetBird → bấm Duyệt lần 2 mở tường lửa và xóa yêu cầu chờ
        json.dump(NB_STATUS, open(self.tep("sim/nb-status.json"), "w"))
        id2 = self.dat_yeu_cau("DUYET", ngay=14)
        self.xu_ly()
        kq2 = self.ket_qua(id2)
        self.assertTrue(kq2["thanh_cong"], kq2)
        self.assertNotIn("ma_kich_hoat", kq2)
        self.assertTrue(os.path.exists(self.tep("tu-xa/ketoan-01")))
        self.assertFalse(os.path.exists(self.tep("data/tu-xa-trang-thai/cho/ketoan-01.json")))

    def test_thu_hoi_tu_xa_va_het_han_fail_closed_voi_netbird_api(self):
        srv, url = self.bat_api_gia(peers=[
            {"id": "p_box", "name": "box", "ip": IP_BOX_VPN},
            {"id": "p_kt01", "name": "ketoan-01", "dns_label": "ketoan-01.netbird.cloud", "ip": IP_MAY},
            {"id": "p_hh02", "name": "kho-02", "dns_label": "kho-02.netbird.cloud", "ip": "100.92.1.8"},
        ])
        self.tao_may()
        self.tao_may("kho-02")
        self.assertEqual(self.cau_hinh_api_qua_lenh(srv.token, "grp_ct", url).returncode, 0)
        self.dat_luot("ketoan-01", IP_MAY, het_han=int(time.time()) + 3600)

        r = self.chay("thu-hoi-tu-xa", "ketoan-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Đã xóa thiết bị ketoan-01", r.stdout)
        self.assertEqual(srv.deleted, ["p_kt01"])
        # Fail-closed: tuong-lua bat -> conntrack -D -> api-delete
        tt = self.log("thu-tu")
        i_tl = next(i for i, x in enumerate(tt) if x == "tuong-lua bat")
        i_ct = next(i for i, x in enumerate(tt) if x == f"conntrack -D -s {IP_MAY}")
        i_api = next(i for i, x in enumerate(tt) if x == "api-delete p_kt01")
        self.assertLess(i_tl, i_ct)
        self.assertLess(i_ct, i_api)

        # Khi NetBird API lỗi HTTP 500: cả thu-hoi-tu-xa lẫn tu-xa-ap-dung (hết hạn) VẪN đóng tường lửa + cắt conntrack + thoát 0
        srv.peers.append({"id": "p_kt01", "name": "ketoan-01", "dns_label": "ketoan-01.netbird.cloud", "ip": IP_MAY})
        srv.fail_delete = 500
        self.dat_luot("ketoan-01", IP_MAY, het_han=int(time.time()) + 3600)
        r_loi = self.chay("thu-hoi-tu-xa", "ketoan-01")
        self.assertEqual(r_loi.returncode, 0, r_loi.stderr)
        self.assertIn("CẢNH BÁO:", r_loi.stderr)
        self.assertFalse(os.path.exists(self.tep("tu-xa/ketoan-01")))
        self.assertEqual(open(self.tep("tuong-lua-tu-xa.conf"), encoding="utf-8").read(), 'TU_XA_CHO_PHEP=""\n')

        self.dat_luot("kho-02", "100.92.1.8", het_han=int(time.time()) - 10)
        r_hh = self.chay("tu-xa-ap-dung")
        self.assertEqual(r_hh.returncode, 0, r_hh.stderr)
        self.assertIn("CẢNH BÁO:", r_hh.stderr)
        self.assertFalse(os.path.exists(self.tep("tu-xa/kho-02")))

    def test_in_cau_hinh_may_kem_netbird_url_tu_host(self):
        common = self.tep("lib/common.sh")
        cu = open(common, encoding="utf-8").read()
        moi = cu.replace('NETBIRD_URL=""', 'NETBIRD_URL="https://netbird.htx.vn"', 1)
        self.assertNotEqual(cu, moi)
        open(common, "w", encoding="utf-8").write(moi)
        self.addCleanup(lambda: open(common, "w", encoding="utf-8").write(cu))
        self.tao_may()
        r = self.chay("them-may", "ketoan-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("NETBIRD_URL=https://netbird.htx.vn", r.stdout.splitlines())


def shlex_quote(s):
    import shlex
    return shlex.quote(s)


if __name__ == "__main__":
    unittest.main()
