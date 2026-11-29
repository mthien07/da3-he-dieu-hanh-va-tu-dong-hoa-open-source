#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm thử tường lửa OneBee Box (box-firewall/files/onebee-tuong-lua) bằng iptables GIẢ ghi lại từng lệnh (không đụng tường lửa thật).
Kiểm cấu trúc quy tắc (rà soát bảo mật F5): lọc MỌI cổng mạng trừ lo/docker*/br-*; LAN chỉ qua cổng mạng chính; NetBird (wt0) chỉ địa chỉ khai báo;
chạy lại không nhân đôi quy tắc. Chạy: python3 -m unittest"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import jinja2
import yaml

# Windows: system32 có bash.exe của WSL, CreateProcess ưu tiên nó trước PATH → chọn bash đúng bằng đường đầy đủ
BASH = shutil.which("bash") or "bash"

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "../../box/ansible/roles/box-firewall/files/onebee-tuong-lua")

IPT_GIA = r'''#!/bin/bash
# iptables giả: nhớ trạng thái trong thư mục $ONEBEE_FW (một file mỗi chuỗi, mỗi dòng một quy tắc dạng "-A chuỗi …");
# bảng khác filter (-t mangle) nằm trong thư mục con cùng tên
d="$ONEBEE_FW/$(basename "$0")"; mkdir -p "$d"
echo "$0 $*" >> "$ONEBEE_FW/lenh.log"
if [ "$1" = -t ]; then [ "$2" = filter ] || d="$d/$2"; mkdir -p "$d"; shift 2; fi
# ONEBEE_FW_MANGLE_LOI=1: bảng mangle không dùng được (thiếu mô-đun, LXC, iptables-nft lệch)
[ -n "${ONEBEE_FW_MANGLE_LOI:-}" ] && [ "${d##*/}" = mangle ] && exit 2
case "$1" in
  -S) if [ -n "${2:-}" ]; then [ -f "$d/$2" ] || exit 1; cat "$d/$2"; else find "$d" -maxdepth 1 -type f -exec cat {} + 2>/dev/null || true; fi ;;
  -N) [ -f "$d/$2" ] && exit 1; : > "$d/$2" ;;
  -F) : > "$d/$2" ;;
  -X) rm -f "$d/$2" ;;
  -A) c="$2"; shift 2; [ -f "$d/$c" ] || exit 1; echo "-A $c $*" >> "$d/$c" ;;
  -I) c="$2"; n="$3"; shift 3; [ -f "$d/$c" ] || : > "$d/$c"; { echo "-A $c $*"; cat "$d/$c"; } > "$d/$c.tmp"; mv "$d/$c.tmp" "$d/$c" ;;
  -D) c="$2"; shift 2; grep -vxF -- "-A $c $*" "$d/$c" > "$d/$c.tmp" || true; mv "$d/$c.tmp" "$d/$c" ;;
esac
# ONEBEE_FW_KIEM_HO=1: sau MỖI lệnh, mỗi điểm lọc (INPUT tcp/udp, DOCKER-USER, mangle PREROUTING) phải còn ít nhất một bước nhảy
# tới chuỗi ONEBEE-* đã dựng xong (dòng cuối là DROP/REJECT). Không còn = khoảng hở: kết nối mới lọt qua không bị lọc.
if [ -n "${ONEBEE_FW_KIEM_HO:-}" ]; then
  g="$ONEBEE_FW/$(basename "$0")"; lenh="$(basename "$0") $*"
  kiem() {   # $1 = thư mục bảng, $2 = chuỗi gốc, $3 = mẫu lọc dòng (grep -E)
    local dong c
    while read -r dong; do
      c="${dong##* -j }"
      [ -f "$1/$c" ] && tail -n1 "$1/$c" | grep -Eq -- '-j (DROP|REJECT)' && return 0
    done < <(grep -E -- "$3" "$1/$2" 2>/dev/null | grep -E -- '-j ONEBEE-[A-Z-]+$')
    echo "HO $(basename "$1")/$2 [$3] sau: ${lenh}" >> "$ONEBEE_FW/ho.log"
  }
  kiem "$g" INPUT '-p tcp'; kiem "$g" INPUT '-p udp'; kiem "$g" DOCKER-USER '.'; kiem "$g/mangle" PREROUTING '.'
fi
'''
# Mạng hiện tại đọc từ $ONEBEE_FW/mang (mỗi dòng một đường nối thẳng) để giả lập Box đổi mạng; có $ONEBEE_FW/mat-mang = chưa có đường ra
IP_GIA = r'''#!/bin/bash
[ -f "$ONEBEE_FW/mat-mang" ] && exit 0
case "$*" in
  "-4 route show default") echo "default via 192.168.1.1 dev enp3s0 proto dhcp" ;;
  "-4 route show dev enp3s0 scope link")
    if [ -f "$ONEBEE_FW/mang" ]; then cat "$ONEBEE_FW/mang"; else echo "192.168.1.0/24 proto kernel src 192.168.1.10"; fi ;;
esac
'''


