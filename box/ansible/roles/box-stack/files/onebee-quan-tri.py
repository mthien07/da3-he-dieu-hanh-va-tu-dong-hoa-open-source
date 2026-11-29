#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kênh quản trị từ trang "Quản trị đơn vị" xuống Box (quản lý bởi OneBee OS). Chỉ lệnh onebee-box (root) gọi.

Node-RED ghi mỗi yêu cầu thành <thư-mục-yêu-cầu>/<id>.json; tệp đó KHÔNG được tin: kiểm dạng từng trường, danh sách việc cho phép
nằm ở đây (VIEC), và trước khi làm, root tự hỏi lại /api/toi qua Caddy bằng chính cookie phiên kèm theo (xac-minh) — Node-RED bị chiếm
cũng không tự bịa ra được một phiên quản lý đang sống.

  doc <thư-mục-yêu-cầu> <id> <thư-mục-tạm>
      Đọc và kiểm một yêu cầu rồi XÓA tệp yêu cầu (trong đó có cookie phiên). Cookie sang tệp tạm 0600, ngữ cảnh (người, việc,
      tham số không bí mật) sang tệp tạm 0600, tham số bí mật mỗi cái một tệp 0600. In một dòng, các trường ngăn bằng \\x1f:
        LAM <việc> <người> <tệp-cookie> <tệp-ngữ-cảnh> [<tham số theo thứ tự của VIEC>…]
        LOI <lý do>
  xac-minh <tệp-cookie> <người>
      Hỏi GET /api/toi qua Caddy trên chính Box (127.0.0.1:443, tên Box, CA riêng). Thoát 0 khi mã 200, đúng tên người và vai trò
      quan_ly hoặc ky_thuat; ngược lại in lý do, thoát 1. Biến: ONEBEE_QT_TEN_BOX, ONEBEE_QT_CA (ONEBEE_QT_API chỉ cho bài kiểm).
  ket-qua <thư-mục-yêu-cầu> <id> <0|1> <thông báo> [<tệp-ngữ-cảnh>]
      Ghi <id>.ket-qua.json cho Node-RED (uid 1000, 0600): du_lieu đọc từ tệp ONEBEE_QT_DU_LIEU (JSON) nếu có, bí mật một lần từ tệp
      ONEBEE_QT_BI_MAT nếu có. Rồi thêm một dòng vào nhật ký ONEBEE_QT_NHAT_KY (không có bí mật nào).
      ONEBEE_QT_KHONG_NHAT_KY=1: không ghi nhật ký (việc vừa giao cho việc nền — nhật ký ghi khi việc xong).
  viec-nen <thư-mục-trạng-thái> <id> <dang_chay|xong> <0|1> <thông báo> <tệp-ngữ-cảnh>
      Ghi viec-nen.json (root:1000 0640): việc lâu nào đang chạy / vừa xong, ai bấm, kết quả. Khi "xong" thì thêm dòng nhật ký.
  xuat-nhat-ky <tệp-nhật-ký> <thư-mục-trạng-thái>
      200 dòng cuối của nhật ký (kể cả bản đã xoay vòng hôm trước, <tệp>.1) → <thư-mục-trạng-thái>/nhat-ky.json (root:1000 0640).
  don <thư-mục-yêu-cầu>
      Xóa tệp yêu cầu, kết quả, tệp tạm quá 10 phút (kết quả có thể mang mật khẩu tạm, không để lâu).
