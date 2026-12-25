# Kiểm thử OneBee OS

Tất cả chạy trên máy có Docker. Mạng có proxy HTTPS tự ký: đặt `ONEBEE_TEST_EXTRA_CA=/đường/dẫn/ca.crt`.

| Lệnh | Thời gian* | Kiểm tra gì |
|---|---|---|
| `tests/desktop/run-desktop-test-in-mint-container.sh` | ~2 phút | Cài Desktop trên Mint 22.3 2 lần (lần 1 với `LANG=vi_VN`, lần 2 không đổi gì), các mục verify + 4 mục LibreOffice qua UNO |
| `tests/desktop/run-desktop-extended-tests.sh` | ~10 phút | 5 kịch bản: chặn sai đầu vào; chờ khóa dpkg, giữ LC_*, nâng cấp cấu hình sao lưu v0.1, tự sửa cấu hình lệch; mở file Word tiếng Việt → PDF (font thay thế, không lẫn font, giữ dấu); chính tả; **gõ Telex thật qua IBus** (Bamboo và Unikey); **hỗ trợ từ xa** (mã 1 lần, người dùng phải bấm Cho phép, tự đóng; vncsnapshot giả làm máy kỹ thuật); bộ đo trước/sau ghi CSV; systemd thật (timer chạy ngay, SSH kiểu socket, Box vào bằng khóa, không nhận mật khẩu); nền Ubuntu 24.04 |
| `tests/box/run-box-test-in-systemd-container.sh` | ~50 phút + tải ~6 GB | Cài Box 2 lần (lần 1 với `LANG=vi_VN`); dịch vụ/bảo mật; **Trợ lý OneBee** (tài khoản quản trị tạo sẵn, tắt đăng ký tự do, hỏi đáp tiếng Việt với model Gemma nhỏ nhất); **động cơ quy trình Node-RED qua email** (hộp thư giả lập Mailpit: thư báo cáo sao lưu, nhắc hạn thuế, tổng hợp đơn hàng, cảnh báo, webhook đòi khóa; máy trạm chưa cấp bị từ chối, báo cáo sai chữ ký bị gắn nhãn); sao lưu Box ra ổ ngoài + khôi phục + email báo cáo; máy trạm Mint cài OneBee: sao lưu lên Box, **lệnh `hoi`** (khóa chỉ gọi được hỏi đáp; Box tắt Trợ lý thì báo dễ hiểu), không xóa được bản cũ; **quản lý tập trung** (máy trạm báo tình trạng, `onebee-box may-tram` nêu máy cần xử lý, khóa sai/tên bậy bị chặn, cập nhật máy trạm qua SSH, khóa Box dùng từ IP khác bị từ chối, SSH không nhận mật khẩu); email báo cáo nêu máy cần xử lý; **giám sát** (Uptime Kuma tạo sẵn quản trị + theo dõi, dịch vụ ngừng → email); **diễn tập hỏng ổ Box** (xóa sạch, cài lại, `khoi-phuc-toan-bo` bằng khóa in giấy, máy trạm chạy tiếp); Box dọn được; bản giả mạo ngày tương lai; chưa gắn ổ ngoài thì từ chối; khởi động lại Box |
| `python3 -m unittest tests/ai/test_scoring_and_report.py` | vài giây | Công cụ chấm model: đọc bộ câu mẫu `tests/ai/bo-cau-hoi-mau.yaml`, chấm ý bắt buộc/ý cấm (có phủ định), tổng hợp theo ngưỡng; có bộ đầy đủ ở `private/ai/` thì kiểm thêm cấu trúc bộ đó |
| `python3 -m unittest discover -s tests/box -p 'test_*.py'` | ~15 giây | Báo cáo tình trạng máy trạm (ngưỡng, dữ liệu sai kiểu, IP cũ/bậy); nhật ký tuần (không lộ tên/nội dung, mã gõ nhầm, nhãn khớp biểu mẫu) |
| `python3 tests/do-dac/do-may.py ...` | 1–2 phút | Không phải kiểm thử: **đo máy thật** trước/sau (xem `docs/huong-dan/do-truoc-sau.md`) |
| `tests/ai/cham-diem-model.py --model <model> ...` | hàng giờ trên CPU | **Chấm chất lượng Trợ lý**: luôn chạy bộ **đầy đủ** 40 câu × 3 lần ở `private/ai/` (giữ riêng; bộ mẫu chỉ để kiểm công cụ chấm), xuất báo cáo vào `private/reports-ai/` (nằm trong `.gitignore`, không đưa lên kho mã) + phiếu chấm tay nhóm 2–3 |

