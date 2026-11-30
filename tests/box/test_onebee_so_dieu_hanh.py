#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Kiểm thử Ứng dụng Sổ điều hành H-P-D-I (box-stack: so-dieu-hanh.html.j2, so-dieu-hanh.css, so-dieu-hanh.js), không cần Box thật.
Trang: tĩnh, không nguồn ngoài, không innerHTML, mỗi tệp dưới 40 KB, đủ bốn khu H, P, D, I và hai khu Kho, Kế toán,
chỉ gọi /api/, /files/, /ai/, /quy-trinh/webhook/onebee-{phe-duyet,may-xin-vao,duyet-may};
khu [M] Máy trạm (duyệt máy xin vào Box) chạy THẬT bằng node với DOM giả: bảng, ô chọn phòng, nút Duyệt/Từ chối gọi đúng điểm nhận;
mã JavaScript chạy THẬT bằng node (nếu có): kiểm dữ liệu nhập, đọc số dòng, thông báo lỗi tiếng Việt, tóm tắt tuần chỉ có số liệu tổng hợp.
Bộ cài tạo thư mục portal/site/so-dieu-hanh trước khi sinh trang; Caddyfile có tuyến sau đăng nhập; Authelia có luật theo nhóm; trang chủ và
menu máy trạm trỏ tới ứng dụng. Chạy: python3 -m unittest"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import jinja2
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "../..")
ROLES = os.path.join(ROOT, "box/ansible/roles")
STACK = os.path.join(ROLES, "box-stack")
TRANG = os.path.join(STACK, "templates/so-dieu-hanh.html.j2")
CSS = os.path.join(STACK, "files/so-dieu-hanh.css")
JS = os.path.join(STACK, "files/so-dieu-hanh.js")
JS_KHO = os.path.join(STACK, "files/so-dieu-hanh-kho.js")
JS_TU_XA = os.path.join(STACK, "files/so-dieu-hanh-tu-xa.js")
MUC_MENU = os.path.join(ROOT, "desktop/ansible/roles/quan-ly-tap-trung/tasks/muc-menu.yml")
NODE = shutil.which("node")


def nhom_cam_nang():
    with open(os.path.join(STACK, "tasks/main.yml"), encoding="utf-8") as f:
        for t in yaml.safe_load(f):
            facts = t.get("ansible.builtin.set_fact") or {}
            if "onebee_cam_nang_nhom" in facts:
                return facts["onebee_cam_nang_nhom"]
    raise AssertionError("tasks box-stack thiếu onebee_cam_nang_nhom")


def bien(**them):
    with open(os.path.join(ROOT, "box/ansible/group_vars/all.yml"), encoding="utf-8") as f:
        v = yaml.safe_load(f)
    # Nguồn dữ liệu dùng chung mà bộ cài nạp bằng lookup khi sinh trang chủ
    with open(os.path.join(ROOT, "desktop/ansible/roles/theme/files/onebee-cam-nang.json"), encoding="utf-8") as f:
        v["onebee_cam_nang"] = json.load(f)
    v["onebee_cam_nang_nhom"] = nhom_cam_nang()
    v.update(onebee_box_ip="192.168.1.10", onebee_box_ma_don_vi="anphu", onebee_https_hieu_luc=True, onebee_sso_hieu_luc=True,
             onebee_kuma_dia_chi="0.0.0.0", onebee_box_ten_don_vi="HTX An Phú")
    v.update(them)
    return v


def render(duong_dan, **them):
    env = jinja2.Environment(keep_trailing_newline=True, trim_blocks=True, undefined=jinja2.StrictUndefined)
    env.filters["bool"] = bool
    with open(duong_dan, encoding="utf-8") as f:
        return env.from_string(f.read()).render(**bien(**them))


def doc(duong_dan):
    with open(duong_dan, encoding="utf-8") as f:
        return f.read()


