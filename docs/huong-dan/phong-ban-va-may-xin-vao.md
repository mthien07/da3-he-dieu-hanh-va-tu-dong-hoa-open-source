<!-- doi-tuong: dung-hang-ngay -->
# Phòng ban và máy trạm xin vào Box

Mỗi phòng ban có **thư mục riêng** trên Box và **danh sách phần mềm riêng**. Máy của phòng nào chỉ vào được thư mục của phòng đó, và
không thấy thư mục của phòng khác. Máy trạm mới không cần chép cấu hình bằng tay: kỹ thuật cho máy **xin vào** Box, quản lý **so mã và bấm
Duyệt trên web**, máy tự nhận cấu hình rồi tự cài.

Tài liệu này cho quản lý, mọi việc bấm chuột. Kỹ thuật viên (lệnh xin vào trên máy mới, lệnh trên Box, xóa phòng) đọc
[ky-thuat-phong-ban-va-may-xin-vao.md](ky-thuat-phong-ban-va-may-xin-vao.md).

```mermaid
flowchart LR
  A[Kỹ thuật cho máy mới xin vào] -->|tìm Box trong mạng văn phòng| B[Box nhận yêu cầu]
  B --> C[Hai bên hiện cùng mã 6 số]
  C --> D[Quản lý so mã, chọn phòng, bấm Duyệt trên Sổ điều hành]
  D --> E[Box cấp khóa, mã hóa cấu hình gửi riêng cho máy đó]
  E --> F[Máy tự cài: sao lưu, Trợ lý AI, thư mục phòng, phần mềm của phòng]
```

Mọi việc dưới đây làm trên **Sổ điều hành** (đăng nhập bằng tài khoản quản lý). Trang **Quản trị đơn vị** mở bằng nút ở góc trên bên phải.

## 1. Tạo phòng ban

**Quản trị đơn vị → Phòng ban** → mục **Thêm phòng**:
1. **Mã phòng**: chữ thường không dấu, bắt đầu bằng chữ, ví dụ ke-toan, kho. **Không đổi được sau khi tạo.**
2. **Tên phòng**: tên hiển thị, ví dụ "Phòng Kế toán".
3. **Phần mềm của phòng**: tích trong danh sách kỹ thuật OneBee đã duyệt sẵn.
4. Bấm **Lưu phòng**.

Đổi tên hoặc phần mềm của phòng đã có: bấm **Sửa** ở cột **Thao tác**, sửa rồi **Lưu phòng**. Các máy của phòng nhận thay đổi ở lần đồng bộ
kế tiếp; muốn nhận ngay thì vào thẻ **Máy trạm**, bấm **Đẩy lại cấu hình** ở từng máy của phòng.

Đơn vị nhỏ không chia phòng: vẫn tạo một phòng (ví dụ van-phong) để các máy dùng chung thư mục phòng. Thư mục chung của cả đơn vị vẫn có
cho mọi người như trước.

## 2. Duyệt máy trạm mới xin vào

Kỹ thuật cài Linux Mint và cho máy xin vào Box. Màn hình máy trạm hiện **mã đối chiếu 6 số** rồi chờ. Quản lý làm tiếp:
1. Mở **Sổ điều hành → khu [M] Máy trạm**. Danh sách tự làm mới mỗi 10 giây.
2. **So mã 6 số** trên web với mã trên màn hình máy trạm. **Khác mã thì bấm Từ chối và báo kỹ thuật**: có máy lạ trong mạng.
3. Trùng mã: gõ mã vào ô **Mã trên máy trạm**, chọn phòng, bấm **Duyệt**. Mã gõ sai thì Box không duyệt.
   Từ chối thì phải ghi lý do; máy trạm sẽ thấy lý do đó.
4. Kỹ thuật gõ lại mã 6 số trên máy trạm. Máy nhận cấu hình rồi tự cài, vài phút đến vài chục phút.

Yêu cầu chưa duyệt quá 24 giờ thì Box tự xóa; kỹ thuật cho máy xin lại. Mỗi lúc tối đa 20 yêu cầu đang chờ; mỗi 24 giờ duyệt tối đa 10 máy.
Mỗi lần cấp máy, Box gửi cảnh báo (Telegram, email) nêu tên máy, phòng và người duyệt.

## 3. Máy trạm sau khi vào phòng

- Thư mục của phòng có lối tắt **"Thư mục phòng: <tên phòng>"** trong menu. Thư mục tự mở khi bấm vào, tự đóng sau 10 phút không dùng.
  Mọi tài khoản trên máy đó dùng được thư mục phòng: máy thuộc phòng nào thì người ngồi máy đó làm việc của phòng đó.
- Phần mềm của phòng được cài sẵn. Gỡ phòng khỏi máy không gỡ phần mềm đã cài.
- Máy vẫn tự sao lưu thư mục cá nhân lúc 12:00 hằng ngày như cũ.

## 4. Chuyển máy sang phòng khác

**Quản trị đơn vị → Phòng ban**:
- Máy đang ở một phòng: ở cột **Máy trong phòng**, chọn phòng mới rồi bấm **Chuyển**.
- Máy chưa thuộc phòng nào nằm ở bảng **Máy chưa thuộc phòng nào**: chọn phòng, bấm **Đưa vào**.

Chuyển xong thì **Đổi mật khẩu thư mục** của phòng cũ (mục 6), vì máy đó vẫn biết mật khẩu cũ.

Xóa hẳn một phòng là việc của kỹ thuật; dữ liệu của phòng không bị xóa mà được cất lại.

## 5. Lấy lại thư mục của một phòng

Lúc 23:00 hằng ngày, Box chụp **mỗi phòng một bản riêng**. Ai đó lỡ xóa hay sửa hỏng tài liệu trong thư mục phòng:
1. **Quản trị đơn vị → Sao lưu** → mục **Lấy lại thư mục phòng**.
2. Chọn phòng, bấm **Lấy lại thư mục phòng**.
3. Bản sao lưu gần nhất được chép vào thư mục **khoi-phuc-<ngày-giờ>** ngay trong thư mục của phòng. Người trong phòng tự chép lại tệp cần dùng;
   không tệp nào đang dùng bị ghi đè, phòng khác không bị đụng tới.

## 6. Khi mất máy hoặc chuyển máy đi

1. **Quản trị đơn vị → Máy trạm** → **Thu hồi** máy đó, gõ lại đúng tên máy, bấm **Thu hồi hẳn**.
2. **Quản trị đơn vị → Phòng ban** → **Đổi mật khẩu thư mục** của phòng máy đó từng thuộc → **Đổi ngay**.
   Box tự gửi mật khẩu mới xuống các máy còn lại trong phòng. Máy đang tắt lúc đó: bật lên rồi bấm **Đẩy lại cấu hình** ở thẻ **Máy trạm**.

## An toàn

- Box **không cấp gì** cho máy xin vào cho tới khi người thuộc nhóm quản lý hoặc kỹ thuật bấm Duyệt.
- Mã 6 số chống máy giả làm Box (hoặc giả làm máy trạm) trong mạng văn phòng: máy giả không thể làm hai bên ra cùng mã.
- Cấu hình gửi xuống máy (mật khẩu sao lưu, mật khẩu thư mục phòng) được Box ký và mã hóa riêng cho đúng máy đã xin.
