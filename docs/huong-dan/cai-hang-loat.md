<!-- doi-tuong: ky-thuat -->
# Cài OneBee OS cho nhiều máy (và đường lui bằng Clonezilla)

Hai cách:
- **Cách A — cài từng máy**: Linux Mint chuẩn + bộ cài OneBee OS. Dùng khi các máy khác cấu hình nhau (thường gặp ở HTX).
- **Cách B — nhân bản ảnh đĩa bằng Clonezilla**: làm 1 máy mẫu rồi chép sang các máy **cùng dòng máy** (cùng ổ, cùng chipset).

Dù cách nào: **sao lưu nguyên ổ Windows trước khi xóa** (mục 1) — đó là đường lui nếu đơn vị muốn quay lại.
Và: **nhân viên dùng tài khoản thường, không có quyền sudo** (xem bước "Tài khoản người dùng" ở mục 3).

> Chưa làm thử trên máy vật lý (cách A đã chạy trên máy ảo VMware). Thời gian từng bước ghi vào bảng ở mục 5 khi làm thật lần đầu.

## 1. Sao lưu nguyên ổ Windows (bắt buộc, trước khi cài)
Cần: USB Clonezilla Live (tải tại clonezilla.org, ghi USB bằng balenaEtcher/Rufus), 1 ổ ngoài trống ≥ dung lượng đã dùng của ổ Windows.
1. Trên Windows: ghi lại tên máy, danh sách phần mềm đang dùng, **khóa khôi phục BitLocker** nếu ổ có mã hóa BitLocker
   (Cài đặt → Bảo mật thiết bị / "Manage BitLocker"). Chép riêng dữ liệu quan trọng ra ổ ngoài (lớp an toàn thứ 2).
2. Khởi động từ USB Clonezilla → `device-image` → `local_dev` (chọn ổ ngoài) → `Beginner` → **`savedisk`**
   → đặt tên ảnh theo máy, ví dụ `2026-10-05-ketoan-01-windows` → chọn ổ Windows → đồng ý kiểm tra ảnh sau khi lưu.
3. Ghi vào bảng mục 5: tên ảnh, dung lượng, thời gian. **Không xóa ảnh này** cho tới hết thời gian dùng thử (khuyên ≥ 3 tháng).

Quay lại Windows: khởi động Clonezilla → `device-image` → **`restoredisk`** → chọn đúng ảnh của máy đó.

## 2. Cách A — cài từng máy
1. Ghi USB Linux Mint 22.x Cinnamon (linuxmint.com). Khởi động từ USB → Install Linux Mint → tiếng Việt, xóa ổ và cài.
   Tên máy đặt theo tên sẽ cấp trên Box (ví dụ `ketoan-01`) cho dễ nhận.
2. Sau khi vào máy: tải bản phát hành mới nhất và giải nén (khối lệnh ở mục 3.1 của
   [huong-dan-cai-dat-tu-a-den-z.md](huong-dan-cai-dat-tu-a-den-z.md)), rồi vào thư mục vừa giải nén.
3. Xin vào Box: `sudo ./desktop/onebee-xin-vao --ten ketoan-01 --phong ke-toan`. Máy hiện mã 6 số; quản lý so mã và bấm **Duyệt** ở
   **Sổ điều hành → khu [M] Máy trạm**, rồi gõ lại mã trên máy trạm. Máy tự nhận cấu hình và tự chạy bộ cài.
   Chưa có máy nào để mở web (máy đầu tiên): kỹ thuật duyệt trên Box, xem [ky-thuat-phong-ban-va-may-xin-vao.md](ky-thuat-phong-ban-va-may-xin-vao.md).
4. Bộ cài báo `[OneBee] Hoàn tất` → khởi động lại.
5. Kiểm tra: gõ tiếng Việt, mở 1 file Word mẫu, `sudo onebee-sao-luu`; trên **Quản trị đơn vị → Máy trạm** thấy máy **Ổn** sau 5–10 phút.

