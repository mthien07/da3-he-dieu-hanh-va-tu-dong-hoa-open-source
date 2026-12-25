#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Dịch vụ kho tệp của OneBee Box (ADR 0006): tải lên → kiểm dịch ClamAV từng lượt → ghi SeaweedFS → ghi metadata.

- Chỉ Caddy chuyển yêu cầu người dùng tới (mạng Docker riêng, không công bố cổng); tin Remote-User / Remote-Groups do Caddy
  chép từ Authelia. Caddy xóa bản do máy khách gửi trước khi xác thực. Thiếu danh tính → 401.
- Tệp tải lên đi qua vùng chờ quét. `clamscan` chạy từng lượt (một tác vụ tại một thời điểm, không có clamd thường trú — QĐ5);
  các tệp tới trong lúc đang quét được gom vào lượt kế tiếp, vì gần hết thời gian một lượt là nạp chữ ký.
  Sạch (`CLEAN`) mới được đẩy vào SeaweedFS; tệp đặt mật khẩu cũng được nhận nhưng ghi `ENCRYPTED` (chưa kiểm được bên trong); nhiễm (`INFECTED`) bị giữ trong vùng cách ly và không tải xuống được.
  Tệp vượt giới hạn quét (nén quá nhiều lớp, quá nhiều mục, quét quá lâu) KHÔNG được coi là sạch.
- Metadata tệp ghi/đọc bảng onebee.tep_dinh_kem qua cầu nối danh tính (JWT 60 giây của chính người dùng, RLS trong CSDL);
  dịch vụ không có quyền chủ CSDL và không tự viết thẳng vào PostgreSQL.
- Giới hạn 10 MB, đuôi tệp theo danh mục cho phép; SHA-256 kiểm lại ở mỗi lần tải xuống.

