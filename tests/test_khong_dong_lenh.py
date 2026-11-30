#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Chặn dòng lệnh quay lại chỗ nhân viên và quản lý đọc:
- mọi tệp docs/huong-dan/*.md ghi rõ đối tượng ở dòng đầu (<!-- doi-tuong: dung-hang-ngay --> hoặc <!-- doi-tuong: ky-thuat -->);
- tệp "dùng hằng ngày" không có khối mã (sơ đồ Mermaid được phép), không có lệnh (sudo, onebee-box, hoi --, systemctl, journalctl, đường dẫn /etc/);
- liên kết Markdown nội bộ trong docs/huong-dan và README trỏ tới tệp có thật;
- chữ người dùng thấy trên Sổ điều hành, trang chủ Box, Trung tâm OneBee, cẩm nang phím tắt không nhắc sudo hay onebee-box.
Chạy: python3 -m unittest tests/test_khong_dong_lenh.py"""
import ast
import glob
import json
import os
import re
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HUONG_DAN = os.path.join(ROOT, "docs/huong-dan")
DAU_DOI_TUONG = re.compile(r"^<!-- doi-tuong: (dung-hang-ngay|ky-thuat) -->$")
CHUOI_CAM = ("sudo ", "onebee-box ", "hoi --", "journalctl", "systemctl", "/etc/")
# Đoạn mã nội dòng mở đầu bằng một lệnh quen thuộc thì là lệnh phải gõ
LENH_QUEN = ("sudo", "onebee-box", "onebee-", "hoi", "apt", "ssh", "cd", "bash", "curl", "wget", "git", "ansible-playbook",
             "ip", "ping", "nmcli", "netplan", "docker", "restic", "chmod", "chown", "cat", "ls", "rm", "mv", "cp")
MA_NOI_DONG = re.compile(r"`([^`\n]+)`")
LIEN_KET = re.compile(r"\]\(([^)#\s]+\.md)(?:#[^)]*)?\)")
TU_CAM_GIAO_DIEN = re.compile(r"\bsudo\b|onebee-box\b")

BOX_FILES = os.path.join(ROOT, "box/ansible/roles/box-stack/files")
BOX_TPL = os.path.join(ROOT, "box/ansible/roles/box-stack/templates")
GIAO_DIEN_WEB = sorted(glob.glob(os.path.join(BOX_TPL, "so-dieu-hanh*.html.j2")) + glob.glob(os.path.join(BOX_FILES, "so-dieu-hanh*.js"))
                       + [os.path.join(BOX_TPL, "index.html.j2"), os.path.join(BOX_TPL, "huong-dan-ca.html.j2")])
TRUNG_TAM = os.path.join(ROOT, "desktop/ansible/roles/trung-tam/files/onebee-trung-tam")
CAM_NANG = os.path.join(ROOT, "desktop/ansible/roles/theme/files/onebee-cam-nang.json")
MO_TRO_LY = os.path.join(ROOT, "desktop/ansible/roles/theme/files/onebee-mo-tro-ly-ai")


def doc(duong):
    with open(duong, encoding="utf-8") as f:
        return f.read()


def doi_tuong(duong):
    dong_dau = doc(duong).split("\n", 1)[0].strip()
    m = DAU_DOI_TUONG.match(dong_dau)
    return m.group(1) if m else None


def bo_chu_thich_web(van_ban):
    """Bỏ chú thích HTML, Jinja, JS khối và JS dòng (// ở đầu dòng hoặc sau khoảng trắng, không phải trong https://)."""
    van_ban = re.sub(r"<!--.*?-->|\{#.*?#\}|/\*.*?\*/", "", van_ban, flags=re.S)
    return re.sub(r"(^|\s)//[^\n]*", r"\1", van_ban)