Cách cũ (chép cấu hình bằng tay từ `sudo onebee-box them-may <tên>` vào `/etc/onebee/may-tram.env` rồi chạy bộ cài) vẫn dùng được khi
máy không vào được cổng 80 của Box.

## 3. Cách B — nhân bản cho lô máy cùng dòng
1. Làm **máy mẫu**: cách A bước 1–2 rồi chạy `sudo ./desktop/onebee-install.sh` (bộ cài thường, **không** xin vào Box: mỗi máy phải có
   cấu hình và khóa riêng do Box cấp).
2. Dọn máy mẫu trước khi chụp ảnh (máy chưa xin vào Box thì phần lớn tệp dưới đây chưa có, lệnh vẫn chạy được):
   ```bash
   sudo rm -f /etc/onebee/may-tram.env /etc/onebee/phong-ban.cred /etc/onebee-hoi.conf /etc/onebee-ho-tro.conf
   sudo rm -rf /var/lib/onebee/sao-luu-cuoi /var/lib/onebee/ket-noi-box /var/lib/onebee/https-bat /var/lib/onebee/tu-xa-trang-thai.json
   sudo rm -f /etc/ssh/ssh_host_*                       # mỗi máy phải có khóa SSH riêng
   sudo truncate -s 0 /etc/machine-id && sudo rm -f /var/lib/dbus/machine-id
   sudo poweroff
   ```
3. Clonezilla: `device-image` → `savedisk` → ảnh `onebee-mau-<dòng-máy>`.
4. Mỗi máy trong lô: (sau khi đã sao lưu Windows ở mục 1) Clonezilla → `restoredisk` ảnh mẫu → khởi động vào Mint rồi:
   ```bash
   sudo hostnamectl set-hostname kho-02
   sudo systemd-machine-id-setup
   sudo ssh-keygen -A                                   # sinh khóa SSH riêng cho máy này
   ```
   Rồi làm tiếp cách A bước 2–5 (tải bản phát hành, xin vào Box với tên mới, quản lý duyệt, máy tự cài).
5. Tài khoản người dùng: **nhân viên không có quyền sudo**. Giữ 1 tài khoản quản trị máy (có sudo, do quản lý/kỹ thuật dùng) và
   tạo cho từng nhân viên 1 tài khoản **thường** (Cài đặt → Người dùng và nhóm, loại "Tiêu chuẩn"; hoặc `sudo adduser <tên>`).
   Tài khoản mẫu tạo lúc cài Mint mặc định có sudo → **không giao cho nhân viên**; nếu lỡ giao: `sudo deluser <tên> sudo` (làm trên tài khoản quản trị).
   Cảnh báo ở 2 nơi: **bộ cài Desktop** (khai báo tài khoản quản trị trong `onebee_tai_khoan_quan_tri` ở
   `desktop/ansible/group_vars/all.yml` để cảnh báo chính xác — tài khoản nào ngoài danh sách) và **Box** (email hằng ngày,
   `onebee-box may-tram`: cảnh báo khi máy có **hơn 1** tài khoản sudo, không biết danh sách). Đơn vị có 2 người quản trị máy hợp lệ
   thì cảnh báo ở Box sẽ lặp lại — chỉ để ý khi số tài khoản sudo tăng lên.

## 4. Phần cứng
Ghi vào bảng dưới mỗi dòng máy đã cài: wifi, âm thanh, máy in, máy quét có chạy không. Mint dùng được phần lớn máy văn phòng,
nhưng wifi/máy in đời mới có thể cần driver riêng — thử bằng USB Mint (chế độ chạy thử, chưa cài) **trước khi** xóa Windows.

## 5. Bảng ghi thời gian và phần cứng (điền khi làm thật)
| Máy | Dòng máy / CPU / RAM / ổ | Cách | Sao lưu Windows (phút) | Cài Mint (phút) | Bộ cài OneBee (phút) | Tổng (phút) | Wifi / in / quét | Ghi chú |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |
