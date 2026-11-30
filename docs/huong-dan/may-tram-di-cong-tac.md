<!-- doi-tuong: dung-hang-ngay -->
# Máy trạm đi công tác kết nối OneBee Box từ xa

Một máy trạm OneBee mang ra ngoài văn phòng vẫn dùng được thư mục chung, kho tệp, Sổ điều hành, Trợ lý AI và sao lưu, qua đường kết nối
an toàn **NetBird**, không mở cổng nào trên router. Nhân viên và quản lý làm mọi việc bằng chuột; Box tự mở và đóng quyền cho từng máy.

Việc chuẩn bị một lần cho đơn vị (đưa Box vào mạng NetBird, bật tự động hóa) và lệnh dự phòng là việc của kỹ thuật:
[ky-thuat-may-tram-di-cong-tac.md](ky-thuat-may-tram-di-cong-tac.md).

## 1. Trước chuyến đi (máy còn ở văn phòng)

1. **Nhân viên:** mở **Trung tâm OneBee** → thẻ **Làm việc từ xa** → **Xin làm việc từ xa**. Trình duyệt mở Sổ điều hành với tên máy
   điền sẵn; đăng nhập bằng tài khoản của mình, ghi lý do ngắn, bấm **Gửi yêu cầu**.
2. **Quản lý:** mở **Sổ điều hành → khu [M] Máy trạm** → mục **Quản lý làm việc từ xa → Máy đang xin làm việc từ xa**. Chọn thời hạn
   (**7, 14 hoặc 30 ngày**, mặc định 14) rồi bấm **Duyệt**. Box tự gửi cấu hình xuống máy qua mạng văn phòng.
3. **Thử nhanh:** tắt wifi văn phòng, phát 4G từ điện thoại, mở **Trung tâm OneBee → Làm việc từ xa**. Trạng thái chuyển thành
   *"Đang làm việc từ xa — còn 14 ngày"*; ba nút **Thư mục phòng ban**, **Sổ điều hành**, **Trợ lý AI** mở bình thường.
   Lần đầu vừa ra ngoài có thể phải chờ khoảng 8 giây.

## 2. Máy đã ra ngoài văn phòng rồi mới xin

Box không gửi được cấu hình xuống máy đang ở ngoài, nên dùng mã kích hoạt:
1. Nhân viên xin như mục 1 (hoặc gọi báo quản lý). Quản lý bấm **Duyệt**.
2. Khung **Mã kích hoạt từ xa** trên Sổ điều hành hiện **mã kích hoạt** và **địa chỉ Box từ xa** (dùng một lần, hạn 10 phút).
   Quản lý gửi hai thông tin này cho nhân viên.
3. Nhân viên mở **Trung tâm OneBee → Làm việc từ xa → Kích hoạt bằng mã**, dán mã và địa chỉ, bấm **Kích hoạt**.
   Không cần mật khẩu quản trị máy.
4. Khi máy đã nối, quản lý bấm **Duyệt** thêm một lần để Box mở quyền cho máy.

Khung mã kích hoạt báo "chưa cấu hình": Box chưa bật tự động hóa NetBird, báo kỹ thuật OneBee.

## 3. Trong và sau chuyến đi

- **Gia hạn hoặc khóa giữa chừng:** trên khu **[M] Máy trạm**, ở dòng máy đang công tác, bấm **Gia hạn** (chọn lại 7, 14, 30 ngày) hoặc
  **Khóa từ xa ngay**. Khóa thì cắt kết nối đang mở trong vài giây.
- **Về văn phòng:** cắm mạng hoặc vào wifi văn phòng, máy tự chuyển về đường trong văn phòng (tối đa 5 phút). Quản lý bấm
  **Khóa từ xa ngay**, hoặc để lượt duyệt tự hết hạn.
- **Hết hạn giữa chuyến đi:** nhân viên xin lại; quản lý duyệt lại, hoặc gửi mã kích hoạt như mục 2.

## 4. Mất máy đang đi công tác

Làm ngay, theo thứ tự:
1. **Quản trị đơn vị → Máy trạm** → **Thu hồi** máy đó, gõ lại đúng tên máy, bấm **Thu hồi hẳn**. Box đóng quyền, cắt kết nối, khóa sao lưu
   và Trợ lý AI của máy.
2. **Quản trị đơn vị → Người dùng** → **Xóa** tài khoản của người dùng máy đó nếu cần, hoặc **Cấp lại mật khẩu** cho họ.
3. **Quản trị đơn vị → Phòng ban** → **Đổi mật khẩu thư mục** của phòng máy đó từng thuộc.
4. Báo kỹ thuật OneBee đổi mật khẩu thư mục chung của đơn vị.

## 5. Cần biết

- Máy đang ở ngoài văn phòng không nhận cập nhật đẩy từ Box; về văn phòng sẽ nhận.
- Kỹ thuật không xem màn hình giúp được khi máy đang đi công tác (máy chặn mọi kết nối đi vào để an toàn ở mạng công cộng).
- Nên bật mã hóa ổ đĩa cho mọi laptop mang ra ngoài, nhờ kỹ thuật làm.
- Sao lưu 12:00 chạy cả khi đang dùng 4G nên tốn dung lượng di động; muốn tiết kiệm thì dùng wifi trước giờ đó.

| Gặp | Làm |
|---|---|
| Trung tâm OneBee báo *"Chưa bật làm việc từ xa"* khi ở ngoài | Kiểm quản lý đã duyệt chưa; mở **Kiểm tra máy → Kiểm tra ngay**; vẫn không được thì **Báo cần hỗ trợ** |
| Lần đầu mở trang hoặc thư mục chậm khoảng 8 giây | Bình thường ở lần nối đầu, các lần sau nhanh |
| Quản lý bấm **Duyệt** báo không thấy máy | Máy đang tắt hoặc đã ra ngoài: dùng mã kích hoạt (mục 2) |
