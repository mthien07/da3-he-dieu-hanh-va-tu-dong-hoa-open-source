/* SPDX-License-Identifier: MIT */
/* Quản lý bởi OneBee OS. Khu làm việc từ xa của Sổ điều hành: nhân viên xin cho máy của mình, quản lý/kỹ thuật duyệt, từ chối,
   gia hạn, khóa ngay. Nạp SAU so-dieu-hanh.js và dùng hàm của tệp đó (goiApi, hienThongBao, chonKhu, HOSO…).
   Chữ từ Box vào trang chỉ bằng textContent (không dựng HTML từ chuỗi); quyền thật do Node-RED kiểm lại qua /api/toi, trang này chỉ hiển thị. */
"use strict";

var DUONG_TU_XA = {
  trang_thai: "/quy-trinh/webhook/onebee-tu-xa-trang-thai",
  quyet_dinh: "/quy-trinh/webhook/onebee-tu-xa-quyet-dinh",
  xin: "/tu-xa/webhook/onebee-tu-xa-xin"
};
var RE_TEN_MAY_TU_XA = /^[a-z0-9][a-z0-9-]{0,31}$/;
var NGAY_TU_XA = [7, 14, 30];
var NGAY_MAC_DINH_TU_XA = 14;
var CHU_KY_TAI_TU_XA_MS = 10000;
var NHAN_TINH_TRANG_TU_XA = {
  truc_tuyen: "Đang trực tuyến",
  san_sang: "Sẵn sàng (chưa có lưu lượng)",
  ngoai_tuyen: "Ngoại tuyến",
  khong_thay: "Chưa thấy trong mạng NetBird",
  khong_ro: "Chưa rõ (Box chưa nối NetBird)"
};
var TX = { nhap: {}, dongHo: null, dangGui: false, du_lieu: null, maHien: null };   /* lựa chọn dở dang theo tên máy, đồng hồ tự tải lại, cờ đang gửi, bản tải gần nhất, mã 1 lần */

function tenMayHopLe(v) {
  return typeof v === "string" && RE_TEN_MAY_TU_XA.test(v);
}

/* Hạn còn lại của một lượt: hetHan là giây Unix (0 = không hạn), bayGio là mili giây (Date.now()). */
function conLaiTuXa(hetHan, bayGio) {
  var het = Number(hetHan);
  if (!isFinite(het) || het < 0) return "—";
  if (het === 0) return "Không hạn";
  var giay = het - bayGio / 1000;
  if (giay <= 0) return "Đã quá hạn";
  if (giay < 86400) return "Còn dưới 1 ngày";
  return "Còn " + Math.ceil(giay / 86400) + " ngày";
}

function nhanTinhTrangTuXa(tt) {
  return NHAN_TINH_TRANG_TU_XA[tt] || "Chưa rõ";
}

function laQuanLyTuXa() {
  return VAI_TRO_MAY.indexOf(HOSO.vai_tro) >= 0;
}

function nhapTuXa(ten) {
  return TX.nhap[ten] || (TX.nhap[ten] = { ngay: NGAY_MAC_DINH_TU_XA, ly_do: "", khoa: false });
}

function nutTuXa(nhan, lop, khiBam) {
  var nut = document.createElement("button");
  nut.type = "button";
  nut.className = lop ? "nut " + lop : "nut";
  nut.textContent = nhan;
  nut.addEventListener("click", khiBam);
  return nut;
}

function oChonNgayTuXa(ten) {
  var nhap = nhapTuXa(ten), chon = document.createElement("select");
  chon.setAttribute("aria-label", "Số ngày cho máy " + ten + " làm việc từ xa");
  for (var i = 0; i < NGAY_TU_XA.length; i++) {
    var o = document.createElement("option");
    o.value = String(NGAY_TU_XA[i]);
    o.textContent = NGAY_TU_XA[i] + " ngày";
    chon.appendChild(o);
  }
  chon.value = String(nhap.ngay);
  chon.addEventListener("change", function () { nhap.ngay = Number(chon.value); });
  return chon;
}

