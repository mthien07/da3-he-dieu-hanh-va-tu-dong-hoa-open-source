#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Quét lỗ hổng mức cao (HIGH, CRITICAL) cho các image dịch vụ đã ghim digest của OneBee Box.

Cách dùng:
  python3 scripts/quet-image.py [khóa...]     # mặc định: rest_server

Mã thoát:
  0 — mọi image được quét đều không có lỗ hổng HIGH/CRITICAL.
  1 — có ít nhất một lỗ hổng HIGH hoặc CRITICAL (và không có image nào lỗi quét).
  2 — không quét được (thiếu khóa, image thiếu @sha256:<64 hex>, docker lỗi/quá giờ,
      JSON đầu ra hỏng hoặc không có danh sách Results không rỗng).
Khi truyền nhiều khóa, script vẫn quét hết và gộp mã thoát theo thứ tự ưu tiên 2 > 1 > 0.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
GOC = os.path.abspath(os.path.join(HERE, ".."))
GROUP_VARS_MAC_DINH = os.path.join(GOC, "box", "ansible", "group_vars", "all.yml")

KHOA_MAC_DINH = "rest_server"
TIMEOUT_GIAY = 900

TRIVY = "ghcr.io/aquasecurity/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36"

MAU_MO_KHOI = re.compile(r"^onebee_box_images:[ \t]*(?:#.*)?$")
MAU_DONG_TRONG = re.compile(r"^[ \t]*(?:#.*)?$")
MAU_DONG_KHOA = re.compile(r"^[ \t]+([A-Za-z0-9_]+):[ \t]*(.*)$")
MAU_NHAY_KEP = re.compile(r'^"([^"]*)"(?:[ \t]+#.*)?$')
MAU_NHAY_DON = re.compile(r"^'([^']*)'(?:[ \t]+#.*)?$")
MAU_IMAGE_GHIM = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._/-]*(?::[0-9]+/[A-Za-z0-9._/-]+)?(?::[A-Za-z0-9._-]+)?@sha256:[0-9a-f]{64}$"
)

THU_TU_MUC = {"CRITICAL": 0, "HIGH": 1}


def thoat_o_markdown(gia_tri: object) -> str:
    """Thoát an toàn chuỗi trước khi đưa vào ô bảng hoặc tiêu đề Markdown (chống chèn HTML/Markdown/dòng mới)."""
    chuoi = "" if gia_tri is None else str(gia_tri)
    chuoi = chuoi.replace("\r\n", " ").replace("\r", " ").replace("\n", " ").replace("\t", " ")
    chuoi = "".join(ch for ch in chuoi if not unicodedata.category(ch).startswith("C"))
    # Thoát dấu gạch chéo ngược và '&' trước để không phá hay nhân đôi các chuỗi thoát kế tiếp.
    chuoi = chuoi.replace("\\", "\\\\")
    chuoi = chuoi.replace("&", "&amp;")
    chuoi = chuoi.replace("<", "&lt;")
    chuoi = chuoi.replace(">", "&gt;")
    chuoi = chuoi.replace("|", "\\|")
    chuoi = chuoi.replace("`", "\\`")
    chuoi = chuoi.replace("[", "\\[")
    chuoi = chuoi.replace("]", "\\]")
    return chuoi


def _tach_gia_tri_yaml(phan_con: str) -> str:
    """Lấy giá trị vô hướng trên một dòng YAML đơn giản, bỏ nháy bao ngoài và chú thích cuối dòng."""
    s = phan_con.strip()
    if not s or s.startswith("#"):
        return ""
    if s.startswith('"'):
        m = MAU_NHAY_KEP.match(s)
        return m.group(1) if m else s
    if s.startswith("'"):
        m = MAU_NHAY_DON.match(s)
        return m.group(1) if m else s
    return re.split(r"[ \t]+#", s, maxsplit=1)[0].strip()


