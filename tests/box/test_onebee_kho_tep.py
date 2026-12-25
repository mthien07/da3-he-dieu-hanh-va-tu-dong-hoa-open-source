# SPDX-License-Identifier: MIT
"""Kiểm thử kho tệp của OneBee Box (không cần Docker): dịch vụ SeaweedFS + cổng /files/ (chỉ HTTPS, sau forward_auth,
không công bố cổng), image ClamAV dựng cục bộ đã bỏ libclamunrar, kiểm dịch từng lượt (sạch mới vào kho, nhiễm bị chặn),
metadata ghi/đọc qua cầu nối danh tính bằng JWT của người dùng (RLS), giới hạn 10 MB và danh mục đuôi cho phép.
Chạy: python3 -m unittest"""
import hashlib
import fcntl
import importlib.util
import io
import json
import os
import re
import resource
import shutil
import socket
import tempfile
import threading
import time
import unittest
import urllib.parse
import zipfile
from unittest import mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import jinja2
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../.."))
ROLE = os.path.join(ROOT, "box/ansible/roles/box-kho-tep")
KHO_TEP_PY = os.path.join(ROLE, "files/onebee-kho-tep.py")
DOCKERFILE = os.path.join(ROLE, "files/clamav-khong-unrar.Dockerfile")
TASKS = os.path.join(ROLE, "tasks/main.yml")
TEMPLATES = os.path.join(ROOT, "box/ansible/roles/box-stack/templates")
GROUP_VARS = os.path.join(ROOT, "box/ansible/group_vars/all.yml")
SITE = os.path.join(ROOT, "box/ansible/site.yml")
LUOC_DO = os.path.join(ROOT, "box/ansible/roles/box-du-lieu/files/luoc-do")
GIA_TRI = yaml.safe_load(open(GROUP_VARS, encoding="utf-8"))
EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