function guiQuyetDinhTuXa(may, quyetDinh, ngay, lyDo) {
  if (TX.dangGui) return;
  var than = { may: may, quyet_dinh: quyetDinh };
  if (quyetDinh === "DUYET") than.ngay = ngay;
  if (quyetDinh === "TU_CHOI") than.ly_do = chu(lyDo);
  TX.dangGui = true;
  hienThongBao("tx-kq", "Đang gửi lệnh cho Box…", false);
  goiApi(DUONG_TU_XA.quyet_dinh, { phuongThuc: "POST", than: than }).then(function (d) {
    nhapTuXa(may).khoa = false;
    if (d && d.ma_kich_hoat) {
      TX.maHien = { may: may, ma: chu(d.ma_kich_hoat), box_ip: chu(d.box_ip_vpn) };
    } else if (TX.maHien && TX.maHien.may === may) {
      TX.maHien = null;
    }
    veMaKichHoat(TX.du_lieu);
    hienThongBao("tx-kq", chu(d && d.thong_bao) || "Box đã nhận lệnh.", false);
  }).catch(function (e) {
    nhapTuXa(may).khoa = false;
    hienThongBao("tx-kq", e.message, true);
  }).then(function () {
    TX.dangGui = false;
    return taiTuXa(true).catch(function (e) { hienThongBao("tx-loi", e.message, true); });
  });
}

/* Hàng thao tác của máy đang công tác: đổi hạn (Gia hạn) hoặc khóa ngay; khóa phải bấm xác nhận ngay trong ô này. */
function oThaoTacMayCongTac(m) {
  var td = document.createElement("td"), nhap = nhapTuXa(m.ten), hang = document.createElement("div");
  hang.className = "hang-nut";
  if (nhap.khoa) {
    var hoi = document.createElement("span");
    hoi.textContent = "Khóa máy " + m.ten + " ngay? Kết nối đang mở bị cắt.";
    hang.appendChild(hoi);
    hang.appendChild(nutTuXa("Khóa ngay", "tu-choi", function () { guiQuyetDinhTuXa(m.ten, "THU_HOI"); }));
    hang.appendChild(nutTuXa("Giữ lại", "phu-nut", function () { nhap.khoa = false; veTuXa(TX.du_lieu); }));
  } else {
    hang.appendChild(oChonNgayTuXa(m.ten));
    hang.appendChild(nutTuXa("Gia hạn", "", function () { guiQuyetDinhTuXa(m.ten, "DUYET", nhap.ngay); }));
    hang.appendChild(nutTuXa("Khóa từ xa ngay", "tu-choi", function () { nhap.khoa = true; veTuXa(TX.du_lieu); }));
  }
  td.appendChild(hang);
  return td;
}

/* Hàng thao tác của máy đang xin: chọn hạn rồi Duyệt, hoặc Từ chối (lý do không bắt buộc). */
function oThaoTacMayXin(y) {
  var td = document.createElement("td"), nhap = nhapTuXa(y.may);
  var hang1 = document.createElement("div"), hang2 = document.createElement("div");
  hang1.className = hang2.className = "hang-nut";
  hang1.appendChild(oChonNgayTuXa(y.may));
  hang1.appendChild(nutTuXa("Duyệt", "", function () { guiQuyetDinhTuXa(y.may, "DUYET", nhap.ngay); }));
  var ly = document.createElement("input");
  ly.type = "text";
  ly.maxLength = 300;
  ly.autocomplete = "off";
  ly.placeholder = "Lý do từ chối (không bắt buộc)";
  ly.setAttribute("aria-label", "Lý do từ chối máy " + y.may);
  ly.value = nhap.ly_do;
  ly.addEventListener("input", function () { nhap.ly_do = ly.value; });
  hang2.appendChild(ly);
  hang2.appendChild(nutTuXa("Từ chối", "tu-choi", function () { guiQuyetDinhTuXa(y.may, "TU_CHOI", 0, ly.value); }));
  td.appendChild(hang1);
  td.appendChild(hang2);
  return td;
}

function xoaCon(than) {
  while (than.firstChild) than.removeChild(than.firstChild);
}

function spanTuXa(chuoi) {
  var s = document.createElement("span");
  s.textContent = chuoi;
  return s;
}

