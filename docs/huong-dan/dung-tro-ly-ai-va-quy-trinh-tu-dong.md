<!-- doi-tuong: dung-hang-ngay -->
# Dùng Trợ lý AI và các quy trình tự động của OneBee Box

Dành cho nhân viên và quản lý: mọi việc dưới đây bấm chuột, không gõ lệnh.
Kỹ thuật viên (khóa, kho tri thức, trình soạn luồng, lệnh trên Box) đọc [ky-thuat-tro-ly-ai-va-quy-trinh.md](ky-thuat-tro-ly-ai-va-quy-trinh.md).

## 1. Hỏi Trợ lý AI

Trợ lý trả lời bằng tiếng Việt và chạy ngay trên Box của đơn vị: câu hỏi không gửi ra Internet. Trợ lý biết Nghị định 30/2020/NĐ-CP
về thể thức văn bản, Luật Hợp tác xã 2023 và các mẫu văn bản thường dùng.

1. Bấm **Trợ lý AI** trong Trung tâm OneBee (hoặc menu Bắt đầu → **Trợ lý AI OneBee**).
2. Trình duyệt mở **Sổ điều hành** ở khu **[I] Trợ lý AI**. Trang hỏi tài khoản thì đăng nhập bằng tài khoản của mình.
3. Gõ câu hỏi, hoặc nhờ soạn văn bản ("Soạn thông báo họp HTX lúc 8 giờ sáng thứ Hai"), bấm **Hỏi Trợ lý**.
4. Chờ câu trả lời, có thể mất vài phút. Chỗ còn thiếu thông tin được để [trong ngoặc vuông] cho bạn điền.

![Khu Trợ lý AI của Sổ điều hành, mở thẳng từ nút Trợ lý AI](anh/22-tro-ly-ai-tren-web.png)

Quản lý có thêm nút **Nhờ Trợ lý tóm tắt tuần này**: Trợ lý tóm tắt số liệu tổng hợp của tuần (số đơn, số yêu cầu hỗ trợ), không có tên
người hay nội dung đơn.

**AI có thể sai.** Luôn đọc lại số liệu, tên, ngày tháng và nguồn tham khảo ở cuối câu trả lời. Không dán mật khẩu, số tài khoản ngân hàng
vào câu hỏi. Mỗi người chỉ xem được lịch sử hỏi của chính mình.

Trang Box báo lỗi chứng chỉ (cảnh báo "kết nối không an toàn") ở địa chỉ của Box: **không bấm "tiếp tục"**, báo kỹ thuật OneBee ngay.

## 2. Những việc Box tự làm

| Quy trình | Chạy khi | Kết quả |
|---|---|---|
| Báo cáo sao lưu | Sau mỗi lần sao lưu lúc 23:00 | Email ĐẠT/LỖI kèm tình trạng từng máy trạm (sao lưu, cập nhật, ổ đĩa, mất liên lạc) |
| Nhắc hạn nộp báo cáo, thuế | 7:30 hằng ngày | Email khi còn 7, 3, 1 ngày và đúng ngày hạn |
| Nhập đơn hàng | Nhân viên gửi đơn ở khu **[H] Bàn làm việc** | Đơn chờ quản lý duyệt ở khu **[P]** |
| Tổng hợp đơn hàng | 17:00 hằng ngày | Email số đơn, tổng tiền, theo mặt hàng |
| Báo cần hỗ trợ | Nhân viên bấm **Báo cần hỗ trợ** (Trung tâm OneBee hoặc khu [H]) | Ghi sổ hỗ trợ và gửi email cho kỹ thuật (GẤP ghi ở tiêu đề) |
| Khảo sát hài lòng | Nhân viên điền ở khu [H] (ẩn danh) | Điểm trung bình theo tuần ở khu **[D] Bảng điều hành** |
| Nhận tình trạng máy trạm | Máy trạm tự gửi mỗi giờ | Hiện ở **Quản trị đơn vị → Máy trạm** và trong email báo cáo 23:00 |

![Biểu mẫu Báo cần hỗ trợ](anh/05-bieu-mau-bao-can-ho-tro.png)

**Lịch nhắc hạn** mặc định là bản mẫu theo Luật Quản lý thuế và Luật BHXH 2024. **Kế toán kiểm lại theo quy định hiện hành** và nhờ kỹ thuật
sửa lịch nếu đơn vị khai khác. Hạn rơi vào ngày nghỉ thì email vẫn nhắc theo ngày trên lịch, không tự lùi.

## 3. Cài email nhận báo cáo (quản lý, làm 1 lần)

1. Mở **Sổ điều hành → Quản trị đơn vị** → thẻ **Thông báo** → mục **Email báo cáo**.
2. Điền **Máy chủ gửi thư**, **Cổng**, **Tài khoản** (địa chỉ email gửi), **Mật khẩu**, **Gửi tới** (tối đa 5 địa chỉ, ngăn bằng dấu phẩy).
   Gmail hoặc Google Workspace: máy chủ smtp.gmail.com, cổng 587, mật khẩu là **mật khẩu ứng dụng** tạo trong tài khoản Google
   (không dùng mật khẩu đăng nhập Gmail).
3. Bấm **Lưu**, rồi **Gửi thư thử**. Mở hộp thư nhận, xem cả mục Spam.

Nhận cảnh báo qua Telegram: [cai-dat-thong-bao-telegram.md](cai-dat-thong-bao-telegram.md).

## 4. Cần biết

- Email đi qua máy chủ thư của đơn vị (ra Internet) và **có dữ liệu kinh doanh** (tên khách, số lượng, số tiền trong email tổng hợp đơn hàng).
  Box không gửi văn bản hay câu hỏi Trợ lý AI qua email.
- Tốc độ trả lời của Trợ lý trên máy Box thật chưa đo; trên máy ảo thử nghiệm mất vài phút mỗi câu.
