<!-- doi-tuong: ky-thuat -->
# Kỹ thuật: máy trạm đi công tác (NetBird, tường lửa, lệnh dự phòng)

Dành cho kỹ thuật viên. Nhân viên và quản lý đọc [may-tram-di-cong-tac.md](may-tram-di-cong-tac.md).

Một máy trạm OneBee mang ra ngoài văn phòng vẫn dùng được thư mục chung (Samba), kho tệp (`/files/`), Sổ điều hành (`/so-dieu-hanh/`), Trợ lý AI (`hoi`), sao lưu (`restic`) và báo tình trạng qua mạng VPN **NetBird** (`wt0`) mà **không mở cổng nào trên router**. Nhân viên (không cần `sudo`) và quản lý thao tác hoàn toàn trên **giao diện đồ họa**; Box tự kiểm soát tường lửa theo từng máy, từng cổng (`443, 445, 8000`) và cắt ngay kết nối đang mở khi khóa. Thiết kế chi tiết: [ADR 0008](../adr/0008-may-tram-di-cong-tac-qua-vpn.md).

## 1. Chuẩn bị một lần cho đơn vị (kỹ thuật thực hiện)

Trước khi duyệt máy đầu tiên:
1. **Bật HTTPS trên Box** (`onebee_box_https: true` trong `box/ansible/group_vars/all.yml`, xem [cai-dat-onebee-box.md](cai-dat-onebee-box.md)).
2. **Đưa Box vào mạng NetBird của đơn vị** (NetBird Cloud Free hỗ trợ tới 5 người dùng / 100 thiết bị miễn phí cho doanh nghiệp/HTX, hoặc điền `onebee_box_netbird_url` nếu đơn vị tự host NetBird Community):
   - Tạo 3 nhóm trong bảng điều khiển NetBird: `box`, `kythuat`, `congtac`.
   - Tạo Access Control Policy làm lớp bảo vệ thứ hai (tường lửa `ONEBEE-VPN` trên Box vẫn là lớp chặn quyết định):
     - `kythuat` → `box` TCP `22, 80, 443, 445, 3001, 8000`.
     - `congtac` → `box` TCP `443, 445, 8000` (không mở SSH).
   - Nối Box vào mạng (gắn nhóm `box`), khai IP NetBird của máy kỹ thuật vào `onebee_box_vpn_ky_thuat`, tắt NetBird SSH trên Box khi không dùng (`sudo netbird down && sudo netbird up --allow-server-ssh=false`).
3. **Bật tự động hóa NetBird API trên Box (khuyến nghị):**
   Tạo Personal Access Token trên NetBird rồi chạy một lần trên Box (token được kiểm tra và lưu ở `/etc/onebee-box/secrets/netbird-api` quyền `0600`):
   ```bash
   sudo onebee-box dat-khoa-netbird
   ```
   Làm xong bước này, quản lý chỉ cần bấm **Duyệt** hoặc **Khóa từ xa ngay** trên web Sổ điều hành — Box tự tạo Setup Key 1 lần (hạn 10 phút) và tự xóa thiết bị trên NetBird khi khóa hoặc hết hạn.
4. *(Nếu nâng cấp Box từ bản 2.1.1 từng dùng Tailscale)*:
   Máy trạm tự gỡ Tailscale và cài `netbird` ở trạng thái tắt khi `dong-bo-may` hoặc chạy lại bộ cài. Trên Box, chạy lệnh dọn Tailscale cũ khi đang kết nối bằng LAN hoặc NetBird (lệnh sẽ từ chối nếu phiên SSH hiện tại đi qua `tailscale0`):
   ```bash
   sudo onebee-box don-tailscale
   ```

## 2. Cách dùng hằng ngày — 0 dòng lệnh cho nhân viên & quản lý

### 2.1. Trước chuyến đi (khi laptop còn ở văn phòng)
1. **Nhân viên (không cần `sudo`)**: mở **Trung tâm OneBee** (`onebee-trung-tam`) → bấm thẻ **Làm việc từ xa** → bấm **Xin làm việc từ xa**.
   Trình duyệt mở thẳng Sổ điều hành (điền sẵn tên máy); nhân viên đăng nhập tài khoản SSO của mình, nhập lý do ngắn và bấm **Gửi yêu cầu**.
2. **Quản lý hoặc kỹ thuật**: mở **Sổ điều hành → `[M] Máy trạm`** (đăng nhập SSO hai lớp TOTP) → mục **Quản lý làm việc từ xa → Máy đang xin làm việc từ xa** → chọn thời hạn (**7 / 14 / 30 ngày**, mặc định **14 ngày**) rồi bấm **Duyệt**.
   - Nếu Box đã cấu hình NetBird API: Box tự tạo Setup Key dùng 1 lần, đẩy cấu hình qua LAN xuống laptop (xóa khóa tạm ngay trong RAM sau khi `netbird up`), mở cổng `443, 445, 8000` cho IP `wt0` của máy và đồng bộ địa chỉ Box VPN (`BOX_IP_TU_XA`).
3. **Thử nhanh**: tắt Wi-Fi văn phòng, phát 4G thử mở thẻ **Làm việc từ xa** trong Trung tâm OneBee — trạng thái chuyển thành *"Đang làm việc từ xa — còn 14 ngày"*, 3 nút mở nhanh (**Thư mục phòng ban**, **Sổ điều hành**, **Trợ lý AI**) hoạt động bình thường. Lưu ý: kết nối đầu tiên vừa ra ngoài có thể đợi ~8 giây để NetBird dựng đường truyền.