function veMaKichHoat(d) {
  var el = document.getElementById("tx-ma-kich-hoat");
  if (!el) return;
  if (TX.maHien) {
    xoaCon(el);
    el.className = "thong-bao";
    el.appendChild(spanTuXa("Mã kích hoạt dùng 1 lần (hạn 10 phút) cho máy " + TX.maHien.may + ": "));
    var cMa = document.createElement("code");
    cMa.textContent = TX.maHien.ma;
    el.appendChild(cMa);
    if (TX.maHien.box_ip) {
      el.appendChild(spanTuXa(" · IP Box VPN: "));
      var cIp = document.createElement("code");
      cIp.textContent = TX.maHien.box_ip;
      el.appendChild(cIp);
    }
    el.appendChild(spanTuXa(" — Gửi cho người dùng nhập ở Trung tâm OneBee → Làm việc từ xa → Kích hoạt bằng mã; khi máy nối xong thì bấm Duyệt lại. "));
    el.appendChild(nutTuXa("Ẩn mã", "phu-nut", function () { TX.maHien = null; veMaKichHoat(TX.du_lieu); }));
    return;
  }
  el.className = "phu";
  if (d && d.netbird_api_san_sang) {
    el.textContent = "NetBird API đã sẵn sàng: khi duyệt, Box tự tạo Setup Key đẩy qua LAN (hoặc hiện mã 1 lần tại đây nếu máy đang ngoài văn phòng) và tự xóa peer khi khóa/hết hạn.";
  } else {
    el.textContent = "Mã kích hoạt từ xa: sẽ hiện ở đây khi Box được cấu hình NetBird API (chưa cấu hình). Hiện máy nằm ngoài văn phòng chưa tự nhận cấu hình được.";
  }
}

function dongTrongTuXa(than, soCot, chuTrong) {
  var tr = document.createElement("tr"), o = oChu(chuTrong);
  o.setAttribute("colspan", String(soCot));
  tr.appendChild(o);
  than.appendChild(tr);
}

function veTuXa(d) {
  TX.du_lieu = d;
  var may = d && Array.isArray(d.may) ? d.may : [], xin = d && Array.isArray(d.yeu_cau) ? d.yeu_cau : [];
  var thanMay = document.getElementById("tx-bang-may"), thanXin = document.getElementById("tx-bang-xin");
  var con = {}, i, bayGio = Date.now();
  anThongBao("tx-loi");
  veMaKichHoat(d);
  document.getElementById("tx-chua-co-so-lieu").hidden = Boolean(d && d.co_so_lieu);
  document.getElementById("tx-netbird-ngat").hidden = !(d && d.co_so_lieu) || Boolean(d.netbird_ket_noi);
  document.getElementById("tx-cap-nhat").textContent = d && d.cap_nhat_luc ? "Trạng thái Box xuất lúc " + gioMay(d.cap_nhat_luc) + ", làm mới mỗi 2 phút." : "";
  xoaCon(thanMay);
  xoaCon(thanXin);
  if (!may.length) dongTrongTuXa(thanMay, 6, "Chưa có máy nào đang làm việc từ xa.");
  for (i = 0; i < may.length; i++) {
    var m = may[i], tr = document.createElement("tr");
    con[m.ten] = true;
    tr.appendChild(oChu(chu(m.ten)));
    tr.appendChild(oChu(chu(m.ip) || "—"));
    tr.appendChild(oChu(nhanTinhTrangTuXa(m.trang_thai)));
    tr.appendChild(oChu(conLaiTuXa(m.het_han, bayGio)));
    tr.appendChild(oChu(chu(m.nguoi_duyet) || "—"));
    tr.appendChild(oThaoTacMayCongTac(m));
    thanMay.appendChild(tr);
  }
  if (!xin.length) dongTrongTuXa(thanXin, 5, "Chưa có máy nào xin làm việc từ xa.");
  for (i = 0; i < xin.length; i++) {
    var y = xin[i], hang = document.createElement("tr");
    con[y.may] = true;
    hang.appendChild(oChu(chu(y.may)));
    hang.appendChild(oChu(chu(y.nguoi) || "—"));
    hang.appendChild(oChu(chu(y.ly_do) || "—"));
    hang.appendChild(oChu(gioMay(y.luc)));
    hang.appendChild(oThaoTacMayXin(y));
    thanXin.appendChild(hang);
  }
  for (var ten in TX.nhap) if (!con[ten]) delete TX.nhap[ten];
  return d;
}

