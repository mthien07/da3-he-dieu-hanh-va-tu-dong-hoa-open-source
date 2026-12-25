#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm kênh quản trị (trang Quản trị đơn vị → Node-RED → tệp yêu cầu → onebee-box xu-ly-quan-tri) mà KHÔNG cần Box thật:
- phía root: dựng onebee-box từ mẫu .j2, /api/toi giả bằng HTTP trên máy (ONEBEE_QT_API), kiểm root tự xác minh phiên, danh sách việc,
  đọc tệp an toàn, nhật ký không bí mật, dọn tệp cũ (cần bash 4+: chạy trong container Ubuntu 24.04);
- trang web: chạy so-dieu-hanh-quan-tri.js THẬT bằng DOM giả (cần node);
- bộ cài: tệp được chép, dịch vụ theo dõi đúng thư mục.
Chạy: python3 -m unittest tests.box.test_onebee_quan_tri"""
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import jinja2
import yaml

BASH = shutil.which("bash") or "bash"
NODE = shutil.which("node")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
STACK = os.path.join(ROOT, "box/ansible/roles/box-stack")
FLEET = os.path.join(ROOT, "box/ansible/roles/box-fleet")


def bash_du_moi():
    try:
        r = subprocess.run([BASH, "-c", "echo ${BASH_VERSINFO[0]}"], capture_output=True, text=True, timeout=10)
        return int(r.stdout.strip() or 0) >= 4
    except (OSError, ValueError):
        return False


DOCKER_GIA = r"""printf '%s\n' "$*" >>"${ONEBEE_OUT}/docker.log"
if [[ "$*" == "exec onebee-authelia authelia crypto hash generate argon2 --random --random.length 16 --random.charset alphanumeric" ]]; then
  printf 'Random Password: MkTam%05dx9Zq7W\n' "${RANDOM}"
  echo 'Digest: $argon2id$v=19$m=65536,t=3,p=4$c2FsdHNhbHRzYWx0$aGFzaGhhc2hoYXNoaGFzaGhhc2hoYXNoaGFzaA'
fi
exit 0"""

THONG_BAO = """Date: 2026-11-15 03:09:44.433254839 +0000 UTC m=+16.108476361
Recipient: {thuy thuy@kiem-thu.onebee.internal}
Subject: Confirm your identity

The following one-time code should only be used in the prompt displayed in your browser.

----------------------------------------

K7PX2M9Q