Biến môi trường: KHO_TEP_DIR, SEAWEED_FILER_URL, CAU_NOI_URL, CLAMSCAN_CMD, CLAMAV_DATABASE_DIR, PORT.
Lệnh phụ: `onebee-kho-tep.py cap-nhat-chu-ky <thư-mục-nguồn> <thư-mục-đích>` nộp chữ ký ClamAV ngoại tuyến.
"""
import hashlib
import json
import mmap
import os
import re
import shutil
import select
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
import zlib
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_UPLOAD_BYTES = 10 * 1024 * 1024   # 10 MB theo đặc tả kho tệp
DUOI_CHO_PHEP = (".pdf", ".png", ".jpg", ".txt", ".docx", ".xlsx", ".odt", ".ods")
TEN_TEP_AN_TOAN = re.compile(r"[^A-Za-z0-9._-]+")
TEN_NGUOI = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")   # cùng quy tắc tên đăng nhập của Authelia/cầu nối danh tính
RANH_GIOI = "----onebee-kho-tep"
KHUC = 64 * 1024
TEP_MOI_LUOT = 10      # số tệp tối đa trong một lượt clamscan
QUET_TOI_DA_MS = 20_000   # một tệp quét lâu hơn thì dừng và báo vượt giới hạn, không giữ cả hàng
KHOI_DONG_QUET = 120   # giây dành cho nạp chữ ký (Box yếu, ổ chậm); trần một lượt = số này + QUET_TOI_DA_MS mỗi tệp
CHO_TOI_DA_NGUOI = 5   # số tệp một người được gửi cùng lúc
CHO_TOI_DA = 40        # số tệp cả Box nhận cùng lúc (tối đa 400 MB trên ổ ở vùng chờ)
HAN_NHAN = 600         # giây nhận xong thân một tệp; máy gửi im 30 giây cũng coi như đã bỏ đi
HAN_BO = 15            # giây đọc bỏ thân của tệp bị từ chối trước khi trả lời và đóng kết nối
HAN_CHO = 240          # giây chờ kết quả quét tối đa của một tệp
CACH_LY_TOI_DA = 1024 ** 3   # vùng cách ly đầy thì tệp nhiễm mới bị xóa ngay, chỉ còn metadata; tệp đang giữ không bị đụng
CO_MAT_KHAU = "Heuristics.Encrypted"   # tiền tố clamscan in khi có --alert-encrypted; mã độc và vượt giới hạn được báo trước loại này
VUOT_GIOI_HAN = "Heuristics.Limits.Exceeded"   # tiền tố clamscan in khi có --alert-exceeds-max


def ghi_log(dong: str) -> None:
    """Một dòng nhật ký ra stderr (docker logs onebee-kho-tep)."""
    print(dong, file=sys.stderr, flush=True)


def lam_sach_ten_tep(ten: str) -> str:
    """Bỏ đường dẫn và ký tự lạ khỏi tên tệp (tên hiển thị và khóa đối tượng chỉ dùng ASCII an toàn)."""
    goc = os.path.basename(ten.strip().replace("\\", "/")) or "tep.bin"
    sach = TEN_TEP_AN_TOAN.sub("_", goc).strip("._")
    return (sach or "tep.bin")[:120]


class KhachNgat(Exception):
    """Máy khách đã bỏ đi: không quét tiếp, không lưu tệp (người gửi sẽ gửi lại)."""


class QuaTai(Exception):
    """Đang có quá nhiều tệp chờ. ma = 429 (một người gửi quá nhiều) hoặc 503 (cả Box quá tải)."""

    def __init__(self, ma: int, loi: str):
        super().__init__(loi)
        self.ma = ma


class TepCho:
    """Một tệp đang chờ quét. ket_qua = (trạng thái, chi tiết) hoặc một ngoại lệ."""

    def __init__(self, duong_dan: str, nguoi: str, con_noi):
        self.duong_dan = duong_dan
        self.nguoi = nguoi
        self.con_noi = con_noi
        self.rieng = False   # đã quét chung một lần mà chưa có kết quả → lần sau quét một mình
        self.bo_di = False   # người gửi đã thôi chờ: không quét lại
        self.ket_qua = None
        self.xong = threading.Event()

    def tra(self, ket_qua) -> None:
        self.ket_qua = ket_qua
        self.xong.set()


NANG_NHE = ("CLEAN", "ENCRYPTED", "VUOT_GIOI_HAN", "INFECTED")


def odf_co_mat_khau(duong_dan: str) -> bool:
    """ODT/ODS đặt mật khẩu: clamscan báo OK vì gói zip không gắn cờ mã hóa, việc mã hóa chỉ khai trong manifest."""
    try:
        with zipfile.ZipFile(duong_dan) as z, z.open("META-INF/manifest.xml") as f:
            return b"encryption-data" in f.read(MAX_UPLOAD_BYTES)
    except (OSError, KeyError, ValueError, RuntimeError, NotImplementedError, EOFError, zipfile.BadZipFile, zlib.error):
        return False


def co_goi_rar(duong_dan: str) -> bool:
    """Image kiểm dịch đã bỏ libclamunrar nên clamscan báo OK cho gói RAR (kể cả đổi đuôi hoặc nhúng trong tệp khác) mà chưa mở ra."""
    with open(duong_dan, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
        return m.find(b"Rar!\x1a\x07") >= 0


def doc_ket_qua(dau_ra: str, tin_dong_ok: bool) -> dict[str, tuple[str, str]]:
    """Kết quả theo TỪNG đường dẫn. Chỉ dòng "<đường dẫn>: OK" là sạch; tệp thiếu dòng thì không có trong kết quả."""
    kq: dict[str, tuple[str, str]] = {}
    for dong in dau_ra.splitlines():
        duong_dan, _, noi_dung = dong.partition(": ")
        if noi_dung.endswith(" FOUND"):
            ten = noi_dung[:-len(" FOUND")]
            loai = "VUOT_GIOI_HAN" if ten.startswith(VUOT_GIOI_HAN) else "ENCRYPTED" if ten.startswith(CO_MAT_KHAU) else "INFECTED"
            # Một tệp nhiều dòng thì giữ kết luận nặng nhất
            if NANG_NHE.index(loai) > NANG_NHE.index(kq.get(duong_dan, ("CLEAN",))[0]):
                kq[duong_dan] = (loai, ten)
        elif noi_dung == "OK" and tin_dong_ok:
            kq.setdefault(duong_dan, ("CLEAN", "OK"))
    return kq


class HangQuet:
    """Hàng chờ quét: MỘT luồng chạy clamscan (QĐ5: một tác vụ tại một thời điểm để giữ đỉnh RAM trong ngưỡng)."""

    def __init__(self, clamscan_cmd: str, clamav_dir: str, tam_dir: str):
        self.clamscan_cmd = clamscan_cmd
        self.clamav_dir = clamav_dir
        self.tam_dir = tam_dir
        self._dk = threading.Condition()
        self._cho: list[TepCho] = []
        self._luong: threading.Thread | None = None
        self._vua_gom = False
        self._han_luot = 0.0   # 0 = không có lượt nào đang chạy

    def quet(self, duong_dan: str, nguoi: str, con_noi=lambda: True) -> tuple[str, str]:
        """Chờ tới lượt và trả (trạng thái, chi tiết). Chưa quét được thì ném ngoại lệ, không bao giờ trả CLEAN."""
        tep = TepCho(duong_dan, nguoi, con_noi)
        with self._dk:
            self._cho.append(tep)
            if self._luong is None or not self._luong.is_alive():
                self._luong = threading.Thread(target=self._chay, daemon=True, name="quet")
                self._luong.start()
            self._dk.notify()
        if not tep.xong.wait(HAN_CHO):
            with self._dk:
                tep.bo_di = True
                if tep in self._cho:
                    self._cho.remove(tep)
            raise RuntimeError("chờ kiểm dịch quá lâu, hãy gửi lại sau")
        if isinstance(tep.ket_qua, Exception):
            raise tep.ket_qua
        return tep.ket_qua

    def khoe(self) -> bool:
        with self._dk:
            if self._cho and not (self._luong and self._luong.is_alive()):
                return False
            return not self._han_luot or time.monotonic() < self._han_luot + 60

    def _chon_luot(self) -> list[TepCho]:
        """Lấy tệp cho một lượt (đang giữ khóa): xoay vòng giữa người gửi để một người gửi nhiều không chặn người khác."""
        for tep in [t for t in self._cho if not t.con_noi()]:
            self._cho.remove(tep)
            tep.tra(KhachNgat())
        rieng = [t for t in self._cho if t.rieng]
        theo_nguoi: dict[str, list[TepCho]] = {}
        for tep in self._cho:
            if not tep.rieng:
                theo_nguoi.setdefault(tep.nguoi, []).append(tep)
        luot: list[TepCho] = []
        if rieng and (self._vua_gom or not theo_nguoi):   # xen kẽ: tệp quét riêng không chờ mãi, cũng không chiếm hết lượt
            luot = rieng[:1]
        else:
            while theo_nguoi and len(luot) < TEP_MOI_LUOT:
                for nguoi in list(theo_nguoi):
                    if len(luot) < TEP_MOI_LUOT:
                        luot.append(theo_nguoi[nguoi].pop(0))
                    if not theo_nguoi[nguoi]:
                        del theo_nguoi[nguoi]
        self._vua_gom = bool(luot) and not luot[0].rieng
        for tep in luot:
            self._cho.remove(tep)
        return luot

    def _chay(self) -> None:
        while True:
            with self._dk:
                while not self._cho:
                    self._dk.wait()
                luot = self._chon_luot()
            if not luot:
                continue
            lam_lai: list[TepCho] = []
            try:
                lam_lai = self._mot_luot(luot)
            except Exception as e:  # noqa: BLE001 — luồng quét không được chết; tệp chưa có kết quả nhận lỗi ở finally
                ghi_log(f"LỖI lượt quét {len(luot)} tệp: {type(e).__name__}: {e}")
            finally:
                with self._dk:
                    self._han_luot = 0.0
                    self._cho.extend(t for t in lam_lai if not t.bo_di)
                for tep in luot:
                    if tep not in lam_lai and not tep.xong.is_set():
                        tep.tra(RuntimeError("bộ kiểm dịch gặp lỗi, hãy gửi lại sau"))

    def _mot_luot(self, luot: list[TepCho]) -> list[TepCho]:
        """Chạy một lượt clamscan, trả kết quả cho từng tệp. Trả về các tệp chưa có kết quả, cần quét lại một mình."""
        han = KHOI_DONG_QUET + len(luot) * QUET_TOI_DA_MS / 1000
        with self._dk:
            self._han_luot = time.monotonic() + han
        qua_han = False
        # Thư mục tạm riêng từng lượt: clamscan bị dừng giữa chừng thì không tự dọn phần đã giải nén
        with tempfile.TemporaryDirectory(dir=self.tam_dir, ignore_cleanup_errors=True) as tam:
            # Quét qua liên kết cứng: người gửi hết hạn chờ và xóa tệp của mình giữa lượt thì các tệp khác vẫn có kết quả
            vao = os.path.join(tam, "vao")
            os.mkdir(vao, 0o700)
            can_quet: dict[str, TepCho] = {}
            for tep in luot:
                lien_ket = os.path.join(vao, os.path.basename(tep.duong_dan))
                try:
                    os.link(tep.duong_dan, lien_ket)
                except FileNotFoundError:
                    continue   # người gửi vừa bỏ đi
                can_quet[lien_ket] = tep
            if not can_quet:
                return []
            with subprocess.Popen(
                [self.clamscan_cmd, "--no-summary", f"--database={self.clamav_dir}", "--alert-exceeds-max=yes", "--alert-encrypted=yes",
                 f"--max-scantime={QUET_TOI_DA_MS}", f"--tempdir={tam}", *can_quet],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace",
            ) as proc:
                try:
                    dau_ra, loi = proc.communicate(timeout=han)
                except subprocess.TimeoutExpired:
                    qua_han = True
                    proc.kill()
                    dau_ra, loi = proc.communicate()
                except BaseException:
                    proc.kill()
                    raise
        # Bị dừng vì quá hạn: dòng đã in là tệp đã quét xong. Mã lạ khác (thiếu RAM, chữ ký hỏng): không tin dòng OK nào
        kq = doc_ket_qua(dau_ra, tin_dong_ok=qua_han or proc.returncode in (0, 1))
        lam_lai = []
        for lien_ket, tep in can_quet.items():
            if lien_ket in kq:
                tep.tra(kq[lien_ket])
            elif len(can_quet) > 1:
                tep.rieng = True
                lam_lai.append(tep)
        if len(kq) < len(can_quet):
            # Chi tiết chỉ vào nhật ký: đường dẫn trong đó là tệp của người khác, không trả cho người gửi
            ghi_log(f"Lượt quét {len(can_quet)} tệp thiếu {len(can_quet) - len(kq)} kết quả (mã {proc.returncode}, "
                    f"quá hạn: {qua_han}): {(loi or dau_ra).strip()[-300:]}")
        return lam_lai


def cap_nhat_chu_ky_clamav(nguon_dir: str, dich_dir: str) -> list[str]:
    """Nạp ngoại tuyến các tệp chữ ký ClamAV (.cvd/.cld) từ USB vào thư mục chữ ký của Box."""
    if not os.path.isdir(nguon_dir):
        raise FileNotFoundError(f"Không tìm thấy thư mục chữ ký: {nguon_dir}")
    os.makedirs(dich_dir, exist_ok=True)
    da_chep = []
    for ten in sorted(os.listdir(nguon_dir)):
        if ten.endswith((".cvd", ".cld")):
            duong_dan = os.path.join(nguon_dir, ten)
            if os.path.isfile(duong_dan) and os.path.getsize(duong_dan) > 64:
                dich = os.path.join(dich_dir, ten)
                tam = dich + ".moi"
                shutil.copy2(duong_dan, tam)   # chép xong mới thay: lượt clamscan đang chạy không đọc tệp dở
                os.replace(tam, dich)
                da_chep.append(ten)
    if not da_chep:
        raise ValueError("Không tìm thấy tệp chữ ký ClamAV (.cvd hoặc .cld) hợp lệ trong thư mục nguồn")
    return da_chep


class KhoTepStore:
    def __init__(self, goc_dir: str, filer_url: str, cau_noi_url: str,
                 clamscan_cmd: str = "clamscan", clamav_dir: str = "/var/lib/clamav"):
        self.goc_dir = goc_dir
        self.filer_url = filer_url.rstrip("/")
        self.cau_noi_url = cau_noi_url.rstrip("/")
        self.cho_quet_dir = os.path.join(goc_dir, "cho-quet")
        self.cach_ly_dir = os.path.join(goc_dir, "cach-ly")
        tam_dir = os.path.join(goc_dir, "tam-quet")
        for d in (self.cho_quet_dir, tam_dir):   # dịch vụ vừa khởi động: tệp còn ở đây là của lượt bị ngắt, không ai chờ nữa
            shutil.rmtree(d, ignore_errors=True)
        for d in (self.cho_quet_dir, self.cach_ly_dir, tam_dir):
            os.makedirs(d, mode=0o700, exist_ok=True)
        self.hang = HangQuet(clamscan_cmd, clamav_dir, tam_dir)
        self._dang_gui: dict[str, int] = {}
        self._khoa_dem = threading.Lock()

    @contextmanager
    def giu_cho(self, nguoi: str):
        """Giữ một chỗ cho tệp sắp nhận, từ trước khi đọc thân tới khi trả lời; hết chỗ thì ném QuaTai."""
        with self._khoa_dem:
            if self._dang_gui.get(nguoi, 0) >= CHO_TOI_DA_NGUOI:
                raise QuaTai(429, f"Bạn đang gửi {CHO_TOI_DA_NGUOI} tệp cùng lúc — chờ xong rồi gửi tiếp")
            if sum(self._dang_gui.values()) >= CHO_TOI_DA:
                raise QuaTai(503, "Đang có quá nhiều tệp chờ kiểm dịch — thử lại sau ít phút")
            self._dang_gui[nguoi] = self._dang_gui.get(nguoi, 0) + 1
        try:
            yield
        finally:
            with self._khoa_dem:
                self._dang_gui[nguoi] -= 1
                if not self._dang_gui[nguoi]:
                    del self._dang_gui[nguoi]

    # ---- Gọi cầu nối danh tính (JWT của người dùng, RLS trong CSDL) ----
    def _goi_cau_noi(self, method: str, duong: str, nguoi: str, nhom: list[str],
                     than=None, prefer: str = "") -> tuple[int, object]:
        tieu_de = {"Remote-User": nguoi, "Remote-Groups": ",".join(nhom), "Accept": "application/json"}
        du_lieu = None
        if than is not None:
            du_lieu = json.dumps(than, ensure_ascii=False).encode("utf-8")
            tieu_de["Content-Type"] = "application/json"
        if prefer:
            tieu_de["Prefer"] = prefer
        yeu_cau = urllib.request.Request(f"{self.cau_noi_url}/api/{duong}", data=du_lieu, headers=tieu_de, method=method)
        try:
            with urllib.request.urlopen(yeu_cau, timeout=15) as tra_loi:
                raw = tra_loi.read()
                return tra_loi.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                noi_dung = json.loads(raw) if raw else {"loi": f"dịch vụ dữ liệu trả mã {e.code}"}
            except ValueError:
                noi_dung = {"loi": raw.decode("utf-8", "replace")[:300]}
            return e.code, noi_dung
        except (urllib.error.URLError, OSError) as e:
            return 502, {"loi": f"Không gọi được dịch vụ dữ liệu: {e}"}

    def _ghi_metadata(self, ban_ghi: dict, nguoi: str, nhom: list[str]) -> tuple[int, object]:
        return self._goi_cau_noi("POST", "tep_dinh_kem", nguoi, nhom, than=ban_ghi, prefer="return=representation")

    def _doc_metadata(self, ma: int, nguoi: str, nhom: list[str]) -> tuple[int, object]:
        truy_van = urllib.parse.urlencode({
            "id": f"eq.{ma}",
            "select": "id,ten_tep,kich_thuoc,sha256,khoa_luu_tru,trang_thai_quet",
        })
        return self._goi_cau_noi("GET", f"tep_dinh_kem?{truy_van}", nguoi, nhom)

    def danh_sach(self, nguoi: str, nhom: list[str]) -> tuple[int, object]:
        truy_van = urllib.parse.urlencode({
            "select": "id,ten_tep,kich_thuoc,sha256,trang_thai_quet,tao_luc",
            "order": "id.desc",
        })
        return self._goi_cau_noi("GET", f"tep_dinh_kem?{truy_van}", nguoi, nhom)

    # ---- SeaweedFS filer ----
    def _filer_luu(self, khoa: str, ten: str, duong_dan: str) -> None:
        dau = (
            f"--{RANH_GIOI}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{ten}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode("utf-8")
        cuoi = f"\r\n--{RANH_GIOI}--\r\n".encode("utf-8")

        def than():   # đọc từng khúc từ ổ: nhiều tệp cùng lúc không nằm hết trong RAM
            yield dau
            with open(duong_dan, "rb") as f:
                while khuc := f.read(KHUC):
                    yield khuc
            yield cuoi

        yeu_cau = urllib.request.Request(
            f"{self.filer_url}{khoa}", data=than(), method="POST",
            headers={"Content-Type": f"multipart/form-data; boundary={RANH_GIOI}",
                     "Content-Length": str(len(dau) + os.path.getsize(duong_dan) + len(cuoi))},
        )
        with urllib.request.urlopen(yeu_cau, timeout=60) as tra_loi:
            if not 200 <= tra_loi.status < 300:
                raise RuntimeError(f"filer trả mã {tra_loi.status}")

    def _filer_doc(self, khoa: str) -> bytes | None:
        try:
            with urllib.request.urlopen(f"{self.filer_url}{khoa}", timeout=60) as tra_loi:
                return tra_loi.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise
        except (urllib.error.URLError, OSError):
            raise

    def _filer_xoa(self, khoa: str) -> None:
        try:
            urllib.request.urlopen(urllib.request.Request(f"{self.filer_url}{khoa}", method="DELETE"), timeout=15).close()
        except (urllib.error.URLError, OSError):
            pass

    def _filer_san_sang(self) -> bool:
        try:
            urllib.request.urlopen(f"{self.filer_url}/", timeout=5).close()
            return True
        except urllib.error.HTTPError:
            return True   # máy chủ trả lời (dù 404) là đủ
        except (urllib.error.URLError, OSError):
            return False

    # ---- Luồng tệp ----
    def luu_va_quet(self, nguoi: str, nhom: list[str], ten_goc: str, doc_than,
                    thoi_gian: dict | None = None, con_noi=lambda: True) -> tuple[int, dict]:
        """doc_than(f) ghi thân yêu cầu vào f (None = đọc bỏ), trả (số byte, SHA-256) hoặc None khi quá giới hạn.
        con_noi() cho biết máy khách còn chờ không: đã bỏ đi thì ném KhachNgat, tệp không vào kho.
        thoi_gian (nếu có) nhận số giây của từng chặng: doc, quet, luu, metadata — để nhật ký chỉ ra chặng nào chậm."""
        tg = thoi_gian if thoi_gian is not None else {}
        ten_sach = lam_sach_ten_tep(ten_goc)
        _, duoi = os.path.splitext(ten_sach.lower())
        if duoi not in DUOI_CHO_PHEP:
            doc_than(None)
            return 415, {"loi": f"Định dạng tệp '{duoi or ten_sach}' không nằm trong danh mục cho phép"}
        try:
            with self.giu_cho(nguoi):
                # Tên tạm do máy chủ đặt, không chứa tên gốc: hai người gửi cùng tên cùng lúc không đụng nhau
                ma_tep = f"tep-{int(time.time() * 1000)}-{uuid.uuid4().hex[:12]}"
                tam = os.path.join(self.cho_quet_dir, ma_tep)
                try:
                    return self._nhan_quet_luu(nguoi, nhom, ten_sach, ma_tep, tam, doc_than, tg, con_noi)
                finally:
                    try:
                        os.unlink(tam)
                    except FileNotFoundError:
                        pass   # đã chuyển sang vùng cách ly
        except QuaTai as e:
            doc_than(None)
            return e.ma, {"loi": str(e)}

    def _nhan_quet_luu(self, nguoi, nhom, ten_sach, ma_tep, tam, doc_than, tg, con_noi) -> tuple[int, dict]:
        moc = time.monotonic()

        def bam(chang: str) -> None:
            nonlocal moc
            bay_gio = time.monotonic()
            tg[chang] = tg.get(chang, 0.0) + (bay_gio - moc)
            moc = bay_gio

        try:
            with open(os.open(tam, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
                than = doc_than(f)
        except OSError as e:
            ghi_log(f"LỖI ghi vùng chờ quét: {e}")
            return 503, {"loi": "Box chưa nhận được tệp (ổ đầy hoặc lỗi ghi) — báo kỹ thuật"}
        bam("doc")
        if than is None:
            return 413, {"loi": "Tệp vượt quá giới hạn 10 MB"}
        kich_thuoc, sha256 = than
        if not kich_thuoc:
            return 400, {"loi": "Tệp rỗng — không có nội dung để lưu"}

        try:
            trang_thai, chi_tiet = self.hang.quet(tam, nguoi, con_noi)
        except KhachNgat:
            raise
        except Exception as e:  # noqa: BLE001 — lỗi công cụ quét thì chưa được coi là sạch
            return 503, {"loi": f"Chưa quét được tệp: {e}"}
        finally:
            bam("quet")
        if trang_thai == "VUOT_GIOI_HAN":
            ghi_log(f"Từ chối {ma_tep} của {nguoi}: {chi_tiet}")
            if chi_tiet.endswith("MaxScanTime"):   # có thể chỉ do Box đang bận (sao lưu đêm tạm dừng dịch vụ): gửi lại được
                return 503, {"loi": "Kiểm dịch tệp quá lâu nên đã dừng, tệp chưa được lưu — thử gửi lại sau ít phút"}
            return 422, {"loi": "Không kiểm dịch hết được tệp (nén quá nhiều lớp, quá nhiều mục hoặc quá lớn khi giải nén) — "
                                "tệp chưa được lưu. Hãy tách nhỏ hoặc lưu lại tệp rồi gửi lại"}

        if trang_thai in ("CLEAN", "ENCRYPTED") and co_goi_rar(tam):
            ghi_log(f"Từ chối {ma_tep} của {nguoi}: có gói RAR")
            return 422, {"loi": "Trong tệp có gói RAR, Box không kiểm dịch được bên trong — tệp chưa được lưu. "
                                "Hãy giải nén rồi gửi từng tệp"}
        if trang_thai == "CLEAN" and odf_co_mat_khau(tam):
            trang_thai, chi_tiet = "ENCRYPTED", "ODF.Encrypted"

        ban_ghi = {
            "ten_tep": ten_sach,
            "kich_thuoc": kich_thuoc,
            "sha256": sha256,
            "trang_thai_quet": trang_thai,
            "ket_qua_quet": chi_tiet,
        }

        if trang_thai not in ("CLEAN", "ENCRYPTED"):
            if sum(d.stat().st_size for d in os.scandir(self.cach_ly_dir)) + kich_thuoc <= CACH_LY_TOI_DA:
                os.replace(tam, os.path.join(self.cach_ly_dir, f"{ma_tep}_{ten_sach}"))
            else:
                ghi_log(f"CẢNH BÁO: vùng cách ly đã đầy, xóa luôn tệp nhiễm {ma_tep} của {nguoi} (metadata vẫn ghi)")
            ma, kq = self._ghi_metadata(ban_ghi, nguoi, nhom)
            bam("metadata")
            if ma not in (200, 201):
                return 503, {"loi": "Tệp đã bị cách ly nhưng chưa ghi được metadata", "chi_tiet": kq}
            return 422, {"loi": "Tệp bị chặn do phát hiện mã độc", "tep": kq[0] if isinstance(kq, list) and kq else kq}

        if not con_noi():
            raise KhachNgat   # không để lại bản trùng khi người dùng gửi lại
        khoa_luu_tru = f"/tep/{nguoi}/{ma_tep}_{ten_sach}"
        try:
            self._filer_luu(khoa_luu_tru, ten_sach, tam)
        except (urllib.error.URLError, OSError, RuntimeError) as e:
            return 503, {"loi": f"Kho tệp chưa sẵn sàng: {e}"}
        finally:
            bam("luu")

        ban_ghi["khoa_luu_tru"] = khoa_luu_tru
        ma, kq = self._ghi_metadata(ban_ghi, nguoi, nhom)
        bam("metadata")
        if ma not in (200, 201):
            self._filer_xoa(khoa_luu_tru)
            return 503, {"loi": "Chưa ghi được metadata tệp — tệp chưa vào kho", "chi_tiet": kq}
        return 201, {"tep": kq[0] if isinstance(kq, list) and kq else kq}

    def doc_tep(self, nguoi: str, nhom: list[str], ma_tep: int) -> tuple[int, bytes | dict, str]:
        ma, kq = self._doc_metadata(ma_tep, nguoi, nhom)
        if ma != 200:
            return (ma if ma in (401, 403) else 502), {"loi": "Chưa đọc được metadata tệp"}, "application/json"
        ban_ghi = kq[0] if isinstance(kq, list) and kq else None
        if not ban_ghi:
            return 404, {"loi": "Không tìm thấy tệp"}, "application/json"
        trang_thai = ban_ghi.get("trang_thai_quet")
        if trang_thai == "PENDING_SCAN":
            return 409, {"loi": "Tệp đang chờ kiểm dịch ClamAV"}, "application/json"
        if trang_thai == "INFECTED":
            return 422, {"loi": "Tệp bị chặn do phát hiện mã độc"}, "application/json"
        khoa = ban_ghi.get("khoa_luu_tru")
        if not khoa:
            return 404, {"loi": "Tệp không còn trong kho lưu trữ"}, "application/json"
        try:
            du_lieu = self._filer_doc(khoa)
        except (urllib.error.URLError, OSError):
            return 502, {"loi": "Kho tệp chưa sẵn sàng"}, "application/json"
        if du_lieu is None:
            return 404, {"loi": "Tệp không còn trong kho lưu trữ"}, "application/json"
        if hashlib.sha256(du_lieu).hexdigest() != ban_ghi.get("sha256"):
            print(f"LỖI: SHA-256 tệp {ma_tep} không khớp metadata", file=sys.stderr, flush=True)
            return 502, {"loi": "Tệp trong kho không khớp SHA-256 đã ghi — không trả tệp hỏng"}, "application/json"
        return 200, du_lieu, "application/octet-stream"


class KhoTepHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "onebee-kho-tep"
    sys_version = ""
    store: KhoTepStore = None  # type: ignore[assignment]

    def log_message(self, *args):
        pass

    def parse_request(self):
        self._con_than = False
        if not super().parse_request():
            return False
        self._con_than = "Transfer-Encoding" in self.headers or (self.headers.get("Content-Length") or "0").strip() != "0"
        return True

    def end_headers(self):
        # Trả lời khi chưa đọc hết thân yêu cầu thì đóng kết nối: Caddy dùng lại kết nối cho yêu cầu sau, phần thân còn sót
        # sẽ bị hiểu thành một yêu cầu mới
        if self._con_than and not self.close_connection:
            self.send_header("Connection", "close")
        super().end_headers()

    def _tra_json(self, ma: int, du_lieu: dict) -> None:
        raw = json.dumps(du_lieu, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(ma)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            if ma in (429, 503):
                self.send_header("Retry-After", "30")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            # Máy khách (hoặc Caddy) đã bỏ đi trước khi có trả lời — thường do hết thời gian chờ phía máy khách
            self.close_connection = True
            ghi_log(f"{self.command} {self.path}: máy khách đã ngắt trước khi nhận trả lời (mã {ma})")

    def _nguoi_dung(self) -> tuple[str, list[str]]:
        ds = self.headers.get_all("Remote-User") or []
        nguoi = ds[0].strip() if len(ds) == 1 else ""
        if not TEN_NGUOI.fullmatch(nguoi):
            return "", []   # tên lạ (không thể xuất hiện từ Authelia) → coi như chưa đăng nhập
        nhom = [x.strip() for x in (self.headers.get("Remote-Groups") or "").split(",") if x.strip()]
        return nguoi, nhom

    def _con_noi(self) -> bool:
        """Máy khách (Caddy) còn giữ kết nối không. Gọi sau khi đã đọc hết thân."""
        try:
            cho = select.poll()   # không dùng select.select: hỏng khi số hiệu kết nối từ 1024 trở lên
            cho.register(self.connection, select.POLLIN)
            if not cho.poll(0):
                return True
            return self.connection.recv(1, socket.MSG_PEEK) != b""
        except (OSError, ValueError):
            return False

    def _khuc(self, do_dai: int):
        while do_dai > 0:
            manh = self.rfile.read1(min(do_dai, KHUC))
            if not manh or time.monotonic() > self._han_nhan:
                raise KhachNgat   # thân bị cắt giữa chừng: không quét, không lưu tệp thiếu
            do_dai -= len(manh)
            yield manh

    def _doc_than(self, f) -> tuple[int, str] | None:
        """Ghi thân yêu cầu vào f (None = đọc bỏ), trả (số byte, SHA-256); quá MAX_UPLOAD_BYTES trả None.
        Máy gửi đứt mạng hoặc quá chậm thì ném KhachNgat, để không giữ mãi một chỗ trong hàng."""
        han = HAN_NHAN if f else HAN_BO   # tệp bị từ chối không được giữ kết nối lâu: chúng không tính vào số chỗ của người gửi
        self._han_nhan = time.monotonic() + han
        self.connection.settimeout(min(30, han))
        try:
            kq = self._doc_than_tho(f)
            self._con_than = kq is None
            return kq
        except (KhachNgat, ConnectionError, TimeoutError) as e:
            if f is None:
                return None   # vẫn trả lời từ chối; thân chưa đọc hết nên kết nối đóng sau đó
            raise KhachNgat from e
        finally:
            self.connection.settimeout(None)

    def _doc_than_tho(self, f) -> tuple[int, str] | None:
        bam = hashlib.sha256()
        tong = 0
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            while True:
                dong = self.rfile.readline(1024)
                co = int(dong.split(b";")[0].strip() or b"0", 16)
                if co == 0:
                    if not dong.strip():
                        raise KhachNgat
                    while self.rfile.readline(1024) not in (b"\r\n", b"\n", b""):
                        pass
                    break
                tong += co
                if co < 0 or tong > MAX_UPLOAD_BYTES:
                    self.close_connection = True
                    return None
                for manh in self._khuc(co):
                    bam.update(manh)
                    if f:
                        f.write(manh)
                self.rfile.read(2)
            return tong, bam.hexdigest()
        do_dai = int(self.headers.get("Content-Length") or 0)
        if do_dai > MAX_UPLOAD_BYTES:
            # Đọc bỏ thân (tối đa gấp đôi giới hạn) rồi mới trả 413: đóng kết nối khi bên gửi còn đang gửi
            # thì Caddy chỉ thấy kết nối đứt (502) thay vì câu trả lời 413
            for _ in self._khuc(min(do_dai, 2 * MAX_UPLOAD_BYTES)):
                pass
            self.close_connection = True
            return None
        for manh in self._khuc(do_dai):
            tong += len(manh)
            bam.update(manh)
            if f:
                f.write(manh)
        return tong, bam.hexdigest()

    def _duong_dan(self) -> str:
        return urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)

    def do_GET(self):  # noqa: N802 — tên do thư viện chuẩn quy định
        duong = self._duong_dan()
        if duong == "/suc-khoe":
            if not self.store.hang.khoe():
                return self._tra_json(503, {"trang_thai": "chua-san-sang", "loi": "Bộ kiểm dịch ClamAV bị kẹt"})
            if self.store._filer_san_sang():
                return self._tra_json(200, {"trang_thai": "ok"})
            return self._tra_json(503, {"trang_thai": "chua-san-sang", "loi": "SeaweedFS chưa trả lời"})
        nguoi, nhom = self._nguoi_dung()
        if not nguoi:
            return self._tra_json(401, {"loi": "Chưa đăng nhập SSO"})
        if duong in ("/", "/danh-sach"):
            ma, kq = self.store.danh_sach(nguoi, nhom)
            return self._tra_json(ma if ma in (200, 401, 403) else 502, kq if isinstance(kq, dict) else {"tep": kq})
        ma_tep = duong.lstrip("/")
        if not ma_tep.isdigit():
            return self._tra_json(404, {"loi": "Không có đường dẫn này"})
        ma, noi_dung, loai = self.store.doc_tep(nguoi, nhom, int(ma_tep))
        if isinstance(noi_dung, dict):
            return self._tra_json(ma, noi_dung)
        self.send_response(ma)
        self.send_header("Content-Type", loai)
        self.send_header("Content-Length", str(len(noi_dung)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(noi_dung)

    def do_PUT(self):  # noqa: N802
        nguoi, nhom = self._nguoi_dung()
        if not nguoi:
            return self._tra_json(401, {"loi": "Chưa đăng nhập SSO"})
        ten = self._duong_dan().lstrip("/")
        if not ten:
            return self._tra_json(400, {"loi": "Thiếu tên tệp trên đường dẫn"})
        bat_dau = time.monotonic()
        tg: dict[str, float] = {}
        try:
            ma, kq = self.store.luu_va_quet(nguoi, nhom, ten, self._doc_than, thoi_gian=tg, con_noi=self._con_noi)
        except KhachNgat:
            self.close_connection = True
            return ghi_log(f"{self.command} {self.path}: máy khách đã ngắt trước khi kiểm dịch xong — tệp không vào kho")
        tg["tong"] = time.monotonic() - bat_dau
        ghi_log(f"{self.command} {self.path} nguoi={nguoi} ma={ma} "
                + " ".join(f"{k}={tg[k]:.1f}s" for k in ("doc", "quet", "luu", "metadata", "tong") if k in tg))
        self._tra_json(ma, kq)

    def do_POST(self):  # noqa: N802
        self.do_PUT()


def main(argv: list[str]) -> int:
    if argv and argv[0] == "cap-nhat-chu-ky":
        if len(argv) < 3:
            sys.exit("Cách dùng: onebee-kho-tep.py cap-nhat-chu-ky <thư-mục-nguồn-cvd> <thư-mục-clamav>")
        try:
            da_chep = cap_nhat_chu_ky_clamav(argv[1], argv[2])
        except (OSError, ValueError) as e:
            sys.exit(f"LỖI: {e}")
        print(f"Đã cập nhật chữ ký ClamAV ngoại tuyến: {', '.join(da_chep)}")
        return 0

    KhoTepHandler.store = KhoTepStore(
        goc_dir=os.environ.get("KHO_TEP_DIR", "/srv/onebee/kho-tep"),
        filer_url=os.environ.get("SEAWEED_FILER_URL", "http://seaweedfs:8888"),
        cau_noi_url=os.environ.get("CAU_NOI_URL", "http://cau-noi:8080"),
        clamscan_cmd=os.environ.get("CLAMSCAN_CMD", "clamscan"),
        clamav_dir=os.environ.get("CLAMAV_DATABASE_DIR", "/var/lib/clamav"),
    )
    may_chu = ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), KhoTepHandler)
    may_chu.daemon_threads = True
    print("Dịch vụ kho tệp OneBee: đang nghe cổng %s" % may_chu.server_address[1], file=sys.stderr, flush=True)
    may_chu.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
