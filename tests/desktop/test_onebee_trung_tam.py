#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm thử phần logic của Trung tâm OneBee (onebee-trung-tam): đọc cẩm nang phím tắt, đọc thông tin đơn vị, dấu "đã xem"
của lần đăng nhập đầu, 7 ô của trang Bắt đầu, tham số dòng lệnh, đọc kết quả tự kiểm tra máy, trạng thái và nút của trang Làm việc từ xa. Phần logic không cần GTK nên test chạy được cả trên máy
không có màn hình (macOS, CI lint); giao diện thật được kiểm trong container Linux Mint.
Chạy: python3 -m unittest tests/desktop/test_onebee_trung_tam.py"""
import importlib.machinery
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
TRUNG_TAM = os.path.join(HERE, "../../desktop/ansible/roles/trung-tam/files/onebee-trung-tam")
CAM_NANG = os.path.join(HERE, "../../desktop/ansible/roles/theme/files/onebee-cam-nang.json")
TEP_CHIA_SE = "/usr/share/applications/onebee-chia-se-noi-bo.desktop"


def nap_trung_tam():
    spec = importlib.util.spec_from_loader("onebee_trung_tam", importlib.machinery.SourceFileLoader("onebee_trung_tam", TRUNG_TAM))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class TrungTamOneBee(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tt = nap_trung_tam()

    def setUp(self):
        self.tam = tempfile.TemporaryDirectory()
        self.addCleanup(self.tam.cleanup)

    def ghi(self, ten, noi_dung):
        duong_dan = os.path.join(self.tam.name, ten)
        with open(duong_dan, "w", encoding="utf-8") as f:
            f.write(noi_dung)
        return duong_dan

    def test_nap_duoc_khong_can_gtk(self):
        # sys.modules["gi"] = None: mọi lệnh `import gi` sẽ lỗi ImportError
        with mock.patch.dict(sys.modules, {"gi": None}):
            m = nap_trung_tam()
            self.assertIsNone(sys.modules["gi"], "nạp module không được import gi")
        self.assertEqual([ma for ma, _ in m.TRANG], ["bat-dau", "tu-xa", "lay-lai", "phim-tat", "kiem-tra", "tro-giup"])

    def test_nhom_phim_tat_dung_thu_tu_va_du_muc(self):
        cam_nang = self.tt.doc_cam_nang(CAM_NANG)
        self.assertIsNotNone(cam_nang, "phải đọc được cẩm nang thật")
        nhom = self.tt.nhom_phim_tat(cam_nang)
        self.assertEqual([(n["ma"], n["ten"]) for n in nhom], [
            ("go-tieng-viet", "Gõ tiếng Việt"),
            ("man-hinh", "Màn hình và cửa sổ"),
            ("chup", "Chụp màn hình"),
            ("soan-thao", "Soạn thảo"),
        ])
        with open(CAM_NANG, encoding="utf-8") as f:
            so_muc = len(json.load(f)["phim_tat"])
        self.assertEqual(sum(len(n["muc"]) for n in nhom), so_muc)
        for n in nhom:
            for muc in n["muc"]:
                self.assertEqual(muc["nhom"], n["ma"], f"{muc['ma']} nằm sai nhóm")

    def test_cam_nang_thieu_hoac_hong_thi_rong(self):
        self.assertIsNone(self.tt.doc_cam_nang(os.path.join(self.tam.name, "khong-co.json")))
        self.assertIsNone(self.tt.doc_cam_nang(self.ghi("hong.json", "abc")))
        self.assertEqual(self.tt.nhom_phim_tat(None), [])

    def test_lan_dau_chi_hien_mot_lan(self):
        thu_muc = os.path.join(self.tam.name, "cau-hinh")
        self.assertTrue(self.tt.can_hien_lan_dau(thu_muc))
        self.tt.danh_dau_da_xem(thu_muc)
        self.assertFalse(self.tt.can_hien_lan_dau(thu_muc))
        self.assertTrue(os.path.isfile(os.path.join(thu_muc, "onebee", "trung-tam-da-xem")))
        # Đánh dấu lần hai không lỗi, vẫn là đã xem
        self.tt.danh_dau_da_xem(thu_muc)
        self.assertFalse(self.tt.can_hien_lan_dau(thu_muc))

    def test_sau_o_bat_dau(self):
        tep_da_hoi = []

        def co_tep(duong_dan):
            tep_da_hoi.append(duong_dan)
            return duong_dan != TEP_CHIA_SE

        o = self.tt.cac_o_bat_dau(lambda lenh: True, co_tep)
        self.assertEqual([x["ma"] for x in o],
                         ["soan-van-ban", "bang-tinh", "thu-muc-cua-toi", "thu-muc-chung", "tro-ly-ai", "lam-viec-tu-xa", "can-giup-do"])
        self.assertIn(TEP_CHIA_SE, tep_da_hoi)
        theo_ma = {x["ma"]: x for x in o}
        self.assertFalse(theo_ma["thu-muc-chung"]["co_san"])
        self.assertIn("chưa nối OneBee Box", theo_ma["thu-muc-chung"]["ly_do"])
        for ma, x in theo_ma.items():
            self.assertTrue(x["ten"] and x["mo_ta"] and x["bieu_tuong"], f"{ma} thiếu tên, mô tả hoặc biểu tượng")
            if ma != "thu-muc-chung":
                self.assertTrue(x["co_san"], f"{ma} phải có sẵn khi đủ lệnh")
        self.assertEqual(theo_ma["soan-van-ban"]["lenh"], ["libreoffice", "--writer"])
        self.assertEqual(theo_ma["bang-tinh"]["lenh"], ["libreoffice", "--calc"])
        self.assertEqual(theo_ma["thu-muc-chung"]["lenh"], ["gtk-launch", "onebee-chia-se-noi-bo"])
        self.assertEqual(theo_ma["tro-ly-ai"]["lenh"], ["onebee-mo-tro-ly-ai"])
        self.assertEqual(theo_ma["thu-muc-cua-toi"]["lenh"][0], "xdg-open")
        self.assertEqual(theo_ma["can-giup-do"]["trang"], "tro-giup")
        self.assertEqual(theo_ma["lam-viec-tu-xa"]["trang"], "tu-xa")
        self.assertIn("tu-xa", [ma for ma, _ in self.tt.TRANG], "ô lối tắt phải trỏ tới một trang có thật")

        # Thiếu lệnh: ô cần lệnh đó không có sẵn và nêu lý do; ô "luôn có" vẫn có sẵn
        thieu = {x["ma"]: x for x in self.tt.cac_o_bat_dau(lambda lenh: False, lambda duong_dan: True)}
        for ma in ("soan-van-ban", "bang-tinh", "tro-ly-ai"):
            self.assertFalse(thieu[ma]["co_san"], ma)
            self.assertTrue(thieu[ma]["ly_do"], ma)
        for ma in ("thu-muc-cua-toi", "thu-muc-chung", "lam-viec-tu-xa", "can-giup-do"):
            self.assertTrue(thieu[ma]["co_san"], ma)

    def test_doc_don_vi(self):
        so = "0777 794 089"
        self.assertEqual(self.tt.doc_don_vi(self.ghi("don-vi.json", json.dumps({"dien_thoai_ho_tro": so}))), so)
        self.assertEqual(self.tt.doc_don_vi(os.path.join(self.tam.name, "khong-co.json")), "")
        self.assertEqual(self.tt.doc_don_vi(self.ghi("hong.json", "abc")), "")
        self.assertEqual(self.tt.doc_don_vi(self.ghi("so.json", json.dumps({"dien_thoai_ho_tro": 777794089}))), "")
        self.assertEqual(self.tt.doc_don_vi(self.ghi("mang.json", json.dumps(["0777 794 089"]))), "")

    def test_tham_so(self):
        lan_dau = self.tt.doc_tham_so(["--lan-dau"])
        self.assertEqual(lan_dau.che_do, "lan-dau")
        trang = self.tt.doc_tham_so(["--trang", "phim-tat"])
        self.assertEqual((trang.che_do, trang.trang), ("binh-thuong", "phim-tat"))
        self.assertEqual(self.tt.doc_tham_so(["--tu-kiem"]).che_do, "tu-kiem")
        mac_dinh = self.tt.doc_tham_so([])
        self.assertEqual((mac_dinh.che_do, mac_dinh.trang), ("binh-thuong", "bat-dau"))
        with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as loi:
                self.tt.doc_tham_so(["--trang", "khong-co-trang-nay"])
        self.assertEqual(loi.exception.code, 64)
        self.assertEqual(self.tt.doc_tham_so(["--trang", "kiem-tra"]).trang, "kiem-tra")
        self.assertEqual(self.tt.doc_tham_so(["--trang", "tu-xa"]).trang, "tu-xa")

    def test_doc_ket_qua_chan_doan(self):
        mau = json.dumps({
            "phien_ban": 1, "thoi_diem": "2026-11-13T09:00:00+07:00", "may": "ketoan-01", "ket_luan": "loi",
            "dem": {"ok": 1, "canh_bao": 0, "loi": 1},
            "muc": [
                {"nhom": "Mạng", "ten": "Cổng mạng (router)", "trang_thai": "ok", "chi_tiet": "Router 192.168.1.1 trả lời sau 0.5 ms", "goi_y": ""},
                {"nhom": "Mạng", "ten": "OneBee Box", "trang_thai": "loi", "chi_tiet": "Box 192.168.1.10 không trả lời",
                 "goi_y": "Kiểm tra Box có điện"},
            ],
        }, ensure_ascii=False)
        ket_luan, muc = self.tt.doc_ket_qua_chan_doan(mau)
        self.assertEqual(ket_luan, "loi")
        self.assertEqual([m["trang_thai"] for m in muc], ["ok", "loi"])
        self.assertEqual(muc[1]["ten"], "OneBee Box")
        self.assertEqual(muc[1]["goi_y"], "Kiểm tra Box có điện")
        for rac in ("", "abc", "[]", "null", '{"ket_luan": "ok"}', '{"ket_luan": "la", "muc": []}', '{"ket_luan": "ok", "muc": "x"}'):
            self.assertEqual(self.tt.doc_ket_qua_chan_doan(rac), (None, []), rac)
        self.assertEqual(self.tt.doc_ket_qua_chan_doan(None), (None, []))
        # Mục hỏng (không phải dict, thiếu tên, trạng thái lạ) bị bỏ, mục tốt còn lại
        lan = json.dumps({"ket_luan": "ok", "muc": [1, {"ten": "A"}, {"ten": "B", "trang_thai": "la"},
                                                      {"ten": "C", "trang_thai": "ok", "chi_tiet": "tốt"}]})
        self.assertEqual([m["ten"] for m in self.tt.doc_ket_qua_chan_doan(lan)[1]], ["C"])

    def test_tom_tat_loi_chi_gom_muc_khong_dat(self):
        muc = [
            {"ten": "Cổng mạng (router)", "trang_thai": "ok", "chi_tiet": "Router trả lời", "goi_y": ""},
            {"ten": "OneBee Box", "trang_thai": "loi", "chi_tiet": "Box không trả lời", "goi_y": "x"},
            {"ten": "Ổ chứa /home", "trang_thai": "canh_bao", "chi_tiet": "Đã dùng 85%", "goi_y": ""},
        ]
        self.assertEqual(self.tt.tom_tat_loi(muc), "Tự kiểm tra máy: OneBee Box: Box không trả lời; Ổ chứa /home: Đã dùng 85%")
        self.assertEqual(self.tt.tom_tat_loi([muc[0]]), "Tự kiểm tra máy: mọi mục đạt")
        self.assertEqual(self.tt.tom_tat_loi([]), "Tự kiểm tra máy: mọi mục đạt")
        dai = [{"ten": f"Mục {i}", "trang_thai": "loi", "chi_tiet": "rất dài " * 20, "goi_y": ""} for i in range(20)]
        tom_tat = self.tt.tom_tat_loi(dai)
        self.assertLessEqual(len(tom_tat), 600)
        self.assertTrue(tom_tat.startswith("Tự kiểm tra máy: Mục 0: "))

    def test_kiem_tra_may_khi_khong_chay_duoc_lenh(self):
        with mock.patch.object(self.tt.subprocess, "run", side_effect=FileNotFoundError("onebee-chan-doan")):
            self.assertEqual(self.tt.kiem_tra_may(), (None, []))
        with mock.patch.object(self.tt.subprocess, "run", return_value=mock.Mock(stdout="không phải JSON")):
            self.assertEqual(self.tt.kiem_tra_may(), (None, []))
        mau = json.dumps({"ket_luan": "ok", "muc": [{"ten": "A", "trang_thai": "ok", "chi_tiet": "tốt"}]})
        with mock.patch.object(self.tt.subprocess, "run", return_value=mock.Mock(stdout=mau)) as chay:
            ket_luan, muc = self.tt.kiem_tra_may()
        self.assertEqual((ket_luan, len(muc)), ("ok", 1))
        self.assertEqual(chay.call_args.args[0], ["onebee-chan-doan", "--json"])

    # ---- Trang Làm việc từ xa ----

    def ghi_trang_thai(self, noi_dung):
        return self.ghi("tu-xa-trang-thai.json", noi_dung if isinstance(noi_dung, str) else json.dumps(noi_dung))

    def test_doc_trang_thai_tu_tep(self):
        tep = self.ghi_trang_thai({"duong": "vpn", "het_han": 1796000000, "netbird_ip": "100.64.0.7", "cap_nhat_luc": 1795900000})
        khong_hoi = mock.Mock(side_effect=AssertionError("có tệp hợp lệ thì không được hỏi lệnh"))
        self.assertEqual(self.tt.doc_trang_thai_tu_xa(tep, khong_hoi),
                         {"duong": "vpn", "het_han": 1796000000, "netbird_ip": "100.64.0.7"})
        for duong in ("lan", "chua_noi"):
            tep = self.ghi_trang_thai({"duong": duong, "het_han": 0, "netbird_ip": "", "cap_nhat_luc": 1})
            self.assertEqual(self.tt.doc_trang_thai_tu_xa(tep, khong_hoi)["duong"], duong)

    def test_trang_thai_thieu_hoac_hong_thi_hoi_du_phong_khong_van_loi(self):
        co_dinh = {"mạng văn phòng": "lan", "từ xa qua VPN": "vpn", "chưa nối Box": "chua_noi"}
        thieu = os.path.join(self.tam.name, "khong-co.json")
        for tieu_de, tep in (("thiếu tệp", thieu), ("JSON hỏng", self.ghi_trang_thai("rác {")),
                             ("không phải dict", self.ghi_trang_thai("[1, 2]")),
                             ("đường lạ", self.ghi_trang_thai({"duong": "bay-len-troi"})),
                             ("đường sai kiểu", self.ghi_trang_thai({"duong": ["lan"]})),
                             ("rỗng", self.ghi_trang_thai(""))):
            for xem, duong in co_dinh.items():
                tt = self.tt.doc_trang_thai_tu_xa(tep, lambda xem=xem: xem)
                self.assertEqual(tt, {"duong": duong, "het_han": 0, "netbird_ip": ""}, f"{tieu_de} / {xem}")
        # Hỏi dự phòng cũng thất bại (không có lệnh, đầu ra lạ, hỏng hẳn) → không rõ, không ném lỗi
        for xem in (lambda: None, lambda: "gì đó lạ", lambda: "", mock.Mock(side_effect=OSError("hỏng"))):
            self.assertEqual(self.tt.doc_trang_thai_tu_xa(thieu, xem)["duong"], "khong_ro")

    def test_truong_het_han_va_ip_sai_kieu_thi_dung_gia_tri_an_toan(self):
        for het_han in ("sớm", -5, 0, 1.5, True, None, [3]):
            tep = self.ghi_trang_thai({"duong": "vpn", "het_han": het_han, "netbird_ip": 12345})
            tt = self.tt.doc_trang_thai_tu_xa(tep, lambda: None)
            self.assertEqual((tt["duong"], tt["het_han"], tt["netbird_ip"]), ("vpn", 0, ""), repr(het_han))

    def test_xem_duong_du_phong_chay_lenh_va_chiu_loi(self):
        with mock.patch.object(self.tt.subprocess, "run", return_value=mock.Mock(stdout="mạng văn phòng\n", returncode=0)) as chay:
            self.assertEqual(self.tt.xem_duong_du_phong(), "mạng văn phòng")
        self.assertEqual(chay.call_args.args[0], ["onebee-chon-duong-box", "--xem"])
        self.assertIsNotNone(chay.call_args.kwargs.get("timeout"))
        with mock.patch.object(self.tt.subprocess, "run", return_value=mock.Mock(stdout="x", returncode=64)):
            self.assertIsNone(self.tt.xem_duong_du_phong())
        for loi in (FileNotFoundError("onebee-chon-duong-box"), self.tt.subprocess.TimeoutExpired("x", 10), UnicodeDecodeError("utf-8", b"", 0, 1, "x")):
            with mock.patch.object(self.tt.subprocess, "run", side_effect=loi):
                self.assertIsNone(self.tt.xem_duong_du_phong())

    def test_nhan_trang_thai_tung_truong_hop(self):
        bay_gio = 1795000000
        nhan = self.tt.nhan_trang_thai
        lan = nhan({"duong": "lan", "het_han": 0, "netbird_ip": ""}, True, bay_gio)
        self.assertEqual((lan["trang_thai"], lan["tieu_de"]), ("ok", "Đang kết nối tại văn phòng"))
        tu_xa = nhan({"duong": "vpn", "het_han": bay_gio + 5 * 86400, "netbird_ip": ""}, True, bay_gio)
        self.assertEqual((tu_xa["trang_thai"], tu_xa["tieu_de"]), ("ok", "Đang làm việc từ xa — còn 5 ngày"))
        # làm tròn lên: còn 4 ngày 1 giờ vẫn báo 5 ngày; dưới 1 ngày báo riêng
        self.assertEqual(nhan({"duong": "vpn", "het_han": bay_gio + 4 * 86400 + 3600, "netbird_ip": ""}, True, bay_gio)["tieu_de"],
                         "Đang làm việc từ xa — còn 5 ngày")
        self.assertEqual(nhan({"duong": "vpn", "het_han": bay_gio + 86400, "netbird_ip": ""}, True, bay_gio)["tieu_de"],
                         "Đang làm việc từ xa — còn dưới 1 ngày")
        self.assertEqual(nhan({"duong": "vpn", "het_han": bay_gio + 60, "netbird_ip": ""}, True, bay_gio)["tieu_de"],
                         "Đang làm việc từ xa — còn dưới 1 ngày")
        khong_han = nhan({"duong": "vpn", "het_han": 0, "netbird_ip": ""}, True, bay_gio)
        self.assertEqual((khong_han["trang_thai"], khong_han["tieu_de"]), ("ok", "Đang làm việc từ xa"))
        qua_han = nhan({"duong": "vpn", "het_han": bay_gio - 1, "netbird_ip": ""}, True, bay_gio)
        self.assertEqual((qua_han["trang_thai"], qua_han["tieu_de"]), ("loi", "Lượt làm việc từ xa đã hết hạn"))
        chua_bat = nhan({"duong": "chua_noi", "het_han": 0, "netbird_ip": ""}, True, bay_gio)
        self.assertEqual((chua_bat["trang_thai"], chua_bat["tieu_de"]), ("canh_bao", "Chưa bật làm việc từ xa"))
        for duong, co_box in (("chua_noi", False), ("khong_ro", True), ("khong_ro", False)):
            chua_noi = nhan({"duong": duong, "het_han": 0, "netbird_ip": ""}, co_box, bay_gio)
            self.assertEqual((chua_noi["trang_thai"], chua_noi["tieu_de"]), ("loi", "Chưa nối được OneBee Box"), (duong, co_box))
        for kq in (lan, tu_xa, khong_han, qua_han, chua_bat, chua_noi):
            self.assertTrue(kq["mo_ta"])
            self.assertNotIn("sudo", kq["mo_ta"] + kq["tieu_de"])   # người dùng cuối không phải thấy lệnh Terminal

    def test_url_xin_tu_xa_dung_ma_hoa_va_khong_lo_goc_la(self):
        conf = self.ghi("ho-tro.conf", "# Quản lý bởi OneBee OS\nHO_TRO_URL=https://box.kiem-thu.onebee.internal/so-dieu-hanh/\n")
        may_tram = self.ghi("may-tram.env", "MAY_TRAM=ketoan-01\nBOX_IP=192.168.1.10\n")
        url, loi = self.tt.chuan_bi_xin_tu_xa(conf, may_tram, "ten-host")
        self.assertEqual((url, loi), ("https://box.kiem-thu.onebee.internal/so-dieu-hanh/?khu=tu-xa&may=ketoan-01", ""))
        # Không đọc được may-tram.env (thường chỉ root đọc): dùng hostname, bỏ phần miền, đổi sang chữ thường
        url, _ = self.tt.chuan_bi_xin_tu_xa(conf, os.path.join(self.tam.name, "khong-co.env"), "KeToan-02.lan")
        self.assertTrue(url.endswith("?khu=tu-xa&may=ketoan-02"), url)
        # Gốc đã có query thì nối bằng &
        self.assertEqual(self.tt.dung_dia_chi_xin_tu_xa("https://b/so-dieu-hanh/?a=1", "may-1"), "https://b/so-dieu-hanh/?a=1&khu=tu-xa&may=may-1")

    def test_nut_doi_mat_khau_mo_trang_tai_khoan_tren_ten_box(self):
        conf = self.ghi("ho-tro.conf", "HO_TRO_URL=https://box.kiem-thu.onebee.internal/so-dieu-hanh/\n")
        self.assertEqual(self.tt.dia_chi_doi_mat_khau(conf), "https://box.kiem-thu.onebee.internal/dangnhap/settings/security")
        for noi_dung in ("", "HO_TRO_URL=\n", "HO_TRO_URL=javascript:alert(1)\n"):
            self.assertIsNone(self.tt.dia_chi_doi_mat_khau(self.ghi("hong.conf", noi_dung)), repr(noi_dung))
        self.assertIsNone(self.tt.dia_chi_doi_mat_khau(os.path.join(self.tam.name, "khong-co.conf")))
        with open(TRUNG_TAM, encoding="utf-8") as f:
            ma = f.read()
        self.assertIn('Gtk.Button.new_with_label("Đổi mật khẩu")', ma)
        self.assertIn('chay_lenh(["xdg-open", dia_chi], "Đổi mật khẩu")', ma)
        for y in ("Xem mã xác minh mới nhất", "Old Password", "New Password", "Repeat New Password"):
            self.assertIn(y, self.tt.HUONG_DAN_DOI_MAT_KHAU)
        self.assertNotIn("sudo", self.tt.HUONG_DAN_DOI_MAT_KHAU)

    def test_ten_may_la_bi_tu_choi(self):
        thieu = os.path.join(self.tam.name, "khong-co.env")
        for la in ("may la", "may;rm -rf /", "máy-việt", "-bat-dau-bang-gach", "a" * 33, "", "may&khu=khac", "may%20x", "../etc"):
            self.assertIsNone(self.tt.ten_may_tu_xa(thieu, la), la)
        # MAY_TRAM sai dạng thì rơi về hostname hợp lệ; cả hai sai thì None
        sai = self.ghi("sai.env", "MAY_TRAM=Sai Dang!\n")
        self.assertEqual(self.tt.ten_may_tu_xa(sai, "ketoan-03"), "ketoan-03")
        self.assertIsNone(self.tt.ten_may_tu_xa(sai, "may la"))
        conf = self.ghi("ho-tro.conf", "HO_TRO_URL=https://box.x.onebee.internal/so-dieu-hanh/\n")
        url, loi = self.tt.chuan_bi_xin_tu_xa(conf, sai, "may la;reboot")
        self.assertIsNone(url)
        self.assertIn("tên máy", loi)

    def test_chua_co_ho_tro_url_thi_bao_loi_de_hieu(self):
        may_tram = self.ghi("may-tram.env", "MAY_TRAM=ketoan-01\n")
        for noi_dung in (None, "", "# chỉ chú thích\n", "HO_TRO_URL=\n", "HO_TRO_URL=ftp://box/x\n", "HO_TRO_URL=https://box/a b\n",
                         "HO_TRO_URL=javascript:alert(1)\n", "HO_TRO_URL=https://\n"):
            conf = os.path.join(self.tam.name, "khong-co.conf") if noi_dung is None else self.ghi("ho-tro.conf", noi_dung)
            url, loi = self.tt.chuan_bi_xin_tu_xa(conf, may_tram, "ketoan-01")
            self.assertIsNone(url, repr(noi_dung))
            self.assertIn("chưa nối OneBee Box", loi)
            self.assertIn("báo kỹ thuật OneBee", loi)

    def test_cac_nut_mo_nhanh(self):
        goc = "https://box.kiem-thu.onebee.internal/so-dieu-hanh/"
        nut = {n["ma"]: n for n in self.tt.cac_nut_mo_nhanh(lambda lenh: True, lambda duong_dan: True, goc)}
        self.assertEqual(list(nut), ["thu-muc-phong-ban", "so-dieu-hanh", "tro-ly-ai"])
        self.assertEqual(nut["thu-muc-phong-ban"]["lenh"], ["xdg-open", "/mnt/phongban"])
        self.assertEqual(nut["so-dieu-hanh"]["lenh"], ["xdg-open", goc])
        self.assertEqual(nut["tro-ly-ai"]["lenh"], ["onebee-mo-tro-ly-ai"])
        self.assertTrue(all(n["co_san"] for n in nut.values()))
        thieu = {n["ma"]: n for n in self.tt.cac_nut_mo_nhanh(lambda lenh: False, lambda duong_dan: False, None)}
        for ma, n in thieu.items():
            self.assertFalse(n["co_san"], ma)
            self.assertIn("báo kỹ thuật OneBee", n["ly_do"])

    # ---- Nút Kích hoạt bằng mã ----

    MA = "NB-KHOA-A2C8E62B-38F5-4553"

    def chay_kich_hoat(self, ma, ip, tien_trinh):
        """Chạy kich_hoat_bang_ma với pkexec giả; tien_trinh(argv, noi_dung_tep, quyen_tep) → CompletedProcess hoặc ném lỗi."""
        da_goi = {}

        def pkexec_gia(argv, **kwargs):
            da_goi["argv"], da_goi["kwargs"] = argv, kwargs
            tep = argv[argv.index("--khoa-tep") + 1]
            with open(tep, encoding="utf-8") as f:
                da_goi["noi_dung"] = f.read()
            da_goi["quyen"] = os.stat(tep).st_mode & 0o777
            da_goi["tep"] = tep
            return tien_trinh(argv)

        ket_qua = self.tt.kich_hoat_bang_ma(ma, ip, self.tam.name, chay=pkexec_gia)
        return ket_qua, da_goi

    def test_kich_hoat_khong_dua_ma_vao_argv_va_tep_tam_rieng_tu(self):
        (ok, tb), goi = self.chay_kich_hoat(self.MA, "100.64.0.1", lambda argv: mock.Mock(returncode=0, stdout="", stderr=""))
        self.assertTrue(ok, tb)
        self.assertEqual(goi["argv"][:3], ["pkexec", "/usr/local/bin/onebee-kich-hoat-tu-xa", "--khoa-tep"])   # nhân viên không cần mật khẩu quản trị
        self.assertEqual(goi["argv"][4:], ["--box-tu-xa", "100.64.0.1"])
        self.assertTrue(goi["argv"][3].startswith(self.tam.name + os.sep))
        self.assertNotIn(self.MA, " ".join(goi["argv"]))
        self.assertNotIn(self.MA, tb)
        self.assertEqual(goi["noi_dung"].strip(), self.MA)
        self.assertEqual(goi["quyen"], 0o600)
        self.assertNotIn("shell", goi["kwargs"])
        self.assertFalse(os.path.exists(goi["tep"]), "tệp tạm phải bị xóa sau khi xong")
        self.assertEqual(os.listdir(self.tam.name), [])

    def test_kich_hoat_xoa_tep_tam_khi_huy_loi_hoac_ngoai_le(self):
        ma_thoat_va_cum_tu = {
            126: "Đã hủy",
            127: "đăng nhập trực tiếp trên máy",
        }
        for ma_thoat, cum_tu in ma_thoat_va_cum_tu.items():
            (ok, tb), goi = self.chay_kich_hoat(self.MA, "100.64.0.1", lambda argv, m=ma_thoat: mock.Mock(returncode=m, stdout="", stderr=""))
            self.assertFalse(ok)
            self.assertIn(cum_tu, tb)
            self.assertFalse(os.path.exists(goi["tep"]), ma_thoat)
        # cong-tac lỗi: hiện dòng LỖI: bằng tiếng Việt, che mã nếu lỡ lọt vào, vẫn xóa tệp
        stderr = f"Đang cài...\nLỖI: Không nối được NetBird (mã 1) — setup key {self.MA} hết hạn\n"
        (ok, tb), goi = self.chay_kich_hoat(self.MA, "100.64.0.1", lambda argv: mock.Mock(returncode=1, stdout="", stderr=stderr))
        self.assertFalse(ok)
        self.assertIn("Không nối được NetBird", tb)
        self.assertNotIn(self.MA, tb)
        self.assertFalse(os.path.exists(goi["tep"]))
        # ném lỗi giữa chừng: tệp vẫn bị xóa
        for loi in (OSError("hỏng"), self.tt.subprocess.SubprocessError("hỏng")):
            def nem(argv, loi=loi):
                raise loi
            (ok, tb), goi = self.chay_kich_hoat(self.MA, "100.64.0.1", nem)
            self.assertFalse(ok)
            self.assertFalse(os.path.exists(goi["tep"]))
        self.assertEqual(os.listdir(self.tam.name), [])

    def test_kich_hoat_khi_thieu_pkexec_hoac_cong_tac_da_xoa_tep(self):
        def khong_co(argv):
            raise FileNotFoundError("pkexec")
        (ok, tb), goi = self.chay_kich_hoat(self.MA, "100.64.0.1", khong_co)
        self.assertFalse(ok)
        self.assertIn("pkexec", tb)
        self.assertFalse(os.path.exists(goi["tep"]))
        # onebee-cong-tac xóa tệp trước khi ta dọn: dọn lần hai không được làm hỏng kết quả thành công
        def root_xoa_truoc(argv):
            os.unlink(argv[argv.index("--khoa-tep") + 1])
            return mock.Mock(returncode=0, stdout="", stderr="")
        (ok, _), _ = self.chay_kich_hoat(self.MA, "100.64.0.1", root_xoa_truoc)
        self.assertTrue(ok)

    def test_kich_hoat_tu_choi_dau_vao_sai_truoc_khi_ghi_tep_hay_goi_pkexec(self):
        da_goi = mock.Mock()
        for ma, ip in (("ngắn", "100.64.0.1"), ("", "100.64.0.1"), ("có khoảng trắng 12345678", "100.64.0.1"),
                       (self.MA + ";rm", "100.64.0.1"), (self.MA, ""), (self.MA, "192.168.1.10"), (self.MA, "100.128.0.1"),
                       (self.MA, "100.64.0.256"), (self.MA, "100.64.0.1; reboot"), (self.MA, "box.onebee.internal"), (None, None)):
            ok, tb = self.tt.kich_hoat_bang_ma(ma, ip, self.tam.name, chay=da_goi)
            self.assertFalse(ok, (ma, ip))
            self.assertTrue(tb)
        da_goi.assert_not_called()
        self.assertEqual(os.listdir(self.tam.name), [])
        # Dấu cách thừa quanh mã/IP (dán từ tin nhắn) được bỏ
        self.assertEqual(self.tt.kiem_dau_vao_kich_hoat(f"  {self.MA}\n", " 100.127.255.254 "), (self.MA, "100.127.255.254", ""))

    def test_kich_hoat_khong_co_thu_muc_rieng_cua_nguoi_dung_thi_bao_loi_chu_khong_dung_tmp(self):
        da_goi = mock.Mock()
        for thu_muc in (None, "", "tuong-doi", os.path.join(self.tam.name, "khong-co")):
            ok, tb = self.tt.kich_hoat_bang_ma(self.MA, "100.64.0.1", thu_muc, chay=da_goi)
            self.assertFalse(ok, thu_muc)
            self.assertIn("tệp tạm", tb)
        da_goi.assert_not_called()

    # ---- Lấy lại tệp ----
    def chay_lay_lai(self, tham_so, tra):
        goi = []

        def pkexec_gia(argv, **tuy_chon):
            goi.append((argv, tuy_chon))
            return tra(argv)

        return self.tt.goi_lay_lai(tham_so, chay=pkexec_gia), goi

    def test_lay_lai_goi_dung_cong_cu_bang_danh_sach_tham_so(self):
        (du_lieu, loi), goi = self.chay_lay_lai(
            ["tim", "ab12cd34", "báo cáo; rm -rf /"], lambda a: mock.Mock(returncode=0, stdout='{"muc": [], "het": true}\n', stderr=""))
        self.assertEqual((du_lieu, loi), ({"muc": [], "het": True}, ""))
        argv, tuy_chon = goi[0]
        self.assertEqual(argv, ["pkexec", "/usr/local/bin/onebee-lay-lai-tep", "tim", "ab12cd34", "báo cáo; rm -rf /"])
        self.assertNotIn("shell", tuy_chon)

    def test_lay_lai_loi_tu_cong_cu_hien_nguyen_cau_tieng_viet(self):
        (du_lieu, loi), _ = self.chay_lay_lai(["ban"], lambda a: mock.Mock(returncode=1, stdout='{"loi": "Máy chưa nối được OneBee Box."}\n', stderr=""))
        self.assertIsNone(du_lieu)
        self.assertEqual(loi, "Máy chưa nối được OneBee Box.")

    def test_lay_lai_khi_bi_tu_choi_thieu_cong_cu_hoac_tra_loi_la_thi_bao_loi_de_hieu(self):
        def nem(a):
            raise FileNotFoundError

        for tra in (lambda a: mock.Mock(returncode=126, stdout="", stderr=""), lambda a: mock.Mock(returncode=127, stdout="", stderr="Not authorized"),
                    lambda a: mock.Mock(returncode=0, stdout="không phải json", stderr=""), lambda a: mock.Mock(returncode=0, stdout="[1]", stderr=""), nem):
            (du_lieu, loi), _ = self.chay_lay_lai(["ban"], tra)
            self.assertIsNone(du_lieu)
            self.assertTrue(loi)
            for cam in ("sudo", "pkexec", "restic", "Traceback"):
                self.assertNotIn(cam, loi)

    def test_lay_lai_hien_tep_cho_nguoi_dung_doc_duoc(self):
        d = self.tt.dong_tep({"duong": "Tài liệu/Hợp đồng/bao-cao.docx", "loai": "file", "co": 2_560_000, "sua_luc": "2026-11-28T09:05:11"})
        self.assertEqual(d, ("bao-cao.docx", "Tài liệu/Hợp đồng", "2,4 MB", "09:05 28/11/2026"))
        d = self.tt.dong_tep({"duong": "Hình ảnh", "loai": "dir", "co": 0, "sua_luc": "hong"})
        self.assertEqual(d, ("Hình ảnh", "", "Thư mục", ""))
        self.assertEqual(self.tt.co_chu(900), "900 B")
        self.assertEqual(self.tt.co_chu(1536), "1,5 KB")

    def test_lay_lai_kiem_so_muc_da_chon(self):
        self.assertTrue(self.tt.kiem_so_muc_chon(0))
        self.assertEqual(self.tt.kiem_so_muc_chon(1), "")
        self.assertEqual(self.tt.kiem_so_muc_chon(200), "")
        self.assertIn("200", self.tt.kiem_so_muc_chon(201))

    def test_trung_tam_khong_goi_sudo_hay_shell(self):
        with open(TRUNG_TAM, encoding="utf-8") as f:
            ma_nguon = f.read()
        for cam in ("shell=True", "os.system", '"sudo"'):
            self.assertNotIn(cam, ma_nguon, cam)


if __name__ == "__main__":
    unittest.main()
