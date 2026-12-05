<!-- doi-tuong: ky-thuat -->
# Hướng dẫn cài OneBee OS Desktop

> Tài liệu kỹ thuật. Nhân viên dùng máy hằng ngày theo [dao-tao-buoi-1-3.md](dao-tao-buoi-1-3.md) và [to-phim-tat.md](to-phim-tat.md).

Dành cho kỹ thuật viên OneBee. Thời gian: phụ thuộc tốc độ mạng (tải LibreOffice tiếng Việt, font, bộ gõ).

## 1. Chuẩn bị
- Máy tính **64-bit**. Máy 32-bit không cài được Linux Mint 22.
- Sao lưu dữ liệu trên máy trước khi cài lại hệ điều hành.
- USB ≥ 8 GB, file cài Linux Mint 22.3 Cinnamon tải từ trang chính thức linuxmint.com (kiểm tra mã SHA256 theo hướng dẫn trên trang).

## 2. Cài Linux Mint
Cài bình thường theo trình cài của Mint. Khi được hỏi, chọn ngôn ngữ Tiếng Việt, múi giờ Hồ Chí Minh.
Có mạng Internet khi cài OneBee (bước 3).

## 3. Chạy bộ cài OneBee
**Cách khuyến nghị: tải bản phát hành.** Dán khối lệnh ở mục *Cài đặt* của [README](../../README.md) vào Terminal (Ctrl + Alt + T):
khối lệnh tải bản mới nhất, kiểm SHA256 (sai là dừng), giải nén rồi chạy bộ cài. Từng bước có giải thích: mục 3.1 của
[huong-dan-cai-dat-tu-a-den-z.md](huong-dan-cai-dat-tu-a-den-z.md).

**Cách cho người phát triển** (mã mới nhất, chưa phát hành):
```bash
sudo apt install -y git
git clone https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source.git onebee
cd onebee
sudo ./desktop/onebee-install.sh
```
Kết thúc thấy dòng `[OneBee] Hoàn tất.` → **khởi động lại máy**. Nhật ký cài đặt nằm ở `/var/log/onebee/`.
Mạng chập chờn làm bộ cài dừng (`fatal … connection timed out`): chạy lại đúng lệnh cuối, bộ cài làm tiếp.

**Đơn vị có OneBee Box:** thay lệnh cuối bằng lệnh xin vào Box, ví dụ `sudo ./desktop/onebee-xin-vao --ten ketoan-01 --phong ke-toan`.
Máy hiện mã 6 số; quản lý so mã rồi bấm **Duyệt** ở **Sổ điều hành → khu [M] Máy trạm**; máy tự nhận cấu hình và tự chạy bộ cài như trên.
Xem [ky-thuat-phong-ban-va-may-xin-vao.md](ky-thuat-phong-ban-va-may-xin-vao.md).

**Nâng cấp máy đã cài lên bản mới:** nâng Box trước, rồi trên máy trạm tải bản mới như trên và chạy lại `sudo ./desktop/onebee-install.sh`.
Cấu hình đã nhận từ Box (`/etc/onebee/may-tram.env`) được giữ nguyên.