def nap_module():
    spec = importlib.util.spec_from_file_location("onebee_kho_tep", KHO_TEP_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def than(noi_dung: bytes):
    """Thân yêu cầu giả cho luu_va_quet: ghi vào f như KhoTepHandler._doc_than."""
    def doc(f):
        if len(noi_dung) > 10 * 1024 * 1024:
            return None
        if f:
            f.write(noi_dung)
        return len(noi_dung), hashlib.sha256(noi_dung).hexdigest()
    return doc


# clamscan giả: quét MỌI tệp trên dòng lệnh, in như clamscan thật. Nội dung tệp chọn cách phản ứng.
CLAMSCAN_GIA = r"""#!/bin/bash
echo "bat-dau $*" >>"$0.nhat-ky"
ma=0
for a in "$@"; do case "$a" in --tempdir=*) touch "${a#*=}/dang-giai-nen" ;; esac; done
sleep "$(cat "$0.cham" 2>/dev/null || echo 0)"
for a in "$@"; do
  case "$a" in -*) continue ;; esac
  n="$(cat "$a")"
  case "$n" in
    *EICAR-STANDARD-ANTIVIRUS-TEST-FILE*) echo "$a: Eicar-Test-Signature FOUND"; ma=1 ;;
    CHAM*) echo "$a: Heuristics.Limits.Exceeded.MaxScanTime FOUND"; ma=1 ;;
    MAT-KHAU*) echo "$a: Heuristics.Encrypted.PDF FOUND"; ma=1 ;;
    VUOT*) echo "$a: Heuristics.Limits.Exceeded.MaxFiles FOUND"; ma=1 ;;
    TREO*) exec sleep 60 ;;
    MAT-DONG*) echo "WARNING: $a: Can't access file" >&2 ;;
    HONG-LUOT*) echo "$a: OK"; echo "LibClamAV Error: $a" >&2; exit 2 ;;
    *) echo "$a: OK" ;;
  esac
done
echo xong >>"$0.nhat-ky"
exit $ma
"""


def ve(ten_mau: str, **bien) -> str:
    v = dict(GIA_TRI, onebee_box_ip="192.168.1.50", onebee_box_ma_don_vi="anphu",
             onebee_https_hieu_luc=True, onebee_sso_hieu_luc=True, onebee_kuma_dia_chi="0.0.0.0")
    v.update(bien)
    env = jinja2.Environment(keep_trailing_newline=True, trim_blocks=True)   # như Ansible
    env.filters["bool"] = bool
    with open(os.path.join(TEMPLATES, ten_mau), encoding="utf-8") as f:
        return env.from_string(f.read()).render(**v)


class CauHinhKhoTep(unittest.TestCase):
    def test_compose_hai_dich_vu_khong_cong_bo_cong_va_o_dung_mang(self):
        for https in (False, True):
            c = yaml.safe_load(ve("docker-compose.yml.j2", onebee_https_hieu_luc=https))
            s = c["services"]
            for ten in ("seaweedfs", "kho-tep"):
                self.assertNotIn("ports", s[ten], (ten, https))
                self.assertIn("no-new-privileges:true", s[ten]["security_opt"], (ten, https))
                self.assertEqual(s[ten]["logging"], c["x-logging"], (ten, https))
        self.assertEqual(s["seaweedfs"]["image"], GIA_TRI["onebee_box_images"]["seaweedfs"])
        # Bỏ hết capability thì entrypoint của image (chown + su-exec) không chạy được → chạy thẳng weed bằng uid 1000
        self.assertEqual(s["seaweedfs"]["user"], "1000:1000")
        self.assertEqual(s["seaweedfs"]["entrypoint"], ["/usr/bin/weed"])
        self.assertEqual(s["kho-tep"]["image"], "onebee/clamav-khong-unrar:1.5.4")
        self.assertEqual(s["seaweedfs"]["networks"], ["kho_tep"])
        self.assertEqual(set(s["kho-tep"]["networks"]), {"sso", "kho_tep"})
        self.assertEqual(s["kho-tep"]["command"], ["serve"])          # thay CMD /init của image ClamAV (không clamd)
        self.assertIn("healthcheck", s["kho-tep"])                     # kiểm cổng tệp, không phải clamd của image
        self.assertTrue(c["networks"]["kho_tep"]["internal"])
        self.assertTrue(any(v.endswith(":/var/lib/clamav:ro") for v in s["kho-tep"]["volumes"]))
        self.assertTrue(any(v.endswith(":/data/kho-tep") for v in s["kho-tep"]["volumes"]))
        self.assertIn("CAU_NOI_URL", s["kho-tep"]["environment"])       # metadata qua cầu nối, không nối thẳng PostgREST
        self.assertNotIn("PGRST_DB_URI", s["kho-tep"]["environment"])

    def test_dockerfile_dung_cach_2_bo_libclamunrar_va_ghim_digest(self):
        noi_dung = open(DOCKERFILE, encoding="utf-8").read()
        self.assertIn(GIA_TRI["onebee_box_images"]["clamav"], noi_dung)
        self.assertIn("rm -f /usr/lib/libclamunrar.so* /usr/lib/libclamunrar_iface.so*", noi_dung)
        self.assertRegex(noi_dung, r"(?m)^FROM scratch$")
        self.assertIn("COPY --from=goc / /", noi_dung)
        for ten in ("seaweedfs", "clamav"):
            self.assertRegex(GIA_TRI["onebee_box_images"][ten], r":4\.53@sha256:[0-9a-f]{64}$" if ten == "seaweedfs"
                             else r":1\.5\.4-debian13-slim@sha256:[0-9a-f]{64}$")

    def test_role_dung_image_chi_khi_dockerfile_doi_va_chay_2_dich_vu(self):
        ds = yaml.safe_load(open(TASKS, encoding="utf-8"))
        dung = next(t for t in ds if "Dựng image" in t.get("name", ""))
        self.assertIn("onebee_clamav_dockerfile is changed",
                      dung["when"] if isinstance(dung["when"], str) else " ".join(dung["when"]))
        self.assertIn("docker image inspect", yaml.safe_dump(next(t for t in ds if "Kiểm image" in t.get("name", ""))))
        # Không tạo lại thư mục do role khác sở hữu (chủ/mode khác) — tránh mỗi lần cài lại đổi qua đổi lại
        tao_thu_muc = next(t for t in ds if "Tạo thư mục dữ liệu" in t.get("name", ""))
        duong = " ".join(str(x) for x in tao_thu_muc["loop"])
        self.assertNotIn("seaweedfs", duong)
        self.assertNotIn("/usr/local/lib/onebee-box", duong)
        chep = next(t for t in ds if "Chép bộ chữ ký" in t.get("name", ""))
        self.assertIn("chmod 755 /seed", chep["ansible.builtin.command"])
        lenh = [str(t.get("ansible.builtin.command", "")) for t in ds]
        self.assertTrue(any("up -d --no-deps seaweedfs" in x for x in lenh))
        self.assertTrue(any("up -d --no-deps" in x and "kho-tep" in x for x in lenh))
        self.assertFalse(any("--no-deps ollama" in x and "kho-tep" in x for x in lenh))   # không chờ ở box-stack

    def test_caddy_files_chi_o_https_sau_forward_auth(self):
        https = ve("Caddyfile.j2")
        dau = https.index("handle /files/*")
        khoi = https[dau:https.index("\n\t}", dau)]
        self.assertLess(khoi.index("import onebee_sso"), khoi.index("reverse_proxy kho-tep:8080"))
        self.assertIn("uri strip_prefix /files", khoi)
        self.assertIn("max_size 11MB", khoi)
        http = ve("Caddyfile.j2", onebee_https_hieu_luc=False, onebee_sso_hieu_luc=False)
        self.assertNotIn("kho-tep", http)                                  # HTTP: tuyến không tồn tại
        tat_sso = ve("Caddyfile.j2", onebee_sso_hieu_luc=False)
        self.assertNotIn("reverse_proxy kho-tep", tat_sso)                 # SSO tạm tắt: đóng, không mở toang
        self.assertIn('respond "Đăng nhập một lần đang tạm tắt', tat_sso)

    def test_luoc_do_004_cap_quyen_metadata_theo_nguoi_tao(self):
        sql = open(os.path.join(LUOC_DO, "004-kho-tep.sql"), encoding="utf-8").read()
        for cot in ("khoa_luu_tru", "trang_thai_quet", "ket_qua_quet"):
            self.assertIn(cot, sql)
        self.assertIn("CREATE POLICY nhan_vien_them ON onebee.tep_dinh_kem FOR INSERT TO nhan_vien", sql)
        self.assertIn("nguoi_tao = onebee_noi_bo.nguoi_dung()", sql)
        self.assertIn("GRANT INSERT (ten_tep, kich_thuoc, sha256, khoa_luu_tru, trang_thai_quet, ket_qua_quet)", sql)
        self.assertIn("CREATE POLICY nhan_vien_doc ON onebee.tep_dinh_kem FOR SELECT TO nhan_vien", sql)
        self.assertIn("GRANT SELECT ON onebee.tep_dinh_kem TO ky_thuat, quan_ly", sql)
        self.assertNotRegex(sql, r"GRANT [^;]*\b(?:UPDATE|DELETE)\b")
        self.assertIn("FORCE ROW LEVEL SECURITY", open(os.path.join(LUOC_DO, "001-khoi-tao.sql"), encoding="utf-8").read())

    def test_site_sao_luu_va_chan_doan_co_kho_tep(self):
        roles = [r if isinstance(r, str) else r["role"]
                 for r in yaml.safe_load(open(SITE, encoding="utf-8"))[0]["roles"]]
        self.assertEqual(roles[roles.index("box-du-lieu") + 1], "box-kho-tep")
        sao = open(os.path.join(TEMPLATES, "onebee-box-sao-luu.sh.j2"), encoding="utf-8").read()
        self.assertIn("seaweedfs kho-tep", sao)                 # tạm dừng khi chụp để volume nhất quán
        self.assertIn('"${DATA}/seaweedfs"', sao)               # dữ liệu kho tệp nằm trong bản sao lưu
        self.assertIn('rm -rf "${DATA}/ai-rag"', sao)
        self.assertIn('"${DATA}/seaweedfs" "${KET_XUAT_DIR}"', sao)   # xóa trước khi khôi phục
        chan = open(os.path.join(TEMPLATES, "onebee-box-chan-doan.sh.j2"), encoding="utf-8").read()
        self.assertIn("kiem_kho_tep", chan)
        self.assertIn("chu_ky_clamav", chan)
        self.assertIn("onebee-seaweedfs", chan)
        self.assertIn("onebee-kho-tep", chan)


class FilerGia:
    """SeaweedFS filer giả: nhận multipart POST (đường dẫn là khóa đối tượng), trả lại qua GET."""

    def __init__(self):
        self.tep = {}
        self.yeu_cau = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _xong(self, ma):
                self.send_response(ma)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_POST(self):  # noqa: N802
                than = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                outer.yeu_cau.append({"method": "POST", "path": self.path})
                outer.tep[self.path] = bo_multipart(than, self.headers.get("Content-Type") or "")
                self._xong(201)

            def do_GET(self):  # noqa: N802
                if self.path not in outer.tep:
                    return self._xong(404)
                du_lieu = outer.tep[self.path]
                self.send_response(200)
                self.send_header("Content-Length", str(len(du_lieu)))
                self.end_headers()
                self.wfile.write(du_lieu)

            def do_DELETE(self):  # noqa: N802
                outer.tep.pop(self.path, None)
                self._xong(204)

        self.sv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.sv.daemon_threads = True
        threading.Thread(target=self.sv.serve_forever, daemon=True).start()


def bo_multipart(than: bytes, loai: str) -> bytes:
    rong = loai.split("boundary=")[1].encode()
    for phan in than.split(b"--" + rong):
        if b"Content-Disposition" in phan:
            return phan.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n", 1)[0]
    raise AssertionError("không thấy phần tệp trong multipart")


class CauNoiGia:
    """Cầu nối danh tính + PostgREST giả: ký danh tính từ Remote-User (như thật) và áp RLS đơn giản cho tep_dinh_kem."""

    def __init__(self):
        self.dong = []
        self.yeu_cau = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _nguoi(self):
                nguoi = self.headers.get("Remote-User") or ""
                nhom = [x for x in (self.headers.get("Remote-Groups") or "").split(",") if x]
                return nguoi, nhom

            def _tra(self, ma, du_lieu):
                raw = json.dumps(du_lieu, ensure_ascii=False).encode()
                self.send_response(ma)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):  # noqa: N802
                nguoi, nhom = self._nguoi()
                than = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                ban_ghi = json.loads(than)
                outer.yeu_cau.append({"method": "POST", "path": self.path, "nguoi": nguoi, "nhom": nhom,
                                      "prefer": self.headers.get("Prefer"), "than": ban_ghi})
                if not nguoi:
                    return self._tra(401, {"loi": "Chưa đăng nhập"})
                dong = dict(ban_ghi, nguoi_tao=nguoi, id=len(outer.dong) + 1)   # như DEFAULT nguoi_tao từ JWT
                outer.dong.append(dong)
                self._tra(201, [dong])

            def do_GET(self):  # noqa: N802
                nguoi, nhom = self._nguoi()
                url = urllib.parse.urlsplit(self.path)
                outer.yeu_cau.append({"method": "GET", "path": url.path, "query": url.query, "nguoi": nguoi, "nhom": nhom})
                if not nguoi:
                    return self._tra(401, {"loi": "Chưa đăng nhập"})
                ds = [d for d in outer.dong
                      if d["nguoi_tao"] == nguoi or any(n in ("quan_ly", "ky_thuat") for n in nhom)]
                tham_so = urllib.parse.parse_qs(url.query)
                if "id" in tham_so and tham_so["id"][0].startswith("eq."):
                    ma = int(tham_so["id"][0][3:])
                    ds = [d for d in ds if d["id"] == ma]
                self._tra(200, ds)

        self.sv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.sv.daemon_threads = True
        threading.Thread(target=self.sv.serve_forever, daemon=True).start()