\* đo trên máy thử nghiệm của nhóm, lần đầu tải image lâu hơn.

Test Caddyfile HTTPS (`tests/box/test_onebee_caddy_https.py`) chạy **Caddy thật** trên máy: đặt `ONEBEE_TEST_CADDY=/đường/dẫn/caddy` (CI lấy từ đúng image đã ghim digest); không có Caddy thì bài này bị bỏ qua.
Các bài unit mới: `test_onebee_ca.py` (CA, ràng buộc tên bằng openssl/Python/curl), `test_onebee_caddy_https.py` (Caddy thật), `test_onebee_compose_https.py`, `test_onebee_tuong_lua.py` (iptables giả), `test_onebee_quy_trinh.py` (mẫu Node-RED + mô-đun quy trình chạy bằng node thật),
`test_onebee_mdns_dashboard.py` (avahi `onebee.local`, trang chủ Dashboard với cẩm nang dựng từ `onebee-cam-nang.json`, lối vào mẫu soạn văn bản của Trợ lý, ô máy trạm đã sao lưu không lộ tên máy, số liệu tình trạng, Caddy thật cổng 80 với Host `onebee.local`),
`tests/desktop/test_onebee_ket_noi_box.py`, `test_onebee_clients_https.py`, `test_onebee_hoi.py` (máy chủ TLS thật). Tích hợp (Docker lồng, chưa chạy ở nơi viết): `check-https.sh`, `check-xoay-khoa.sh`, các sửa trong `verify-box-install.sh`/`check-khoi-phuc-toan-bo.sh`/`run-box-test-in-systemd-container.sh`.
`tests/box/check-mdns-dashboard.sh` (chạy trên Box, trong `run-box-test-in-systemd-container.sh`): avahi chạy, `onebee.local` phân giải ra IP cổng mạng chính (không IPv6), quảng bá `_http._tcp` cổng 80, `http://onebee.local` có trang chủ, số liệu tình trạng mới.
`tests/desktop/test_mo_truy_cap_tu_xa.py` kiểm `scripts/mo-truy-cap-tu-xa.sh` (bật/tắt Tailscale SSH và chia sẻ màn hình GNOME) bằng lệnh giả (`tailscale`, `grdctl`, `gsettings`…); **chưa chạy trên máy thật** — phiếu `docs/kiem-thu-tren-may-that.md` mục E2.
`tests/box/check-https.sh` (Docker lồng, chạy trong `run-box-test-in-systemd-container.sh`): chốt chặn, bật/tắt HTTPS, cổng, TLS,
`/ai/hoi` bằng khóa API (không cần phiên) và 404 đường khác, trình soạn luồng Node-RED không phiên không vào được, bất biến bảo mật
(`kiem-bat-bien.sh`), máy trạm qua HTTPS (sao lưu + `hoi`).
`tests/box/check-quy-trinh-inside.sh` (chạy trên Box): động cơ quy trình Node-RED gửi thư báo cáo sao lưu/nhắc hạn qua Mailpit, máy trạm chưa cấp bị từ chối, báo cáo sai chữ ký bị gắn nhãn; chế độ `phe-duyet` kiểm quản lý duyệt đơn người khác, tự duyệt bị chặn, từ chối thiếu lý do, không phiên.
`tests/box/kiem-bat-bien.sh` (chạy trên Box, cả HTTP lẫn HTTPS): chỉ Caddy công bố cổng, tuyến lõi trả 401 khi không phiên dù tự gửi `Remote-User`, trình soạn luồng không vào được khi chưa phiên, webhook tự kiểm khóa, cổng 5678 không còn mở.
Nâng cấp Box: `test_onebee_sao_luu_truoc_nang_cap.py` (restic **thật**, lệnh `onebee-box` giả: gắn thẻ, qua lần dọn, gỡ thẻ theo tuổi, cài hỏng rồi chạy lại, lỗi thì dừng; máy
không có restic thì bỏ qua); đoạn "NÂNG CẤP" trong `run-box-test-in-systemd-container.sh` kiểm bằng bộ cài thật. `test_onebee_quet_image.py` kiểm
`scripts/quet-image.py` bằng docker giả; quét thật: `python3 scripts/quet-image.py` (cần Docker và Internet).
Đăng nhập một lần + cổng API: `test_onebee_dinh_danh.py` (cấu hình Authelia, luật nhóm, lệnh them-nguoi/xoa-nguoi/ma-xac-nhan với docker giả),
`test_onebee_cau_noi_danh_tinh.py` (cầu nối chạy thật: 401/403, vai trò cao nhất, JWT 60 giây, bỏ Authorization/Cookie, 413, 502, nhật ký),
`test_onebee_caddy_sso.py` (Caddy thật, Authelia/Ollama/Kuma giả: giả mạo Remote-User, /ai/ chỉ 2 đường dẫn POST, vào bằng IP, SSO tạm tắt);
`check-sso-cong-api.sh` (9 mục PASS, Authelia thật, gọi từ `check-https.sh` khi HTTPS đang bật: ghi danh TOTP bằng mã từ `ma-xac-nhan`,
`tat-sso-tam`/`bat-sso-lai`, không công bố cổng, xoay khóa làm cookie cũ hết hiệu lực).
`tests/desktop/check-exe-handler.sh`: kiểm tra bộ trợ lý bắt file Windows `.exe` / `.msi` (onebee-windows-app-helper), đăng ký MIME handler hệ thống và nhận diện gợi ý ứng dụng thay thế (Zalo, Chrome, Unikey, Foxit, VLC, Ultraviewer, WINE/máy ảo).
`tests/desktop/test_onebee_locale_ansible.py`: mọi lệnh gọi `ansible-playbook` trong bộ cài Desktop, bộ cài Box và `onebee-box` chạy bằng `C.UTF-8` dù người chạy đặt
`LANG=vi_VN` (Python hiểu là bảng mã TCVN) hay locale chưa tạo trên máy (`ansible-playbook` giả ghi lại locale hiệu lực).
`tests/box/test_onebee_ai_rag.py` kiểm dịch vụ Trợ lý AI thật (máy chủ HTTP trên cổng tạm, Ollama và cầu nối danh tính giả): phân đoạn tri thức,
lời nhắc có trích nguồn + dòng nhắc kiểm tra, nạp tri thức không trùng, kho khóa API chỉ lưu bản băm, từ chối khi thiếu `Remote-User`/khóa sai,
chỉ mở `/ai/hoi` và `/ai/tom-tat`. `tests/box/check-ai-chat-inside.sh` kiểm trên Box thật: tải model trả lời + model nhúng, nạp tri thức,
hỏi qua `/ai/hoi` và nhận câu trả lời tiếng Việt có nguồn tham khảo.
`tests/desktop/test_onebee_phien_ban.py`: phiên bản trong bộ cài Desktop, bộ cài Box và mục đầu nhật ký thay đổi phải trùng nhau và không thấp hơn tag mới nhất.
`tests/desktop/test_onebee_cam_nang.py`: phím tắt và tên gọi trong `onebee-cam-nang.json` khớp cấu hình máy (gschema, dconf, mục menu) và 5 tài liệu phát cho người dùng.
`tests/desktop/test_onebee_trung_tam.py`: phần logic của Trung tâm OneBee (`onebee-trung-tam`) không cần GTK: đọc cẩm nang phím tắt, thông tin đơn vị, dấu đã xem lần đầu, 6 ô trang Bắt đầu tham số dòng lệnh, đọc kết quả `onebee-chan-doan --json` và tóm tắt lỗi gửi kèm yêu cầu hỗ trợ.
`tests/desktop/test_onebee_bao_ho_tro.py`: lệnh `onebee-bao-ho-tro`: đọc địa chỉ biểu mẫu từ file cấu hình (từ chối địa chỉ lạ), điền sẵn tên máy/loại/mô tả có mã hóa phần trăm, cắt mô tả dài, báo rõ khi máy chưa nối Box, mở `xdg-open` giả.
`tests/desktop/test_onebee_nhac_sao_luu.py`: lệnh `onebee-nhac-sao-luu`: nhắc đúng khi quá 72 giờ chưa sao lưu và chỉ một lần mỗi ngày, im lặng khi chưa nối Box, sao lưu mới, file lỗi hoặc không có `notify-send` (đường dẫn thay bằng biến môi trường, `notify-send` giả).
`tests/box/check-rag-prompts.sh` và `tests/box/test_onebee_rag_prompts.py`: kiểm kho mẫu soạn văn bản và kho tri thức gốc, dịch vụ chỉ mở hai đường `/ai/hoi` và `/ai/tom-tat`,
lệnh `onebee-box nap-tri-thuc` nạp không trùng, role chép đúng thư mục mà container đọc và gắn thêm thư mục tri thức của đơn vị.
`tests/box/check-alerts.sh`: kiểm tra tính năng cảnh báo chủ động qua Telegram Bot và webhook động cơ quy trình (Node-RED).
`tests/box/check-offline-bundle.sh`: kiểm tra kịch bản đóng gói và cài đặt OneBee Box offline từ USB.
`tests/desktop/test_onebee_giao_dien_windows.py` (lớp `PhienLamViecMint`): kiểm tra các mặc định phiên làm việc trên Linux Mint 22.x (nguồn bộ gõ Cinnamon 6.6 và IBus, đồng hồ ngày/tháng/năm Việt Nam, nút Bắt đầu logo OneBee, chuyển hướng file gói Mint bằng `dpkg-divert` có điều kiện, tắt cửa sổ tự bật của trình cập nhật, chỉ bật timer dọn gói thừa khi có, hình nền màn hình đăng nhập LightDM).
Máy trạm đi công tác qua VPN (ADR 0008): `tests/box/test_onebee_tu_xa.py` (lệnh `duyet-tu-xa`, `thu-hoi-tu-xa`, `tu-xa`, `tu-xa-ap-dung`, tự thu hồi khi `thu-hoi-may` và khi quá hạn, cảnh báo trong `chan-doan`), `tests/desktop/test_onebee_chon_duong_box.py` (bắt tay TLS với CA ghim để chọn IP LAN hoặc IP VPN trong `/etc/hosts`), `tests/desktop/test_onebee_cong_tac.py` (lệnh `onebee-cong-tac bat/tat/xem`), và kịch bản C1–C11 trong `tests/box/run-box-test-in-systemd-container.sh` (tường lửa + Samba + `conntrack -D` thật qua cặp `veth` `tailscale0`).