def chuoi_trong_python(duong):
    """Mọi chuỗi trong mã Python trừ docstring (người dùng không thấy docstring)."""
    cay = ast.parse(doc(duong))
    docstring = set()
    for nut in ast.walk(cay):
        if isinstance(nut, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and nut.body:
            dau = nut.body[0]
            if isinstance(dau, ast.Expr) and isinstance(dau.value, ast.Constant) and isinstance(dau.value.value, str):
                docstring.add(id(dau.value))
    return [n.value for n in ast.walk(cay) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstring]


def vi_pham_tai_lieu(duong):
    """Danh sách (số dòng, lý do) của tệp dùng hằng ngày."""
    loi = []
    trong_khoi = False
    for so, dong in enumerate(doc(duong).splitlines(), 1):
        if dong.lstrip().startswith("```"):
            if trong_khoi:
                trong_khoi = False
            else:
                trong_khoi = "so-do" if dong.strip() == "```mermaid" else "ma"   # sơ đồ Mermaid là hình, không phải lệnh
                if trong_khoi == "ma":
                    loi.append((so, "khối mã"))
            continue
        if trong_khoi:
            continue
        for chuoi in CHUOI_CAM:
            if chuoi in dong:
                loi.append((so, f"có '{chuoi.strip()}'"))
        for ma in MA_NOI_DONG.findall(dong):
            tu_dau = ma.strip().split(" ")[0]
            if " " in ma.strip() and any(tu_dau == l or (l.endswith("-") and tu_dau.startswith(l)) for l in LENH_QUEN):
                loi.append((so, f"lệnh nội dòng `{ma}`"))
    return loi


class TaiLieu(unittest.TestCase):
    def test_moi_tep_ghi_ro_doi_tuong(self):
        thieu = [os.path.basename(p) for p in sorted(glob.glob(os.path.join(HUONG_DAN, "*.md"))) if doi_tuong(p) is None]
        self.assertEqual(thieu, [], "thêm dòng đầu <!-- doi-tuong: dung-hang-ngay --> hoặc <!-- doi-tuong: ky-thuat -->")

    def test_tai_lieu_dung_hang_ngay_khong_co_dong_lenh(self):
        loi = {}
        for p in sorted(glob.glob(os.path.join(HUONG_DAN, "*.md"))):
            if doi_tuong(p) == "dung-hang-ngay":
                v = vi_pham_tai_lieu(p)
                if v:
                    loi[os.path.basename(p)] = v
        self.assertEqual(loi, {}, json.dumps(loi, ensure_ascii=False, indent=1))

    def test_co_ca_hai_bo_tai_lieu(self):
        cac_bo = {doi_tuong(p) for p in glob.glob(os.path.join(HUONG_DAN, "*.md"))}
        self.assertEqual(cac_bo, {"dung-hang-ngay", "ky-thuat"})

    def test_lien_ket_noi_bo_tro_toi_tep_co_that(self):
        hong = []
        for p in sorted(glob.glob(os.path.join(HUONG_DAN, "*.md"))) + [os.path.join(ROOT, "README.md")]:
            for dich in LIEN_KET.findall(doc(p)):
                if "://" in dich:
                    continue
                if not os.path.isfile(os.path.normpath(os.path.join(os.path.dirname(p), dich))):
                    hong.append(f"{os.path.relpath(p, ROOT)} → {dich}")
        self.assertEqual(hong, [])

    def test_bo_loc_khong_bat_nham_chu_hoi_co_dau(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write("<!-- doi-tuong: dung-hang-ngay -->\nNhân viên hỏi Trợ lý; bấm `Quản trị đơn vị`; xem `~/Đã lấy lại/`.\n")
        self.addCleanup(os.unlink, f.name)
        self.assertEqual(vi_pham_tai_lieu(f.name), [])
        with open(f.name, "a", encoding="utf-8") as g:
            g.write("Chạy `sudo onebee-box them-nguoi an nhan_vien`.\n```\nhoi --dan-khoa\n```\n")
        self.assertTrue({"khối mã", "có 'sudo'", "có 'onebee-box'"} <= {ly_do for _, ly_do in vi_pham_tai_lieu(f.name)})


class GiaoDien(unittest.TestCase):
    def test_trang_web_khong_nhac_lenh(self):
        loi = []
        for p in GIAO_DIEN_WEB:
            for so, dong in enumerate(bo_chu_thich_web(doc(p)).splitlines(), 1):
                if TU_CAM_GIAO_DIEN.search(dong):
                    loi.append(f"{os.path.basename(p)}: {dong.strip()[:120]}")
        self.assertEqual(loi, [])

    def test_trung_tam_onebee_khong_nhac_lenh(self):
        self.assertEqual([c[:120] for c in chuoi_trong_python(TRUNG_TAM) if TU_CAM_GIAO_DIEN.search(c)], [])

    def test_cam_nang_va_nut_tro_ly_khong_nhac_lenh(self):
        self.assertIsNone(TU_CAM_GIAO_DIEN.search(json.dumps(json.loads(doc(CAM_NANG)), ensure_ascii=False)))
        ma = [d for d in doc(MO_TRO_LY).splitlines() if not d.lstrip().startswith("#")]
        self.assertEqual([d for d in ma if TU_CAM_GIAO_DIEN.search(d)], [])


if __name__ == "__main__":
    unittest.main()
