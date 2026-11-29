# Tổng hợp kiểm thử chuyển đổi kết nối từ xa sang NetBird (`wt0`) & giao diện 0 dòng lệnh

- Ngày: 29/11/2026
- Nhánh: `ket_noi_may_tu_xa` (P1–P6)
- Báo cáo thành phần liên quan (trước khi gộp/nối tiếp):
  - Thực địa P1–P3 trên VMware Fusion (29/11/2026): chạy trên VM `Ubuntu Server 24.04.5` (`192.168.100.26`, `wt0 = 100.119.152.205/16`, NetBird `0.84.0`) + VM `Linux Mint 22.3` (`kt-01`, `wt0 = 100.119.217.70`) + NetBird Cloud Free.

## 1. Kết quả thử thực địa trên VM thật đã đạt (P1–P3 + phần giao diện máy trạm P4b)
| Hạng mục | Kết quả | Chi tiết quan sát thực tế |
|---|---|---|
| **P1 — Thống nhất `BOX_TEN`** | Đạt | `smb://box.test.onebee.internal/chung`, `/mnt/phongban` (`//box.test.onebee.internal/pb-ke-toan`), kho sao lưu `box.test.onebee.internal:8000` giữ nguyên khi chuyển LAN ↔ VPN không hỏi lại mật khẩu. |
| **N1 — `netbird status --json` thật** | Đạt | Đúng trường `netbirdIp` (`/16`), `peers.details[].fqdn/netbirdIp/status`, `management.connected`, `sshServer.enabled`. Peer ở trạng thái `Idle` (nối lười mặc định) — đã xử lý thành *"sẵn sàng"* và lưu JSON thật làm fixture kiểm thử. |
| **N2 — Tường lửa `ONEBEE-VPN` trên `wt0`** | Đạt | Thiết bị chưa duyệt bị chặn toàn bộ (`DROP` 28 gói tới Box thật); máy đã duyệt `kt-01` chỉ mở `443, 445, 8000`, vẫn chặn `22, 80, 3001, 22022`. Hạn mặc định 14 ngày. Nâng cấp không còn chuỗi `TAILSCALE` cũ; cài lại Box lần 2: `ok=172 changed=0 failed=0`. |
| **N3 — Thu hồi cắt kết nối đang mở** | Đạt | Phiên TLS giữ mở mỗi giây 1 yêu cầu: phản hồi cuối ở `+1 s` (thời điểm `thu-hoi-tu-xa` kết thúc), ngắt hẳn trong 9 giây sau (đạt mục tiêu ≤ 5 s). |
| **Máy trạm nâng cấp sạch (`dong-bo-may`)** | Đạt | `kt-01` (có Tailscale `1.104.7` giả lập 2.1.1): tự đăng xuất, dừng và gỡ gói/kho Tailscale; cài NetBird `0.84.0` ở trạng thái tắt mặc định (`disabled`/`inactive`). Lần 2: `changed=0 failed=0`. |
| **N4 — `onebee-cong-tac bat --khoa-tep`** | Đạt | Nối `wt0` thành công, xóa ngay khóa tạm trong `/run`, `/etc/resolv.conf` không đổi (trùng md5), `BlockInbound=true`, `DisableDNS=true`, `DisableClientRoutes=true`, `DisableServerRoutes=true`, `ServerSSHAllowed=false`. Quét từ Box vào `kt-01` qua `wt0` (`22, 445, 631, 5900`, ping) đều bị chặn. |
| **N5 (CLI) — Chuyển đường LAN ↔ VPN** | Đạt | Chặn đường LAN trên `kt-01`: `onebee-chon-duong-box` chuyển `BOX_TEN` sang IP VPN; `445, 8000` và `/so-dieu-hanh/` (SSO 302) / `/` (`200`, ~1,7 s sau bước dựng kết nối đầu ~8 s). Bỏ chặn tự về LAN. |
| **P4b (`onebee-trung-tam --tu-kiem`)** | Đạt | `TU-KIEM-DAT` trên VM Mint thật; mở thẻ `Làm việc từ xa` đọc `/var/lib/onebee/tu-xa-trang-thai.json` (quyền `0644`, không `sudo`). |

## 2. Kết quả kiểm thử tự động & rà soát tĩnh (P1–P6)
- **Container Ubuntu 24.04 (`onebee-kiem-thu:24.04`, không cài Node.js):**
  - `tests/box` (`python3 -m unittest discover -s tests/box -p "test_*.py"`): **517 bài chạy, ĐẠT** (`skipped=101` các bài dùng Node.js chạy riêng ở môi trường có Node ở dưới).
  - `tests/desktop` (`python3 -m unittest discover -s tests/desktop -p "test_*.py"`): **292 bài chạy, ĐẠT** (`skipped=4`).
  - `tests/box/check-diagnosis.sh`: **ĐẠT** (`0 mục không đạt`).
  - `tests/desktop/check-chan-doan-may-tram.sh`: **ĐẠT** (`0 mục không đạt`).
- **Node.js v24.12.0 + Python 3.11 trên macOS (`test_onebee_so_dieu_hanh.py`, `test_onebee_quy_trinh.py`, `test_onebee_netbird_api.py`, `test_mo_truy_cap_tu_xa.py`):** **122 bài chạy, ĐẠT (0 bỏ qua)** — bao gồm toàn bộ test API Node-RED + DOM thật (`#khu-m`, `#khu-x`, `#tx-ma-kich-hoat`, quy tắc Caddy `/tu-xa/*`, Authelia 2 lớp, trần dung lượng < 40 KB/tệp & 93.037 byte tổng < 100 KB, 0 `innerHTML`), NetBird API mock HTTP, và `mo-truy-cap-tu-xa.sh`.
- **Rà soát cú pháp & chính sách:** `tests/kiem-tra-mau-jinja.py` (35 mẫu, 0 lỗi), `scripts/chen-giay-phep.py --kiem` (232 tệp mã SPDX MIT), `shellcheck -e SC2016 scripts/mo-truy-cap-tu-xa.sh`, `yamllint .`, `ansible-lint site.yml` (`box/ansible`: 20 tệp; `desktop/ansible`: 24 tệp) — **0 lỗi, 0 cảnh báo**.

## 3. Phần thực địa còn chờ xác thực trên VM thật
1. **P4a Web GUI end-to-end:** bấm *Xin làm việc từ xa* từ `onebee-trung-tam` trên `kt-01` → mở Sổ điều hành → duyệt trên tab `[M] Máy trạm` bằng Authelia 2 lớp → kiểm `onebee-tu-xa-xu-ly.path/.service` và *Khóa từ xa ngay* trên trình duyệt.
2. **P5 với NetBird Personal Access Token thật:** chạy `sudo onebee-box dat-khoa-netbird` trên VM Box → kiểm tự tạo Setup Key đẩy qua LAN, hiển thị mã 1 lần khi `kt-01` ngoài LAN + nút *Kích hoạt bằng mã* trong Trung tâm OneBee, và tự xóa peer khi thu hồi/hết hạn.
3. **N6 (`scripts/mo-truy-cap-tu-xa.sh`):** chạy trên VM Ubuntu 24.04 Desktop sạch để xác thực thực tế `netbird ssh` (cổng `22022`) + GNOME RDP (`3389`) và `mo-truy-cap-tu-xa.sh --tat`.