def doc_bang_image(duong_dan: str) -> dict[str, str]:
    """Đọc các cặp khóa → image trong khối onebee_box_images của group_vars/all.yml bằng biểu thức chính quy."""
    with open(duong_dan, encoding="utf-8") as f:
        cac_dong = f.readlines()

    trong_khoi = False
    tim_thay_khoi = False
    bang: dict[str, str] = {}

    for dong in cac_dong:
        dong_sach = dong.rstrip("\r\n")
        if not trong_khoi:
            if MAU_MO_KHOI.match(dong_sach):
                trong_khoi = True
                tim_thay_khoi = True
            continue

        if MAU_DONG_TRONG.match(dong_sach):
            continue
        if not dong_sach.startswith((" ", "\t")):
            break

        m = MAU_DONG_KHOA.match(dong_sach)
        if not m:
            continue
        bang[m.group(1)] = _tach_gia_tri_yaml(m.group(2))

    if not tim_thay_khoi:
        raise ValueError(f"không tìm thấy khối onebee_box_images trong {duong_dan}")
    return bang


def tao_lenh_docker(image: str, ten: str) -> list[str]:
    """Tạo lệnh chạy container Trivy đã khóa quyền tối đa, không gắn docker.sock hay thư mục máy chủ."""
    # Giữ --platform linux/amd64 ở cả docker run và trivy image để luôn chạy đúng digest Trivy
    # và quét đúng kiến trúc triển khai của OneBee Box (Ubuntu Server 24.04 x86_64).
    # /tmp là volume ẩn danh (--rm tự xóa): dữ liệu lỗ hổng giải nén trên 1,9 GB, tmpfs trong RAM không đủ chỗ trên máy 4 GB.
    return [
        "docker",
        "run",
        "--rm",
        "--name",
        ten,
        "--platform",
        "linux/amd64",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--pids-limit=512",
        "--read-only",
        "--mount",
        "type=volume,dst=/tmp",
        "--user",
        "65534:65534",
        "-e",
        "HOME=/tmp",
        TRIVY,
        "image",
        "--cache-dir",
        "/tmp/trivy",
        "--quiet",
        "--scanners",
        "vuln",
        "--severity",
        "HIGH,CRITICAL",
        "--format",
        "json",
        "--timeout",
        f"{TIMEOUT_GIAY - 60}s",   # mặc định của Trivy là 5 phút, gồm cả lúc tải dữ liệu lỗ hổng
        "--platform",
        "linux/amd64",
        image,
    ]


