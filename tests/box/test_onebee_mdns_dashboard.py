#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm thử Task 01 — tên onebee.local (avahi mDNS) và trang chủ Dashboard cổng 80 của Box (không cần Box thật).
Kiểm: box-base cài + bật avahi-daemon, cấu hình chỉ quảng bá IPv4 trên cổng mạng chính, không lộ thông tin máy, tệp dịch vụ http cổng 80;
trang chủ có tên đơn vị (thoát HTML), lối tắt, cẩm nang, ô tình trạng, không tải gì từ Internet;
onebee-trang-thai-web.py tính CPU/RAM/ổ, trạng thái dịch vụ, ghi JSON nguyên tử;
Caddy THẬT (nếu có ONEBEE_TEST_CADDY) trả trang chủ cho Host onebee.local và số liệu không bị lưu đệm.
Chạy: python3 -m unittest"""
import configparser
import importlib.util
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET

import jinja2
import yaml
from markupsafe import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "../..")
ROLES = os.path.join(ROOT, "box/ansible/roles")
TRANG_THAI_PY = os.path.join(ROLES, "box-stack/files/onebee-trang-thai-web.py")
CADDY = os.environ.get("ONEBEE_TEST_CADDY") or shutil.which("caddy")


def nhom_cam_nang():
    with open(os.path.join(ROLES, "box-stack/tasks/main.yml"), encoding="utf-8") as f:
        for t in yaml.safe_load(f):
            facts = t.get("ansible.builtin.set_fact") or {}
            if "onebee_cam_nang_nhom" in facts:
                return facts["onebee_cam_nang_nhom"]
    raise AssertionError("tasks box-stack thiếu onebee_cam_nang_nhom")


def bien(**them):
    v = yaml.safe_load(open(os.path.join(ROOT, "box/ansible/group_vars/all.yml"), encoding="utf-8"))
    v.update(onebee_box_ip="192.168.1.10", onebee_box_ma_don_vi="anphu", onebee_https_hieu_luc=False,
             onebee_kuma_dia_chi="0.0.0.0", onebee_mdns_cong_mang="eth0")
    # Cẩm nang phím tắt dùng chung với máy trạm; bộ cài nạp bằng lookup
    with open(os.path.join(ROOT, "desktop/ansible/roles/theme/files/onebee-cam-nang.json"), encoding="utf-8") as f:
        v["onebee_cam_nang"] = json.load(f)
    v["onebee_cam_nang_nhom"] = nhom_cam_nang()   # bảng tên nhóm do bộ cài đặt (tasks), test không chép lần hai
    v.update(them)
    return v


def ve(duong_dan, **them):
    """Render mẫu Jinja như Ansible (trim_blocks, không tự thoát HTML)."""
    env = jinja2.Environment(keep_trailing_newline=True, trim_blocks=True)
    env.filters["bool"] = bool
    return env.from_string(open(os.path.join(ROLES, duong_dan), encoding="utf-8").read()).render(**bien(**them))


def tasks(role, tep="main.yml"):
    return yaml.safe_load(open(os.path.join(ROLES, role, "tasks", tep), encoding="utf-8"))


def tim(ds, module, dieu_kien=lambda a: True):
    return [t for t in ds if isinstance(t.get(module), dict) and dieu_kien(t[module])]


def cong_trong():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class AvahiMdns(unittest.TestCase):
    def test_box_base_cai_bat_avahi_va_sinh_cau_hinh(self):
        ds = tasks("box-base")
        apt = tim(ds, "ansible.builtin.apt", lambda a: "avahi-daemon" in (a.get("name") or []))
        self.assertTrue(apt, "chưa cài avahi-daemon")
        self.assertIn("avahi-utils", apt[0]["ansible.builtin.apt"]["name"])   # avahi-resolve-host-name để kiểm/chẩn đoán
        dich = {it["dest"]: it["src"] for t in tim(ds, "ansible.builtin.template") for it in t.get("loop") or [t["ansible.builtin.template"]]}
        self.assertEqual(dich.get("/etc/avahi/avahi-daemon.conf"), "avahi-daemon.conf.j2")
        self.assertEqual(dich.get("/etc/avahi/services/http.service"), "avahi-http.service.j2")
        sv = tim(ds, "ansible.builtin.systemd_service", lambda a: a.get("name") == "avahi-daemon.service")
        self.assertTrue(sv, "chưa bật avahi-daemon")
        self.assertIs(sv[0]["ansible.builtin.systemd_service"]["enabled"], True)
        # Tên quảng bá sai dạng thì dừng sớm, không sinh cấu hình avahi hỏng
        self.assertTrue(tim(ds, "ansible.builtin.assert", lambda a: "onebee_box_ten_mdns" in str(a.get("that"))))

    def test_ten_mdns_mac_dinh_la_onebee(self):
        self.assertEqual(bien()["onebee_box_ten_mdns"], "onebee")

    def test_cau_hinh_avahi_chi_ipv4_tren_cong_mang_chinh_khong_lo_thong_tin_may(self):
        cp = configparser.ConfigParser()
        cp.read_string(ve("box-base/templates/avahi-daemon.conf.j2"))
        self.assertEqual(cp["server"]["host-name"], "onebee")
        self.assertEqual(cp["server"]["domain-name"], "local")
        # Chỉ cổng mạng chính: không quảng bá IP mạng Docker (docker0, br-*) cho tên onebee.local
        self.assertEqual(cp["server"]["allow-interfaces"], "eth0")
        # Docker chỉ mở cổng IPv4 → tên chỉ trỏ IPv4, kẻo máy Windows thử IPv6 trước rồi treo
        self.assertEqual(cp["server"]["use-ipv6"], "no")
        self.assertEqual(cp["publish"]["publish-aaaa-on-ipv4"], "no")
        self.assertEqual(cp["publish"]["publish-workstation"], "no")   # không lộ địa chỉ MAC
        self.assertEqual(cp["publish"]["publish-hinfo"], "no")         # không lộ hệ điều hành/CPU

    def test_khong_biet_cong_mang_chinh_thi_bo_allow_interfaces(self):
        cp = configparser.ConfigParser()
        cp.read_string(ve("box-base/templates/avahi-daemon.conf.j2", onebee_mdns_cong_mang=""))
        self.assertNotIn("allow-interfaces", cp["server"])

    def test_tep_dich_vu_http_cong_80(self):
        goc = ET.fromstring(ve("box-base/templates/avahi-http.service.j2"))
        sv = goc.find("service")
        self.assertEqual(sv.findtext("type"), "_http._tcp")
        self.assertEqual(sv.findtext("port"), "80")
        self.assertIn("OneBee Box", goc.findtext("name"))
        self.assertIn("path=/", [t.text for t in sv.findall("txt-record")])


class TrangChu(unittest.TestCase):
    TEN = "HTX Nông nghiệp An Phú"

    def setUp(self):
        self.html = ve("box-stack/templates/index.html.j2", onebee_box_ten_don_vi=self.TEN)

    def test_tieu_de_va_ten_don_vi(self):
        self.assertIn("<title>OneBee Box", self.html)
        self.assertIn(self.TEN, self.html)

    def test_ten_don_vi_duoc_thoat_html(self):
        html = ve("box-stack/templates/index.html.j2", onebee_box_ten_don_vi='<script>alert("x")</script>')
        self.assertNotIn('<script>alert("x")', html)
        self.assertIn("&lt;script&gt;", html)

    def test_loi_tat_tro_ly_ai_thu_muc_chung_ho_tro_cam_nang(self):
        h = self.html
        self.assertIn("Trợ lý AI nội bộ", h)                                          # nút Trợ lý AI trên máy trạm mở khu Trợ lý
        self.assertIn("nút “Trợ lý AI” trong Trung tâm OneBee", h)                   # trong thẻ: không dùng <b> (thẻ dùng <b> làm tiêu đề)
        self.assertIn("Bấm nút <b>Trợ lý AI</b> trong Trung tâm OneBee", h)
        self.assertNotIn("hoi &lt;câu hỏi&gt;", h)                                   # nhân viên không phải gõ lệnh
        self.assertNotIn('data-port="3000"', h)                                       # không còn cổng 3000 ra LAN
        self.assertIn('data-port="443" data-path="quy-trinh/"', h)                   # Quy trình tự động (Node-RED) sau đăng nhập một lần
        self.assertIn("Sổ điều hành", h)                                              # ứng dụng H-P-D-I thay biểu mẫu cũ
        self.assertIn("Bật HTTPS", h)                                                 # ở chế độ HTTP, ứng dụng chưa tồn tại
        self.assertNotIn("form/onebee-ho-tro", h)
        self.assertIn('id="smb-win"', h)                                              # \\onebee.local\chung (Windows)
        self.assertIn('id="smb"', h)                                                  # smb://onebee.local/chung
        self.assertIn('href="#cam-nang"', h)
        self.assertRegex(h, r'id="cam-nang"')
        for y in ("Ctrl + P", "Super + Space", "Ctrl + S"):
            self.assertIn(y, h)

    def test_cam_nang_ve_tu_nguon_chung(self):
        for muc in bien()["onebee_cam_nang"]["phim_tat"]:
            self.assertIn(muc["phim"], self.html, muc["ma"])
        self.assertNotIn("Mở Terminal", self.html)   # nhân viên không phải mở Terminal: bấm biểu tượng Trợ lý trên thanh tác vụ

    def test_cam_nang_du_bon_nhom_dung_thu_tu(self):
        nhom = bien()["onebee_cam_nang_nhom"]
        self.assertEqual([n["ten"] for n in nhom], ["Gõ tiếng Việt", "Màn hình và cửa sổ", "Chụp màn hình", "Soạn thảo"])
        tieu_de = re.findall(r"<li><b>([^<]+)</b></li>", self.html.split('<summary>Phím tắt hay dùng</summary>', 1)[1].split("</details>", 1)[0])
        self.assertEqual(tieu_de, [n["ten"] for n in nhom])
        ma_nhom = {n["ma"] for n in nhom}
        for muc in bien()["onebee_cam_nang"]["phim_tat"]:
            self.assertIn(muc["nhom"], ma_nhom, muc["ma"])   # thêm nhóm mới vào cẩm nang mà quên bảng tên thì báo ngay

    def test_cach_xuat_pdf_dung_chu_tren_man_hinh(self):
        # LibreOffice 24.2 trên Mint 22.3 mở giao diện thẻ (không còn thanh công cụ cũ có nút PDF, thanh menu ẩn):
        # chữ trên màn hình là thẻ "File" → nút "Export Directly as PDF" (bản dịch tiếng Việt chưa dịch hai chữ này)
        h = self.html
        self.assertIn("thẻ <b>File</b>", h)
        self.assertIn("<b>Export Directly as PDF</b>", h)
        for sai in ("Xuất ra PDF", "Tệp →", "Xuất thành PDF", "trên thanh công cụ", "Tập tin → Export As"):
            self.assertNotIn(sai, h)

    def test_o_may_tram_da_sao_luu(self):
        self.assertIn('id="dv-may_tram"', self.html)

    def test_o_tinh_trang_doc_so_lieu_va_khong_dung_innerhtml(self):
        h = self.html
        self.assertIn('fetch("/trang-thai.json"', h)
        for i in ("tt-cpu", "tt-ram", "tt-o-dia", "dv-tro_ly_ai", "dv-thu_muc_chung", "dv-sao_luu"):
            self.assertIn(f'id="{i}"', h)
        self.assertNotIn("innerHTML", h)   # số liệu chỉ gán bằng textContent

    def test_khong_tai_gi_tu_internet_va_nhe(self):
        h = self.html
        self.assertIsNone(re.search(r'<(script|link|img|iframe)[^>]+(src|href)="(https?:)?//', h), "trang chủ tải tài nguyên ngoài")
        self.assertNotIn("<script src", h)
        self.assertLess(len(h.encode()), 24 * 1024)   # 1 tệp, không thư viện ngoài → mở ngay trong LAN


class TrangChuToiGian(unittest.TestCase):
    """Giao diện tối giản: một màu nhấn, nền sáng/tối theo máy, không biểu tượng emoji, không viền màu, không chữ in hoa."""

    TRANG = ("box-stack/templates/index.html.j2", "box-stack/templates/huong-dan-ca.html.j2")

    def dung(self, mau):
        return ve(mau, onebee_box_ip="192.168.1.10")

    def test_khong_emoji(self):
        for mau in self.TRANG:
            h = self.dung(mau)
            self.assertIsNone(re.search("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]", h), mau)

    def test_khong_vien_trai_mau_va_khong_chu_in_hoa(self):
        for mau in self.TRANG:
            h = self.dung(mau)
            self.assertNotIn("border-left", h, mau)
            self.assertNotIn("text-transform", h, mau)

    def test_theo_che_do_sang_toi_cua_may(self):
        for mau in self.TRANG:
            h = self.dung(mau)
            self.assertIn('<meta name="color-scheme" content="light dark">', h, mau)
            self.assertIn("@media (prefers-color-scheme: dark)", h, mau)

    def test_mot_mau_nhan_mat_ong(self):
        h = self.dung(self.TRANG[0])
        self.assertIn("#F5A524", h)
        self.assertNotIn("#2DD4BF", h)   # màu ngọc cũ

    def test_trang_chu_nhe_hon_20_kb_va_co_dong_tom_tat_tinh_trang(self):
        h = self.dung(self.TRANG[0])
        self.assertLess(len(h.encode()), 20 * 1024)
        self.assertIn('id="tt-tom-tat"', h)
        self.assertIn("Mọi thứ đang chạy bình thường", h)

    def test_trang_huong_dan_ca_khong_tai_gi_tu_ngoai(self):
        h = self.dung(self.TRANG[1])
        self.assertIsNone(re.search(r'<(script|link|img|iframe)[^>]+(src|href)="(https?:)?//', h))
        self.assertIn("/onebee-ca.crt", h)


class TrangThaiWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("trang_thai", TRANG_THAI_PY)
        cls.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.m)

    def test_cpu_theo_hai_lan_doc(self):
        self.assertEqual(self.m.phan_tram_cpu("cpu  100 0 100 800 0 0 0 0 0 0", "cpu  150 0 150 900 0 0 0 0 0 0"), 50)
        self.assertEqual(self.m.phan_tram_cpu("cpu  1 0 0 9 0 0 0 0 0 0", "cpu  1 0 0 9 0 0 0 0 0 0"), 0)   # không đổi: không chia 0

    def test_ram_theo_memavailable(self):
        self.assertEqual(self.m.phan_tram_ram("MemTotal:        8000000 kB\nMemFree: 100 kB\nMemAvailable:    2000000 kB\n"), 75)

    def test_sao_luu_lan_cuoi(self):
        bay_gio = 1_800_000_000
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "sao-luu-lan-cuoi")
            self.assertEqual(self.m.sao_luu(f, bay_gio), "chua_co")
            for nd, mong in ((f"DAT {bay_gio - 3600}", "tot"), (f"DAT {bay_gio - 3 * 86400}", "qua_han"),
                             (f"LOI {bay_gio - 60}", "loi"), ("rac", "loi")):
                open(f, "w").write(nd + "\n")
                self.assertEqual(self.m.sao_luu(f, bay_gio), mong, nd)

    def chay(self, docker_ra, smbd_ma, tong_hop=None):
        t = self.t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, t)
        bin_ = os.path.join(t, "bin")
        os.makedirs(bin_)
        for ten, nd in (("docker", f'#!/bin/sh\n{docker_ra}\n'), ("systemctl", f'#!/bin/sh\n[ "$3" = smbd ] && exit {smbd_ma}\nexit 9\n')):
            p = os.path.join(bin_, ten)
            open(p, "w").write(nd)
            os.chmod(p, 0o755)
        proc = os.path.join(t, "proc")
        os.makedirs(proc)
        open(os.path.join(proc, "stat"), "w").write("cpu  100 0 100 800 0 0 0 0 0 0\ncpu0 1 0 0 0 0 0 0 0 0 0\n")
        open(os.path.join(proc, "meminfo"), "w").write("MemTotal: 4000000 kB\nMemAvailable: 3000000 kB\n")
        open(os.path.join(t, "sao-luu-lan-cuoi"), "w").write(f"DAT {int(time.time())}\n")
        if tong_hop is not None:
            open(os.path.join(t, "may-tram-tong-hop"), "w").write(tong_hop)
        ra = os.path.join(t, "site", "trang-thai.json")
        os.makedirs(os.path.dirname(ra))
        r = subprocess.run([sys.executable, TRANG_THAI_PY, ra, t, os.path.join(t, "sao-luu-lan-cuoi")], capture_output=True, text=True,
                           env={**os.environ, "PATH": bin_ + ":/usr/bin:/bin", "ONEBEE_PROC": proc, "ONEBEE_CPU_CHO": "0"})
        self.assertEqual(r.returncode, 0, r.stderr)
        return ra

    def test_ghi_json_day_du_nguyen_tu_va_khong_lo_thong_tin_mang(self):
        ra = self.chay('echo true; echo true', 0)
        d = json.load(open(ra))
        self.assertEqual(set(d), {"cap_nhat", "cpu_phan_tram", "ram_phan_tram", "o_dia", "dich_vu", "may_tram"})
        self.assertEqual(d["ram_phan_tram"], 25)
        self.assertIsNone(d["may_tram"])   # chưa có lần sao lưu đêm nào ghi tổng hợp
        self.assertEqual(set(d["o_dia"]), {"con_trong_gb", "da_dung_phan_tram"})
        self.assertGreater(d["o_dia"]["con_trong_gb"], 0)
        self.assertEqual(d["dich_vu"], {"tro_ly_ai": "chay", "thu_muc_chung": "chay", "sao_luu": "tot"})
        self.assertEqual(stat.S_IMODE(os.stat(ra).st_mode), 0o644)            # Caddy (không phải root) đọc được
        self.assertEqual(os.listdir(os.path.dirname(ra)), ["trang-thai.json"])  # không sót tệp tạm

    def test_tong_hop_may_tram_chi_co_hai_con_so(self):
        d = json.load(open(self.chay('echo true; echo true', 0, '{"tong": 5, "sao_luu_trong_han": 4, "luc": 1762905600}')))
        self.assertEqual(d["may_tram"], {"tong": 5, "sao_luu_trong_han": 4})

    def test_khong_co_tong_hop_may_tram_thi_null(self):
        self.assertIsNone(json.load(open(self.chay('echo true; echo true', 0)))["may_tram"])
        for rac in ("abc", '{"tong": 3, "sao_luu_trong_han": 4}', '{"tong": "5", "sao_luu_trong_han": 4}', '{"tong": 5}'):
            self.assertIsNone(json.load(open(self.chay('echo true; echo true', 0, rac)))["may_tram"], rac)

    def test_dich_vu_ngung_hoac_khong_co_docker(self):
        d = json.load(open(self.chay('echo true; echo false', 3)))
        self.assertEqual(d["dich_vu"]["tro_ly_ai"], "dung")       # Ollama hoặc dịch vụ Trợ lý AI ngừng là Trợ lý không dùng được
        self.assertEqual(d["dich_vu"]["thu_muc_chung"], "dung")
        d = json.load(open(self.chay('echo "Error: No such object" >&2; exit 1', 0)))
        self.assertEqual(d["dich_vu"]["tro_ly_ai"], "dung")


class TrienKhai(unittest.TestCase):
    def test_box_stack_cai_va_hen_gio_cap_nhat_so_lieu(self):
        ds = tasks("box-stack")
        tep = [t["ansible.builtin.copy"] for t in tim(ds, "ansible.builtin.copy", lambda a: a.get("src") == "onebee-trang-thai-web.py")]
        self.assertEqual(tep[0]["dest"], "/usr/local/lib/onebee-box/onebee-trang-thai-web.py")
        sv = tim(ds, "ansible.builtin.systemd_service", lambda a: a.get("name") == "onebee-trang-thai-web.timer")
        self.assertIs(sv[0]["ansible.builtin.systemd_service"]["enabled"], True)
        unit = ve("box-stack/templates/onebee-trang-thai-web.service.j2")
        self.assertIn("/usr/local/lib/onebee-box/onebee-trang-thai-web.py /opt/onebee-box/portal/site/trang-thai.json /srv/onebee "
                      "/var/lib/onebee-box/sao-luu-lan-cuoi", unit)
        self.assertIn("ReadWritePaths=/opt/onebee-box/portal/site", unit)
        self.assertIn("ProtectSystem=strict", unit)
        self.assertRegex(ve("box-stack/templates/onebee-trang-thai-web.timer.j2"), r"OnUnitActiveSec=1min")

    def test_sao_luu_ghi_ket_qua_lan_cuoi(self):
        sh = ve("box-stack/templates/onebee-box-sao-luu.sh.j2")
        than = sh.split("cmd_sao_luu_co_bao_cao() {", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("/var/lib/onebee-box/sao-luu-lan-cuoi", than)
        self.assertIn("DAT", than)

    def test_sao_luu_dem_ghi_tong_hop_may_tram(self):
        sh = ve("box-stack/templates/onebee-box-sao-luu.sh.j2")
        self.assertIn("may_tram_py dem", sh)
        self.assertIn("/var/lib/onebee-box/may-tram-tong-hop", sh)

    def test_dich_vu_tren_trang_chu_mo_bang_ip_box_trung_loi_tat_may_tram(self):
        # Trang chủ mở bằng onebee.local mà Trợ lý AI cũng theo tên đó thì là origin khác với biểu tượng máy trạm (HOI_URL theo IP)
        # → người dùng phải đăng nhập lại. Mọi thẻ dịch vụ phải theo IP Box, chỉ giữ tên Box qua NetBird của kỹ thuật.
        js = ve("box-stack/templates/index.html.j2").split("<script>", 1)[1]
        self.assertIn('var hostDichVu = host === "box.anphu.onebee.internal" ? host : "192.168.1.10";', js)
        self.assertNotRegex(js, r'"//"\s*\+\s*host\s*\+')                # không còn dựng dịch vụ theo tên đang gõ
        self.assertIn('"//" + hostDichVu + ":" + a.getAttribute("data-port")', js)
        self.assertIn('getElementById("smb").textContent = "smb://" + host', js)   # thư mục chung vẫn theo tên .local
        # Lệnh hoi trên máy trạm gọi /ai/ trên tên Box qua HTTPS (tuyến lõi), không theo IP/cổng 3000
        with open(os.path.join(ROLES, "box-stack/templates/onebee-box.sh.j2"), encoding="utf-8") as f:
            sh = f.read()
        self.assertIn('echo "HOI_URL=${AI_URL}"', sh)

    def test_caddy_https_cung_khong_luu_dem_so_lieu(self):
        nd = ve("box-stack/templates/Caddyfile.j2", onebee_https_hieu_luc=True)
        site443 = nd.split("onebee.internal:443 {", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("/trang-thai.json", site443)
        self.assertIn("no-store", site443)


@unittest.skipUnless(CADDY, "cần caddy (ONEBEE_TEST_CADDY)")
class CaddyCong80(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = cls.tmp.name
        os.makedirs(f"{t}/srv")
        open(f"{t}/srv/index.html", "w").write(ve("box-stack/templates/index.html.j2", onebee_box_ten_don_vi="HTX An Phú"))
        open(f"{t}/srv/trang-thai.json", "w").write('{"cpu_phan_tram": 3}')
        cls.cong = cong_trong()
        nd = ve("box-stack/templates/Caddyfile.j2").replace(":80 {", f":{cls.cong} {{").replace("root * /srv\n", f"root * {t}/srv\n")
        open(f"{t}/Caddyfile", "w").write(nd)
        env = {**os.environ, "XDG_DATA_HOME": f"{t}/data", "XDG_CONFIG_HOME": f"{t}/cfg"}
        r = subprocess.run([CADDY, "validate", "--config", f"{t}/Caddyfile", "--adapter", "caddyfile"], capture_output=True, text=True, env=env)
        assert r.returncode == 0, r.stderr[-2000:]
        cls.caddy = subprocess.Popen([CADDY, "run", "--config", f"{t}/Caddyfile", "--adapter", "caddyfile"], env=env,
                                     stdout=subprocess.DEVNULL, stderr=open(f"{t}/caddy.log", "w"))
        for _ in range(100):
            time.sleep(0.1)
            if cls.curl("-o", "/dev/null", "/").returncode == 0:
                return
        raise AssertionError("Caddy không lên: " + open(f"{t}/caddy.log").read()[-2000:])

    @classmethod
    def tearDownClass(cls):
        cls.caddy.terminate()
        cls.caddy.wait(10)
        cls.tmp.cleanup()

    @classmethod
    def curl(cls, *a):
        *tuy_chon, duong = a
        return subprocess.run(["curl", "-sS", "--noproxy", "*", "-m", "10", "--resolve", f"onebee.local:{cls.cong}:127.0.0.1", *tuy_chon,
                               f"http://onebee.local:{cls.cong}{duong}"], capture_output=True, text=True)

    def test_onebee_local_tra_trang_chu(self):
        r = self.curl("-i", "/")
        self.assertRegex(r.stdout, r"^HTTP/1.1 200")
        self.assertIn("OneBee Box", r.stdout)
        self.assertIn("HTX An Phú", r.stdout)
        self.assertRegex(r.stdout, r"(?i)x-frame-options: DENY")
        self.assertNotRegex(r.stdout, r"(?im)^server:")

    def test_so_lieu_khong_bi_luu_dem(self):
        r = self.curl("-i", "/trang-thai.json")
        self.assertRegex(r.stdout, r"^HTTP/1.1 200")
        self.assertRegex(r.stdout, r"(?i)cache-control: no-store")
        self.assertRegex(r.stdout, r"(?i)content-type: application/json")


if __name__ == "__main__":
    unittest.main()
