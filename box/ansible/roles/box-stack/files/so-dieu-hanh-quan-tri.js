/* SPDX-License-Identifier: MIT */
/* Copyright (c) 2026 Dương Minh Thiện, HTX OneBee */
/* Quản lý bởi OneBee OS. Trang Quản trị đơn vị: quản lý/kỹ thuật làm việc quản trị bằng chuột thay cho lệnh trên Box.
   Mỗi việc gửi POST /quy-trinh/webhook/onebee-quan-tri {viec, tham_so}; Node-RED kiểm vai trò, root xác minh lại phiên rồi mới làm.
   Chữ từ Box vào trang chỉ bằng textContent (không dựng HTML từ chuỗi). Bí mật một lần (mật khẩu tạm…) chỉ hiện trên màn hình,
   không lưu vào bộ nhớ trình duyệt. Quyền thật do Box kiểm; trang này chỉ hiển thị. */
"use strict";

var DUONG_QT = {
  viec: "/quy-trinh/webhook/onebee-quan-tri",
  nhat_ky: "/quy-trinh/webhook/onebee-quan-tri-nhat-ky",
  viec_nen: "/quy-trinh/webhook/onebee-quan-tri-viec-nen",
  toi: "/api/toi"
};
var CAC_THE = ["nguoi", "phong-ban", "may", "sao-luu", "thong-bao", "nhat-ky"];
var VAI_TRO_QT = ["quan_ly", "ky_thuat"];
var TEN_NHOM = { nhan_vien: "Nhân viên", thu_kho: "Thủ kho", ke_toan: "Kế toán", quan_ly: "Quản lý", ky_thuat: "Kỹ thuật" };
var NHOM_WEB = ["nhan_vien", "thu_kho", "ke_toan"];   /* nhóm trang này tạo, đổi, xóa được; quản lý/kỹ thuật thì không */
var RE_TEN = /^[a-z0-9][a-z0-9-]{0,31}$/;
var RE_MA_PHONG = /^[a-z][a-z0-9-]{1,19}$/;
var TEN_VIEC = {
  "ds-nguoi": "Xem danh sách người dùng", "them-nguoi": "Thêm người", "cap-lai-mat-khau": "Cấp lại mật khẩu", "xoa-nguoi": "Xóa người",
  "ma-xac-nhan": "Xem mã xác minh", "ds-phong": "Xem phòng ban", "luu-phong": "Lưu phòng ban", "chuyen-phong": "Chuyển máy sang phòng",
  "doi-mat-khau-phong": "Đổi mật khẩu thư mục phòng", "ds-may": "Xem máy trạm", "trang-thai-sao-luu": "Xem tình trạng sao lưu",
  "sao-luu-ngay": "Sao lưu Box", "lay-lai-phong": "Lấy lại thư mục phòng", "cap-nhat-may": "Cập nhật phần mềm máy trạm",
  "dong-bo-may": "Đẩy lại cấu hình xuống máy", "thu-hoi-may": "Thu hồi máy", "xem-email": "Xem cấu hình email",
  "luu-email": "Lưu cấu hình email", "thu-email": "Gửi thư thử", "xem-telegram": "Xem cấu hình Telegram",
  "luu-telegram": "Lưu cấu hình Telegram", "thu-telegram": "Gửi tin Telegram thử"
};
var RE_MAY_CHU = /^[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$/;
var RE_DS_EMAIL = /^[^\s,@]+@[^\s,@]+\.[^\s,@]+(, ?[^\s,@]+@[^\s,@]+\.[^\s,@]+){0,4}$/;
var LOI_NEN_TOI_DA = 20;   /* lần hỏi lỗi liên tiếp (động cơ quy trình khởi động lại khi lưu email) trước khi thôi theo dõi */
var CHU_KY_VIEC_NEN_MS = 3000;
var QT = { hoSo: null, dangGui: false, the: "nguoi", phong: null, dongHoNen: null, loiNen: 0 };

function chu(v) {
  return v === undefined || v === null ? "" : String(v);
}

function o(tag, noiDung, lop) {
  var e = document.createElement(tag);
  if (noiDung !== undefined && noiDung !== null) e.textContent = chu(noiDung);
  if (lop) e.className = lop;
  return e;
}

/* Một hàng bảng: mỗi ô là chữ, hoặc một phần tử đã dựng sẵn (nút, ô nhập…) */
function hang(cacO) {
  var tr = o("tr");
  for (var i = 0; i < cacO.length; i++) {
    var td = o("td");
    if (cacO[i] && typeof cacO[i] === "object") td.appendChild(cacO[i]);
    else td.textContent = chu(cacO[i]);
    tr.appendChild(td);
  }
  return tr;
}

function xoaCon(e) {
  while (e.firstChild) e.removeChild(e.firstChild);
}

function hienBao(id, noiDung, loi) {
  var e = document.getElementById(id);
  if (!e) return;
  e.textContent = noiDung;
  e.className = "thong-bao" + (loi ? " loi" : "");
  e.hidden = false;
}

function docJson(t) {
  try { return JSON.parse(t); } catch (e) { return null; }
}

function loiTuBox(ma, than) {
  if (than && typeof than.loi === "string" && than.loi) return than.loi;
  if (ma === 401) return "Phiên đăng nhập đã hết hạn — tải lại trang để đăng nhập lại.";
  if (ma === 403) return "Tài khoản này không được dùng trang Quản trị đơn vị.";
  if (ma === 429) return "Box đang bận nhiều việc — thử lại sau ít phút.";
  return "Box trả lỗi " + ma + " — thử lại, nếu vẫn lỗi hãy báo kỹ thuật OneBee.";
}

function goi(duong, than) {
  var tieuDe = { "Accept": "application/json" };
  if (than !== undefined) tieuDe["Content-Type"] = "application/json";
  return fetch(duong, {
    method: than !== undefined ? "POST" : "GET",
    headers: tieuDe,
    body: than !== undefined ? JSON.stringify(than) : undefined,
    credentials: "same-origin",
    cache: "no-store"
  }).then(function (r) {
    return r.text().then(function (t) {
      var d = docJson(t);
      if (!r.ok) { var e = new Error(loiTuBox(r.status, d)); e.ma = r.status; throw e; }
      return d;
    });
  });
}

/* Gửi một việc cho Box. Trả lời đáp của Box ({ok, thong_bao, du_lieu?, bi_mat_mot_lan?, dang_xu_ly?}). */
function guiViec(viec, thamSo) {
  return goi(DUONG_QT.viec, { viec: viec, tham_so: thamSo || {} });
}

function nut(noiDung, lop, khiBam) {
  var b = o("button", noiDung, "nut" + (lop ? " " + lop : ""));
  b.type = "button";
  b.addEventListener("click", khiBam);
  return b;
}

/* Bí mật một lần (mật khẩu tạm, mã xác minh): hiện to, có nút xóa khỏi màn hình; không lưu ở đâu khác */
function hienBiMat(tieuDe, giaTri, ghiChu) {
  var hop = document.getElementById("qt-bi-mat");
  xoaCon(hop);
  hop.appendChild(o("p", tieuDe));
  hop.appendChild(o("p", giaTri, "ma-doi-chieu"));
  if (ghiChu) hop.appendChild(o("p", ghiChu, "phu"));
  hop.appendChild(nut("Đã ghi lại, xóa khỏi màn hình", "phu-nut", function () { xoaCon(hop); hop.hidden = true; }));
  hop.hidden = false;
}

/* Gửi một việc, báo kết quả vào ô idKq; việc lâu thì bật theo dõi "Việc đang chạy". Trả lời đáp của Box hoặc null khi lỗi. */
function lamViec(viec, thamSo, idKq, sauKhiXong) {
  if (QT.dangGui) return Promise.resolve(null);
  QT.dangGui = true;
  hienBao(idKq, "Đang gửi cho Box…", false);
  return guiViec(viec, thamSo).then(function (kq) {
    QT.dangGui = false;
    hienBao(idKq, chu(kq && kq.thong_bao) || "Đã gửi.", false);
    if (kq && kq.du_lieu && kq.du_lieu.viec_nen) batTheoDoiNen();
    if (sauKhiXong) sauKhiXong(kq || {});
    return kq;
  }).catch(function (e) {
    QT.dangGui = false;
    hienBao(idKq, e.message, true);
    return null;
  });
}

function gioVn(giay) {
  var n = Number(giay);
  if (!isFinite(n) || n <= 0) return "—";
  var d = new Date(n * 1000), hai = function (x) { return (x < 10 ? "0" : "") + x; };
  return hai(d.getHours()) + ":" + hai(d.getMinutes()) + " " + hai(d.getDate()) + "/" + hai(d.getMonth() + 1) + "/" + d.getFullYear();
}

function tenNhom(nhom) {
  if (!Array.isArray(nhom) || !nhom.length) return "(chưa có nhóm)";
  return nhom.map(function (n) { return TEN_NHOM[n] || chu(n); }).join(", ");
}

function chonThe(ma) {
  if (CAC_THE.indexOf(ma) < 0) ma = "nguoi";
  for (var i = 0; i < CAC_THE.length; i++) {
    var k = document.getElementById("the-" + CAC_THE[i]);
    var nut = document.querySelector('[data-the="' + CAC_THE[i] + '"]');
    if (k) k.className = "khu" + (CAC_THE[i] === ma ? " hien" : "");
    if (nut) nut.setAttribute("aria-selected", CAC_THE[i] === ma ? "true" : "false");
  }
  QT.the = ma;
  if (ma === "nguoi") taiNguoi();
  if (ma === "phong-ban") taiPhong();
  if (ma === "may") taiMay();
  if (ma === "sao-luu") taiSaoLuu();
  if (ma === "thong-bao") taiThongBao();
  if (ma === "nhat-ky") taiNhatKy();
  return ma;
}

/* ---------- Người dùng ---------- */
function laTaiKhoanWeb(u) {
  return Array.isArray(u.nhom) && u.nhom.length > 0 && u.nhom.every(function (n) { return NHOM_WEB.indexOf(n) >= 0; });
}

function taiNguoi() {
  var bang = document.getElementById("qt-bang-nguoi");
  return guiViec("ds-nguoi").then(function (kq) {
    var ds = kq && Array.isArray(kq.du_lieu) ? kq.du_lieu : [];
    xoaCon(bang);
    if (!ds.length) bang.appendChild(hang(["Chưa có tài khoản nào.", "", "", ""]));
    ds.forEach(function (u) {
      bang.appendChild(hang([chu(u.ten), tenNhom(u.nhom), u.da_khoa ? "Đã khóa" : "Đang dùng", oThaoTacNguoi(u)]));
    });
  }).catch(function (e) { hienBao("qt-nguoi-kq", e.message, true); });
}

function oThaoTacNguoi(u) {
  var hop = o("div", null, "hang-nut");
  if (!laTaiKhoanWeb(u)) {
    hop.appendChild(o("span", "Kỹ thuật OneBee quản lý", "phu"));
    return hop;
  }
  hop.appendChild(nut("Cấp lại mật khẩu", "phu-nut", function () { hoiCapLai(u, hop); }));
  hop.appendChild(nut("Xóa", "tu-choi", function () { hoiXoa(u, hop); }));
  return hop;
}

function hoiCapLai(u, hop) {
  var chon = null;
  xoaCon(hop);
  if (u.nhom.some(function (n) { return n !== "nhan_vien"; })) {
    var nhan = o("label", null, "chon-nho");
    chon = o("input");
    chon.type = "checkbox";
    nhan.appendChild(chon);
    nhan.appendChild(o("span", "Bỏ cả mã hai lớp cũ (khi người dùng mất hoặc đổi điện thoại)"));
    hop.appendChild(nhan);
  }
  hop.appendChild(nut("Cấp lại ngay", "", function () {
    lamViec("cap-lai-mat-khau", { ten: u.ten, dat_lai_2_lop: Boolean(chon && chon.checked) }, "qt-nguoi-kq", function (kq) {
      if (kq.bi_mat_mot_lan) hienBiMat("Mật khẩu tạm mới của " + u.ten + ":", kq.bi_mat_mot_lan,
        "Đưa tận tay, không gửi qua Zalo hay email. Người dùng nên đổi mật khẩu ngay sau lần đăng nhập đầu.");
      taiNguoi();
    });
  }));
  hop.appendChild(nut("Thôi", "phu-nut", taiNguoi));
}

function hoiXoa(u, hop) {
  xoaCon(hop);
  hop.appendChild(o("span", "Gõ lại tên " + u.ten + " để xóa hẳn:"));
  var oNhap = o("input");
  oNhap.setAttribute("aria-label", "Gõ lại tên để xác nhận xóa");
  hop.appendChild(oNhap);
  hop.appendChild(nut("Xóa hẳn", "tu-choi", function () {
    lamViec("xoa-nguoi", { ten: u.ten, xac_nhan: chu(oNhap.value).trim() }, "qt-nguoi-kq", taiNguoi);
  }));
  hop.appendChild(nut("Thôi", "phu-nut", taiNguoi));
}

function themNguoi() {
  var ten = chu(document.getElementById("qt-ten-moi").value).trim().toLowerCase();
  var nhom = chu(document.getElementById("qt-nhom-moi").value);
  if (!RE_TEN.test(ten)) {
    hienBao("qt-them-kq", "Tên đăng nhập chỉ gồm chữ thường không dấu, số và dấu gạch, tối đa 32 ký tự (ví dụ: lan, ke-toan-2).", true);
    return Promise.resolve(null);
  }
  return lamViec("them-nguoi", { ten: ten, nhom: nhom }, "qt-them-kq", function (kq) {
    if (kq.bi_mat_mot_lan) {
      hienBiMat("Mật khẩu tạm của " + ten + ":", kq.bi_mat_mot_lan, nhom === "nhan_vien"
        ? "Đưa tận tay. Người dùng đăng nhập rồi đổi mật khẩu ngay."
        : "Đưa tận tay. Lần đầu đăng nhập, người dùng gắn ứng dụng mã trên điện thoại — bấm Xem mã xác minh khi trang đăng nhập hỏi.");
      document.getElementById("qt-ten-moi").value = "";
    }
    taiNguoi();
  });
}

function xemMaXacMinh() {
  return lamViec("ma-xac-nhan", {}, "qt-nguoi-kq", function (kq) {
    var d = kq.du_lieu || {};
    if (kq.bi_mat_mot_lan) hienBiMat("Mã xác minh" + (d.nguoi_nhan ? " cho " + chu(d.nguoi_nhan) : "") + ":", kq.bi_mat_mot_lan,
      "Mã chỉ dùng được vài phút. Đọc cho đúng người đang ghi danh trên trang đăng nhập.");
  });
}

/* ---------- Phòng ban ---------- */
function tenGoi(goi) {
  var dm = QT.phong ? QT.phong.danh_muc : [];
  for (var i = 0; i < dm.length; i++) if (dm[i].goi === goi) return chu(dm[i].ten) || goi;
  return goi;
}

function taiPhong() {
  return guiViec("ds-phong").then(function (kq) {
    var d = kq && kq.du_lieu && typeof kq.du_lieu === "object" ? kq.du_lieu : {};
    QT.phong = {
      phong: Array.isArray(d.phong) ? d.phong : [],
      may_chua_phong: Array.isArray(d.may_chua_phong) ? d.may_chua_phong : [],
      danh_muc: Array.isArray(d.danh_muc) ? d.danh_muc : []
    };
    veBangPhong();
    veDanhMuc([]);
  }).catch(function (e) { hienBao("qt-phong-kq", e.message, true); });
}

function oChonPhong(may, maBo) {
  var hop = o("div", null, "hang-nut");
  var chon = o("select");
  chon.setAttribute("aria-label", "Phòng mới của máy " + may);
  QT.phong.phong.forEach(function (p) {
    if (p.ma === maBo) return;
    var op = o("option", chu(p.ten) + " (" + chu(p.ma) + ")");
    op.value = p.ma;
    chon.appendChild(op);
  });
  if (!chon.children || !chon.children.length) return o("span", "—", "phu");
  if (!chon.value && chon.children[0]) chon.value = chon.children[0].value;
  hop.appendChild(chon);
  hop.appendChild(nut(maBo ? "Chuyển" : "Đưa vào", "phu-nut", function () {
    lamViec("chuyen-phong", { may: may, ma: chu(chon.value) }, "qt-phong-kq", taiPhong);
  }));
  return hop;
}

function veBangPhong() {
  var bang = document.getElementById("qt-bang-phong");
  xoaCon(bang);
  if (!QT.phong.phong.length) bang.appendChild(hang(["Chưa có phòng ban nào — thêm ở khung bên dưới.", "", "", "", ""]));
  QT.phong.phong.forEach(function (p) {
    var dsMay = o("div");
    (p.may || []).forEach(function (m) {
      var dong = o("div", null, "hang-nut");
      dong.appendChild(o("span", chu(m)));
      dong.appendChild(oChonPhong(m, p.ma));
      dsMay.appendChild(dong);
    });
    if (!(p.may || []).length) dsMay.appendChild(o("span", "Chưa có máy", "phu"));
    var thaoTac = o("div", null, "hang-nut");
    thaoTac.appendChild(nut("Sửa", "phu-nut", function () { suaPhong(p); }));
    thaoTac.appendChild(nut("Đổi mật khẩu thư mục", "tu-choi", function () { hoiDoiMatKhau(p, thaoTac); }));
    bang.appendChild(hang([chu(p.ma), chu(p.ten), (p.phan_mem || []).map(tenGoi).join(", ") || "—", dsMay, thaoTac]));
  });
  var chua = document.getElementById("qt-bang-may-chua-phong");
  xoaCon(chua);
  if (!QT.phong.may_chua_phong.length) chua.appendChild(hang(["Mọi máy đã thuộc một phòng.", ""]));
  QT.phong.may_chua_phong.forEach(function (m) { chua.appendChild(hang([chu(m), oChonPhong(m, "")])); });
}

function hoiDoiMatKhau(p, hop) {
  xoaCon(hop);
  hop.appendChild(o("span", "Đổi mật khẩu thư mục phòng " + chu(p.ten) + "? Làm khi một máy của phòng bị mất hoặc chuyển đi. " +
    "Các máy còn trong phòng tự nhận mật khẩu mới; máy đang tắt nhận khi bật lên."));
  hop.appendChild(nut("Đổi ngay", "tu-choi", function () {
    lamViec("doi-mat-khau-phong", { ma: p.ma }, "qt-phong-kq", taiPhong);
  }));
  hop.appendChild(nut("Thôi", "phu-nut", veBangPhong));
}

function veDanhMuc(daChon) {
  var hop = document.getElementById("qt-danh-muc");
  xoaCon(hop);
  var dm = QT.phong ? QT.phong.danh_muc : [];
  if (!dm.length) hop.appendChild(o("p", "Kỹ thuật chưa duyệt phần mềm nào cho phòng ban.", "phu"));
  dm.forEach(function (x) {
    var nhan = o("label");
    var chon = o("input");
    chon.type = "checkbox";
    chon.value = x.goi;
    chon.checked = daChon.indexOf(x.goi) >= 0;
    nhan.appendChild(chon);
    nhan.appendChild(o("span", chu(x.ten) || chu(x.goi)));
    hop.appendChild(nhan);
  });
}

function suaPhong(p) {
  var ma = document.getElementById("qt-ma-phong");
  ma.value = chu(p.ma);
  ma.disabled = true;
  document.getElementById("qt-ten-phong").value = chu(p.ten);
  document.getElementById("qt-tieu-de-phong").textContent = "Sửa phòng " + chu(p.ten);
  veDanhMuc(p.phan_mem || []);
}

function phongMoi() {
  var ma = document.getElementById("qt-ma-phong");
  ma.value = "";
  ma.disabled = false;
  document.getElementById("qt-ten-phong").value = "";
  document.getElementById("qt-tieu-de-phong").textContent = "Thêm phòng";
  veDanhMuc([]);
}

function luuPhong() {
  var ma = chu(document.getElementById("qt-ma-phong").value).trim().toLowerCase();
  var ten = chu(document.getElementById("qt-ten-phong").value).trim();
  if (!RE_MA_PHONG.test(ma)) {
    hienBao("qt-phong-kq", "Mã phòng 2–20 ký tự: chữ thường không dấu, số, dấu gạch, bắt đầu bằng chữ (ví dụ: ke-toan).", true);
    return Promise.resolve(null);
  }
  if (!ten || /["\\$`]/.test(ten)) {
    hienBao("qt-phong-kq", "Nhập tên phòng (không dùng các dấu \" \\ $ `).", true);
    return Promise.resolve(null);
  }
  var goi = [];
  var hop = document.getElementById("qt-danh-muc");
  Array.prototype.forEach.call(hop.children || [], function (nhan) {
    var chon = nhan.children && nhan.children[0];
    if (chon && chon.checked) goi.push(chon.value);
  });
  return lamViec("luu-phong", { ma: ma, ten: ten, phan_mem: goi }, "qt-phong-kq", function () { phongMoi(); taiPhong(); });
}

/* ---------- Máy trạm ---------- */
function taiMay() {
  var bang = document.getElementById("qt-bang-may");
  return guiViec("ds-may").then(function (kq) {
    var ds = kq && Array.isArray(kq.du_lieu) ? kq.du_lieu : [];
    xoaCon(bang);
    if (kq && kq.dang_xu_ly) { hienBao("qt-may-kq", "Box đang tổng hợp tình trạng các máy — bấm Tải lại sau ít giây.", false); return; }
    if (!ds.length) bang.appendChild(hang(["Chưa có máy trạm nào.", "", "", ""]));
    ds.forEach(function (m) {
      var tt = o("div");
      var canhBao = Array.isArray(m.canh_bao) ? m.canh_bao : [];
      tt.appendChild(o("b", canhBao.length ? "Cần xử lý" : "Ổn"));
      if (m.tom_tat) tt.appendChild(o("div", chu(m.tom_tat), "phu"));
      canhBao.forEach(function (c) { tt.appendChild(o("div", "→ " + chu(c))); });
      bang.appendChild(hang([chu(m.ten), chu(m.phong) || "—", tt, oThaoTacMay(m)]));
    });
  }).catch(function (e) { hienBao("qt-may-kq", e.message, true); });
}

function oThaoTacMay(m) {
  var hop = o("div", null, "hang-nut");
  hop.appendChild(nut("Cập nhật", "phu-nut", function () {
    lamViec("cap-nhat-may", { may: m.ten, tat_ca: false }, "qt-may-kq");
  }));
  hop.appendChild(nut("Đẩy lại cấu hình", "phu-nut", function () {
    lamViec("dong-bo-may", { may: m.ten, tat_ca: false }, "qt-may-kq");
  }));
  hop.appendChild(nut("Thu hồi", "tu-choi", function () { hoiThuHoi(m, hop); }));
  return hop;
}

function hoiThuHoi(m, hop) {
  xoaCon(hop);
  hop.appendChild(o("span", "Thu hồi máy " + chu(m.ten) + " (mất, hỏng, bán)? Máy sẽ không sao lưu, không hỏi Trợ lý AI, không nhận cập nhật nữa; " +
    "Box đổi luôn mật khẩu thư mục phòng của máy và sao lưu lại. Muốn dùng lại máy phải cài lại. Gõ lại tên máy để xác nhận:"));
  var oNhap = o("input");
  oNhap.setAttribute("aria-label", "Gõ lại tên máy để xác nhận thu hồi");
  hop.appendChild(oNhap);
  hop.appendChild(nut("Thu hồi hẳn", "tu-choi", function () {
    lamViec("thu-hoi-may", { may: m.ten, xac_nhan: chu(oNhap.value).trim() }, "qt-may-kq", taiMay);
  }));
  hop.appendChild(nut("Thôi", "phu-nut", taiMay));
}

function capNhatTatCa() {
  return lamViec("cap-nhat-may", { may: "", tat_ca: true }, "qt-may-kq");
}

/* ---------- Sao lưu ---------- */
function taiSaoLuu() {
  var tt = document.getElementById("qt-sao-luu-tt");
  return guiViec("trang-thai-sao-luu").then(function (kq) {
    var d = kq && kq.du_lieu || {};
    var chuTT = d.lan_cuoi_luc ? "Lần sao lưu gần nhất: " + gioVn(d.lan_cuoi_luc) + " — " + (d.lan_cuoi_ket_qua === "DAT" ? "thành công." : "KHÔNG thành công.")
      : "Box chưa sao lưu lần nào.";
    if (d.o_ngoai && !d.o_da_gan) chuTT += " Ổ sao lưu ngoài CHƯA cắm — cắm ổ rồi bấm Sao lưu ngay.";
    tt.textContent = chuTT;
    return guiViec("ds-phong");
  }).then(function (kq) {
    var chon = document.getElementById("qt-chon-phong-lay-lai");
    var ds = kq && kq.du_lieu && Array.isArray(kq.du_lieu.phong) ? kq.du_lieu.phong : [];
    xoaCon(chon);
    ds.forEach(function (p) {
      var op = o("option", chu(p.ten) + " (" + chu(p.ma) + ")");
      op.value = p.ma;
      chon.appendChild(op);
    });
    document.getElementById("qt-nut-lay-lai-phong").disabled = !ds.length;
  }).catch(function (e) { hienBao("qt-sao-luu-kq", e.message, true); });
}

function saoLuuNgay() {
  return lamViec("sao-luu-ngay", {}, "qt-sao-luu-kq");
}

function layLaiPhong() {
  var ma = chu(document.getElementById("qt-chon-phong-lay-lai").value);
  if (!RE_MA_PHONG.test(ma)) return Promise.resolve(null);
  return lamViec("lay-lai-phong", { ma: ma }, "qt-sao-luu-kq");
}

/* ---------- Thông báo ---------- */
function taiThongBao() {
  return guiViec("xem-email").then(function (kq) {
    var d = kq && kq.du_lieu || {};
    document.getElementById("qt-email-may-chu").value = chu(d.may_chu);
    document.getElementById("qt-email-cong").value = chu(d.cong) || "587";
    document.getElementById("qt-email-tai-khoan").value = chu(d.tai_khoan);
    document.getElementById("qt-email-nhan").value = chu(d.nhan);
    document.getElementById("qt-email-mat-khau").value = "";
    document.getElementById("qt-email-mat-khau").setAttribute("placeholder", d.co_mat_khau ? "Đã có mật khẩu — để trống để giữ" : "Chưa có mật khẩu");
    return guiViec("xem-telegram");
  }).then(function (kq) {
    var d = kq && kq.du_lieu || {};
    document.getElementById("qt-tg-tt").textContent = d.da_cai ? "Đã cài: gửi tới Chat ID " + chu(d.chat_id) + "." : "Chưa cài Telegram.";
    document.getElementById("qt-tg-chat").value = chu(d.chat_id);
    document.getElementById("qt-tg-token").value = "";
  }).catch(function (e) { hienBao("qt-email-kq", e.message, true); });
}

function luuEmail() {
  var t = {
    may_chu: chu(document.getElementById("qt-email-may-chu").value).trim(),
    cong: chu(document.getElementById("qt-email-cong").value),
    tai_khoan: chu(document.getElementById("qt-email-tai-khoan").value).trim(),
    mat_khau: chu(document.getElementById("qt-email-mat-khau").value),
    nhan: chu(document.getElementById("qt-email-nhan").value).trim()
  };
  if (!RE_MAY_CHU.test(t.may_chu) || !t.tai_khoan || !RE_DS_EMAIL.test(t.nhan)) {
    hienBao("qt-email-kq", "Kiểm tra lại: máy chủ gửi thư, tài khoản và 1–5 địa chỉ nhận (ngăn bằng dấu phẩy).", true);
    return Promise.resolve(null);
  }
  return lamViec("luu-email", t, "qt-email-kq", function () { document.getElementById("qt-email-mat-khau").value = ""; });
}

function thuEmail() {
  return lamViec("thu-email", {}, "qt-email-kq");
}

function luuTelegram() {
  var token = chu(document.getElementById("qt-tg-token").value).trim();
  var chat = chu(document.getElementById("qt-tg-chat").value).trim();
  if ((token && !/^[0-9]{5,12}:[A-Za-z0-9_-]{30,64}$/.test(token)) || !/^-?[0-9]{1,20}$/.test(chat)) {
    hienBao("qt-tg-kq", "Bot Token có dạng 123456789:ABC… và Chat ID là một dãy số (nhóm thì bắt đầu bằng dấu trừ).", true);
    return Promise.resolve(null);
  }
  return lamViec("luu-telegram", { token: token, chat_id: chat }, "qt-tg-kq", taiThongBao);
}

function thuTelegram() {
  return lamViec("thu-telegram", {}, "qt-tg-kq");
}

/* ---------- Việc lâu đang chạy ---------- */
function batTheoDoiNen() {
  if (QT.dongHoNen) return;
  QT.dongHoNen = setInterval(taiViecNen, CHU_KY_VIEC_NEN_MS);
  taiViecNen();
}

function dungTheoDoiNen() {
  if (QT.dongHoNen) clearInterval(QT.dongHoNen);
  QT.dongHoNen = null;
}

function taiViecNen() {
  return goi(DUONG_QT.viec_nen).then(function (v) {
    var e = document.getElementById("qt-viec-nen");
    QT.loiNen = 0;
    if (!v || !v.co) { e.hidden = true; dungTheoDoiNen(); return v; }
    var ten = TEN_VIEC[v.viec] || chu(v.viec);
    if (v.trang_thai === "dang_chay") {
      hienBao("qt-viec-nen", "Box đang làm: " + ten + " (" + chu(v.nguoi) + " bấm lúc " + gioVn(v.bat_dau) + "). Trang tự cập nhật khi xong.", false);
      batTheoDoiNen();
    } else if (QT.dongHoNen) {
      hienBao("qt-viec-nen", (v.thanh_cong ? "Đã xong: " : "Không làm được: ") + ten + " — " + chu(v.thong_bao), !v.thanh_cong);
      dungTheoDoiNen();
      if (QT.the === "phong-ban") taiPhong();
      if (QT.the === "may") taiMay();
      if (QT.the === "sao-luu") taiSaoLuu();
    }
    return v;
  }).catch(function () {
    /* Lưu email khởi động lại động cơ quy trình: vài lần hỏi lỗi là bình thường, chỉ thôi khi lỗi kéo dài */
    QT.loiNen += 1;
    if (QT.loiNen >= LOI_NEN_TOI_DA) dungTheoDoiNen();
    return null;
  });
}

function chiTietThamSo(ts) {
  if (!ts || typeof ts !== "object") return "";
  return Object.keys(ts).map(function (k) { return k + ": " + chu(ts[k]); }).join("; ");
}

function taiNhatKy() {
  var bang = document.getElementById("qt-bang-nhat-ky");
  return goi(DUONG_QT.nhat_ky).then(function (kq) {
    var ds = kq && Array.isArray(kq.dong) ? kq.dong : [];
    xoaCon(bang);
    if (!ds.length) bang.appendChild(hang(["Chưa có việc nào.", "", "", "", ""]));
    ds.forEach(function (d) {
      bang.appendChild(hang([gioVn(d.luc), chu(d.nguoi), TEN_VIEC[d.viec] || chu(d.viec), chiTietThamSo(d.tham_so),
        (d.thanh_cong ? "Xong" : "Không làm được") + (d.thong_bao ? " — " + chu(d.thong_bao) : "")]));
    });
    var luc = document.getElementById("qt-nhat-ky-luc");
    if (luc) luc.textContent = kq && kq.co_so_lieu ? "Box cập nhật nhật ký lúc " + gioVn(kq.cap_nhat_luc) + " (tự làm mới mỗi 2 phút)." : "";
  }).catch(function (e) { hienBao("qt-nhat-ky-kq", e.message, true); });
}

function docTheTuDiaChi() {
  if (typeof window === "undefined" || !window.location) return "nguoi";
  var h = chu(window.location.hash).replace(/^#/, "");
  return CAC_THE.indexOf(h) >= 0 ? h : "nguoi";
}

function khoiDongQuanTri() {
  return goi(DUONG_QT.toi).then(function (toi) {
    QT.hoSo = toi || {};
    var ten = document.getElementById("qt-ten");
    ten.textContent = chu(QT.hoSo.ten) + " — " + (TEN_NHOM[QT.hoSo.vai_tro] || chu(QT.hoSo.vai_tro));
    if (VAI_TRO_QT.indexOf(QT.hoSo.vai_tro) < 0) {
      hienBao("qt-chung", "Trang này dành cho quản lý và kỹ thuật. Tài khoản của bạn vẫn dùng Sổ điều hành bình thường.", true);
      return false;
    }
    document.getElementById("qt-noi-dung").hidden = false;
    chonThe(docTheTuDiaChi());
    taiViecNen();
    return true;
  }).catch(function (e) {
    hienBao("qt-chung", e.message, true);
    return false;
  });
}

if (typeof document !== "undefined" && typeof window !== "undefined" && document.addEventListener) {
  document.addEventListener("DOMContentLoaded", function () {
    var nut = document.querySelectorAll("[data-the]");
    for (var i = 0; i < nut.length; i++) {
      nut[i].addEventListener("click", function (ev) { chonThe(ev.currentTarget.getAttribute("data-the")); });
    }
    document.getElementById("qt-nut-them").addEventListener("click", themNguoi);
    document.getElementById("qt-nut-ma").addEventListener("click", xemMaXacMinh);
    document.getElementById("qt-nut-luu-phong").addEventListener("click", luuPhong);
    document.getElementById("qt-nut-phong-moi").addEventListener("click", phongMoi);
    [["qt-nut-cap-nhat-tat-ca", capNhatTatCa], ["qt-nut-tai-may", taiMay], ["qt-nut-sao-luu", saoLuuNgay],
     ["qt-nut-lay-lai-phong", layLaiPhong], ["qt-nut-luu-email", luuEmail], ["qt-nut-thu-email", thuEmail],
     ["qt-nut-luu-tg", luuTelegram], ["qt-nut-thu-tg", thuTelegram]].forEach(function (x) {
      document.getElementById(x[0]).addEventListener("click", x[1]);
    });
    khoiDongQuanTri();
  });
}