### 2.2. Máy đã mang ra ngoài văn phòng trước khi xin duyệt
Box không SSH qua LAN xuống laptop được để tự đẩy Setup Key:
1. Nhân viên xin qua Sổ điều hành (hoặc báo quản lý); quản lý bấm **Duyệt** trên Sổ điều hành.
2. Khi đã bật NetBird API, khung **Mã kích hoạt từ xa** trên Sổ điều hành hiện **Mã kích hoạt** và **IP Box VPN** (hạn 10 phút, dùng 1 lần). Quản lý gửi 2 thông tin này cho nhân viên.
3. Trên laptop, nhân viên mở **Trung tâm OneBee → Làm việc từ xa → Kích hoạt bằng mã**, dán mã + IP Box VPN rồi bấm kích hoạt (từ bản 2.3.0 không còn hỏi mật khẩu quản trị máy).
4. Sau khi máy hiện đã vào NetBird, quản lý bấm **Duyệt** lại một lần nữa trên Sổ điều hành để Box mở tường lửa cho IP `wt0` vừa cấp. *(Nếu chưa bật NetBird API, chạy theo mục 3 bằng dòng lệnh).*

### 2.3. Khi về văn phòng hoặc khi mất máy
- **Về văn phòng**: cắm mạng hoặc vào Wi-Fi LAN văn phòng — máy tự nhận Box thật trong LAN và chuyển `/etc/hosts` về IP LAN (tối đa 5 phút hoặc ngay khi đổi mạng). Quản lý bấm **Khóa từ xa ngay** trên Sổ điều hành (hoặc chờ hết hạn 14 ngày tự thu hồi).
- **Khóa giữa chuyến đi / gia hạn**: trên Sổ điều hành bấm **Gia hạn** (7 / 14 / 30 ngày) hoặc **Khóa từ xa ngay** (hỏi xác nhận ngay trong hàng bảng; cắt đứt phiên HTTPS/SMB đang mở trong vài giây và tự xóa peer trên NetBird).
- **Mất máy đang đi công tác**: kỹ thuật chạy ngay trên Box:
  ```bash
  sudo onebee-box thu-hoi-may <tên-máy>
  ```
  Lệnh đóng tường lửa `ONEBEE-VPN`, cắt mọi kết nối đang mở qua `conntrack -D`, xóa peer NetBird (khi có API), khóa kho sao lưu HTTP và `hoi` của máy; sau đó chạy thêm `sudo onebee-box xoa-nguoi <tên-đăng-nhập>` và đổi mật khẩu Samba chung (`/etc/onebee-box/secrets/samba-onebee`).

## 3. Lệnh dòng lệnh dự phòng (khi chưa cấu hình NetBird API hoặc xử lý sự cố)

- **Duyệt trên Box:**
  ```bash
  sudo onebee-box duyet-tu-xa ketoan-01               # mặc định 14 ngày (--ngay 0 = không hạn, --ip <IPv4> khi cần)
  sudo onebee-box tu-xa                                # xem danh sách lượt duyệt hiện có
  sudo onebee-box thu-hoi-tu-xa ketoan-01              # thu hồi và cắt kết nối ngay
  ```
- **Trên máy trạm (khi bật/tắt tay không qua giao diện):**
  ```bash
  sudo onebee-cong-tac bat --khoa-tep /run/khoa.txt --box-tu-xa <IP-NetBird-Box>
  sudo onebee-cong-tac tat
  onebee-cong-tac xem                                  # xem đường tới Box và trạng thái wt0 (không cần sudo)
  ```

## 4. Giới hạn cần lưu ý
- **Không đồng bộ / cập nhật máy đang ở ngoài LAN:** SSH quản trị (`onebee-quantri`) vẫn ghim theo `BOX_IP` LAN. Tránh chạy `xoay-khoa` trong lúc có máy đang đi công tác dài ngày nếu không chờ máy về LAN được.
- **Không dùng `onebee-ho-tro` (VNC) tới máy đang đi công tác:** `onebee-cong-tac` bật `--block-inbound` nên chặn mọi kết nối đi vào máy trạm để chống lộ cổng ở mạng công cộng.
- **Khuyến nghị bật mã hóa ổ đĩa (LUKS)** cho mọi laptop mang ra ngoài văn phòng.
- **Sao lưu lúc 12:00 qua 4G** tiêu thụ dung lượng di động; nếu cần tiết kiệm 4G khi di chuyển ngắn ngày, người dùng có thể tạm hoãn bằng cách dùng mạng Wi-Fi trước giờ sao lưu.

## 5. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Trung tâm OneBee báo *"Chưa bật"* hoặc không nối được Box ngoài LAN | Chưa duyệt trên Box, NetBird trên laptop chưa nối, hoặc thiếu `BOX_IP_TU_XA` | Trên laptop chạy `onebee-chan-doan` và `onebee-cong-tac xem`; trên Box kiểm tra `sudo onebee-box tu-xa` và `sudo onebee-box chan-doan` |
| Mở trình duyệt / lệnh vừa chuyển sang VPN bị chậm ~8 giây ở lần đầu | NetBird nối lười (`Idle`) và thiết lập relay lần đầu | Chờ hoàn tất lần đầu, các yêu cầu sau ổn định |
| Bấm **Duyệt** báo không thấy thiết bị | Máy chưa từng nối NetBird và Box chưa cấu hình `dat-khoa-netbird`, hoặc máy tắt ngoài LAN | Chạy `sudo onebee-box dat-khoa-netbird` trên Box, hoặc gửi mã kích hoạt 1 lần cho người dùng bấm **Kích hoạt bằng mã** |
| Lượt duyệt hết hạn giữa chuyến đi | Đã quá thời hạn (mặc định 14 ngày) và bộ hẹn giờ trên Box tự thu hồi + xóa peer | Nhân viên gửi xin lại hoặc quản lý cấp lại bằng mã kích hoạt / **Duyệt** trên Sổ điều hành |
