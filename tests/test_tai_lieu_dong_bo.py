#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Tài liệu khớp mã nguồn (tiêu chí PoF 6): liên kết nội bộ trỏ tới tệp có thật, lộ trình có đủ các bản đã phát hành,
README và hướng dẫn A–Z ghi đúng phiên bản, phiên bản thành phần trong LICENSES.md khớp image đã ghim, ADR đã làm
không còn ghi "đề xuất". Chạy trong kho git lẫn trong gói phát hành đã giải nén.
Chạy: python3 -m unittest tests/test_tai_lieu_dong_bo.py"""
import os
import re
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TRONG_KHO_GIT = os.path.exists(os.path.join(ROOT, ".git"))
BO_QUA_THU_MUC = {".git", "plans", "private", "node_modules", "dist", ".venv", "__pycache__", ".pytest_cache"}

# ](đích) hoặc ](<đích có khoảng trắng>), bỏ phần #neo và "tiêu đề"
LIEN_KET = re.compile(r"\]\((?:<([^>]+)>|([^)\s]+))(?:\s+\"[^\"]*\")?\)")
BAN = re.compile(r"^## \[(\d+\.\d+\.\d+)\]", re.M)


def doc(tuong_doi):
    with open(os.path.join(ROOT, tuong_doi), encoding="utf-8") as f:
        return f.read()


def phien_ban_box():
    return re.search(r'^onebee_box_version:\s*"([^"]+)"', doc("box/ansible/group_vars/all.yml"), re.M).group(1)


def cac_tep_md():
    for thu_muc, ds_con, ds_tep in os.walk(ROOT):
        ds_con[:] = sorted(c for c in ds_con if c not in BO_QUA_THU_MUC)
        for ten in sorted(ds_tep):
            if ten.endswith(".md"):
                yield os.path.join(thu_muc, ten)


def duong_dan_dong_goi():
    """Các đường dẫn mà scripts/dong-goi-ban-phat-hanh.sh đưa vào gói (đối số của git archive sau HEAD)."""
    nd = doc("scripts/dong-goi-ban-phat-hanh.sh")
    m = re.search(r"git archive [^\n]*HEAD \\\n((?:[^\n]*\\\n)*[^\n]*)", nd)
    return [p for p in m.group(1).replace("\\", " ").split() if p]


class TaiLieuDongBo(unittest.TestCase):
    def test_doc_duoc_danh_sach_dong_goi(self):
        ds = duong_dan_dong_goi()
        for p in ("desktop", "box", "README.md", "LICENSE", "CHANGELOG.md", "ROADMAP.md"):
            self.assertIn(p, ds)

    def test_lien_ket_noi_bo_moi_tai_lieu(self):
        dong_goi = duong_dan_dong_goi()
        hong = []
        for tep in cac_tep_md():
            with open(tep, encoding="utf-8") as f:
                noi_dung = f.read()
            for m in LIEN_KET.finditer(noi_dung):
                dich = (m.group(1) or m.group(2)).split("#", 1)[0]
                if not dich or re.match(r"^[a-z][a-z0-9+.-]*:", dich):   # http:, https:, mailto:…
                    continue
                duong_dan = os.path.normpath(os.path.join(os.path.dirname(tep), dich))
                if os.path.exists(duong_dan):
                    continue
                tuong_doi = os.path.relpath(duong_dan, ROOT).replace(os.sep, "/")
                # Ngoài kho git (gói giải nén) chỉ đòi đích thuộc phần được đóng gói
                if not TRONG_KHO_GIT and not any(tuong_doi == p or tuong_doi.startswith(p + "/") for p in dong_goi):
                    continue
                hong.append(f"{os.path.relpath(tep, ROOT)} → {dich}")
        self.assertEqual(hong, [], "Liên kết trỏ tới tệp không có:\n" + "\n".join(hong))

    def test_roadmap_co_moi_ban_da_phat_hanh(self):
        lo_trinh = doc("ROADMAP.md")
        thieu = [b for b in BAN.findall(doc("CHANGELOG.md"))
                 if tuple(map(int, b.split("."))) >= (1, 0, 0)
                 and not re.search(r"(?<![\d.])%s(?![\d.])" % re.escape(b), lo_trinh)]
        self.assertEqual(thieu, [], "ROADMAP.md thiếu bản đã phát hành: " + ", ".join(thieu))

    def test_readme_va_huong_dan_ghi_dung_phien_ban(self):
        pb = phien_ban_box()
        readme = re.search(r"^## .*Trạng thái \(([^)]+)\)", doc("README.md"), re.M)
        self.assertIsNotNone(readme, "README.md thiếu mục Trạng thái (phiên bản)")
        self.assertEqual(readme.group(1), pb, "README.md mục Trạng thái ghi sai phiên bản")
        a_z = re.search(r"Áp dụng cho bản \*\*([^*]+)\*\*", doc("docs/huong-dan/huong-dan-cai-dat-tu-a-den-z.md"))
        self.assertIsNotNone(a_z, "Hướng dẫn A–Z thiếu câu 'Áp dụng cho bản'")
        self.assertEqual(a_z.group(1), pb, "Hướng dẫn A–Z ghi sai phiên bản")

    def test_phien_ban_thanh_phan_khop_image_ghim(self):
        giay_phep = doc("LICENSES.md")
        bien = doc("box/ansible/group_vars/all.yml")

        def tag(khoa):
            return re.search(r"^\s+%s:\s*\S+?:(\S+?)(?:@sha256:\S+)?\s*$" % khoa, bien, re.M).group(1)

        # (tên trong LICENSES.md, khóa image trong group_vars, cách lấy số bản từ tag)
        cap = [
            ("Node-RED", "node_red", lambda t: t),
            ("Authelia", "authelia", lambda t: t),
            ("PostgREST", "postgrest", lambda t: t.lstrip("v")),
            ("SeaweedFS", "seaweedfs", lambda t: t),
            ("ClamAV", "clamav", lambda t: t.split("-")[0]),
            ("pgvector", "postgres", lambda t: t.split("-")[0]),
            ("PostgreSQL", "postgres", lambda t: re.search(r"pg(\d+)", t).group(1)),
            ("Python", "python", lambda t: t.split("-")[0]),
        ]
        lech = []
        for ten, khoa, lay in cap:
            m = re.search(r"^\| %s (\d+(?:\.\d+)*)" % re.escape(ten), giay_phep, re.M)
            self.assertIsNotNone(m, f"LICENSES.md không ghi số bản của {ten}")
            ghim = lay(tag(khoa))
            # PostgreSQL: image chỉ ghim bản chính (pg18), LICENSES.md ghi 18.x
            khop = m.group(1).split(".")[0] == ghim if ten == "PostgreSQL" else m.group(1) == ghim
            if not khop:
                lech.append(f"{ten}: LICENSES.md {m.group(1)} ≠ image {ghim}")
        self.assertEqual(lech, [], "\n".join(lech))

    def test_adr_da_lam_khong_con_ghi_de_xuat(self):
        thu_muc = os.path.join(ROOT, "docs/adr")
        sai = []
        for ten in sorted(os.listdir(thu_muc)):
            if not ten.endswith(".md"):
                continue
            with open(os.path.join(thu_muc, ten), encoding="utf-8") as f:
                dau = [d for d in f.readlines()[:6] if "Trạng thái" in d]
            for d in dau:
                if re.search(r"Đề xuất|chờ duyệt", d) and "chưa làm" not in d:
                    sai.append(ten)
        self.assertEqual(sai, [], "ADR đã làm còn ghi 'Đề xuất/chờ duyệt' (ghi 'chưa làm' nếu thật chưa làm): " + ", ".join(sai))


if __name__ == "__main__":
    unittest.main()