class TuongLua(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        t = self.t = self.tmp.name
        os.makedirs(f"{t}/bin")
        for ten, nd in (("iptables", IPT_GIA), ("ip6tables", IPT_GIA), ("ip", IP_GIA)):
            open(f"{t}/bin/{ten}", "w").write(nd)
            os.chmod(f"{t}/bin/{ten}", 0o755)
        self.env = dict(os.environ, PATH=f"{t}/bin:{os.environ['PATH']}", ONEBEE_FW=f"{t}/fw", ONEBEE_TUONG_LUA_CONF=f"{t}/tuong-lua.conf",
                        ONEBEE_TU_XA_CONF=f"{t}/tuong-lua-tu-xa.conf", ONEBEE_TUONG_LUA_KHOA=f"{t}/tuong-lua.lock",
                        ONEBEE_SYS_NET=f"{t}/sysnet")   # thư mục thay /sys/class/net: có tệp tailscale0 = Tailscale còn trên Box
        os.makedirs(f"{t}/fw")
        os.makedirs(f"{t}/sysnet")

    def tep_tu_xa(self, nd):
        open(f"{self.t}/tuong-lua-tu-xa.conf", "w").write(nd)

    def chay(self, lenh="bat", conf=""):
        open(f"{self.t}/tuong-lua.conf", "w").write(conf)
        r = subprocess.run([BASH, SCRIPT, lenh], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def chuoi(self, ten, ipt="iptables", bang=""):
        p = f"{self.t}/fw/{ipt}/{bang + '/' if bang else ''}{ten}"
        return open(p).read().splitlines() if os.path.exists(p) else None

    def test_loc_moi_cong_mang_tru_lo_docker_br(self):
        self.chay()
        c = self.chuoi("ONEBEE-LAN-DOCKER")
        self.assertEqual(c[:3], ["-A ONEBEE-LAN-DOCKER -i lo -j RETURN", "-A ONEBEE-LAN-DOCKER -i docker+ -j RETURN", "-A ONEBEE-LAN-DOCKER -i br-+ -j RETURN"])
        self.assertIn("-A ONEBEE-LAN-DOCKER -i enp3s0 -s 192.168.1.0/24 -j RETURN", c)      # LAN chỉ qua cổng mạng chính
        self.assertEqual(c[-1], "-A ONEBEE-LAN-DOCKER -j DROP")
        self.assertFalse([x for x in c if "wt0" in x])                               # chưa khai thì NetBird bị chặn
        # các chuỗi nhảy KHÔNG còn gắn với riêng cổng mạng chính
        for ten in ("DOCKER-USER", "INPUT"):
            for x in self.chuoi(ten):
                self.assertNotIn("-i ", x, x)
        self.assertEqual(sum("ONEBEE-LAN-BOX" in x for x in self.chuoi("INPUT")), 2)         # TCP + UDP
        self.assertEqual(sum("ONEBEE-LAN-DOCKER" in x for x in self.chuoi("DOCKER-USER")), 1)

    def test_mangle_loi_thi_van_chan_lan_khong_mo_toang(self):
        """bat gỡ hết quy tắc cũ rồi mới dựng: lỗi ở mangle trước khi chèn bước nhảy INPUT/DOCKER-USER = SSH/Samba/dịch vụ mở cho mọi mạng."""
        open(f"{self.t}/tuong-lua.conf", "w").write("")
        r = subprocess.run([BASH, SCRIPT, "bat"], capture_output=True, text=True, env=dict(self.env, ONEBEE_FW_MANGLE_LOI="1"))
        self.assertNotEqual(r.returncode, 0)                                                # báo lỗi (unit thất bại, quản trị thấy)
        self.assertEqual(sum("ONEBEE-LAN-BOX" in x for x in self.chuoi("INPUT")), 2)
        self.assertEqual(sum("ONEBEE-LAN-DOCKER" in x for x in self.chuoi("DOCKER-USER")), 1)

    def test_vpn_chi_dia_chi_khai_bao_va_tach_ho_ipv4_ipv6(self):
        self.chay(conf='VPN_CHO_PHEP="100.64.1.2,100.64.9.0/24,fd7a:115c:a1e0::1"\n')
        v4 = self.chuoi("ONEBEE-LAN-BOX")
        self.assertIn("-A ONEBEE-LAN-BOX -i wt0 -s 100.64.1.2 -j RETURN", v4)
        self.assertIn("-A ONEBEE-LAN-BOX -i wt0 -s 100.64.9.0/24 -j RETURN", v4)
        self.assertFalse([x for x in v4 if "fd7a" in x])
        v6 = self.chuoi("ONEBEE-LAN-BOX", "ip6tables")
        self.assertIn("-A ONEBEE-LAN-BOX -i wt0 -s fd7a:115c:a1e0::1 -j RETURN", v6)
        self.assertFalse([x for x in v6 if "100.64" in x])
        # địa chỉ NetBird chỉ có tác dụng qua wt0: máy ở LAN giả IP 100.64.1.2 qua cổng mạng chính không lọt
        self.assertFalse([x for x in v4 if "-i enp3s0" in x and "100.64" in x])

    def test_lan_tuy_chinh_va_chay_lai_khong_nhan_doi_quy_tac(self):
        self.chay(conf='LAN_CHO_PHEP="10.0.0.0/24,10.0.1.0/24"\n')
        truoc = {t: self.chuoi(t) for t in ("INPUT", "DOCKER-USER", "ONEBEE-LAN-BOX", "ONEBEE-LAN-DOCKER")}
        self.assertIn("-A ONEBEE-LAN-BOX -i enp3s0 -s 10.0.1.0/24 -j RETURN", truoc["ONEBEE-LAN-BOX"])
        self.assertNotIn("-A ONEBEE-LAN-BOX -i enp3s0 -s 192.168.1.0/24 -j RETURN", truoc["ONEBEE-LAN-BOX"])
        self.chay(conf='LAN_CHO_PHEP="10.0.0.0/24,10.0.1.0/24"\n')
        self.assertEqual(truoc, {t: self.chuoi(t) for t in truoc})

    def test_dung_lai_khong_co_khoang_ho(self):
        """bat dựng lại khi đang chạy (mỗi lần duyệt/thu hồi máy công tác): không lúc nào INPUT, DOCKER-USER hay mangle PREROUTING
        mất bước nhảy tới chuỗi lọc hoàn chỉnh — trước đây bat gỡ hết (tat) rồi mới dựng, kết nối mới lọt qua trong khoảng đó."""
        conf = 'VPN_CHO_PHEP="100.64.1.2,fd7a:115c:a1e0::1"\n'
        self.tep_tu_xa('TU_XA_CHO_PHEP="100.64.0.7"\n')
        self.chay(conf=conf)
        truoc = {(ipt, b, c): self.chuoi(c, ipt, b) for ipt in ("iptables", "ip6tables")
                 for b, c in (("", "INPUT"), ("", "DOCKER-USER"), ("", "ONEBEE-LAN-BOX"), ("", "ONEBEE-LAN-DOCKER"),
                              ("mangle", "PREROUTING"), ("mangle", "ONEBEE-VPN"))}
        self.env["ONEBEE_FW_KIEM_HO"] = "1"
        self.tep_tu_xa('TU_XA_CHO_PHEP=""\n')                    # thu hồi máy công tác
        self.chay(conf=conf)
        self.tep_tu_xa('TU_XA_CHO_PHEP="100.64.0.7"\n')          # duyệt lại
        self.chay(conf=conf)
        ho = f"{self.t}/fw/ho.log"
        self.assertFalse(os.path.exists(ho), open(ho).read() if os.path.exists(ho) else "")
        # kết quả cuối giống hệt lần dựng đầu, không sót chuỗi tạm
        self.assertEqual(truoc, {k: self.chuoi(k[2], k[0], k[1]) for k in truoc})
        for ipt in ("iptables", "ip6tables"):
            self.assertFalse([f for f in os.listdir(f"{self.t}/fw/{ipt}") if f.endswith("-MOI")])
            self.assertFalse([f for f in os.listdir(f"{self.t}/fw/{ipt}/mangle") if f.endswith("-MOI")])

    def dat_chuoi_tailscale_cu(self):
        """Dựng sẵn trạng thái của Box bản cũ: bước nhảy ở mangle/PREROUTING tới ONEBEE-TAILSCALE (và bản tạm -MOI), cả iptables lẫn ip6tables."""
        for ipt in ("iptables", "ip6tables"):
            m = f"{self.t}/fw/{ipt}/mangle"
            os.makedirs(m, exist_ok=True)
            for c in ("ONEBEE-TAILSCALE", "ONEBEE-TAILSCALE-MOI"):
                open(f"{m}/{c}", "w").write(f"-A {c} -s 100.64.1.2 -j RETURN\n-A {c} -j DROP\n")
            open(f"{m}/PREROUTING", "w").write(
                "-A PREROUTING -i tailscale0 -m conntrack --ctstate NEW -j ONEBEE-TAILSCALE-MOI\n"
                "-A PREROUTING -i tailscale0 -m conntrack --ctstate NEW -j ONEBEE-TAILSCALE\n")

    def con_tailscale_cu(self):
        """Còn dấu vết chuỗi Tailscale cũ ở iptables hoặc ip6tables (chuỗi hoặc bước nhảy)?"""
        for ipt in ("iptables", "ip6tables"):
            m = f"{self.t}/fw/{ipt}/mangle"
            if [f for f in os.listdir(m) if "TAILSCALE" in f]:
                return True
            if [x for x in self.chuoi("PREROUTING", ipt, "mangle") or [] if "TAILSCALE" in x]:
                return True
        return False

    def test_bat_go_chuoi_tailscale_cu_va_chi_loc_wt0(self):
        """Box nâng cấp từ bản dùng Tailscale: bat gỡ sạch ONEBEE-TAILSCALE và ONEBEE-TAILSCALE-MOI (cả hai họ địa chỉ), chỉ còn ONEBEE-VPN lọc wt0."""
        self.dat_chuoi_tailscale_cu()
        self.assertTrue(self.con_tailscale_cu())
        self.chay(conf='VPN_CHO_PHEP="100.64.1.2"\n')
        self.assertFalse(self.con_tailscale_cu())
        for ipt in ("iptables", "ip6tables"):
            self.assertEqual(self.chuoi("PREROUTING", ipt, "mangle"),
                             ["-A PREROUTING -i wt0 -m conntrack --ctstate NEW -j ONEBEE-VPN"])
        # không còn quy tắc nào nhắc tailscale0 ở bất kỳ chuỗi nào
        for ipt in ("iptables", "ip6tables"):
            for ten in ("INPUT", "DOCKER-USER", "ONEBEE-LAN-BOX", "ONEBEE-LAN-DOCKER"):
                self.assertFalse([x for x in self.chuoi(ten, ipt) if "tailscale0" in x], (ipt, ten))
        self.chay(conf='VPN_CHO_PHEP="100.64.1.2"\n')                                       # chạy lại: vẫn sạch, không nhân đôi
        self.assertFalse(self.con_tailscale_cu())
        self.assertEqual(len(self.chuoi("PREROUTING", bang="mangle")), 1)

    def test_tat_go_chuoi_tailscale_cu(self):
        self.dat_chuoi_tailscale_cu()
        self.chay("tat")
        self.assertFalse(self.con_tailscale_cu())
        for ipt in ("iptables", "ip6tables"):
            self.assertEqual(self.chuoi("PREROUTING", ipt, "mangle"), [])

    def bat_tailscale0(self, co):
        duong = f"{self.t}/sysnet/tailscale0"
        if co:
            open(duong, "w").close()
        elif os.path.exists(duong):
            os.remove(duong)

    def dong_tailscale0(self):
        """Mọi dòng quy tắc (mọi chuỗi, mọi họ địa chỉ, cả mangle) còn nhắc tailscale0."""
        kq = []
        for ipt in ("iptables", "ip6tables"):
            for bang in ("", "mangle"):
                d = f"{self.t}/fw/{ipt}/{bang}".rstrip("/")
                for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                    if os.path.isfile(f"{d}/{f}"):
                        kq += [f"{ipt}/{bang}/{f}: {x}" for x in (self.chuoi(f, ipt, bang) or []) if "tailscale0" in x]
        return kq

    def test_con_tailscale0_thi_loc_cung_chuoi_nhu_wt0(self):
        """Nâng cấp mà tailscaled còn chạy: tailscale0 được lọc bằng CÙNG danh sách (máy kỹ thuật giữ phiên SSH, máy khác bị DROP),
        ở mangle/PREROUTING lẫn chuỗi filter dự phòng; không tạo thêm chuỗi hay biến mới."""
        self.bat_tailscale0(True)
        self.tep_tu_xa('TU_XA_CHO_PHEP="100.92.1.7"\n')
        conf = 'VPN_CHO_PHEP="100.92.9.9"\n'
        self.chay(conf=conf)
        nhay = "-m conntrack --ctstate NEW -j ONEBEE-VPN"
        self.assertEqual(sorted(self.chuoi("PREROUTING", bang="mangle")),
                         sorted([f"-A PREROUTING -i wt0 {nhay}", f"-A PREROUTING -i tailscale0 {nhay}"]))
        m = self.chuoi("ONEBEE-VPN", bang="mangle")
        self.assertEqual(m, ["-A ONEBEE-VPN -s 100.92.9.9 -j RETURN",
                             "-A ONEBEE-VPN -s 100.92.1.7 -p tcp -m multiport --dports 443,445,8000 -j RETURN", "-A ONEBEE-VPN -j DROP"])
        for chuoi, cuoi in (("ONEBEE-LAN-BOX", None), ("ONEBEE-LAN-DOCKER", None)):
            c = self.chuoi(chuoi)
            for gd in ("wt0", "tailscale0"):
                self.assertIn(f"-A {chuoi} -i {gd} -s 100.92.9.9 -j RETURN", c)
                self.assertTrue([x for x in c if f"-i {gd} -s 100.92.1.7 -p tcp" in x], (chuoi, gd))
            self.assertTrue(c[-1].endswith("-j DROP"))
        # máy kỹ thuật (mọi cổng) đứng trước máy công tác (theo cổng) ở cả hai cổng mạng
        box = self.chuoi("ONEBEE-LAN-BOX")
        for gd in ("wt0", "tailscale0"):
            self.assertLess(box.index(f"-A ONEBEE-LAN-BOX -i {gd} -s 100.92.9.9 -j RETURN"),
                            box.index(f"-A ONEBEE-LAN-BOX -i {gd} -s 100.92.1.7 -p tcp -m multiport --dports 443,445,8000 -j RETURN"))
        # IPv6: cùng nguyên tắc
        self.assertEqual(len(self.chuoi("PREROUTING", "ip6tables", "mangle")), 2)

    def test_con_tailscale0_chay_lai_khong_nhan_doi_va_khong_co_khoang_ho(self):
        self.bat_tailscale0(True)
        conf = 'VPN_CHO_PHEP="100.92.9.9"\n'
        self.chay(conf=conf)
        truoc = {(ipt, b, c): self.chuoi(c, ipt, b) for ipt in ("iptables", "ip6tables")
                 for b, c in (("", "INPUT"), ("", "DOCKER-USER"), ("", "ONEBEE-LAN-BOX"), ("", "ONEBEE-LAN-DOCKER"),
                              ("mangle", "PREROUTING"), ("mangle", "ONEBEE-VPN"))}
        self.env["ONEBEE_FW_KIEM_HO"] = "1"
        self.chay(conf=conf)
        self.assertEqual(truoc, {k: self.chuoi(k[2], k[0], k[1]) for k in truoc})
        ho = f"{self.t}/fw/ho.log"
        self.assertFalse(os.path.exists(ho), open(ho).read() if os.path.exists(ho) else "")
        self.assertEqual(len(self.chuoi("PREROUTING", bang="mangle")), 2)

    def test_khong_con_tailscale0_thi_khong_co_dong_tailscale0(self):
        self.bat_tailscale0(False)
        self.tep_tu_xa('TU_XA_CHO_PHEP="100.92.1.7"\n')
        self.chay(conf='VPN_CHO_PHEP="100.92.9.9"\n')
        self.assertEqual(self.dong_tailscale0(), [])
        self.assertEqual(self.chuoi("PREROUTING", bang="mangle"), ["-A PREROUTING -i wt0 -m conntrack --ctstate NEW -j ONEBEE-VPN"])

    def test_go_tailscale_xong_thi_bat_bo_dong_tailscale0(self):
        """Sau don-tailscale (gỡ giao diện rồi dựng lại tường lửa) các dòng tailscale0 biến mất, wt0 giữ nguyên."""
        self.bat_tailscale0(True)
        conf = 'VPN_CHO_PHEP="100.92.9.9"\n'
        self.chay(conf=conf)
        self.assertTrue(self.dong_tailscale0())
        self.bat_tailscale0(False)
        self.chay(conf=conf)
        self.assertEqual(self.dong_tailscale0(), [])
        self.assertEqual(self.chuoi("PREROUTING", bang="mangle"), ["-A PREROUTING -i wt0 -m conntrack --ctstate NEW -j ONEBEE-VPN"])

    def test_tat_go_sach_ca_dong_tailscale0(self):
        self.bat_tailscale0(True)
        self.tep_tu_xa('TU_XA_CHO_PHEP="100.92.1.7"\n')
        self.chay(conf='VPN_CHO_PHEP="100.92.9.9"\n')
        self.assertTrue(self.dong_tailscale0())
        self.chay("tat")
        self.assertEqual(self.dong_tailscale0(), [])
        for ipt in ("iptables", "ip6tables"):
            self.assertEqual(self.chuoi("PREROUTING", ipt, "mangle"), [])
            self.assertIsNone(self.chuoi("ONEBEE-VPN", ipt, "mangle"))

    def test_kiem_mang_khong_dung_lai_khi_con_tailscale0(self):
        """kiem-mang bỏ qua cả dòng tailscale0 khi so mạng LAN: mạng không đổi thì không dựng lại."""
        self.bat_tailscale0(True)
        self.chay(conf='VPN_CHO_PHEP="100.92.9.9"\n')
        truoc = self.so_lenh()
        r = self.chay("kiem-mang", conf='VPN_CHO_PHEP="100.92.9.9"\n')
        lenh = open(f"{self.t}/fw/lenh.log").read().splitlines()[truoc:]
        self.assertTrue(lenh and all(" -S " in l for l in lenh), lenh)
        self.assertEqual(r.stdout, "")

    def test_tat_va_bat_khong_loi_khi_chua_tung_co_chuoi_tailscale(self):
        self.chay("tat")
        self.chay("tat")
        self.chay()
        self.assertFalse(self.con_tailscale_cu())

    def test_cong_khac_ke_ca_netbird_ssh_bi_chan_voi_may_cong_tac(self):
        """Máy công tác chỉ có 443, 445, 8000: không có quy tắc nào cho 22, 80, 3001, 22022; mọi thứ còn lại rơi vào DROP cuối chuỗi wt0."""
        self.tep_tu_xa('TU_XA_CHO_PHEP="100.64.0.7"\n')
        self.chay()
        m = self.chuoi("ONEBEE-VPN", bang="mangle")
        self.assertEqual(m[-1], "-A ONEBEE-VPN -j DROP")
        for cong in ("22", "80", "3001", "22022", "139"):
            self.assertFalse([x for x in m if re.search(rf"[ ,]{cong}[ ,]|[ ,]{cong}$", x)], cong)
        self.assertEqual(self.chuoi("PREROUTING", bang="mangle"), ["-A PREROUTING -i wt0 -m conntrack --ctstate NEW -j ONEBEE-VPN"])

    def test_tat_go_sach(self):
        self.chay(conf='VPN_CHO_PHEP="100.64.1.2"\n')
        self.chay("tat")
        self.assertEqual(self.chuoi("INPUT"), [])
        self.assertEqual(self.chuoi("DOCKER-USER"), [])
        self.assertIsNone(self.chuoi("ONEBEE-LAN-BOX"))
        for ipt in ("iptables", "ip6tables"):
            self.assertEqual(self.chuoi("PREROUTING", ipt, "mangle"), [])
            self.assertIsNone(self.chuoi("ONEBEE-VPN", ipt, "mangle"))

    def test_wt0_loc_o_mangle_khong_phu_thuoc_thu_tu_voi_netbird(self):
        """NetBird tự quản lý bộ lọc của nó và có thể chèn quy tắc nhận gói từ wt0 vào đầu chuỗi filter → nếu chỉ lọc ở filter thì thứ tự khởi động
        quyết định. Lọc kết nối MỚI từ wt0 ở mangle/PREROUTING (chạy trước mọi chuỗi filter)."""
        self.chay(conf='VPN_CHO_PHEP="100.64.1.2,fd7a:115c:a1e0::1"\n')
        self.assertEqual(self.chuoi("PREROUTING", bang="mangle"),
                         ["-A PREROUTING -i wt0 -m conntrack --ctstate NEW -j ONEBEE-VPN"])
        self.assertEqual(self.chuoi("ONEBEE-VPN", bang="mangle"),
                         ["-A ONEBEE-VPN -s 100.64.1.2 -j RETURN", "-A ONEBEE-VPN -j DROP"])
        self.assertEqual(self.chuoi("ONEBEE-VPN", "ip6tables", "mangle"),
                         ["-A ONEBEE-VPN -s fd7a:115c:a1e0::1 -j RETURN", "-A ONEBEE-VPN -j DROP"])
        self.chay(conf='VPN_CHO_PHEP="100.64.1.2,fd7a:115c:a1e0::1"\n')                # chạy lại không nhân đôi
        self.assertEqual(len(self.chuoi("PREROUTING", bang="mangle")), 1)
        self.chay()                                                                            # chưa khai: chặn hết kết nối mới qua NetBird
        self.assertEqual(self.chuoi("ONEBEE-VPN", bang="mangle"), ["-A ONEBEE-VPN -j DROP"])

    def test_dich_vu_chay_sau_netbird(self):
        unit = open(os.path.join(os.path.dirname(SCRIPT), "onebee-tuong-lua.service"), encoding="utf-8").read()
        after = [l for l in unit.splitlines() if l.startswith("After=")]
        self.assertTrue(after and "netbird.service" in after[0] and "tailscaled" not in after[0], after)

    def test_dung_hoac_nang_cap_docker_khong_go_tuong_lua(self):
        """PartOf=docker.service + ExecStop=tat: dừng/nâng cấp Docker gỡ cả quy tắc SSH/Samba/VPN tới khi Docker lên lại.
        Docker dùng lại chuỗi DOCKER-USER có sẵn và giữ quy tắc trong đó qua mỗi lần khởi động → dựng TRƯỚC Docker, không gắn vòng đời."""
        unit = open(os.path.join(os.path.dirname(SCRIPT), "onebee-tuong-lua.service"), encoding="utf-8").read()
        dong = [l.strip() for l in unit.splitlines()]
        self.assertFalse([l for l in dong if l.startswith(("PartOf=", "BindsTo=", "Requisite="))], dong)
        self.assertIn("Before=docker.service", dong)
        self.assertNotIn("docker.service", [l for l in dong if l.startswith("After=")][0])
        self.assertEqual([l for l in dong if l.startswith("WantedBy=")], ["WantedBy=multi-user.target"])
        role = open(os.path.join(os.path.dirname(SCRIPT), "../tasks/main.yml"), encoding="utf-8").read()
        self.assertIn("/etc/systemd/system/docker.service.wants/onebee-tuong-lua.service", role)  # gỡ liên kết của bản cũ

    def test_may_cong_tac_chi_duoc_ba_cong_o_mangle(self):
        """Máy công tác đã duyệt chỉ qua được cổng khai báo (443, 445, 8000), không mở mọi cổng như máy kỹ thuật."""
        self.tep_tu_xa('TU_XA_CHO_PHEP="100.64.0.7"\n')
        self.chay()
        m = self.chuoi("ONEBEE-VPN", bang="mangle")
        self.assertEqual([x for x in m if "100.64.0.7" in x],
                         ["-A ONEBEE-VPN -s 100.64.0.7 -p tcp -m multiport --dports 443,445,8000 -j RETURN"])
        self.assertNotIn("-A ONEBEE-VPN -s 100.64.0.7 -j RETURN", m)

    def test_may_cong_tac_dung_sau_may_ky_thuat_va_truoc_drop(self):
        """IP nằm trong cả hai danh sách thì quyền máy kỹ thuật thắng: quy tắc mọi cổng đứng trước quy tắc theo cổng, DROP cuối cùng."""
        self.tep_tu_xa('TU_XA_CHO_PHEP="100.64.0.7"\n')
        self.chay(conf='VPN_CHO_PHEP="100.64.1.2"\n')
        self.assertEqual(self.chuoi("ONEBEE-VPN", bang="mangle"),
                         ["-A ONEBEE-VPN -s 100.64.1.2 -j RETURN",
                          "-A ONEBEE-VPN -s 100.64.0.7 -p tcp -m multiport --dports 443,445,8000 -j RETURN",
                          "-A ONEBEE-VPN -j DROP"])
        # cùng nguyên tắc ở chuỗi filter: máy kỹ thuật (mọi cổng) đứng trước máy công tác (theo cổng)
        box = self.chuoi("ONEBEE-LAN-BOX")
        self.assertLess(box.index("-A ONEBEE-LAN-BOX -i wt0 -s 100.64.1.2 -j RETURN"),
                        box.index("-A ONEBEE-LAN-BOX -i wt0 -s 100.64.0.7 -p tcp -m multiport --dports 443,445,8000 -j RETURN"))

    def test_may_cong_tac_khong_co_trong_ip6tables(self):
        """Máy công tác chỉ khai IPv4: ip6tables không nhận quy tắc nào cho IP đó."""
        self.tep_tu_xa('TU_XA_CHO_PHEP="100.64.0.7"\n')
        self.chay(conf='VPN_CHO_PHEP="fd7a:115c:a1e0::1"\n')
        self.assertFalse([x for x in self.chuoi("ONEBEE-VPN", "ip6tables", "mangle") if "100.64" in x])
        self.assertFalse([x for x in self.chuoi("ONEBEE-LAN-BOX", "ip6tables") if "100.64" in x])

    def test_filter_box_va_docker_co_quy_tac_theo_cong(self):
        """filter/ONEBEE-LAN-BOX (INPUT, cổng chưa DNAT với SSH/Samba) lọc theo multiport; ONEBEE-LAN-DOCKER (DOCKER-USER, sau DNAT) khớp theo cổng gốc."""
        self.tep_tu_xa('TU_XA_CHO_PHEP="100.64.0.7"\n')
        self.chay()
        self.assertIn("-A ONEBEE-LAN-BOX -i wt0 -s 100.64.0.7 -p tcp -m multiport --dports 443,445,8000 -j RETURN",
                      self.chuoi("ONEBEE-LAN-BOX"))
        d = self.chuoi("ONEBEE-LAN-DOCKER")
        for cong in ("443", "445", "8000"):
            self.assertIn(f"-A ONEBEE-LAN-DOCKER -i wt0 -s 100.64.0.7 -p tcp -m conntrack --ctorigdstport {cong} -j RETURN", d)

    def test_khong_co_tep_tu_xa_thi_giong_ban_cu(self):
        """Không có (hoặc tệp trống) tuong-lua-tu-xa.conf: toàn bộ quy tắc giống hệt lúc chưa có tính năng."""
        quy_tac = lambda: {ipt + bang: {ten: self.chuoi(ten, ipt, bang)
                                        for ten in ("INPUT", "DOCKER-USER", "ONEBEE-LAN-BOX", "ONEBEE-LAN-DOCKER", "PREROUTING", "ONEBEE-VPN")}
                           for ipt, bang in (("iptables", ""), ("ip6tables", ""), ("iptables", "mangle"), ("ip6tables", "mangle"))}
        self.chay()
        truoc = quy_tac()
        self.tep_tu_xa("")
        self.chay()
        self.assertEqual(truoc, quy_tac())

    def test_muc_sai_dang_bi_bo_khong_dung_tuong_lua(self):
        """Mục sai dạng trong TU_XA_CHO_PHEP bị bỏ kèm cảnh báo stderr; dựng tường lửa vẫn thành công (không thực thi nội dung lạ)."""
        self.tep_tu_xa('TU_XA_CHO_PHEP="100.64.0.7,; rm -rf /,10.0.0.0/8"\n')
        r = self.chay()
        m = self.chuoi("ONEBEE-VPN", bang="mangle")
        self.assertIn("-A ONEBEE-VPN -s 100.64.0.7 -p tcp -m multiport --dports 443,445,8000 -j RETURN", m)
        self.assertFalse([x for x in m if "10.0.0.0" in x or "rm" in x])
        self.assertIn("sai dạng", r.stderr)

    def test_chay_lai_khong_nhan_doi_quy_tac_tu_xa(self):
        self.tep_tu_xa('TU_XA_CHO_PHEP="100.64.0.7"\n')
        self.chay()
        truoc = self.chuoi("ONEBEE-VPN", bang="mangle")
        self.chay()
        self.assertEqual(truoc, self.chuoi("ONEBEE-VPN", bang="mangle"))
        self.assertEqual(sum("100.64.0.7" in x for x in truoc), 1)

    def test_ipv6_ssh_samba_ngoai_mang_noi_bo_bi_reject_ngay_khong_drop(self):
        """Mạng có IPv6 toàn cầu: Windows mở \\onebee-box bằng IPv6 trước; DROP thì treo tới khi hết thời gian chờ rồi mới lùi IPv4 → REJECT ngay."""
        self.chay()
        v6 = self.chuoi("ONEBEE-LAN-BOX", "ip6tables")
        self.assertEqual(v6[-2:], ["-A ONEBEE-LAN-BOX -p tcp -j REJECT --reject-with tcp-reset",
                                   "-A ONEBEE-LAN-BOX -j REJECT --reject-with icmp6-port-unreachable"])
        self.assertIn("-A ONEBEE-LAN-BOX -i enp3s0 -s fe80::/10 -j RETURN", v6)                # mạng nội bộ IPv6 vẫn vào được
        self.assertEqual(self.chuoi("ONEBEE-LAN-BOX")[-1], "-A ONEBEE-LAN-BOX -j DROP")          # IPv4 giữ DROP
        self.assertEqual(self.chuoi("ONEBEE-LAN-DOCKER", "ip6tables")[-1], "-A ONEBEE-LAN-DOCKER -j DROP")



    def lan(self):
        return [x for x in self.chuoi("ONEBEE-LAN-BOX") if " -i enp3s0 -s " in x]

    def so_lenh(self):
        p = f"{self.t}/fw/lenh.log"
        return len(open(p).read().splitlines()) if os.path.exists(p) else 0

    def test_kiem_mang_khi_tuong_lua_tat_khong_bat_len(self):
        """Tường lửa đang tắt (quản trị tắt để dò lỗi, hoặc onebee_box_tuong_lua_bat: false): kiem-mang không tự dựng lại."""
        self.chay("kiem-mang")
        self.assertIsNone(self.chuoi("ONEBEE-LAN-BOX"))
        self.assertFalse([l for l in open(f"{self.t}/fw/lenh.log").read().splitlines() if " -N " in l])

    def test_kiem_mang_khong_doi_thi_khong_dung_lai(self):
        """Gọi mỗi phút: mạng không đổi thì chỉ đọc (-S), không thêm/gỡ quy tắc nào. iptables thật in lại quy tắc khác lúc thêm:
        "-s <mạng> -i <cổng>" (ngược thứ tự) và IP đơn kèm "/32" (đường tới gateway DHCP) — trên Box thật, bản đầu so theo vị trí
        nên đọc ra rỗng và dựng lại mỗi phút."""
        open(f"{self.t}/fw/mang", "w").write("192.168.1.0/24 proto kernel src 192.168.1.10\n192.168.1.1 proto dhcp src 192.168.1.10\n")
        self.chay()
        # in lại chuỗi đúng như iptables thật: -s trước -i, IP đơn kèm /32
        p = f"{self.t}/fw/iptables/ONEBEE-LAN-BOX"
        nd = open(p).read()
        self.assertIn("-i enp3s0 -s 192.168.1.1 ", nd)
        nd = re.sub(r"-i (\S+) -s (\S+) ", lambda m: f"-s {m[2] if '/' in m[2] else m[2] + '/32'} -i {m[1]} ", nd)
        self.assertIn("-A ONEBEE-LAN-BOX -s 192.168.1.1/32 -i enp3s0 -j RETURN", nd)
        open(p, "w").write(nd)
        truoc = self.so_lenh()
        r = self.chay("kiem-mang")
        lenh = open(f"{self.t}/fw/lenh.log").read().splitlines()[truoc:]
        self.assertTrue(lenh and all(" -S " in l for l in lenh), lenh)
        self.assertEqual(r.stdout, "")

    def test_kiem_mang_doi_mang_thi_dung_lai_khong_co_khoang_ho(self):
        """Box chuyển từ 192.168.1.0/24 sang 192.168.100.0/24 khi đang chạy: trước đây quy tắc giữ mạng cũ, máy trong mạng mới
        bị chặn cả SSH tới khi khởi động lại. kiem-mang dựng lại theo mạng mới, không lúc nào hở."""
        self.chay()
        self.assertEqual(self.lan(), ["-A ONEBEE-LAN-BOX -i enp3s0 -s 192.168.1.0/24 -j RETURN"])
        open(f"{self.t}/fw/mang", "w").write("192.168.100.0/24 proto kernel src 192.168.100.26\n")
        self.env["ONEBEE_FW_KIEM_HO"] = "1"
        r = self.chay("kiem-mang")
        self.assertIn("192.168.1.0/24 → enp3s0 192.168.100.0/24", r.stdout)
        self.assertEqual(self.lan(), ["-A ONEBEE-LAN-BOX -i enp3s0 -s 192.168.100.0/24 -j RETURN"])
        self.assertIn("-A ONEBEE-LAN-DOCKER -i enp3s0 -s 192.168.100.0/24 -j RETURN", self.chuoi("ONEBEE-LAN-DOCKER"))
        ho = f"{self.t}/fw/ho.log"
        self.assertFalse(os.path.exists(ho), open(ho).read() if os.path.exists(ho) else "")
        self.assertEqual(len([x for x in self.chuoi("INPUT") if "ONEBEE-LAN-BOX" in x]), 2)     # không nhân đôi bước nhảy

    def test_kiem_mang_mat_mang_giu_quy_tac_cu(self):
        """Đang đổi mạng (chưa có đường ra mặc định): giữ nguyên quy tắc cũ, thoát 0 — chặt hơn chứ không mở."""
        self.chay()
        truoc = self.chuoi("ONEBEE-LAN-BOX")
        open(f"{self.t}/fw/mat-mang", "w").close()
        self.chay("kiem-mang")
        self.assertEqual(self.chuoi("ONEBEE-LAN-BOX"), truoc)

    def test_kiem_mang_bo_qua_khi_khai_lan_cho_phep(self):
        """Đã khai LAN_CHO_PHEP: danh sách cố định (bộ cài áp khi đổi), đổi mạng không tự thay."""
        conf = 'LAN_CHO_PHEP="10.0.0.0/24"\n'
        self.chay(conf=conf)
        open(f"{self.t}/fw/mang", "w").write("192.168.100.0/24 proto kernel src 192.168.100.26\n")
        truoc = self.so_lenh()
        self.chay("kiem-mang", conf=conf)
        self.assertEqual(self.so_lenh(), truoc)

    def test_bien_cau_hinh_vpn_va_tuong_thich_ten_cu(self):
        """group_vars khai biến mới (kèm onebee_box_netbird_url trống = NetBird Cloud); mẫu conf đọc biến mới; role gán biến cũ sang biến mới khi
        biến mới trống và nhắc đổi tên — để mọi role sau (samba, box-stack) chỉ cần đọc MỘT biến."""
        goc = os.path.join(os.path.dirname(SCRIPT), "..")
        gv = yaml.safe_load(open(os.path.join(goc, "../../group_vars/all.yml"), encoding="utf-8"))
        self.assertEqual(gv["onebee_box_vpn_ky_thuat"], [])
        self.assertEqual(gv["onebee_box_netbird_url"], "")
        self.assertEqual(gv["onebee_box_tailscale_cho_phep"], [])
        mau = jinja2.Template(open(os.path.join(goc, "templates/tuong-lua.conf.j2"), encoding="utf-8").read())
        nd = mau.render(onebee_box_lan_cho_phep=[], onebee_box_vpn_ky_thuat=["100.92.1.2", "100.92.1.3"], onebee_box_ports={"rest_server": 8000})
        self.assertIn('VPN_CHO_PHEP="100.92.1.2,100.92.1.3"', nd)
        self.assertNotIn("TAILSCALE", nd)
        tasks = yaml.safe_load(open(os.path.join(goc, "tasks/main.yml"), encoding="utf-8"))
        gan = [t for t in tasks if "ansible.builtin.set_fact" in t]
        self.assertEqual(len(gan), 1)
        self.assertEqual(gan[0]["ansible.builtin.set_fact"], {"onebee_box_vpn_ky_thuat": "{{ onebee_box_tailscale_cho_phep }}"})
        self.assertIn("onebee_box_vpn_ky_thuat | length == 0", gan[0]["when"])
        nhac = [t for t in tasks if "ansible.builtin.debug" in t and "onebee_box_tailscale_cho_phep" in t["ansible.builtin.debug"]["msg"]]
        self.assertTrue(nhac and "onebee_box_vpn_ky_thuat" in nhac[0]["ansible.builtin.debug"]["msg"])
        # Samba đọc biến mới (không còn đọc tên cũ)
        samba = open(os.path.join(goc, "../samba/tasks/main.yml"), encoding="utf-8").read()
        self.assertIn("onebee_box_vpn_ky_thuat", samba)
        self.assertNotIn("for ip in onebee_box_tailscale_cho_phep", samba)

    def test_bo_hen_gio_kiem_mang_moi_phut_theo_cong_tac_tuong_lua(self):
        d = os.path.dirname(SCRIPT)
        timer = open(os.path.join(d, "onebee-tuong-lua-kiem-mang.timer"), encoding="utf-8").read()
        self.assertIn("OnCalendar=minutely", timer)
        unit = open(os.path.join(d, "onebee-tuong-lua-kiem-mang.service"), encoding="utf-8").read()
        self.assertIn("ExecStart=/usr/local/sbin/onebee-tuong-lua kiem-mang", unit)
        role = open(os.path.join(d, "../tasks/main.yml"), encoding="utf-8").read()
        self.assertIn("name: onebee-tuong-lua-kiem-mang.timer", role)
        self.assertIn("dest: /etc/systemd/system/onebee-tuong-lua-kiem-mang.timer", role)

if __name__ == "__main__":
    unittest.main()
