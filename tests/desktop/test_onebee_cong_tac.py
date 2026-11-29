#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm thử đơn vị cho lệnh `onebee-cong-tac` trên máy trạm (ket-noi-box/files/onebee-cong-tac):
`netbird down` luôn chạy trước `netbird up`; cờ của `netbird up` đúng và đủ; setup key chỉ đi qua tệp (không lọt vào argv, cấu hình,
đầu ra) và tệp bị xóa cả khi `netbird up` lỗi; `--box-tu-xa` ghi đúng dòng và từ chối IP ngoài dải 100.64.0.0/10;
`tat` không xoá BOX_IP_TU_XA; `xem` chạy được không cần root."""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.abspath(os.path.join(HERE, "../../desktop/ansible/roles/ket-noi-box/files/onebee-cong-tac"))
BASH = shutil.which("bash") or "bash"


class CongTac(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        t = self.t = self.tmp.name.replace("\\", "/")
        for d in ("bin", "etc/onebee", "sim", "run", "goc"):
            os.makedirs(f"{t}/{d}", exist_ok=True)
        self.conf = f"{t}/etc/onebee/may-tram.env"
        self.hosts = f"{t}/etc/hosts"
        self.os_rel = f"{t}/etc/os-release"
        with open(self.conf, "w", encoding="utf-8") as f:
            f.write("MAY_TRAM=ketoan-01\nBOX_IP=192.168.1.10\nBOX_TEN=box.kiem-thu.onebee.internal\n")
        os.chmod(self.conf, 0o600)
        with open(self.hosts, "w", encoding="utf-8") as f:
            f.write("127.0.0.1 localhost\n192.168.1.10 box.kiem-thu.onebee.internal # onebee-box\n")
        with open(self.os_rel, "w", encoding="utf-8") as f:
            f.write('ID=linuxmint\nID_LIKE="ubuntu debian"\nUBUNTU_CODENAME=noble\nPRETTY_NAME="Linux Mint 22.3"\n')

        def gia(ten, than):
            p = f"{t}/bin/{ten}"
            with open(p, "w", encoding="utf-8") as f:
                f.write(f"#!/usr/bin/env bash\n{than}\n")
            os.chmod(p, 0o755)

        # netbird giả: ghi argv mỗi lần gọi; lúc `up` chụp nội dung + quyền tệp setup key; `up-loi` làm `up` thất bại
        self.netbird_gia = f"{t}/sim/netbird-gia"
        with open(self.netbird_gia, "w", encoding="utf-8") as f:
            f.write("""#!/usr/bin/env bash
