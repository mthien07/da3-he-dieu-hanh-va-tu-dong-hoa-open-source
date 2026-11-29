#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm thử đơn vị cho công cụ tự chọn đường tới Box trên máy trạm (ket-noi-box/files/onebee-chon-duong-box):
bắt tay TLS với CA đã ghim tới BOX_IP:443 (server_hostname=BOX_TEN) để phân biệt Box thật trong LAN với mạng ngoài;
chỉ ghi /etc/hosts khi dòng # onebee-box thay đổi; xuất tệp trạng thái chỉ-đọc cho Trung tâm OneBee. Chạy: python3 -m unittest tests/desktop/test_onebee_chon_duong_box.py"""
import json
import os
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.abspath(os.path.join(HERE, "../../desktop/ansible/roles/ket-noi-box/files/onebee-chon-duong-box"))
TAO_CA = os.path.abspath(os.path.join(HERE, "../../box/ansible/roles/box-stack/files/onebee-ca.sh"))

BOX_IP = "127.0.0.1"
BOX_TEN = "box.kiem-thu.onebee.internal"
BOX_IP_TU_XA = "100.64.0.1"


class HandlerGia(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipUnless(shutil.which("openssl"), "cần openssl")
class ChonDuongBox(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = cls.t = cls.tmp.name
        subprocess.run(["bash", TAO_CA, f"{t}/ca", "kiem-thu", BOX_IP], check=True, capture_output=True)
        subprocess.run(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", f"{t}/l.key"],
                       check=True, capture_output=True)
        subprocess.run(["openssl", "req", "-new", "-key", f"{t}/l.key", "-subj", f"/CN={BOX_TEN}", "-out", f"{t}/l.csr"],
                       check=True, capture_output=True)
        # Chứng chỉ đúng: do CA của Box cấp cho đúng tên BOX_TEN
        with open(f"{t}/l-dung.ext", "w", encoding="utf-8") as f:
            f.write(f"subjectAltName=DNS:{BOX_TEN},IP:{BOX_IP}\nbasicConstraints=CA:FALSE\n")
        subprocess.run(["openssl", "x509", "-req", "-in", f"{t}/l.csr", "-CA", f"{t}/ca/inter.crt",
                        "-CAkey", f"{t}/ca/inter.key", "-CAcreateserial", "-days", "30",
                        "-extfile", f"{t}/l-dung.ext", "-out", f"{t}/l-dung.crt"], check=True, capture_output=True)
        with open(f"{t}/chuoi-dung.pem", "w", encoding="utf-8") as f:
            f.write(open(f"{t}/l-dung.crt", encoding="utf-8").read() + open(f"{t}/ca/inter.crt", encoding="utf-8").read())

        # Chứng chỉ đúng CA của Box nhưng cấp cho tên khác (DNS:khac.kiem-thu.onebee.internal, khác BOX_TEN)
        with open(f"{t}/l-sai-ten.ext", "w", encoding="utf-8") as f:
            f.write("subjectAltName=DNS:khac.kiem-thu.onebee.internal\nbasicConstraints=CA:FALSE\n")
        subprocess.run(["openssl", "x509", "-req", "-in", f"{t}/l.csr", "-CA", f"{t}/ca/inter.crt",
                        "-CAkey", f"{t}/ca/inter.key", "-CAcreateserial", "-days", "30",
                        "-extfile", f"{t}/l-sai-ten.ext", "-out", f"{t}/l-sai-ten.crt"], check=True, capture_output=True)
        with open(f"{t}/chuoi-sai-ten.pem", "w", encoding="utf-8") as f:
            f.write(open(f"{t}/l-sai-ten.crt", encoding="utf-8").read() + open(f"{t}/ca/inter.crt", encoding="utf-8").read())

        # Chứng chỉ của một CA LẠ (thiết bị giả danh Box ở mạng khách sạn)
        subprocess.run(["bash", TAO_CA, f"{t}/ca-la", "kiem-thu", BOX_IP], check=True, capture_output=True)
        subprocess.run(["openssl", "x509", "-req", "-in", f"{t}/l.csr", "-CA", f"{t}/ca-la/inter.crt",
                        "-CAkey", f"{t}/ca-la/inter.key", "-CAcreateserial", "-days", "30",
                        "-extfile", f"{t}/l-dung.ext", "-out", f"{t}/l-la.crt"], check=True, capture_output=True)
        with open(f"{t}/chuoi-la.pem", "w", encoding="utf-8") as f:
            f.write(open(f"{t}/l-la.crt", encoding="utf-8").read() + open(f"{t}/ca-la/inter.crt", encoding="utf-8").read())

        cls.ca = f"{t}/ca/root.crt"
        cls.cong_dung = cls.chay_tls(f"{t}/chuoi-dung.pem", f"{t}/l.key")
        cls.cong_sai_ten = cls.chay_tls(f"{t}/chuoi-sai-ten.pem", f"{t}/l.key")
        cls.cong_ca_la = cls.chay_tls(f"{t}/chuoi-la.pem", f"{t}/l.key")
        # Cổng đóng: mở rồi đóng ngay để lấy số cổng trống
        s = HTTPServer((BOX_IP, 0), HandlerGia)
        cls.cong_dong = s.server_port
        s.server_close()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def chay_tls(cls, chuoi_pem, khoa_pem):
        sv = HTTPServer((BOX_IP, 0), HandlerGia)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(chuoi_pem, khoa_pem)
        sv.socket = ctx.wrap_socket(sv.socket, server_side=True)
        threading.Thread(target=sv.serve_forever, daemon=True).start()
        return sv.server_port

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.conf = os.path.join(self.d.name, "may-tram.env")
        self.hosts = os.path.join(self.d.name, "hosts")
        with open(self.hosts, "w", encoding="utf-8") as f:
            f.write("127.0.0.1 localhost\n10.0.0.5 may-in.lan # may-in\n")
        self.trang_thai = os.path.join(self.d.name, "tu-xa-trang-thai.json")
        # netbird giả: ghi dấu mỗi lần được gọi, in nội dung status.json; socket giả chỉ có khi "daemon đang chạy"
        self.bin = os.path.join(self.d.name, "bin")
        os.makedirs(self.bin)
        self.sock = os.path.join(self.d.name, "netbird.sock")
        self.dau_goi = os.path.join(self.d.name, "da-goi-netbird")
        with open(os.path.join(self.bin, "netbird"), "w", encoding="utf-8") as f:
            f.write(f'#!/bin/sh\ntouch "{self.dau_goi}"\ncat "{self.d.name}/status.json"\n')
        os.chmod(os.path.join(self.bin, "netbird"), 0o755)

    def dat_netbird(self, trang_thai="Connected", ip="100.64.0.7/16", daemon_chay=True):
        with open(os.path.join(self.d.name, "status.json"), "w", encoding="utf-8") as f:
            json.dump({"daemonStatus": trang_thai, "netbirdIp": ip}, f)
        if daemon_chay:
            open(self.sock, "w").close()

    def doc_trang_thai(self):
        with open(self.trang_thai, encoding="utf-8") as f:
            return json.load(f)

    def ghi_conf(self, box_ip=BOX_IP, box_ten=BOX_TEN, box_ip_tu_xa=None):
        dong = ["MAY_TRAM=ketoan-01"]
        if box_ip is not None:
            dong.append(f"BOX_IP={box_ip}")
        if box_ten is not None:
            dong.append(f"BOX_TEN={box_ten}")
        if box_ip_tu_xa is not None:
            dong.append(f"BOX_IP_TU_XA={box_ip_tu_xa}")
        with open(self.conf, "w", encoding="utf-8") as f:
            f.write("\n".join(dong) + "\n")

    def chay(self, *args, cong=None, ca=None):
        env = dict(
            os.environ,
            ONEBEE_CONF=self.conf,
            ONEBEE_HOSTS=self.hosts,
            ONEBEE_CA=self.ca if ca is None else ca,
            ONEBEE_PORT=str(self.cong_dung if cong is None else cong),
            ONEBEE_TU_XA_TRANG_THAI=self.trang_thai,
            ONEBEE_NETBIRD_SOCK=self.sock,
            PATH=self.bin + os.pathsep + os.environ.get("PATH", ""),
        )
        return subprocess.run([sys.executable, SCRIPT, *args], env=env, capture_output=True, text=True, timeout=15)

    def doc_hosts(self):
        with open(self.hosts, encoding="utf-8") as f:
            return f.read().splitlines()

    def test_khong_co_ip_tu_xa_ghi_dong_lan(self):
        self.ghi_conf(box_ip_tu_xa=None)
        r = self.chay(cong=self.cong_dong)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("đã đổi", r.stdout)
        self.assertEqual(self.doc_hosts()[-1], f"{BOX_IP} {BOX_TEN} # onebee-box")
        self.assertEqual(self.chay("--xem").stdout.strip(), "mạng văn phòng")

    def test_co_ip_tu_xa_va_tls_lan_dat_thi_dung_lan(self):
        self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)
        r = self.chay(cong=self.cong_dung)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.doc_hosts()[-1], f"{BOX_IP} {BOX_TEN} # onebee-box")
        self.assertEqual(self.chay("--xem").stdout.strip(), "mạng văn phòng")

    def test_co_ip_tu_xa_khong_ai_nghe_lan_thi_dung_vpn(self):
        self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)
        r = self.chay(cong=self.cong_dong)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.doc_hosts()[-1], f"{BOX_IP_TU_XA} {BOX_TEN} # onebee-box")
        self.assertEqual(self.chay("--xem").stdout.strip(), "từ xa qua VPN")

    def test_co_ip_tu_xa_chung_chi_ca_khac_thi_dung_vpn(self):
        self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)
        r = self.chay(cong=self.cong_ca_la)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.doc_hosts()[-1], f"{BOX_IP_TU_XA} {BOX_TEN} # onebee-box")

    def test_co_ip_tu_xa_chung_chi_dung_ca_nhung_sai_ten_thi_dung_vpn(self):
        self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)
        r = self.chay(cong=self.cong_sai_ten)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.doc_hosts()[-1], f"{BOX_IP_TU_XA} {BOX_TEN} # onebee-box")

    def test_chay_hai_lan_khong_doi_mtime(self):
        self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)
        r1 = self.chay(cong=self.cong_dung)
        self.assertEqual(r1.returncode, 0, r1.stderr)
        self.assertIn("đã đổi", r1.stdout)
        t_cu = os.path.getmtime(self.hosts) - 10
        os.utime(self.hosts, (t_cu, t_cu))
        r2 = self.chay(cong=self.cong_dung)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertEqual(r2.stdout.strip(), "")
        self.assertEqual(os.path.getmtime(self.hosts), t_cu)

    def test_box_ten_sai_dang_go_dong_va_giu_dong_khac(self):
        self.ghi_conf(box_ip_tu_xa=None)
        self.chay(cong=self.cong_dong)
        self.assertEqual(len(self.doc_hosts()), 3)
        for ten_sai in ("evil.com", "Box.UPPER.onebee.internal", "box..onebee.internal", ""):
            self.ghi_conf(box_ten=ten_sai)
            r = self.chay(cong=self.cong_dong)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(self.doc_hosts(), ["127.0.0.1 localhost", "10.0.0.5 may-in.lan # may-in"])
        self.assertEqual(self.chay("--xem").stdout.strip(), "chưa nối Box")

    def test_ip_tu_xa_ngoai_dai_vpn_bi_coi_nhu_khong_co(self):
        self.ghi_conf(box_ip_tu_xa="1.2.3.4")
        r = self.chay(cong=self.cong_dong)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.doc_hosts()[-1], f"{BOX_IP} {BOX_TEN} # onebee-box")

    # ---- Tệp trạng thái cho Trung tâm OneBee ----

    def test_trang_thai_lan_dung_dinh_dang_quyen_va_khong_bi_mat(self):
        self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)
        with open(self.conf, "a", encoding="utf-8") as f:
            f.write("RESTIC_REPOSITORY=rest:https://u:MAT-KHAU-BI-MAT@box:8000/x\nNETBIRD_URL=https://vpn.bi-mat.vn\n")
        r = self.chay(cong=self.cong_dung)
        self.assertEqual(r.returncode, 0, r.stderr)
        tt = self.doc_trang_thai()
        self.assertEqual(set(tt), {"duong", "het_han", "netbird_ip", "cap_nhat_luc"})
        self.assertEqual((tt["duong"], tt["het_han"], tt["netbird_ip"]), ("lan", 0, ""))
        self.assertIsInstance(tt["cap_nhat_luc"], int)
        self.assertAlmostEqual(tt["cap_nhat_luc"], time.time(), delta=60)
        self.assertEqual(os.stat(self.trang_thai).st_mode & 0o777, 0o644)
        with open(self.trang_thai, encoding="utf-8") as f:
            noi_dung = f.read()
        for bi_mat in ("MAT-KHAU-BI-MAT", "bi-mat.vn", "RESTIC"):
            self.assertNotIn(bi_mat, noi_dung)
        # Ghi nguyên tử: không sót tệp tạm trong thư mục
        self.assertEqual(sorted(x for x in os.listdir(self.d.name) if x.startswith(".tu-xa")), [])

    def test_trang_thai_lan_khi_chua_co_ip_tu_xa_va_box_tra_loi(self):
        self.ghi_conf(box_ip_tu_xa=None)
        self.assertEqual(self.chay(cong=self.cong_dung).returncode, 0)
        self.assertEqual(self.doc_trang_thai()["duong"], "lan")

    def test_trang_thai_chua_noi_khi_ra_ngoai_ma_chua_co_vpn(self):
        # Chưa có IP VPN, Box trong LAN không trả lời: hosts vẫn trỏ IP LAN như bản cũ nhưng trạng thái phải nói thật là chưa nối
        self.ghi_conf(box_ip_tu_xa=None)
        r = self.chay(cong=self.cong_dong)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.doc_hosts()[-1], f"{BOX_IP} {BOX_TEN} # onebee-box")
        self.assertEqual(self.doc_trang_thai()["duong"], "chua_noi")

    def test_trang_thai_chua_noi_khi_thieu_ten_box(self):
        self.ghi_conf(box_ten=None)
        self.assertEqual(self.chay(cong=self.cong_dung).returncode, 0)
        self.assertEqual(self.doc_trang_thai()["duong"], "chua_noi")

    def test_trang_thai_vpn_khi_netbird_dang_noi_kem_ip_va_han(self):
        self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)
        with open(self.conf, "a", encoding="utf-8") as f:
            f.write("TU_XA_HET_HAN=1796000000\n")
        self.dat_netbird("Connected", "100.64.0.7/16")
        r = self.chay(cong=self.cong_dong)
        self.assertEqual(r.returncode, 0, r.stderr)
        tt = self.doc_trang_thai()
        self.assertEqual((tt["duong"], tt["het_han"], tt["netbird_ip"]), ("vpn", 1796000000, "100.64.0.7"))

    def test_het_han_sai_dang_thi_la_khong(self):
        self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)
        self.dat_netbird()
        for rac in ("abc", "-5", "1.5", "99999999999999", ""):
            with open(self.conf, "a", encoding="utf-8") as f:
                f.write(f"TU_XA_HET_HAN={rac}\n")
            self.chay(cong=self.cong_dong)
            self.assertEqual(self.doc_trang_thai()["het_han"], 0, rac)
            self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)

    def test_trang_thai_chua_noi_khi_hosts_tro_vpn_nhung_netbird_chua_nhan(self):
        self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)
        for trang_thai in ("NeedsLogin", "Disconnected"):
            self.dat_netbird(trang_thai, "")
            self.assertEqual(self.chay(cong=self.cong_dong).returncode, 0)
            tt = self.doc_trang_thai()
            self.assertEqual((tt["duong"], tt["netbird_ip"]), ("chua_noi", ""), trang_thai)
            self.assertEqual(self.doc_hosts()[-1], f"{BOX_IP_TU_XA} {BOX_TEN} # onebee-box")

    def test_daemon_tat_khong_goi_netbird_status_de_khong_cho_10_giay(self):
        self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)
        self.dat_netbird("Connected", "100.64.0.7/16", daemon_chay=False)
        bat_dau = time.monotonic()
        r = self.chay(cong=self.cong_dong)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLess(time.monotonic() - bat_dau, 5)
        self.assertFalse(os.path.exists(self.dau_goi), "daemon tắt thì không được gọi netbird")
        self.assertEqual(self.doc_trang_thai()["duong"], "chua_noi")

    def test_netbird_tra_json_hong_thi_khong_vo(self):
        self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)
        self.dat_netbird()
        with open(os.path.join(self.d.name, "status.json"), "w", encoding="utf-8") as f:
            f.write("không phải JSON")
        r = self.chay(cong=self.cong_dong)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.doc_trang_thai()["duong"], "chua_noi")

    def test_khong_ghi_lai_tep_khi_noi_dung_khong_doi(self):
        self.ghi_conf(box_ip_tu_xa=BOX_IP_TU_XA)
        self.assertEqual(self.chay(cong=self.cong_dung).returncode, 0)
        t_cu = os.path.getmtime(self.trang_thai) - 100
        os.utime(self.trang_thai, (t_cu, t_cu))
        cap_nhat_cu = self.doc_trang_thai()["cap_nhat_luc"]
        r = self.chay(cong=self.cong_dung)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, ""))
        self.assertEqual(os.path.getmtime(self.trang_thai), t_cu)
        self.assertEqual(self.doc_trang_thai()["cap_nhat_luc"], cap_nhat_cu)
        # Đổi đường thì ghi lại
        self.assertEqual(self.chay(cong=self.cong_dong).returncode, 0)
        self.assertEqual(self.doc_trang_thai()["duong"], "chua_noi")
        self.assertNotEqual(os.path.getmtime(self.trang_thai), t_cu)

    def test_tep_hong_hoac_thieu_thu_muc_khong_lam_hong_viec_chon_duong(self):
        self.ghi_conf(box_ip_tu_xa=None)
        with open(self.trang_thai, "w", encoding="utf-8") as f:
            f.write("rác")
        self.assertEqual(self.chay(cong=self.cong_dung).returncode, 0)
        self.assertEqual(self.doc_trang_thai()["duong"], "lan")
        # Thư mục đích không tồn tại: cảnh báo trên stderr, /etc/hosts vẫn được cập nhật, thoát 0
        self.trang_thai = os.path.join(self.d.name, "khong-co", "tt.json")
        with open(self.hosts, "w", encoding="utf-8") as f:
            f.write("127.0.0.1 localhost\n")
        r = self.chay(cong=self.cong_dung)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("cảnh báo", r.stderr)
        self.assertIn("đã đổi", r.stdout)
        self.assertEqual(self.doc_hosts()[-1], f"{BOX_IP} {BOX_TEN} # onebee-box")

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "chạy bằng root thì luôn ghi tệp trạng thái")
    def test_khong_phai_root_va_khong_chi_dinh_tep_thi_khong_ghi_va_khong_bat_tay_them(self):
        self.ghi_conf(box_ip_tu_xa=None)
        env = {k: v for k, v in os.environ.items() if k != "ONEBEE_TU_XA_TRANG_THAI"}
        env.update(ONEBEE_CONF=self.conf, ONEBEE_HOSTS=self.hosts, ONEBEE_CA=self.ca, ONEBEE_PORT=str(self.cong_dong))
        r = subprocess.run([sys.executable, SCRIPT], env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(self.trang_thai))
        self.assertEqual(r.stderr, "")


if __name__ == "__main__":
    unittest.main()
