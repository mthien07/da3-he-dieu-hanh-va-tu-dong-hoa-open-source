#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Giao tiếp NetBird REST API cho OneBee Box (chỉ thư viện chuẩn Python 3):
  onebee-netbird-api.py ds-nhom [--url <https://...>]
  onebee-netbird-api.py kiem-tra
  onebee-netbird-api.py tao-khoa <ten-may> [--het-giay 600] [--ghi-tep <duong-dan>]
  onebee-netbird-api.py tim-peer <ten-may> [--ip <IPv4>] [--bo-qua-ip <IPv4>]
  onebee-netbird-api.py xoa-peer <ten-may> [--ip <IPv4>] [--bo-qua-ip <IPv4>]
"""
import ipaddress
import json
import os
import re
import stat
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

MAC_DINH_API = "https://api.netbird.io"
MAC_DINH_CONF = "/etc/onebee-box/secrets/netbird-api"

RE_TEN_MAY = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
RE_NHOM = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
RE_TOKEN = re.compile(r"^[\x21-\x7e]{8,512}$")
RE_SETUP_KEY = re.compile(r"^[A-Za-z0-9._=-]{8,255}$")
RE_URL_HTTPS = re.compile(r"^https://[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$")
RE_URL_HTTP_LOCAL = re.compile(r"^http://(127\.0\.0\.1|localhost)(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$")


class LoiApi(Exception):
    """Lỗi có mã thoát riêng (mặc định 1)."""

    def __init__(self, thong_bao, ma=1):
        super().__init__(thong_bao)
        self.ma = ma


class ChongChuyenHuong(urllib.request.HTTPRedirectHandler):
    """Không bao giờ tự theo chuyển hướng 3xx để tránh rò header Authorization sang máy chủ khác."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise LoiApi(f"Máy chủ NetBird API trả chuyển hướng HTTP {code} — từ chối theo để bảo vệ token")


def an_token(chuoi, token=""):
    s = str(chuoi)
    return s.replace(token, "***") if token else s


def sach(x, gioi_han=200):
    s = "".join(c for c in str(x) if not unicodedata.category(c).startswith("C")).strip()
    return s[:gioi_han]


def kiem_ip4(x, ten_truong="IP"):
    s = str(x or "").strip()
    if not s:
        return ""
    try:
        return str(ipaddress.IPv4Address(s))
    except ValueError:
        raise LoiApi(f"{ten_truong} không hợp lệ: {s}")


def ip_peer(p):
    raw = str(p.get("ip") or "").split("/")[0].strip()
    if not raw:
        return ""
    try:
        return str(ipaddress.IPv4Address(raw))
    except ValueError:
        return ""


def ten_ngan_cac_truong(p):
    kq = set()
    for khoa in ("dns_label", "name", "hostname"):
        v = p.get(khoa)
        if isinstance(v, str) and v.strip():
            kq.add(v.strip().lower().split(".")[0])
    return kq


def kiem_url(url):
    u = str(url or "").strip().rstrip("/")
    if not u:
        u = MAC_DINH_API
    cho_http_local = os.environ.get("ONEBEE_NETBIRD_API_CHO_PHEP_HTTP_LOCAL") == "1"
    if RE_URL_HTTPS.fullmatch(u):
        return u
    if cho_http_local and RE_URL_HTTP_LOCAL.fullmatch(u):
        return u
    raise LoiApi("API_URL NetBird không hợp lệ (chỉ nhận https://... không chứa user/query/fragment)")


def thoi_gian_cho():
    try:
        giay = int(os.environ.get("ONEBEE_NETBIRD_API_TIMEOUT", "15"))
    except ValueError:
        giay = 15
    return max(1, min(giay, 60))


def doc_cau_hinh(duong=None):
    tep = duong or os.environ.get("ONEBEE_NETBIRD_API_CONF") or MAC_DINH_CONF
    try:
        fd = os.open(tep, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError as e:
        raise LoiApi(f"Không đọc được cấu hình NetBird API ({tep}): {e.strerror or e}")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > 16384:
            raise LoiApi("Tệp cấu hình NetBird API sai dạng hoặc quá lớn")
        nd = os.read(fd, 16385).decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise LoiApi("Tệp cấu hình NetBird API không phải UTF-8")
    finally:
        os.close(fd)

    kv = {}
    for dong in nd.splitlines():
        d = dong.strip()
        if not d or d.startswith("#") or "=" not in d:
            continue
        k, v = d.split("=", 1)
        k = k.strip()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
            v = v[1:-1]
        if k in ("TOKEN", "GROUP_ID", "API_URL"):
            kv[k] = v

    token = kv.get("TOKEN", "")
    group_id = kv.get("GROUP_ID", "")
    api_url = kiem_url(kv.get("API_URL", ""))
    if not RE_TOKEN.fullmatch(token):
        raise LoiApi("TOKEN trong cấu hình NetBird API thiếu hoặc sai dạng")
    if not RE_NHOM.fullmatch(group_id):
        raise LoiApi("GROUP_ID trong cấu hình NetBird API thiếu hoặc sai dạng")
    return {"token": token, "group_id": group_id, "api_url": api_url}


def goi_api(method, api_url, path, token, payload=None, chap_nhan_404=False):
    url = f"{api_url}{path}"
    data = None
    headers = {
        "Authorization": f"Token {token}",
        "Accept": "application/json",
    }
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    opener = urllib.request.build_opener(ChongChuyenHuong())
    try:
        with opener.open(req, timeout=thoi_gian_cho()) as resp:
            body = resp.read(2 * 1024 * 1024)
            return resp.status, body
    except urllib.error.HTTPError as e:
        body = b""
        try:
            body = e.read(16384)
        except OSError:
            pass
        if chap_nhan_404 and e.code == 404:
            return 404, body
        chi_tiet = ""
        if body:
            try:
                j = json.loads(body.decode("utf-8", errors="replace"))
                if isinstance(j, dict):
                    chi_tiet = sach(j.get("message") or j.get("error") or "", 180)
            except ValueError:
                chi_tiet = sach(body.decode("utf-8", errors="replace"), 180)
        raise LoiApi(
            an_token(f"NetBird API trả HTTP {e.code}" + (f": {chi_tiet}" if chi_tiet else ""), token)
        )
    except urllib.error.URLError as e:
        raise LoiApi(an_token(f"Không kết nối được NetBird API: {e.reason}", token))
    except OSError as e:
        raise LoiApi(an_token(f"Lỗi mạng khi gọi NetBird API: {e}", token))


def goi_json(method, api_url, path, token, payload=None):
    _, body = goi_api(method, api_url, path, token, payload=payload)
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise LoiApi("NetBird API trả dữ liệu không phải JSON hợp lệ")


def cmd_ds_nhom(args):
    url = MAC_DINH_API
    i = 0
    while i < len(args):
        if args[i] == "--url":
            if i + 1 >= len(args):
                raise LoiApi("Thiếu giá trị cho --url")
            url = args[i + 1]
            i += 2
        else:
            raise LoiApi("Cách dùng: ds-nhom [--url <https://...>]")
    api_url = kiem_url(url)
    token = os.environ.get("ONEBEE_NETBIRD_TOKEN", "").strip()
    if not token and not sys.stdin.isatty():
        token = sys.stdin.readline().strip()
    if not RE_TOKEN.fullmatch(token):
        raise LoiApi("Thiếu hoặc sai dạng NetBird API Token")
    ds = goi_json("GET", api_url, "/api/groups", token)
    if not isinstance(ds, list):
        raise LoiApi("Phản hồi /api/groups không phải danh sách")
    for g in ds:
        if not isinstance(g, dict):
            continue
        gid = sach(g.get("id") or "", 128)
        ten = sach(g.get("name") or "", 128)
        if gid:
            print(f"{gid}\t{ten}")


def cmd_kiem_tra(args):
    if args:
        raise LoiApi("Cách dùng: kiem-tra")
    cfg = doc_cau_hinh()
    ds = goi_json("GET", cfg["api_url"], "/api/groups", cfg["token"])
    if not isinstance(ds, list):
        raise LoiApi("Phản hồi /api/groups không phải danh sách")
    khop = next((g for g in ds if isinstance(g, dict) and str(g.get("id") or "") == cfg["group_id"]), None)
    if not khop:
        raise LoiApi(f"Không tìm thấy Group ID '{cfg['group_id']}' trên NetBird — kiểm tra lại GROUP_ID")
    ten = sach(khop.get("name") or cfg["group_id"], 128)
    print(f"Đã kết nối NetBird API — nhóm '{ten}' ({cfg['group_id']}) hợp lệ.")


def ghi_khoa_tep(duong, khoa):
    thu_muc = os.path.dirname(os.path.abspath(duong))
    if not os.path.isdir(thu_muc):
        raise LoiApi(f"Thư mục chứa tệp khóa không tồn tại: {thu_muc}")
    try:
        fd = os.open(duong, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    except OSError as e:
        raise LoiApi(f"Không ghi được tệp setup key ({duong}): {e.strerror or e}")
    try:
        os.fchmod(fd, 0o600)
        b = (khoa + "\n").encode("utf-8")
        while b:
            b = b[os.write(fd, b):]
        os.fsync(fd)
    finally:
        os.close(fd)


def cmd_tao_khoa(args):
    if not args:
        raise LoiApi("Cách dùng: tao-khoa <ten-may> [--het-giay 600] [--ghi-tep <duong-dan>]")
    ten = args[0]
    if not RE_TEN_MAY.fullmatch(ten):
        raise LoiApi("Tên máy không hợp lệ (chữ thường, số, gạch ngang; tối đa 32 ký tự)")
    het_giay = 600
    ghi_tep = ""
    i = 1
    while i < len(args):
        a = args[i]
        if a == "--het-giay":
            if i + 1 >= len(args):
                raise LoiApi("Thiếu giá trị cho --het-giay")
            try:
                het_giay = int(args[i + 1])
            except ValueError:
                raise LoiApi("--het-giay phải là số nguyên từ 60 đến 86400")
            if not 60 <= het_giay <= 86400:
                raise LoiApi("--het-giay phải nằm trong khoảng 60..86400")
            i += 2
        elif a == "--ghi-tep":
            if i + 1 >= len(args) or not args[i + 1]:
                raise LoiApi("Thiếu đường dẫn cho --ghi-tep")
            ghi_tep = args[i + 1]
            i += 2
        else:
            raise LoiApi("Cách dùng: tao-khoa <ten-may> [--het-giay 600] [--ghi-tep <duong-dan>]")

    cfg = doc_cau_hinh()
    payload = {
        "name": f"onebee-{ten}-{int(time.time())}",
        "type": "one-off",
        "expires_in": het_giay,
        "revoked": False,
        "auto_groups": [cfg["group_id"]],
        "usage_limit": 1,
        "ephemeral": False,
    }
    res = goi_json("POST", cfg["api_url"], "/api/setup-keys", cfg["token"], payload=payload)
    if not isinstance(res, dict):
        raise LoiApi("Phản hồi tạo setup key không phải JSON object")
    khoa = res.get("key")
    if not isinstance(khoa, str) or not RE_SETUP_KEY.fullmatch(khoa):
        raise LoiApi("NetBird API không trả về setup key hợp lệ")
    key_id = sach(res.get("id") or "", 128)
    if ghi_tep:
        ghi_khoa_tep(ghi_tep, khoa)
        print(json.dumps({"id": key_id, "het_giay": het_giay}, ensure_ascii=False))
    else:
        print(khoa)


def phan_tich_tham_so_peer(args, ten_lenh):
    if not args:
        raise LoiApi(f"Cách dùng: {ten_lenh} <ten-may> [--ip <IPv4>] [--bo-qua-ip <IPv4>]")
    ten = args[0]
    if not RE_TEN_MAY.fullmatch(ten):
        raise LoiApi("Tên máy không hợp lệ (chữ thường, số, gạch ngang; tối đa 32 ký tự)")
    ip = ""
    bo_qua_ip = ""
    i = 1
    while i < len(args):
        a = args[i]
        if a == "--ip":
            if i + 1 >= len(args):
                raise LoiApi("Thiếu giá trị cho --ip")
            ip = kiem_ip4(args[i + 1], "--ip")
            i += 2
        elif a == "--bo-qua-ip":
            if i + 1 >= len(args):
                raise LoiApi("Thiếu giá trị cho --bo-qua-ip")
            bo_qua_ip = kiem_ip4(args[i + 1], "--bo-qua-ip") if args[i + 1].strip() else ""
            i += 2
        else:
            raise LoiApi(f"Cách dùng: {ten_lenh} <ten-may> [--ip <IPv4>] [--bo-qua-ip <IPv4>]")
    return ten, ip, bo_qua_ip


def loc_peer(ds, ten, ip, bo_qua_ip):
    if not isinstance(ds, list):
        raise LoiApi("Phản hồi /api/peers không phải danh sách")
    khop = []
    for p in ds:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or "").strip()
        pip = ip_peer(p)
        if not pid or not pip:
            continue
        if bo_qua_ip and pip == bo_qua_ip:
            continue
        if ip:
            if pip == ip:
                khop.append((pid, pip, sach(p.get("name") or p.get("dns_label") or p.get("hostname") or ten, 128)))
        elif ten in ten_ngan_cac_truong(p):
            khop.append((pid, pip, sach(p.get("name") or p.get("dns_label") or p.get("hostname") or ten, 128)))
    return khop


def cmd_tim_peer(args):
    ten, ip, bo_qua_ip = phan_tich_tham_so_peer(args, "tim-peer")
    cfg = doc_cau_hinh()
    ds = goi_json("GET", cfg["api_url"], "/api/peers", cfg["token"])
    khop = loc_peer(ds, ten, ip, bo_qua_ip)
    if not khop:
        raise LoiApi(f"Không thấy peer cho máy {ten}" + (f" ({ip})" if ip else ""), ma=3)
    if len(khop) > 1:
        raise LoiApi(f"Có {len(khop)} peer khớp máy {ten} — không tự đoán", ma=4)
    pid, pip, pname = khop[0]
    print(f"{pid}\t{pip}\t{pname}")


def cmd_xoa_peer(args):
    ten, ip, bo_qua_ip = phan_tich_tham_so_peer(args, "xoa-peer")
    if ip and bo_qua_ip and ip == bo_qua_ip:
        raise LoiApi(f"Từ chối xóa peer {ip} vì trùng với IP NetBird của chính Box")
    cfg = doc_cau_hinh()
    ds = goi_json("GET", cfg["api_url"], "/api/peers", cfg["token"])
    khop = loc_peer(ds, ten, ip, bo_qua_ip)
    if not khop:
        print(f"Không thấy peer {ip or ten} trên NetBird API (đã xóa trước đó).")
        return
    if len(khop) > 1:
        raise LoiApi(f"Tìm thấy {len(khop)} peer khớp '{ten}' — truyền --ip để xóa đúng máy", ma=4)
    pid, pip, _ = khop[0]
    if bo_qua_ip and pip == bo_qua_ip:
        raise LoiApi(f"Từ chối xóa peer {pip} vì trùng với IP NetBird của chính Box")
    ma_http, _ = goi_api("DELETE", cfg["api_url"], f"/api/peers/{urllib.parse.quote(pid, safe='')}", cfg["token"], chap_nhan_404=True)
    if ma_http == 404:
        print(f"Peer {ten} ({pip}) không còn trên NetBird API (đã xóa trước đó).")
    else:
        print(f"Đã xóa peer {ten} ({pip}) khỏi NetBird.")


CAC_LENH = {
    "ds-nhom": cmd_ds_nhom,
    "kiem-tra": cmd_kiem_tra,
    "tao-khoa": cmd_tao_khoa,
    "tim-peer": cmd_tim_peer,
    "xoa-peer": cmd_xoa_peer,
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in CAC_LENH:
        print("Cách dùng: onebee-netbird-api.py <ds-nhom|kiem-tra|tao-khoa|tim-peer|xoa-peer> ...", file=sys.stderr)
        sys.exit(2)
    try:
        CAC_LENH[sys.argv[1]](sys.argv[2:])
    except LoiApi as e:
        print(f"LỖI: {e}", file=sys.stderr)
        sys.exit(e.ma)


if __name__ == "__main__":
    main()
