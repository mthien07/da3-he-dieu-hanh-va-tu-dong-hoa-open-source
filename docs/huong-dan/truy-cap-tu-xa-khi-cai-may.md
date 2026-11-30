<!-- doi-tuong: ky-thuat -->
# Vào máy từ xa để cài tiếp (máy mới cài, ở nơi khác)

Dùng khi máy vừa cài xong Ubuntu 24.04 / Linux Mint 22, đặt ở đơn vị khác mạng (thường chỉ có wifi), và kỹ thuật cần vào từ xa để
chạy bộ cài OneBee. Script `scripts/mo-truy-cap-tu-xa.sh` mở **tạm** hai đường vào qua **NetBird** (`wt0`):

| Đường | Dùng để | Xác thực |
|---|---|---|
| **NetBird SSH (cổng 22022)** | Chạy bộ cài, xem nhật ký | Tài khoản NetBird của kỹ thuật (không cần khóa SSH, không cần mật khẩu máy) |
| **Chia sẻ màn hình GNOME (RDP, cổng 3389)** | Xem và điều khiển màn hình | Mật khẩu ngẫu nhiên 16 ký tự, chỉ root đọc được trong `/root/onebee-truy-cap-tu-xa.txt` |

Không có mật khẩu nào đi qua Zalo: người tại máy chỉ gửi **đường link đăng nhập NetBird** (dùng 1 lần) và **tên máy / IP NetBird**.
Chia sẻ màn hình chỉ bật được trên phiên **GNOME** (Ubuntu). Mint Cinnamon chỉ có SSH; sau khi cài OneBee Desktop dùng
`onebee-ho-tro` (người dùng bấm Cho phép, xem [ky-thuat-may-tram.md](ky-thuat-may-tram.md#3-hỗ-trợ-từ-xa-người-dùng-phải-đồng-ý)).

## Người tại máy làm (khoảng 5 phút)
1. Đăng nhập máy, cắm sạc (laptop), nối wifi.
2. Mở **Terminal** (Ctrl + Alt + T), dán 2 lệnh:
   ```bash
   wget -O mo-truy-cap-tu-xa.sh https://raw.githubusercontent.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/main/scripts/mo-truy-cap-tu-xa.sh
   sudo bash mo-truy-cap-tu-xa.sh
   ```
3. Màn hình hiện đường link đăng nhập NetBird → **chụp hoặc chép gửi kỹ thuật**, giữ nguyên cửa sổ đến khi hiện
   "ĐÃ MỞ TRUY CẬP TỪ XA".
   Nếu hiện hộp thoại hỏi mật khẩu **keyring / Login**: gõ mật khẩu đăng nhập máy → Mở khóa (GNOME cất mật khẩu chia sẻ màn hình ở đó).
   Dòng "Màn hình: CHƯA BẬT — keyring GNOME đang khóa" nghĩa là máy đang **tự đăng nhập** không cần mật khẩu: đăng xuất, đăng nhập lại
   bằng mật khẩu rồi chạy lại lệnh `sudo bash ...` ở trên (NetBird SSH vẫn dùng được trong lúc đó).
4. Gửi kỹ thuật dòng `Máy: ... IP NetBird: ...`. **Không đăng xuất** (chia sẻ màn hình dùng phiên đang mở); máy sẽ không tự khóa,
   không tự tắt màn hình, cắm điện thì không ngủ cho đến khi tắt cầu nối.

## Kỹ thuật làm
1. Mở link nhận được, đăng nhập **tài khoản NetBird của mình** → máy vào mạng NetBird của kỹ thuật.
2. SSH qua NetBird (cổng `22022`): `netbird ssh root@<IP-NetBird>` (hoặc `<tên-người>@<IP-NetBird>` rồi `sudo`).
3. Màn hình: `sudo cat /root/onebee-truy-cap-tu-xa.txt` lấy mật khẩu → mở Remmina (Linux), Windows App / Microsoft Remote Desktop
   (macOS, Windows) → `<IP NetBird>:3389`, tài khoản `onebee`. Lần đầu phần mềm hỏi chứng chỉ tự ký `CN=onebee-<tên máy>` → chấp nhận.
4. Cài tiếp như bình thường ([huong-dan-cai-dat-tu-a-den-z.md](huong-dan-cai-dat-tu-a-den-z.md)). Chạy bộ cài trong `tmux`
   (`sudo apt install tmux; tmux`) để mất mạng giữa chừng không làm dừng bộ cài.

## Lưu ý khi máy này thành OneBee Box
Tường lửa `ONEBEE-VPN` của Box chặn mọi địa chỉ trên `wt0` chưa khai trong `onebee_box_vpn_ky_thuat`. Trước khi chạy bộ cài Box qua NetBird,
hãy khai IP NetBird của máy kỹ thuật vào `onebee_box_vpn_ky_thuat` (`box/ansible/group_vars/all.yml`), ví dụ `["100.92.1.2"]` ([cai-dat-onebee-box.md](cai-dat-onebee-box.md)),
và tắt NetBird SSH trên Box sau khi xong (`sudo netbird down && sudo netbird up --allow-server-ssh=false`) vì cổng `22022` không nên mở khi có máy công tác.

## Cài xong: tắt cầu nối
Người tại máy hoặc kỹ thuật (qua SSH, chạy cuối cùng vì sẽ ngắt kết nối):
```bash
sudo bash mo-truy-cap-tu-xa.sh --tat
```
Lệnh gỡ chia sẻ màn hình và mật khẩu RDP, trả lại khóa màn hình / chế độ ngủ, chạy `netbird down`, `netbird deregister` và tắt dịch vụ `netbird`.
Cấu hình Chia sẻ màn hình (RDP) của người dùng bị đặt lại về mặc định. Gói `netbird` vẫn giữ (máy trạm đi công tác dùng lại được bằng `onebee-cong-tac`).

## Giới hạn
- RDP nghe trên mọi mạng của máy (cả wifi LAN) trong lúc cầu nối bật; bảo vệ bằng TLS + mật khẩu ngẫu nhiên. Tắt cầu nối ngay khi xong.
- Đã kiểm bằng unit test (lệnh giả) và kiểm cú pháp `grdctl` / `shellcheck`; **chưa chạy thử N6 trên máy Ubuntu 24.04 Desktop thật** — lần dùng đầu
  ghi kết quả vào phiếu [kiem-thu-tren-may-that.md](../../plans/reports/261010-kiem-thu-tren-may-that.md).
