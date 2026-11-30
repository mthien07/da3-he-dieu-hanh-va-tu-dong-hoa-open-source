<!-- doi-tuong: ky-thuat -->
# Tự thử OneBee OS trên máy ảo (VirtualBox / VMware) — danh sách kiểm tra

Dành cho người thử bản phát hành trước khi cài cho đơn vị thật. Làm theo thứ tự, đánh dấu từng ô; ô nào không đạt ghi lại
(ảnh chụp màn hình + dòng lệnh + nội dung lỗi) và gửi kỹ thuật. Từng bước chi tiết: [huong-dan-cai-dat-tu-a-den-z.md](huong-dan-cai-dat-tu-a-den-z.md).

## 0. Chuẩn bị (1 lần)
- Máy thật: CPU hỗ trợ ảo hóa (bật VT-x/AMD-V trong BIOS), RAM ≥ 16 GB (Box cần nhiều RAM cho AI), ổ trống ≥ 120 GB.
- Tải: Linux Mint 22.3 Cinnamon (linuxmint.com), Ubuntu Server 24.04 LTS (ubuntu.com). Kiểm SHA256 theo trang tải.
- Mạng của 2 máy ảo: **Bridged** (cầu nối) để chúng thấy nhau như 2 máy trong LAN thật.

| Máy ảo | CPU | RAM | Ổ | Ghi chú |
|---|---|---|---|---|
| `box` — Ubuntu Server 24.04 | 4 | 8–12 GB | 60 GB (thêm 1 ổ 20 GB nếu muốn thử ổ sao lưu ngoài) | Chọn cài OpenSSH server khi cài Ubuntu; đặt IP cố định |
| `ketoan-01` — Linux Mint 22.3 | 2 | 4 GB | 40 GB | Tiếng Việt, múi giờ Hồ Chí Minh |

Chụp snapshot cả hai máy ảo sau khi cài xong hệ điều hành, để quay lại khi cần thử lại từ đầu.

## 1. Cài Box (máy ảo `box`)
Tải bộ cài và khai 3 dòng trong `box/ansible/group_vars/all.yml` như mục 2.3 của A–Z: `onebee_box_ma_don_vi` (viết tắt tên khách),
`onebee_box_dia_chi` (IP cố định của Box), `onebee_box_https: true`. Rồi:
```bash
sudo ./box/onebee-box-install.sh          # lần đầu tải vài GB, 15–40 phút tùy mạng
```
- [ ] Cài xong, in dòng `[OneBee Box] Hoàn tất`. Chạy lại lần 2: `changed=0 failed=0`.
- [ ] Từ máy thật mở `http://<ip-box>/` thấy trang OneBee Box; `:3001` Uptime Kuma thấy 5 mục theo dõi, đều xanh.
- [ ] `sudo onebee-box in-khoa` → đăng nhập được trình soạn luồng `/quy-trinh/` (tài khoản `kythuat`, dòng `quy-trinh-soan-luong`) và
      Uptime Kuma (tài khoản `quantri`, dòng `uptime-kuma-password`). **Không** trang nào mời "tạo tài khoản quản trị".
- [ ] `sudo onebee-box khoi-phuc-thu` thấy `ĐẠT` (Box tự sao lưu vào ổ của nó; ổ ngoài là tùy chọn, mục 6.2 của A–Z).
- [ ] `sudo onebee-box them-nguoi ql-thu quan_ly` → mật khẩu tạm in một lần.

## 2. Máy trạm xin vào Box (máy ảo `ketoan-01`)
- [ ] Máy đầu tiên: kỹ thuật tạo phòng trên Box: `sudo onebee-box them-phong ke-toan "Phòng Kế toán"`.
- [ ] Máy trạm: tải bản phát hành (mục 3.1 của A–Z) → `sudo ./desktop/onebee-xin-vao --ten ketoan-01 --phong ke-toan` → máy hiện mã 6 số.
- [ ] Trên Box: `sudo onebee-box xin-vao` thấy đúng mã → `sudo onebee-box duyet-may <mã-yêu-cầu> ke-toan`, gõ lại mã → máy trạm tự cài.
- [ ] Bộ cài báo `[OneBee] Hoàn tất` → khởi động lại. Chạy lại `sudo ./desktop/onebee-install.sh` lần 2: `changed=0 failed=0`.
- [ ] Sau khi khởi động: giao diện tiếng Việt, hình nền OneBee, **Trung tâm OneBee tự mở**; **Super + Space** đổi gõ tiếng Việt; gõ Telex
      "Hợp tác xã" đúng dấu.
