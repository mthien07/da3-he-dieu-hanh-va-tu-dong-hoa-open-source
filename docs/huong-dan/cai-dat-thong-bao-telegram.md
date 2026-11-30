<!-- doi-tuong: dung-hang-ngay -->
# Nhận cảnh báo của OneBee Box qua Telegram

OneBee Box gửi cảnh báo tức thời (sao lưu hoàn tất, ổ cứng gần đầy, mất nguồn, quá nhiệt, sự cố mạng) vào Telegram của quản lý
hoặc nhóm kỹ thuật, miễn phí. Quản lý tự cài trên trang **Quản trị đơn vị**, không cần gõ lệnh.

---

## 1. Tạo bot Telegram (2 phút)

1. Mở Telegram trên điện thoại hoặc máy tính, tìm **@BotFather** (có tích xanh).
2. Bấm **Start**, rồi gửi tin **/newbot**.
3. Đặt tên hiển thị cho bot, ví dụ *OneBee Box Long An*.
4. Đặt tên người dùng cho bot, kết thúc bằng chữ *bot*, ví dụ *OneBeeLongAn_bot*.
5. BotFather gửi lại **Bot Token**, một chuỗi dài dạng *7123456789:AAHxyz…*. **Giữ bí mật chuỗi này.**

---

## 2. Lấy Chat ID nhận thông báo

**Nhận tin cá nhân:**
1. Tìm bot vừa tạo, bấm **Start** để mở cuộc trò chuyện với bot.
2. Tìm **@userinfobot**, bấm **Start**: bot trả về số **Id** của bạn (ví dụ 123456789). Đó là Chat ID.

**Nhận tin vào nhóm quản trị của đơn vị:**
1. Tạo nhóm chat trên Telegram và thêm bot vừa tạo vào nhóm.
2. Thêm **@RawDataBot** vào nhóm để xem số *chat.id* của nhóm (thường bắt đầu bằng dấu trừ, ví dụ -1001987654321).
   Lấy xong thì xóa @RawDataBot khỏi nhóm.

---

## 3. Lưu vào OneBee Box

1. Trên máy đã nối Box, mở **Sổ điều hành**, đăng nhập bằng tài khoản quản lý.
2. Bấm **Quản trị đơn vị** ở góc trên bên phải → thẻ **Thông báo** → mục **Tin nhắn Telegram**.
3. Dán **Bot Token** và **Chat ID**, bấm **Lưu**.
4. Bấm **Gửi tin thử**. Telegram của bạn nhận được tin: *OneBee Box: tin thử lúc 15:30 22/10/2026 — cảnh báo sẽ gửi về đây.*

Không thấy tin: kiểm lại Chat ID, và chắc rằng bạn đã bấm **Start** với bot (hoặc bot đã ở trong nhóm).

Đổi bot hoặc đổi nhóm nhận tin: làm lại bước 3. Ô **Bot Token** để trống thì Box giữ token cũ, chỉ đổi Chat ID.

Kỹ thuật viên cần gửi cảnh báo thử từ dòng lệnh: xem [ky-thuat-tro-ly-ai-va-quy-trinh.md](ky-thuat-tro-ly-ai-va-quy-trinh.md).
