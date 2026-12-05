#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm scripts/kiem-commit.sh: tiêu đề commit mới (sau tag mốc) và tiêu đề PR phải theo Conventional Commits.
Chạy script thật trên một kho git tạm. Chạy: python3 -m unittest tests/desktop/test_kiem_commit.py"""
import os
import shutil
import subprocess
import tempfile
import unittest

GOC = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
SCRIPT = os.path.join(GOC, "scripts/kiem-commit.sh")


class KiemCommit(unittest.TestCase):
    def setUp(self):
        if shutil.which("git") is None:
            self.skipTest("thiếu git")
        self.tmp = tempfile.mkdtemp(prefix="onebee-kiem-commit-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        os.makedirs(os.path.join(self.tmp, "scripts"))
        shutil.copy(SCRIPT, os.path.join(self.tmp, "scripts/kiem-commit.sh"))
        self.git("init", "-q", "-b", "main")
        self.commit("2.3.2: tiêu đề phát hành kiểu cũ")   # trước mốc: không xét
        self.git("tag", "v2.3.3")

    def git(self, *lenh):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *lenh],
                              cwd=self.tmp, check=True, capture_output=True, text=True)

    def commit(self, tieu_de):
        self.git("commit", "-q", "--allow-empty", "-m", tieu_de)

    def chay(self, *doi_so, **moi_truong):
        env = {k: v for k, v in os.environ.items() if k != "KIEM_TIEU_DE"}
        env.update(moi_truong)
        return subprocess.run(["bash", "scripts/kiem-commit.sh", *doi_so], cwd=self.tmp,
                              capture_output=True, text=True, env=env, timeout=60)

    def test_commit_dung_quy_uoc_thi_dat(self):
        for t in ("docs: cập nhật lộ trình", "fix(box): sửa tường lửa", "feat(so-dieu-hanh)!: đổi API", "chore(phat-hanh): 2.3.4"):
            self.commit(t)
        kq = self.chay()
        self.assertEqual(kq.returncode, 0, kq.stdout + kq.stderr)
        self.assertIn("Đạt", kq.stdout)

    def test_commit_sai_quy_uoc_thi_truot_va_neu_ten(self):
        self.commit("docs: đúng")
        self.commit("Update documentation by removing limitations section")
        kq = self.chay()
        self.assertEqual(kq.returncode, 1)
        self.assertIn("Update documentation by removing limitations section", kq.stderr)
        self.assertIn("CONTRIBUTING.md", kq.stderr)

    def test_commit_truoc_moc_khong_xet(self):
        kq = self.chay()
        self.assertEqual(kq.returncode, 0, kq.stdout + kq.stderr)

    def test_bo_qua_commit_gop(self):
        self.git("checkout", "-q", "-b", "nhanh")
        self.commit("fix: trên nhánh")
        self.git("checkout", "-q", "main")
        self.commit("docs: trên main")
        self.git("merge", "-q", "--no-ff", "-m", "Merge branch 'nhanh'", "nhanh")
        kq = self.chay()
        self.assertEqual(kq.returncode, 0, kq.stdout + kq.stderr)

    def test_tieu_de_pr_sai_thi_truot(self):
        kq = self.chay(KIEM_TIEU_DE="Update README.md")
        self.assertEqual(kq.returncode, 1)
        self.assertIn("tiêu đề PR", kq.stderr)

    def test_tieu_de_pr_dung_thi_dat(self):
        kq = self.chay(KIEM_TIEU_DE="docs: sửa README")
        self.assertEqual(kq.returncode, 0, kq.stdout + kq.stderr)

    def test_khoang_commit_tuy_chon(self):
        self.commit("Sai quy ước")
        self.commit("docs: đúng")
        self.assertEqual(self.chay("HEAD~1..HEAD").returncode, 0)
        self.assertEqual(self.chay("v2.3.3..HEAD").returncode, 1)


if __name__ == "__main__":
    unittest.main()