----------------------------------------
"""


class ApiToiGia(BaseHTTPRequestHandler):
    """Giả Caddy + cầu nối danh tính: GET /api/toi trả danh tính theo cookie phiên; ghi lại mọi lời hỏi."""
    NGUOI = {"phien-binh": {"ten": "binh", "vai_tro": "quan_ly"}, "phien-thuy": {"ten": "thuy", "vai_tro": "ky_thuat"},
             "phien-an": {"ten": "an", "vai_tro": "nhan_vien"},
             # Dạng mã phiên Authelia 4.39 sinh thật: có cả dấu "#"
             "Xk3#aB9q#Lm2pQ7#vW4zR8sT1uY6nC0d": {"ten": "binh", "vai_tro": "quan_ly"}}
    hoi = []
    khi_hoi = None  # hàm gọi một lần ở lời hỏi kế tiếp (giả một yêu cầu mới tới đúng lúc root đang xử lý)

    def log_message(self, *a):
        pass

    def do_GET(self):
        type(self).hoi.append({"duong": self.path, "cookie": self.headers.get("Cookie"), "host": self.headers.get("Host")})
        viec, type(self).khi_hoi = type(self).khi_hoi, None
        if viec:
            viec()
        cookie = dict(c.strip().split("=", 1) for c in (self.headers.get("Cookie") or "").split(";") if "=" in c)
        nguoi = self.NGUOI.get(cookie.get("authelia_session")) if self.path == "/api/toi" else None
        b = json.dumps(nguoi or {}).encode()
        self.send_response(200 if nguoi else 401)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


@unittest.skipUnless(bash_du_moi(), "cần bash 4+ (chạy trong container Ubuntu 24.04)")
class KenhQuanTriRoot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = cls.t = cls.tmp.name
        for d in ("lib", "bin", "secrets/ca", "ssh", "box/quy-trinh", "data/authelia", "log", "run", "out", "etc", "varlib"):
            os.makedirs(f"{t}/{d}", exist_ok=True)
        cls.api = ThreadingHTTPServer(("127.0.0.1", 0), ApiToiGia)
        threading.Thread(target=cls.api.serve_forever, daemon=True).start()
        cls.env = dict(os.environ, PATH=f"{t}/bin{os.pathsep}{os.environ['PATH']}", PYTHONUTF8="1", ONEBEE_TEST_RUN_DIR=f"{t}/run",
                       ONEBEE_QT_API=f"http://127.0.0.1:{cls.api.server_port}", ONEBEE_OUT=f"{t}/out",
                       ONEBEE_QT_CHO_TRANG="0")   # systemd-run giả chạy việc nền ngay: không chờ trang đọc kết quả
        gia = lambda ten, than: (open(f"{t}/bin/{ten}", "w", encoding="utf-8").write(f"#!/usr/bin/env bash\n{than}\n"),
                                 os.chmod(f"{t}/bin/{ten}", 0o755))
        gia("flock", "exit 0")
        gia("chown", "exit 0")
        gia("chmod", "exit 0")
        for lenh in ("groupadd", "useradd", "smbcontrol", "pdbedit"):
            gia(lenh, "exit 0")
        gia("getent", "exit 0")
        gia("smbpasswd", 'cat >/dev/null; echo "$*" >> "${ONEBEE_OUT}/smbpasswd.log"')
        gia("docker", DOCKER_GIA)
        for lenh in ("htpasswd", "ssh-keygen", "mountpoint"):
            gia(lenh, 'echo "$*" >> "${ONEBEE_OUT}/' + lenh + '.log"')
        # curl giả cho Telegram: ghi lại tham số dòng lệnh và cấu hình đọc từ stdin, trả lời theo ${ONEBEE_OUT}/tg-tra
        gia("curl", 'echo "$*" >> "${ONEBEE_OUT}/curl-argv.log"\ncat >> "${ONEBEE_OUT}/curl-stdin.log"\n'
                    'cat "${ONEBEE_OUT}/tg-tra" 2>/dev/null || echo \'{"ok":true,"result":{}}\'')
        # systemd-run giả. Có ${ONEBEE_OUT}/hoan-nen thì chỉ ghi lại mã việc (như systemd thật: việc nền chạy SAU khi xu-ly-quan-tri
        # đã dọn tệp tạm); không có thì chạy ngay lệnh onebee-box của thư mục thử
        gia("systemd-run", f'echo "$*" >> "${{ONEBEE_OUT}}/systemd-run.log"\nwhile [[ "$1" == -* ]]; do shift; done\nshift\n'
                           f'if [[ -e "${{ONEBEE_OUT}}/hoan-nen" ]]; then echo "$2" > "${{ONEBEE_OUT}}/nen-cho"; exit 0; fi\n'
                           f'bash "{t}/bin/onebee-box" "$@"')
        json.dump([{"goi": "gnucash", "ten": "GnuCash"}, {"goi": "vlc", "ten": "VLC"}],
                  open(f"{t}/lib/danh-muc-phan-mem.json", "w", encoding="utf-8"))
        gia("install", 'd=0; a=()\n'
                       'while [[ $# -gt 0 ]]; do case "$1" in\n'
                       '  -d) d=1 ;; -m) shift ;; -[ogp]) shift ;; -*) ;;\n'
                       '  *) a+=("$1") ;; esac; shift; done\n'
                       'if [[ $d == 1 ]]; then mkdir -p "${a[@]}"; else cp "${a[0]}" "${a[1]}"; fi')
        shutil.copy(f"{STACK}/files/onebee-quan-tri.py", f"{t}/lib/onebee-quan-tri.py")
        shutil.copy(f"{ROOT}/box/ansible/roles/box-dinh-danh/files/onebee-nguoi-dung.py", f"{t}/lib/onebee-nguoi-dung.py")
        shutil.copy(f"{FLEET}/files/onebee-may-tram.py", f"{t}/lib/onebee-may-tram.py")
        cls.dung_lenh()

    @classmethod
    def tearDownClass(cls):
        cls.api.shutdown()
        cls.tmp.cleanup()

    @classmethod
    def dung_lenh(cls):
        v = yaml.safe_load(open(f"{ROOT}/box/ansible/group_vars/all.yml", encoding="utf-8"))
        t = cls.t
        v.update(onebee_box_secrets=f"{t}/secrets", onebee_box_ssh_dir=f"{t}/ssh", onebee_box_data=f"{t}/data", onebee_box_dir=f"{t}/box",
                 onebee_box_backup_repo=f"{t}/mnt/restic-box", onebee_box_ip="127.0.0.1", onebee_box_ma_don_vi="kiem-thu")
        env = jinja2.Environment(keep_trailing_newline=True)
        env.filters.update(to_json=lambda x: json.dumps(x, ensure_ascii=False), quote=shlex.quote, bool=bool)

        def sua(s):
            return (s.replace("#!/usr/bin/env bash\n", f'#!/usr/bin/env bash\nexport PATH="{t}/bin:$PATH"\n', 1)
                     .replace("/usr/local/lib/onebee-box", f"{t}/lib")
                     .replace("/var/log/onebee-box", f"{t}/log")
                     .replace("/run/onebee-box.lock", f"{t}/lock")
                     .replace("/etc/onebee-box/", f"{t}/etc/")
                     .replace("/var/lib/onebee-box", f"{t}/varlib")
                     .replace("[[ ${EUID} -eq 0 ]] ||", "[[ 1 -eq 1 ]] ||"))

        tpl = f"{STACK}/templates"
        for src, dst in (("onebee-box-common.sh.j2", "lib/common.sh"), ("onebee-box-sao-luu.sh.j2", "lib/sao-luu.sh"),
                         ("onebee-box-quan-tri.sh.j2", "lib/quan-tri.sh"), ("onebee-box-chan-doan.sh.j2", "lib/chan-doan.sh"),
                         ("onebee-box-phong-ban.sh.j2", "lib/phong-ban.sh"),
                         ("onebee-box.sh.j2", "bin/onebee-box")):
            out = sua(env.from_string(open(f"{tpl}/{src}", encoding="utf-8").read()).render(**v))
            open(f"{t}/{dst}", "w", encoding="utf-8").write(out)
        os.chmod(f"{t}/bin/onebee-box", 0o755)

    def setUp(self):
        for d in ("data/quan-tri-yeu-cau", "data/quan-tri-trang-thai", "run", "log", "out", "data/phong-ban-so", "data/phong-ban"):
            shutil.rmtree(f"{self.t}/{d}", ignore_errors=True)
            os.makedirs(f"{self.t}/{d}")
        ApiToiGia.hoi = []
        ApiToiGia.khi_hoi = None
        yaml.safe_dump({"users": {
            "binh": {"displayname": "binh", "password": "$argon2id$bi-mat-binh", "email": "b@x", "groups": ["quan_ly"], "disabled": False},
            "an": {"displayname": "an", "password": "$argon2id$bi-mat-an", "email": "a@x", "groups": ["nhan_vien"], "disabled": True},
            "thuy": {"displayname": "thuy", "password": "$argon2id$bi-mat-thuy", "email": "t@x", "groups": ["ke_toan"], "disabled": False},
            "_he-thong": {"displayname": "x", "password": "$argon2id$x", "email": "x@x", "groups": ["ky_thuat"]}}},
            open(f"{self.t}/data/authelia/users_database.yml", "w", encoding="utf-8"))

    def yeu_cau(self, viec="ds-nguoi", nguoi="binh", cookie="authelia_session=phien-binh", tham_so=None, id_=None, **them):
        id_ = id_ or os.urandom(16).hex()
        yc = {"id": id_, "viec": viec, "nguoi": nguoi, "cookie": cookie, "tham_so": tham_so or {}, "luc": int(time.time()), **them}
        json.dump(yc, open(f"{self.t}/data/quan-tri-yeu-cau/{id_}.json", "w", encoding="utf-8"))
        return id_

    def chay(self):
        r = subprocess.run([BASH, f"{self.t}/bin/onebee-box", "xu-ly-quan-tri"], capture_output=True, text=True, env=self.env,
                           cwd=self.t, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def ket_qua(self, id_):
        return json.load(open(f"{self.t}/data/quan-tri-yeu-cau/{id_}.ket-qua.json", encoding="utf-8"))

    def nhat_ky(self):
        p = f"{self.t}/log/quan-tri.log"
        return [json.loads(x) for x in open(p, encoding="utf-8")] if os.path.exists(p) else []

    def con_lai_trong_run(self):
        return [f for f in os.listdir(f"{self.t}/run/onebee-quan-tri") if f.startswith("onebee-qt-")]

    def test_quan_ly_xem_danh_sach_nguoi_dung_khong_lo_ban_bam(self):
        id_ = self.yeu_cau()
        self.chay()
        kq = self.ket_qua(id_)
        self.assertTrue(kq["thanh_cong"], kq)
        self.assertEqual(kq["du_lieu"], [{"ten": "an", "nhom": ["nhan_vien"], "da_khoa": True},
                                         {"ten": "binh", "nhom": ["quan_ly"], "da_khoa": False},
                                         {"ten": "thuy", "nhom": ["ke_toan"], "da_khoa": False}])
        self.assertEqual(kq["thong_bao"], "Đã tải danh sách người dùng.")
        tho = open(f"{self.t}/data/quan-tri-yeu-cau/{id_}.ket-qua.json", encoding="utf-8").read()
        self.assertNotIn("argon2", tho)
        # Root đã hỏi lại /api/toi bằng đúng cookie phiên kèm yêu cầu
        self.assertEqual([(h["duong"], h["cookie"]) for h in ApiToiGia.hoi], [("/api/toi", "authelia_session=phien-binh")])
        self.assertEqual(ApiToiGia.hoi[0]["host"], "box.kiem-thu.onebee.internal")

    def test_yeu_cau_toi_trong_luc_root_dang_xu_ly_duoc_lam_ngay_cung_luot(self):
        # systemd không gọi lại dịch vụ đang chạy khi thư mục đổi: root phải tự quét lại, không để yêu cầu chờ hẹn giờ 2 phút
        id1, id2 = self.yeu_cau(), os.urandom(16).hex()
        ApiToiGia.khi_hoi = lambda: self.yeu_cau(id_=id2)
        self.chay()
        self.assertTrue(self.ket_qua(id1)["thanh_cong"])
        self.assertTrue(self.ket_qua(id2)["thanh_cong"])

    def test_tep_yeu_cau_co_cookie_bi_xoa_va_khong_con_tep_tam(self):
        id_ = self.yeu_cau()
        self.chay()
        self.assertFalse(os.path.exists(f"{self.t}/data/quan-tri-yeu-cau/{id_}.json"))
        self.assertEqual(self.con_lai_trong_run(), [])
        for d in ("data/quan-tri-yeu-cau", "data/quan-tri-trang-thai", "log"):
            for f in os.listdir(f"{self.t}/{d}"):
                self.assertNotIn("phien-binh", open(f"{self.t}/{d}/{f}", encoding="utf-8").read(), f"{d}/{f}")

    def test_nhat_ky_ghi_ai_lam_gi_va_xuat_cho_trang_web(self):
        self.yeu_cau()
        self.yeu_cau(nguoi="an", cookie="authelia_session=phien-an")
        self.chay()
        dong = sorted(self.nhat_ky(), key=lambda d: d["nguoi"])
        self.assertEqual([(d["nguoi"], d["viec"], d["thanh_cong"]) for d in dong], [("an", "ds-nguoi", False), ("binh", "ds-nguoi", True)])
        xuat = json.load(open(f"{self.t}/data/quan-tri-trang-thai/nhat-ky.json", encoding="utf-8"))
        self.assertEqual(len(xuat["dong"]), 2)
        self.assertIsInstance(xuat["cap_nhat_luc"], int)

    def test_ma_phien_dang_that_cua_authelia_duoc_nhan_nguyen_ven(self):
        cookie = "authelia_session=Xk3#aB9q#Lm2pQ7#vW4zR8sT1uY6nC0d"
        id_ = self.yeu_cau(cookie=cookie)
        self.chay()
        self.assertTrue(self.ket_qua(id_)["thanh_cong"], self.ket_qua(id_))
        self.assertEqual([h["cookie"] for h in ApiToiGia.hoi], [cookie])

    def test_phien_khong_hop_le_khong_lam_gi(self):
        for nguoi, cookie, loi in (("thuy", "authelia_session=phien-binh", "không phải của người gửi"),
                                   ("an", "authelia_session=phien-an", "Chỉ quản lý hoặc kỹ thuật"),
                                   ("binh", "authelia_session=het-han", "không còn hiệu lực")):
            with self.subTest(nguoi=nguoi):
                id_ = self.yeu_cau(nguoi=nguoi, cookie=cookie)
                self.chay()
                kq = self.ket_qua(id_)
                self.assertFalse(kq["thanh_cong"])
                self.assertIn(loi, kq["thong_bao"])
                self.assertNotIn("du_lieu", kq)

    def test_viec_ngoai_danh_sach_hoac_tham_so_la_bi_tu_choi_truoc_khi_hoi_phien(self):
        for them in ({"viec": "xoay-khoa"}, {"viec": "ds-nguoi; reboot"}, {"tham_so": {"ten": "an"}}, {"tham_so": ["x"]},
                     {"nguoi": "binh;id"}, {"cookie": "khac=1"}, {"cookie": "authelia_session=a\nb"},
                     {"cookie": "authelia_session=a\rb"}, {"cookie": 'authelia_session="a"'}, {"cookie": "authelia_session=a b"},
                     {"cookie": "authelia_session=a\\b"}, {"cookie": "authelia_session=a,b"}, {"cookie": "authelia_session=a; khac=1"}):
            with self.subTest(them=them):
                id_ = self.yeu_cau(**them)
                self.chay()
                self.assertFalse(self.ket_qua(id_)["thanh_cong"])
        self.assertEqual(ApiToiGia.hoi, [])

    def test_tep_sai_dang_lien_ket_mem_va_ma_la_khong_lam_gi(self):
        d = f"{self.t}/data/quan-tri-yeu-cau"
        id_lon = self.yeu_cau(rac="x" * 20000)
        id_json = os.urandom(16).hex()
        open(f"{d}/{id_json}.json", "w").write("{khong phai json")
        id_sai = os.urandom(16).hex()
        json.dump({"id": "khac", "viec": "ds-nguoi"}, open(f"{d}/{id_sai}.json", "w"))
        bi_mat = f"{self.t}/bi-mat-ngoai.json"
        json.dump({"id": "x"}, open(bi_mat, "w"))
        id_lk = os.urandom(16).hex()
        os.symlink(bi_mat, f"{d}/{id_lk}.json")
        open(f"{d}/KHONG-HEX.json", "w").write("{}")
        self.chay()
        for id_ in (id_lon, id_json, id_sai):
            self.assertFalse(self.ket_qua(id_)["thanh_cong"], id_)
        self.assertFalse(os.path.lexists(f"{d}/{id_lk}.json"))
        self.assertFalse(os.path.exists(f"{d}/{id_lk}.ket-qua.json"))
        self.assertTrue(os.path.exists(bi_mat))   # tệp mà liên kết mềm trỏ tới không bị đụng
        self.assertEqual(ApiToiGia.hoi, [])

    def test_khong_xu_ly_lai_yeu_cau_da_co_ket_qua_va_don_tep_cu(self):
        d = f"{self.t}/data/quan-tri-yeu-cau"
        id_ = self.yeu_cau()
        json.dump({"id": id_, "thanh_cong": True}, open(f"{d}/{id_}.ket-qua.json", "w"))
        cu = os.urandom(16).hex()
        open(f"{d}/{cu}.ket-qua.json", "w").write("{}")
        os.utime(f"{d}/{cu}.ket-qua.json", (time.time() - 700, time.time() - 700))
        self.chay()
        self.assertEqual(ApiToiGia.hoi, [])
        self.assertFalse(os.path.exists(f"{d}/{cu}.ket-qua.json"))

    # ---- Người dùng ----
    def nguoi_dung(self):
        return yaml.safe_load(open(f"{self.t}/data/authelia/users_database.yml", encoding="utf-8"))["users"]

    def test_them_nguoi_tra_mat_khau_tam_mot_lan_khong_ghi_nhat_ky(self):
        id_ = self.yeu_cau("them-nguoi", tham_so={"ten": "lan", "nhom": "thu_kho"})
        self.chay()
        kq = self.ket_qua(id_)
        self.assertTrue(kq["thanh_cong"], kq)
        mk = kq["bi_mat_mot_lan"]
        self.assertRegex(mk, r"^[A-Za-z0-9]{16}$")
        self.assertEqual(self.nguoi_dung()["lan"]["groups"], ["thu_kho"])
        self.assertNotIn(mk, open(f"{self.t}/log/quan-tri.log", encoding="utf-8").read())
        self.assertNotIn(mk, open(f"{self.t}/out/docker.log", encoding="utf-8").read())   # không nằm trên dòng lệnh nào
        self.assertEqual(self.nhat_ky()[-1]["tham_so"], {"ten": "lan", "nhom": "thu_kho"})
        self.assertEqual(self.con_lai_trong_run(), [])

    def test_them_nguoi_khong_tao_quan_ly_ky_thuat_va_khong_trung_ten(self):
        truoc = self.nguoi_dung()
        for ts in ({"ten": "moi", "nhom": "quan_ly"}, {"ten": "moi", "nhom": "ky_thuat"}, {"ten": "an", "nhom": "nhan_vien"},
                   {"ten": "Moi", "nhom": "nhan_vien"}, {"ten": "moi"}):
            with self.subTest(ts=ts):
                id_ = self.yeu_cau("them-nguoi", tham_so=ts)
                self.chay()
                kq = self.ket_qua(id_)
                self.assertFalse(kq["thanh_cong"])
                self.assertNotIn("bi_mat_mot_lan", kq)
        self.assertEqual(self.nguoi_dung(), truoc)

    def test_cap_lai_mat_khau_giu_nhom_va_tuy_chon_bo_hai_lop(self):
        id_ = self.yeu_cau("cap-lai-mat-khau", tham_so={"ten": "thuy", "dat_lai_2_lop": True})
        self.chay()
        kq = self.ket_qua(id_)
        self.assertTrue(kq["thanh_cong"], kq)
        u = self.nguoi_dung()["thuy"]
        self.assertEqual(u["groups"], ["ke_toan"])
        self.assertNotEqual(u["password"], "$argon2id$bi-mat-thuy")
        self.assertIn("authelia storage user totp delete thuy", open(f"{self.t}/out/docker.log", encoding="utf-8").read())
        self.assertRegex(kq["bi_mat_mot_lan"], r"^[A-Za-z0-9]{16}$")
        # Không bỏ hai lớp nếu không chọn
        os.remove(f"{self.t}/out/docker.log")
        self.yeu_cau("cap-lai-mat-khau", tham_so={"ten": "an"})
        self.chay()
        self.assertNotIn("totp delete", open(f"{self.t}/out/docker.log", encoding="utf-8").read())

    def test_khong_dung_den_tai_khoan_quan_ly_hay_tai_khoan_khong_co(self):
        ds = yaml.safe_load(open(f"{self.t}/data/authelia/users_database.yml", encoding="utf-8"))
        ds["users"]["minh"] = {"displayname": "minh", "password": "$argon2id$bi-mat-minh", "email": "m@x", "groups": ["ky_thuat"]}
        yaml.safe_dump(ds, open(f"{self.t}/data/authelia/users_database.yml", "w", encoding="utf-8"))
        for viec, ts in (("cap-lai-mat-khau", {"ten": "minh"}), ("xoa-nguoi", {"ten": "minh", "xac_nhan": "minh"}),
                         ("cap-lai-mat-khau", {"ten": "binh"}), ("xoa-nguoi", {"ten": "binh", "xac_nhan": "binh"}),
                         ("cap-lai-mat-khau", {"ten": "khong-co"}), ("xoa-nguoi", {"ten": "khong-co", "xac_nhan": "khong-co"})):
            with self.subTest(viec=viec, ts=ts):
                id_ = self.yeu_cau(viec, tham_so=ts)
                self.chay()
                kq = self.ket_qua(id_)
                self.assertFalse(kq["thanh_cong"])
        self.assertEqual(self.nguoi_dung()["binh"]["password"], "$argon2id$bi-mat-binh")
        self.assertEqual(self.nguoi_dung()["minh"]["password"], "$argon2id$bi-mat-minh")
        bao = [d["thong_bao"] for d in sorted(self.nhat_ky(), key=lambda d: d["luc"])]
        self.assertTrue(any("quản lý hoặc kỹ thuật" in b for b in bao), bao)
        self.assertTrue(any("chính" in b for b in bao), bao)   # tự cấp lại / tự xóa chính mình bị chặn

    def test_xoa_nguoi_phai_go_lai_dung_ten(self):
        id_ = self.yeu_cau("xoa-nguoi", tham_so={"ten": "an", "xac_nhan": "thuy"})
        self.chay()
        self.assertFalse(self.ket_qua(id_)["thanh_cong"])
        self.assertIn("an", self.nguoi_dung())
        id_ = self.yeu_cau("xoa-nguoi", tham_so={"ten": "an", "xac_nhan": "an"})
        self.chay()
        self.assertTrue(self.ket_qua(id_)["thanh_cong"])
        self.assertNotIn("an", self.nguoi_dung())

    def test_ma_xac_nhan_tra_ma_va_nguoi_nhan(self):
        id_ = self.yeu_cau("ma-xac-nhan")
        self.chay()
        kq = self.ket_qua(id_)
        self.assertFalse(kq["thanh_cong"])
        self.assertIn("Chưa có mã", kq["thong_bao"])
        # Thông báo mới nhất không phải mã (vd. Authelia báo vừa thêm OTP) → câu dễ hiểu, không nói tới "tệp"
        open(f"{self.t}/data/authelia/thong-bao.txt", "w", encoding="utf-8").write(
            "Date: 2026-11-30 00:18:48 +0700 +07\nRecipient: { thuy thuy@x }\nSubject: Second Factor Added\n\nA one-time password was added.\n")
        id_ = self.yeu_cau("ma-xac-nhan")
        self.chay()
        kq = self.ket_qua(id_)
        self.assertFalse(kq["thanh_cong"])
        self.assertIn("chưa có mã xác minh mới", kq["thong_bao"])
        self.assertNotIn("tệp", kq["thong_bao"])
        open(f"{self.t}/data/authelia/thong-bao.txt", "w", encoding="utf-8").write(THONG_BAO)
        id_ = self.yeu_cau("ma-xac-nhan")
        self.chay()
        kq = self.ket_qua(id_)
        self.assertEqual((kq["bi_mat_mot_lan"], kq["du_lieu"]["nguoi_nhan"]), ("K7PX2M9Q", "thuy thuy@kiem-thu.onebee.internal"))
        self.assertNotIn("K7PX2M9Q", open(f"{self.t}/log/quan-tri.log", encoding="utf-8").read())

    # ---- Phòng ban ----
    def cap_may(self, *ten):
        for x in ten:
            open(f"{self.t}/secrets/may-{x}-repo", "w").write("x")

    def tearDown(self):
        for f in os.listdir(f"{self.t}/secrets"):
            if f.startswith("may-") or f.startswith("phong-") or f.startswith("cu-phong-"):
                os.remove(f"{self.t}/secrets/{f}")

    def test_ds_phong_kem_may_va_danh_muc(self):
        os.makedirs(f"{self.t}/data/phong-ban-so/may")
        json.dump({"ma": "ke-toan", "ten": "Phòng Kế toán", "phan_mem": ["gnucash"]},
                  open(f"{self.t}/data/phong-ban-so/ke-toan.json", "w", encoding="utf-8"), ensure_ascii=False)
        open(f"{self.t}/data/phong-ban-so/may/kt-01", "w").write("ke-toan\n")
        open(f"{self.t}/data/phong-ban-so/may/da-thu-hoi", "w").write("ke-toan\n")
        self.cap_may("kt-01", "moi-02")
        id_ = self.yeu_cau("ds-phong")
        self.chay()
        d = self.ket_qua(id_)["du_lieu"]
        self.assertEqual(d["phong"], [{"ma": "ke-toan", "ten": "Phòng Kế toán", "phan_mem": ["gnucash"], "may": ["kt-01"]}])
        self.assertEqual(d["may_chua_phong"], ["moi-02"])
        self.assertEqual([x["goi"] for x in d["danh_muc"]], ["gnucash", "vlc"])

    def test_luu_phong_chay_nen_ghi_trang_thai_va_nhat_ky(self):
        id_ = self.yeu_cau("luu-phong", tham_so={"ma": "kho", "ten": "Kho hàng", "phan_mem": ["vlc", "vlc"]})
        self.chay()
        kq = self.ket_qua(id_)
        self.assertTrue(kq["thanh_cong"], kq)
        self.assertEqual(kq["du_lieu"], {"viec_nen": id_})
        self.assertTrue(kq["thong_bao"].startswith("Đã bắt đầu"))
        self.assertIn(f"--unit=onebee-qt-{id_[:12]}", open(f"{self.t}/out/systemd-run.log").read())
        p = json.load(open(f"{self.t}/data/phong-ban-so/kho.json", encoding="utf-8"))
        self.assertEqual((p["ten"], p["phan_mem"]), ("Kho hàng", ["vlc"]))
        nen = json.load(open(f"{self.t}/data/quan-tri-trang-thai/viec-nen.json", encoding="utf-8"))
        self.assertEqual((nen["id"], nen["viec"], nen["nguoi"], nen["trang_thai"], nen["thanh_cong"]), (id_, "luu-phong", "binh", "xong", True))
        self.assertIn("Đã lưu phòng Kho hàng", nen["thong_bao"])
        self.assertIn("Phòng chưa có máy nào", nen["thong_bao"])   # phòng mới: không báo kiểu "0/0 máy"
        self.assertNotIn("0/0", nen["thong_bao"])
        dong = self.nhat_ky()
        self.assertEqual([(d["viec"], d["thanh_cong"]) for d in dong], [("luu-phong", True)])   # một dòng, lúc việc xong
        self.assertFalse(os.path.exists(f"{self.t}/run/onebee-quan-tri/viec-nen.dang-chay"))
        self.assertEqual([f for f in os.listdir(f"{self.t}/run/onebee-quan-tri") if f.startswith("viec-")], [])

    def test_viec_lau_kiem_truoc_khi_chay_nen(self):
        os.makedirs(f"{self.t}/data/phong-ban-so/may")
        for viec, ts, loi in (("luu-phong", {"ma": "kho", "ten": "Kho", "phan_mem": ["nmap"]}, "danh mục"),
                              ("chuyen-phong", {"may": "chua-cap", "ma": "kho"}, "chưa được cấp"),
                              ("doi-mat-khau-phong", {"ma": "khong-co"}, "Không có phòng"),
                              ("luu-phong", {"ma": "kho", "ten": 'Kho "A"', "phan_mem": []}, "không được phép")):
            with self.subTest(viec=viec):
                id_ = self.yeu_cau(viec, tham_so=ts)
                self.chay()
                kq = self.ket_qua(id_)
                self.assertFalse(kq["thanh_cong"])
                self.assertIn(loi, kq["thong_bao"])
        self.assertFalse(os.path.exists(f"{self.t}/out/systemd-run.log"))

    def test_mot_luc_chi_mot_viec_lau(self):
        os.makedirs(f"{self.t}/run/onebee-quan-tri", exist_ok=True)
        open(f"{self.t}/run/onebee-quan-tri/viec-nen.dang-chay", "w").write("x\n")
        id_ = self.yeu_cau("luu-phong", tham_so={"ma": "kho", "ten": "Kho", "phan_mem": []})
        self.chay()
        kq = self.ket_qua(id_)
        self.assertFalse(kq["thanh_cong"])
        self.assertIn("việc lâu khác", kq["thong_bao"])
        # dấu sót lại quá 3 giờ (mất điện giữa chừng) không chặn mãi
        os.utime(f"{self.t}/run/onebee-quan-tri/viec-nen.dang-chay", (time.time() - 4 * 3600, time.time() - 4 * 3600))
        id_ = self.yeu_cau("luu-phong", tham_so={"ma": "kho", "ten": "Kho", "phan_mem": []})
        self.chay()
        self.assertTrue(self.ket_qua(id_)["thanh_cong"])

    def test_chuyen_phong_may_chua_nhan_cau_hinh_thi_noi_ro(self):
        os.makedirs(f"{self.t}/data/phong-ban-so/may")
        for ma in ("ke-toan", "kho"):
            json.dump({"ma": ma, "ten": ma, "phan_mem": []}, open(f"{self.t}/data/phong-ban-so/{ma}.json", "w"))
        open(f"{self.t}/data/phong-ban-so/may/kt-01", "w").write("ke-toan\n")
        self.cap_may("kt-01")
        id_ = self.yeu_cau("chuyen-phong", tham_so={"may": "kt-01", "ma": "kho"})
        self.chay()
        self.assertTrue(self.ket_qua(id_)["thanh_cong"])
        self.assertEqual(open(f"{self.t}/data/phong-ban-so/may/kt-01").read(), "kho\n")
        nen = json.load(open(f"{self.t}/data/quan-tri-trang-thai/viec-nen.json", encoding="utf-8"))
        self.assertTrue(nen["thanh_cong"], nen)
        self.assertIn("chưa nhận cấu hình", nen["thong_bao"])          # máy thử không có đủ bí mật để đẩy cấu hình
        self.assertIn("phòng cũ ke-toan", nen["thong_bao"])
        self.assertNotIn("sudo", nen["thong_bao"])

    # ---- Máy trạm, sao lưu ----
    def test_ds_may_kem_phong_khong_co_ip(self):
        os.makedirs(f"{self.t}/data/phong-ban-so/may")
        open(f"{self.t}/data/phong-ban-so/may/kt-01", "w").write("ke-toan\n")
        self.cap_may("kt-01", "kho-02")
        id_ = self.yeu_cau("ds-may")
        self.chay()
        d = self.ket_qua(id_)["du_lieu"]
        self.assertEqual([(m["ten"], m["phong"]) for m in d], [("kho-02", ""), ("kt-01", "ke-toan")])
        self.assertIn("chưa từng sao lưu lên Box", d[0]["canh_bao"])
        self.assertNotIn("ip", d[0])
        # Máy báo phiên bản thấp hơn mức tối thiểu 2.2.0 (có chữ ký hợp lệ) → ds-may trả kèm phiên bản và cảnh báo cần nâng
        import hashlib
        import hmac
        mk = open(f"{self.t}/secrets/may-kt-01-repo", encoding="utf-8").read().strip()
        now = time.time()
        dl = json.dumps({"ten": "kt-01", "gui_luc": now, "phien_ban": "2.1.1", "o_trong_phan_tram": 70, "cap_nhat_cho": 0})
        khoa = hmac.new(mk.encode(), b"onebee-tinh-trang-v1", hashlib.sha256).digest()
        os.makedirs(f"{self.t}/data/tinh-trang-may", exist_ok=True)
        self.addCleanup(shutil.rmtree, f"{self.t}/data/tinh-trang-may", True)
        json.dump({"ten": "kt-01", "dinh_dang": 2, "du_lieu": dl, "ky": hmac.new(khoa, dl.encode(), hashlib.sha256).hexdigest(),
                   "nhan_luc": now}, open(f"{self.t}/data/tinh-trang-may/kt-01.json", "w", encoding="utf-8"))
        id2 = self.yeu_cau("ds-may")
        self.chay()
        kt = [m for m in self.ket_qua(id2)["du_lieu"] if m["ten"] == "kt-01"][0]
        self.assertEqual(kt["phien_ban"], "2.1.1")
        self.assertIn("bản 2.1.1", kt["tom_tat"])
        self.assertIn("bản OneBee OS 2.1.1 cũ hơn bản tối thiểu 2.2.0 — kỹ thuật chạy lại bộ cài OneBee OS trên máy này", kt["canh_bao"])

    def test_trang_thai_sao_luu(self):
        open(f"{self.t}/varlib/sao-luu-lan-cuoi", "w").write("DAT 1764400000\n")
        id_ = self.yeu_cau("trang-thai-sao-luu")
        self.chay()
        d = self.ket_qua(id_)["du_lieu"]
        self.assertEqual((d["lan_cuoi_ket_qua"], d["lan_cuoi_luc"]), ("DAT", 1764400000))

    def test_cap_nhat_va_thu_hoi_may_kiem_truoc(self):
        for viec, ts, loi in (("cap-nhat-may", {"may": "chua-cap", "tat_ca": False}, "chưa được cấp"),
                              ("dong-bo-may", {"may": "", "tat_ca": False}, "chưa được cấp"),
                              ("thu-hoi-may", {"may": "kt-01", "xac_nhan": "kt-02"}, "Gõ lại đúng tên máy"),
                              ("thu-hoi-may", {"may": "chua-cap", "xac_nhan": "chua-cap"}, "chưa được cấp")):
            with self.subTest(viec=viec, ts=ts):
                id_ = self.yeu_cau(viec, tham_so=ts)
                self.chay()
                kq = self.ket_qua(id_)
                self.assertFalse(kq["thanh_cong"])
                self.assertIn(loi, kq["thong_bao"])
        self.assertFalse(os.path.exists(f"{self.t}/out/systemd-run.log"))

    def test_thu_hoi_may_doi_mat_khau_phong_va_bao_tung_buoc(self):
        os.makedirs(f"{self.t}/data/phong-ban-so/may")
        json.dump({"ma": "ke-toan", "ten": "Kế toán", "phan_mem": []}, open(f"{self.t}/data/phong-ban-so/ke-toan.json", "w"))
        open(f"{self.t}/data/phong-ban-so/may/kt-01", "w").write("ke-toan\n")
        self.cap_may("kt-01")
        id_ = self.yeu_cau("thu-hoi-may", tham_so={"may": "kt-01", "xac_nhan": "kt-01"})
        self.chay()
        self.assertTrue(self.ket_qua(id_)["thanh_cong"])
        self.assertTrue(os.path.exists(f"{self.t}/secrets/thu-hoi/kt-01"))
        self.assertIn("pb-ke-toan", open(f"{self.t}/out/smbpasswd.log").read())   # mật khẩu thư mục phòng đã đổi
        nen = json.load(open(f"{self.t}/data/quan-tri-trang-thai/viec-nen.json", encoding="utf-8"))
        self.assertIn("Đã thu hồi máy kt-01", nen["thong_bao"])
        self.assertIn("Đã đổi mật khẩu thư mục phòng ke-toan", nen["thong_bao"])
        self.assertIn("sao lưu", nen["thong_bao"].lower())            # bước sao lưu có báo (máy thử không có ổ sao lưu)
        self.assertNotIn("sudo", nen["thong_bao"])
        shutil.rmtree(f"{self.t}/secrets/thu-hoi")

    # ---- Thông báo ----
    def test_luu_email_ghi_tep_sua_cau_hinh_node_red_khong_lo_mat_khau(self):
        json.dump({"api_goc": "x", "thu": {"host": "", "port": 587, "password": ""}},
                  open(f"{self.t}/box/quy-trinh/cau-hinh.json", "w"))
        id_ = self.yeu_cau("luu-email", tham_so={"may_chu": "smtp.gmail.com", "cong": "465", "tai_khoan": "box@htx.vn",
                                                 "mat_khau": "abcd efgh ijkl mnop", "nhan": "ql@htx.vn, kt@htx.vn"})
        self.chay()
        self.assertTrue(self.ket_qua(id_)["thanh_cong"])
        e = json.load(open(f"{self.t}/secrets/email.json", encoding="utf-8"))
        self.assertEqual((e["smtp_host"], e["smtp_port"], e["smtp_ssl"], e["smtp_starttls"], e["gui_tu"], e["nhan"]),
                         ("smtp.gmail.com", 465, True, False, "OneBee Box <box@htx.vn>", "ql@htx.vn, kt@htx.vn"))
        self.assertEqual(open(f"{self.t}/secrets/smtp-password").read(), "abcd efgh ijkl mnop")
        ch = json.load(open(f"{self.t}/box/quy-trinh/cau-hinh.json", encoding="utf-8"))
        self.assertEqual((ch["api_goc"], ch["thu"]["host"], ch["thu"]["password"], ch["thu"]["ssl"]), ("x", "smtp.gmail.com", "abcd efgh ijkl mnop", True))
        self.assertIn("restart onebee-quy-trinh", open(f"{self.t}/out/docker.log").read())
        for tep in ("log/quan-tri.log", "data/quan-tri-trang-thai/viec-nen.json", "data/quan-tri-trang-thai/nhat-ky.json", "out/docker.log",
                    "out/systemd-run.log"):
            self.assertNotIn("abcd efgh", open(f"{self.t}/{tep}", encoding="utf-8").read(), tep)
        self.assertEqual(self.nhat_ky()[-1]["tham_so"]["mat_khau"], "(đã nhập mới)")
        # Mật khẩu để trống = giữ mật khẩu cũ; xem-email không bao giờ trả mật khẩu
        self.yeu_cau("luu-email", tham_so={"may_chu": "smtp.gmail.com", "cong": "587", "tai_khoan": "box@htx.vn", "mat_khau": "",
                                           "nhan": "ql@htx.vn"})
        self.chay()
        self.assertEqual(open(f"{self.t}/secrets/smtp-password").read(), "abcd efgh ijkl mnop")
        id_ = self.yeu_cau("xem-email")
        self.chay()
        d = self.ket_qua(id_)["du_lieu"]
        self.assertEqual((d["may_chu"], d["cong"], d["nhan"], d["co_mat_khau"]), ("smtp.gmail.com", "587", "ql@htx.vn", True))
        self.assertNotIn("abcd", json.dumps(d))
        os.remove(f"{self.t}/secrets/email.json"); os.remove(f"{self.t}/secrets/smtp-password")

    def test_viec_nen_chay_sau_van_con_mat_khau(self):
        json.dump({"thu": {}}, open(f"{self.t}/box/quy-trinh/cau-hinh.json", "w"))
        open(f"{self.t}/out/hoan-nen", "w").close()
        self.yeu_cau("luu-email", tham_so={"may_chu": "mail.htx.vn", "cong": "587", "tai_khoan": "box@htx.vn", "mat_khau": "MatKhau-Sau",
                                           "nhan": "ql@htx.vn"})
        self.chay()
        self.assertEqual(self.con_lai_trong_run(), [])          # tệp tạm của yêu cầu đã dọn…
        id_ = open(f"{self.t}/out/nen-cho").read().strip()
        r = subprocess.run([BASH, f"{self.t}/bin/onebee-box", "chay-viec-quan-tri", id_], capture_output=True, text=True, env=self.env,
                           cwd=self.t, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(open(f"{self.t}/secrets/smtp-password").read(), "MatKhau-Sau")   # …nhưng việc nền vẫn có mật khẩu
        self.assertEqual([f for f in os.listdir(f"{self.t}/run/onebee-quan-tri") if f.startswith("viec-")], [])
        for f in ("email.json", "smtp-password"):
            os.remove(f"{self.t}/secrets/{f}")

    def test_luu_email_doi_trang_nhan_ket_qua_roi_moi_khoi_dong_lai_node_red(self):
        # Việc nền chạy song song với Node-RED: khởi động lại Node-RED trước khi nó đọc kết quả "Đã bắt đầu" thì trang nhận 502
        json.dump({"thu": {}}, open(f"{self.t}/box/quy-trinh/cau-hinh.json", "w"))
        open(f"{self.t}/out/hoan-nen", "w").close()
        id_yc = self.yeu_cau("luu-email", tham_so={"may_chu": "mail.htx.vn", "cong": "587", "tai_khoan": "box@htx.vn", "nhan": "ql@htx.vn"})
        self.chay()
        id_ = open(f"{self.t}/out/nen-cho").read().strip()
        self.assertEqual(id_, id_yc)
        kq = f"{self.t}/data/quan-tri-yeu-cau/{id_}.ket-qua.json"
        self.assertTrue(os.path.exists(kq))                      # Node-RED chưa đọc kết quả
        p = subprocess.Popen([BASH, f"{self.t}/bin/onebee-box", "chay-viec-quan-tri", id_], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, env=dict(self.env, ONEBEE_QT_CHO_TRANG="20"), cwd=self.t)
        time.sleep(2)
        log = f"{self.t}/out/docker.log"
        self.assertNotIn("restart onebee-quy-trinh", open(log).read() if os.path.exists(log) else "")
        os.remove(kq)                                            # Node-RED đọc xong (nó xóa tệp kết quả) và trả lời trang
        out, _ = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 0, out)
        self.assertIn("restart onebee-quy-trinh", open(log).read())
        os.remove(f"{self.t}/secrets/email.json")

    def test_gia_tri_tham_so_khong_bao_gio_bi_xoa_nhu_tep(self):
        for ten in ("kt-01", "-100123"):
            open(f"{self.t}/{ten}", "w").write("giữ")
        self.cap_may("kt-01")
        self.yeu_cau("cap-nhat-may", tham_so={"may": "kt-01", "tat_ca": False})
        self.yeu_cau("luu-telegram", tham_so={"token": "123456789:" + "B" * 35, "chat_id": "-100123"})
        self.chay()
        for ten in ("kt-01", "-100123"):
            self.assertEqual(open(f"{self.t}/{ten}").read(), "giữ", ten)
            os.remove(f"{self.t}/{ten}")
        os.remove(f"{self.t}/secrets/telegram.env")

    def test_email_sai_dang_bi_tu_choi(self):
        for ts in ({"may_chu": "smtp.gmail.com;id", "cong": "587", "tai_khoan": "a@b.vn", "nhan": "a@b.vn"},
                   {"may_chu": "smtp.gmail.com", "cong": "2525", "tai_khoan": "a@b.vn", "nhan": "a@b.vn"},
                   {"may_chu": "smtp.gmail.com", "cong": "587", "tai_khoan": "a@b.vn", "nhan": "a@b.vn\nBcc: x@y.vn"},
                   {"may_chu": "smtp.gmail.com", "cong": "587", "tai_khoan": "a\nb", "nhan": "a@b.vn"}):
            with self.subTest(ts=ts):
                id_ = self.yeu_cau("luu-email", tham_so=ts)
                self.chay()
                self.assertFalse(self.ket_qua(id_)["thanh_cong"])
        self.assertFalse(os.path.exists(f"{self.t}/secrets/email.json"))

    def test_telegram_luu_va_gui_thu_token_khong_tren_dong_lenh(self):
        token = "123456789:" + "A" * 35
        for ts in ({"token": "abc", "chat_id": "1"}, {"token": token, "chat_id": "12a"}, {"token": token + '"; id #', "chat_id": "1"}):
            id_ = self.yeu_cau("luu-telegram", tham_so=ts)
            self.chay()
            self.assertFalse(self.ket_qua(id_)["thanh_cong"], ts)
        self.assertFalse(os.path.exists(f"{self.t}/secrets/telegram.env"))
        id_ = self.yeu_cau("luu-telegram", tham_so={"token": token, "chat_id": "-100123"})
        self.chay()
        self.assertTrue(self.ket_qua(id_)["thanh_cong"])
        self.assertEqual(open(f"{self.t}/secrets/telegram.env").read(), f'TELEGRAM_BOT_TOKEN="{token}"\nTELEGRAM_CHAT_ID="-100123"\n')
        id_ = self.yeu_cau("xem-telegram")
        self.chay()
        self.assertEqual(self.ket_qua(id_)["du_lieu"], {"da_cai": True, "chat_id": "-100123"})
        id_ = self.yeu_cau("thu-telegram")
        self.chay()
        self.assertTrue(self.ket_qua(id_)["thanh_cong"])
        self.assertNotIn(token, open(f"{self.t}/out/curl-argv.log").read())
        self.assertIn(token, open(f"{self.t}/out/curl-stdin.log").read())
        self.assertNotIn(token, open(f"{self.t}/log/quan-tri.log").read())
        open(f"{self.t}/out/tg-tra", "w").write('{"ok":false,"description":"Unauthorized"}')
        id_ = self.yeu_cau("thu-telegram")
        self.chay()
        kq = self.ket_qua(id_)
        self.assertFalse(kq["thanh_cong"])
        self.assertIn("Telegram từ chối", kq["thong_bao"])
        os.remove(f"{self.t}/secrets/telegram.env")

    def test_lenh_co_trong_tro_giup(self):
        r = subprocess.run([BASH, f"{self.t}/bin/onebee-box"], capture_output=True, text=True, env=self.env, timeout=60)
        self.assertIn("xu-ly-quan-tri", r.stdout + r.stderr)


class DanhSachViec(unittest.TestCase):
    """Danh sách việc phải trùng khớp ở ba nơi: root (onebee-quan-tri.py), hàm thực hiện (onebee-box), gương của Node-RED."""

    def test_ba_noi_cung_danh_sach(self):
        py = open(f"{STACK}/files/onebee-quan-tri.py", encoding="utf-8").read()
        root = set(re.findall(r'^    "([a-z-]+)": \[', py.split("VIEC = {", 1)[1].split("\n}", 1)[0], re.M))
        sh = open(f"{STACK}/templates/onebee-box-quan-tri.sh.j2", encoding="utf-8").read()
        than = sh.split("quan_tri_thuc_hien() {", 1)[1].split("\n}", 1)[0]
        bash = set(re.findall(r"^    ([a-z-]+)\) ", than, re.M))
        js = open(os.path.join(ROOT, "box/ansible/roles/box-quy-trinh/files/onebee-quy-trinh.js"), encoding="utf-8").read()
        node = set(re.findall(r"'([a-z-]+)'", re.search(r"const VIEC_QUAN_TRI = \[([^\]]*)\]", js).group(1)))
        self.assertTrue(root)
        self.assertEqual(root, bash)
        self.assertEqual(root, node)


class BoCai(unittest.TestCase):
    def test_cai_thu_vien_cong_cu_trang_va_dich_vu(self):
        stack = open(f"{STACK}/tasks/main.yml", encoding="utf-8").read()
        self.assertIn("{src: onebee-box-quan-tri.sh.j2, dest: /usr/local/lib/onebee-box/quan-tri.sh", stack)
        self.assertIn("onebee-quan-tri.py", stack)
        self.assertIn("portal/site/so-dieu-hanh/quan-tri/index.html", stack)
        self.assertIn("so-dieu-hanh-quan-tri.js", stack)
        fleet = open(f"{FLEET}/tasks/main.yml", encoding="utf-8").read()
        self.assertIn("loop: [onebee-quan-tri-xu-ly.path, onebee-quan-tri-xu-ly.timer]", fleet)
        path = open(f"{FLEET}/templates/onebee-quan-tri-xu-ly.path.j2", encoding="utf-8").read()
        self.assertIn("PathChanged={{ onebee_box_data }}/quan-tri-yeu-cau", path)
        dv = open(f"{FLEET}/templates/onebee-quan-tri-xu-ly.service.j2", encoding="utf-8").read()
        self.assertIn("ExecStart=/usr/local/sbin/onebee-box xu-ly-quan-tri", dv)
        qt = open(os.path.join(ROOT, "box/ansible/roles/box-quy-trinh/tasks/main.yml"), encoding="utf-8").read()
        self.assertIn('{path: "{{ onebee_box_data }}/quan-tri-yeu-cau", owner: "1000", group: "1000", mode: "0700"}', qt)
        self.assertIn('{path: "{{ onebee_box_data }}/quan-tri-trang-thai", owner: root, group: "1000", mode: "0750"}', qt)

    def test_assert_phien_ban_may_tram_toi_thieu_an_toan_khi_rong(self):
        bien = yaml.safe_load(open(f"{ROOT}/box/ansible/group_vars/all.yml", encoding="utf-8"))
        self.assertEqual(bien["onebee_box_may_tram_toi_thieu"], "2.2.0")
        tasks = yaml.safe_load(open(f"{ROOT}/box/ansible/roles/box-base/tasks/main.yml", encoding="utf-8"))   # role đầu tiên
        dau = tasks[0]["ansible.builtin.assert"]
        self.assertTrue(dau["quiet"])
        env = jinja2.Environment()
        env.tests["match"] = lambda v, p: isinstance(v, str) and re.match(p, v) is not None

        def kiem_ban(v, moc, toan_tu):
            # Giống bộ kiểm version() của Ansible: chuỗi rỗng hoặc không phải số phiên bản sẽ ném lỗi nếu bị gọi
            if not isinstance(v, str) or not re.fullmatch(r"\d+\.\d+\.\d+", v):
                raise ValueError(f"version() không nhận {v!r}")
            assert toan_tu == "<="
            return tuple(int(x) for x in v.split(".")) <= tuple(int(x) for x in moc.split("."))

        env.tests["version"] = kiem_ban
        dk = [env.compile_expression(x) for x in dau["that"]]
        dat = lambda gt, box="2.3.4": all(bool(f(onebee_box_may_tram_toi_thieu=gt, onebee_box_version=box)) for f in dk)
        self.assertTrue(dat(""))                       # rỗng = tắt, không gọi version('')
        self.assertTrue(dat("2.2.0", "2.3.4"))
        self.assertTrue(dat("2.3.4", "2.3.4"))
        self.assertTrue(dat("2.9.0", "2.10.0"))        # so theo số, không so theo chuỗi
        self.assertFalse(dat("2.10.0", "2.9.0"))
        self.assertFalse(dat("2.4.0", "2.3.4"))
        for sai in ("abc", "2.2", "v2.2.0", "2.2.0-rc.1", None, 220):
            self.assertFalse(dat(sai), sai)


class TrangTinh(unittest.TestCase):
    def setUp(self):
        self.html = open(f"{STACK}/templates/so-dieu-hanh-quan-tri.html.j2", encoding="utf-8").read()
        self.js = open(f"{STACK}/files/so-dieu-hanh-quan-tri.js", encoding="utf-8").read()

    def test_lien_ket_doi_mat_khau_mo_dung_trang_co_nut_doi(self):
        # Authelia 4.39: nút đổi mật khẩu ở /dangnhap/settings/security; /dangnhap/settings chỉ là trang chào trống
        self.assertIn('href="/dangnhap/settings/security">Đổi mật khẩu</a>', self.html)
        self.assertNotIn('href="/dangnhap/settings"', self.html)

    def test_dich_vu_khong_bi_gioi_han_so_lan_khoi_dong(self):
        # Mỗi việc làm thư mục đổi nhiều lần (tạo, root xóa, ghi kết quả, Node-RED xóa) → .path gọi dịch vụ liên tục. Giới hạn
        # mặc định 5 lần/10 giây của systemd làm .path rơi vào "failed" vĩnh viễn và trang chỉ còn chạy theo hẹn giờ 2 phút.
        import configparser
        dv = configparser.ConfigParser(strict=False, interpolation=None)
        dv.optionxform = str
        dv.read_string(open(f"{FLEET}/templates/onebee-quan-tri-xu-ly.service.j2", encoding="utf-8").read())
        self.assertEqual(dv.get("Unit", "StartLimitIntervalSec", fallback=None), "0")

    def test_kich_co_va_khong_nguon_ngoai(self):
        css = os.path.getsize(f"{STACK}/files/so-dieu-hanh.css")
        for ten, nd in (("html", self.html), ("js", self.js)):
            self.assertLess(len(nd.encode("utf-8")), 40 * 1024, ten)
            self.assertNotRegex(nd, r"https?://", ten)
        self.assertLess(len(self.html.encode()) + len(self.js.encode()) + css, 100 * 1024)
        self.assertNotIn("innerHTML", self.js)
        self.assertNotIn("localStorage", self.js)
        self.assertNotIn("sessionStorage", self.js)
        self.assertIn('<script src="/so-dieu-hanh/quan-tri/so-dieu-hanh-quan-tri.js"></script>', self.html)

    def test_moi_the_co_nut_va_khu(self):
        cac_the = re.findall(r'"([a-z-]+)"', re.search(r"var CAC_THE = \[([^\]]*)\]", self.js).group(1))
        for ma in cac_the:
            self.assertIn(f'data-the="{ma}"', self.html)
            self.assertIn(f'id="the-{ma}"', self.html)

    def test_khong_lo_lenh_cho_nguoi_dung(self):
        for nd in (self.html, self.js):
            chu_hien = "\n".join(x for x in nd.splitlines() if not x.strip().startswith(("/*", "{#", "//", "*")))
            self.assertNotIn("sudo", chu_hien)
            self.assertNotIn("onebee-box", chu_hien)


@unittest.skipUnless(NODE, "cần node")
class TrangChayThat(unittest.TestCase):
    """Chạy so-dieu-hanh-quan-tri.js THẬT bằng DOM giả: chỉ quản lý/kỹ thuật thấy nội dung; người dùng, phòng ban, bí mật một lần,
    xác nhận trước khi xóa, việc lâu đang chạy."""
    HARNESS = r"""
