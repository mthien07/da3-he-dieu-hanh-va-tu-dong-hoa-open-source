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
| **P4b (`onebee-trung-tam --tu-kiem`)** | Đạt | `TU-KIEM-DAT` trên VM Mint thật; mở thẻ `Làm việc từ xa` đọc `/var/lib/onebee/tu-xa-trang-thai.json` (quyền `0644`, không `sudo`) và nhận đúng `het_han` (`TU_XA_HET_HAN`) do Box đẩy xuống. |

## 2. Kết quả thử thực địa nâng cấp bản P1–P6 & E2E P4a–P6 (29/11/2026)
Chạy trực tiếp trên bộ đôi VM thật (`Box 192.168.100.26` nâng từ P1–P4b lên đầy đủ P1–P6 và `kt-01 192.168.100.131`) sau khi hoàn thiện P4a, P5, P6:
- **Nâng cấp Box & tính lặp lại (`site.yml`):** lần 1 đạt `ok=176 changed=17 failed=0`; lần 2 đạt **`ok=175 changed=0 failed=0`**. Dịch vụ `onebee-tu-xa-xu-ly.path` và `.timer` đều `active`; `/srv/onebee/tu-xa-trang-thai/trang-thai.json` (`0640 root:box-1`) và `/usr/local/lib/onebee-box/onebee-netbird-api.py` (`0750`) cài đúng quyền; các container (`onebee-quy-trinh`, `onebee-authelia`, ...) đều `healthy`.
- **Dọn Tailscale cũ trên Box (`sudo onebee-box don-tailscale`):** chạy 2 lần đều thoát `0` (lần 2 lặp lại sạch); gỡ giao diện `tailscale0` và gói `tailscale`, tường lửa `ONEBEE-VPN` chỉ giữ quy tắc `wt0`, `sudo onebee-box chan-doan` hết cảnh báo Tailscale cũ.
- **Đồng bộ máy trạm `kt-01` (`sudo onebee-box dong-bo-may kt-01`):** lần 1 `ok=63 changed=1 failed=0`; lần 2 **`ok=63 changed=0 failed=0`**. Kiểm trên `kt-01`: `/etc/onebee/may-tram.env` có `TU_XA_HET_HAN` khớp Box (`1797144422` rồi cập nhật `1797153490`, `1797153638`), `/var/lib/onebee/tu-xa-trang-thai.json` (`0644`) cập nhật đúng, `onebee-trung-tam --tu-kiem` đạt `TU-KIEM-DAT`.
- **P4a E2E thật qua Authelia 1 lớp/2 lớp + Caddy + Node-RED + `systemd.path`:**
  - Chưa đăng nhập: `/so-dieu-hanh/so-dieu-hanh-tu-xa.js` (`302`), `/tu-xa/webhook/onebee-tu-xa-xin` (`303`), `/quy-trinh/webhook/onebee-tu-xa-trang-thai` (`302`, `Accept: application/json` → `401`), `/quy-trinh/webhook/onebee-tu-xa-quyet-dinh` (`303`).
  - Tài khoản `nhan_vien` 1 lớp: mở `?khu=tu-xa&may=kt-01` (`200`, CSP `default-src 'none'`), đọc `so-dieu-hanh-tu-xa.js` (`200`), bị chặn `403` trên `/quy-trinh/webhook/onebee-tu-xa-{trang-thai,quyet-dinh}`, bị chặn CSRF cross-origin (`403`), gửi `XIN` hợp lệ (`200`) đánh thức `onebee-tu-xa-xu-ly.service` ghi yêu cầu chờ vào `trang-thai.json`.
  - Tài khoản `quan_ly` 2 lớp TOTP (ghi danh TOTP thật qua `elevation` + `onebee-box ma-xac-nhan`): thực hiện lần lượt `TU_CHOI` (`200`, xóa yêu cầu chờ), `XIN` → `DUYET` 7 ngày → gia hạn `DUYET` 14 ngày (`het_han` tăng `+604846` giây), và `THU_HOI` qua API web (`200`, `may: []`, `iptables -t mangle -S ONEBEE-VPN` chỉ còn `DROP`).
  - Xác thực cắt `wt0` từ `kt-01`: trước `THU_HOI` cổng `443` trả `200` và `445` `OPEN`; ngay sau `THU_HOI` qua Web API cổng `443` hết giờ (`exit 28`) và `445` bị chặn (`exit 1`). Sau đó đã khôi phục duyệt `kt-01` 14 ngày (`443=200`, `445=OPEN`) và xóa sạch tài khoản thử nghiệm.
