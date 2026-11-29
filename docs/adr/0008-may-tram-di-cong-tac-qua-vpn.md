# ADR 0008 — Máy trạm đi công tác kết nối Box từ xa (NetBird + giao diện 0 dòng lệnh)

- Ngày: 17/11/2026 (bản 2.0.0 dùng Tailscale, `plans/reports/261117-kiem-thu-may-di-cong-tac.md`) · Cập nhật: 29/11/2026 (chuyển sang NetBird `wt0`, giao diện 0 dòng lệnh và tự động hóa REST API)

## Bối cảnh
Một máy trạm OneBee đem ra ngoài văn phòng vẫn cần dùng thư mục chung (Samba), kho tệp (`/files/`), Sổ điều hành (`/so-dieu-hanh/`), Trợ lý AI (`hoi`), sao lưu (`restic`) và báo tình trạng. Ràng buộc:
1. **Không mở cổng nào trên router** tại đơn vị.
2. **Chi phí hạ tầng 0 đồng và hợp pháp cho doanh nghiệp/hợp tác xã** (Tailscale Free giới hạn 3 user và thiên về cá nhân; WireGuard thuần cần mở cổng router; Headscale vẫn cần server công khai).
3. Box duyệt **từng máy, từng cổng**; thu hồi phải cắt cả kết nối đang mở (fail-closed); nhân viên văn phòng (không có `sudo`) và quản lý thao tác được qua giao diện đồ họa, không cần biết dòng lệnh.

## Quyết định
1. **VPN là NetBird (`wt0`, dải `100.64.0.0/10`)**:
   - Mặc định dùng NetBird Cloud Free (miễn phí 5 người dùng / 100 thiết bị cho mục đích thương mại); khi đơn vị tự host NetBird Community thì cấu hình `onebee_box_netbird_url` (`NETBIRD_URL`, truyền `--management-url`) mà không đổi luồng vận hành.
   - Gỡ sạch Tailscale cũ: máy trạm tự gỡ `tailscale` và cài `netbird` (tắt mặc định) khi `dong-bo-may` hoặc chạy lại bộ cài. Trên Box không tự tắt `tailscaled` giữa lúc nâng cấp (tránh tự cắt phiên SSH của kỹ thuật), tường lửa tạm gộp cả `wt0` và `tailscale0` vào chuỗi `ONEBEE-VPN` (xóa chuỗi `ONEBEE-TAILSCALE` cũ) cho tới khi kỹ thuật chạy `sudo onebee-box don-tailscale` (lệnh tự từ chối nếu phiên SSH hiện tại đang đi qua `tailscale0`).
2. **Tường lửa `mangle/PREROUTING` của Box là lớp quyết định**, lọc theo từng IP và từng cổng; NetBird Access Control Policy là lớp thứ hai. Máy công tác chỉ tới được TCP `443, 445, 8000` (chặn cả cổng NetBird SSH `22022`, `22`, `80`, `3001`); máy kỹ thuật trong `onebee_box_vpn_ky_thuat` giữ quyền vào đủ cổng quản trị. `onebee-box chan-doan` cảnh báo nếu Box đang bật NetBird SSH khi còn lượt duyệt công tác.
3. **Thống nhất `BOX_TEN` (`box.<mã>.onebee.internal`) ở cả LAN lẫn VPN**: khi bật HTTPS, `RESTIC_REPOSITORY`, lối tắt Samba, `/mnt/phongban`, chính sách trình duyệt và mọi tuyến web đều đi theo tên Box; chỉ một dòng `/etc/hosts` đổi giữa IP LAN và IP NetBird của Box nên chuyển đường không làm hỏi lại mật khẩu hay đụng chứng chỉ CA (ADR 0005).
4. **Máy tự chọn đường và giữ an toàn máy trạm**: `onebee-chon-duong-box` bắt tay TLS tới `BOX_IP:443` với CA đã ghim; thấy Box thật thì trỏ tên về IP LAN, không thấy thì trỏ về `BOX_IP_TU_XA`. Trên máy trạm luôn chạy `netbird down` trước `netbird up --disable-dns --disable-client-routes --disable-server-routes --block-inbound` (khóa mọi kết nối đi vào máy trạm và giữ nguyên DNS cục bộ).
5. **Hạn duyệt mặc định 14 ngày**: trên web chọn nhanh `7 / 14 / 30` ngày; CLI `duyet-tu-xa` mặc định `14` ngày (hỗ trợ `--ngay 0` nếu thật sự cần không hạn, và `chan-doan` cảnh báo sau 30 ngày). Danh sách lượt duyệt nằm ngoài `${SECRETS}` nên sau khôi phục toàn bộ phải duyệt lại (đóng mặc định).
6. **Giao diện 0 dòng lệnh cho nhân viên & quản lý**:
   - Trên máy trạm, **Trung tâm OneBee** (`onebee-trung-tam`, không `sudo`) đọc `/var/lib/onebee/tu-xa-trang-thai.json`, mở thẳng Sổ điều hành (`?khu=tu-xa&may=<tên-máy>`) để nhân viên gửi yêu cầu bằng tài khoản SSO của chính mình, và hỗ trợ **Kích hoạt bằng mã** (`pkexec onebee-cong-tac ...`) nếu máy lỡ mang ra ngoài văn phòng trước khi xin.
   - Trên Box, **Sổ điều hành → `[M] Máy trạm`** (sau Authelia 2 lớp TOTP cho `quan_ly`/`ky_thuat`) ghi yêu cầu qua Node-RED sang `/srv/onebee/tu-xa-yeu-cau/` để dịch vụ `onebee-tu-xa-xu-ly` (root) kiểm whitelist và thực thi.
