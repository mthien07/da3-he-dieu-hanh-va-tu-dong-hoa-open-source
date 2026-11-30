<!-- doi-tuong: dung-hang-ngay -->
# Trang Quản trị đơn vị: làm từng việc

Dành cho **quản lý đơn vị**. Mọi việc quản trị thường ngày (người dùng, phòng ban, máy trạm, sao lưu, thông báo) làm bằng chuột trên web,
không cần nhờ kỹ thuật gõ lệnh. Kỹ thuật viên vẫn dùng lệnh cho việc cài đặt và sự cố nặng (xem
[huong-dan-cai-dat-tu-a-den-z.md](huong-dan-cai-dat-tu-a-den-z.md)).

## Mở trang

1. Trên một máy trạm đã nối Box, mở **Sổ điều hành** (Trung tâm OneBee → **Làm việc từ xa** → **Sổ điều hành**, hoặc dấu trang trong trình duyệt).
2. Đăng nhập bằng tài khoản **quản lý**: mật khẩu, rồi mã 6 số trên ứng dụng điện thoại.
3. Bấm **Quản trị đơn vị** ở góc trên bên phải. Nút này chỉ hiện với tài khoản quản lý và kỹ thuật.

Trang có sáu thẻ: **Người dùng**, **Phòng ban**, **Máy trạm**, **Sao lưu**, **Thông báo**, **Nhật ký**. Trước mỗi việc, Box kiểm lại phiên
đăng nhập của bạn; phiên hết hạn thì trang báo, bạn đăng nhập lại rồi bấm lại.

## Người dùng

![Thẻ Người dùng của trang Quản trị đơn vị](anh/17-quan-tri-nguoi-dung.png)

**Thêm nhân viên, thủ kho, kế toán**
1. Thẻ **Người dùng** → mục **Thêm người**.
2. Gõ **tên đăng nhập**: chữ thường không dấu, số, dấu gạch, ví dụ lan, ke-toan-2.
3. Chọn **Nhóm**: Nhân viên, Thủ kho hoặc Kế toán.
4. Bấm **Tạo tài khoản**. **Mật khẩu tạm chỉ hiện một lần**: ghi lại, đưa tận tay người đó (không gửi qua Zalo, email), rồi bấm
   **Đã ghi lại, xóa khỏi màn hình**.

Tài khoản quản lý và kỹ thuật do kỹ thuật OneBee tạo.

**Nhân viên quên mật khẩu**
1. Ở dòng của người đó, bấm **Cấp lại mật khẩu** → **Cấp lại ngay**.
2. Mật khẩu mới hiện một lần; mật khẩu cũ hết dùng ngay. Đưa tận tay như trên.

**Ai đó bị hỏi mã xác minh** (thủ kho, kế toán gắn ứng dụng mã lần đầu; nhân viên đổi mật khẩu)
1. Người đó bấm gửi mã trên trang đăng nhập hoặc trang đổi mật khẩu.
2. Bạn bấm **Xem mã xác minh mới nhất** (mục **Mã xác minh hai lớp**).
3. Đọc mã cho **đúng người đó**, qua điện thoại hoặc trực tiếp.

**Nhân viên nghỉ việc**
1. Ở dòng của người đó, bấm **Xóa**.
2. **Gõ lại đúng tên đăng nhập** để xác nhận, bấm **Xóa hẳn**. Người đó mất quyền vào Box ngay.

## Phòng ban

![Thẻ Phòng ban: bảng phòng, máy chưa thuộc phòng nào, mục Thêm phòng](anh/18-quan-tri-phong-ban.png)

**Tạo phòng**
1. Thẻ **Phòng ban** → mục **Thêm phòng**.
2. **Mã phòng**: chữ thường không dấu, ví dụ ke-toan. Không đổi được sau khi tạo.
3. **Tên phòng**: ví dụ "Phòng Kế toán".
4. Tích **phần mềm của phòng** (danh sách kỹ thuật OneBee đã duyệt sẵn), bấm **Lưu phòng**.

**Sửa tên hoặc phần mềm:** bấm **Sửa** ở cột **Thao tác**, sửa, bấm **Lưu phòng**. Bấm **Làm phòng mới** để quay về tạo phòng mới.

**Chuyển máy sang phòng khác:** ở cột **Máy trong phòng**, chọn phòng mới, bấm **Chuyển**. Máy chưa thuộc phòng nào nằm ở bảng
**Máy chưa thuộc phòng nào**: chọn phòng, bấm **Đưa vào**.