def phan_tich_ket_qua_trivy(dau_ra_json: str) -> list[dict[str, str]]:
    """Đọc JSON của Trivy, gộp trùng theo (CVE, gói, bản đang có) và xếp CRITICAL lên trước HIGH.

    Ném ValueError nếu JSON hỏng hoặc không có khóa Results dạng danh sách không rỗng
    (Trivy không nhận diện được hệ điều hành/gói nào thì không được coi là image sạch).
    """
    try:
        du_lieu = json.loads(dau_ra_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON đầu ra của Trivy không hợp lệ: {exc}") from exc

    if not isinstance(du_lieu, dict):
        raise ValueError("JSON đầu ra của Trivy không phải đối tượng")

    results = du_lieu.get("Results")
    if not isinstance(results, list) or len(results) == 0:
        raise ValueError("JSON đầu ra không có danh sách Results không rỗng (không nhận diện được thành phần để quét)")

    da_gop: dict[tuple[str, str, str], dict[str, object]] = {}

    for muc in results:
        if not isinstance(muc, dict):
            raise ValueError("phần tử trong Results không phải đối tượng")
        ds_lo_hong = muc.get("Vulnerabilities")
        if ds_lo_hong is None:
            continue
        if not isinstance(ds_lo_hong, list):
            raise ValueError("trường Vulnerabilities không phải danh sách")

        for v in ds_lo_hong:
            if not isinstance(v, dict):
                raise ValueError("phần tử trong Vulnerabilities không phải đối tượng")
            muc_do = str(v.get("Severity") or "").strip().upper()
            if muc_do not in THU_TU_MUC:
                continue

            cve = str(v.get("VulnerabilityID") or "").strip() or "?"
            goi = str(v.get("PkgName") or "").strip() or "?"
            dang_co = str(v.get("InstalledVersion") or "").strip() or "—"
            ban_va = str(v.get("FixedVersion") or "").strip()

            khoa_gop = (cve, goi, dang_co)
            if khoa_gop not in da_gop:
                da_gop[khoa_gop] = {
                    "muc": muc_do,
                    "cve": cve,
                    "goi": goi,
                    "dang_co": dang_co,
                    "ds_ban_va": [ban_va] if ban_va else [],
                }
            else:
                hien_tai = da_gop[khoa_gop]
                if THU_TU_MUC[muc_do] < THU_TU_MUC[str(hien_tai["muc"])]:
                    hien_tai["muc"] = muc_do
                ds_va = hien_tai["ds_ban_va"]
                assert isinstance(ds_va, list)
                if ban_va and ban_va not in ds_va:
                    ds_va.append(ban_va)

    danh_sach: list[dict[str, str]] = []
    for item in da_gop.values():
        ds_va = item["ds_ban_va"]
        assert isinstance(ds_va, list)
        danh_sach.append(
            {
                "muc": str(item["muc"]),
                "cve": str(item["cve"]),
                "goi": str(item["goi"]),
                "dang_co": str(item["dang_co"]),
                "ban_va": ", ".join(ds_va) if ds_va else "—",
            }
        )

    danh_sach.sort(key=lambda d: (THU_TU_MUC[d["muc"]], d["cve"], d["goi"], d["dang_co"]))
    return danh_sach


def dinh_dang_bang_markdown(khoa: str, image: str | None, ds_lo_hong: list[dict[str, str]] | None, loi: str | None = None) -> str:
    """Dựng khối báo cáo Markdown cho một image với mọi ô đã thoát an toàn."""
    ten_khoa = thoat_o_markdown(khoa)
    tieu_de = f"### {ten_khoa} ({thoat_o_markdown(image)})" if image else f"### {ten_khoa}"

    if loi is not None:
        return "\n".join(
            [
                tieu_de,
                "",
                "| Mức | CVE | Gói | Đang có | Bản vá |",
                "| --- | --- | --- | --- | --- |",
                f"| LỖI | — | — | — | {thoat_o_markdown(loi)} |",
                "",
                f"**Tổng: không quét được — {thoat_o_markdown(loi)}.**",
                "",
            ]
        )

    assert ds_lo_hong is not None
    cac_dong = [
        tieu_de,
        "",
        "| Mức | CVE | Gói | Đang có | Bản vá |",
        "| --- | --- | --- | --- | --- |",
    ]

    if not ds_lo_hong:
        cac_dong.append("| — | — | — | — | — |")
    else:
        for d in ds_lo_hong:
            cac_dong.append(
                "| {muc} | {cve} | {goi} | {dang_co} | {ban_va} |".format(
                    muc=thoat_o_markdown(d["muc"]),
                    cve=thoat_o_markdown(d["cve"]),
                    goi=thoat_o_markdown(d["goi"]),
                    dang_co=thoat_o_markdown(d["dang_co"]),
                    ban_va=thoat_o_markdown(d["ban_va"]),
                )
            )

    so_critical = sum(1 for d in ds_lo_hong if d["muc"] == "CRITICAL")
    so_high = sum(1 for d in ds_lo_hong if d["muc"] == "HIGH")
    tong = len(ds_lo_hong)
    cac_dong.append("")
    cac_dong.append(f"**Tổng: {tong} lỗ hổng ({so_critical} CRITICAL, {so_high} HIGH).**")
    cac_dong.append("")
    return "\n".join(cac_dong)


def quet_mot_image(image: str, timeout: int = TIMEOUT_GIAY) -> tuple[int, list[dict[str, str]] | None, str | None]:
    """Chạy Trivy trong Docker cho một image đã kiểm tra định dạng. Trả (mã_thoát, danh_sách_lỗ_hổng, thông_báo_lỗi)."""
    ten = f"onebee-quet-image-{os.getpid()}"
    lenh = tao_lenh_docker(image, ten)
    try:
        kq = subprocess.run(
            lenh,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            shell=False,
        )
    except subprocess.TimeoutExpired:
        # Hết giờ chỉ dừng lệnh docker, container vẫn chạy tiếp → dừng đúng container này
        try:
            subprocess.run(["docker", "rm", "-f", "-v", ten], capture_output=True, timeout=60, check=False)
        except (subprocess.TimeoutExpired, OSError):
            print(f"CẢNH BÁO: chưa dừng được container {ten}", file=sys.stderr)
        return 2, None, f"quá thời gian chờ ({timeout} giây) khi chạy docker/trivy"
    except OSError as exc:
        return 2, None, f"không chạy được docker: {exc}"

    if kq.returncode != 0:
        chi_tiet = (kq.stderr or kq.stdout or "").strip()
        if len(chi_tiet) > 500:   # nguyên nhân thật nằm ở cuối dòng lỗi của Trivy
            chi_tiet = "..." + chi_tiet[-500:]
        thong_bao = f"docker/trivy thoát với mã {kq.returncode}"
        if chi_tiet:
            thong_bao += f": {chi_tiet}"
        return 2, None, thong_bao

    try:
        ds_lo_hong = phan_tich_ket_qua_trivy(kq.stdout)
    except ValueError as exc:
        return 2, None, str(exc)

    ma = 1 if ds_lo_hong else 0
    return ma, ds_lo_hong, None


def _ghi_bao_cao(noi_dung: str) -> int:
    """In báo cáo ra stdout và ghi nối thêm vào GITHUB_STEP_SUMMARY nếu biến môi trường này được đặt."""
    print(noi_dung, end="" if noi_dung.endswith("\n") else "\n")
    duong_dan_summary = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if not duong_dan_summary:
        return 0
    try:
        with open(duong_dan_summary, "a", encoding="utf-8") as f:
            f.write(noi_dung)
            if not noi_dung.endswith("\n"):
                f.write("\n")
    except OSError as exc:
        print(f"LỖI: không ghi được GITHUB_STEP_SUMMARY ({duong_dan_summary}): {exc}", file=sys.stderr)
        return 2
    return 0


def main(
    argv: list[str] | None = None,
    group_vars: str | None = None,
    timeout: int = TIMEOUT_GIAY,
) -> int:
    """Điểm vào chính: đọc group_vars, quét lần lượt từng khóa image và trả mã thoát 0 / 1 / 2."""
    ds_tham_so = list(sys.argv[1:] if argv is None else argv)
    cac_khoa = ds_tham_so if ds_tham_so else [KHOA_MAC_DINH]
    duong_dan_gv = group_vars if group_vars is not None else (os.environ.get("ONEBEE_GROUP_VARS") or GROUP_VARS_MAC_DINH)

    try:
        bang_image = doc_bang_image(duong_dan_gv)
    except (OSError, ValueError) as exc:
        thong_bao = f"không đọc được danh sách image từ {duong_dan_gv}: {exc}"
        print(f"LỖI: {thong_bao}", file=sys.stderr)
        bao_cao_loi = "\n".join(dinh_dang_bang_markdown(k, None, None, thong_bao) for k in cac_khoa)
        _ghi_bao_cao(bao_cao_loi)
        return 2

    ma_chung = 0
    cac_khoi_md: list[str] = []

    for khoa in cac_khoa:
        if khoa not in bang_image:
            loi = f"không có khóa '{khoa}' trong onebee_box_images"
            print(f"LỖI [{khoa}]: {loi}", file=sys.stderr)
            cac_khoi_md.append(dinh_dang_bang_markdown(khoa, None, None, loi))
            ma_chung = max(ma_chung, 2)
            continue

        image = bang_image[khoa]
        if not MAU_IMAGE_GHIM.match(image):
            loi = f"image của '{khoa}' thiếu digest hợp lệ (@sha256:<64 hex>): {image or '(rỗng)'}"
            print(f"LỖI [{khoa}]: {loi}", file=sys.stderr)
            cac_khoi_md.append(dinh_dang_bang_markdown(khoa, image or None, None, loi))
            ma_chung = max(ma_chung, 2)
            continue

        ma_khoa, ds_lo_hong, loi_quet = quet_mot_image(image, timeout=timeout)
        if loi_quet is not None:
            print(f"LỖI [{khoa}]: {loi_quet}", file=sys.stderr)
        cac_khoi_md.append(dinh_dang_bang_markdown(khoa, image, ds_lo_hong, loi_quet))
        ma_chung = max(ma_chung, ma_khoa)

    ma_ghi = _ghi_bao_cao("\n".join(cac_khoi_md))
    return max(ma_chung, ma_ghi)


if __name__ == "__main__":
    sys.exit(main())