"""
import http.client
import json
import os
import re
import socket
import ssl
import stat
import sys
import tempfile
import time
import unicodedata

HEX32 = re.compile(r"[0-9a-f]{32}")
NGUOI = re.compile(r"[A-Za-z0-9._-]{1,64}")
# Giá trị cookie theo cookie-octet của RFC 6265 (mã phiên Authelia có cả "#"): không dấu cách, nháy kép, phẩy, chấm phẩy, gạch chéo
# ngược hay ký tự điều khiển — nên không chèn thêm được cookie hay dòng tiêu đề nào khi gửi lại cho Caddy
GIA_COOKIE = r"[\x21\x23-\x2B\x2D-\x3A\x3C-\x5B\x5D-\x7E]{1,512}"
COOKIE = re.compile(r"authelia_session[A-Za-z0-9_-]*=" + GIA_COOKIE + r"(; authelia_session[A-Za-z0-9_-]*=" + GIA_COOKIE + r"){0,3}")
VAI_TRO = ("quan_ly", "ky_thuat")
TACH = "\x1f"
GIAY_DON = 600
TOI_DA_YEU_CAU = 16 * 1024
NHAT_KY_XUAT = 200
UID_NODE = 1000


class Loi(Exception):
    pass


# ---------- Danh sách việc cho phép ----------
# Mỗi việc: danh sách tham số theo thứ tự onebee-box nhận. Mỗi tham số: (tên, kiểu, tùy chọn).
#   "mau"    chuỗi khớp hết regex (tùy chọn)
#   "chon"   một giá trị trong bộ (tùy chọn)
#   "bool"   true/false → "1"/"0" (thiếu = false)
#   "chu"    chữ tự do (bỏ ký tự điều khiển, không có " \ $ `), 1 tới (tùy chọn) ký tự
#   "ds-mau" danh sách tối đa 30 chuỗi khớp regex (tùy chọn) → các giá trị nối bằng dấu cách
#   "bi-mat" mật khẩu, token…: không vào nhật ký, không vào dòng lệnh — ghi ra tệp tạm 0600, onebee-box nhận ĐƯỜNG DẪN tệp đó.
#            Trống = giữ giá trị cũ (tệp rỗng). Tùy chọn: regex phải khớp khi không trống (None = chữ in được bất kỳ, tối đa 256)
# Thêm việc mới ở đây VÀ trong hàm quan_tri_thuc_hien của onebee-box (việc chỉ có ở một bên thì không chạy được).
TEN = r"[a-z0-9][a-z0-9-]{0,31}"
MA_PHONG = r"[a-z][a-z0-9-]{1,19}"
GOI = r"[a-z0-9][a-z0-9+.-]{1,62}"
TEN_HOAC_RONG = r"|[a-z0-9][a-z0-9-]{0,31}"
MAY_CHU = r"[A-Za-z0-9]([A-Za-z0-9-]{0,62}[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]{0,62}[A-Za-z0-9])?){0,8}"
EMAIL = r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(\.[A-Za-z0-9-]{1,63}){1,8}"
TAI_KHOAN = r"[A-Za-z0-9._%+@-]{1,254}"
DS_EMAIL = EMAIL + r"(, ?" + EMAIL + r"){0,4}"
TOKEN_TELEGRAM = r"[0-9]{5,12}:[A-Za-z0-9_-]{30,64}"
CHAT_TELEGRAM = r"-?[0-9]{1,20}"
NHOM_WEB = ("nhan_vien", "thu_kho", "ke_toan")   # quản lý, kỹ thuật: kỹ thuật tạo bằng lệnh (không tự nâng quyền qua web)
VIEC = {
    "ds-nguoi": [],
    "them-nguoi": [("ten", "mau", TEN), ("nhom", "chon", NHOM_WEB)],
    "cap-lai-mat-khau": [("ten", "mau", TEN), ("dat_lai_2_lop", "bool", None)],
    "xoa-nguoi": [("ten", "mau", TEN), ("xac_nhan", "mau", TEN)],
    "ma-xac-nhan": [],
    "ds-phong": [],
    "luu-phong": [("ma", "mau", MA_PHONG), ("ten", "chu", 60), ("phan_mem", "ds-mau", GOI)],
    "chuyen-phong": [("may", "mau", TEN), ("ma", "mau", MA_PHONG)],
    "doi-mat-khau-phong": [("ma", "mau", MA_PHONG)],
    "ds-may": [],
    "trang-thai-sao-luu": [],
    "sao-luu-ngay": [],
    "lay-lai-phong": [("ma", "mau", MA_PHONG)],
    "cap-nhat-may": [("may", "mau", TEN_HOAC_RONG), ("tat_ca", "bool", None)],
    "dong-bo-may": [("may", "mau", TEN_HOAC_RONG), ("tat_ca", "bool", None)],
    "thu-hoi-may": [("may", "mau", TEN), ("xac_nhan", "mau", TEN)],
    "xem-email": [],
    "luu-email": [("may_chu", "mau", MAY_CHU), ("cong", "chon", ("25", "465", "587")), ("tai_khoan", "mau", TAI_KHOAN),
                  ("mat_khau", "bi-mat", None), ("nhan", "mau", DS_EMAIL)],
    "thu-email": [],
    "xem-telegram": [],
    "luu-telegram": [("token", "bi-mat", TOKEN_TELEGRAM), ("chat_id", "mau", CHAT_TELEGRAM)],
    "thu-telegram": [],
}


def sach(x, n):
    """Chữ người dùng gửi lên: bỏ ký tự điều khiển, cắt ngắn."""
    s = "".join(c for c in str(x) if not unicodedata.category(c).startswith("C")).strip()
    return s[:n]


def mo_doc(duong, gioi_han):
    """Đọc tệp thường không theo liên kết mềm, không treo ở FIFO, giới hạn cỡ."""
    try:
        fd = os.open(duong, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        raise Loi("Không đọc được tệp yêu cầu")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > gioi_han:
            raise Loi("Tệp yêu cầu sai dạng")
        return os.read(fd, gioi_han + 1)
    finally:
        os.close(fd)


def doc_json(duong, gioi_han):
    try:
        v = json.loads(mo_doc(duong, gioi_han).decode("utf-8"))
    except (ValueError, RecursionError):
        raise Loi("Tệp yêu cầu sai dạng (không phải JSON)")
    if not isinstance(v, dict):
        raise Loi("Tệp yêu cầu sai dạng")
    return v


def ghi(d, ten, noi_dung, chu, mode):
    """Tệp tạm tạo mới (O_EXCL, không theo liên kết mềm) rồi đổi tên: người đọc không thấy tệp ghi dở."""
    dich = os.path.join(d, ten)
    tam = dich + ".tam"
    try:
        os.unlink(tam)
    except FileNotFoundError:
        pass
    fd = os.open(tam, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        if os.geteuid() == 0:
            os.fchown(fd, chu[0], chu[1])
        os.fchmod(fd, mode)
        b = noi_dung.encode("utf-8")
        while b:
            b = b[os.write(fd, b):]
        os.fsync(fd)
    finally:
        os.close(fd)
    os.rename(tam, dich)


def tep_tam(thu_muc, tien_to, noi_dung):
    os.makedirs(thu_muc, mode=0o700, exist_ok=True)
    fd, duong = tempfile.mkstemp(prefix=tien_to, dir=thu_muc)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(noi_dung)
    return duong


def kiem_tham_so(viec, ts):
    """Trả (giá trị theo thứ tự, tham số an toàn để ghi nhật ký, {tên: bí mật})."""
    if not isinstance(ts, dict):
        raise Loi("Tham số phải là một đối tượng")
    ten_hop_le = {t[0] for t in VIEC[viec]}
    la = sorted(k for k in ts if k not in ten_hop_le)
    if la:
        raise Loi("Tham số không được nhận: " + ", ".join(sach(k, 40) for k in la[:5]))
    gia_tri, an_toan, bi_mat = [], {}, {}
    for ten, kieu, tuy_chon in VIEC[viec]:
        v = ts.get(ten)
        if kieu == "mau":
            if not isinstance(v, str) or not re.fullmatch(tuy_chon, v):
                raise Loi("Tham số " + ten + " không hợp lệ")
            gt = v
        elif kieu == "chon":
            if not isinstance(v, str) or v not in tuy_chon:
                raise Loi("Tham số " + ten + " phải là một trong: " + ", ".join(tuy_chon))
            gt = v
        elif kieu == "bool":
            if v is not None and not isinstance(v, bool):
                raise Loi("Tham số " + ten + " phải là có hoặc không")
            gt = "1" if v else "0"
        elif kieu == "chu":
            if not isinstance(v, str):
                raise Loi("Tham số " + ten + " phải là chữ")
            gt = sach(v, tuy_chon)
            if not gt or any(c in gt for c in '"\\$`'):
                raise Loi("Tham số " + ten + " trống hoặc có ký tự không được phép (\" \\ $ `)")
        elif kieu == "bi-mat":
            if v is None:
                v = ""
            if not isinstance(v, str) or len(v) > 256 or any(unicodedata.category(c).startswith("C") for c in v):
                raise Loi("Tham số " + ten + " không hợp lệ")
            if v and tuy_chon and not re.fullmatch(tuy_chon, v):
                raise Loi("Tham số " + ten + " sai dạng")
            bi_mat[ten] = v
            an_toan[ten] = "(đã nhập mới)" if v else "(giữ nguyên)"
            continue
        elif kieu == "ds-mau":
            if v is None:
                v = []
            if not isinstance(v, list) or len(v) > 30 or not all(isinstance(x, str) and re.fullmatch(tuy_chon, x) for x in v):
                raise Loi("Tham số " + ten + " không hợp lệ")
            gt = " ".join(dict.fromkeys(v))
        else:
            raise Loi("Kiểu tham số chưa hỗ trợ: " + kieu)
        gia_tri.append(gt)
        an_toan[ten] = gt
    return gia_tri, an_toan, bi_mat


def doc_yeu_cau(d, id_, tam):
    if not HEX32.fullmatch(id_):
        raise Loi("Mã yêu cầu phải là 32 ký tự hex")
    duong = os.path.join(d, id_ + ".json")
    try:
        v = doc_json(duong, TOI_DA_YEU_CAU)
    finally:
        # Tệp yêu cầu có cookie phiên: xóa ngay khi đã đọc (kể cả khi sai dạng); liên kết mềm cũng xóa (unlink không theo liên kết)
        try:
            os.unlink(duong)
        except OSError:
            pass
    if v.get("id") != id_:
        raise Loi("Mã yêu cầu trong tệp không khớp tên tệp")
    viec = v.get("viec")
    if not isinstance(viec, str) or viec not in VIEC:
        raise Loi("Việc này không có trong danh sách cho phép")
    nguoi = v.get("nguoi")
    if not isinstance(nguoi, str) or not NGUOI.fullmatch(nguoi):
        raise Loi("Thiếu hoặc sai tên người gửi yêu cầu")
    cookie = v.get("cookie")
    if not isinstance(cookie, str) or not COOKIE.fullmatch(cookie):
        raise Loi("Yêu cầu không kèm phiên đăng nhập hợp lệ")
    gia_tri, an_toan, bi_mat = kiem_tham_so(viec, v.get("tham_so", {}))
    tep_cookie = tep_tam(tam, "onebee-qt-cookie.", cookie)
    tep_ngu_canh = tep_tam(tam, "onebee-qt-ngu-canh.", json.dumps({"nguoi": nguoi, "viec": viec, "tham_so": an_toan}, ensure_ascii=False))
    cac_tep_bi_mat = {ten: tep_tam(tam, "onebee-qt-bi-mat.", gt) for ten, gt in bi_mat.items()}
    ra = []
    for ten, kieu, _ in VIEC[viec]:
        ra.append(cac_tep_bi_mat[ten] if ten in cac_tep_bi_mat else gia_tri.pop(0))
    for x in [viec, nguoi, tep_cookie, tep_ngu_canh] + ra:
        if TACH in x or "\n" in x:
            raise Loi("Tham số chứa ký tự không được phép")
    return ["LAM", viec, nguoi, tep_cookie, tep_ngu_canh] + ra


class HttpsQuaTenBox(http.client.HTTPSConnection):
    """Nối tới 127.0.0.1 nhưng bắt tay TLS theo tên Box (SNI + kiểm chứng chỉ do CA riêng cấp cho tên đó)."""

    def __init__(self, ten_box, ca, **kw):
        ctx = ssl.create_default_context(cafile=ca)
        super().__init__("127.0.0.1", 443, context=ctx, **kw)
        self.ten_box = ten_box
        self.ctx = ctx

    def connect(self):
        s = socket.create_connection(("127.0.0.1", 443), self.timeout)
        self.sock = self.ctx.wrap_socket(s, server_hostname=self.ten_box)


def xac_minh(tep_cookie, nguoi):
    cookie = mo_doc(tep_cookie, 4096).decode("utf-8", errors="replace").strip()
    if not COOKIE.fullmatch(cookie):
        raise Loi("Phiên đăng nhập kèm yêu cầu sai dạng")
    ten_box = os.environ.get("ONEBEE_QT_TEN_BOX", "")
    api = os.environ.get("ONEBEE_QT_API", "")
    if api:
        # Chỉ bài kiểm đặt biến này: API giả bằng HTTP trên chính máy
        m = re.fullmatch(r"http://127\.0\.0\.1:(\d{1,5})", api)
        if not m:
            raise Loi("ONEBEE_QT_API chỉ nhận http://127.0.0.1:<cổng>")
        c = http.client.HTTPConnection("127.0.0.1", int(m.group(1)), timeout=10)
    else:
        if not re.fullmatch(r"box\.[a-z0-9-]+\.onebee\.internal", ten_box):
            raise Loi("Thiếu tên Box để hỏi phiên đăng nhập")
        c = HttpsQuaTenBox(ten_box, os.environ.get("ONEBEE_QT_CA", ""), timeout=10)
    tieu_de = {"Accept": "application/json", "Cookie": cookie}
    if ten_box:
        tieu_de["Host"] = ten_box
    try:
        c.request("GET", "/api/toi", headers=tieu_de)
        r = c.getresponse()
        than = r.read(65536)
    except (OSError, http.client.HTTPException, ssl.SSLError) as e:
        raise Loi("Không hỏi được phiên đăng nhập qua Caddy: " + sach(e, 200))
    finally:
        c.close()
    if r.status in (401, 403) or 300 <= r.status < 400:
        raise Loi("Phiên đăng nhập không còn hiệu lực — đăng nhập lại rồi bấm lại")
    if r.status != 200:
        raise Loi("Hỏi phiên đăng nhập trả mã " + str(r.status))
    try:
        v = json.loads(than.decode("utf-8"))
    except ValueError:
        raise Loi("Hỏi phiên đăng nhập trả dữ liệu lạ")
    if not isinstance(v, dict) or v.get("ten") != nguoi:
        raise Loi("Phiên đăng nhập không phải của người gửi yêu cầu")
    if v.get("vai_tro") not in VAI_TRO:
        raise Loi("Chỉ quản lý hoặc kỹ thuật được dùng trang Quản trị đơn vị")


def doc_tep_tuy_chon(bien, gioi_han):
    duong = os.environ.get(bien, "")
    if not duong:
        return None
    try:
        return mo_doc(duong, gioi_han)
    except Loi:
        return None


def ket_qua(d, id_, ok, thong_bao, tep_ngu_canh):
    if not HEX32.fullmatch(id_):
        raise Loi("Mã yêu cầu phải là 32 ký tự hex")
    kq = {"id": id_, "thanh_cong": ok, "thong_bao": sach(thong_bao, 600), "luc": int(time.time())}
    if ok:
        du = doc_tep_tuy_chon("ONEBEE_QT_DU_LIEU", 1024 * 1024)
        if du:
            try:
                kq["du_lieu"] = json.loads(du.decode("utf-8"))
            except ValueError:
                pass
        bm = doc_tep_tuy_chon("ONEBEE_QT_BI_MAT", 4096)
        if bm:
            bm = bm.decode("utf-8", errors="replace").strip()
            if re.fullmatch(r"[\x21-\x7e]{1,256}", bm):
                kq["bi_mat_mot_lan"] = bm
    ghi(d, id_ + ".ket-qua.json", json.dumps(kq, ensure_ascii=False) + "\n", (UID_NODE, UID_NODE), 0o600)
    if os.environ.get("ONEBEE_QT_KHONG_NHAT_KY") != "1":
        ghi_nhat_ky(doc_ngu_canh(tep_ngu_canh), ok, kq["thong_bao"])


def doc_ngu_canh(tep):
    if not tep:
        return {}
    try:
        return doc_json(tep, 65536)
    except Loi:
        return {}


def ghi_nhat_ky(ngu_canh, ok, thong_bao):
    nhat_ky = os.environ.get("ONEBEE_QT_NHAT_KY", "")
    if not nhat_ky:
        return
    dong = {"luc": int(time.time()), "nguoi": sach(ngu_canh.get("nguoi", "?"), 64), "viec": sach(ngu_canh.get("viec", "?"), 40),
            "tham_so": ngu_canh.get("tham_so") if isinstance(ngu_canh.get("tham_so"), dict) else {},
            "thanh_cong": ok, "thong_bao": sach(thong_bao, 600)}
    os.makedirs(os.path.dirname(nhat_ky), mode=0o750, exist_ok=True)
    fd = os.open(nhat_ky, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
    try:
        os.write(fd, (json.dumps(dong, ensure_ascii=False) + "\n").encode("utf-8"))
    finally:
        os.close(fd)


def viec_nen(d, id_, trang_thai, ok, thong_bao, tep_ngu_canh):
    if not HEX32.fullmatch(id_) or trang_thai not in ("dang_chay", "xong"):
        raise Loi("Tham số việc nền sai")
    nc = doc_ngu_canh(tep_ngu_canh)
    try:
        cu = doc_json(os.path.join(d, "viec-nen.json"), 65536)
    except Loi:
        cu = {}
    bay_gio = int(time.time())
    v = {"id": id_, "viec": sach(nc.get("viec", "?"), 40), "nguoi": sach(nc.get("nguoi", "?"), 64),
         "tham_so": nc.get("tham_so") if isinstance(nc.get("tham_so"), dict) else {},
         "trang_thai": trang_thai, "thanh_cong": ok, "thong_bao": sach(thong_bao, 600),
         "bat_dau": cu.get("bat_dau", bay_gio) if cu.get("id") == id_ else bay_gio,
         "xong_luc": bay_gio if trang_thai == "xong" else 0}
    ghi(d, "viec-nen.json", json.dumps(v, ensure_ascii=False) + "\n", (0, UID_NODE), 0o640)
    if trang_thai == "xong":
        ghi_nhat_ky(nc, ok, thong_bao)


def xuat_nhat_ky(nhat_ky, d):
    dong = []
    for tep in (nhat_ky + ".1", nhat_ky):
        try:
            with open(tep, encoding="utf-8", errors="replace") as f:
                for x in f:
                    try:
                        v = json.loads(x)
                    except ValueError:
                        continue
                    if isinstance(v, dict):
                        dong.append(v)
        except FileNotFoundError:
            pass
    dong = dong[-NHAT_KY_XUAT:]
    dong.reverse()
    ghi(d, "nhat-ky.json", json.dumps({"cap_nhat_luc": int(time.time()), "dong": dong}, ensure_ascii=False) + "\n", (0, UID_NODE), 0o640)


def don(d):
    bay_gio = time.time()
    for ten in os.listdir(d):
        if re.fullmatch(r"[0-9a-f]{32}\.(json|ket-qua\.json)(\.tam)?|[0-9a-f]{32}\.json\..+", ten):
            try:
                if bay_gio - os.lstat(os.path.join(d, ten)).st_mtime > GIAY_DON:
                    os.unlink(os.path.join(d, ten))
            except OSError:
                pass


def main(a):
    if not a:
        sys.exit(__doc__)
    lenh = a[0]
    try:
        if lenh == "doc" and len(a) == 4:
            try:
                print(TACH.join(doc_yeu_cau(a[1], a[2], a[3])))
            except Loi as e:
                print("LOI" + TACH + str(e))
            return 0
        if lenh == "xac-minh" and len(a) == 3:
            try:
                xac_minh(a[1], a[2])
            except Loi as e:
                print(str(e))
                return 1
            return 0
        if lenh == "ket-qua" and len(a) in (5, 6):
            ket_qua(a[1], a[2], a[3] == "1", a[4], a[5] if len(a) == 6 else "")
            return 0
        if lenh == "viec-nen" and len(a) == 7:
            viec_nen(a[1], a[2], a[3], a[4] == "1", a[5], a[6])
            return 0
        if lenh == "xuat-nhat-ky" and len(a) == 3:
            xuat_nhat_ky(a[1], a[2])
            return 0
        if lenh == "don" and len(a) == 2:
            don(a[1])
            return 0
    except Loi as e:
        sys.exit("LỖI: " + str(e))
    except OSError as e:
        sys.exit("LỖI: " + str(e))
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