**Đổi mật khẩu thư mục phòng** (sau khi một máy của phòng bị mất, thu hồi hoặc chuyển đi)
1. Ở dòng phòng, bấm **Đổi mật khẩu thư mục**.
2. Bấm **Đổi ngay**. Box tự gửi mật khẩu mới xuống các máy còn lại trong phòng; máy đang tắt thì khi bật lên bấm **Đẩy lại cấu hình** (thẻ **Máy trạm**).

Chi tiết về phòng ban và duyệt máy mới: [phong-ban-va-may-xin-vao.md](phong-ban-va-may-xin-vao.md).

## Máy trạm

![Thẻ Máy trạm: tình trạng từng máy và các nút Cập nhật, Đẩy lại cấu hình, Thu hồi](anh/19-quan-tri-may-tram.png)

Bảng ghi từng máy: **Ổn**, hoặc **Cần xử lý** kèm lý do (→). Bấm **Tải lại** để xem tình trạng mới nhất.
- **Cập nhật phần mềm mọi máy**, hoặc **Cập nhật** ở dòng từng máy: cập nhật ngay, ví dụ khi có bản vá khẩn.
- **Đẩy lại cấu hình**: máy báo cấu hình lỗi, hoặc vừa đổi mật khẩu thư mục phòng khi máy đang tắt.
- **Thu hồi** (mất máy, máy hỏng bỏ đi): gõ lại đúng tên máy, bấm **Thu hồi hẳn**. Máy mất quyền sao lưu, Trợ lý AI, làm việc từ xa ngay.
  Sau đó đổi mật khẩu thư mục của phòng máy đó.

Duyệt máy mới xin vào và máy đi công tác không ở đây mà ở **Sổ điều hành → khu [M] Máy trạm**. Chi tiết: [quan-ly-may-tram.md](quan-ly-may-tram.md),
[may-tram-di-cong-tac.md](may-tram-di-cong-tac.md).

## Sao lưu

- **Sao lưu ngay**: trước khi thay đổi lớn (xóa nhiều tài khoản, chuyển phòng hàng loạt). Box vẫn tự sao lưu lúc 23:00 hằng ngày.
- **Lấy lại thư mục phòng**: ai đó lỡ xóa tài liệu trong thư mục phòng. Chọn phòng, bấm **Lấy lại thư mục phòng**. Bản sao lưu gần nhất được
  chép vào thư mục **khoi-phuc-<ngày-giờ>** ngay trong thư mục phòng; người trong phòng tự chép lại tệp cần dùng.

Nhân viên lỡ xóa tệp trong thư mục cá nhân thì tự lấy lại ở **Trung tâm OneBee → Lấy lại tệp**, không cần quản lý.

## Thông báo

![Thẻ Thông báo: Email báo cáo và Tin nhắn Telegram](anh/20-quan-tri-thong-bao.png)

**Email báo cáo**
1. Mục **Email báo cáo**: điền **Máy chủ gửi thư**, **Cổng**, **Tài khoản**, **Mật khẩu**, **Gửi tới** (tối đa 5 địa chỉ).
   Gmail: máy chủ smtp.gmail.com, cổng 587, mật khẩu là **mật khẩu ứng dụng** của tài khoản Google.
2. Bấm **Lưu**, rồi **Gửi thư thử**. Xem hộp thư, cả mục Spam.

Ô mật khẩu để trống khi bấm **Lưu** thì Box giữ mật khẩu cũ.

**Tin nhắn Telegram:** mục **Tin nhắn Telegram**, dán **Bot Token** và **Chat ID** → **Lưu** → **Gửi tin thử**. Cách tạo bot và lấy
Chat ID: [cai-dat-thong-bao-telegram.md](cai-dat-thong-bao-telegram.md).

## Nhật ký

Thẻ **Nhật ký** ghi ai đã làm gì trên trang này, lúc nào (200 việc gần nhất). Mật khẩu không bao giờ được ghi. Dùng để kiểm tra khi có
thay đổi lạ, ví dụ một tài khoản bị xóa mà không ai nhớ.

## Khi trang báo lỗi

| Trang báo | Làm |
|---|---|
| Phiên đăng nhập hết hạn hoặc không hợp lệ | Tải lại trang, đăng nhập lại, bấm lại việc vừa làm |
| Box đang bận hoặc đang tổng hợp | Chờ ít giây rồi bấm **Tải lại** |
| Lỗi khác, làm lại vẫn lỗi | **Trung tâm OneBee → Cần giúp đỡ → Báo cần hỗ trợ**, ghi nguyên văn lời báo |