def so_tra_loi(cong, *yeu_cau):
    """Gửi liền các yêu cầu trên MỘT kết nối, trả danh sách mã nhận được tới khi máy chủ đóng hoặc im 1 giây."""
    with socket.create_connection(("127.0.0.1", cong), 5) as s:
        s.sendall(b"".join(yeu_cau))
        s.settimeout(1)
        nhan = b""
        try:
            while manh := s.recv(65536):
                nhan += manh
        except (TimeoutError, ConnectionResetError):
            pass
    return [int(x) for x in re.findall(rb"HTTP/1\.1 (\d{3})", nhan)]


def yeu_cau_tho(dong_dau, nguoi, than=b"", tieu_de=""):
    dau = f"{dong_dau} HTTP/1.1\r\nHost: x\r\nRemote-User: {nguoi}\r\nRemote-Groups: nhan_vien\r\n{tieu_de}"
    return (dau + ("" if "Transfer-Encoding" in tieu_de else f"Content-Length: {len(than)}\r\n") + "\r\n").encode() + than


class KhoTepStoreTest(unittest.TestCase):
    def setUp(self):
        self.mod = nap_module()
        self.tmp = tempfile.TemporaryDirectory()
        self.filer = FilerGia()
        self.cau_noi = CauNoiGia()
        self.clamscan = os.path.join(self.tmp.name, "clamscan-gia")
        with open(self.clamscan, "w", encoding="utf-8") as f:
            f.write(CLAMSCAN_GIA)
        os.chmod(self.clamscan, 0o755)
        self.store = self.mod.KhoTepStore(
            goc_dir=os.path.join(self.tmp.name, "kho-tep"),
            filer_url="http://127.0.0.1:%d" % self.filer.sv.server_port,
            cau_noi_url="http://127.0.0.1:%d" % self.cau_noi.sv.server_port,
            clamscan_cmd=self.clamscan,
            clamav_dir=os.path.join(self.tmp.name, "clamav"),
        )

    def tearDown(self):
        for sv in (self.filer.sv, self.cau_noi.sv):
            sv.shutdown()
            sv.server_close()
        self.tmp.cleanup()

    # ---- Gom lượt quét ----
    def dat_cham(self, giay):
        with open(self.clamscan + ".cham", "w", encoding="utf-8") as f:
            f.write(str(giay))

    def luot_quet(self):
        """Số tệp của từng lượt clamscan đã chạy; kiểm luôn không có hai lượt chồng nhau."""
        ds, dang = [], False
        with open(self.clamscan + ".nhat-ky", encoding="utf-8") as f:
            for dong in f:
                if dong.startswith("bat-dau"):
                    self.assertFalse(dang, "hai lượt clamscan chạy cùng lúc")
                    ds.append(sum("/vao/" in x for x in dong.split()))
                dang = dong.startswith("bat-dau")
        return ds

    def gui_cung_luc(self, ds, cho_dau=0.3):
        """Gửi [(người, nội dung)] song song; tệp đầu gửi trước một nhịp để các tệp sau tới trong lúc đang quét."""
        kq = [None] * len(ds)

        def gui(i, nguoi, noi_dung):
            kq[i] = self.store.luu_va_quet(nguoi, ["nhan_vien"], f"tep-{i}.txt", than(noi_dung))
        luong = [threading.Thread(target=gui, args=(i, *x)) for i, x in enumerate(ds)]
        for i, t in enumerate(luong):
            t.start()
            if i == 0:
                time.sleep(cho_dau)
        for t in luong:
            t.join(30)
        self.assertNotIn(None, kq)
        self.assertEqual(os.listdir(self.store.cho_quet_dir), [])
        self.assertEqual(os.listdir(os.path.join(self.store.goc_dir, "tam-quet")), [])
        return kq

    def test_tep_toi_trong_luc_dang_quet_duoc_gom_vao_mot_luot(self):
        self.dat_cham(1)
        ds = [(f"nv{i}", b"noi dung %d" % i) for i in range(9)]
        ds[4] = ("nv4", EICAR)
        kq = self.gui_cung_luc(ds)
        self.assertEqual([ma for ma, _ in kq], [201] * 4 + [422] + [201] * 4)   # chỉ đúng tệp nhiễm bị chặn
        self.assertEqual(self.luot_quet(), [1, 8])                              # không phải chín lượt
        self.assertEqual(len(self.filer.tep), 8)
        self.assertNotIn(EICAR, self.filer.tep.values())
        nhiem = [d for d in self.cau_noi.dong if d["trang_thai_quet"] == "INFECTED"]
        self.assertEqual([(d["nguoi_tao"], d["ten_tep"], d["ket_qua_quet"]) for d in nhiem],
                         [("nv4", "tep-4.txt", "Eicar-Test-Signature")])

    def test_tep_thieu_ket_qua_quet_lai_mot_minh_va_khong_coi_la_sach(self):
        self.dat_cham(0.5)
        nhat_ky = []
        self.mod.ghi_log = nhat_ky.append
        kq = self.gui_cung_luc([("an", b"mot"), ("binh", b"MAT-DONG"), ("chi", b"hai"), ("dung", EICAR)])
        self.assertEqual([ma for ma, _ in kq], [201, 503, 201, 422])
        self.assertEqual(self.luot_quet(), [1, 3, 1])
        self.assertNotIn("cho-quet", json.dumps(kq))        # đường dẫn tệp của người khác chỉ vào nhật ký
        self.assertTrue(any("thiếu 1 kết quả" in x for x in nhat_ky), nhat_ky)

    def test_ma_thoat_loi_thi_khong_tin_dong_ok_nao(self):
        self.mod.ghi_log = lambda d: None
        self.assertEqual(self.gui_cung_luc([("an", b"HONG-LUOT")])[0][0], 503)
        self.assertEqual(self.filer.tep, {})

    def test_mot_tep_treo_khong_lam_hong_tep_cua_nguoi_khac(self):
        self.mod.ghi_log = lambda d: None
        self.mod.KHOI_DONG_QUET = 1.5   # trần thật: 120 giây nạp chữ ký + 20 giây mỗi tệp
        self.mod.QUET_TOI_DA_MS = 1
        self.dat_cham(0.3)
        kq = self.gui_cung_luc([("an", b"mot"), ("binh", b"hai"), ("xau", b"TREO"), ("chi", b"ba")], cho_dau=0.1)
        self.assertEqual([ma for ma, _ in kq], [201, 201, 503, 201])

    def test_vuot_gioi_han_quet_bi_tu_choi_khong_ghi_sach(self):
        self.mod.ghi_log = lambda d: None
        ma, kq = self.store.luu_va_quet("an", ["nhan_vien"], "a.docx", than(b"VUOT"))
        self.assertEqual(ma, 422)
        self.assertIn("Không kiểm dịch hết", kq["loi"])
        self.assertEqual(self.store.luu_va_quet("an", ["nhan_vien"], "a.docx", than(b"CHAM"))[0], 503)   # gửi lại được
        self.assertEqual((self.filer.tep, self.cau_noi.dong, os.listdir(self.store.cho_quet_dir)), ({}, [], []))
        with open(self.clamscan + ".nhat-ky", encoding="utf-8") as f:
            self.assertIn("--alert-exceeds-max=yes", f.read())

    def test_nhiem_thang_vuot_gioi_han_va_dong_ok(self):
        dau_ra = "/a: OK\n/a: X FOUND\n/a: Heuristics.Limits.Exceeded.MaxFiles FOUND\n/b: Empty file\n/c: OK\n"
        self.assertEqual(self.mod.doc_ket_qua(dau_ra, True), {"/a": ("INFECTED", "X"), "/c": ("CLEAN", "OK")})
        self.assertEqual(self.mod.doc_ket_qua(dau_ra, False), {"/a": ("INFECTED", "X")})

    def test_mot_nguoi_gui_nhieu_khong_chan_nguoi_khac(self):
        hang = self.mod.HangQuet("x", "x", self.tmp.name)
        hang._cho = [self.mod.TepCho(f"/an-{i}", "an", lambda: True) for i in range(30)]
        ngat = self.mod.TepCho("/da-ngat", "chi", lambda: False)
        hang._cho += [self.mod.TepCho("/binh", "binh", lambda: True), ngat]
        luot = [t.duong_dan for t in hang._chon_luot()]
        self.assertEqual(len(luot), self.mod.TEP_MOI_LUOT)
        self.assertIn("/binh", luot)
        self.assertNotIn("/da-ngat", luot)
        self.assertIsInstance(ngat.ket_qua, self.mod.KhachNgat)

    def test_qua_nhieu_tep_cung_luc_429_va_503_roi_tra_lai_cho(self):
        def gui(ai):
            return self.store.luu_va_quet(ai, ["nhan_vien"], "a.txt", than(b"x"))[0]
        self.mod.CHO_TOI_DA_NGUOI = 1
        with self.store.giu_cho("an"):
            self.assertEqual((gui("an"), gui("binh")), (429, 201))
            self.mod.CHO_TOI_DA = 1
            self.assertEqual(gui("binh"), 503)
        self.assertEqual(gui("an"), 201)
        self.assertEqual(self.store._dang_gui, {})

    def test_luong_quet_gap_loi_la_thi_ca_luot_503_va_lan_sau_van_chay(self):
        self.mod.ghi_log = lambda d: None
        that = self.mod.HangQuet._mot_luot
        self.mod.HangQuet._mot_luot = lambda *a: 1 / 0
        self.assertEqual([ma for ma, _ in self.gui_cung_luc([("an", b"a"), ("binh", b"b")])], [503, 503])
        self.mod.HangQuet._mot_luot = that
        self.assertEqual(self.gui_cung_luc([("an", b"a")])[0][0], 201)
        self.assertTrue(self.store.hang.khoe())
        self.store.hang._han_luot = time.monotonic() - 61
        self.assertFalse(self.store.hang.khoe())            # lượt chạy quá trần → /suc-khoe báo 503

    def test_het_han_cho_thi_503_va_rut_khoi_hang(self):
        self.mod.HAN_CHO = 0.3
        self.dat_cham(1)
        kq = []
        t = threading.Thread(target=lambda: kq.append(self.store.luu_va_quet("an", [], "a.txt", than(b"a"))))
        t.start()
        time.sleep(0.1)
        self.assertEqual(self.store.luu_va_quet("binh", [], "b.txt", than(b"b"))[0], 503)
        t.join()
        self.assertEqual((kq[0][0], self.store.hang._cho, self.filer.tep), (503, [], {}))

    def test_het_han_giua_luot_khong_lam_mat_ket_qua_cua_nguoi_khac(self):
        self.mod.HAN_CHO = 1.2
        self.dat_cham(1)
        kq = {}

        def gui(ten, cho):
            time.sleep(cho)
            kq[ten] = self.store.luu_va_quet(ten, [], "a.txt", than(ten.encode()))
        # moi-lam: lượt 1. an và binh cùng lượt 2, an hết hạn khi lượt 2 đang chạy
        luong = [threading.Thread(target=gui, args=x) for x in (("moi-lam", 0), ("an", 0.2), ("binh", 0.9))]
        for t in luong:
            t.start()
        for t in luong:
            t.join(20)
        self.assertEqual({k: v[0] for k, v in kq.items()}, {"moi-lam": 201, "an": 503, "binh": 201})
        self.assertEqual((self.luot_quet(), self.store.hang._cho), ([1, 2], []))

    def test_goi_rar_bi_tu_choi_khong_luu(self):
        self.mod.ghi_log = lambda d: None
        rar = b"Rar!\x1a\x07\x01\x00 noi dung"
        for noi_dung in (rar, b"%PDF-1.7 dinh kem " + rar):
            ma, kq = self.store.luu_va_quet("an", [], "a.docx", than(noi_dung))
            self.assertEqual(ma, 422)
            self.assertIn("RAR", kq["loi"])
        self.assertEqual((self.filer.tep, self.cau_noi.dong, os.listdir(self.store.cho_quet_dir)), ({}, [], []))

    def test_vung_cach_ly_day_thi_khong_giu_them_va_khong_xoa_tep_cu(self):
        self.mod.ghi_log = lambda d: None
        self.mod.CACH_LY_TOI_DA = len(EICAR) + 10
        for _ in range(2):
            self.assertEqual(self.store.luu_va_quet("an", ["nhan_vien"], "a.txt", than(EICAR))[0], 422)
        self.assertEqual([d["trang_thai_quet"] for d in self.cau_noi.dong], ["INFECTED"] * 2)
        self.assertEqual((len(os.listdir(self.store.cach_ly_dir)), os.listdir(self.store.cho_quet_dir)), (1, []))

    def test_con_noi_khi_so_hieu_ket_noi_tren_1024(self):
        a, b = socket.socketpair()
        self.addCleanup(b.close)
        cu = resource.getrlimit(resource.RLIMIT_NOFILE)
        resource.setrlimit(resource.RLIMIT_NOFILE, (max(cu[0], 2048), cu[1]))
        self.addCleanup(resource.setrlimit, resource.RLIMIT_NOFILE, cu)
        cao = socket.socket(fileno=fcntl.fcntl(a.detach(), fcntl.F_DUPFD, 1500))
        self.addCleanup(cao.close)
        h = self.mod.KhoTepHandler.__new__(self.mod.KhoTepHandler)
        h.connection = cao
        self.assertTrue(h._con_noi())
        b.shutdown(socket.SHUT_RDWR)
        self.assertFalse(h._con_noi())

    def test_tep_bi_tu_choi_gui_nho_giot_van_nhan_tra_loi_va_khong_giu_ket_noi(self):
        self.mod.ghi_log = lambda d: None
        self.mod.HAN_BO = 0.5
        sv = ThreadingHTTPServer(("127.0.0.1", 0), type("H", (self.mod.KhoTepHandler,), {"store": self.store}))
        threading.Thread(target=sv.serve_forever, daemon=True).start()
        self.addCleanup(sv.server_close)
        self.addCleanup(sv.shutdown)
        moc = time.monotonic()
        self.assertEqual(so_tra_loi(sv.server_port, yeu_cau_tho("PUT /a.exe", "an", b"x" * 9)[:-5]), [415])
        self.assertLess(time.monotonic() - moc, 3)

    def test_tep_rong_400_va_khach_bo_di_thi_khong_luu(self):
        self.assertEqual(self.store.luu_va_quet("an", [], "a.txt", than(b""))[0], 400)
        con = iter([True, False])
        with self.assertRaises(self.mod.KhachNgat):
            self.store.luu_va_quet("an", [], "a.txt", than(b"x"), con_noi=lambda: next(con))
        self.assertEqual((self.filer.tep, self.cau_noi.dong, os.listdir(self.store.cho_quet_dir)), ({}, [], []))

    def test_khoi_dong_don_tep_cua_luot_bi_ngat(self):
        thu_muc = ("cho-quet", "tam-quet", "cach-ly")
        for d in thu_muc:
            open(os.path.join(self.store.goc_dir, d, "cu"), "w").close()
        self.mod.KhoTepStore(self.store.goc_dir, "http://x", "http://x")
        con = [os.listdir(os.path.join(self.store.goc_dir, d)) for d in thu_muc]
        self.assertEqual(con, [[], [], ["cu"]])             # bằng chứng trong vùng cách ly giữ nguyên

    def test_than_bi_cat_giua_chung_va_chunked(self):
        def doc(raw, **tieu_de):
            h = self.mod.KhoTepHandler.__new__(self.mod.KhoTepHandler)
            h.headers, h.rfile, f = tieu_de, io.BytesIO(raw), io.BytesIO()
            h.connection = mock.Mock()
            return h._doc_than(f), f.getvalue()
        khuc = {"Transfer-Encoding": "chunked"}
        for raw, tieu_de in ((b"abc", {"Content-Length": "10"}), (b"5\r\nab", khuc), (b"2\r\nab\r\n", khuc)):
            with self.assertRaises(self.mod.KhachNgat):
                doc(raw, **tieu_de)
        kq, ghi = doc(b"2\r\nab\r\n1\r\nc\r\n0\r\n\r\n", **khuc)
        self.assertEqual((kq, ghi), ((3, hashlib.sha256(b"abc").hexdigest()), b"abc"))
        self.assertIsNone(doc(b"a00001\r\n", **khuc)[0])   # 10 MB + 1 byte
        self.mod.HAN_NHAN = -1                             # gửi quá chậm: không giữ mãi một chỗ trong hàng
        with self.assertRaises(self.mod.KhachNgat):
            doc(b"abc", **{"Content-Length": "3"})

    @staticmethod
    def odf(ma_hoa):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("content.xml", "x")
            z.writestr("META-INF/manifest.xml", "<m>" + ("<manifest:encryption-data/>" if ma_hoa else "") + "</m>")
        return b.getvalue()

    def test_tep_dat_mat_khau_duoc_nhan_nhung_khong_ghi_sach(self):
        for ten, noi_dung, mong in (("khoa.pdf", b"MAT-KHAU", "ENCRYPTED"), ("khoa.odt", self.odf(True), "ENCRYPTED"),
                                    ("thuong.odt", self.odf(False), "CLEAN"), ("hong.ods", b"PK\x03\x04 hong", "CLEAN")):
            with self.subTest(ten):
                ma, kq = self.store.luu_va_quet("an", ["nhan_vien"], ten, than(noi_dung))
                self.assertEqual((ma, kq["tep"]["trang_thai_quet"]), (201, mong))
                self.assertEqual(self.store.doc_tep("an", ["nhan_vien"], kq["tep"]["id"])[:2], (200, noi_dung))

    def test_nhieu_dong_cho_mot_tep_thi_giu_ket_luan_nang_nhat(self):
        d = ["/a: Heuristics.Encrypted.Zip FOUND", "/a: Heuristics.Limits.Exceeded.MaxFiles FOUND", "/a: X FOUND", "/a: OK"]
        for thu_tu in (d, d[::-1]):
            self.assertEqual(self.mod.doc_ket_qua("\n".join(thu_tu), True), {"/a": ("INFECTED", "X")})
            self.assertEqual(self.mod.doc_ket_qua("\n".join(x for x in thu_tu if " X " not in x), True)["/a"][0], "VUOT_GIOI_HAN")

    @unittest.skipUnless(shutil.which("clamscan"), "cần clamscan thật")
    def test_clamscan_that_tep_vuot_gioi_han_khong_lot(self):
        """Chữ ký tự viết (không cần Internet), chỉ khớp ở đầu tệp như EICAR nên phải giải nén mới thấy. Mã độc giấu sau 10.050 mục hoặc 20 lớp nén: clamscan mặc định báo OK."""
        self.mod.ghi_log = lambda d: None
        ky = os.path.join(self.tmp.name, "chu-ky")
        os.makedirs(ky)
        with open(os.path.join(ky, "thu.ndb"), "w", encoding="utf-8") as f:
            f.write("Thu.MaDoc:0:0:" + b"ONEBEE-MA-DOC-THU".hex() + "\n")

        def goi(so_muc=0, so_lop=1):
            d, ten = b"ONEBEE-MA-DOC-THU", "e.txt"
            for _ in range(so_lop):
                b = io.BytesIO()
                with zipfile.ZipFile(b, "w") as z:
                    for i in range(so_muc):
                        z.writestr(f"{i}.txt", b"a")
                    z.writestr(ten, d)
                d, ten = b.getvalue(), "l.zip"
            return d
        store = self.mod.KhoTepStore(os.path.join(self.tmp.name, "that"), self.store.filer_url, self.store.cau_noi_url,
                                     clamav_dir=ky)
        zip_khoa = bytearray(self.odf(False))
        for dau, lech in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):   # bật cờ mã hóa trong hai phần đầu mục của gói zip
            zip_khoa[zip_khoa.index(dau) + lech] |= 1
        for ten, noi_dung, ma, loi in (("khoa", bytes(zip_khoa), 201, ""), ("sach", b"xin chao", 201, ""), ("nong", goi(), 422, "mã độc"),
                                       ("nhieu-muc", goi(so_muc=10050), 422, "Không kiểm dịch hết"),
                                       ("nhieu-lop", goi(so_lop=20), 422, "Không kiểm dịch hết")):
            with self.subTest(ten):
                kq = store.luu_va_quet("an", [], ten + ".docx", than(noi_dung))
                self.assertEqual(kq[0], ma, kq)
                self.assertIn(loi, kq[1].get("loi", ""))
        self.assertEqual([d["trang_thai_quet"] for d in self.cau_noi.dong], ["ENCRYPTED", "CLEAN", "INFECTED"])
        self.assertEqual(len(self.filer.tep), 2)

    def test_than_chua_doc_khong_thanh_yeu_cau_moi(self):
        self.mod.ghi_log = lambda d: None
        sv = ThreadingHTTPServer(("127.0.0.1", 0), type("H", (self.mod.KhoTepHandler,), {"store": self.store}))
        threading.Thread(target=sv.serve_forever, daemon=True).start()
        self.addCleanup(sv.server_close)
        self.addCleanup(sv.shutdown)
        trong = yeu_cau_tho("GET /danh-sach", "binh")
        for dau, ma in (("GET /999", 404), ("GET /suc-khoe", 200), ("PUT /", 400)):
            with self.subTest(dau):
                self.cau_noi.yeu_cau.clear()
                self.assertEqual(so_tra_loi(sv.server_port, yeu_cau_tho(dau, "an", trong), trong), [ma])
                self.assertNotIn("binh", str(self.cau_noi.yeu_cau))
        hai_ten = yeu_cau_tho("GET /danh-sach", "an", tieu_de="Remote-User: binh\r\n")
        self.assertEqual(so_tra_loi(sv.server_port, yeu_cau_tho("PUT /a.txt", "an", b"noi dung"), hai_ten), [201, 401])

    def test_gioi_han_va_danh_muc_dung_dac_ta(self):
        self.assertEqual(self.mod.MAX_UPLOAD_BYTES, 10 * 1024 * 1024)
        self.assertEqual(self.mod.DUOI_CHO_PHEP, (".pdf", ".png", ".jpg", ".txt", ".docx", ".xlsx", ".odt", ".ods"))

    def test_tep_sach_201_ghi_metadata_qua_cau_noi_va_tai_lai_dung_sha(self):
        noi_dung = "Hợp đồng mua bán mật ong hoa nhãn số 01/2026.".encode("utf-8")
        ma, kq = self.store.luu_va_quet("an", ["nhan_vien"], "hop-dong.txt", than(noi_dung))
        self.assertEqual(ma, 201, kq)
        tep = kq["tep"]
        self.assertEqual(tep["trang_thai_quet"], "CLEAN")
        self.assertEqual(tep["sha256"], hashlib.sha256(noi_dung).hexdigest())
        self.assertEqual(tep["nguoi_tao"], "an")
        ghi = self.cau_noi.yeu_cau[-1]
        self.assertEqual((ghi["method"], ghi["nguoi"], ghi["nhom"]), ("POST", "an", ["nhan_vien"]))
        self.assertEqual(ghi["prefer"], "return=representation")
        self.assertNotIn("nguoi_tao", ghi["than"])            # CSDL lấy từ JWT, không tin trường do máy khách gửi
        self.assertIn(tep["khoa_luu_tru"], self.filer.tep)     # tệp sạch đã vào SeaweedFS
        ma_tai, du_lieu, loai = self.store.doc_tep("an", ["nhan_vien"], tep["id"])
        self.assertEqual((ma_tai, du_lieu, loai), (200, noi_dung, "application/octet-stream"))

    def test_eicar_bi_cach_ly_khong_vao_kho_va_khong_tai_duoc(self):
        ma, kq = self.store.luu_va_quet("an", ["nhan_vien"], "eicar.txt", than(EICAR))
        self.assertEqual(ma, 422, kq)
        tep = kq["tep"]
        self.assertEqual(tep["trang_thai_quet"], "INFECTED")
        self.assertIn("Eicar-Test-Signature", tep["ket_qua_quet"])
        self.assertEqual(self.filer.tep, {})                   # tuyệt đối không đẩy tệp nhiễm vào kho
        self.assertEqual(len(os.listdir(self.store.cach_ly_dir)), 1)
        self.assertEqual(self.store.doc_tep("an", ["nhan_vien"], tep["id"])[0], 422)

    def test_duoi_ngoai_danh_muc_415_va_qua_lon_413_khong_ghi_metadata(self):
        self.assertEqual(self.store.luu_va_quet("an", ["nhan_vien"], "ma-doc.exe", than(b"MZ\x90\x00"))[0], 415)
        lon = b"x" * (self.mod.MAX_UPLOAD_BYTES + 1)
        self.assertEqual(self.store.luu_va_quet("an", ["nhan_vien"], "qua-lon.txt", than(lon))[0], 413)
        self.assertEqual(self.cau_noi.yeu_cau, [])
        self.assertEqual(self.filer.tep, {})

    def test_loi_clamscan_khong_bao_gio_coi_la_sach(self):
        store = self.mod.KhoTepStore(
            goc_dir=os.path.join(self.tmp.name, "kho-hong"),
            filer_url="http://127.0.0.1:%d" % self.filer.sv.server_port,
            cau_noi_url="http://127.0.0.1:%d" % self.cau_noi.sv.server_port,
            clamscan_cmd=os.path.join(self.tmp.name, "khong-co-clamscan"),
        )
        ma, kq = store.luu_va_quet("an", ["nhan_vien"], "hop-dong.txt", than(b"noi dung"))
        self.assertEqual(ma, 503, kq)
        self.assertEqual(self.filer.tep, {})                   # chưa quét được thì không vào kho

    def test_nhan_vien_khac_khong_doc_duoc_metadata_lan_tep(self):
        ma, kq = self.store.luu_va_quet("an", ["nhan_vien"], "hop-dong.txt", than(b"noi dung cua an"))
        self.assertEqual(ma, 201)
        id_an = kq["tep"]["id"]
        self.assertEqual(self.store.doc_tep("chi", ["nhan_vien"], id_an)[0], 404)
        self.assertEqual(self.store.danh_sach("chi", ["nhan_vien"]), (200, []))
        self.assertEqual(self.store.doc_tep("binh", ["quan_ly"], id_an)[0], 200)   # quản lý đọc để điều tra

    def test_nhat_ky_tung_chang_va_may_khach_ngat_giua_chung(self):
        """Mỗi lượt tải lên ghi một dòng thời gian từng chặng (đọc thân, quét, lưu, metadata) để biết chặng nào chậm.
        Máy khách bỏ đi trước khi có trả lời (hết thời gian chờ) thì ghi một dòng, không đổ traceback BrokenPipeError."""
        self.dat_cham(1)
        nhat_ky = []
        self.mod.ghi_log = nhat_ky.append
        loi_xu_ly = []
        handler = type("H", (self.mod.KhoTepHandler,), {"store": self.store})
        sv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        sv.handle_error = lambda *a: loi_xu_ly.append(a)
        threading.Thread(target=sv.serve_forever, daemon=True).start()
        self.addCleanup(sv.server_close)
        self.addCleanup(sv.shutdown)
        than = b"Bien ban giao nhan hang\n"
        tieu_de = (f"PUT /bien-ban.txt HTTP/1.1\r\nHost: kho\r\nRemote-User: an\r\nRemote-Groups: nhan_vien\r\n"
                   f"Content-Type: text/plain\r\nContent-Length: {len(than)}\r\nConnection: close\r\n\r\n").encode()
        # Lượt 1: đọc hết trả lời → dòng nhật ký có đủ các chặng và mã 201
        with socket.create_connection(("127.0.0.1", sv.server_port), timeout=10) as s:
            s.sendall(tieu_de + than)
            self.assertIn(b" 201 ", s.recv(4096))
        dong = [x for x in nhat_ky if x.startswith("PUT /bien-ban.txt")]
        self.assertEqual(len(dong), 1, nhat_ky)
        for chang in ("doc=", "quet=", "luu=", "metadata=", "tong=", "ma=201", "nguoi=an"):
            self.assertIn(chang, dong[0])
        # Lượt 2: máy khách đóng kết nối ngay sau khi gửi (như curl hết -m) → không traceback, có dòng báo ngắt
        s = socket.create_connection(("127.0.0.1", sv.server_port), timeout=10)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, b"\x01\x00\x00\x00\x00\x00\x00\x00")
        s.sendall(tieu_de + than)
        s.close()
        han = time.time() + 10
        while time.time() < han and not any("ngắt" in x for x in nhat_ky):
            time.sleep(0.1)
        self.assertTrue(any("ngắt" in x and "PUT /bien-ban.txt" in x for x in nhat_ky), nhat_ky)
        self.assertEqual(loi_xu_ly, [])

    def test_cap_nhat_chu_ky_clamav_ngoai_tuyen(self):
        nguon = os.path.join(self.tmp.name, "usb")
        dich = os.path.join(self.tmp.name, "clamav")
        os.makedirs(nguon)
        with open(os.path.join(nguon, "daily.cvd"), "wb") as f:
            f.write(b"ClamAV-VDB:" + b"x" * 100)
        self.assertEqual(self.mod.cap_nhat_chu_ky_clamav(nguon, dich), ["daily.cvd"])
        self.assertTrue(os.path.exists(os.path.join(dich, "daily.cvd")))
        rong = os.path.join(self.tmp.name, "usb-rong")
        os.makedirs(rong)
        with self.assertRaises(ValueError):
            self.mod.cap_nhat_chu_ky_clamav(rong, dich)


if __name__ == "__main__":
    unittest.main()
