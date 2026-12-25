#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm thử đơn vị cho công cụ quét lỗ hổng image (scripts/quet-image.py), renovate.json và workflow quet-image.yml.
Chạy: python3 -m unittest tests/box/test_onebee_quet_image.py"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import textwrap
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
GOC = os.path.abspath(os.path.join(HERE, "../.."))
DUONG_DAN_SCRIPT = os.path.join(GOC, "scripts", "quet-image.py")

SPEC = importlib.util.spec_from_file_location("quet_image", DUONG_DAN_SCRIPT)
assert SPEC is not None and SPEC.loader is not None
qi = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(qi)

DIGEST_MAU_1 = "a" * 64
DIGEST_MAU_2 = "b" * 64
IMAGE_HOP_LE_1 = f"docker.io/restic/rest-server:0.14.0@sha256:{DIGEST_MAU_1}"
IMAGE_HOP_LE_2 = f"docker.io/library/caddy:2.11.4@sha256:{DIGEST_MAU_2}"


class QuetImageTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name
        self.bin_dir = os.path.join(self.d, "bin")
        os.makedirs(self.bin_dir)
        self.tep_ghi_lenh = os.path.join(self.d, "docker-argv.jsonl")
        self.tep_group_vars = os.path.join(self.d, "all.yml")
        self._ghi_group_vars(
            f"""\
            ---
            onebee_box_version: "2.3.4"
            onebee_box_images:
              rest_server: {IMAGE_HOP_LE_1}
              caddy: {IMAGE_HOP_LE_2}
              thieu_digest: docker.io/restic/rest-server:0.14.0
              digest_ngan: docker.io/restic/rest-server:0.14.0@sha256:1234abcd
            onebee_box_ma_don_vi: ""
            """
        )

        self._env_goc = os.environ.copy()
        os.environ["PATH"] = f"{self.bin_dir}{os.pathsep}{self._env_goc.get('PATH', '')}"
        os.environ.pop("GITHUB_STEP_SUMMARY", None)
        os.environ.pop("ONEBEE_GROUP_VARS", None)

        self.addCleanup(self._khoi_phuc_env)
        self.addCleanup(self._tmp.cleanup)

    def _khoi_phuc_env(self) -> None:
        os.environ.clear()
        os.environ.update(self._env_goc)

    def _ghi_group_vars(self, noi_dung: str) -> None:
        with open(self.tep_group_vars, "w", encoding="utf-8") as f:
            f.write(textwrap.dedent(noi_dung))

    def _tao_docker_gia(self, than_python: str) -> str:
        """Tạo script `docker` giả trong PATH tạm, luôn ghi lại danh sách tham số vào tep_ghi_lenh."""
        duong_dan = os.path.join(self.bin_dir, "docker")
        ma = (
            f"#!{sys.executable}\n"
            "import json, sys, time\n"
            f"with open({self.tep_ghi_lenh!r}, 'a', encoding='utf-8') as _f:\n"
            "    _f.write(json.dumps(sys.argv[1:], ensure_ascii=False) + '\\n')\n"
            + textwrap.dedent(than_python)
        )
        with open(duong_dan, "w", encoding="utf-8") as f:
            f.write(ma)
        os.chmod(duong_dan, 0o755)
        return duong_dan

    def _doc_cac_lan_goi_docker(self) -> list[list[str]]:
        if not os.path.isfile(self.tep_ghi_lenh):
            return []
        with open(self.tep_ghi_lenh, encoding="utf-8") as f:
            return [json.loads(dong) for dong in f if dong.strip()]

    def _chay(self, argv: list[str] | None = None, dung_bien_mt: bool = False, timeout: int = 30) -> tuple[int, str, str]:
        out = io.StringIO()
        err = io.StringIO()
        if dung_bien_mt:
            os.environ["ONEBEE_GROUP_VARS"] = self.tep_group_vars
            gv = None
        else:
            gv = self.tep_group_vars
        with redirect_stdout(out), redirect_stderr(err):
            ma = qi.main(argv=argv or [], group_vars=gv, timeout=timeout)
        return ma, out.getvalue(), err.getvalue()

    def test_sach_tra_0(self) -> None:
        ket_qua_trivy = {
            "SchemaVersion": 2,
            "Results": [
                {"Target": "rest-server", "Class": "os-pkgs", "Type": "alpine"},
                {"Target": "usr/bin/rest-server", "Class": "lang-pkgs", "Type": "gobinary", "Vulnerabilities": []},
            ],
        }
        self._tao_docker_gia(f"print({json.dumps(ket_qua_trivy)!r})\n")
        ma, out, err = self._chay(dung_bien_mt=True)  # mặc định quét rest_server qua biến môi trường ONEBEE_GROUP_VARS
        self.assertEqual(ma, 0, err)
        self.assertIn("rest_server", out)
        self.assertIn("0 lỗ hổng (0 CRITICAL, 0 HIGH)", out)

    def test_co_high_tra_1_va_neu_cve(self) -> None:
        ket_qua_trivy = {
            "Results": [
                {
                    "Target": "usr/bin/rest-server",
                    "Vulnerabilities": [
                        {
                            "VulnerabilityID": "CVE-2026-12345",
                            "PkgName": "golang.org/x/crypto",
                            "InstalledVersion": "v0.25.0",
                            "FixedVersion": "v0.31.0",
                            "Severity": "HIGH",
                        }
                    ],
                }
            ]
        }
        self._tao_docker_gia(f"print({json.dumps(ket_qua_trivy)!r})\n")
        ma, out, _ = self._chay(["rest_server"])
        self.assertEqual(ma, 1)
        self.assertIn("CVE-2026-12345", out)
        self.assertIn("golang.org/x/crypto", out)
        self.assertIn("v0.25.0", out)
        self.assertIn("v0.31.0", out)
        self.assertIn("1 lỗ hổng (0 CRITICAL, 1 HIGH)", out)

    def test_critical_xep_truoc_va_gop_trung(self) -> None:
        ket_qua_trivy = {
            "Results": [
                {
                    "Target": "target-1",
                    "Vulnerabilities": [
                        {
                            "VulnerabilityID": "CVE-2026-00001",
                            "PkgName": "openssl",
                            "InstalledVersion": "3.0.1",
                            "FixedVersion": "3.0.9",
                            "Severity": "HIGH",
                        },
                        {
                            "VulnerabilityID": "CVE-2026-99999",
                            "PkgName": "stdlib",
                            "InstalledVersion": "1.22.0",
                            "FixedVersion": "1.22.6",
                            "Severity": "CRITICAL",
                        },
                    ],
                },
                {
                    "Target": "target-2",
                    "Vulnerabilities": [
                        # Trùng (CVE, gói, bản đang có) với bản ghi trên → phải gộp làm 1 dòng
                        {
                            "VulnerabilityID": "CVE-2026-00001",
                            "PkgName": "openssl",
                            "InstalledVersion": "3.0.1",
                            "FixedVersion": "3.0.9",
                            "Severity": "HIGH",
                        }
                    ],
                },
            ]
        }
        self._tao_docker_gia(f"print({json.dumps(ket_qua_trivy)!r})\n")
        ma, out, _ = self._chay(["rest_server"])
        self.assertEqual(ma, 1)
        vt_crit = out.index("CVE-2026-99999")
        vt_high = out.index("CVE-2026-00001")
        self.assertLess(vt_crit, vt_high, "CRITICAL phải được xếp trước HIGH")
        self.assertEqual(out.count("CVE-2026-00001"), 1, "Bản ghi trùng (CVE, gói, đang có) phải được gộp")
        self.assertIn("2 lỗ hổng (1 CRITICAL, 1 HIGH)", out)

    def test_docker_loi_hoac_khong_co_hoac_qua_gio_tra_2(self) -> None:
        # 1) docker trả mã khác 0
        self._tao_docker_gia("sys.stderr.write('pull access denied\\n')\nsys.exit(125)\n")
        ma, out, err = self._chay(["rest_server"])
        self.assertEqual(ma, 2)
        self.assertIn("không quét được", out)
        self.assertIn("125", err)

        # 2) docker chạy quá thời gian chờ
        self._tao_docker_gia("time.sleep(5 if sys.argv[1] == 'run' else 0)\n")
        ma_timeout, _, err_timeout = self._chay(["rest_server"], timeout=1)
        self.assertEqual(ma_timeout, 2)
        self.assertIn("quá thời gian", err_timeout)
        chay, don = self._doc_cac_lan_goi_docker()[-2:]
        self.assertEqual(don, ["rm", "-f", "-v", chay[chay.index("--name") + 1]], "Hết giờ phải dừng đúng container đã mở")

        # Docker treo hẳn, lệnh dọn cũng không chạy được: vẫn là "không quét được", không phải "có lỗ hổng"
        that = qi.subprocess.run
        def treo(lenh, **kw):
            raise qi.subprocess.TimeoutExpired(lenh, kw.get("timeout"))
        qi.subprocess.run = treo
        self.addCleanup(setattr, qi.subprocess, "run", that)
        ma_treo, out_treo, _ = self._chay(["rest_server"], timeout=1)
        qi.subprocess.run = that
        self.assertEqual(ma_treo, 2)
        self.assertIn("không quét được", out_treo)

        # 3) không có docker trong PATH
        thu_muc_rong = os.path.join(self.d, "empty-path")
        os.makedirs(thu_muc_rong)
        os.environ["PATH"] = thu_muc_rong
        ma_thieu, _, err_thieu = self._chay(["rest_server"])
        self.assertEqual(ma_thieu, 2)
        self.assertIn("không chạy được docker", err_thieu)

    def test_json_hong_tra_2(self) -> None:
        self._tao_docker_gia("print('{json-bi-cat-ngang')\n")
        ma, out, err = self._chay(["rest_server"])
        self.assertEqual(ma, 2)
        self.assertIn("không quét được", out)
        self.assertIn("JSON", err)

    def test_results_rong_hoac_thieu_tra_2(self) -> None:
        for mau_khong_nhan_dien in ({"Results": []}, {}, {"Results": None}):
            self._tao_docker_gia(f"print({json.dumps(mau_khong_nhan_dien)!r})\n")
            ma, out, _ = self._chay(["rest_server"])
            self.assertEqual(ma, 2, f"Phải trả 2 cho {mau_khong_nhan_dien}")
            self.assertIn("không quét được", out)

    def test_image_thieu_digest_hoac_thieu_khoa_tra_2(self) -> None:
        self._tao_docker_gia("print('{\"Results\": [{\"Target\": \"x\"}]}')\n")
        for khoa in ("thieu_digest", "digest_ngan", "khoa_khong_ton_tai"):
            ma, out, _ = self._chay([khoa])
            self.assertEqual(ma, 2, f"Khóa {khoa} phải trả mã 2")
            self.assertIn("không quét được", out)
        self.assertEqual(self._doc_cac_lan_goi_docker(), [], "Image thiếu digest không được phép gọi docker")

    def test_nhieu_image_uu_tien_2_thang_1_thang_0_va_van_quet_het(self) -> None:
        # docker giả: nếu đối số cuối là IMAGE_HOP_LE_1 thì sạch (0), IMAGE_HOP_LE_2 thì có HIGH (1)
        kich_ban = f"""
        img = sys.argv[-1]
        if img == {IMAGE_HOP_LE_1!r}:
            print({json.dumps({"Results": [{"Target": "a", "Vulnerabilities": []}]})!r})
        else:
            print({json.dumps({"Results": [{"Target": "b", "Vulnerabilities": [{"VulnerabilityID": "CVE-2026-22222", "PkgName": "pkg", "InstalledVersion": "1.0", "Severity": "HIGH"}]}]})!r})
        """
        self._tao_docker_gia(kich_ban)

        # 1 thắng 0
        ma_1, out_1, _ = self._chay(["rest_server", "caddy"])
        self.assertEqual(ma_1, 1)
        self.assertEqual(len(self._doc_cac_lan_goi_docker()), 2)
        self.assertIn("CVE-2026-22222", out_1)

        # 2 thắng 1 thắng 0, nhưng vẫn quét hết các image hợp lệ đứng sau
        ma_2, out_2, _ = self._chay(["thieu_digest", "rest_server", "caddy"])
        self.assertEqual(ma_2, 2)
        self.assertEqual(len(self._doc_cac_lan_goi_docker()), 4)  # thêm đủ 2 lần gọi cho rest_server và caddy
        self.assertIn("CVE-2026-22222", out_2)

    def test_thoat_markdown_an_toan(self) -> None:
        chuoi_doc_hai = "goi|chen<script>alert(1)</script>&`lenh`[link](https://evil.example)\ndong2\rdong3\x00\x1b[31m\\"
        ket_qua_trivy = {
            "Results": [
                {
                    "Target": "x",
                    "Vulnerabilities": [
                        {
                            "VulnerabilityID": "CVE-2026-77777",
                            "PkgName": chuoi_doc_hai,
                            "InstalledVersion": "1.0|2.0",
                            "FixedVersion": "<chưa&có>",
                            "Severity": "HIGH",
                        }
                    ],
                }
            ]
        }
        self._tao_docker_gia(f"print({json.dumps(ket_qua_trivy)!r})\n")
        ma, out, _ = self._chay(["rest_server"])
        self.assertEqual(ma, 1)

        dong_cve = [d for d in out.splitlines() if "CVE-2026-77777" in d]
        self.assertEqual(len(dong_cve), 1, "Xuống dòng trong dữ liệu không được làm vỡ dòng bảng Markdown")
        dong = dong_cve[0]

        self.assertNotIn("<script>", dong)
        self.assertNotIn("</script>", dong)
        self.assertNotIn("\x00", dong)
        self.assertNotIn("\x1b", dong)
        self.assertIn("&lt;script&gt;", dong)
        self.assertIn("&amp;", dong)
        self.assertIn("\\`lenh\\`", dong)
        self.assertIn("\\[link\\]", dong)
        self.assertIn("&lt;chưa&amp;có&gt;", dong)

        # Đếm số dấu '|' không bị thoát (không có số lẻ dấu '\' đứng ngay trước): bảng 5 cột phải có đúng 6 vách '|'
        vach_cot = [m.start() for m in re.finditer(r"(?<!\\)(?:\\\\)*\|", dong)]
        self.assertEqual(len(vach_cot), 6, f"Bảng 5 cột bị lệch số vách ngăn trên dòng: {dong}")

    def test_github_step_summary_duoc_ghi_noi_them(self) -> None:
        tep_summary = os.path.join(self.d, "step_summary.md")
        with open(tep_summary, "w", encoding="utf-8") as f:
            f.write("## Mục có sẵn\n\n")
        os.environ["GITHUB_STEP_SUMMARY"] = tep_summary

        ket_qua_trivy = {
            "Results": [
                {
                    "Target": "x",
                    "Vulnerabilities": [
                        {
                            "VulnerabilityID": "CVE-2026-55555",
                            "PkgName": "curl",
                            "InstalledVersion": "8.5.0",
                            "FixedVersion": "8.6.0",
                            "Severity": "CRITICAL",
                        }
                    ],
                }
            ]
        }
        self._tao_docker_gia(f"print({json.dumps(ket_qua_trivy)!r})\n")
        ma, out, _ = self._chay(["rest_server"])
        self.assertEqual(ma, 1)

        with open(tep_summary, encoding="utf-8") as f:
            noi_dung_summary = f.read()
        self.assertTrue(noi_dung_summary.startswith("## Mục có sẵn\n\n"), "Phải ghi nối thêm, không xóa nội dung cũ")
        self.assertIn("CVE-2026-55555", noi_dung_summary)
        self.assertIn(out.strip(), noi_dung_summary)

    def test_tham_so_docker_khoa_quyen_va_khong_gan_docker_sock(self) -> None:
        self._tao_docker_gia("print('{\"Results\": [{\"Target\": \"x\"}]}')\n")
        ma, _, _ = self._chay(["rest_server"])
        self.assertEqual(ma, 0)

        cac_lan = self._doc_cac_lan_goi_docker()
        self.assertEqual(len(cac_lan), 1)
        tham_so = cac_lan[0]

        for co_bat_buoc in (
            "run",
            "--rm",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true",
            "--pids-limit=512",
            "--read-only",
            qi.TRIVY,
            "image",
            "--quiet",
            "--severity",
            "HIGH,CRITICAL",
            "--format",
            "json",
            IMAGE_HOP_LE_1,
        ):
            self.assertIn(co_bat_buoc, tham_so)

        # Kiểm cặp cờ có đối số đi kèm
        self.assertIn("--user", tham_so)
        self.assertEqual(tham_so[tham_so.index("--user") + 1], "65534:65534")
        self.assertEqual(tham_so.count("--mount"), 1)   # chỉ một volume ẩn danh, không gắn đường dẫn nào của máy chủ
        self.assertEqual(tham_so[tham_so.index("--mount") + 1], "type=volume,dst=/tmp")
        self.assertIn("--scanners", tham_so)
        self.assertEqual(tham_so[tham_so.index("--scanners") + 1], "vuln")

        # Quét đúng kiến trúc của Box, kể cả khi chạy trên máy ARM: cờ cho container Trivy và cờ cho image được quét
        self.assertEqual([tham_so[i + 1] for i, x in enumerate(tham_so) if x == "--platform"], ["linux/amd64"] * 2)
        self.assertLess(300, int(tham_so[tham_so.index("--timeout") + 1].rstrip("s")))
        self.assertLess(int(tham_so[tham_so.index("--timeout") + 1].rstrip("s")), qi.TIMEOUT_GIAY)

        toan_bo = " ".join(tham_so)
        self.assertNotIn("docker.sock", toan_bo)
        for co_cam in ("-v", "--volume", "--privileged"):
            self.assertNotIn(co_cam, tham_so)