## Container không kiểm được (kiểm trên máy thật)
Đã thử trên Box thật và máy Linux Mint thật (12/2026): cài đặt, máy trạm xin vào Box, sao lưu, Trợ lý AI đều đạt. Các phần container không thay được:
- Phiên đăng nhập Cinnamon thật: thanh bộ gõ, hình nền hiển thị, phím tắt đổi bộ gõ (Super + Space) có đụng phím của Cinnamon không.
- Phần cứng thật: wifi, máy in, máy cũ yếu; **tốc độ AI trên CPU/GPU thật** (ngưỡng tốc độ chỉ xét trên máy Box thật).
- Mạng LAN thật: truy cập Box từ máy khác, Samba từ Windows; gửi email qua máy chủ thư thật của đơn vị.
- Quản lý tập trung trên máy thật: SSH bật kiểu socket (ssh.socket) sau khi cài, cập nhật qua Wi-Fi, hỗ trợ từ xa qua Tailscale, phiên Cinnamon thật (hộp thoại, thông báo).
- Cài hàng loạt / Clonezilla.

## Kiểm trải nghiệm trên máy thật
Phiếu `docs/kiem-thu-trai-nghiem-may-that.md` (nhóm A–J) dành cho người ngồi trước máy Linux Mint 22.3 đã cài OneBee; kết quả lưu ở `reports/trai-nghiem/` theo mẫu trong `reports/trai-nghiem/README.md`.

## Đóng gói bản phát hành
```bash
scripts/dong-goi-ban-phat-hanh.sh 0.6.0     # cần: đã commit hết, phiên bản trong group_vars + changelog khớp
```
Ra `dist/onebee-os-<phiên-bản>.tar.gz`, `SHA256SUMS`, `ghi-chu-phat-hanh.md` (đính kèm khi tạo GitHub release).
Trước khi phát hành: giải nén gói ra thư mục khác, chạy `tests/desktop/run-desktop-test-in-mint-container.sh` từ trong đó.