echo "netbird $*" >> "${SIM}/calls.log"
case "$1" in
  up)
    while [[ $# -gt 0 ]]; do
      if [[ "$1" == --setup-key-file ]]; then
        echo "${2}" > "${SIM}/keyfile-path"
        echo "$(cat "$2") $(ls -l "$2" | cut -c1-10)" > "${SIM}/keyfile-at-up"
      fi
      shift
    done
    [[ ! -e "${SIM}/up-loi" ]] || exit 1 ;;
  status)
    cat "${SIM}/status.json" 2>/dev/null || exit 1 ;;
esac
exit 0
""")
        os.chmod(self.netbird_gia, 0o755)
        shutil.copy(self.netbird_gia, f"{t}/bin/netbird")
        self.dat_status("Connected", "100.64.0.7/16")
        open(f"{t}/sim/netbird.sock", "w").close()   # daemon đang chạy (có socket)
        gia("onebee-chon-duong-box", 'echo "chon-duong $*" >> "${SIM}/calls.log"\n'
                                     'if [[ "${1:-}" == "--xem" ]]; then echo "từ xa qua VPN"; fi')
        gia("systemctl", 'echo "systemctl $*" >> "${SIM}/calls.log"')
        gia("apt-get", 'echo "apt-get $*" >> "${SIM}/calls.log"\n'
                       '[[ "$*" != *"install -y netbird"* ]] || cp "${SIM}/netbird-gia" "${BIN}/netbird"')
        gia("curl", 'echo "curl $*" >> "${SIM}/calls.log"\n'
                    'while [[ $# -gt 0 ]]; do [[ "$1" != -o ]] || echo "KHOA GIA" > "$2"; shift; done')
        gia("dpkg", 'echo "amd64"')
        os.symlink(sys.executable, f"{t}/bin/python3")   # đọc JSON của netbird; python3 thật có thể nằm cùng thư mục với netbird thật

    def chay(self, *args, gia_root=True):
        env = dict(
            os.environ,
            PATH=self.duong_dan_khep_kin(),
            SIM=f"{self.t}/sim",
            BIN=f"{self.t}/bin",
            ONEBEE_TEST_GOC=f"{self.t}/goc",
            ONEBEE_NETBIRD_SOCK=f"{self.t}/sim/netbird.sock",
            ONEBEE_TEST_RUN_DIR=f"{self.t}/run",
            ONEBEE_CONF=self.conf,
            ONEBEE_HOSTS=self.hosts,
            ONEBEE_TEST_OS_RELEASE=self.os_rel,
            ONEBEE_TEST_ROOT="1" if gia_root else "0",
        )
        return subprocess.run([BASH, SCRIPT, *args], env=env, capture_output=True, text=True, timeout=15)

    def duong_dan_khep_kin(self):
        """PATH chỉ có lệnh giả + các thư mục hệ thống KHÔNG chứa netbird/tailscale thật của máy chạy kiểm thử
        (máy dev có thể đã cài NetBird; kịch bản 'chưa cài' không được nhìn thấy nó)."""
        thu_muc = [d for d in os.environ.get("PATH", "").split(os.pathsep)
                   if d and not any(os.path.exists(os.path.join(d, ten)) for ten in ("netbird", "tailscale"))]
        return os.pathsep.join([f"{self.t}/bin", *thu_muc])

    def dat_status(self, trang_thai, ip):
        with open(f"{self.t}/sim/status.json", "w", encoding="utf-8") as f:
            json.dump({"daemonStatus": trang_thai, "netbirdIp": ip}, f)

    def go_netbird(self):
        os.remove(f"{self.t}/bin/netbird")

    def calls(self):
        p = f"{self.t}/sim/calls.log"
        return open(p, encoding="utf-8").read().splitlines() if os.path.exists(p) else []

    def nb_calls(self, lenh):
        return [c for c in self.calls() if c.startswith(f"netbird {lenh}")]

    def test_bat_goi_netbird_down_truoc_up_voi_du_co_va_khong_lo_khoa(self):
        khoa = "NB-KHOA-A2C8E62B-38F5-4553"
        r = self.chay("bat", "--khoa", khoa)
        self.assertEqual(r.returncode, 0, r.stderr)
        nb = [c for c in self.calls() if c.startswith("netbird ") and not c.startswith("netbird status")]
        self.assertEqual([c.split()[1] for c in nb], ["down", "up"], self.calls())
        up = nb[1]
        for co in ("--hostname=ketoan-01", "--disable-dns", "--disable-client-routes", "--disable-server-routes",
                   "--block-inbound", "--setup-key-file"):
            self.assertIn(co, up)
        self.assertNotIn("--management-url", up)
        self.assertIn("systemctl enable --now netbird", self.calls())
        # Khóa không đi qua argv của bất kỳ lệnh nào, không ghi vào may-tram.env, không hiện trên stdout/stderr
        self.assertFalse([c for c in self.calls() if khoa in c], self.calls())
        self.assertNotIn(khoa, open(self.conf, encoding="utf-8").read())
        self.assertNotIn(khoa, r.stdout + r.stderr)
        self.assertIn("chon-duong ", " ".join(self.calls()))
        self.assertIn("IP NetBird: 100.64.0.7", r.stdout)
        self.assertNotIn("tailscale", " ".join(self.calls()).lower())

    def test_tep_khoa_tam_co_noi_dung_dung_quyen_0600_va_bi_xoa_sau_up(self):
        khoa = "NB-KHOA-A2C8E62B-38F5-4553"
        r = self.chay("bat", "--khoa", khoa)
        self.assertEqual(r.returncode, 0, r.stderr)
        luc_up = open(f"{self.t}/sim/keyfile-at-up", encoding="utf-8").read().strip()
        self.assertEqual(luc_up, f"{khoa} -rw-------")
        tep = open(f"{self.t}/sim/keyfile-path", encoding="utf-8").read().strip()
        self.assertTrue(tep.startswith(f"{self.t}/run/"), tep)
        self.assertEqual(os.listdir(f"{self.t}/run"), [])

    def test_tep_khoa_tam_bi_xoa_ca_khi_netbird_up_loi(self):
        open(f"{self.t}/sim/up-loi", "w").close()
        r = self.chay("bat", "--khoa", "NB-KHOA-A2C8E62B-38F5-4553")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(len(self.nb_calls("up")), 1)
        self.assertEqual(os.listdir(f"{self.t}/run"), [])
        # Lỗi thì không ghi BOX_IP_TU_XA và không báo thành công
        r2 = self.chay("bat", "--khoa", "NB-KHOA-A2C8E62B-38F5-4553", "--box-tu-xa", "100.64.0.1")
        self.assertNotEqual(r2.returncode, 0)
        self.assertNotIn("BOX_IP_TU_XA", open(self.conf, encoding="utf-8").read())

    def test_khoa_tep_dung_tep_co_san_roi_xoa_tep_ke_ca_khi_loi(self):
        for loi in (False, True):
            tep = f"{self.t}/khoa-tu-box"
            with open(tep, "w", encoding="utf-8") as f:
                f.write("NB-KHOA-MOT-LAN-1234\n")
            os.chmod(tep, 0o600)
            if loi:
                open(f"{self.t}/sim/up-loi", "w").close()
            r = self.chay("bat", "--khoa-tep", tep)
            self.assertEqual(r.returncode != 0, loi, r.stderr)
            self.assertIn(f"--setup-key-file {tep}", self.nb_calls("up")[-1])
            self.assertEqual(open(f"{self.t}/sim/keyfile-at-up", encoding="utf-8").read().split()[0], "NB-KHOA-MOT-LAN-1234")
            self.assertFalse(os.path.exists(tep), "tệp khóa dùng một lần phải bị xóa")
            self.assertFalse([c for c in self.calls() if "NB-KHOA-MOT-LAN-1234" in c])

    def test_khoa_sai_cach_dung_bi_tu_choi_truoc_khi_goi_netbird(self):
        tep = f"{self.t}/k"
        with open(tep, "w", encoding="utf-8") as f:
            f.write("NB-KHOA-MOT-LAN-1234\n")
        for args in (["--khoa", "NB-KHOA-12345678", "--khoa-tep", tep],      # cả hai cùng lúc
                     ["--khoa", "ngắn"], ["--khoa", "co khoang trang 123456"],  # sai dạng
                     ["--khoa-tep", f"{self.t}/khong-ton-tai"]):
            r = self.chay("bat", *args)
            self.assertNotEqual(r.returncode, 0, args)
        self.assertEqual(self.nb_calls("up"), [])
        self.assertTrue(os.path.exists(tep), "tệp không dính tới lượt lỗi xác thực thì không bị xóa")

    def test_khong_co_khoa_van_goi_up_khong_setup_key_kem_huong_dan(self):
        r = self.chay("bat")
        self.assertEqual(r.returncode, 0, r.stderr)
        up = self.nb_calls("up")
        self.assertEqual(len(up), 1)
        self.assertNotIn("--setup-key-file", up[0])
        self.assertIn("đăng nhập NetBird", r.stdout)

    def test_management_url_chi_co_khi_cau_hinh_co_netbird_url_hop_le(self):
        with open(self.conf, "a", encoding="utf-8") as f:
            f.write("NETBIRD_URL=https://vpn.htx-anphu.vn:443\n")
        r = self.chay("bat", "--khoa", "NB-KHOA-A2C8E62B-38F5-4553")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--management-url https://vpn.htx-anphu.vn:443", self.nb_calls("up")[-1])
        # URL sai dạng (http, ký tự lạ, có khoảng trắng/lệnh): từ chối, không nối nhầm sang NetBird Cloud
        n = len(self.nb_calls("up"))
        for url in ("http://vpn.htx.vn", "https://vpn.htx.vn;reboot", "ftp://x.vn", "https://", "https://a b.vn"):
            with open(self.conf, "w", encoding="utf-8") as f:
                f.write(f"MAY_TRAM=ketoan-01\nNETBIRD_URL={url}\n")
            r2 = self.chay("bat", "--khoa", "NB-KHOA-A2C8E62B-38F5-4553")
            self.assertNotEqual(r2.returncode, 0, url)
        self.assertEqual(len(self.nb_calls("up")), n)

    def test_chua_co_netbird_thi_them_kho_chinh_thuc_roi_cai_goi(self):
        self.go_netbird()
        r = self.chay("bat", "--khoa", "NB-KHOA-A2C8E62B-38F5-4553")
        self.assertEqual(r.returncode, 0, r.stderr)
        cs = self.calls()
        self.assertTrue(any(c.startswith("curl ") and "https://pkgs.netbird.io/debian/public.key" in c for c in cs), cs)
        dong = open(f"{self.t}/goc/etc/apt/sources.list.d/netbird.list", encoding="utf-8").read()
        self.assertIn("deb [signed-by=/usr/share/keyrings/netbird-archive-keyring.asc] https://pkgs.netbird.io/debian stable main", dong)
        self.assertTrue(os.path.exists(f"{self.t}/goc/usr/share/keyrings/netbird-archive-keyring.asc"))
        self.assertLess(next(i for i, c in enumerate(cs) if c.startswith("apt-get") and " update" in c),
                        next(i for i, c in enumerate(cs) if "install -y netbird" in c))
        self.assertTrue(self.nb_calls("up"))
        # Chạy lại khi kho đã có: không tải khóa nữa
        n_curl = len([c for c in cs if c.startswith("curl ")])
        self.go_netbird()
        self.chay("bat")
        self.assertEqual(len([c for c in self.calls() if c.startswith("curl ")]), n_curl)

    def test_os_khong_ho_tro_bi_tu_choi_khi_phai_cai_netbird(self):
        self.go_netbird()
        with open(self.os_rel, "w", encoding="utf-8") as f:
            f.write('ID=debian\nVERSION_CODENAME=bookworm\nPRETTY_NAME="Debian 12"\n')
        r = self.chay("bat", "--khoa", "NB-KHOA-A2C8E62B-38F5-4553")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Debian 12", r.stderr)
        self.assertFalse([c for c in self.calls() if c.startswith("apt-get")])

    def test_box_tu_xa_ghi_dung_dong_va_tu_choi_ngoai_dai(self):
        r = self.chay("bat", "--box-tu-xa", "100.64.0.1")
        self.assertEqual(r.returncode, 0, r.stderr)
        nd = open(self.conf, encoding="utf-8").read().splitlines()
        self.assertEqual(nd.count("BOX_IP_TU_XA=100.64.0.1"), 1)
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(os.stat(self.conf).st_mode), 0o600)
        # Chạy lại đổi IP khác: thay dòng cũ, không nhân đôi
        r2 = self.chay("bat", "--box-tu-xa", "100.100.5.9")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        nd2 = open(self.conf, encoding="utf-8").read().splitlines()
        self.assertEqual([d for d in nd2 if d.startswith("BOX_IP_TU_XA=")], ["BOX_IP_TU_XA=100.100.5.9"])
        # Từ chối IP ngoài 100.64.0.0/10
        for ip_sai in ("192.168.1.10", "1.2.3.4", "100.63.255.1", "100.128.0.1", "khong-phai-ip"):
            r_sai = self.chay("bat", "--box-tu-xa", ip_sai)
            self.assertNotEqual(r_sai.returncode, 0, ip_sai)
        # File cấu hình vẫn giữ giá trị hợp lệ trước đó
        self.assertIn("BOX_IP_TU_XA=100.100.5.9", open(self.conf, encoding="utf-8").read())

    def test_box_tu_xa_doi_kho_sao_luu_sang_ten_box(self):
        """Máy đã đi mà chưa chuẩn bị (Box không SSH tới để đẩy cấu hình): URL kho sao lưu đang theo IP LAN thì qua VPN
        không tới được. Ghi --box-tu-xa phải đổi luôn máy chủ trong RESTIC_REPOSITORY sang tên Box, đúng dạng Box đẩy khi duyệt."""
        with open(self.conf, "a", encoding="utf-8") as f:
            f.write("RESTIC_REPOSITORY=rest:https://ketoan-01:mk.Ab-9@192.168.1.10:8000/ketoan-01/\nRESTIC_PASSWORD=bi-mat\n")
        r = self.chay("bat", "--box-tu-xa", "100.64.0.1")
        self.assertEqual(r.returncode, 0, r.stderr)
        nd = open(self.conf, encoding="utf-8").read().splitlines()
        self.assertIn("RESTIC_REPOSITORY=rest:https://ketoan-01:mk.Ab-9@box.kiem-thu.onebee.internal:8000/ketoan-01/", nd)
        self.assertIn("RESTIC_PASSWORD=bi-mat", nd)
        # Chạy lại: không đổi gì thêm
        self.chay("bat", "--box-tu-xa", "100.64.0.1")
        self.assertEqual(nd, open(self.conf, encoding="utf-8").read().splitlines())

    def test_box_tu_xa_khong_dung_kho_http_hoac_ip_khac(self):
        """Kho http:// (Box chưa bật HTTPS) hoặc máy chủ không phải BOX_IP thì giữ nguyên: tên Box chỉ có chứng chỉ khi HTTPS bật."""
        for dong in ("RESTIC_REPOSITORY=rest:http://ketoan-01:mk@192.168.1.10:8000/ketoan-01/",
                     "RESTIC_REPOSITORY=rest:https://ketoan-01:mk@10.9.9.9:8000/ketoan-01/"):
            with open(self.conf, "w", encoding="utf-8") as f:
                f.write("MAY_TRAM=ketoan-01\nBOX_IP=192.168.1.10\nBOX_TEN=box.kiem-thu.onebee.internal\n" + dong + "\n")
            r = self.chay("bat", "--box-tu-xa", "100.64.0.1")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(dong, open(self.conf, encoding="utf-8").read().splitlines())

    def test_tat_ha_netbird_tat_dich_vu_va_giu_nguyen_box_ip_tu_xa(self):
        self.chay("bat", "--box-tu-xa", "100.64.0.1")
        r = self.chay("tat")
        self.assertEqual(r.returncode, 0, r.stderr)
        cs = self.calls()
        self.assertIn("netbird down", cs[cs.index("netbird up --hostname=ketoan-01 --disable-dns --disable-client-routes "
                                                   "--disable-server-routes --block-inbound") + 1:])
        self.assertIn("systemctl disable --now netbird", cs)
        self.assertIn("BOX_IP_TU_XA=100.64.0.1", open(self.conf, encoding="utf-8").read())
        self.assertIn("Đã ngắt NetBird", r.stdout)

    def test_tat_chon_lai_duong_sau_khi_da_tat_netbird_de_xuat_trang_thai_dung(self):
        """Tệp trạng thái cho Trung tâm OneBee do onebee-chon-duong-box ghi (chạy bằng root). bat/tat phải gọi nó sau khi
        NetBird đã đổi trạng thái (không kèm --xem), nếu không tệp trạng thái báo sai đường cho tới lần hẹn giờ kế tiếp."""
        self.chay("bat", "--box-tu-xa", "100.64.0.1")
        cs = self.calls()
        self.assertGreater(cs.index("chon-duong "), cs.index("netbird up --hostname=ketoan-01 --disable-dns --disable-client-routes "
                                                             "--disable-server-routes --block-inbound"))
        sau_bat = len(cs)
        self.assertEqual(self.chay("tat").returncode, 0)
        cs = self.calls()[sau_bat:]
        self.assertIn("chon-duong ", cs)
        self.assertGreater(cs.index("chon-duong "), cs.index("systemctl disable --now netbird"))
        self.assertGreater(cs.index("chon-duong "), cs.index("netbird down"))

    def test_tat_khi_chua_cai_netbird_khong_loi(self):
        self.go_netbird()
        r = self.chay("tat")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_xem_chay_duoc_khong_can_root(self):
        r = self.chay("xem", gia_root=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("từ xa qua VPN", r.stdout)
        self.assertIn("NetBird: đã nối — IP 100.64.0.7", r.stdout)
        # bat và tat không có root thì bị từ chối
        self.assertNotEqual(self.chay("bat", gia_root=False).returncode, 0)
        self.assertNotEqual(self.chay("tat", gia_root=False).returncode, 0)
        self.assertEqual(self.nb_calls("up") + self.nb_calls("down"), [])

    def test_xem_noi_ro_tung_trang_thai_netbird(self):
        self.dat_status("Idle", "")
        self.assertIn("NetBird: chưa nối", self.chay("xem", gia_root=False).stdout)
        self.dat_status("NeedsLogin", "")
        self.assertIn("NetBird: cần đăng nhập lại", self.chay("xem", gia_root=False).stdout)
        os.remove(f"{self.t}/sim/status.json")   # netbird status lỗi (ví dụ không có quyền đọc socket) khác với "chưa nối"
        self.assertIn("không đọc được trạng thái", self.chay("xem", gia_root=False).stdout)
        with open(f"{self.t}/sim/status.json", "w", encoding="utf-8") as f:
            f.write("không phải JSON")
        self.assertIn("không đọc được trạng thái", self.chay("xem", gia_root=False).stdout)
        # Daemon tắt (không có socket, trạng thái mặc định khi chưa đi công tác): không gọi 'netbird status' vì lệnh chờ ~10 giây
        os.remove(f"{self.t}/sim/netbird.sock")
        self.dat_status("Connected", "100.64.0.7/16")
        da_goi = len(self.nb_calls("status"))
        r = self.chay("xem", gia_root=False)
        self.assertIn("NetBird: chưa nối (dịch vụ đang tắt)", r.stdout)
        self.assertEqual(len(self.nb_calls("status")), da_goi)
        self.go_netbird()
        self.assertIn("NetBird: chưa cài", self.chay("xem", gia_root=False).stdout)


if __name__ == "__main__":
    unittest.main()