7. **Tự động hóa 100% qua NetBird REST API (fail-closed)**:
   - Cấu hình một lần qua `sudo onebee-box dat-khoa-netbird` (`/etc/onebee-box/secrets/netbird-api`, quyền `0600`).
   - Khi quản lý bấm **Duyệt**, Box tự tạo Setup Key `one-off` (10 phút, gắn vào nhóm `congtac`) đẩy xuống máy qua LAN (`dong-bo-may`, tệp `/run/` RAM xóa ngay sau `netbird up` kể cả khi lỗi); nếu máy ngoài LAN chưa SSH được, mã hiện 1 lần trên Sổ điều hành.
   - Khi **Khóa từ xa ngay** hoặc hết hạn, luôn đóng tường lửa + reload Samba + cắt `conntrack -D -s <IP>` **trước**, sau đó mới gọi `DELETE /api/peers/{id}` (lỗi mạng/API chỉ ghi cảnh báo).

Phân quyền qua `wt0` (tường lửa + SSO):

| Cổng / tuyến | Máy công tác | Máy kỹ thuật |
|---|---|---|
| 443: trang chủ, `/ai/`, `/files/`, `/api/`, Sổ điều hành, `/webhook/` | Có | Có |
| 445: thư mục chung (SMB 3.1.1, bắt buộc mã hóa) | Có | Có |
| 8000: kho sao lưu | Có | Có |
| 22 SSH, 22022 NetBird SSH, 3001 Giám sát, 80, 139, UDP 137/138 | **Chặn ở tường lửa `ONEBEE-VPN`** | Có (ngoại trừ 22022 nên tắt khi không cài) |
| `/quy-trinh/` (Node-RED), `/giam-sat/` | Tới cổng 443 nhưng **bị Authelia 2 lớp chặn** (`ky_thuat`/`quan_ly`) | Có, sau SSO hai lớp |

## Phương án đã cân nhắc
| Phương án | Vì sao chưa chọn |
|---|---|
| Giữ Tailscale Free | Giới hạn 3 user và điều khoản miễn phí thiên về cá nhân, không phù hợp triển khai nhiều HTX |
| WireGuard thuần hoặc Headscale tự dựng | Cần mở cổng công khai hoặc thuê thêm VPS điều phối — trái ràng buộc hạ tầng 0 đồng |
| Quảng bá dải LAN qua subnet route | Dễ xung đột dải `192.168.1.0/24` của Wi-Fi khách sạn/nhà riêng và không xác thực được Box khi trùng IP |

## Rủi ro còn lại và cách khóa chặt
- **Kết nối đang mở sống sót sau thu hồi**: tường lửa + reload Samba luôn chạy **trước** `conntrack -D -s <IP>` để gói kế tiếp không mở lại mục conntrack; kiểm chứng thực tế phiên HTTPS đứt ngay sau ~1 giây (mục tiêu ≤ 5 giây).
- **Peer mặc định ở trạng thái `Idle` trên NetBird**: NetBird 0.84 nối lười khi chưa có lưu lượng; `netbird_doc` coi `Idle` là *"sẵn sàng"* (khác `Disconnected`). Yêu cầu HTTPS đầu tiên sau khi ra ngoài văn phòng có thể mất ~8 giây dựng kết nối rồi ổn định ~1,7 giây.
- **Lộ mã kích hoạt hoặc setup key**: khóa đẩy qua LAN chỉ nằm ở `/run/` (`0600`) và bị xóa bởi cả `trap EXIT`, `always` trong playbook lẫn `onebee-box`; mã cấp cho máy ngoài LAN chỉ truyền qua JSON một lần (`Cache-Control: no-store`), không bao giờ lưu vào `trang-thai.json`.
- **Không cập nhật / đồng bộ được máy đang ở xa**: SSH quản trị vẫn ghim từ IP LAN Box; máy ngoài LAN giữ nguyên cấu hình tới khi về văn phòng. Laptop đi công tác được khuyến nghị bật mã hóa ổ đĩa (LUKS).