- [ ] LibreOffice Writer: gõ vài dòng, Ctrl+S → mặc định lưu .docx, không hỏi định dạng. Mở 1 file Word thật của anh → bố cục có lệch không?
- [ ] `sudo onebee-sao-luu` → "Sao lưu xong".

## 3. Quản lý trên web (từ máy trạm)
Đăng nhập Sổ điều hành bằng `ql-thu`: lần đầu ghi danh mã hai lớp (mã xác minh: `sudo onebee-box ma-xac-nhan`).
- [ ] Nút **Quản trị đơn vị** hiện ở góc trên; thẻ **Máy trạm** thấy `ketoan-01` **Ổn** sau 5–10 phút.
- [ ] **Người dùng** → thêm `nv-thu` nhóm Nhân viên, mật khẩu tạm đăng nhập được; **Cấp lại mật khẩu** thì mật khẩu cũ bị từ chối.
- [ ] **Máy trạm** → **Cập nhật** ở dòng `ketoan-01` chạy xong; **Đẩy lại cấu hình** chạy xong.
- [ ] **Sao lưu** → **Sao lưu ngay**; **Lấy lại thư mục phòng** `ke-toan` tạo thư mục `khoi-phuc-…` trong thư mục phòng.
- [ ] **Thông báo** → email (Gmail có "mật khẩu ứng dụng") → **Gửi thư thử** tới hộp thư (xem cả mục Spam).
- [ ] Sổ điều hành → khu **[M] Máy trạm**: thử cho một máy thứ hai xin vào, so mã, bấm **Duyệt** trên web.

## 4. Nhân viên (đăng nhập máy trạm bằng tài khoản thường, không sudo)
- [ ] **Trung tâm OneBee → Trợ lý AI**: trình duyệt mở khu [I] Trợ lý AI; hỏi "soạn thông báo họp HTX sáng thứ Hai" → trả lời tiếng Việt.
      **Ghi thời gian trả lời** (đây là số đo tốc độ AI còn thiếu).
- [ ] **Cần giúp đỡ → Đổi mật khẩu** → **Change password**; quản lý bấm **Xem mã xác minh mới nhất**, nhân viên nhập mã, đặt mật khẩu mới.
- [ ] **Lấy lại tệp**: xóa một tệp đã có từ lần sao lưu trước, chọn ngày, **Tìm**, tích tệp, **Lấy lại** → tệp về thư mục **Đã lấy lại**,
      không hỏi mật khẩu quản trị.
- [ ] **Cần giúp đỡ → Báo cần hỗ trợ** → gửi thử → email tới người nhận (nếu đã cài email).
- [ ] **Cần giúp đỡ → Cho phép kỹ thuật xem màn hình** → từ máy thật dùng TigerVNC Viewer / Remmina vào `<ip-máy-trạm>:5900`, nhập mã
      → máy trạm hỏi "Cho phép?" → bấm Cho phép → xem được màn hình. Thử cả mã sai và bấm Từ chối.

## 5. Diễn tập hỏng ổ Box (quan trọng — nên làm trước khi bán)
Cần ổ sao lưu ngoài (ổ thứ 2 của máy ảo), bật theo mục 6.2 của A–Z.
1. Chụp nhanh (snapshot) máy ảo `box` để quay lại được.
2. Tạo vài dữ liệu: file trong thư mục chung, 1 yêu cầu hỗ trợ, 1 đơn hàng. `sudo onebee-box sao-luu`.
3. `sudo onebee-box in-khoa > ~/khoa.txt` (giả làm bản in), chép ra máy thật.
4. Cài lại Ubuntu Server trên ổ hệ thống của `box` (giữ nguyên ổ thứ 2), cài lại Box, gắn lại ổ thứ 2.
5. `sudo onebee-box khoi-phuc-toan-bo ~/khoa.txt` (chép file khóa vào trước) → chạy lại bộ cài → `sudo onebee-box khoi-phuc-thu`.
- [ ] Đăng nhập bằng **mật khẩu cũ**, thấy lại dữ liệu; máy trạm hỏi Trợ lý AI và `sudo onebee-sao-luu` chạy tiếp mà không sửa gì.

## 6. Đo trước/sau (nếu thử trên máy thật cũ)
Theo [do-truoc-sau.md](do-truoc-sau.md). Máy ảo **không** dùng để lấy số tốc độ đưa vào tài liệu bán hàng.

## Đã kiểm tự động (không cần thử lại bằng tay)
Phần lớn các mục trên đã có kiểm thử tự động trong container (xem `tests/README.md`). Chưa kiểm được tự động: phiên Cinnamon thật (thanh bộ
gõ, hộp thoại, thông báo), phần cứng, mạng LAN thật, email qua máy chủ thư thật, **tốc độ AI**, VNC viewer thật.