class CauHinhRenovateVaWorkflowTest(unittest.TestCase):
    def test_hang_trivy_ghim_tag_va_digest_tren_mot_dong_rieng(self) -> None:
        self.assertRegex(
            qi.TRIVY,
            r"^ghcr\.io/aquasecurity/trivy:[0-9]+\.[0-9]+\.[0-9]+@sha256:[0-9a-f]{64}$",
        )
        with open(DUONG_DAN_SCRIPT, encoding="utf-8") as f:
            cac_dong_trivy = [d.rstrip("\r\n") for d in f if d.startswith("TRIVY")]
        self.assertEqual(cac_dong_trivy, [f'TRIVY = "{qi.TRIVY}"'])

    def test_doc_duoc_group_vars_that_cua_box(self) -> None:
        bang = qi.doc_bang_image(os.path.join(GOC, "box", "ansible", "group_vars", "all.yml"))
        self.assertIn("rest_server", bang)
        for khoa, img in bang.items():
            self.assertRegex(img, qi.MAU_IMAGE_GHIM, f"Image của {khoa} trong group_vars/all.yml không khớp mẫu ghim")

    def test_renovate_khop_hang_trivy_va_chan_tu_gop(self) -> None:
        if not os.path.exists(os.path.join(GOC, "renovate.json")):
            self.skipTest("gói phát hành không kèm renovate.json")
        with open(os.path.join(GOC, "renovate.json"), encoding="utf-8") as f:
            cau_hinh = json.load(f)
        with open(DUONG_DAN_SCRIPT, encoding="utf-8") as f:
            noi_dung_script = f.read()

        # 1) packageRules: automerge=false, dependencyDashboardApproval=true cho scripts/quet-image.py
        luat_trivy = [
            r for r in cau_hinh.get("packageRules", []) if "scripts/quet-image.py" in r.get("matchFileNames", [])
        ]
        self.assertEqual(len(luat_trivy), 1, "Thiếu packageRule riêng cho scripts/quet-image.py trong renovate.json")
        self.assertIs(luat_trivy[0].get("automerge"), False)
        self.assertIs(luat_trivy[0].get("dependencyDashboardApproval"), True)

        # 2) customManagers regex khớp đúng tệp và trích xuất đúng depName, currentValue, currentDigest
        quan_ly = [
            m
            for m in cau_hinh.get("customManagers", [])
            if m.get("customType") == "regex"
            and any(
                re.search(p.strip("/"), "scripts/quet-image.py")
                for p in m.get("managerFilePatterns", [])
            )
        ]
        self.assertEqual(len(quan_ly), 1, "Thiếu customManager regex cho scripts/quet-image.py")
        self.assertEqual(quan_ly[0].get("datasourceTemplate"), "docker")

        ds_mau = quan_ly[0].get("matchStrings", [])
        self.assertEqual(len(ds_mau), 1)
        # Chuyển cú pháp named group (?<ten>...) của Renovate/RE2 sang (?P<ten>...) của Python re
        mau_py = re.sub(r"\(\?<([A-Za-z_][A-Za-z0-9_]*)>", r"(?P<\1>", ds_mau[0])
        khop = list(re.finditer(mau_py, noi_dung_script))   # Renovate không bật cờ nhiều dòng: ^ và $ là đầu/cuối cả tệp
        self.assertEqual(len(khop), 1, "Regex trong renovate.json phải khớp đúng 1 lần trên scripts/quet-image.py")

        nhom = khop[0].groupdict()
        self.assertEqual(nhom["depName"], "ghcr.io/aquasecurity/trivy")
        self.assertEqual(f"{nhom['depName']}:{nhom['currentValue']}@{nhom['currentDigest']}", qi.TRIVY)

    def test_workflow_quet_image_dung_sha_checkout_va_quyen_toi_thieu(self) -> None:
        if not os.path.exists(os.path.join(GOC, ".github", "workflows")):
            self.skipTest("gói phát hành không kèm .github/workflows")
        with open(os.path.join(GOC, ".github", "workflows", "ci.yml"), encoding="utf-8") as f:
            ci_yml = f.read()
        with open(os.path.join(GOC, ".github", "workflows", "quet-image.yml"), encoding="utf-8") as f:
            wf_yml = f.read()

        sha_ci = re.search(r"uses:\s*(actions/checkout@[0-9a-f]{40})", ci_yml)
        self.assertIsNotNone(sha_ci)
        assert sha_ci is not None
        self.assertIn(sha_ci.group(1), wf_yml, "quet-image.yml phải ghim đúng SHA actions/checkout như ci.yml")
        self.assertIn("persist-credentials: false", wf_yml)
        self.assertIn("contents: read", wf_yml)
        self.assertIn("ubuntu-24.04", wf_yml)
        self.assertIn("timeout-minutes:", wf_yml)
        self.assertIn("schedule:", wf_yml)
        self.assertIn("workflow_dispatch:", wf_yml)
        self.assertNotIn("pull_request:", wf_yml)


if __name__ == "__main__":
    unittest.main()