- **P5 trên lệnh đã cài thật ở Box (với máy chủ HTTP giả lập nội bộ `127.0.0.1`):** `onebee-box dat-khoa-netbird --tu-stdin` kiểm `/api/groups` đạt và ghi `/etc/onebee-box/secrets/netbird-api` quyền `0600 root:root`; `onebee-box xu-ly-tu-xa` xuất `"netbird_api_san_sang": true`; `/usr/local/lib/onebee-box/onebee-netbird-api.py` chạy thực tế `tao-khoa --ghi-tep` (`0600`), `tim-peer`, `xoa-peer` đều đạt; `dat-khoa-netbird --xoa` xóa tệp bí mật và trả `netbird_api_san_sang: false`.
- **P6 cú pháp trên Ubuntu 24.04 thật:** `bash -n scripts/mo-truy-cap-tu-xa.sh` và kiểm tra thông báo cách dùng trên Box chạy sạch.

## 3. Kết quả kiểm thử tự động & rà soát tĩnh (P1–P6)
- **Container Ubuntu 24.04 (`onebee-kiem-thu:24.04`, không cài Node.js):**
  - `tests/box` (`python3 -m unittest discover -s tests/box -p "test_*.py"`): **517 bài chạy, ĐẠT** (`skipped=101` các bài dùng Node.js chạy riêng ở môi trường có Node ở dưới hoặc `ONEBEE_TEST_CADDY`).
  - `tests/desktop` (`python3 -m unittest discover -s tests/desktop -p "test_*.py"`): **292 bài chạy, ĐẠT** (`skipped=4`).
  - `tests/box/check-diagnosis.sh`: **ĐẠT** (`0 mục không đạt`).
  - `tests/desktop/check-chan-doan-may-tram.sh`: **ĐẠT** (`0 mục không đạt`).
- **Node.js v24.12.0 + Python 3.11 trên macOS (`test_onebee_so_dieu_hanh.py`, `test_onebee_quy_trinh.py`, `test_onebee_netbird_api.py`, `test_mo_truy_cap_tu_xa.py`):** **122 bài chạy, ĐẠT (0 bỏ qua)** — bao gồm toàn bộ test API Node-RED + DOM thật (`#khu-m`, `#khu-x`, `#tx-ma-kich-hoat`, quy tắc Caddy `/tu-xa/*`, Authelia 2 lớp, trần dung lượng < 40 KB/tệp & 93.037 byte tổng < 100 KB, 0 `innerHTML`), NetBird API mock HTTP, và `mo-truy-cap-tu-xa.sh`.
- **Rà soát cú pháp & chính sách:** `tests/kiem-tra-mau-jinja.py` (35 mẫu, 0 lỗi), `scripts/chen-giay-phep.py --kiem` (232 tệp mã SPDX MIT), `shellcheck -e SC2016 scripts/mo-truy-cap-tu-xa.sh`, `yamllint .`, `ansible-lint site.yml` (`box/ansible`: 20 tệp; `desktop/ansible`: 24 tệp) — **0 lỗi, 0 cảnh báo**.

## 4. Phần còn chờ xác thực / dọn tay ngoài hạ tầng
1. **P5 với NetBird Personal Access Token thật (`api.netbird.io`):** cần nhập PAT thật bằng `sudo onebee-box dat-khoa-netbird` trên VM Box để kiểm gọi API thật tạo setup key dùng 1 lần, kích hoạt nút *Kích hoạt bằng mã* khi `kt-01` ngoài LAN và tự xóa peer thật khi thu hồi/hết hạn (và xóa thiết bị thử `thu-chua-duyet` trên bảng điều khiển NetBird).
2. **N6 (`scripts/mo-truy-cap-tu-xa.sh`):** cần chạy trên một VM Ubuntu 24.04 Desktop sạch để kiểm thực tế `netbird ssh` (`22022`) + GNOME RDP (`3389`) và `--tat` (hai VM hiện có là Ubuntu 24.04 Server và Linux Mint 22.3 `kt-01`).
3. **CI GitHub (`box=true`) và bấm chuột trình duyệt trực tiếp:** chạy workflow `box=true` sau khi `push` và bấm thử tay luồng duyệt trên trình duyệt nếu cần nghiệm thu thị giác.