const vm = require('vm'), fs = require('fs');
function El(tag) {
  const e = { tag, children: [], attrs: {}, ls: {}, hidden: false, className: '', value: '', _t: '', checked: false, disabled: false, type: '' };
  e.appendChild = c => { e.children.push(c); return c; };
  e.removeChild = c => { e.children.splice(e.children.indexOf(c), 1); };
  Object.defineProperty(e, 'firstChild', { get: () => e.children[0] || null });
  e.setAttribute = (k, v) => { e.attrs[k] = v; };
  e.getAttribute = k => e.attrs[k];
  e.addEventListener = (k, f) => { e.ls[k] = f; };
  Object.defineProperty(e, 'textContent', { get: () => e._t + e.children.map(c => c.textContent).join('|'), set: v => { e._t = String(v); e.children = []; } });
  return e;
}
const ids = {};
['qt-ten', 'qt-chung', 'qt-noi-dung', 'qt-viec-nen', 'qt-bi-mat', 'qt-bang-nguoi', 'qt-nguoi-kq', 'qt-ten-moi', 'qt-nhom-moi', 'qt-them-kq',
 'qt-bang-phong', 'qt-bang-may-chua-phong', 'qt-phong-kq', 'qt-tieu-de-phong', 'qt-ma-phong', 'qt-ten-phong', 'qt-danh-muc',
 'qt-bang-nhat-ky', 'qt-nhat-ky-luc', 'qt-nhat-ky-kq', 'qt-bang-may', 'qt-may-kq', 'qt-sao-luu-tt', 'qt-chon-phong-lay-lai',
 'qt-nut-lay-lai-phong', 'qt-sao-luu-kq', 'qt-email-may-chu', 'qt-email-cong', 'qt-email-tai-khoan', 'qt-email-mat-khau', 'qt-email-nhan',
 'qt-email-kq', 'qt-tg-tt', 'qt-tg-token', 'qt-tg-chat', 'qt-tg-kq',
 'the-nguoi', 'the-phong-ban', 'the-may', 'the-sao-luu', 'the-thong-bao', 'the-nhat-ky'].forEach(i => { ids[i] = El('x'); });