/* ep = true: dựng lại ngay; false (tự tải lại): bỏ qua khi người dùng đang gõ lý do hoặc chọn hạn trong khu này. */
function taiTuXa(ep) {
  if (!ep && document.getElementById("tx-quan-ly").contains(document.activeElement)) return Promise.resolve(null);
  return goiApi(DUONG_TU_XA.trang_thai).then(veTuXa);
}

/* Gọi từ chonKhu của so-dieu-hanh.js mỗi lần đổi khu: chỉ khu Máy trạm của quản lý/kỹ thuật tải và tự làm mới. */
function khiChonKhuTuXa(ma) {
  if (TX.dongHo) { clearInterval(TX.dongHo); TX.dongHo = null; }
  if (ma !== "khu-m" || !laQuanLyTuXa()) { TX.maHien = null; return; }
  taiTuXa(true).catch(function (e) { hienThongBao("tx-loi", e.message, true); });
  TX.dongHo = setInterval(function () {
    if (!document.hidden) taiTuXa(false).catch(function (e) { hienThongBao("tx-loi", e.message, true); });
  }, CHU_KY_TAI_TU_XA_MS);
}

/* Nhân viên xin làm việc từ xa cho máy của mình: Node-RED chỉ nhận người đã đăng nhập và máy đã được cấp. */
function guiXinTuXa(ev) {
  if (ev && ev.preventDefault) ev.preventDefault();
  var may = chu(document.getElementById("tx-may").value), ly = chu(document.getElementById("tx-ly-do").value);
  var nut = document.getElementById("tx-gui");
  anThongBao("tx-xin-kq");
  if (!tenMayHopLe(may)) {
    hienThongBao("tx-xin-kq", "Tên máy chưa đúng — chỉ chữ thường không dấu, số, dấu gạch (ví dụ ketoan-01), tối đa 32 ký tự.", true);
    return;
  }
  if (ly.length < 3) {
    hienThongBao("tx-xin-kq", "Ghi lý do ngắn gọn (ít nhất 3 ký tự), ví dụ: đi công tác Hà Nội 3 ngày.", true);
    return;
  }
  nut.disabled = true;
  goiApi(DUONG_TU_XA.xin, { phuongThuc: "POST", than: { may: may, ly_do: ly } })
    .then(function (d) {
      document.getElementById("tx-ly-do").value = "";
      hienThongBao("tx-xin-kq", chu(d && d.thong_bao) || "Đã gửi yêu cầu cho quản lý.", false);
    })
    .catch(function (e) { hienThongBao("tx-xin-kq", e.message, true); })
    .then(function () { nut.disabled = false; });
}

/* Địa chỉ ?khu=tu-xa&may=<tên máy> (Trung tâm OneBee mở): mở đúng khu và điền sẵn tên máy sau khi kiểm dạng tên; không đưa vào HTML. */
function docThamSoTuXa() {
  if (typeof window === "undefined" || !window.location || typeof URLSearchParams === "undefined") return { moKhu: false, may: "" };
  var q = new URLSearchParams(window.location.search), may = chu(q.get("may"));
  return { moKhu: chu(q.get("khu")) === "tu-xa", may: tenMayHopLe(may) ? may : "" };
}

/* Gọi từ khoiDong của so-dieu-hanh.js sau khi đã biết người dùng là ai. */
function khoiDongTuXa() {
  var p = docThamSoTuXa();
  if (!p.moKhu) return false;
  if (p.may) document.getElementById("tx-may").value = p.may;
  chonKhu("khu-x");
  return true;
}

if (typeof document !== "undefined" && typeof window !== "undefined") {
  document.addEventListener("DOMContentLoaded", function () {
    document.getElementById("form-tu-xa").addEventListener("submit", guiXinTuXa);
  });
}