## 4. Sau khi cài, máy có gì
| Hạng mục | Kết quả |
|---|---|
| Ngôn ngữ | Hệ thống, Firefox, LibreOffice tiếng Việt; kiểm tra chính tả tiếng Việt |
| Gõ tiếng Việt | IBus + Bamboo (Telex mặc định). Đổi tiếng Việt/tiếng Anh: phím tắt của IBus (mặc định Super + Space). Ô mật khẩu không bị thêm dấu ở: màn hình đăng nhập, màn hình khóa, ô mật khẩu của ứng dụng GTK3 và trang web trong Firefox (chính sách Firefox `intl.ime.use_simple_context_on_password_field`). **Giới hạn đã biết:** hộp thoại **Yêu cầu Xác thực** (xin quyền quản trị) và cửa sổ dòng lệnh (`sudo`, `su`) vẫn nhận Telex — Bamboo không phân biệt ô mật khẩu, chưa có cấu hình tắt riêng. Cách làm: bấm **Super + Space** sang tiếng Anh (khay hệ thống hiện `en`) rồi mới gõ mật khẩu; ở hộp thoại Yêu cầu Xác thực có thể bấm biểu tượng con mắt để xem lại chữ đã gõ |
| Font | File Word/Excel dùng Arial, Times New Roman, Calibri: thay bằng font cùng kích thước (Liberation, Carlito) → giữ bố cục. Cambria → Noto Serif (font thay cùng kích thước Caladea thiếu chữ tiếng Việt), bố cục có thể lệch nhẹ |
| LibreOffice | Lưu mặc định .docx / .xlsx / .pptx, không hỏi lại mỗi lần lưu. Thanh công cụ dạng tab (Ribbon) như Word/Excel/PowerPoint; đổi lại ở Xem → Giao diện người dùng. Bộ biểu tượng Colibre (kiểu giống Microsoft Office); đổi ở Công cụ → Tùy chọn → LibreOffice → Xem |
| Giao diện | Hình nền OneBee (Cinnamon và màn hình đăng nhập LightDM). Thanh tác vụ ở đáy màn hình: nút **Bắt đầu** có logo OneBee bên trái (phím Super), ghim sẵn Nemo, Firefox, Writer, Calc, Impress, Trợ lý AI; khay hệ thống, đồng hồ hiện giờ và ngày/tháng/năm (`%H:%M  %d/%m/%Y`) + nút hiện màn hình nền bên phải. Nút thu nhỏ/phóng to/đóng ở góc phải cửa sổ. Rê chuột lên ứng dụng trên thanh tác vụ thấy ảnh thu nhỏ cửa sổ. Màn hình nền có Máy tính, Thùng rác, Thư mục cá nhân và (khi đã nối Box) lối tắt **Chia sẻ nội bộ (OneBee Box)** tới `smb://<IP Box>/chung`. Thư mục màu vàng (bộ biểu tượng Mint-Y-Sand). Nemo ẩn file ẩn, nhấp đúp để mở. Phím Win+E / D / L / R, Win+Shift+S (chụp vùng vào clipboard), Ctrl+Shift+Esc (Quản lý tác vụ) — xem [to-phim-tat.md](to-phim-tat.md) |
| Cập nhật | Tự động nâng cấp và dọn gói thừa (mintupdate) |
| Sao lưu | Khi có `/etc/onebee/may-tram.env` (nhận khi xin vào Box, hoặc chép tay từ `them-may` theo cách cũ): tự sao lưu `/home` lên Box 12:00 hằng ngày; nhân viên tự lấy lại tệp ở Trung tâm OneBee → Lấy lại tệp |
| Thư mục và phần mềm của phòng | Máy thuộc một phòng ban: thư mục riêng của phòng ở `/mnt/phongban` (lối tắt "Thư mục phòng" trong menu), phần mềm của phòng cài sẵn |
| Múi giờ | Asia/Ho_Chi_Minh |
| Trợ lý AI | Nút **Trợ lý AI** (Trung tâm OneBee, menu, thanh tác vụ) mở khu Trợ lý của Sổ điều hành trên Box (cần Box bật HTTPS). Lệnh `hoi <câu hỏi>` vẫn có cho kỹ thuật (khóa riêng: `hoi --dan-khoa`) |
| Quản lý từ Box | Báo tình trạng mỗi giờ; Box cập nhật máy qua SSH — xem [ky-thuat-may-tram.md](ky-thuat-may-tram.md) |
| Trung tâm OneBee | Tự mở ở lần đăng nhập đầu (mở lại: menu Bắt đầu → Trung tâm OneBee). Sáu thẻ: **Bắt đầu** (ô mở nhanh ứng dụng), **Làm việc từ xa** (xin đi công tác, kích hoạt bằng mã), **Lấy lại tệp** (nhân viên tự lấy lại tệp lỡ xóa từ bản sao lưu, không cần mật khẩu quản trị), **Phím tắt**, **Kiểm tra máy**, **Cần giúp đỡ** (báo hỗ trợ, **Đổi mật khẩu**, cho kỹ thuật xem màn hình) |
| Menu OneBee | "Trung tâm OneBee", "Trợ lý AI OneBee", "Báo cần hỗ trợ (OneBee)" (mở biểu mẫu trong Sổ điều hành), "Cho phép hỗ trợ từ xa (OneBee)" |
| Làm việc từ xa | Gói `netbird` cài sẵn ở trạng thái tắt; chỉ bật khi quản lý duyệt máy đi công tác — xem [may-tram-di-cong-tac.md](may-tram-di-cong-tac.md) |
| Trợ lý file Windows | Tự động bắt file `.exe` / `.msi` khi bấm đúp; gợi ý ứng dụng Linux tương đương (Zalo Web, Chromium, IBus Bamboo, PDF Viewer, VLC, hỗ trợ từ xa) hoặc hỗ trợ chạy WINE / máy ảo kế toán |

