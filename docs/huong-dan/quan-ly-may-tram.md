<!-- doi-tuong: dung-hang-ngay -->
# Quản lý máy trạm trên trang Quản trị đơn vị

Dành cho quản lý: xem máy nào ổn, máy nào cần xử lý, cập nhật phần mềm, thu hồi máy mất hoặc hỏng. Mọi việc bấm chuột trên web.
Kỹ thuật viên (lệnh trên Box, SSH, xoay khóa) đọc [ky-thuat-may-tram.md](ky-thuat-may-tram.md).

Mở **Sổ điều hành**, đăng nhập bằng tài khoản quản lý → **Quản trị đơn vị** ở góc trên bên phải → thẻ **Máy trạm**.

## 1. Xem tình trạng các máy

Mỗi dòng là một máy: tên máy, phòng, tình trạng và các nút thao tác.
- **Ổn**: máy sao lưu đều, có báo tình trạng, ổ còn trống, đã cập nhật.
- **Cần xử lý**: kèm từng lý do bắt đầu bằng →, ví dụ "→ chưa từng sao lưu lên Box".

Box báo **Cần xử lý** khi máy: quá 3 ngày chưa sao lưu · quá 2 ngày không liên lạc · ổ hệ thống còn dưới 10% · có bản vá bảo mật chưa cài
(hoặc từ 30 gói chờ cập nhật) · cần khởi động lại · bản OneBee OS quá cũ (nhờ kỹ thuật nâng; nút Cập nhật không nâng bản OneBee OS). Bảng này cũng có trong **email báo cáo sao lưu 23:00 hằng ngày**
(cài email: thẻ **Thông báo**).

Máy trạm tự gửi tình trạng mỗi giờ: tên, phiên bản, số gói chờ cập nhật, ổ còn trống, lần sao lưu cuối. **Không gửi** tên tệp, nội dung
tệp hay lịch sử dùng máy. Máy mới hiện trên bảng sau khoảng 5–10 phút.

## 2. Việc thường làm

| Việc | Cách làm |
|---|---|
| Cập nhật phần mềm ngay (có bản vá khẩn) | **Cập nhật phần mềm mọi máy**, hoặc **Cập nhật** ở dòng từng máy. Máy vẫn tự cập nhật hằng ngày; nút này để làm ngay |
| Máy báo cấu hình lỗi, vừa đổi mật khẩu phòng | **Đẩy lại cấu hình** ở dòng máy đó |
| Mất máy, máy hỏng bỏ đi, nghi bị giả mạo | **Thu hồi**, **gõ lại đúng tên máy**, bấm **Thu hồi hẳn**. Máy mất quyền sao lưu, Trợ lý AI và làm việc từ xa ngay. Bản sao lưu cũ của máy vẫn được giữ |
| Sau khi thu hồi máy của một phòng | Thẻ **Phòng ban** → **Đổi mật khẩu thư mục** của phòng đó → **Đổi ngay** |
| Duyệt máy mới xin vào Box | Không ở trang này: **Sổ điều hành → khu [M] Máy trạm** ([phong-ban-va-may-xin-vao.md](phong-ban-va-may-xin-vao.md)) |

Máy tắt hoặc mất mạng thì Box báo "không vào được" máy đó, các máy khác vẫn làm tiếp. Bật máy lên rồi bấm lại.

**Nâng cấp OneBee theo thứ tự: Box trước, máy trạm sau.** Đây là việc của kỹ thuật.

## 3. Kỹ thuật xem màn hình giúp nhân viên (nhân viên phải đồng ý)

1. Nhân viên mở **Trung tâm OneBee → Cần giúp đỡ → Cho phép kỹ thuật xem màn hình**. Hộp thoại hiện **địa chỉ** và **mã 8 số**: đọc cho kỹ thuật.
2. Khi kỹ thuật kết nối, máy hỏi **"Máy … xin xem và điều khiển màn hình. Cho phép?"** → nhân viên bấm **Cho phép**.
3. Xong việc, nhân viên bấm **Dừng hỗ trợ** (hoặc kỹ thuật tự đóng). Mã hết hiệu lực ngay.

**Chỉ bấm khi chính mình vừa gọi kỹ thuật OneBee.** Ai đó tự gọi tới xin mã thì không đưa.

## 4. Nhân viên tự kiểm tra máy

Nhân viên báo "không vào được Trợ lý AI" hay "không mở được thư mục chung": hướng dẫn họ mở **Trung tâm OneBee → Kiểm tra máy → Kiểm tra ngay**.
Mỗi mục có dấu ổn, dấu cảnh báo hoặc dấu lỗi, kèm gợi ý (→). Làm theo gợi ý; mọi máy trong văn phòng cùng lỗi thì nhiều khả năng
Box hoặc mạng có vấn đề, báo kỹ thuật OneBee. Chưa hết lỗi: **Cần giúp đỡ → Báo cần hỗ trợ**, ghi kèm kết quả kiểm tra.
