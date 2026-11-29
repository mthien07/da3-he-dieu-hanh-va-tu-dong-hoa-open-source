#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm thử mô-đun giao tiếp NetBird REST API (onebee-netbird-api.py) bằng máy chủ HTTP giả nội bộ."""
import http.server
import json
import os
import socketserver
import stat
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
API_SCRIPT = os.path.join(ROOT, "box/ansible/roles/box-stack/files/onebee-netbird-api.py")
TOKEN_THAT = "nbp_secret_token_khong_duoc_lo_ra_ngoai_12345"


class NetBirdApiGia(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class BoXuLyGia(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _kiem_auth(self):
        auth = self.headers.get("Authorization", "")
        self.server.calls.append((self.command, self.path, auth))
        if self.server.redirect_to:
            self.send_response(302)
            self.send_header("Location", self.server.redirect_to)
            self.end_headers()
            return False
        if auth != f"Token {self.server.expected_token}":
            self._tra_json(401, {"message": f"invalid token {auth}"})
            return False
        return True

    def _tra_json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._kiem_auth():
            return
        if self.server.fail_get:
            self._tra_json(self.server.fail_get, {"message": "server loi"})
            return
        if self.path == "/api/groups":
            self._tra_json(200, self.server.groups)
        elif self.path == "/api/peers":
            self._tra_json(200, self.server.peers)
        else:
            self._tra_json(404, {"message": "not found"})

    def do_POST(self):
        if not self._kiem_auth():
            return
        dai = int(self.headers.get("Content-Length") or "0")
        raw = self.rfile.read(dai).decode("utf-8") if dai else "{}"
        if self.path == "/api/setup-keys":
            self.server.last_setup_key_req = json.loads(raw)
            if self.server.fail_post:
                self._tra_json(self.server.fail_post, {"message": "tao khoa that bai"})
                return
            self._tra_json(200, {"id": "sk_01", "key": self.server.next_key})
        else:
            self._tra_json(404, {"message": "not found"})

    def do_DELETE(self):
        if not self._kiem_auth():
            return
        if self.server.fail_delete:
            self._tra_json(self.server.fail_delete, {"message": "xoa that bai"})
            return
        if not self.path.startswith("/api/peers/"):
            self._tra_json(404, {"message": "not found"})
            return
        pid = self.path[len("/api/peers/"):]
        truoc = len(self.server.peers)
        self.server.peers = [p for p in self.server.peers if p.get("id") != pid]
        if len(self.server.peers) == truoc:
            self._tra_json(404, {"message": "not found"})
            return
        self.server.deleted_ids.append(pid)
        self.send_response(204)
        self.end_headers()


class TestNetBirdApi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = self.tmp.name
        self.conf = os.path.join(self.t, "netbird-api")
        self.srv = NetBirdApiGia(("127.0.0.1", 0), BoXuLyGia)
        self.srv.expected_token = TOKEN_THAT
        self.srv.groups = [{"id": "grp_ct", "name": "congtac"}, {"id": "grp_kt", "name": "kythuat"}]
        self.srv.peers = [
            {"id": "p_box", "name": "box", "dns_label": "box.netbird.cloud", "ip": "100.92.1.5"},
            {"id": "p_kt01", "name": "ketoan-01", "dns_label": "ketoan-01.netbird.cloud", "ip": "100.92.1.7"},
            {"id": "p_kho", "name": "kho-02", "hostname": "kho-02", "ip": "100.92.1.8/16"},
        ]
        self.srv.calls = []
        self.srv.deleted_ids = []
        self.srv.last_setup_key_req = None
        self.srv.next_key = "ABCDEF12-3456-7890-ABCD-EF1234567890"
        self.srv.redirect_to = ""
        self.srv.fail_get = 0
        self.srv.fail_post = 0
        self.srv.fail_delete = 0
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.api_url = f"http://127.0.0.1:{self.srv.server_port}"
        self.ghi_conf(TOKEN_THAT, "grp_ct", self.api_url)

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def ghi_conf(self, token=TOKEN_THAT, group_id="grp_ct", api_url=None):
        with open(self.conf, "w", encoding="utf-8") as f:
            f.write(f"TOKEN={token}\nGROUP_ID={group_id}\nAPI_URL={api_url if api_url is not None else self.api_url}\n")
        os.chmod(self.conf, 0o600)

    def chay(self, *args, http_local="1", env_extra=None, stdin_text=None):
        env = dict(os.environ, ONEBEE_NETBIRD_API_CONF=self.conf)
        if http_local is not None:
            env["ONEBEE_NETBIRD_API_CHO_PHEP_HTTP_LOCAL"] = http_local
        else:
            env.pop("ONEBEE_NETBIRD_API_CHO_PHEP_HTTP_LOCAL", None)
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            [sys.executable, API_SCRIPT, *args],
            input=stdin_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=15,
        )

    def test_kiem_tra_va_ds_nhom(self):
        r = self.chay("kiem-tra")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("congtac", r.stdout)
        self.assertIn("grp_ct", r.stdout)
        self.assertNotIn(TOKEN_THAT, r.stdout + r.stderr)

        r = self.chay("ds-nhom", "--url", self.api_url, env_extra={"ONEBEE_NETBIRD_TOKEN": TOKEN_THAT})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines(), ["grp_ct\tcongtac", "grp_kt\tkythuat"])

        # đọc token từ stdin
        r = self.chay("ds-nhom", "--url", self.api_url, stdin_text=TOKEN_THAT + "\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("grp_ct\tcongtac", r.stdout)

        # Group ID không tồn tại → lỗi
        self.ghi_conf(group_id="grp_khong_co")
        r = self.chay("kiem-tra")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("grp_khong_co", r.stderr)

    def test_tao_khoa_stdout_va_ghi_tep_0600(self):
        r = self.chay("tao-khoa", "ketoan-01", "--het-giay", "600")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), self.srv.next_key)
        req = self.srv.last_setup_key_req
        self.assertEqual(req["type"], "one-off")
        self.assertEqual(req["expires_in"], 600)
        self.assertEqual(req["revoked"], False)
        self.assertEqual(req["auto_groups"], ["grp_ct"])
        self.assertEqual(req["usage_limit"], 1)
        self.assertEqual(req["ephemeral"], False)
        self.assertTrue(req["name"].startswith("onebee-ketoan-01-"))

        # --ghi-tep: không in key ra stdout, tệp quyền 0600
        tep = os.path.join(self.t, "setup.key")
        r = self.chay("tao-khoa", "ketoan-01", "--ghi-tep", tep)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(self.srv.next_key, r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout), {"id": "sk_01", "het_giay": 600})
        self.assertEqual(stat.S_IMODE(os.stat(tep).st_mode), 0o600)
        with open(tep, encoding="utf-8") as f:
            self.assertEqual(f.read().strip(), self.srv.next_key)

        # liên kết mềm → từ chối
        sym = os.path.join(self.t, "sym.key")
        os.symlink(os.path.join(self.t, "dich.key"), sym)
        r = self.chay("tao-khoa", "ketoan-01", "--ghi-tep", sym)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.t, "dich.key")))

    def test_tim_peer_ten_ngan_ip_bo_qua_va_trung_ten(self):
        r = self.chay("tim-peer", "ketoan-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "p_kt01\t100.92.1.7\tketoan-01")

        # strip /16 trên hostname peer
        r = self.chay("tim-peer", "kho-02")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "p_kho\t100.92.1.8\tkho-02")

        # --bo-qua-ip bỏ qua chính Box dù khớp tên "box"
        r = self.chay("tim-peer", "box", "--bo-qua-ip", "100.92.1.5")
        self.assertEqual(r.returncode, 3)

        # 0 kết quả → exit 3
        self.assertEqual(self.chay("tim-peer", "khong-ton-tai").returncode, 3)

        # >1 kết quả trùng tên → exit 4 (không tự đoán), tìm theo --ip vẫn ra
        self.srv.peers.append({"id": "p_kt01_b", "name": "ketoan-01", "ip": "100.92.1.99"})
        self.assertEqual(self.chay("tim-peer", "ketoan-01").returncode, 4)
        r = self.chay("tim-peer", "ketoan-01", "--ip", "100.92.1.99")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "p_kt01_b\t100.92.1.99\tketoan-01")

    def test_xoa_peer_theo_ip_idempotent_va_tu_choi_xoa_box(self):
        # trùng tên nhưng truyền --ip không tồn tại → thoát 0, không xóa nhầm p_kt01
        r = self.chay("xoa-peer", "ketoan-01", "--ip", "100.92.1.222", "--bo-qua-ip", "100.92.1.5")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.srv.deleted_ids, [])

        # xóa đúng IP
        r = self.chay("xoa-peer", "ketoan-01", "--ip", "100.92.1.7", "--bo-qua-ip", "100.92.1.5")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.srv.deleted_ids, ["p_kt01"])
        # xóa lại lần hai → idempotent
        r = self.chay("xoa-peer", "ketoan-01", "--ip", "100.92.1.7")
        self.assertEqual(r.returncode, 0, r.stderr)

        # từ chối xóa chính Box
        self.srv.calls.clear()
        r = self.chay("xoa-peer", "box", "--ip", "100.92.1.5", "--bo-qua-ip", "100.92.1.5")
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue(all(c[0] != "DELETE" for c in self.srv.calls))

    def test_bao_mat_url_chuyen_huong_che_token_va_loi_http(self):
        # Chặn http:// khi chưa bật cờ kiểm thử nội bộ
        r = self.chay("kiem-tra", http_local=None)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("https://", r.stderr)

        # Chặn http:// tới host ngoài dù có cờ nội bộ
        self.ghi_conf(api_url="http://evil.example")
        r = self.chay("kiem-tra")
        self.assertNotEqual(r.returncode, 0)

        # Chặn redirect 302 để không gửi kèm Authorization sang đích khác
        self.ghi_conf(api_url=self.api_url)
        self.srv.redirect_to = "https://other.example/steal"
        r = self.chay("kiem-tra")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("302", r.stderr)
        self.assertEqual(len(self.srv.calls), 1)

        # Token bị che khỏi thông báo lỗi (ngay cả khi 401 echo lại token)
        self.srv.redirect_to = ""
        self.srv.expected_token = "other_token"
        r = self.chay("kiem-tra")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn(TOKEN_THAT, r.stdout + r.stderr)
        self.assertIn("***", r.stderr)

        # HTTP 500 / mất kết nối
        self.srv.expected_token = TOKEN_THAT
        self.srv.fail_get = 500
        self.assertNotEqual(self.chay("kiem-tra").returncode, 0)
        self.srv.fail_get = 0
        self.ghi_conf(api_url="http://127.0.0.1:1")
        self.assertNotEqual(self.chay("kiem-tra", env_extra={"ONEBEE_NETBIRD_API_TIMEOUT": "1"}).returncode, 0)


if __name__ == "__main__":
    unittest.main()