class TrangTinh(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html, cls.css, cls.js = render(TRANG), doc(CSS), doc(JS)
        cls.js_kho = doc(JS_KHO)
        cls.js_tu_xa = doc(JS_TU_XA)
        cls.tat_ca = {"so-dieu-hanh.html": cls.html, "so-dieu-hanh.css": cls.css, "so-dieu-hanh.js": cls.js,
                      "so-dieu-hanh-kho.js": cls.js_kho, "so-dieu-hanh-tu-xa.js": cls.js_tu_xa}

    def test_moi_tep_duoi_40kb(self):
        tong = sum(len(t.encode("utf-8")) for t in self.tat_ca.values())
        self.assertLess(tong, 100 * 1024, f"cả trang (HTML + CSS + JS) {tong} byte")
        for ten, noi_dung in self.tat_ca.items():
            self.assertLess(len(noi_dung.encode("utf-8")), 40 * 1024, f"{ten} {len(noi_dung.encode('utf-8'))} byte")

    def test_khong_innerhtml_khong_ma_dong(self):
        for ten, noi_dung in self.tat_ca.items():
            for cam in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "srcdoc"):
                self.assertNotIn(cam, noi_dung, f"{ten} dùng {cam}")

    def test_khong_tai_gi_tu_internet(self):
        for ten, noi_dung in self.tat_ca.items():
            self.assertNotRegex(noi_dung, r"https?://", f"{ten} có địa chỉ http(s)")
            self.assertIsNone(re.search(r"""(src|href|action|poster|data)\s*=\s*["']?\s*(https?:)?//""", noi_dung), ten)
            self.assertNotIn("@import", noi_dung, ten)
            self.assertNotRegex(noi_dung, r"url\(\s*[\"']?(https?:)?//", ten)

    def test_tai_nguyen_cung_goc_va_khong_ma_nhung(self):
        # CSP của Caddy chỉ cho script/style từ chính Box ('self'): trang không được có script/style nhúng, thuộc tính style, trình xử lý on…=
        h = self.html
        self.assertIn('<script src="/so-dieu-hanh/so-dieu-hanh.js"></script>', h)
        self.assertIn('<script src="/so-dieu-hanh/so-dieu-hanh-kho.js"></script>', h)
        self.assertIn('<script src="/so-dieu-hanh/so-dieu-hanh-tu-xa.js"></script>', h)
        self.assertIn('<link rel="stylesheet" href="/so-dieu-hanh/so-dieu-hanh.css">', h)
        self.assertEqual(len(re.findall(r"<script\b", h)), 3)
        self.assertIsNone(re.search(r"<script(?![^>]*\bsrc=)[^>]*>", h), "script nhúng")
        self.assertNotRegex(h, r"<style\b")
        self.assertNotRegex(h, r"""\sstyle\s*=""")
        self.assertNotRegex(h, r"""\son[a-z]+\s*=""")
        self.assertNotRegex(h, r"<(iframe|object|embed|form[^>]*\saction=)")

    def test_du_bon_khu_h_p_d_i(self):
        h = self.html
        for khu in "hpdi":
            self.assertIn(f'id="khu-{khu}"', h)
            self.assertIn(f'data-khu="khu-{khu}"', h)
        for the in ("[H]", "[P]", "[D]", "[I]"):
            self.assertIn(the, h)
        self.assertIn("luu-y-ai", h)     # dòng nhắc "AI có thể sai" luôn hiện cạnh kết quả
        self.assertIn("AI có thể sai", h)

    def test_co_loi_doi_mat_khau_cho_moi_nguoi_dang_nhap(self):
        # trang tài khoản của cổng đăng nhập có nút đổi mật khẩu; /dangnhap/settings chỉ là trang chọn mục
        self.assertRegex(self.html, r'<a [^>]*id="nut-doi-mat-khau" href="/dangnhap/settings/security">Đổi mật khẩu</a>')

    def test_tham_so_khu_tro_ly_mo_thang_khu_i(self):
        self.assertIn('if (khuTuDiaChi()) { chonKhu(khuTuDiaChi()); document.getElementById("i-cau-hoi").focus(); }', self.js)

    def test_co_loi_vao_trang_quan_tri_chi_hien_cho_quan_ly_ky_thuat(self):
        self.assertRegex(self.html, r'<a [^>]*id="nut-quan-tri" href="/so-dieu-hanh/quan-tri/" hidden>Quản trị đơn vị</a>')
        self.assertIn('getElementById("nut-quan-tri").hidden = VAI_TRO_MAY.indexOf(HOSO.vai_tro) < 0', self.js)
        # lớp huy hiệu đặt display: inline-block nên phải có quy tắc riêng để thuộc tính hidden vẫn ẩn được
        self.assertRegex(self.css, r"\[hidden\][^{]*\{[^}]*display:\s*none")

    def test_co_khu_m_may_tram_chi_hien_cho_quan_ly_ky_thuat(self):
        h = self.html
        self.assertRegex(h, r'<button [^>]*data-khu="khu-m"[^>]*id="nut-khu-m"[^>]* hidden>\[M\] Máy trạm</button>')
        self.assertIn('<section id="khu-m" class="khu" role="tabpanel">', h)
        for cot in ("Tên máy", "Máy", "IP", "Phòng xin", "Mã đối chiếu", "Lúc", "Trạng thái"):
            self.assertIn(f"<th>{cot}</th>", h)
        self.assertIn("So mã 6 số với màn hình máy trạm trước khi duyệt — khác mã thì Từ chối", h)
        self.assertIn('tạo trong <a href="/so-dieu-hanh/quan-tri/#phong-ban">Quản trị đơn vị</a>', h)
        self.assertNotIn("sudo onebee-box", h)   # quản lý bấm được, không phải gõ lệnh
        self.assertIn('"khu-m"', self.js)
        self.assertIn('VAI_TRO_MAY = ["quan_ly", "ky_thuat"]', self.js)
        self.assertIn('getElementById("nut-khu-m").hidden', self.js)
        for cam in ("alert(", "confirm(", "prompt("):
            self.assertNotIn(cam, self.js)
        self.assertIn("CHU_KY_TAI_MAY_MS = 10000", self.js)

    def test_khu_lam_viec_tu_xa_cho_moi_nguoi_va_bang_quan_ly_trong_khu_m(self):
        h = self.html
        # Nhân viên thường không thấy khu [M]: có khu riêng, không ẩn, chỉ có form xin cho máy của mình
        self.assertRegex(h, r'<button [^>]*data-khu="khu-x"[^>]*id="nut-khu-x"[^>]*>Làm việc từ xa</button>')
        self.assertNotRegex(h, r'data-khu="khu-x"[^>]*hidden')
        khu_x = h[h.index('<section id="khu-x"'):h.index("</section>", h.index('<section id="khu-x"'))]
        for id_ in ("form-tu-xa", "tx-may", "tx-ly-do", "tx-gui", "tx-xin-kq"):
            self.assertIn(f'id="{id_}"', khu_x)
        self.assertNotIn("tx-quan-ly", khu_x)
        # Bảng quản lý nằm trong khu [M] (chỉ quản lý/kỹ thuật thấy), kèm chỗ trống cho Mã kích hoạt từ xa
        khu_m = h[h.index('<section id="khu-m"'):h.index("</section>", h.index('<section id="khu-m"'))]
        for id_ in ("tx-quan-ly", "tx-bang-may", "tx-bang-xin", "tx-ma-kich-hoat", "tx-kq", "tx-loi"):
            self.assertIn(f'id="{id_}"', khu_m)
        for cot in ("IP NetBird", "Tình trạng", "Hạn", "Người duyệt", "Người xin", "Lý do"):
            self.assertIn(f"<th>{cot}</th>", khu_m)
        self.assertRegex(khu_m, r'id="tx-ma-kich-hoat"[^>]*>Mã kích hoạt từ xa: sẽ hiện ở đây khi Box được cấu hình NetBird API')
        self.assertNotRegex(khu_m, r'id="tx-ma-kich-hoat"[^>]*>[^<]*\b\d{6}\b')   # không bịa mã
        self.assertIn('"khu-x"', self.js)

    def test_tieu_de_ten_don_vi_thoat_html_va_mo_hinh_ai(self):
        h = render(TRANG, onebee_box_ten_don_vi='<script>alert("x")</script>')
        self.assertNotIn('<script>alert("x")', h)
        self.assertIn("&lt;script&gt;", h)
        self.assertIn(f'data-mo-hinh-ai="{bien()["onebee_box_ai_model"]}"', self.html)
        self.assertIn("HTX An Phú", self.html)
        self.assertIn("<title>Sổ điều hành", render(TRANG, onebee_box_ten_don_vi=""))

    def test_chi_goi_dung_cac_duong_dan_da_giao_kem(self):
        js = self.js + "\n" + self.js_kho + "\n" + self.js_tu_xa
        duong = set(re.findall(r"""["'](/(?:api|files|ai|quy-trinh|tu-xa)/[A-Za-z0-9_/.\-]*)""", js))
        da_giao = {"/api/toi", "/api/don_hang", "/api/yeu_cau_ho_tro", "/api/khao_sat", "/api/khao_sat_tong_hop", "/api/tinh_trang_may",
                   "/api/tep_dinh_kem", "/files/", "/ai/hoi", "/ai/tom-tat", "/quy-trinh/webhook/onebee-phe-duyet",
                   "/quy-trinh/webhook/onebee-may-xin-vao", "/quy-trinh/webhook/onebee-duyet-may", "/api/mat_hang", "/api/ton_kho", "/api/so_kho", "/api/so_nhat_ky", "/api/bang_can_doi", "/api/rpc/them_nhap_kho",
                   "/quy-trinh/webhook/onebee-tu-xa-trang-thai", "/quy-trinh/webhook/onebee-tu-xa-quyet-dinh",
                   "/tu-xa/webhook/onebee-tu-xa-xin"}
        self.assertEqual(duong, da_giao)
        self.assertNotIn("/ai/api/chat", js)   # dịch vụ Trợ lý chỉ mở /ai/hoi và /ai/tom-tat (Giai đoạn 3)
        # không gọi webhook không qua /quy-trinh/ (duyệt, khóa, xem) hoặc /tu-xa/ (một điểm xin duy nhất)
        self.assertNotIn("/webhook/", re.sub(r"/(quy-trinh|tu-xa)/webhook/", "", js))
        self.assertNotIn(":5678", js)
        self.assertNotIn(":3000", js)

    def test_du_lieu_nguoi_dung_chi_hien_bang_textcontent(self):
        js = self.js
        self.assertIn("textContent", js)
        self.assertNotRegex(js, r"\.(innerText|outerText)\s*=")
        # mọi lần gọi fetch đều xin JSON để phiên hết hạn trả 401 chứ không đổi sang HTML trang đăng nhập
        self.assertIn("application/json", js)
        self.assertIn("no-store", js)

    def test_html_la_html_hop_le_co_lang_vi(self):
        self.assertTrue(self.html.lstrip().lower().startswith("<!doctype html>"))
        self.assertIn('<html lang="vi">', self.html)
        self.assertIn('name="viewport"', self.html)