ids['qt-noi-dung'].hidden = true; ids['qt-bi-mat'].hidden = true; ids['qt-viec-nen'].hidden = true;
const nut = {};
const goi = [];
let toi = null, hash = '', viecNen = { co: false };
const DS_NGUOI = [{ ten: 'an', nhom: ['nhan_vien'], da_khoa: false }, { ten: 'thuy', nhom: ['ke_toan', 'thu_kho'], da_khoa: true },
                  { ten: 'binh', nhom: ['quan_ly'], da_khoa: false }];
const PHONG = { phong: [{ ma: 'ke-toan', ten: 'Phòng Kế toán', phan_mem: ['gnucash'], may: ['kt-01'] }, { ma: 'kho', ten: 'Kho', phan_mem: [], may: [] }],
                may_chua_phong: ['moi-02'], danh_muc: [{ goi: 'gnucash', ten: 'GnuCash — sổ sách' }, { goi: 'vlc', ten: 'VLC' }] };
const traViec = b => ({
  'ds-nguoi': { ok: true, thong_bao: 'Đã tải', du_lieu: DS_NGUOI },
  'ds-phong': { ok: true, thong_bao: 'Đã tải', du_lieu: PHONG },
  'them-nguoi': { ok: true, thong_bao: 'Đã tạo tài khoản lan.', bi_mat_mot_lan: 'MatKhauTam123456' },
  'cap-lai-mat-khau': { ok: true, thong_bao: 'Đã cấp lại', bi_mat_mot_lan: 'MoiMoi1234567890' },
  'ma-xac-nhan': { ok: true, thong_bao: 'Đã lấy mã', bi_mat_mot_lan: 'K7PX2M9Q', du_lieu: { nguoi_nhan: 'thuy' } },
  'xoa-nguoi': { ok: true, thong_bao: 'Đã xóa' },
  'chuyen-phong': { ok: true, thong_bao: 'Đã bắt đầu.', du_lieu: { viec_nen: 'a'.repeat(32) } },
  'luu-phong': { ok: true, thong_bao: 'Đã bắt đầu.', du_lieu: { viec_nen: 'b'.repeat(32) } },
  'ds-may': { ok: true, du_lieu: [
    { ten: 'kt-01', phong: 'ke-toan', phien_ban: '2.3.4', canh_bao: [], tom_tat: 'sao lưu 2 giờ trước · bản 2.3.4' },
    { ten: 'kho-02', phong: '', phien_ban: null, canh_bao: ['quá 3 ngày chưa sao lưu'], tom_tat: '' },
    { ten: 'cu-03', phong: 'kho', phien_ban: '2.1.1', tom_tat: 'sao lưu 1 giờ trước · bản 2.1.1',
      canh_bao: ['bản OneBee OS 2.1.1 cũ hơn bản tối thiểu 2.2.0 — kỹ thuật chạy lại bộ cài OneBee OS trên máy này'] }] },
  'thu-hoi-may': { ok: true, thong_bao: 'Đã bắt đầu.', du_lieu: { viec_nen: 'c'.repeat(32) } },
  'cap-nhat-may': { ok: true, thong_bao: 'Đã bắt đầu.', du_lieu: { viec_nen: 'd'.repeat(32) } },
  'trang-thai-sao-luu': { ok: true, du_lieu: { lan_cuoi_ket_qua: 'LOI', lan_cuoi_luc: 1764400000, o_ngoai: true, o_da_gan: false } },
  'xem-email': { ok: true, du_lieu: { may_chu: 'smtp.gmail.com', cong: '465', tai_khoan: 'box@htx.vn', nhan: 'ql@htx.vn', co_mat_khau: true } },
  'xem-telegram': { ok: true, du_lieu: { da_cai: true, chat_id: '-100123' } },
  'luu-email': { ok: true, thong_bao: 'Đã bắt đầu.', du_lieu: { viec_nen: 'e'.repeat(32) } },
  'luu-telegram': { ok: true, thong_bao: 'Đã lưu' },
}[b.viec]);
const nhanh = { '/quy-trinh/webhook/onebee-quan-tri-nhat-ky': () => ({ co_so_lieu: true, cap_nhat_luc: 1764400000,
    dong: [{ luc: 1764400000, nguoi: 'binh', viec: 'ds-nguoi', thanh_cong: true, thong_bao: 'Đã tải', tham_so: { ten: 'an' } }] }),
  '/quy-trinh/webhook/onebee-quan-tri-viec-nen': () => viecNen };