Ghi chú: các file mặc định của gói Mint (`/etc/xdg/autostart/mintwelcome.desktop`, `/etc/xdg/autostart/mintreport.desktop`, `/usr/share/cinnamon/applets/menu@cinnamon.org/settings-override.json`) được chuyển hướng sang tên `.distrib` bằng `dpkg-divert` để không bị ghi đè khi gói cập nhật; hoàn tác bằng `sudo dpkg-divert --local --rename --remove <đường dẫn>`.

## 5. Tùy chỉnh
Sửa `desktop/ansible/group_vars/all.yml` rồi chạy lại bộ cài (chạy lại nhiều lần an toàn), ví dụ:
- Dùng Unikey thay Bamboo: `onebee_input_method: unikey`
- Không đổi định dạng lưu mặc định của LibreOffice: `onebee_office_default_ms_formats: false`

## 6. Kiểm tra nhanh sau khi cài
```bash
sudo ./tests/desktop/verify-desktop-install.sh
```
Tất cả dòng phải là `PASS`.

## Giới hạn đã biết
- Bộ gõ, hình nền, phím tắt, biểu tượng màn hình nền, nút menu và ứng dụng ghim sẵn là **giá trị mặc định**: tài khoản đã tự chọn/đổi các mục này trước khi cài OneBee giữ lựa chọn cũ.
  Nên cài OneBee ngay sau khi cài Mint mới, trước khi người dùng tùy chỉnh.
- Không gỡ riêng Writer/Calc/Impress: cấu hình định dạng mặc định của LibreOffice cần đủ cả 3.
- Đã kiểm tự động trong container Linux Mint 22.3 (gồm gõ Telex thật qua IBus trong màn hình ảo, xem `tests/README.md`) và trên máy ảo
  VMware Linux Mint 22.3 (phiên Cinnamon thật: màn hình khởi động, đăng nhập, Trung tâm OneBee, nút Trợ lý AI, lấy lại tệp). Đã thử trên
  máy Linux Mint thật (12/2026). Nút Bắt đầu dùng logo OneBee (biểu tượng `onebee-logo`); người dùng đã tự chọn biểu tượng menu riêng thì giữ lựa chọn của họ.
- Ctrl+Shift+Esc là phím tùy chỉnh đặt làm mặc định qua CSDL dconf hệ thống (`/etc/dconf/db/local.d/50-onebee-phim-tat`): người dùng tự thêm phím tùy chỉnh trong Cài đặt vẫn giữ được phím này; xóa đi thì không tự thêm lại.
- Lối tắt Chia sẻ nội bộ chỉ đặt một lần cho mỗi tài khoản (lúc đăng nhập); người dùng xóa thì không đặt lại; Box đổi IP thì lối tắt tự cập nhật.
- Win+L khóa màn hình nên phím Super+L mặc định của Cinnamon (bảng gỡ lỗi Looking Glass cho lập trình viên) bị gỡ; kỹ thuật vẫn mở bằng Alt+F2 → gõ `lg`.
- File Office có macro VBA hoặc bố cục phức tạp có thể hiển thị lệch — giữ bản gốc.
- Phần mềm chỉ chạy trên Windows (kê khai thuế, BHXH, ký số USB token…) chưa được hỗ trợ.