@unittest.skipUnless(NODE, "cần node")
class MaJavaScript(unittest.TestCase):
    """Chạy so-dieu-hanh.js THẬT trong node (không có `document`, nên chỉ nạp các hàm thuần)."""

    def chay(self, bieu_thuc):
        ma = (
            "const vm = require('vm'); const fs = require('fs');\n"
            "const ctx = vm.createContext({});\n"
            "vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx, {filename: 'so-dieu-hanh.js'});\n"
            f"console.log(JSON.stringify(vm.runInContext({json.dumps(bieu_thuc)}, ctx)));\n"
        )
        r = subprocess.run([NODE, "-e", ma, JS], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_doc_so_dong_tu_content_range(self):
        for gia_tri, mong_doi in (("0-4/5", 5), ("*/0", 0), ("*/137", 137), ("0-0/*", None), ("", None), ("sai", None)):
            self.assertEqual(self.chay(f"docSoDong({json.dumps(gia_tri)})"), mong_doi, gia_tri)
        self.assertIsNone(self.chay("docSoDong(null)"))

    def test_khu_tu_dia_chi_chi_nhan_tro_ly(self):
        for search, mong_doi in (("?khu=tro-ly", "khu-i"), ("?khu=tro-ly&may=x", "khu-i"), ("?khu=tu-xa", ""), ("?khu=khu-i", ""),
                                 ("?khu=TRO-LY", ""), ("", ""), ("?may=ketoan-01", "")):
            bieu_thuc = (f"(function(){{ globalThis.window = {{location: {{search: {json.dumps(search)}}}}}; "
                         "globalThis.URLSearchParams = URLSearchParams; return khuTuDiaChi(); })()")
            self.assertEqual(self.chay_co_url(bieu_thuc), mong_doi, search)
        self.assertEqual(self.chay("khuTuDiaChi()"), "")   # không có window (chạy ngoài trình duyệt)

    def chay_co_url(self, bieu_thuc):
        ma = (
            "const vm = require('vm'); const fs = require('fs');\n"
            "const ctx = vm.createContext({URLSearchParams});\n"
            "vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx, {filename: 'so-dieu-hanh.js'});\n"
            f"console.log(JSON.stringify(vm.runInContext({json.dumps(bieu_thuc)}, ctx)));\n"
        )
        r = subprocess.run([NODE, "-e", ma, JS], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_don_hang_hop_le(self):
        kq = self.chay("""dungDonHang({khach_hang: '  HTX An Phú ', mat_hang: 'Mật ong', so_luong_kg: '3', don_gia: '100000',
                           ngay_giao: '2026-12-01', ghi_chu: ''})""")
        self.assertEqual(kq["than"], {"khach_hang": "HTX An Phú", "mat_hang": "Mật ong", "so_luong_kg": 3, "don_gia": 100000,
                                      "thanh_tien": 300000, "ngay_giao": "2026-12-01"})
        self.assertNotIn("loi", kq)

    def test_don_hang_sai_bi_chan_o_trinh_duyet_kem_loi_giai_thich(self):
        co_ban = {"khach_hang": "A", "mat_hang": "B", "so_luong_kg": "2", "don_gia": "10", "ngay_giao": "", "ghi_chu": ""}
        for sua, tu_khoa in (({"khach_hang": "   "}, "khách hàng"), ({"mat_hang": ""}, "mặt hàng"), ({"so_luong_kg": "0"}, "số lượng"),
                             ({"so_luong_kg": "-3"}, "số lượng"), ({"so_luong_kg": "abc"}, "số lượng"), ({"don_gia": "-1"}, "đơn giá"),
                             ({"don_gia": ""}, "đơn giá"), ({"ngay_giao": "mai"}, "ngày giao"),
                             ({"khach_hang": "x" * 201}, "khách hàng")):
            kq = self.chay(f"dungDonHang({json.dumps({**co_ban, **sua})})")
            self.assertIn("loi", kq, sua)
            self.assertIn(tu_khoa, kq["loi"].lower(), sua)
            self.assertNotIn("than", kq, sua)

    def test_thong_bao_loi_tieng_viet(self):
        def tb(ma, than):
            return self.chay(f"thongBaoLoi({ma}, {json.dumps(than)})")
        self.assertIn("hết hạn", tb(401, None))
        self.assertIn("không có quyền", tb(403, {"code": "42501", "message": "permission denied for view khao_sat_tong_hop"}))
        self.assertIn("quá lớn", tb(413, None))
        self.assertIn("không được nhận", tb(415, {"loi": ""}))
        self.assertIn("chưa sẵn sàng", tb(503, None))
        self.assertIn("chưa sẵn sàng", tb(502, {"loi": ""}))
        self.assertIn("Mức độ", tb(400, {"code": "23514", "message": 'new row violates check constraint "muc_do_trong_danh_muc"'}))
        self.assertIn("Loại sự cố", tb(400, {"message": 'violates check constraint "loai_trong_danh_muc"'}))
        self.assertIn("tự duyệt", tb(400, {"message": 'violates check constraint "khong_tu_duyet"'}))
        self.assertIn("Số lượng", tb(400, {"message": 'violates check constraint "so_luong_duong_don_gia_khong_am"'}))
        self.assertIn("chưa hợp lệ", tb(400, {"message": "gì đó không rõ"}))
        # Dịch vụ của Box trả lời tiếng Việt thì dùng nguyên văn
        self.assertEqual(tb(409, {"loi": "Chốt chặn: không tự phê duyệt đơn của chính mình"}), "Chốt chặn: không tự phê duyệt đơn của chính mình")
        self.assertIn("mã 418", tb(418, None))

    SO_LIEU = {
        "don_hang": {"tong": 12, "cho_duyet": 3, "da_duyet": 7, "tu_choi": 2},
        "ho_tro": {"tong": 5, "gap": 1},
        "may_tram": 4,
        "tep": {"tong": 9, "sach": 8, "nhiem": 1},
        "khao_sat": [{"tuan": "2026-11-09", "so_phieu": 6, "diem_tb": 4.2}],
    }

    def test_tom_tat_tuan_chi_gui_so_lieu_tong_hop(self):
        # Dữ liệu "bẩn": có tên người, số điện thoại, tên khách ở mọi chỗ — chỉ con số được phép đi qua
        ban = json.loads(json.dumps(self.SO_LIEU))
        ban["don_hang"].update(nguoi_tao="Nguyễn Văn An", khach_hang="HTX Bình Minh", ghi_chu="gọi 0912345678")
        ban["ho_tro"]["nguoi_bao"] = "Trần Thị Bình"
        ban["khao_sat"][0].update(gop_y="Anh Cường chậm quá", ten="Lê Hoa")
        ban["nguoi_dung"] = "binh"
        ban["may_tram"] = 4
        ban["tep"]["ten_tep"] = "bao-gia-nguyen-van-an.pdf"
        ban["khao_sat"].append({"tuan": "Nguyễn Văn An", "so_phieu": "0912345678", "diem_tb": "x"})
        loi_nhac = self.chay(f"taoLoiNhacTomTat({json.dumps(ban)})")
        for ten in ("Nguyễn", "Văn An", "Bình Minh", "0912345678", "Trần", "Cường", "Lê Hoa", "binh", "bao-gia", "nguoi_tao", "khach_hang",
                    "ghi_chu", "gop_y", "ten_tep", "nguoi_bao"):
            self.assertNotIn(ten, loi_nhac, ten)
        phan_json = loi_nhac[loi_nhac.index("{"):]
        so_lieu = json.loads(phan_json)
        self.assertEqual(so_lieu["don_hang"], self.SO_LIEU["don_hang"])
        self.assertEqual(so_lieu["ho_tro"], self.SO_LIEU["ho_tro"])
        self.assertEqual(so_lieu["may_tram"], 4)
        self.assertEqual(so_lieu["tep"], self.SO_LIEU["tep"])
        self.assertEqual(so_lieu["khao_sat"], self.SO_LIEU["khao_sat"])   # dòng có tuần/số phiếu không hợp lệ bị bỏ
        self.assertIn("tiếng Việt", loi_nhac)
        self.assertIn("không bịa", loi_nhac)

    def test_mau_tom_tat_la_chuoi_json_mot_dong_de_bai_kiem_tren_box_doc_duoc(self):
        dong = [d for d in doc(JS).splitlines() if d.startswith("var MAU_TOM_TAT = ")]
        self.assertEqual(len(dong), 1)
        mau = json.loads(dong[0][len("var MAU_TOM_TAT = "):].rstrip().rstrip(";"))
        self.assertEqual(self.chay("MAU_TOM_TAT"), mau)
        self.assertEqual(self.chay("taoLoiNhacTomTat({})").startswith(mau), True)

    def test_so_lieu_thieu_van_tao_duoc_loi_nhac(self):
        loi_nhac = self.chay("taoLoiNhacTomTat({don_hang: {tong: 'abc', cho_duyet: -1}})")
        so_lieu = json.loads(loi_nhac[loi_nhac.index("{"):])
        self.assertEqual(so_lieu, {})

    def test_khong_co_ten_tuy_y_di_vao_so_lieu_gui_ai(self):
        loi_nhac = self.chay("taoLoiNhacTomTat({__proto__: {x: 1}, constructor: 'a', don_hang: {tong: 2, toString: 'b'}})")
        self.assertEqual(json.loads(loi_nhac[loi_nhac.index("{"):]), {"don_hang": {"tong": 2}})


@unittest.skipUnless(NODE, "cần node")
class KhuMayTram(unittest.TestCase):
    """Chạy khu [M] bằng DOM giả tối thiểu: dựng bảng bằng textContent, gọi đúng điểm nhận Node-RED, giữ lựa chọn dở dang."""
    HARNESS = r"""
const vm = require('vm'), fs = require('fs');
function El(tag) {
  const e = { tag, children: [], attrs: {}, ls: {}, hidden: false, className: '', value: '', _t: '' };
  e.appendChild = c => { e.children.push(c); return c; };
  e.removeChild = c => { e.children.splice(e.children.indexOf(c), 1); };
  Object.defineProperty(e, 'firstChild', { get: () => e.children[0] || null });
  e.setAttribute = (k, v) => { e.attrs[k] = v; };
  e.addEventListener = (k, f) => { e.ls[k] = f; };
  e.contains = n => n === e || e.children.some(c => c.contains(n));
  Object.defineProperty(e, 'textContent', { get: () => e._t + e.children.map(c => c.textContent).join('|'), set: v => { e._t = String(v); e.children = []; } });
  return e;
}
const ids = {};
['bang-may-xin-vao', 'm-chua-co-phong', 'm-loi', 'm-kq'].forEach(i => { ids[i] = El('x'); });
const goi = [];
let tra = null;
const ctx = vm.createContext({
  document: { getElementById: i => ids[i] || null, createElement: El, addEventListener() {}, hidden: false, activeElement: null },
  window: {}, console, setTimeout, setInterval, clearInterval,
  fetch: (url, o) => { goi.push({ url, method: o.method, body: o.body ? JSON.parse(o.body) : null });
    return Promise.resolve({ ok: true, text: () => Promise.resolve(JSON.stringify(tra)) }); },
});
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx);
const chay = b => vm.runInContext(b, ctx);
const doi = () => new Promise(r => setTimeout(r, 30));
const dong = () => ids['bang-may-xin-vao'].children.map(tr => tr.children.map(td => td.textContent));
const YC = (id, tt, them) => Object.assign({ id: id.repeat(32), ten: 'kt-' + id, phong_xin: 'ke-toan', hostname: 'pc-' + id, ip: '10.0.0.' + id, ma_so: null, luc: 1700000000, trang_thai: tt }, them);
const PB = [{ ma: 'ke-toan', ten: 'Phòng Kế toán' }, { ma: 'kho', ten: 'Phòng Kho' }];
const kq = {};
(async () => {
  tra = { yeu_cau: [YC('a', 'CHO_DUYET', { ma_so: '012345' }), YC('b', 'CHO_MA'), YC('c', 'LOI', { loi: 'không mã hóa được' }), YC('d', 'DANG_CAP', { phong_xin: '' })], phong_ban: PB };
  await chay('taiMay(true)');
  kq.url = goi[0].url;
  kq.dong = dong();
  const hang = ids['bang-may-xin-vao'].children[0];
  kq.maClass = hang.children[4].className;
  const thaoTac = hang.children[7];
  const oMa = thaoTac.children[0].children[0], oChon = thaoTac.children[0].children[1], nutDuyet = thaoTac.children[0].children[2];
  kq.chonRong = oChon.children.map(o => o.value + '=' + o.textContent);
  kq.chonGiaTri = oChon.value;
  kq.nutHang1 = thaoTac.children[0].children.map(c => c.textContent);
  kq.maPlaceholder = oMa.placeholder;
  // Duyệt phải gõ lại mã 6 số: chưa gõ thì nút tắt và bấm cũng không gọi Box
  kq.duyetTatBanDau = nutDuyet.disabled;
  const truocMa = goi.length;
  nutDuyet.ls.click();
  kq.duyetThieuMa = { goi: goi.length - truocMa, kq: ids['m-kq'].textContent, loi: ids['m-kq'].className };
  oMa.value = '01 23'; oMa.ls.input(); kq.tatKhi5So = nutDuyet.disabled;
  oMa.value = '012 345'; oMa.ls.input(); kq.batKhi6So = !nutDuyet.disabled;
  kq.nutHang2 = thaoTac.children[1].children.map(c => c.textContent);
  kq.khongNutCuaDongKhac = ids['bang-may-xin-vao'].children.slice(1).map(tr => tr.children[7].textContent);
  kq.canhBaoPhong = ids['m-chua-co-phong'].hidden;
  // Từ chối không ghi lý do: không gọi Box
  const truoc = goi.length;
  thaoTac.children[1].children[1].ls.click();
  kq.tuChoiTrong = { goi: goi.length - truoc, kq: ids['m-kq'].textContent, loi: ids['m-kq'].className };
  // đổi phòng + gõ lý do rồi tải lại: lựa chọn dở dang còn nguyên
  oChon.value = 'kho'; oChon.ls.change();
  const oLy = thaoTac.children[1].children[0]; oLy.value = 'Mã lệch'; oLy.ls.input();
  await chay('taiMay(true)');
  const t2 = ids['bang-may-xin-vao'].children[0].children[7];
  kq.giuChon = t2.children[0].children[1].value; kq.giuLyDo = t2.children[1].children[0].value;
  kq.giuMa = t2.children[0].children[0].value; kq.giuNutBat = !t2.children[0].children[2].disabled;
  // duyệt
  tra = { yeu_cau: [], phong_ban: PB };
  t2.children[0].children[2].ls.click();
  await doi();
  const post = goi.filter(g => g.method === 'POST');
  kq.duyet = post[0]; kq.sauDuyet = goi[goi.length - 1].url; kq.thongBaoDuyet = ids['m-kq'].textContent;
  kq.bangRong = dong();
  // từ chối có lý do
  tra = { yeu_cau: [YC('e', 'CHO_DUYET', { ma_so: '999000' })], phong_ban: PB };
  await chay('taiMay(true)');
  const t3 = ids['bang-may-xin-vao'].children[0].children[7];
  const oLy3 = t3.children[1].children[0]; oLy3.value = '  Mã khác  '; oLy3.ls.input();
  t3.children[1].children[1].ls.click();
  await doi();
  kq.tuChoi = goi.filter(g => g.method === 'POST')[1];
  // không có phòng ban: nhắc tạo phòng, vẫn từ chối được nhưng không có ô chọn phòng/nút Duyệt
  tra = { yeu_cau: [YC('f', 'CHO_DUYET', { ma_so: '000001' })], phong_ban: [] };
  await chay('taiMay(true)');
  kq.khongPhong = { canhBao: ids['m-chua-co-phong'].hidden, hang: ids['bang-may-xin-vao'].children[0].children[7].children.length,
                    ma: ids['bang-may-xin-vao'].children[0].children[4].textContent };
  // đang gõ trong bảng: tự tải lại bị bỏ qua, không mất chữ
  const nTruoc = goi.length;
  ctx.document.activeElement = ids['bang-may-xin-vao'].children[0].children[7].children[0].children[0];
  await chay('taiMay(false)');
  kq.boQuaKhiDangGo = goi.length === nTruoc;
  kq.dinhDang = chay("[dinhDangMa('012345'), dinhDangMa(null), dinhDangMa('12345'), dinhDangMa('1234567'), dinhDangMa('ab1234')]");
  kq.nhan = chay("[nhanTrangThaiMay({trang_thai:'LOI', loi:'x'}), nhanTrangThaiMay({trang_thai:'CHO_DUYET'}), nhanTrangThaiMay({trang_thai:'?'})]");
  console.log(JSON.stringify(kq));
})().catch(e => { console.error(e); process.exit(1); });
"""

    @classmethod
    def setUpClass(cls):
        r = subprocess.run([NODE, "-e", cls.HARNESS, JS], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        cls.kq = json.loads(r.stdout)

    def test_bang_yeu_cau_dung_cot_va_goi_dung_diem_nhan(self):
        k = self.kq
        self.assertEqual(k["url"], "/quy-trinh/webhook/onebee-may-xin-vao")
        self.assertEqual(k["dong"][0][:3], ["kt-a", "pc-a", "10.0.0.a"])
        self.assertEqual(k["dong"][0][3], "ke-toan")
        self.assertEqual(k["dong"][0][4], "012 345")                 # mã đối chiếu hiển thị "123 456"
        self.assertEqual(k["maClass"], "ma-doi-chieu")
        self.assertEqual(k["dong"][0][6], "Chờ duyệt")
        self.assertEqual(k["dong"][1][4], "—")                      # chưa có mã (máy chưa gửi bước 3)
        self.assertEqual(k["dong"][1][6], "Chờ máy hiện mã")
        self.assertEqual(k["dong"][2][6], "Lỗi: không mã hóa được")
        self.assertEqual(k["dong"][3][3], "—")
        self.assertEqual(k["dong"][3][6], "Đang cấp khóa")

    def test_chi_dong_cho_duyet_co_nut_va_phong_mac_dinh_la_phong_xin(self):
        k = self.kq
        self.assertEqual(k["chonRong"], ["ke-toan=Phòng Kế toán (ke-toan)", "kho=Phòng Kho (kho)"])
        self.assertEqual(k["chonGiaTri"], "ke-toan")
        self.assertEqual(k["nutHang1"][-1], "Duyệt")
        self.assertEqual(k["nutHang2"][-1], "Từ chối")
        self.assertEqual(k["khongNutCuaDongKhac"], ["—", "—", "—"])
        self.assertTrue(k["canhBaoPhong"])                           # có phòng ban thì ẩn dòng nhắc tạo phòng

    def test_tu_choi_bat_buoc_ly_do_va_giu_lua_chon_khi_tai_lai(self):
        k = self.kq
        self.assertEqual(k["tuChoiTrong"], {"goi": 0, "kq": "Từ chối phải ghi lý do.", "loi": "thong-bao loi"})
        self.assertEqual((k["giuChon"], k["giuLyDo"], k["giuMa"], k["giuNutBat"]), ("kho", "Mã lệch", "012 345", True))
        self.assertTrue(k["boQuaKhiDangGo"])

    def test_duyet_bat_buoc_go_lai_ma_6_so(self):
        k = self.kq
        self.assertIn("6 số", k["maPlaceholder"])
        self.assertTrue(k["duyetTatBanDau"])                          # chưa gõ mã thì nút Duyệt tắt
        self.assertEqual(k["duyetThieuMa"]["goi"], 0)                 # bấm vào cũng không gọi Box
        self.assertIn("Gõ đủ 6 số", k["duyetThieuMa"]["kq"])
        self.assertEqual(k["duyetThieuMa"]["loi"], "thong-bao loi")
        self.assertTrue(k["tatKhi5So"])
        self.assertTrue(k["batKhi6So"])                               # đủ 6 số (bỏ qua dấu cách) thì bật

    def test_duyet_gui_phong_da_chon_roi_tai_lai_bang(self):
        k = self.kq
        self.assertEqual(k["duyet"]["url"], "/quy-trinh/webhook/onebee-duyet-may")
        self.assertEqual(k["duyet"]["body"], {"id": "a" * 32, "quyet_dinh": "DUYET", "phong": "kho", "ly_do": "", "ma_so": "012345"})
        self.assertEqual(k["sauDuyet"], "/quy-trinh/webhook/onebee-may-xin-vao")
        self.assertIn("Đã duyệt máy kt-a vào phòng kho", k["thongBaoDuyet"])
        self.assertEqual(k["bangRong"], [["Chưa có máy nào xin vào."]])
        self.assertEqual(k["tuChoi"]["body"], {"id": "e" * 32, "quyet_dinh": "TU_CHOI", "phong": "", "ly_do": "Mã khác", "ma_so": ""})

    def test_chua_co_phong_ban_nhac_tao_phong_va_khong_co_nut_duyet(self):
        k = self.kq["khongPhong"]
        self.assertFalse(k["canhBao"])
        self.assertEqual(k["hang"], 1)                               # chỉ còn hàng lý do + Từ chối
        self.assertEqual(k["ma"], "000 001")

    def test_dinh_dang_ma_va_nhan_trang_thai(self):
        self.assertEqual(self.kq["dinhDang"], ["012 345", "—", "—", "—", "—"])
        self.assertEqual(self.kq["nhan"], ["Lỗi: x", "Chờ duyệt", "Không rõ"])


@unittest.skipUnless(NODE, "cần node")
class KhuLamViecTuXa(unittest.TestCase):
    """Chạy so-dieu-hanh.js + so-dieu-hanh-tu-xa.js THẬT bằng DOM giả: bảng máy công tác và máy đang xin, Duyệt / Gia hạn / Từ chối /
    Khóa (xác nhận ngay trong trang), form xin của nhân viên, tham số ?khu=tu-xa&may=…"""
    HARNESS = r"""
const vm = require('vm'), fs = require('fs');
function El(tag) {
  const e = { tag, children: [], attrs: {}, ls: {}, hidden: false, className: '', value: '', _t: '', disabled: false };
  e.appendChild = c => { e.children.push(c); return c; };
  e.removeChild = c => { e.children.splice(e.children.indexOf(c), 1); };
  Object.defineProperty(e, 'firstChild', { get: () => e.children[0] || null });
  e.setAttribute = (k, v) => { e.attrs[k] = v; };
  e.addEventListener = (k, f) => { e.ls[k] = f; };
  e.contains = n => n === e || e.children.some(c => c.contains(n));
  Object.defineProperty(e, 'textContent', { get: () => e._t + e.children.map(c => c.textContent).join('|'), set: v => { e._t = String(v); e.children = []; } });
  return e;
}
const ids = {};
['tx-quan-ly', 'tx-bang-may', 'tx-bang-xin', 'tx-chua-co-so-lieu', 'tx-netbird-ngat', 'tx-ma-kich-hoat', 'tx-cap-nhat', 'tx-kq', 'tx-loi', 'tx-may', 'tx-ly-do',
 'tx-gui', 'tx-xin-kq', 'form-tu-xa', 'ht-may', 'khu-x', 'khu-m', 'khu-h'].forEach(i => { ids[i] = El('x'); });
const nut = {};
const goi = [];
let tra = null, dl = null, ok = true, search = '';   // tra: lời đáp POST; dl: tệp trạng thái; ok = false: Box trả 409 cho POST
const ctx = vm.createContext({
  document: { getElementById: i => ids[i] || null, createElement: El, addEventListener() {}, hidden: false, activeElement: null,
              querySelector: q => { const m = /data-khu="([^"]+)"/.exec(q); return m ? (nut[m[1]] || (nut[m[1]] = El('button'))) : null; },
              querySelectorAll: () => [] },
  window: { get location() { return { search, protocol: 'https:', hostname: 'box' }; } }, URLSearchParams, console, setTimeout, setInterval, clearInterval,
  fetch: (url, o) => { goi.push({ url, method: o.method, body: o.body ? JSON.parse(o.body) : null });
    const doc = o.method === 'POST'; const t = doc ? tra : dl;
    return Promise.resolve({ ok: doc ? ok : true, status: doc && !ok ? 409 : 200, text: () => Promise.resolve(JSON.stringify(t)) }); },
});
for (const f of process.argv.slice(1)) vm.runInContext(fs.readFileSync(f, 'utf8'), ctx);
const chay = b => vm.runInContext(b, ctx);
const doi = () => new Promise(r => setTimeout(r, 30));
const may = () => ids['tx-bang-may'].children.map(tr => tr.children.map(td => td.textContent));
const xin = () => ids['tx-bang-xin'].children.map(tr => tr.children.map(td => td.textContent));
const giay = () => Math.floor(Date.now() / 1000);
const M = (ten, them) => Object.assign({ ten, ip: '100.92.1.7', het_han: giay() + 13 * 86400 + 3600, duyet_luc: giay(), nguoi_duyet: 'binh', qua_han: false, trang_thai: 'truc_tuyen' }, them);
const DL = (m, y, them) => Object.assign({ co_so_lieu: true, cap_nhat_luc: giay(), netbird_ket_noi: true, may: m, yeu_cau: y }, them);
const post = () => goi.filter(g => g.method === 'POST');
const kq = {};
(async () => {
  kq.conLai = chay("[conLaiTuXa(0, Date.now()), conLaiTuXa(1, Date.now()), conLaiTuXa(Date.now() / 1000 + 43200, Date.now()), " +
    "conLaiTuXa(Date.now() / 1000 + 13.2 * 86400, Date.now()), conLaiTuXa(-5, Date.now()), conLaiTuXa('x', Date.now())]");
  kq.tenHopLe = chay("['ketoan-01', 'a', 'Ab', 'a b', '-a', 'a;b', '', null, 'x'.repeat(33), 'x'.repeat(32)].map(tenMayHopLe)");
  kq.nhan = chay("['truc_tuyen', 'san_sang', 'ngoai_tuyen', 'khong_thay', 'khong_ro', 'la'].map(nhanTinhTrangTuXa)");
  // người thường chọn khu Máy trạm: không tải gì
  chay("HOSO.vai_tro = 'nhan_vien'; khiChonKhuTuXa('khu-m')"); await doi();
  kq.nhanVienGoi = goi.length;
  // quản lý
  dl = DL([M('ketoan-01'), M('kho-02', { trang_thai: 'ngoai_tuyen', het_han: 0, ip: '100.92.1.8' }), M('qua-han', { het_han: giay() - 5, qua_han: true, trang_thai: 'khong_thay' })],
           [{ may: 'ban-hang-03', nguoi: 'an', ly_do: 'Đi công tác Hà Nội', luc: 1700000000 }]);
  chay("HOSO.vai_tro = 'quan_ly'; khiChonKhuTuXa('khu-m')"); await doi();
  chay("khiChonKhuTuXa('khu-h')");   // rời khu: dừng đồng hồ
  kq.url = goi[0].url;
  kq.may = may().map(r => r.slice(0, 5));
  kq.thaoTacMay = may()[0][5];
  kq.xin = xin().map(r => [r[0], r[1], r[2], r[3].length > 1, r[4]]);
  kq.capNhat = ids['tx-cap-nhat'].textContent.startsWith('Trạng thái Box xuất lúc');
  kq.canhBao = [ids['tx-chua-co-so-lieu'].hidden, ids['tx-netbird-ngat'].hidden];
  // Gia hạn: mặc định 14, đổi sang 30 thì gửi 30
  const hang0 = () => ids['tx-bang-may'].children[0].children[5].children[0];
  const chon = hang0().children[0];
  kq.chonNgay = [chon.children.map(o => o.value), chon.value];
  tra = { ok: true, id: 'x', thong_bao: 'Đã duyệt máy ketoan-01 qua NetBird.' };
  hang0().children[1].ls.click(); await doi();
  const chon30 = hang0().children[0]; chon30.value = '30'; chon30.ls.change();
  hang0().children[1].ls.click(); await doi();
  kq.giaHan = post().map(p => ({ url: p.url, body: p.body }));
  kq.thongBaoGiaHan = [ids['tx-kq'].textContent, ids['tx-kq'].className];
  // Khóa: bấm lần đầu chỉ hỏi lại, không gửi gì; Giữ lại → quay về; Khóa ngay → gửi THU_HOI
  dl = DL([M('ketoan-01')], []);
  await chay("taiTuXa(true)");
  const truoc = post().length;
  hang0().children[2].ls.click();
  kq.hoiKhoa = { gui: post().length - truoc, chu: ids['tx-bang-may'].children[0].children[5].textContent };
  hang0().children[2].ls.click();   // nút "Giữ lại"
  kq.giuLai = ids['tx-bang-may'].children[0].children[5].textContent;
  hang0().children[2].ls.click();   // lại hỏi
  tra = { ok: true, id: 'y', thong_bao: 'Đã thu hồi quyền từ xa của ketoan-01' };
  hang0().children[1].ls.click(); await doi();   // nút "Khóa ngay"
  kq.khoa = post().slice(truoc).map(p => p.body);
  kq.sauKhoa = ids['tx-bang-may'].children[0].children[5].textContent;
  // Duyệt / Từ chối máy đang xin
  dl = DL([], [{ may: 'ban-hang-03', nguoi: 'an', ly_do: 'Đi công tác', luc: 1700000000 }]);
  await chay("taiTuXa(true)");
  const tx = () => ids['tx-bang-xin'].children[0].children[4];
  const n0 = post().length;
  tra = { ok: true, id: 'z', thong_bao: 'ok' };
  tx().children[0].children[1].ls.click(); await doi();                   // Duyệt (14 ngày)
  dl = DL([], [{ may: 'ban-hang-03', nguoi: 'an', ly_do: 'Đi công tác', luc: 1700000000 }]);
  await chay("taiTuXa(true)");
  const oLy = tx().children[1].children[0]; oLy.value = '  Chưa có lệnh công tác  '; oLy.ls.input();
  tra = { ok: true, id: 'z', thong_bao: 'ok' };
  tx().children[1].children[1].ls.click(); await doi();                   // Từ chối
  kq.xinQuyetDinh = post().slice(n0).map(p => p.body);
  // Box từ chối (409): lời báo của Box hiện màu lỗi; bảng vẫn tải lại
  ok = false; tra = { ok: false, loi: 'Không tìm thấy đúng MỘT thiết bị tên ketoan-01 trong mạng NetBird' };
  tx().children[0].children[1].ls.click(); await doi();
  ok = true;
  kq.loiBox = [ids['tx-kq'].textContent, ids['tx-kq'].className];
  // tự tải lại bị bỏ qua khi đang gõ trong khu này
  dl = DL([], []);
  const nGet = goi.length;
  ctx.document.activeElement = ids['tx-quan-ly']; ids['tx-quan-ly'].children.push(El('input')); ctx.document.activeElement = ids['tx-quan-ly'].children[0];
  await chay("taiTuXa(false)");
  kq.boQuaKhiGo = goi.length === nGet;
  ctx.document.activeElement = null;
  // chưa có dữ liệu / NetBird chưa nối
  dl = { co_so_lieu: false, cap_nhat_luc: 0, netbird_ket_noi: false, may: [], yeu_cau: [] };
  await chay("taiTuXa(true)");
  kq.chuaCoSoLieu = [ids['tx-chua-co-so-lieu'].hidden, ids['tx-netbird-ngat'].hidden, may(), xin()];
  dl = DL([], [], { netbird_ket_noi: false });
  await chay("taiTuXa(true)");
  kq.netbirdNgat = [ids['tx-chua-co-so-lieu'].hidden, ids['tx-netbird-ngat'].hidden];
  // form xin của nhân viên
  const gui = (m, ly) => { ids['tx-may'].value = m; ids['tx-ly-do'].value = ly; const n = goi.length;
    chay("guiXinTuXa({preventDefault() {}})"); return n; };
  let n1 = gui('Ke Toan', 'đi công tác'); await doi();
  kq.xinSaiTen = [goi.length - n1, ids['tx-xin-kq'].className, ids['tx-xin-kq'].textContent.startsWith('Tên máy chưa đúng')];
  n1 = gui('ketoan-01', 'ab'); await doi();
  kq.xinLyDoNgan = [goi.length - n1, ids['tx-xin-kq'].className];
  tra = { ok: true, id: 'w', thong_bao: 'Đã ghi nhận yêu cầu làm việc từ xa của máy ketoan-01 — chờ quản lý duyệt.' };
  n1 = gui('ketoan-01', '  Đi công tác Hà Nội 3 ngày '); await doi();
  kq.xinHopLe = [goi.length - n1, goi[goi.length - 1].url, goi[goi.length - 1].body, ids['tx-xin-kq'].className, ids['tx-xin-kq'].textContent, ids['tx-gui'].disabled, ids['tx-ly-do'].value];
  ok = false; tra = { ok: false, loi: 'Máy "zzz" chưa được cấp trên Box — kiểm tra lại tên máy' };
  gui('zzz', 'đi công tác'); await doi(); ok = true;
  kq.xinLoiBox = [ids['tx-xin-kq'].className, ids['tx-xin-kq'].textContent, ids['tx-gui'].disabled];
  // địa chỉ ?khu=tu-xa&may=...
  const thuDiaChi = s => { search = s; ids['tx-may'].value = ''; ids['khu-x'].className = ''; nut['khu-x'] && (nut['khu-x'].attrs = {});
    const r = chay('khoiDongTuXa()'); return [r, ids['tx-may'].value, ids['khu-x'].className, ids['ht-may'].value]; };
  kq.diaChi = {
    day_du: thuDiaChi('?khu=tu-xa&may=ketoan-01'),
    chiCoMay: thuDiaChi('?may=ketoan-01'),
    chiCoKhu: thuDiaChi('?khu=tu-xa'),
    khuKhac: thuDiaChi('?khu=khac&may=ketoan-01'),
    tenXau: [thuDiaChi('?khu=tu-xa&may=' + encodeURIComponent('<img src=x onerror=alert(1)>')), thuDiaChi('?khu=tu-xa&may=KeToan'), thuDiaChi('?khu=tu-xa&may=' + 'a'.repeat(33))],
  };
  search = '?khu=tu-xa&may=ketoan-01'; ids['ht-may'].value = '';
  kq.hoTroKhongBiDien = [chay('dienSanTuDiaChi()'), ids['ht-may'].value];
  search = '?may=ketoan-01';
  kq.hoTroCu = [chay('dienSanTuDiaChi()'), ids['ht-may'].value];
  kq.tenKhu = chay('TEN_KHU');
  // #tx-ma-kich-hoat: trạng thái API + hiện mã 1 lần + nút Ẩn mã + xóa khi rời khu
  dl = DL([], [{ may: 'ngoai-01', nguoi: 'an', ly_do: 'Ở xa', luc: 1700000000 }], { netbird_api_san_sang: false });
  await chay("taiTuXa(true)");
  const maChua = [ids['tx-ma-kich-hoat'].className, ids['tx-ma-kich-hoat'].textContent.includes('chưa cấu hình')];
  dl = DL([], [{ may: 'ngoai-01', nguoi: 'an', ly_do: 'Ở xa', luc: 1700000000 }], { netbird_api_san_sang: true });
  await chay("taiTuXa(true)");
  const maSanSang = [ids['tx-ma-kich-hoat'].className, ids['tx-ma-kich-hoat'].textContent.includes('NetBird API đã sẵn sàng')];
  tra = { ok: true, id: 'm1', thong_bao: 'Đã tạo mã kích hoạt', ma_kich_hoat: 'NB_CODE_12345678', box_ip_vpn: '100.92.1.5' };
  ids['tx-bang-xin'].children[0].children[4].children[0].children[1].ls.click(); await doi();
  const maHien = [ids['tx-ma-kich-hoat'].className, ids['tx-ma-kich-hoat'].textContent];
  const nutAn = ids['tx-ma-kich-hoat'].children.find(c => c.tag === 'button');
  nutAn.ls.click();
  const maSauAn = [ids['tx-ma-kich-hoat'].className, ids['tx-ma-kich-hoat'].textContent.includes('NB_CODE_12345678')];
  ids['tx-bang-xin'].children[0].children[4].children[0].children[1].ls.click(); await doi();
  const maTruocRoi = ids['tx-ma-kich-hoat'].textContent.includes('NB_CODE_12345678');
  chay("khiChonKhuTuXa('khu-h')");
  await chay("veMaKichHoat(TX.du_lieu)");
  const maSauRoi = ids['tx-ma-kich-hoat'].textContent.includes('NB_CODE_12345678');
  kq.maKichHoat = { maChua, maSanSang, maHien, maSauAn, maTruocRoi, maSauRoi };
  console.log(JSON.stringify(kq));
})().catch(e => { console.error(e); process.exit(1); });
"""

    @classmethod
    def setUpClass(cls):
        r = subprocess.run([NODE, "-e", cls.HARNESS, JS, JS_TU_XA], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        cls.kq = json.loads(r.stdout)

    def test_con_lai_ten_may_va_nhan(self):
        k = self.kq
        self.assertEqual(k["conLai"], ["Không hạn", "Đã quá hạn", "Còn dưới 1 ngày", "Còn 14 ngày", "—", "—"])
        self.assertEqual(k["tenHopLe"], [True, True, False, False, False, False, False, False, False, True])
        self.assertEqual(k["nhan"], ["Đang trực tuyến", "Sẵn sàng (chưa có lưu lượng)", "Ngoại tuyến", "Chưa thấy trong mạng NetBird",
                                     "Chưa rõ (Box chưa nối NetBird)", "Chưa rõ"])

    def test_chi_quan_ly_ky_thuat_tai_trang_thai(self):
        self.assertEqual(self.kq["nhanVienGoi"], 0)
        self.assertEqual(self.kq["url"], "/quy-trinh/webhook/onebee-tu-xa-trang-thai")
        self.assertEqual(self.kq["tenKhu"][-1], "khu-x")

    def test_bang_may_cong_tac_va_may_dang_xin(self):
        k = self.kq
        self.assertEqual(k["may"][0], ["ketoan-01", "100.92.1.7", "Đang trực tuyến", "Còn 14 ngày", "binh"])
        self.assertEqual(k["may"][1][2:4], ["Ngoại tuyến", "Không hạn"])
        self.assertEqual(k["may"][2][2:4], ["Chưa thấy trong mạng NetBird", "Đã quá hạn"])
        self.assertEqual(k["thaoTacMay"], "7 ngày|14 ngày|30 ngày|Gia hạn|Khóa từ xa ngay")
        self.assertEqual(k["xin"], [["ban-hang-03", "an", "Đi công tác Hà Nội", True, "7 ngày|14 ngày|30 ngày|Duyệt||Từ chối"]])
        self.assertTrue(k["capNhat"])
        self.assertEqual(k["canhBao"], [True, True])

    def test_gia_han_mac_dinh_14_doi_duoc_sang_30(self):
        k = self.kq
        self.assertEqual(k["chonNgay"], [["7", "14", "30"], "14"])
        url = "/quy-trinh/webhook/onebee-tu-xa-quyet-dinh"
        self.assertEqual(k["giaHan"], [{"url": url, "body": {"may": "ketoan-01", "quyet_dinh": "DUYET", "ngay": 14}},
                                       {"url": url, "body": {"may": "ketoan-01", "quyet_dinh": "DUYET", "ngay": 30}}])
        self.assertEqual(k["thongBaoGiaHan"], ["Đã duyệt máy ketoan-01 qua NetBird.", "thong-bao"])

    def test_khoa_ngay_xac_nhan_ngay_trong_trang_khong_dung_confirm(self):
        k = self.kq
        self.assertEqual(k["hoiKhoa"]["gui"], 0)                       # bấm lần đầu chỉ hỏi lại
        self.assertIn("Khóa máy ketoan-01 ngay?", k["hoiKhoa"]["chu"])
        self.assertTrue(k["hoiKhoa"]["chu"].endswith("Khóa ngay|Giữ lại"))
        self.assertEqual(k["giuLai"], "7 ngày|14 ngày|30 ngày|Gia hạn|Khóa từ xa ngay")
        self.assertEqual(k["khoa"], [{"may": "ketoan-01", "quyet_dinh": "THU_HOI"}])
        self.assertEqual(k["sauKhoa"], "7 ngày|14 ngày|30 ngày|Gia hạn|Khóa từ xa ngay")
        for cam in ("alert(", "confirm(", "prompt("):
            self.assertNotIn(cam, doc(JS_TU_XA))

    def test_duyet_va_tu_choi_may_dang_xin(self):
        url = "/quy-trinh/webhook/onebee-tu-xa-quyet-dinh"
        self.assertEqual(self.kq["xinQuyetDinh"], [{"may": "ban-hang-03", "quyet_dinh": "DUYET", "ngay": 14},
                                                   {"may": "ban-hang-03", "quyet_dinh": "TU_CHOI", "ly_do": "Chưa có lệnh công tác"}])
        self.assertEqual(self.kq["loiBox"], ["Không tìm thấy đúng MỘT thiết bị tên ketoan-01 trong mạng NetBird", "thong-bao loi"])
        self.assertTrue(url)

    def test_khong_mat_chu_dang_go_va_canh_bao_thieu_du_lieu(self):
        k = self.kq
        self.assertTrue(k["boQuaKhiGo"])
        self.assertEqual(k["chuaCoSoLieu"], [False, True, [["Chưa có máy nào đang làm việc từ xa."]], [["Chưa có máy nào xin làm việc từ xa."]]])
        self.assertEqual(k["netbirdNgat"], [True, False])

    def test_form_xin_kiem_ten_ly_do_va_gui_dung_diem_nhan(self):
        k = self.kq
        self.assertEqual(k["xinSaiTen"], [0, "thong-bao loi", True])
        self.assertEqual(k["xinLyDoNgan"], [0, "thong-bao loi"])
        so_goi, url, than, lop, chu, tat, ly_do = k["xinHopLe"]
        self.assertEqual((so_goi, url), (1, "/tu-xa/webhook/onebee-tu-xa-xin"))
        self.assertEqual(than, {"may": "ketoan-01", "ly_do": "Đi công tác Hà Nội 3 ngày"})
        self.assertEqual((lop, tat, ly_do), ("thong-bao", False, ""))
        self.assertIn("chờ quản lý duyệt", chu)
        self.assertEqual(k["xinLoiBox"], ["thong-bao loi", 'Máy "zzz" chưa được cấp trên Box — kiểm tra lại tên máy', False])

    def test_tham_so_khu_tu_xa_mo_dung_khu_va_dien_ten_may(self):
        d = self.kq["diaChi"]
        self.assertEqual(d["day_du"], [True, "ketoan-01", "khu hien", ""])
        self.assertEqual(d["chiCoMay"], [False, "", "", ""])             # không có khu=tu-xa thì để nguyên (menu hỗ trợ xử lý ?may=)
        self.assertEqual(d["chiCoKhu"], [True, "", "khu hien", ""])
        self.assertEqual(d["khuKhac"], [False, "", "", ""])
        for x in d["tenXau"]:                                            # sai dạng tên máy: vẫn mở khu nhưng KHÔNG điền
            self.assertEqual(x[:3], [True, "", "khu hien"])
        self.assertEqual(self.kq["hoTroKhongBiDien"], [False, ""])       # ?khu=… không điền biểu mẫu hỗ trợ
        self.assertEqual(self.kq["hoTroCu"], [True, "ketoan-01"])        # liên kết hỗ trợ cũ ?may=… vẫn như trước

    def test_ma_kich_hoat_api_san_sang_va_an_ma(self):
        m = self.kq["maKichHoat"]
        self.assertEqual(m["maChua"], ["phu", True])
        self.assertEqual(m["maSanSang"], ["phu", True])
        self.assertEqual(m["maHien"][0], "thong-bao")
        self.assertIn("NB_CODE_12345678", m["maHien"][1])
        self.assertIn("100.92.1.5", m["maHien"][1])
        self.assertIn("Ẩn mã", m["maHien"][1])
        self.assertEqual(m["maSauAn"], ["phu", False])
        self.assertEqual((m["maTruocRoi"], m["maSauRoi"]), (True, False))


class BoCaiVaNoiTrang(unittest.TestCase):
    def test_thu_muc_trang_duoc_tao_truoc_khi_sinh_trang(self):
        with open(os.path.join(STACK, "tasks/main.yml"), encoding="utf-8") as f:
            viec = yaml.safe_load(f)
        vi_tri_thu_muc = vi_tri_trang = None
        for i, t in enumerate(viec):
            noi_dung = json.dumps(t, ensure_ascii=False)
            if "portal/site/so-dieu-hanh" in noi_dung and "ansible.builtin.file" in t and vi_tri_thu_muc is None:
                vi_tri_thu_muc = i
            if "so-dieu-hanh.html.j2" in noi_dung and vi_tri_trang is None:
                vi_tri_trang = i
        self.assertIsNotNone(vi_tri_thu_muc, "chưa có việc tạo thư mục portal/site/so-dieu-hanh")
        self.assertIsNotNone(vi_tri_trang, "chưa có việc sinh trang so-dieu-hanh")
        self.assertLessEqual(vi_tri_thu_muc, vi_tri_trang)
        noi_dung = json.dumps(viec, ensure_ascii=False)
        for tep in ("so-dieu-hanh.css", "so-dieu-hanh.js", "portal/site/so-dieu-hanh/index.html"):
            self.assertIn(tep, noi_dung)

    def test_trang_chu_tro_toi_ung_dung_thay_bieu_mau_cu(self):
        h = render(os.path.join(STACK, "templates/index.html.j2"), onebee_box_ten_mdns="onebee", onebee_https_hieu_luc=True)
        self.assertIn('href="/so-dieu-hanh/"', h)
        self.assertIn("Sổ điều hành", h)
        self.assertNotIn("form/onebee-ho-tro", h)
        self.assertNotIn("form/onebee-don-hang", h)

    def test_trang_chu_o_che_do_http_khong_dan_toi_tuyen_khong_co(self):
        h = render(os.path.join(STACK, "templates/index.html.j2"), onebee_box_ten_mdns="onebee", onebee_https_hieu_luc=False)
        self.assertNotIn('href="/so-dieu-hanh/"', h)
        self.assertIn("HTTPS", h)

    def test_menu_bao_can_ho_tro_mo_ung_dung_tren_ten_box(self):
        with open(MUC_MENU, encoding="utf-8") as f:
            viec = yaml.safe_load(f)
        conf = next(t for t in viec if t.get("name", "").startswith("Ghi địa chỉ"))
        noi_dung = conf["ansible.builtin.copy"]["content"]
        self.assertIn("HO_TRO_URL=https://{{ onebee_may_tram.BOX_TEN }}/so-dieu-hanh/", noi_dung)
        self.assertNotIn("5678", noi_dung)
        self.assertNotIn("form/", noi_dung)
        dieu_kien = json.dumps(conf["when"])
        self.assertIn("BOX_TEN", dieu_kien)
        self.assertIn("BOX_HTTPS", dieu_kien)


class TuyenCaddy(unittest.TestCase):
    """Không cần Caddy thật (bài có Caddy thật ở test_onebee_caddy_sso.py): kiểm văn bản Caddyfile sinh ra."""

    def caddyfile(self, **them):
        return render(os.path.join(STACK, "templates/Caddyfile.j2"), onebee_box_ports={"portal": 80,
                                                                                         "rest_server": 8000, "uptime_kuma": 3001}, **them)

    def khoi(self, nd, mo_dau):
        i = nd.index(mo_dau)
        sau = nd[i:]
        return sau[:sau.index("\n\t}\n") + 4] if "\n\t}\n" in sau else sau

    def test_co_sso_trang_nam_sau_forward_auth(self):
        nd = self.caddyfile()
        k = self.khoi(nd, "@so_dieu_hanh path /so-dieu-hanh /so-dieu-hanh/*\n\thandle @so_dieu_hanh {")
        self.assertIn("import onebee_sso", k)
        self.assertLess(k.index("import onebee_sso"), k.index("file_server"))
        self.assertIn("root * /srv\n", k)
        for tieu_de in ("Content-Security-Policy", "default-src 'none'", "script-src 'self'", "style-src 'self'", "connect-src 'self'",
                        "form-action 'none'", "frame-ancestors 'none'", "base-uri 'none'", "Cache-Control", "X-Content-Type-Options nosniff"):
            self.assertIn(tieu_de, k, tieu_de)
        self.assertNotIn("unsafe-inline", k)
        self.assertNotIn("unsafe-eval", k)

    def test_vao_bang_ip_chuyen_sang_ten_box(self):
        nd = self.caddyfile()
        khoi_ip = nd[nd.index("https://192.168.1.10:443 {"):nd.index("https://box.anphu.onebee.internal:443 {")]
        self.assertIn("@so_dieu_hanh path /so-dieu-hanh /so-dieu-hanh/*", khoi_ip)
        self.assertIn("redir https://box.anphu.onebee.internal{uri} 308", khoi_ip)

    def test_sso_tam_tat_tra_503(self):
        nd = self.caddyfile(onebee_sso_hieu_luc=False)
        k = self.khoi(nd, "@so_dieu_hanh path /so-dieu-hanh /so-dieu-hanh/*\n\thandle @so_dieu_hanh {")
        self.assertIn("respond", k)
        self.assertIn("503", k)
        self.assertNotIn("file_server", k)

    def test_xin_tu_xa_mot_diem_nhan_sau_forward_auth(self):
        nd = self.caddyfile()
        k = self.khoi(nd, "@tu_xa_xin path /tu-xa/webhook/onebee-tu-xa-xin\n\thandle @tu_xa_xin {")
        self.assertIn("import onebee_sso", k)
        self.assertLess(k.index("import onebee_sso"), k.index("reverse_proxy quy-trinh:1880"))
        self.assertIn("max_size 16KB", k)
        self.assertIn("uri strip_prefix /tu-xa", k)
        self.assertEqual(re.findall(r"^\t@\w+ path (/tu-xa/\S*)$", nd, re.M), ["/tu-xa/webhook/onebee-tu-xa-xin"])   # chỉ một điểm nhận
        # duyệt, từ chối, khóa, xem trạng thái đi tuyến /quy-trinh/ (Authelia hai lớp quan_ly/ky_thuat), không có đường tắt dưới /tu-xa/
        self.assertNotIn("/tu-xa/webhook/onebee-tu-xa-quyet-dinh", nd)
        self.assertNotIn("/tu-xa/webhook/onebee-tu-xa-trang-thai", nd)

    def test_sso_tam_tat_xin_tu_xa_tra_503(self):
        nd = self.caddyfile(onebee_sso_hieu_luc=False)
        self.assertNotIn("@tu_xa_xin", nd)
        self.assertIn("@tuyen_loi path /api/* /files/* /ai/* /quy-trinh/* /tu-xa/*", nd)

    def test_che_do_http_khong_co_ung_dung(self):
        nd = self.caddyfile(onebee_https_hieu_luc=False)
        self.assertIn("@so_dieu_hanh path /so-dieu-hanh /so-dieu-hanh/*\n\trespond @so_dieu_hanh 404", nd)
        self.assertLess(nd.index("respond @so_dieu_hanh 404"), nd.index("file_server"))


class LuatAuthelia(unittest.TestCase):
    def test_luat_cho_trang(self):
        with tempfile.TemporaryDirectory():
            cfg = yaml.safe_load(render(os.path.join(ROLES, "box-dinh-danh/templates/configuration.yml.j2")))
        # Luật riêng của trang Quản trị đơn vị kiểm ở test_onebee_dinh_danh (theo thứ tự luật)
        luat = [r for r in cfg["access_control"]["rules"]
                if any("so-dieu-hanh" in x and "quan-tri" not in x for x in r.get("resources", []))]
        self.assertEqual(len(luat), 2)
        theo_nhom = {tuple(r["subject"]): r["policy"] for r in luat}
        self.assertEqual(theo_nhom, {("group:ky_thuat", "group:quan_ly", "group:thu_kho", "group:ke_toan"): "two_factor",
                                     ("group:nhan_vien",): "one_factor"})
        for r in luat:
            self.assertEqual(r["domain"], "box.anphu.onebee.internal")
            for duong in ("/so-dieu-hanh/", "/so-dieu-hanh", "/so-dieu-hanh/so-dieu-hanh.js",
                          "/so-dieu-hanh/so-dieu-hanh-kho.js", "/so-dieu-hanh/?may=ketoan-01"):
                self.assertTrue(any(re.search(x, duong) for x in r["resources"]), duong)
            for duong in ("/so-dieu-hanh-gia/", "/x/so-dieu-hanh/", "/so-dieu-hanhx"):
                self.assertFalse(any(re.search(x, duong) for x in r["resources"]), duong)

    def test_luat_xin_tu_xa_moi_nhom_dang_nhap_duoc_chi_dung_mot_duong_dan(self):
        cfg = yaml.safe_load(render(os.path.join(ROLES, "box-dinh-danh/templates/configuration.yml.j2")))
        luat = [r for r in cfg["access_control"]["rules"] if any("tu-xa" in x for x in r.get("resources", []))]
        theo_nhom = {tuple(r["subject"]): r["policy"] for r in luat}
        self.assertEqual(theo_nhom, {("group:ky_thuat", "group:quan_ly", "group:thu_kho", "group:ke_toan"): "two_factor",
                                     ("group:nhan_vien",): "one_factor"})
        for r in luat:
            self.assertEqual(r["domain"], "box.anphu.onebee.internal")
            for duong in ("/tu-xa/webhook/onebee-tu-xa-xin", "/tu-xa/webhook/onebee-tu-xa-xin?x=1"):
                self.assertTrue(any(re.search(x, duong) for x in r["resources"]), duong)
            for duong in ("/tu-xa/webhook/onebee-tu-xa-quyet-dinh", "/tu-xa/webhook/onebee-tu-xa-xin2", "/tu-xa/webhook/onebee-duyet-may",
                          "/tu-xa/", "/x/tu-xa/webhook/onebee-tu-xa-xin"):
                self.assertFalse(any(re.search(x, duong) for x in r["resources"]), duong)
        # duyệt và xem trạng thái vẫn nằm dưới luật /quy-trinh/ hai lớp của quan_ly/ky_thuat
        quy_trinh = [r for r in cfg["access_control"]["rules"] if any("quy-trinh" in x for x in r.get("resources", []))]
        self.assertEqual([(r["subject"], r["policy"]) for r in quy_trinh], [(["group:ky_thuat", "group:quan_ly"], "two_factor")])
        for duong in ("/quy-trinh/webhook/onebee-tu-xa-quyet-dinh", "/quy-trinh/webhook/onebee-tu-xa-trang-thai"):
            self.assertTrue(any(re.search(x, duong) for x in quy_trinh[0]["resources"]), duong)


if __name__ == "__main__":
    unittest.main()