const ctx = vm.createContext({
  document: { getElementById: i => ids[i] || null, createElement: El, addEventListener() {},
              querySelector: q => { const m = /data-the="([^"]+)"/.exec(q); return m ? (nut[m[1]] || (nut[m[1]] = El('button'))) : null; },
              querySelectorAll: () => [] },
  window: { get location() { return { hash }; } }, console, setTimeout, setInterval, clearInterval,
  fetch: (url, o) => { const body = o.body ? JSON.parse(o.body) : null; goi.push({ url, method: o.method, body });
    const t = url === '/api/toi' ? toi : (body ? traViec(body) : nhanh[url] && nhanh[url]());
    return Promise.resolve({ ok: !!t, status: t ? 200 : 401, text: () => Promise.resolve(JSON.stringify(t || {})) }); },
});
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx);
const chay = b => vm.runInContext(b, ctx);
const doi = () => new Promise(r => setTimeout(r, 30));
const bang = id => ids[id].children.map(tr => tr.children.map(td => td.textContent));
const post = () => goi.filter(g => g.method === 'POST').map(g => g.body);
const timNut = (e, chu) => { if (e.tag === 'button' && e._t === chu) return e; for (const c of e.children) { const r = timNut(c, chu); if (r) return r; } return null; };
const timTag = (e, tag) => { if (e.tag === tag) return e; for (const c of e.children) { const r = timTag(c, tag); if (r) return r; } return null; };
const kq = {};
(async () => {
  toi = { ten: 'an', vai_tro: 'nhan_vien' };
  kq.nhanVien = await chay('khoiDongQuanTri()');
  kq.nhanVienAn = ids['qt-noi-dung'].hidden;
  kq.nhanVienBao = ids['qt-chung'].textContent;
  kq.nhanVienGoi = goi.map(g => g.url);
  goi.length = 0;
  toi = { ten: 'binh', vai_tro: 'quan_ly' };
  kq.quanLy = await chay('khoiDongQuanTri()'); await doi();
  kq.quanLyAn = ids['qt-noi-dung'].hidden;
  kq.ten = ids['qt-ten'].textContent;
  kq.post = post();
  kq.nguoi = bang('qt-bang-nguoi');
  // Thêm người: tên sai bị chặn ngay trên trang; tên đúng → mật khẩu tạm hiện trong hộp bí mật, bấm nút thì xóa khỏi màn hình
  goi.length = 0;
  ids['qt-ten-moi'].value = 'Lan Anh'; ids['qt-nhom-moi'].value = 'ke_toan';
  await chay('themNguoi()');
  kq.tenSai = [post().length, ids['qt-them-kq'].className];
  ids['qt-ten-moi'].value = ' Lan '; await chay('themNguoi()'); await doi();
  kq.them = post()[0];
  kq.biMat = [ids['qt-bi-mat'].hidden, ids['qt-bi-mat'].textContent.includes('MatKhauTam123456'), ids['qt-ten-moi'].value];
  timNut(ids['qt-bi-mat'], 'Đã ghi lại, xóa khỏi màn hình').ls.click();
  kq.biMatXoa = [ids['qt-bi-mat'].hidden, ids['qt-bi-mat'].textContent];
  // Cấp lại cho kế toán: có ô bỏ mã hai lớp
  goi.length = 0;
  const hangThuy = () => ids['qt-bang-nguoi'].children[1].children[3].children[0];
  timNut(hangThuy(), 'Cấp lại mật khẩu').ls.click();
  timTag(hangThuy(), 'input').checked = true;
  timNut(hangThuy(), 'Cấp lại ngay').ls.click(); await doi();
  kq.capLai = post()[0];
  // Xóa: phải gõ lại tên; gửi đúng thứ đã gõ để root so
  goi.length = 0;
  const hangAn = () => ids['qt-bang-nguoi'].children[0].children[3].children[0];
  timNut(hangAn(), 'Xóa').ls.click();
  kq.xoaTruocKhiGo = post().length;
  timTag(hangAn(), 'input').value = ' an ';
  timNut(hangAn(), 'Xóa hẳn').ls.click(); await doi();
  kq.xoa = post()[0];
  // Quản lý (binh) không có nút nào trên tài khoản quản lý
  kq.hangQuanLy = ids['qt-bang-nguoi'].children[2].children[3].textContent;
  goi.length = 0;
  await chay('xemMaXacMinh()');
  kq.ma = [post()[0], ids['qt-bi-mat'].textContent.includes('K7PX2M9Q'), ids['qt-bi-mat'].textContent.includes('cho thuy')];
  // Phòng ban
  goi.length = 0;
  chay("chonThe('phong-ban')"); await doi();
  kq.phong = bang('qt-bang-phong').map(r => r.slice(0, 3));
  kq.danhMuc = ids['qt-danh-muc'].children.map(l => l.children[1].textContent);
  timNut(ids['qt-bang-phong'].children[0].children[4], 'Sửa').ls.click();
  kq.sua = [ids['qt-ma-phong'].value, ids['qt-ma-phong'].disabled, ids['qt-ten-phong'].value, ids['qt-danh-muc'].children.map(l => l.children[0].checked)];
  ids['qt-danh-muc'].children[1].children[0].checked = true;
  goi.length = 0;
  await chay('luuPhong()'); await doi();
  kq.luu = post()[0];
  // Đưa máy chưa có phòng vào phòng: việc lâu → bật theo dõi việc nền, xong thì báo
  goi.length = 0;
  viecNen = { co: true, id: 'a'.repeat(32), viec: 'chuyen-phong', nguoi: 'binh', trang_thai: 'dang_chay', bat_dau: 1764400000 };
  timNut(ids['qt-bang-may-chua-phong'].children[0].children[1], 'Đưa vào').ls.click(); await doi();
  kq.chuyen = post()[0];
  kq.nenDangChay = [ids['qt-viec-nen'].hidden, ids['qt-viec-nen'].textContent.startsWith('Box đang làm: Chuyển máy sang phòng')];
  viecNen = Object.assign({}, viecNen, { trang_thai: 'xong', thanh_cong: true, thong_bao: 'Đã chuyển máy moi-02 sang phòng ke-toan.' });
  await chay('taiViecNen()'); await doi();
  kq.nenXong = [ids['qt-viec-nen'].textContent, chay('QT.dongHoNen')];
  // Mã phòng sai bị chặn trên trang
  chay('phongMoi()');
  ids['qt-ma-phong'].value = '1abc'; ids['qt-ten-phong'].value = 'X';
  goi.length = 0;
  await chay('luuPhong()');
  kq.maPhongSai = [post().length, ids['qt-phong-kq'].className];
  // Máy trạm: tình trạng + thu hồi phải gõ lại tên máy
  viecNen = { co: false };
  goi.length = 0;
  chay("chonThe('may')"); await doi();
  kq.may = bang('qt-bang-may').map(r => r.slice(0, 3));
  const hangMay = () => ids['qt-bang-may'].children[1].children[3].children[0];
  timNut(hangMay(), 'Thu hồi').ls.click();
  kq.thuHoiChuaGui = post().filter(p => p.viec === 'thu-hoi-may').length;
  timTag(hangMay(), 'input').value = 'kho-02';
  timNut(hangMay(), 'Thu hồi hẳn').ls.click(); await doi();
  kq.thuHoi = post().filter(p => p.viec === 'thu-hoi-may')[0];
  await chay('capNhatTatCa()'); await doi();
  kq.capNhatTatCa = post().filter(p => p.viec === 'cap-nhat-may')[0];
  // Sao lưu: báo ổ ngoài chưa cắm; danh sách phòng để lấy lại
  chay("chonThe('sao-luu')"); await doi(); await doi();
  kq.saoLuu = [ids['qt-sao-luu-tt'].textContent, ids['qt-chon-phong-lay-lai'].children.map(x => x.value)];
  // Thông báo: điền sẵn, không bao giờ điền mật khẩu; kiểm dạng trước khi gửi
  goi.length = 0;
  chay("chonThe('thong-bao')"); await doi(); await doi();
  kq.email = [ids['qt-email-may-chu'].value, ids['qt-email-cong'].value, ids['qt-email-mat-khau'].value, ids['qt-email-mat-khau'].attrs.placeholder,
              ids['qt-tg-tt'].textContent, ids['qt-tg-chat'].value];
  ids['qt-email-nhan'].value = 'khong-phai-email';
  await chay('luuEmail()');
  kq.emailSai = [post().filter(p => p.viec === 'luu-email').length, ids['qt-email-kq'].className];
  ids['qt-email-nhan'].value = 'ql@htx.vn, kt@htx.vn'; ids['qt-email-mat-khau'].value = 'mk moi';
  viecNen = { co: true, id: 'e'.repeat(32), viec: 'luu-email', nguoi: 'binh', trang_thai: 'dang_chay', bat_dau: 1764400000 };
  await chay('luuEmail()'); await doi();
  kq.emailGui = post().filter(p => p.viec === 'luu-email')[0];
  kq.emailXoaMk = ids['qt-email-mat-khau'].value;
  // Đang theo dõi việc nền mà động cơ quy trình khởi động lại (hỏi lỗi vài lần): không thôi theo dõi ngay
  delete nhanh['/quy-trinh/webhook/onebee-quan-tri-viec-nen'];
  for (let i = 0; i < 3; i++) await chay('taiViecNen()');
  kq.nenSauLoi = chay('QT.dongHoNen !== null');
  nhanh['/quy-trinh/webhook/onebee-quan-tri-viec-nen'] = () => viecNen;
  ids['qt-tg-token'].value = 'sai'; ids['qt-tg-chat'].value = '-100123';
  await chay('luuTelegram()');
  kq.tgSai = post().filter(p => p.viec === 'luu-telegram').length;
  ids['qt-tg-token'].value = ''; await chay('luuTelegram()'); await doi();
  kq.tgGiu = post().filter(p => p.viec === 'luu-telegram')[0];
  chay('dungTheoDoiNen()');
  // Nhật ký qua địa chỉ #nhat-ky
  hash = '#nhat-ky';
  chay('chonThe(docTheTuDiaChi())'); await doi();
  kq.theNhatKy = [ids['the-nhat-ky'].className, ids['the-nguoi'].className, nut['nhat-ky'].attrs['aria-selected']];
  kq.nhatKy = bang('qt-bang-nhat-ky').map(r => r.slice(1));
  kq.theLa = chay("chonThe('khong-co')");
  console.log(JSON.stringify(kq));
  process.exit(0);
})();
"""

    def test_cac_luong_tren_trang(self):
        r = subprocess.run([NODE, "-e", self.HARNESS, f"{STACK}/files/so-dieu-hanh-quan-tri.js"], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        kq = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual((kq["nhanVien"], kq["nhanVienAn"], kq["nhanVienGoi"]), (False, True, ["/api/toi"]))
        self.assertIn("dành cho quản lý và kỹ thuật", kq["nhanVienBao"])
        self.assertEqual((kq["quanLy"], kq["quanLyAn"], kq["ten"]), (True, False, "binh — Quản lý"))
        self.assertEqual(kq["post"], [{"viec": "ds-nguoi", "tham_so": {}}])
        self.assertEqual([r[:3] for r in kq["nguoi"]], [["an", "Nhân viên", "Đang dùng"], ["thuy", "Kế toán, Thủ kho", "Đã khóa"],
                                                        ["binh", "Quản lý", "Đang dùng"]])
        self.assertEqual(kq["tenSai"], [0, "thong-bao loi"])
        self.assertEqual(kq["them"], {"viec": "them-nguoi", "tham_so": {"ten": "lan", "nhom": "ke_toan"}})
        self.assertEqual(kq["biMat"], [False, True, ""])
        self.assertEqual(kq["biMatXoa"], [True, ""])
        self.assertEqual(kq["capLai"], {"viec": "cap-lai-mat-khau", "tham_so": {"ten": "thuy", "dat_lai_2_lop": True}})
        self.assertEqual(kq["xoaTruocKhiGo"], 0)
        self.assertEqual(kq["xoa"], {"viec": "xoa-nguoi", "tham_so": {"ten": "an", "xac_nhan": "an"}})
        self.assertEqual(kq["hangQuanLy"], "Kỹ thuật OneBee quản lý")
        self.assertEqual(kq["ma"], [{"viec": "ma-xac-nhan", "tham_so": {}}, True, True])
        self.assertEqual(kq["phong"], [["ke-toan", "Phòng Kế toán", "GnuCash — sổ sách"], ["kho", "Kho", "—"]])
        self.assertEqual(kq["danhMuc"], ["GnuCash — sổ sách", "VLC"])
        self.assertEqual(kq["sua"], ["ke-toan", True, "Phòng Kế toán", [True, False]])
        self.assertEqual(kq["luu"], {"viec": "luu-phong", "tham_so": {"ma": "ke-toan", "ten": "Phòng Kế toán", "phan_mem": ["gnucash", "vlc"]}})
        self.assertEqual(kq["chuyen"], {"viec": "chuyen-phong", "tham_so": {"may": "moi-02", "ma": "ke-toan"}})
        self.assertEqual(kq["nenDangChay"], [False, True])
        self.assertEqual(kq["nenXong"], ["Đã xong: Chuyển máy sang phòng — Đã chuyển máy moi-02 sang phòng ke-toan.", None])
        self.assertEqual(kq["maPhongSai"], [0, "thong-bao loi"])
        self.assertEqual(kq["theNhatKy"], ["khu hien", "khu", "true"])
        self.assertEqual(kq["nhatKy"], [["binh", "Xem danh sách người dùng", "ten: an", "Xong — Đã tải"]])
        self.assertEqual(kq["theLa"], "nguoi")
        self.assertEqual(kq["may"], [
            ["kt-01", "ke-toan", "Ổn|sao lưu 2 giờ trước · bản 2.3.4"],
            ["kho-02", "—", "Cần xử lý|→ quá 3 ngày chưa sao lưu"],
            ["cu-03", "kho", "Cần xử lý|sao lưu 1 giờ trước · bản 2.1.1|"
             "→ bản OneBee OS 2.1.1 cũ hơn bản tối thiểu 2.2.0 — kỹ thuật chạy lại bộ cài OneBee OS trên máy này"]])
        self.assertEqual(kq["may"][0][2].count("2.3.4"), 1)   # tom_tat đã có phiên bản: trang không hiện lặp lại
        self.assertEqual(kq["thuHoiChuaGui"], 0)
        self.assertEqual(kq["thuHoi"], {"viec": "thu-hoi-may", "tham_so": {"may": "kho-02", "xac_nhan": "kho-02"}})
        self.assertEqual(kq["capNhatTatCa"], {"viec": "cap-nhat-may", "tham_so": {"may": "", "tat_ca": True}})
        self.assertIn("KHÔNG thành công", kq["saoLuu"][0])
        self.assertIn("Ổ sao lưu ngoài CHƯA cắm", kq["saoLuu"][0])
        self.assertEqual(kq["saoLuu"][1], ["ke-toan", "kho"])
        self.assertEqual(kq["email"], ["smtp.gmail.com", "465", "", "Đã có mật khẩu — để trống để giữ", "Đã cài: gửi tới Chat ID -100123.", "-100123"])
        self.assertEqual(kq["emailSai"], [0, "thong-bao loi"])
        self.assertEqual(kq["emailGui"], {"viec": "luu-email", "tham_so": {"may_chu": "smtp.gmail.com", "cong": "465", "tai_khoan": "box@htx.vn",
                                                                           "mat_khau": "mk moi", "nhan": "ql@htx.vn, kt@htx.vn"}})
        self.assertEqual(kq["emailXoaMk"], "")
        self.assertTrue(kq["nenSauLoi"])
        self.assertEqual(kq["tgSai"], 0)
        self.assertEqual(kq["tgGiu"], {"viec": "luu-telegram", "tham_so": {"token": "", "chat_id": "-100123"}})


if __name__ == "__main__":
    unittest.main()
