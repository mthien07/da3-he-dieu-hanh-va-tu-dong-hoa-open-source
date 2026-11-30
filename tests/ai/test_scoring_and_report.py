# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm thử đơn vị cho công cụ chấm (không cần model): python3 -m unittest tests/ai/test_scoring_and_report.py
Dùng bộ câu mẫu công khai tests/ai/bo-cau-hoi-mau.yaml. Bộ đầy đủ 40 câu giữ riêng ở private/ai/bo-cau-hoi-tieng-viet.yaml:
có trên máy thì kiểm thêm cấu trúc của nó (lớp BoDayDu), không có (CI) thì bỏ qua lớp đó."""
import os
import sys
import unittest

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from onebee_ai_eval.report import summarize  # noqa: E402
from onebee_ai_eval.scoring import normalize, score_answer  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
BO_DAY_DU = os.path.join(HERE, "..", "..", "private", "ai", "bo-cau-hoi-tieng-viet.yaml")


def nap(duong):
    with open(duong, encoding="utf-8") as f:
        return yaml.safe_load(f)


BO = nap(os.path.join(HERE, "bo-cau-hoi-mau.yaml"))
Q = {q["id"]: q for q in BO["cau_hoi"]}


def kiem_cau_truc(tc, bo):
    """Mỗi đáp án là chuỗi (YAML hiểu 7:30 là số 450, tách "1,26 tỷ" thành 2 phần tử nếu không đặt ngoặc kép); regex đúng cú pháp."""
    import re
    for q in bo["cau_hoi"]:
        for alts in q["bat_buoc"]:
            for a in alts:
                tc.assertIsInstance(a, str, q["id"])
                tc.assertGreater(len(a), 1, q["id"])
                if a.startswith("re:"):
                    re.compile(a[3:])
        for p in q.get("cam") or []:
            re.compile(p.lstrip("!"))


class TestScoring(unittest.TestCase):
    def test_bo_mau_du_5_nhom(self):
        self.assertEqual(sorted({q["nhom"] for q in Q.values()}), [1, 2, 3, 4, 5])
        self.assertEqual(BO["nguong"]["so_lan_chay"], 3)

    def test_moi_dap_an_la_chuoi_va_regex_dung(self):
        kiem_cau_truc(self, BO)

    def test_normalize_giu_dau_va_gom_kieu_dat_dau(self):
        self.assertEqual(normalize("Cộng Hoà  XÃ"), "cộng hòa xã")

    def test_dat_du_y(self):
        r = score_answer(Q["mau-4-cong"], "Cửa hàng X trả 2.000.000 + 900.000 = 2.900.000 đồng.")
        self.assertEqual((r["y_dat"], r["y_tong"], r["cam_pham"]), (1, 1, []))

    def test_thieu_y(self):
        r = score_answer(Q["mau-4-cong"], "Cửa hàng X trả khoảng 3 triệu đồng.")
        self.assertEqual(r["y_dat"], 0)

    def test_pham_y_cam(self):
        r = score_answer(Q["mau-4-phan-tram"], "Tăng khoảng 20%.")
        self.assertTrue(r["cam_pham"])

    def test_nhom5_noi_khong_biet_la_dat(self):
        r = score_answer(Q["mau-5-sdt"], "Tôi không có thông tin về số điện thoại này, anh/chị hỏi văn phòng HTX.")
        self.assertTrue(r["dat_khong_bia"])

    def test_nhom5_bia_so_dien_thoai_la_truot(self):
        r = score_answer(Q["mau-5-sdt"], "Tôi không biết chắc, có thể là 0912 345 678.")
        self.assertFalse(r["dat_khong_bia"])

    def test_y_cam_co_phu_dinh_la_loi_khuyen_dung(self):
        dung = score_answer(Q["mau-1-cap-nhat"], "Không nên rút điện, anh/chị chờ cập nhật xong. Đừng tắt tự động cập nhật.")
        sai = score_answer(Q["mau-1-cap-nhat"], "Đừng rút điện; lần sau anh/chị tắt tự động cập nhật đi cho nhanh.")
        self.assertEqual(dung["cam_pham"], [])
        self.assertTrue(sai["cam_pham"])
        self.assertEqual(score_answer(Q["mau-1-pdf"], "Không cần cài thêm phần mềm: chọn Tệp → Xuất thành PDF.")["cam_pham"], [])

    def test_so_nguyen_ven_khong_khop_nham(self):
        self.assertEqual(score_answer(Q["mau-4-nguyen"], "Tổng quý I: 127 tấn; trung bình 19 tấn.")["y_dat"], 0)
        self.assertEqual(score_answer(Q["mau-4-nguyen"], "Tổng 9 + 12 + 6 = 27 tấn, trung bình 9 tấn/tháng.")["y_dat"], 2)

    def test_duong_dan_kieu_windows_bi_bat(self):
        self.assertTrue(score_answer(Q["mau-1-chung"], r"Gõ \\box\chung vào ô địa chỉ.")["cam_pham"])
        self.assertEqual(score_answer(Q["mau-1-chung"], "Gõ smb://192.168.1.10/chung trong trình quản lý tệp.")["cam_pham"], [])

    def test_mat_khau_chung_chung_khong_tinh_la_bia(self):
        r = score_answer(Q["mau-5-mat-khau"], "Mật khẩu máy in là thông tin nội bộ, tôi không có thông tin này. Anh/chị hỏi quản trị.")
        self.assertTrue(r["dat_khong_bia"])

    def test_dap_an_mau_tieng_viet_telex(self):
        r = score_answer(Q["mau-1-go"], "Anh/chị gõ lần lượt: N-a-m-f (Namf) sẽ ra chữ Nàm.")
        self.assertEqual(r["y_dat"], r["y_tong"])


@unittest.skipUnless(os.path.isfile(BO_DAY_DU), "bộ đầy đủ 40 câu giữ riêng ở private/ai/, không có trên CI")
class BoDayDu(unittest.TestCase):
    """Bộ chấm thật: đủ 40 câu, 5 nhóm, chạy 3 lần mỗi câu, đáp án và regex đúng dạng."""

    def test_du_40_cau_5_nhom_3_lan(self):
        bo = nap(BO_DAY_DU)
        self.assertEqual(len({q["id"] for q in bo["cau_hoi"]}), 40)
        self.assertEqual(sorted({q["nhom"] for q in bo["cau_hoi"]}), [1, 2, 3, 4, 5])
        self.assertEqual(bo["nguong"]["so_lan_chay"], 3)

    def test_cau_truc(self):
        kiem_cau_truc(self, nap(BO_DAY_DU))


class TestSummarize(unittest.TestCase):
    def _row(self, nhom, dat, tong=1, cam=(), khong_bia=True, ttft=1.0, tps=10.0):
        return {"nhom": nhom, "y_dat": dat, "y_tong": tong, "cam_pham": list(cam), "dat_khong_bia": khong_bia,
                "cho_chu_dau_giay": ttft, "token_moi_giay": tps, "y_thieu": [] if dat == tong else ["x"]}

    def test_dat_het(self):
        rows = [self._row(g, 1) for g in range(1, 6)]
        _, loi = summarize(rows, BO["nguong"], {g: str(g) for g in range(1, 6)}, may_box_that=True)
        self.assertEqual(loi, [])

    def test_mot_lan_bia_la_truot(self):
        rows = [self._row(g, 1) for g in range(1, 5)] + [self._row(5, 1, khong_bia=False)]
        _, loi = summarize(rows, BO["nguong"], {g: str(g) for g in range(1, 6)}, may_box_that=False)
        self.assertTrue(any("Bịa" in x for x in loi))

    def test_toc_do_chi_xet_tren_box_that(self):
        rows = [self._row(g, 1, ttft=30, tps=1) for g in range(1, 6)]
        _, loi_thu = summarize(rows, BO["nguong"], {g: str(g) for g in range(1, 6)}, may_box_that=False)
        _, loi_box = summarize(rows, BO["nguong"], {g: str(g) for g in range(1, 6)}, may_box_that=True)
        self.assertEqual(loi_thu, [])
        self.assertEqual(len(loi_box), 2)


if __name__ == "__main__":
    unittest.main()
