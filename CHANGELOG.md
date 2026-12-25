# Nhật ký thay đổi

## [Unreleased]

### Bảo mật
- Cầu nối dữ liệu, Trợ lý AI và kho tệp của Box: đóng kết nối khi trả lời mà chưa đọc hết thân yêu cầu. Nên chạy lại bộ cài Box để nhận bản vá.

### Sửa
- Kho tệp Box: tệp vượt giới hạn quét của ClamAV (quá nhiều mục hoặc quá nhiều lớp nén) trước đây được ghi là sạch dù chưa quét hết;
  nay bị từ chối (`422`) và không lưu. Tệp quét quá 20 giây trả `503` để gửi lại. Bộ cài cần chạy lại trên Box để nhận bản sửa.
- Kho tệp Box: tệp gửi cùng lúc được gom vào chung một lượt quét thay vì mỗi tệp một lượt (#84). Vẫn chỉ một `clamscan` chạy tại một thời điểm;
  chỉ đúng tệp nhiễm trong lượt bị chặn. Tệp chờ quét nằm trên ổ, không nằm trong RAM.
- Kho tệp Box: tệp rỗng trả `400`; một người gửi quá 5 tệp cùng lúc trả `429`; cả Box quá 40 tệp trả `503`. Tệp dở dang của lượt bị ngắt được
  dọn khi dịch vụ khởi động. `/suc-khoe` báo lỗi khi bộ kiểm dịch bị kẹt.
- Kho tệp Box: tệp đặt mật khẩu (PDF, Word, Excel, LibreOffice) vẫn gửi được nhưng ghi `ENCRYPTED` (chưa kiểm được bên trong) thay vì ghi là sạch.
  Tệp có gói RAR bên trong bị từ chối (`422`). Vùng cách ly giữ tối đa 1 GB. Lược đồ mới: `010-tep-dat-mat-khau.sql`.
- Bảng điều hành báo "đang tải lên và kiểm dịch" khi gửi đơn có tệp đính kèm.

## [2.3.4] — 05/12/2026 — Tài liệu khớp mã, việc còn mở trên Issues

Chỉ đổi tài liệu, kiểm thử và CI; không đổi bộ cài, không cần nâng cấp.

### Thêm
- Bài kiểm `tests/test_tai_lieu_dong_bo.py` (chạy trong CI): mọi liên kết nội bộ trong tài liệu trỏ tới tệp có thật, ROADMAP đủ mọi bản đã
  phát hành, README và hướng dẫn A–Z ghi đúng phiên bản, phiên bản thành phần trong `LICENSES.md` khớp image đã ghim, ADR đã làm không còn
  ghi "đề xuất". Chạy được cả trong gói phát hành đã giải nén.
- `scripts/kiem-commit.sh` (chạy trong CI): commit mới từ `v2.3.3` và tiêu đề PR phải theo Conventional Commits; Renovate đặt tiêu đề cùng
  quy ước. [CONTRIBUTING.md](CONTRIBUTING.md) giải thích commit phát hành cũ dạng `2.3.2: …`.
- Việc còn mở (bảo mật, thử trên máy thật, kho tệp, cổng API, định hướng) thành issue có nhãn và milestone, mỗi issue ghi nguồn;
  [ROADMAP.md](ROADMAP.md), [kiến trúc](docs/kien-truc-dx-os.md) và [rà soát bảo mật](docs/tong-ket-ra-soat-bao-mat.md) trỏ tới issue.

### Tài liệu
- ROADMAP liệt kê đủ các bản 2.0.1 → 2.3.4 và bỏ câu việc trước hạn nộp đã cũ; ADR 0006, 0009 ghi "Đã chấp nhận" kèm bản phát hành đầu tiên.
- [Tổng kết rà soát bảo mật](docs/tong-ket-ra-soat-bao-mat.md) cập nhật theo 2.3.3: các script Docker lồng nay chạy trong CI Box,
  N2, N4, N6, F9 đã đóng, bỏ mục của Open WebUI và Tailscale đã gỡ, bỏ liên kết tới tệp không còn trong kho mã.

## [2.3.3] — 05/12/2026 — Giấy phép từng tệp đủ hơn, dữ liệu nội bộ thôi công khai

Không đổi chức năng. Nâng cấp không bắt buộc; nếu chạy lại bộ cài Box, lượt đầu dựng lại image kiểm dịch ClamAV (cần Internet,
vài phút) và khởi động lại tường lửa một lần.

### Đổi
- Câu trả lời model, phiếu chấm tay, báo cáo chấm Trợ lý AI, bộ 40 câu chấm, phiếu thử nội bộ, tài liệu kinh doanh và hồ sơ hội thi
  thôi nằm trong kho mã công khai (giữ riêng trên máy nhóm). Công cụ chấm ghi kết quả ra thư mục riêng nằm trong `.gitignore`;
  CI kiểm công cụ chấm bằng bộ câu mẫu `tests/ai/bo-cau-hoi-mau.yaml` (#72, #73).
- 19 tệp cấu hình do dự án viết (đơn vị systemd, `ansible.cfg`, `inventory.ini`, fontconfig, `.xcd` LibreOffice, Plymouth, gschema,
  Dockerfile, `.desktop`, cấu hình lint) có thêm dòng `SPDX-License-Identifier: MIT`; bài kiểm giấy phép bao thêm các loại tệp này
  để CI chặn tệp mới thiếu dòng.

### Sửa
- Gói phát hành kèm `requirements-dev.txt`, `docs/project-changelog.md`, `docs/kiem-thu-trai-nghiem-may-that.md`, `CODE_OF_CONDUCT.md`
  và `reports/` (mẫu báo cáo chạy thử) mà README và tài liệu trỏ tới:
  giải nén ra ngoài kho mã, `pip install -r requirements-dev.txt` rồi chạy được trọn bài kiểm đơn vị; bài kiểm cẩm nang và dữ liệu bỏ qua
  tệp gói không kèm (`docs/thuong-mai/`, `.github/`) chỉ khi chạy ngoài kho git.

### Tài liệu
- Đã thử trên Box thật và máy Linux Mint thật (12/2026): cài đặt, máy trạm xin vào Box, sao lưu, Trợ lý AI đều đạt. Tài liệu bỏ các
  dòng "chưa thử trên máy thật"; [docs/kien-truc-dx-os.md](docs/kien-truc-dx-os.md) có lại câu nói rõ phần nào mới là định hướng và
  mục **Giới hạn đã biết** (mỗi lượt quét ClamAV khoảng 10 giây).
- [Bảng tự chấm PoF](docs/olp-2026-tu-cham-pof.md) ghi lệnh đóng gói và bản phát hành 2.3.3, số tệp có SPDX.

## [2.3.2] — 30/11/2026 — Hướng dẫn cài và trang chủ Box theo giao diện mới

### Sửa
- Trang chủ Box và lời dặn của Trợ lý AI thôi bảo nhân viên mở cửa sổ dòng lệnh gõ `hoi` hay nhờ quản trị lấy lại tệp: dùng nút
  **Trợ lý AI** và **Trung tâm OneBee → Lấy lại tệp**; thẻ Trợ lý AI trên trang chủ không còn hiện tên nút như tiêu đề thứ hai (#70).
- Hướng dẫn cài máy trạm, cài hàng loạt, tự thử trên máy ảo đi theo luồng máy xin vào Box và quản lý duyệt trên web; hướng dẫn cài Box
  khai 3 giá trị, bật HTTPS ngay cho Box mới, sao lưu mặc định vào ổ Box; bỏ phần còn sót của biểu mẫu và giao diện Trợ lý cũ;
  ảnh trang chủ Box chụp lại (#70).


## [2.3.1] — 30/11/2026 — Trợ lý AI trên web, đổi mật khẩu, tài liệu không dòng lệnh

### Thêm
- Nút **Trợ lý AI** (Trung tâm OneBee, menu) mở thẳng khu Trợ lý AI của Sổ điều hành trên trình duyệt thay cho hướng dẫn gõ lệnh `hoi`;
  nút **Đổi mật khẩu** ở trang Cần giúp đỡ của Trung tâm OneBee và ở đầu Sổ điều hành, kèm chú thích tiếng Việt cho các ô tiếng Anh (#67).
- Tài liệu chia hai bộ: **dùng hằng ngày** (nhân viên, quản lý: chỉ bấm chuột, có ảnh chụp thật) và **kỹ thuật** (lệnh). Tài liệu mới
  [quan-tri-don-vi.md](docs/huong-dan/quan-tri-don-vi.md); phần lệnh của bốn tài liệu cũ chuyển sang các tệp `docs/huong-dan/ky-thuat-*.md`.
- Bài kiểm `tests/test_khong_dong_lenh.py` (chạy trong CI) chặn dòng lệnh lọt vào tài liệu dùng hằng ngày và chặn chữ `sudo`, `onebee-box`
  trên giao diện web, Trung tâm OneBee, cẩm nang phím tắt.

### Sửa
- Trang chủ Box và trang hướng dẫn cài chứng chỉ không còn bảo người dùng gõ lệnh để xem vân tay chứng chỉ.

## [2.3.0] — 30/11/2026 — Quản trị đơn vị bằng chuột, nhân viên tự lấy lại tệp

### Thêm
- **Trang Quản trị đơn vị** (`/so-dieu-hanh/quan-tri/`, chỉ quản lý và kỹ thuật, đăng nhập hai lớp): thêm, xóa người, cấp lại mật khẩu,
  xem mã xác minh; tạo, sửa phòng ban, chuyển máy giữa phòng, đổi mật khẩu thư mục phòng; cập nhật, đẩy lại cấu hình, thu hồi máy trạm;
  sao lưu ngay, lấy lại thư mục phòng; cài email và Telegram kèm gửi thử; nhật ký ai làm gì. Box tự xác minh lại phiên đăng nhập trước
  mỗi việc và chỉ nhận danh sách việc cho phép. Nút **Quản trị đơn vị** ở đầu Sổ điều hành (#60, #65).
- **Nhân viên tự lấy lại tệp lỡ xóa** trong Trung tâm OneBee (trang *Lấy lại tệp*): chọn ngày sao lưu, tìm theo tên, tích tệp; tệp về
  `~/Đã lấy lại/`, không ghi đè tệp đang có, không thấy tệp của người khác, không cần mật khẩu quản trị (#61, #65).
- Nút **Kích hoạt bằng mã** (làm việc từ xa) không còn đòi mật khẩu quản trị với nhân viên thường (#61, #65).

### Sửa
- **Docker trên Box dùng dải mạng riêng** `10.213.0.0/16` (cầu `10.212.0.1/24`): Box nối vào wifi phát từ điện thoại (`172.20.10.x`)
  hay router dùng dải 172.x vẫn vào được. Đổi được bằng `onebee_box_docker_dai`, `onebee_box_docker_cau`; bộ cài dừng kèm hướng dẫn khi dải
  trùng mạng Box đang nối. **Nâng cấp từ 2.2.0: dịch vụ gián đoạn vài phút trong lượt cài đầu** vì mạng của Docker được tạo lại (#63).
- Làm việc từ xa và máy xin vào: vài thao tác liên tiếp không còn làm bộ theo dõi yêu cầu của Box ngừng hẳn; yêu cầu tới lúc Box đang bận
  được xử lý ngay thay vì chờ 2 đến 15 phút (#62).
- Bộ kiểm Box đầy đủ chạy hết các mục máy đi công tác (bản 2.2.0 dừng giữa chừng vì sai tên cổng mạng trong bài kiểm) (#64).

## [2.2.0] — 29/11/2026 — Máy trạm đi công tác qua NetBird và giao diện 0 dòng lệnh

### Thay đổi
- **Chuyển kết nối máy trạm đi công tác từ Tailscale (`tailscale0`) sang NetBird (`wt0`, dải `100.64.0.0/10`)**:
  - Hợp lệ dùng thương mại với chi phí 0 đồng; chuỗi tường lửa `ONEBEE-VPN` trên `wt0` thay thế và tự dọn sạch `ONEBEE-TAILSCALE` cũ.
  - Thống nhất địa chỉ Box theo `BOX_TEN` (`box.<mã>.onebee.internal`) cho cả LAN lẫn VPN khi đã bật HTTPS: chuyển LAN ↔ VPN không hỏi lại mật khẩu Samba; `/mnt/phongban`, lối tắt chia sẻ, kho sao lưu `RESTIC_REPOSITORY` và lệnh `hoi` giữ nguyên một địa chỉ.
  - Hạn duyệt mặc định là **14 ngày** (chọn nhanh `7 / 14 / 30` ngày trên web; CLI vẫn giữ `--ngay 0` khi cần không hạn); bổ sung lệnh `sudo onebee-box don-tailscale` để gỡ Tailscale cũ khỏi Box (từ chối chạy nếu phiên hiện tại đang đi qua `tailscale0`).
  - Chuyển script hỗ trợ cài máy từ xa `scripts/mo-truy-cap-tu-xa.sh` sang NetBird (`netbird ssh` cổng `22022` + GNOME RDP cổng `3389`, `--tat` gỡ sạch khi xong).

### Thêm
- **Giao diện 0 dòng lệnh cho nhân viên và quản lý**:
  - **Trung tâm OneBee (`onebee-trung-tam`)** thêm thẻ **Làm việc từ xa**: nhân viên không có `sudo` xem được đường kết nối (LAN / VPN), trạng thái NetBird và số ngày còn lại (từ `TU_XA_HET_HAN` qua `/var/lib/onebee/tu-xa-trang-thai.json` quyền `0644`), bấm *Xin làm việc từ xa* (mở thẳng Sổ điều hành `?khu=tu-xa&may=<tên>`) hoặc *Kích hoạt bằng mã* (chạy qua `pkexec`, khóa chỉ qua tệp `0600`).
  - **Sổ điều hành → `[M] Máy trạm`**: nhân viên gửi yêu cầu làm việc từ xa tại khu riêng; quản lý/kỹ thuật sau đăng nhập 2 lớp TOTP xem danh sách máy công tác, duyệt (`7 / 14 / 30` ngày), gia hạn, từ chối và bấm *Khóa từ xa ngay* thông qua Authelia → Caddy (`/tu-xa/webhook/onebee-tu-xa-xin`, `/quy-trinh/webhook/*`) → Node-RED → dịch vụ root `onebee-tu-xa-xu-ly.{path,service,timer}`.
- **Tự động hóa NetBird REST API**:
  - `sudo onebee-box dat-khoa-netbird` và mô-đun `onebee-netbird-api.py`: khi duyệt máy, Box tự cấp Setup Key dùng 1 lần đẩy qua LAN (`dong-bo-may-tram.yml`, lưu tạm `/run/onebee-tu-xa-khoa.key` quyền `0600` và xóa ngay sau `netbird up` kể cả khi lỗi) hoặc hiển thị mã kích hoạt 1 lần trên Sổ điều hành khi máy ở ngoài LAN.
  - Khi thu hồi hoặc quá hạn, Box luôn áp dụng tường lửa, nạp lại Samba và cắt kết nối đang mở (`conntrack -D`) **trước** khi gọi API xóa peer (fail-closed).
- Cập nhật [ADR 0008](docs/adr/0008-may-tram-di-cong-tac-qua-vpn.md) và 6 tài liệu hướng dẫn ([may-tram-di-cong-tac.md](docs/huong-dan/may-tram-di-cong-tac.md), [truy-cap-tu-xa-khi-cai-may.md](docs/huong-dan/truy-cap-tu-xa-khi-cai-may.md), [cai-dat-onebee-box.md](docs/huong-dan/cai-dat-onebee-box.md), [huong-dan-cai-dat-tu-a-den-z.md](docs/huong-dan/huong-dan-cai-dat-tu-a-den-z.md), [quan-ly-may-tram.md](docs/huong-dan/quan-ly-may-tram.md), [16-workflow-2-phan-he.svg](docs/huong-dan/anh/16-workflow-2-phan-he.svg)).

### Lưu ý khi nâng cấp từ 2.1.x
- Khi chạy `sudo onebee-box dong-bo-may`, máy trạm tự đăng xuất/gỡ Tailscale cũ và cài sẵn NetBird ở trạng thái tắt mặc định (`disabled`/`inactive`), không ngắt kết nối máy đang đi công tác.
- Trên Box nâng cấp, tường lửa tạm giữ lọc cả `tailscale0` song song với `wt0` cho tới khi kỹ thuật nối LAN hoặc NetBird rồi chạy `sudo onebee-box don-tailscale`.
- Biến cấu hình máy kỹ thuật đổi sang `onebee_box_vpn_ky_thuat` (vẫn đọc tương thích `onebee_box_tailscale_cho_phep` kèm cảnh báo).

### Đã kiểm
- Trong container `onebee-kiem-thu:24.04`: `tests/box` 517 bài ĐẠT (`skipped=101` bài Node/Caddy chạy riêng), `tests/desktop` 292 bài ĐẠT (`skipped=4`), `check-diagnosis.sh` và `check-chan-doan-may-tram.sh` 0 mục không đạt; Node.js v24.12.0 + Python 3.11: 122 bài ĐẠT (0 bỏ qua); Jinja (35 mẫu), SPDX MIT (232 tệp), `shellcheck`, `yamllint`, `ansible-lint` (`box`: 20 tệp, `desktop`: 24 tệp) đều 0 lỗi.
- Trên hai VM VMware Fusion thật (`Ubuntu Server 24.04.5` + `Linux Mint 22.3` `kt-01`): nâng cấp Box & `dong-bo-may kt-01` lần 2 đạt `changed=0 failed=0`; `don-tailscale` 2 lần sạch; luồng E2E thật qua Authelia 1 lớp/2 lớp TOTP + Caddy + Node-RED + `systemd.path` (`XIN`/`TU_CHOI`/`DUYET` 7→14 ngày/`THU_HOI` cắt ngay cổng `443`/`445` trên `wt0`), `onebee-trung-tam --tu-kiem`, và bộ lệnh P5 cài thật trên Box đều đạt (`plans/reports/261129-kiem-thu-netbird-ket-noi-tu-xa.md`).

## [2.1.1] — 20/11/2026 — Box nâng cấp từ 2.0.x nhận đủ luồng xin vào

### Sửa
- **Box nâng cấp từ 2.0.x lên 2.1.0 không nhận 5 điểm nhận mới của Node-RED** (xin vào, mở cam kết, hỏi kết quả, danh sách
  máy xin vào, duyệt máy): máy trạm chạy `onebee-xin-vao` nhận 404 và thẻ [M] Máy trạm không có dữ liệu. Bộ cài chỉ chép
  `flows.json` khi Box chưa có (để giữ luồng người dùng đã sửa), nên Box cũ không bao giờ nhận điểm nhận mới. Nay bộ cài bổ sung
  các nút OneBee còn thiếu (so theo id) vào luồng đang chạy rồi khởi động lại Node-RED; nút đã có, kể cả nút người dùng đã sửa,
  giữ nguyên. Box cài mới không bị ảnh hưởng. Tìm ra khi thử 2.1.0 trên Box thật nâng cấp từ 2.0.3.
- Máy trạm bỏ dở `onebee-xin-vao` sau khi đã hiện mã (Ctrl+C, gõ sai mã, mất điện) rồi xin lại cùng tên thì bị 409, phải bấm
  Từ chối yêu cầu cũ trên Box. Nay xin lại từ cùng địa chỉ thì Box thay yêu cầu cũ chưa duyệt (mã cũ mất hiệu lực theo); cùng tên
  từ máy khác, hoặc yêu cầu đang được cấp, vẫn bị chặn.
- `onebee-sao-luu` trên máy trạm chạy theo lịch (không có HOME) báo "unable to open cache" và phải đọc lại chỉ mục từ Box mỗi lần;
  nay dùng bộ nhớ đệm riêng `/var/cache/onebee-sao-luu`.

### Đã kiểm
- Trên máy ảo VMware: Box nâng 2.0.3 → 2.1.0 → bản sửa, máy Linux Mint 22.3 xin vào, so mã, duyệt bằng trình duyệt thật (đăng nhập
  hai lớp), tự cài, gắn `/mnt/phongban` (SMB 3.1.1 mã hóa), cài phần mềm của phòng, phòng khác không vào được và không thấy,
  từ chối kèm lý do, sao lưu và khôi phục theo phòng. Box và máy trạm cài lại `changed=0 failed=0`.

## [2.1.0] — 19/11/2026 — Phòng ban, máy trạm xin vào Box, sao lưu vào ổ Box

### Thêm
- **Phòng ban**:
  - Tạo phòng ban trên Box bằng `sudo onebee-box them-phong <mã> "<tên>" [gói…]`.
  - Mỗi phòng có thư mục Samba riêng `\\<Box>\pb-<mã>` với tài khoản và mật khẩu riêng; phòng khác không vào được và không thấy cả tên.
  - Mỗi phòng có danh sách phần mềm riêng, được cài sẵn lên máy của phòng.
  - Máy trạm gắn thư mục phòng tại `/mnt/phongban` và có lối tắt trong menu.
  - Thêm các lệnh `danh-sach-phong`, `chuyen-phong`, `xoa-phong` (giữ dữ liệu) và `doi-mat-khau-phong` (khi mất máy).
  - `them-may <tên> [<mã>]` nhận thêm phòng.
- **Máy trạm xin vào Box, duyệt trên web**:
  - Trên máy trạm, `sudo ./desktop/onebee-xin-vao` tự tìm Box trong LAN và gửi yêu cầu.
  - Máy trạm và web Box cùng hiện một mã đối chiếu 6 số. Quản trị so mã, chọn phòng rồi bấm Duyệt ở thẻ **[M] Máy trạm** của Sổ điều hành.
  - Box cấp khóa như `them-may` và gửi cấu hình đã mã hóa riêng cho máy đó; máy tự cài, không còn chép `may-tram.env` bằng tay.
  - Duyệt trên dòng lệnh: `xin-vao`, `duyet-may`, `tu-choi-may`.
  - Chi tiết: `docs/huong-dan/phong-ban-va-may-xin-vao.md`, ADR 0009.
- **Sao lưu theo phòng**:
  - Đêm 23:00, Box chụp mỗi phòng một bản riêng (nhãn `phong-<mã>`).
  - `sudo onebee-box khoi-phuc-phong <mã>` lấy lại riêng một phòng vào thư mục `khoi-phuc-<ngày-giờ>` của phòng đó.
  - `khoi-phuc-toan-bo` lấy lại mọi phòng.
  - Sao lưu `/home` của máy trạm có thêm nhãn phòng.

### Thay đổi
- **Sao lưu Box mặc định vào ổ dữ liệu của Box** (`/srv/onebee/sao-luu/restic-box`): bộ cài tự tạo kho sao lưu, Box sao lưu 23:00
  ngay từ đêm đầu mà không cần gắn ổ. Ổ sao lưu ngoài thành **phương án phụ**, bật bằng `onebee_box_backup_o_ngoai: true`
  (giữ nguyên cách làm cũ: chưa gắn ổ thì không sao lưu). Ở mặc định, ổ dữ liệu đã dùng trên 90% thì lần sao lưu dừng để không
  làm đầy ổ; `chan-doan` và trang chủ báo nơi lưu. Box nâng cấp mà đang có kho cũ ở ổ ngoài: bộ cài nhắc đặt cờ nếu muốn giữ ổ ngoài.
  Giới hạn: ở mặc định, hỏng ổ Box là mất cả bản sao lưu Box.

## [2.0.3] — 18/11/2026 — Tường lửa Box theo kịp khi đổi mạng

### Sửa
- Tường lửa Box: Box đổi mạng khi đang chạy (đổi router, DHCP sang dải khác, chuyển máy ảo sang mạng khác) mà không
  khởi động lại thì quy tắc vẫn giữ mạng LAN cũ, **mọi máy trong mạng mới bị chặn, kể cả SSH**, tới khi khởi động lại.
  Bộ hẹn giờ mới `onebee-tuong-lua-kiem-mang.timer` kiểm mỗi phút và dựng lại tường lửa theo mạng mới (không có lúc hở).
  Không áp dụng khi đã khai `onebee_box_lan_cho_phep` (danh sách cố định).
- Bài kiểm lược đồ CSDL: thỉnh thoảng báo không đạt dù kết quả đúng, vì `pg_restore -l | grep -q` dưới `pipefail`
  làm `pg_restore` nhận SIGPIPE khi `grep` thoát sớm; nay đọc trọn mục lục rồi mới so.

### Tài liệu
- Hướng dẫn từ A đến Z (Phần 9) và hướng dẫn cài Box: thêm cách xử lý khi **thay router hoặc Box đổi IP**. Sửa chỗ ghi sai
  "CA mới tự đẩy xuống máy trạm": sau khi xoay CA phải chạy `sudo onebee-box dong-bo-may --tat-ca` để máy trạm nhận IP và CA mới.

## [2.0.2] — 18/11/2026 — Cài lại Box không còn thay đổi

### Sửa
- Bộ cài Box: tác vụ tạo thư mục dữ liệu và tác vụ giữ quyền thư mục chữ ký ClamAV đặt quyền qua lại
  (`root:root` ↔ UID 1000), nên **lần cài thứ hai luôn báo changed** và bài kiểm Box dừng ở mục idempotent.
  Nay cả hai dùng cùng một nguồn giá trị (UID 1000, user `clamav` trong image); chạy lại bộ cài báo `changed=0`.

## [2.0.1] — 18/11/2026 — Sửa quyền cập nhật chữ ký ClamAV
Bản vá nhỏ sau khi kiểm thử 2.0.0 trên máy ảo Linux.

### Sửa
- Bộ cài: bước tải chữ ký ClamAV lần đầu luôn thất bại với `Can't create freshclam.dat in /var/lib/clamav`
  vì thư mục `/srv/onebee/clamav` thuộc `root:root` còn `freshclam` trong image tự hạ xuống user `clamav` (UID 1000).
  Thư mục chữ ký nay thuộc UID 1000 để tải và cập nhật về sau chạy được; kho tệp vẫn chỉ đọc thư mục này.
- Bài kiểm kho–kế toán: so sánh số tiền theo hai chữ số thập phân (`round(no, 2)`/`round(co, 2)`), trước đây
  bên không phát sinh in `0` thay vì `0.00` làm bài kiểm dừng giữa chừng dù số liệu đúng.
- Bài kiểm kho–kế toán: khởi động lại Authelia trước khi tạo tài khoản kiểm, tránh lỗi lớp hai TOTP (429) khi chạy
  liên tiếp; đặt `ONEBEE_TEST_GIU_AUTHELIA=1` để bỏ qua.
- Bài kiểm hỗ trợ từ xa: luôn đặt `ONEBEE_TEST_BUS_SOCKET` nên kịch bản "không có GNOME" không còn phụ thuộc máy
  đang chạy có sẵn socket D-Bus hay không.

## [2.0.0] — 18/11/2026 — Sổ kho, kế toán và máy trạm đi công tác
Bản lớn: lược đồ CSDL mới cho kho và kế toán, hai nhóm người dùng mới, luật duyệt đơn đổi.

### Lưu ý khi nâng cấp từ 1.3.x
- Duyệt đơn hàng nay trừ tồn kho và ghi bút toán, nên mặt hàng trong đơn phải có trong danh mục kho. Đơn đang chờ duyệt ghi mặt hàng chưa có trong danh mục sẽ bị chặn khi duyệt (`mat_hang_chua_co`): thủ kho thêm mặt hàng và nhập tồn trước, rồi quản lý duyệt lại.
- Thêm hai nhóm `thu_kho` và `ke_toan` (đăng nhập hai lớp, cần mã TOTP). Tạo tài khoản bằng `sudo onebee-box them-nguoi <tên> thu_kho|ke_toan`.
- Bộ cài kết xuất CSDL ra `postgres-ket-xuat/truoc-luoc-do-<tệp>.dump` trước khi áp từng tệp lược đồ mới; chạy lại bộ cài lần 2 vẫn `changed=0`.

### Kho và kế toán trên Box (lõi DX-OS)
Đã chạy thử trên Box thật 192.168.100.127 (`check-kho-ke-toan.sh local` đạt toàn bộ) và kiểm giao diện bằng trình duyệt tự động 16/16 nút; cài lại `changed=0`.
#### Thêm
- Lược đồ `006-kho-va-ke-toan.sql`: danh mục mặt hàng (thẻ kho), phiếu nhập/xuất kho, hệ thống tài khoản, nhật ký kép
  (`but_toan`, `but_toan_dong`), khung nhìn `ton_kho`, `so_kho`, `so_nhat_ky`, `bang_can_doi`.
- Duyệt đơn hàng tự sinh phiếu xuất kho và bút toán doanh thu (Nợ 131 / Có 511) + giá vốn (Nợ 632 / Có 156)
  trong cùng giao dịch; tồn không đủ thì chặn duyệt kèm lời báo tiếng Việt (khoá dòng thẻ kho khi xuất).
- Hàm `them_nhap_kho`: một giao dịch gồm phiếu nhập, giá vốn bình quân gia quyền và bút toán Nợ 156 / Có 111.
- Vai trò `thu_kho`, `ke_toan` (hai lớp TOTP) trong Authelia, cầu nối danh tính và PostgreSQL; `onebee-box them-nguoi`
  nhận thêm hai nhóm.
- Sổ điều hành thêm khu **Kho** (tồn, nhập kho, thẻ kho, sổ kho) và khu **Kế toán** (nhật ký, bảng cân đối);
  biểu mẫu đơn hàng chọn mặt hàng từ danh mục; mỗi sổ có nút xuất CSV (UTF-8 BOM, phân cách `;`) lọc theo ngày.
- Dữ liệu mẫu của bản chạy thử có mặt hàng, tồn đầu kỳ và bút toán mở kho cân.
- Tài liệu `docs/huong-dan/dung-so-kho-va-ke-toan.md`; bài kiểm Box `tests/box/check-kho-ke-toan.sh`.
#### Bảo mật
- RLS bật và ép trên mọi bảng mới; chứng từ kho và bút toán chỉ sinh qua hàm nội bộ/trigger, không cấp INSERT bảng thô.
- Hàm ghi bút toán và trigger không cấp EXECUTE cho vai trò nào; nhân viên và thủ kho không đọc được sổ kế toán (403).
- Lược đồ 009 siết quyền thẻ kho xuống mức cột: giá vốn chỉ do hàm nhập kho ghi; nhân viên không đọc giá vốn/giá bán.
#### Sửa sau rà soát
- Doanh thu bút toán do CSDL tính bằng số lượng × đơn giá; đơn gửi lệch thành tiền hoặc ghi tên mặt hàng khác thẻ kho bị chặn khi duyệt.
- Nhập kho khoá thẻ kho trước khi đọc tồn và cộng dồn theo mặt hàng, tính đúng giá vốn bình quân khi một phiếu có nhiều dòng.
- Xuất CSV tải đủ theo trang (trần 20.000 dòng, báo rõ khi chạm trần) và chặn ô bắt đầu bằng ký tự công thức.
- Script đặt lại dữ liệu mẫu có dấu chế độ demo và chỉ xoá chứng từ trong phạm vi của đơn bị đặt lại.
- Kế toán mở được khu Kho ở chế độ chỉ đọc để đối chiếu tồn với tài khoản 156.

### Sửa
- `onebee-box chan-doan` không còn cảnh báo giả "Chứng chỉ HTTPS còn 0 ngày" khi bật HTTPS: chứng chỉ do Caddy cấp sống 12 giờ và tự gia hạn, nay chỉ cảnh báo khi còn dưới một phần ba thời hạn (tối đa 15 ngày).
- `hoi` báo "Không kết nối được OneBee Box" trong khoảng 10 giây khi không tới được Box, thay vì im lặng tới 5 phút; câu trả lời dài của Trợ lý AI vẫn nhận đủ.
- Kho tệp ghi thời gian từng chặng (đọc, quét, lưu, metadata) cho mỗi lượt tải lên và ghi một dòng gọn khi máy khách bỏ đi trước khi có trả lời, để chẩn đoán các lượt tải lên chậm.

### Máy trạm đi công tác kết nối Box từ xa (ADR 0008)
Đã kiểm bằng unit test, CI `box=true` (kịch bản C1 đến C11 với `tailscale0` giả) và trên Box thật, máy Mint thật, tailnet thật (T1 đến T12, `plans/reports/261117-kiem-thu-may-di-cong-tac.md`).
- Box duyệt từng máy qua Tailscale, chỉ cổng 443, 445, 8000: `onebee-box duyet-tu-xa <máy> [--ngay N]`, `thu-hoi-tu-xa`, `tu-xa`, `tu-xa-ap-dung`. Lượt mặc định không hạn; có `--ngay` thì bộ hẹn giờ 15 phút tự thu hồi. `thu-hoi-may` thu hồi luôn quyền từ xa.
- Thu hồi và hết hạn cắt cả kết nối đang mở (`conntrack -D` sau khi tường lửa đã đóng). Samba nhận đúng IP đã duyệt và IP máy kỹ thuật qua Tailscale.
- Máy đã đi mà chưa chuẩn bị: `onebee-cong-tac bat --box-tu-xa <IP>` ghi địa chỉ VPN của Box và đổi kho sao lưu sang tên Box, sao lưu chạy được qua VPN.
- Máy trạm tự chọn đường tới Box: thấy Box thật trong LAN (bắt tay TLS với CA đã ghim) thì dùng IP LAN, không thì IP VPN; tự chạy khi đổi mạng và mỗi 5 phút. Lệnh `onebee-cong-tac bat|tat|xem`.
- `chan-doan` báo số máy đang được duyệt, cảnh báo lượt không hạn quá 30 ngày, Tailscale chưa nối, Tailscale SSH đang bật.
- Sửa: `onebee-tuong-lua bat` dựng bộ luật mới trước rồi mới gỡ bộ cũ, không còn khoảng kết nối mới lọt qua không bị lọc trong lúc dựng lại.
- Hướng dẫn mới `docs/huong-dan/may-tram-di-cong-tac.md`.

## [1.3.1] — 17/11/2026 — Sửa cảnh báo giả của Node-RED
- Sửa: `onebee-box chan-doan` không còn báo `onebee-quy-trinh` "không khỏe (unhealthy)" khi dịch vụ vẫn chạy bình thường. Dịch vụ dùng kiểm tra mặc định của image (đọc `/data/settings.js`) trong khi cấu hình nằm ở `/cau-hinh`; nay có `healthcheck` riêng gọi đúng cổng 1880 của trình soạn luồng. Đã thử trên Box thật.
- Tài liệu: hướng dẫn cài A đến Z gộp toàn bộ ảnh chụp thật (máy trạm sạch, Box trước và sau nâng cấp) vào một tệp.

## [1.3.0] — 17/11/2026 — Lõi DX-OS open-core
Thay đổi của lõi DX-OS dự thi OLP 2026. Đã kiểm bằng CI `box=true` trên Docker lồng và một lượt trên máy ảo VMware; **chưa thử trên Box thật**.
- Động cơ quy trình Node-RED 5.0.9 thay n8n: luồng duyệt đơn, email báo cáo, nhắc hạn; trình soạn luồng có mật khẩu riêng ở lớp hai.
- Kho tệp SeaweedFS 4.53 và kiểm dịch ClamAV 1.5.4 (image dựng cục bộ bỏ `libclamunrar`): tải lên 10 MB, quét từng lượt, tệp nhiễm bị cách ly.
- Trợ lý AI RAG trên lõi, gỡ Open WebUI: `/ai/hoi`, `/ai/tom-tat`, khóa riêng `obk-` cho từng người và từng máy trạm.
- Ứng dụng Sổ điều hành H-P-D-I: gửi đơn kèm tệp, hàng đợi duyệt, bảng điều hành, tóm tắt tuần, chặn tự duyệt.
- Bản chạy thử công khai: dữ liệu mẫu, tự đặt lại lúc 03:00, thanh thông báo.
- Giấy phép từng tệp và đóng gói: mọi tệp mã có dòng `SPDX-License-Identifier: MIT` (`scripts/chen-giay-phep.py`, chạy lại không chèn trùng; CI chạy `--kiem` chặn tệp mã mới thiếu giấy phép); nhật ký thay đổi ra gốc repo (`CHANGELOG.md`); gói phát hành đóng kèm `LICENSE`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`; `scripts/dong-goi-ban-phat-hanh.sh X.Y.Z-dev` đóng gói thử từ mục `[Unreleased]`.
- Tài liệu và hồ sơ nộp bài: kiến trúc ba tầng DX-OS, ROADMAP, đặc tả API, bảng tự chấm PoF, kịch bản trình diễn và thư nộp bài.
- Giao diện tối giản: trang chủ Box, hình nền và màn hình khởi động Plymouth cho máy trạm.

### Dữ liệu cấu trúc: PostgreSQL và API tự sinh (lõi DX-OS, ADR 0006)
Đã kiểm bằng unit test và `check-csdl-rls.sh` (PostgreSQL thật từ image đã ghim, chạy trong CI); bộ kiểm Box (`check-du-lieu-qua-cong.sh`,
bài khôi phục toàn bộ) chạy trên máy ảo VMware `onebee-kiem-box`. Chưa thử trên Box thật.
#### Thêm
- Role `box-du-lieu`: PostgreSQL 18.7 + pgvector 0.8.7, PostgREST 16.5 sau cầu nối danh tính (`/api/<bảng>`); lược đồ `onebee`
  (đơn hàng có duyệt, yêu cầu/xử lý hỗ trợ, khảo sát ẩn danh, tình trạng máy trạm) áp dụng có ghi sổ (`onebee.lich_su_luoc_do`).
- `onebee-box chuyen-du-lieu`: nạp sổ CSV/JSON cũ vào CSDL, chạy lại chỉ nạp dòng mới; `bao-cao-tuan` đọc từ CSDL.
- `chan-doan`: PostgreSQL nhận kết nối, PostgREST trả lời, kết xuất CSDL không cũ quá 48 giờ.
#### Bảo mật
- Phân quyền tới cấp dòng (RLS bật và ép trên mọi bảng); không có vai trò ẩn danh; không ai tự duyệt đơn của mình (ràng buộc trong CSDL).
- PostgreSQL và PostgREST không công bố cổng, bỏ capability; mạng riêng: chỉ cầu nối tới được PostgREST, chỉ PostgREST tới được PostgreSQL.
- Sao lưu kết xuất CSDL trước khi tạm dừng dịch vụ; `xoay-khoa --box` đổi mật khẩu CSDL bằng `ALTER ROLE` trước khi ghi tệp bí mật.

### Đăng nhập một lần và cổng API (lõi DX-OS, ADR 0006)
- Dịch vụ định danh Authelia 4.39.28 (role `box-dinh-danh`): nhóm `nhan_vien` một lớp, `ky_thuat`/`quan_ly` hai lớp (TOTP);
  lệnh `onebee-box them-nguoi`, `xoa-nguoi`, `danh-sach-nguoi`, `ma-xac-nhan` (mã xác minh ghi danh hai lớp khi chưa có email).
- Chỉ khi HTTPS bật, trên tên `box.<mã>.onebee.internal`: `/dangnhap/`, `/api/` (qua cầu nối danh tính ký JWT 60 giây, phía sau là dịch vụ
  (qua cầu nối danh tính ký JWT HS256 sống 60 giây, phía sau là PostgREST), `/ai/` (chỉ `POST /ai/hoi`, `POST /ai/tom-tat`), `/files/` (kho tệp có kiểm dịch). Vào bằng IP chỉ có trang chủ.
- Trang giám sát sau đăng nhập một lần (chỉ kỹ thuật, hai lớp), Uptime Kuma không đòi đăng nhập lần hai.
- `onebee-box tat-sso-tam` / `bat-sso-lai`: lối thoát khi dịch vụ định danh hỏng (dữ liệu khóa 503, giám sát về mật khẩu riêng).
- Cấu hình máy trạm có dòng `BOX_TEN`; máy trạm ghi dòng `/etc/hosts` cho tên Box.
#### Bảo mật
- Caddy xóa `Remote-*`, `Authorization`, `Proxy-Authorization` do máy khách gửi trước mọi bước xác thực; cầu nối bỏ thêm `Cookie`.
- Authelia và cầu nối không công bố cổng, bỏ mọi capability, chỉ nằm trong mạng Docker nội bộ `sso` cùng Caddy (không dịch vụ nào khác gọi thẳng được).
- Sao lưu Box gồm `/srv/onebee/authelia`; `xoay-khoa --box` đổi khóa phiên và khóa ký JWT, giữ khóa mã hóa ghi danh hai lớp.

## [1.2.0] — 14/11/2026 — Trải nghiệm người dùng: Trung tâm OneBee, tự phục vụ, Trợ lý AI dùng được ngay
Đã chạy phiếu kiểm trải nghiệm tự động trên máy ảo Linux Mint 22.3 kèm một Box thử (`reports/trai-nghiem/261113-may-ao-vmware-mint-22-3.md`): các mục không đạt đã sửa hoặc ghi là giới hạn đã biết. Chưa có người xác nhận lại các mục về cảm nhận và chưa thử trên máy thật hay từ điện thoại.
Bản 1.1.0 trên GitHub không có file tải (phiên bản trong bộ cài chưa được nâng). Bản 1.2.0 là bản có file tải kế tiếp.
### Sửa
- Bộ cài Desktop và Box ghi đúng phiên bản; thêm test chặn việc phát hành khi phiên bản trong mã thấp hơn tag.
- Trợ lý tập tin Windows: nút nào cũng mở được ứng dụng hoặc nói rõ vì sao chưa mở được; không còn nhận chương trình Linux là
  "phần mềm Windows"; lời gợi ý chỉ nêu ứng dụng thật sự có trên máy.
- Trang chủ Box, tờ phím tắt, sổ tay A4, giáo án và kịch bản video dùng cùng một phím khóa màn hình (Super + L) và cùng tên gọi
  như trên máy ("Trợ lý AI OneBee", "Chia sẻ nội bộ (OneBee Box)", "Cho phép hỗ trợ từ xa (OneBee)").
- Máy trạm (Mint 22.3): chỉ bật `mintupdate-automation-autoremove.timer` khi file timer tồn tại trên máy, tránh lỗi bộ cài trên bản mintupdate mới đã bỏ timer này.
- Trợ lý AI trên Box: 4 mẫu soạn văn bản (`/to-trinh`, `/bien-ban`, `/hop-dong`, `/bao-cao`) được tạo đúng theo API Open WebUI v0.11.4,
  mọi nhân viên đều thấy và chạy lại không đổi; bộ cài thôi tự tạo bộ tri thức rỗng, lệnh `onebee-box dong-bo-tri-thuc` không tạo trùng.
- Bộ cài Desktop, bộ cài Box (cả đường cài từ USB) và `onebee-box cap-nhat-may` / `dong-bo-may` chạy Ansible bằng `LC_ALL=C.UTF-8`:
  Mint cài bằng tiếng Việt đặt `LANG=vi_VN` làm bộ cài dừng ngay với "Ansible requires the locale encoding to be UTF-8; Detected TCVN".
  Test `tests/desktop/test_onebee_locale_ansible.py`; lần cài đầu trong test container Desktop và Box chạy với `LANG=vi_VN`.
- Trang chủ Box, tờ phím tắt, giáo án, kịch bản video và phiếu kiểm ghi cách xuất PDF đúng chữ trên màn hình của giao diện thẻ:
  thẻ **File** → **Export Directly as PDF** (Writer, Calc).
- Lời dặn của Trợ lý (`tro-ly-onebee-loi-dan.md`) chỉ cách xuất PDF theo giao diện thẻ (thẻ File → nút Export Directly as PDF) thay cho
  đường menu cũ mà giao diện thẻ đã ẩn. Chấm lại trên máy ảo Box, `gemma4:e2b-it-qat`, 40 câu × 1 lần: trước 100%, sau 99% (hụt 1 ý ở câu
  soạn biên bản `n2-04`, không liên quan dòng sửa), vẫn vượt mọi ngưỡng; câu hỏi xuất PDF nay trả lời đúng đường mới
  (`reports/ai/261114-luot4-…`, `261114-luot5-…`).
- LibreOffice mở giao diện thẻ (Ribbon) thật sự: `onebee-office-ribbon.xcd` ghi `notebookbar.ui` (CommandArg của chế độ Tabbed) thay cho
  tên chế độ `Tabbed` mà LibreOffice không nhận nên vẫn mở thanh công cụ cũ. Bước kiểm qua UNO đối chiếu với danh sách chế độ của chính bản
  LibreOffice đang cài. Đã kiểm trên Mint 22.3 (LibreOffice 24.2) với người dùng cũ và người dùng mới.
- Trang chủ Box mở Trợ lý AI và các dịch vụ bằng IP Box — cùng địa chỉ với biểu tượng Trợ lý AI, lệnh `hoi` và dấu trang trên máy trạm —
  kể cả khi vào trang chủ bằng `onebee.local`, nên đăng nhập một lần là dùng được từ mọi lối (trước đây phải đăng nhập lại; khi bật HTTPS
  tên `.local` còn không có chứng chỉ). Vào trang chủ bằng tên Tailscale `box.<mã>.onebee.internal` thì thẻ giữ tên đó.
- Firefox không để bộ gõ Telex thêm dấu vào ô mật khẩu trên trang web: chính sách Firefox `intl.ime.use_simple_context_on_password_field`
  (khóa) đặt trong `/usr/lib/firefox/distribution/policies.json`, còn nguyên khi máy đã nối Box. Màn hình đăng nhập, màn hình khóa và
  ô mật khẩu của ứng dụng GTK3 vốn không bị. **Giới hạn đã biết:** hộp thoại "Yêu cầu Xác thực" (xin quyền quản trị) và cửa sổ dòng lệnh
  (`sudo`, `su`) vẫn nhận Telex vì ibus-bamboo không phân biệt ô mật khẩu — bấm `Super + Space` sang tiếng Anh trước khi gõ mật khẩu
  (ghi trong hướng dẫn cài Desktop, hướng dẫn từ A đến Z và tờ phím tắt).
- Bộ cài Desktop nâng Firefox cùng gói tiếng Việt cho khớp phiên bản: máy cài từ ISO còn Firefox cũ không nạp được gói tiếng Việt mới,
  Firefox chạy tiếng Anh và Trợ lý AI chọn tiếng Anh theo trình duyệt ở lần mở đầu rồi ghi nhớ, nên chữ đã Việt hóa vẫn hiện tiếng Anh.
  Trình duyệt đã lỡ ghi nhớ thì đổi một lần trong Cài đặt của Trợ lý AI (hướng dẫn dùng Trợ lý AI).
- Sổ tay hướng dẫn nhanh A4 rút gọn cho vừa đúng một trang khi in (trước đây tràn sang trang 2); bỏ câu cảnh báo Telegram tự động mà bộ cài chưa có.
### Thêm
- Trợ lý AI trên Box: bản dịch tiếng Việt bổ sung (`box-ai/files/giao-dien-tieng-viet.json`) cho chữ tiếng Anh còn sót ở trang đăng nhập,
  khi hỏi, thanh bên và trang Cài đặt → Tài khoản; gửi qua trường `I18N` của cài đặt quản trị Open WebUI, giữ bản dịch quản trị tự thêm,
  chạy lại không đổi. Tên "Open WebUI" và "Gravatar" giữ nguyên.
- `desktop/ansible/roles/theme/files/onebee-cam-nang.json`: một nguồn cho phím tắt và tên gọi; test
  `tests/desktop/test_onebee_cam_nang.py` báo lỗi khi cấu hình máy hoặc tài liệu lệch nguồn này.
- `tests/desktop/check-exe-handler.sh` được chạy trong CI.
- Máy trạm (Cinnamon 6.6 / Mint 22.3): nạp sẵn bộ gõ tiếng Việt (mặc định tiếng Việt trước, `Super + Space` sang tiếng Anh) ở cả khóa `sources` của `org.cinnamon.desktop.input-sources` và `preload-engines` của IBus.
- Nút **Bắt đầu** trên máy có `mint-artwork`: gộp `menu-settings-override.json` (`menu-custom=true`, biểu tượng `onebee-logo`, nhãn `Bắt đầu`) vào mặc định của applet menu sau khi chuyển hướng file gốc bằng `dpkg-divert`.
- Tắt cửa sổ chào (`mintwelcome`) và báo cáo hệ thống (`mintreport`) lúc đăng nhập bằng `dpkg-divert --local --rename` (bền qua cập nhật gói); trình quản lý cập nhật (`com.linuxmint.updates`) không tự bật cửa sổ hay thông báo cho nhân viên.
- Đồng hồ thanh tác vụ Cinnamon hiển thị giờ và ngày/tháng/năm kiểu Việt Nam (`%H:%M  %d/%m/%Y`) qua `calendar-settings-override.json`.
- Màn hình đăng nhập LightDM (`slick-greeter.conf`) dùng hình nền OneBee (`force: false`, giữ nguyên nếu quản trị đã tự chỉnh).
- **Trung tâm OneBee** (`onebee-trung-tam`, role `trung-tam`): tự mở ở lần đăng nhập đầu của mỗi người và ghim đầu menu Bắt đầu; gồm trang Bắt đầu (6 ô lớn dẫn tới Soạn văn bản, Bảng tính, Thư mục của tôi, Thư mục chung, Trợ lý AI, Cần giúp đỡ), trang Phím tắt (đọc từ `onebee-cam-nang.json`) và trang Cần giúp đỡ.
- Biến `onebee_dien_thoai_ho_tro` trong `desktop/ansible/group_vars/all.yml`: số điện thoại hỗ trợ khẩn cấp hiển thị ở trang Cần giúp đỡ của Trung tâm OneBee (để trống thì ẩn).
- Trang **Kiểm tra máy** trong Trung tâm OneBee: bấm "Kiểm tra ngay" để thấy từng mục đạt hay lỗi kèm gợi ý tiếng Việt, rồi gửi yêu cầu hỗ trợ kèm kết quả, không cần mở Terminal. `onebee-chan-doan` có thêm `--json` (đầu ra chữ giữ nguyên).
- "Báo cần hỗ trợ (OneBee)" mở biểu mẫu đã điền sẵn tên máy qua lệnh mới `onebee-bao-ho-tro` (địa chỉ biểu mẫu nằm trong `/etc/onebee-ho-tro.conf`); với file Windows lạ, trợ lý tập tin điền sẵn thêm loại "Phần mềm chỉ chạy trên Windows" và tên file. Box đời cũ đẩy lại mục menu kiểu cũ vẫn dùng được, chỉ mất phần điền sẵn, hết khi Box được cài bản mới.
- Nhắc sao lưu trễ: máy đã nối Box mà quá 72 giờ chưa sao lưu thì người đang đăng nhập nhận một thông báo (tối đa một lần mỗi ngày), qua dịch vụ systemd mức người dùng `onebee-nhac-sao-luu`.
- Ngưỡng báo sao lưu trễ của `onebee-chan-doan` trên máy trạm đổi từ 26 giờ sang 72 giờ cho khớp Box (máy tắt cuối tuần không bị báo nhầm).
- Trợ lý AI trên Box: 4 gợi ý tiếng Việt bấm được trên màn hình trò chuyện mới (chèn câu mở đầu vào ô nhập để người dùng viết tiếp)
  và dòng nhắc "Trợ lý AI có thể sai" trên giao diện web.
- Trang chủ Box: cẩm nang phím tắt lấy từ `onebee-cam-nang.json`, cùng nguồn với máy văn phòng; không còn hướng dẫn mở Terminal.
- Trang chủ Box: mục "Soạn văn bản bằng Trợ lý AI" có 4 thẻ mở thẳng Trợ lý với câu mở đầu điền sẵn (từ `goi-y.json`), người dùng viết tiếp rồi tự bấm gửi.
- Trang chủ Box: ô "Máy trạm đã sao lưu" cho quản lý biết bao nhiêu máy đã sao lưu trong 3 ngày; chỉ hiện hai con số, không có tên máy,
  cập nhật sau lần sao lưu đêm.

## [1.1.0] — 22/10/2026 — Năm tính năng mới và bộ cài USB offline
Phiên bản 1.0.0 chuyển hóa OneBee OS (DA3) thành sản phẩm thương mại hoàn chỉnh, hấp thụ tinh hoa kiến trúc từ các dự án mã nguồn mở hàng đầu thế giới (CasaOS, YunoHost, Zorin OS, Nextcloud, Synology/TrueNAS).

### Tính năng Nổi bật Vượt trội (5 Trụ cột Tinh hoa Nguồn mở):
1. **Zero-Config LAN Discovery & Web Dashboard (CasaOS/Umbrel):**
   - Hỗ trợ tên miền nội bộ `http://onebee.local` qua mDNS/Avahi tự động nhận diện trong mạng LAN.
   - Trang chủ Dashboard cổng 80 trực quan hiển thị trạng thái hệ thống, tài nguyên và lối tắt dịch vụ.
2. **OneBee Diagnosis — Bộ Tự Chẩn Đoán Lỗi 7 Hạng Mục (YunoHost):**
   - Lệnh `sudo onebee-box chan-doan [--json]` quét toàn diện: Mạng, Tài nguyên, Docker, AI, Samba, Sao lưu, Chứng chỉ SSL.
   - Công cụ máy trạm `onebee-chan-doan` cho nhân viên tự kiểm tra kết nối không cần quyền root.
3. **Windows App Helper & `.exe` Interceptor (Zorin OS):**
   - Tự động bắt sự kiện mở file cài đặt Windows (`.exe`, `.msi`) trên máy trạm Mint.
   - Hộp thoại Zenity tiếng Việt gợi ý ứng dụng Linux tương đương (Zalo Web/Native, Chromium, IBus Bamboo, Foxit/Evince, VLC, Hỗ trợ từ xa OneBee).
4. **Kho Mẫu Prompt Hành chính NĐ 30 & Bộ Tri thức RAG Open WebUI (Nextcloud/Dify):**
   - 4 mẫu prompt chuẩn: `/to-trinh` (Nghị định 30/2020/NĐ-CP), `/bien-ban` (Họp HTX), `/hop-dong` (Bao tiêu nông sản Luật HTX 2023), `/bao-cao` (Tài chính & quỹ chung không chia).
   - Danh mục tri thức `Thư viện Pháp lý HTX`: mới có khung, **chưa nạp tài liệu** (xem 1.2.0).
5. **Cảnh báo Sự cố Chủ động qua Telegram & n8n (Synology/TrueNAS):**
   - Gửi cảnh báo tức thời vào điện thoại quản trị viên (`ℹ️ INFO`, `⚠️ WARN`, `🚨 CRIT`) khi sao lưu hoàn tất, ổ đĩa đầy hoặc dịch vụ dừng.
   - Lệnh quản trị `sudo onebee-box dat-telegram` và `sudo onebee-box canh-bao`.
   - Workflow n8n `10-canh-bao-su-co` mở rộng kết nối Zalo OA và Email.

### Bộ Đóng Gói Offline & Tài liệu Thương mại Hóa:
- **Bộ cài Offline 1-Click từ USB:** `scripts/dong-goi-usb-offline.sh` và `scripts/cai-tu-usb-offline.sh` giúp lắp đặt tại vùng sâu vùng xa không cần Internet.
- **Sổ tay hướng dẫn nhanh 1 trang A4:** `docs/thuong-mai/huong-dan-nhanh-a4-can-bo-htx.md` tóm tắt cách dùng cho xã viên.
- **Biên bản nghiệm thu bàn giao:** `docs/thuong-mai/bien-ban-nghiem-thu-ban-giao.md` mẫu pháp lý chuẩn cho HTX.
- **Quy trình thao tác chuẩn (SOP):** `docs/thuong-mai/sop-quy-trinh-trien-khai-thuc-dia.md` hướng dẫn triển khai thực địa từ A-Z.

---
- **`sudo onebee-box chan-doan [--json]`**: 1 lệnh kiểm 7 hạng mục — mạng (router, Internet qua 1.1.1.1/8.8.8.8, Tailscale), tài nguyên (ổ `/` + dữ liệu,
  RAM trống, tải CPU), 6 container (chạy + healthcheck), Trợ lý AI (prompt thử tới Ollama cổng 11434 trong mạng Docker, đo thời gian),
  Samba (smbd + tài khoản thư mục chung ghi được), bản sao lưu Box mới nhất (đọc kho restic, không khóa kho), CA gốc/trung gian và chứng chỉ HTTPS
  đang phục vụ. Bảng màu [OK]/[CẢNH BÁO]/[LỖI] kèm gợi ý tiếng Việt, kết luận chung; `--json` cho n8n/trang chủ. Mã thoát 0/1/2. Chỉ đọc.
- **`onebee-chan-doan`** trên máy trạm (nhân viên chạy không cần sudo): router, Box, cổng dịch vụ trên Box, sao lưu của máy, ổ `/home`.
- Test: `tests/box/check-diagnosis.sh`, `tests/desktop/check-chan-doan-may-tram.sh` (chạy trong CI).

### Thêm
- `scripts/mo-truy-cap-tu-xa.sh` (`--tat` để tắt): cầu nối **tạm** để kỹ thuật vào cài tiếp một máy mới cài hệ điều hành ở nơi khác mạng —
  Tailscale SSH và chia sẻ màn hình GNOME (RDP, mật khẩu ngẫu nhiên chỉ root đọc). Chỉ Ubuntu 24.04 / Mint 22 (nền noble), amd64.
  Không thay `onebee-ho-tro` (ADR 0004); tắt khi bàn giao máy.
- Hướng dẫn `docs/huong-dan/truy-cap-tu-xa-khi-cai-may.md`, nối từ `quan-ly-may-tram.md`, `huong-dan-cai-dat-tu-a-den-z.md` và README.
- Giao diện quen như Windows (máy trạm Cinnamon): nút **Bắt đầu** dùng logo OneBee (`onebee-logo`, SVG + PNG 48px); Trợ lý AI dùng logo;
  bộ biểu tượng thư mục vàng Mint-Y-Sand; phím **Win+R** (Chạy lệnh), **Win+Shift+S** (chụp vùng vào clipboard, dán bằng Ctrl+V), **Ctrl+Shift+Esc** (Quản lý tác vụ, qua dconf
  hệ thống); Nemo ẩn file ẩn, nhấp đúp; thanh tác vụ xem trước cửa sổ khi rê chuột; lối tắt **Chia sẻ nội bộ (OneBee Box)** trên màn hình nền
  (`smb://<IP Box>/chung`, đặt lúc đăng nhập); LibreOffice bộ biểu tượng **Colibre** (kiểu giống Microsoft Office).
- Phiếu `docs/kiem-thu-tren-may-that.md` mục E2 kiểm cầu nối trên máy thật. Test tự động `tests/desktop/test_mo_truy_cap_tu_xa.py` dùng lệnh giả;
  **chưa chạy trên máy thật**.

## [1.0.0] — 15/10/2026 — Bản phát hành chính thức đầu tiên
Bản đủ tính năng cho một đơn vị, gồm mọi thay đổi từ 1.0.0-rc.1 (các mục dưới đây). Đã nghiệm thu tự động trong container
(`reports/nghiem-thu-v1-docker.md`); **chưa cài trên máy thật tại đơn vị nào** — phiếu `docs/kiem-thu-tren-may-that.md` nhóm B–E còn mở,
chưa có số đo tốc độ AI trên máy thật.
### Tính năng chính
- **OneBee OS Desktop** (Linux Mint 22.x): gõ Telex (IBus + Bamboo), LibreOffice lưu mặc định .docx/.xlsx/.pptx, font thay thế, tự cập nhật,
  tự sao lưu lên Box, lệnh `hoi` hỏi Trợ lý AI, báo tình trạng máy, báo cần hỗ trợ, hỗ trợ từ xa có đồng ý.
- **OneBee Box** (Ubuntu Server 24.04): Trợ lý AI chạy tại chỗ (Ollama + Open WebUI, `gemma4:e2b-it-qat`), n8n gửi email (báo cáo sao lưu, nhắc hạn,
  đơn hàng, tóm tắt PDF, sổ hỗ trợ), giám sát Uptime Kuma, thư mục chung Samba (SMB 3.1.1 bắt buộc mã hóa), sao lưu 2 tầng bằng restic
  (rest-server chỉ-thêm → ổ ngoài) và khôi phục toàn bộ khi hỏng ổ, tường lửa chỉ mở cho LAN.
- **Quản lý tập trung**: `onebee-box them-may`, `may-tram`, `cap-nhat-may`, `dong-bo-may`, `xoay-khoa`, `bao-cao-tuan`; HTTPS nội bộ bằng CA riêng
  có ràng buộc tên (tùy chọn `onebee_box_https`).
### Giao diện quen thuộc như Windows (Desktop)
- Nút thu nhỏ/phóng to/đóng bên phải; Win+E mở thư mục cá nhân, Win+D hiện màn hình nền, Win+L khóa màn hình (Super+L không còn mở bảng gỡ lỗi
  Looking Glass, kỹ thuật mở bằng Alt+F2 → `lg`); màn hình nền có Máy tính, Thùng rác, Thư mục cá nhân.
- Ghim sẵn Nemo, Firefox, Writer, Calc, Impress, **Trợ lý AI OneBee** (mở giao diện web của Trợ lý trên Box) ở thanh tác vụ và menu bắt đầu.
- LibreOffice mở mặc định giao diện dạng tab (Ribbon) cho Writer, Calc, Impress; vẫn lưu mặc định .docx/.xlsx/.pptx.
- Đều là giá trị mặc định: tài khoản đã tự đổi trước khi cài giữ lựa chọn cũ. Đã kiểm giá trị cấu hình trong container Mint 22.3 có gói
  `cinnamon-common` + `nemo-data` thật; **chưa kiểm trong phiên Cinnamon thật** (hiển thị nút menu, ghim thanh tác vụ, Ribbon, bấm phím thật).
### Sửa lũy nghiệm bộ cài
- Bước "Cập nhật danh mục gói" (Box và Desktop) không còn báo `changed` khi danh mục cũ hơn 1 giờ — lần cài đầu kéo dài hơn 1 giờ (tải image chậm)
  từng làm lần chạy lại báo `changed=1`. Làm mới danh mục không đổi trạng thái hệ thống.
### Sửa lỗi tìm được khi kiểm thử Docker và rà soát mã (14/10/2026, chi tiết: `docs/kiem-thu-tren-may-that.md` mục "Đợt sửa 14/10/2026")
- **Open WebUI chế độ HTTP chặn Origin lạ:** `CORS_ALLOW_ORIGIN` = IP Box + `box.<mã>.onebee.internal` (cổng 3000) cả khi chưa bật HTTPS — trước đây phản chiếu mọi Origin
  kèm `allow-credentials`. Test `check-https.sh` không còn đạt giả khi curl lỗi. Danh sách này áp cho cả kết nối thời gian thực (WebSocket) của chat:
  mở Trợ lý bằng địa chỉ khác (tên do router cấp, IP Tailscale, `localhost` qua đường hầm SSH) phải khai thêm vào biến mới `onebee_box_cors_them`
  (xem `docs/huong-dan/cai-dat-onebee-box.md`); test kiểm cả chiều Origin hợp lệ được nhận.
- **Tường lửa:** kết nối mới qua Tailscale bị lọc ở bảng `mangle`, đúng cả khi tailscaled khởi động lại sau tường lửa (trước đây máy tailnet bất kỳ có thể vào Box);
  IPv6 ngoài mạng nội bộ tới SSH/Samba bị từ chối ngay thay vì im lặng, để máy khách lùi về IPv4 thay vì chờ hết giờ (chưa kiểm trên Windows thật — phiếu B15).
  Quy tắc `mangle` dựng sau cùng: máy thiếu mô-đun `mangle` thì bộ cài báo lỗi nhưng mạng nội bộ vẫn được lọc, không mở toang SSH/Samba.
  Dịch vụ `onebee-tuong-lua` dựng **trước** Docker và không còn gắn vòng đời với Docker: trước đây dừng/nâng cấp Docker gỡ luôn quy tắc SSH/Samba/Tailscale
  tới khi Docker chạy lại. Docker dùng lại chuỗi `DOCKER-USER` có sẵn và giữ quy tắc trong đó nên container lên là đã bị lọc.
- **Gia hạn CA trung gian** chạy mỗi đêm cả khi chưa gắn ổ sao lưu.
- **`xoay-khoa`:** `--box` tự đẩy khóa tình trạng mới xuống mọi máy; máy đang tắt, máy thiếu bí mật hoặc máy bị lỗi khi đẩy cấu hình đều được nhắc
  đúng lý do kèm lệnh `dong-bo-may <máy>` (không dừng giữa chừng); không chạy chồng với sao lưu, và chỉ giữ khóa sau bước xác nhận (để treo ở dấu nhắc
  không chặn sao lưu đêm).
- **`hoi` và báo tình trạng:** không tự theo chuyển hướng 308 bằng CA công cộng — vẫn chỉ tin CA của Box, kể cả khi địa chỉ viết hoa `HTTPS://`
  (trước đây địa chỉ viết hoa dùng kho CA của hệ điều hành).
- **Máy trạm — xoay CA:** gỡ CA OneBee cũ khỏi hồ sơ Firefox theo vân tay CA hiện tại mỗi lần chạy (tự lành nếu lần trước gỡ hụt); không đụng CA khác.
  Firefox đang mở lúc xoay CA chỉ thôi tin CA cũ sau khi khởi động lại.
### Bảo mật (rà soát 10/10/2026 — Pha 1, xem `docs/security-audit.md`)
- **n8n 2.40.7 → 2.42.6** (dòng 2.40 đã ngừng nhận bản vá; bản mới vá cả 14 advisory ngày 30/9). Mọi image dịch vụ ghim **tag + digest**
  (`@sha256`, bản đa kiến trúc). Mỗi lần đổi image n8n, bộ cài tự dừng n8n và chép dữ liệu sang `/srv/onebee/n8n.truoc-<phiên bản cũ>`
  (migration CSDL không quay lui được): kiểm chỗ trống trước, chép vào thư mục tạm rồi đổi tên, lỗi giữa chừng thì bật lại n8n và dừng bộ cài.
  Chờ dịch vụ sẵn sàng lâu hơn (migration). Nhập quy trình/thông tin đăng nhập báo lỗi nếu n8n bỏ qua mục vì chính sách.
- n8n: tắt mô-đun Agents (bật sẵn từ 2.41.1) và MCP, chặn nút Git; `WEBHOOK_URL` → `N8N_WEBHOOK_URL`.
- Quy trình "Tóm tắt PDF": trang kết quả dùng chế độ chữ (n8n lọc HTML) và thoát `& < >` — câu trả lời của AI, vốn đọc từ PDF do người dùng
  tải lên, không còn hiển thị thành HTML thô. Đồng thời sửa lỗi các dòng "-" bị dồn thành một đoạn.
- Open WebUI: tắt Functions/Tools (`ENABLE_PLUGINS=false`); quản trị không xem/xuất được chat của nhân viên; nhân viên không chia sẻ chat;
  tắt chia sẻ cộng đồng; phiên đăng nhập 30 ngày. Các cài đặt lưu trong CSDL được áp qua API mỗi lần chạy bộ cài (kể cả Box đã cài).
  `onebee-webui.py` dừng và báo lỗi (thay vì bỏ qua) khi không đọc được quyền mặc định của người dùng.
- Máy trạm: báo thêm **số** tài khoản có quyền sudo (không gửi tên); Box cảnh báo (email hằng ngày, `onebee-box may-tram`) khi hơn 1 tài khoản.
  Bộ cài Desktop cảnh báo tài khoản sudo ngoài danh sách `onebee_tai_khoan_quan_tri`. Tài liệu cài hàng loạt: nhân viên dùng tài khoản thường.
- Sửa tài liệu `quan-ly-may-tram.md`: `them-may` không đụng khóa SSH đã ghim; cách xóa khóa cũ khi máy cài lại.
### Bảo mật — Pha 3 (xem `docs/security-audit.md`, F3: CA riêng, dịch vụ vẫn HTTP)
- **Biến bắt buộc mới** trong `box/ansible/group_vars/all.yml`: `onebee_box_ma_don_vi` (viết tắt tên khách; bộ cài dừng nếu thiếu/không hợp lệ) và
  `onebee_box_dia_chi` (IP tĩnh; thay `onebee_box_address`). IP chốt MỘT lần trong Ansible (`onebee_box_ip`) cho cả shell lẫn compose (sửa N3).
- **CA riêng mỗi Box**: gốc (10 năm, pathlen:1) + trung gian (1 năm, pathlen:0), sinh bằng openssl (`box-stack/files/onebee-ca.sh`), **cả hai có
  nameConstraints critical**: chỉ IP Box (/32) và `<mã>.onebee.internal`. Khóa gốc ở `secrets/ca` (0700), không gắn vào container; trung gian tự gia hạn khi
  còn < 60 ngày (lúc sao lưu đêm), cảnh báo nếu còn < 30 ngày. Đổi mã/IP bị chặn (xoay CA có chủ ý). Box tin CA của chính nó; `onebee-box in-ca`,
  `trang-thai` hiện hạn CA; `/onebee-ca.crt` phục vụ chứng chỉ gốc (công khai). Khôi phục toàn bộ giữ nguyên CA cũ (máy trạm không phải nhận lại).
- **Máy trạm — role mới `ket-noi-box`**: `them-may`/`dong-bo-may` in thêm `BOX_CA` + `BOX_CA_VAN_TAY`. Máy chỉ cài CA khi vân tay khớp **và** chứng chỉ đúng
  là CA OneBee có ràng buộc (CA:TRUE, nameConstraints critical, IP duy nhất = IP Box /32, DNS chỉ `<nhãn>.onebee.internal`, không loại tên khác); CA
  "mọi tên" bị từ chối. Cài vào kho hệ thống, Firefox (chính sách `Certificates.Install`, trộn với file của gói) và Chromium/Chrome
  (`CACertificatesWithConstraints`); thiếu `BOX_CA` thì gỡ sạch (kể cả hồ sơ Firefox, bằng certutil).
- `dong-bo-may` giờ chạy lại đúng các task của bộ cài desktop (CA, cấu hình `hoi`, mục menu) trên máy trạm — không còn giới hạn "chỉ ghi file cấu hình".
- Caddy của Box: gắn cả thư mục Caddyfile + `/data` `/config` (sửa N5).
### Bảo mật — Pha 5 (xem `docs/security-audit.md`)
- **Tường lửa Box lọc mọi cổng mạng** trừ `lo` và mạng Docker (trước đây chỉ cổng mạng chính): card phụ, `wg0`, `tun0` bị chặn; qua Tailscale chỉ máy kỹ thuật khai trong `onebee_box_tailscale_cho_phep`.
  **Box đang nối Tailscale phải khai biến này, nếu không kỹ thuật mất đường vào Box** (bộ cài cảnh báo). Thay đổi hành vi so với bản cũ ("VPN không bị chặn").
- **Thư mục chung Samba: chỉ SMB 3.1.1 + bắt buộc mã hóa** (Windows 10+, Linux; máy cũ/máy quét cũ không nối được — `onebee_box_samba_smb3: false` để tắt).
- Container: `no-new-privileges` cho mọi dịch vụ; rest-server `cap_drop ALL` + `read_only`. CSV/email: mọi ký tự điều khiển bị thay (kể cả `\r`), quy trình 04 dùng chung mã CSV.
- Chuỗi cung ứng: GitHub Actions ghim SHA; `renovate.json`. Nhật ký quản lý máy trạm giữ 90 ngày (logrotate). `onebee-box gia-han-ca`; xoay CA qua `onebee_box_xoay_ca`.
- Sửa sau rà soát Pha 3–4: `onebee-kiem-ca.py` đọc ràng buộc tên NGHIÊM (chứng chỉ giả dòng `Excluded:` trong tên DNS để giấu `DNS:com` bị từ chối; chính sách Chrome dùng cùng bộ đọc);
  gia hạn CA trung gian chép tới Caddy + khởi động lại; dấu `https-da-bat` ghi SAU khi dịch vụ chuyển xong; khôi phục xóa chứng chỉ lá Caddy; `onebee_box_address` cũ báo lỗi rõ;
  `dong-bo-may` trả lại cấu hình cũ khi CA mới không đạt; `hoi`/báo tình trạng theo 308 một lần tới https cùng máy chủ; `onebee-sao-luu` không bỏ dòng cuối/dấu `=` cuối.
### Bảo mật — Pha 4b/4c (xem `docs/security-audit.md`, F2/F10)
- **`onebee-box xoay-khoa [--may <tên>|--tat-ca] [--box]`**: đổi mật khẩu kho HTTP + khóa `hoi` theo máy rồi `dong-bo-may`; `--box` đổi mật khẩu quản trị Trợ lý AI/giám sát (trong dịch vụ),
  chủ n8n, biểu mẫu, khóa webhook, `WEBUI_SECRET_KEY` rồi chạy lại bộ cài. Không xoay `RESTIC_PASSWORD`/`N8N_ENCRYPTION_KEY`. `onebee-webui.py`: `xoay-khoa`, `doi-mat-khau-quan-tri`; `onebee-kuma.js`: `KUMA_PASS_MOI`.
- **`hoi` theo từng nhân viên**: `hoi --dang-nhap` (email + mật khẩu → chỉ lưu khóa `~/.config/onebee/hoi-khoa` 0600, từ chối khi URL còn http://), `hoi --dan-khoa` (kiểm khóa trước khi lưu),
  `hoi --dang-xuat`. Khóa máy chỉ còn là chuyển tiếp (nhắc dùng khóa riêng); `onebee_box_hoi_khoa_may: false` + `onebee-box go-khoa-hoi-may` bỏ hẳn khóa máy và đóng F10.
- `onebee_box_khoa_tinh_trang_chung: false`: bỏ khóa gửi tình trạng dùng chung (n8n không đòi, Box không đẩy `TINH_TRANG_KEY`; client coi khóa là tùy chọn). Mặc định `true` (chuyển tiếp).
- Sửa: `secret()` có thể trả mã 141 (SIGPIPE) khi sinh mật khẩu lần đầu dưới `pipefail` → nguồn ngẫu nhiên hữu hạn.
### Bảo mật — Pha 4 (xem `docs/security-audit.md`, F3: HTTPS nội bộ, `docs/adr/0005-…`)
- **`onebee_box_https: true`** bật HTTPS: Caddy là dịch vụ DUY NHẤT công bố cổng (80 chứng chỉ gốc + hướng dẫn, 443 trang giới thiệu, 3000/5678/3001/8000 TLS); 4 dịch vụ
  backend mất `ports:`. Chứng chỉ do CA riêng cấp (`default_sni` cho kết nối bằng IP; `box.<mã>.onebee.internal` cho kỹ thuật qua Tailscale); `http://` tới cổng TLS → 308.
  Chốt chặn: lần bật đầu, mọi máy đã cấp phải đã nhận CA (không thì giữ HTTP và nêu tên máy). Dấu `secrets/https-da-bat`; chuyển HTTP↔HTTPS dừng các dịch vụ giữ cổng rồi
  khởi động backend trước, Caddy sau. Cuối bộ cài tự `dong-bo-may --tat-ca` khi CA/HTTPS đổi. Mặc định `false` (một bản phát hành giữ nhánh HTTP).
- Ứng dụng: n8n sau proxy (`N8N_PROTOCOL/HOST/EDITOR_BASE_URL/PROXY_HOPS`, bỏ `N8N_SECURE_COOKIE=false`); Open WebUI cookie Secure + `CORS_ALLOW_ORIGIN` + `WEBUI_URL` qua API;
  Uptime Kuma Trust Proxy + theo dõi cổng Caddy; Caddy `no-new-privileges`, `cap_drop ALL` + `NET_BIND_SERVICE`; kiểm sức khỏe kiểm cả nội dung.
- Máy trạm: `hoi`, `onebee-bao-tinh-trang`, `onebee-sao-luu` chỉ tin CA OneBee (ghim), **từ chối `http://` khi có dấu bền `/var/lib/onebee/https-bat`** (cờ `BOX_HTTPS=1`; chỉ Box đẩy `BOX_HTTPS=0` mới xóa);
  báo lỗi dễ hiểu (chứng chỉ lạ = có thể bị tấn công; 502/503/504; 301/308). `onebee-sao-luu` đọc cấu hình từng dòng, không chạy như mã shell (F7). Firefox/Chromium: trang chủ + dấu trang https.
- Kiểm thử: Caddy 2.11.4 thật (đã chạy), compose hai chế độ, ca, client TLS thật, `tests/box/check-https.sh`.
### Bảo mật — Pha 2 (xem `docs/security-audit.md`, F2)
- **Báo cáo tình trạng máy trạm có chữ ký** (HMAC-SHA256, khóa suy từ mật khẩu kho sao lưu của máy — chưa từng đi qua mạng). n8n không giữ khóa;
  Box tự kiểm chữ ký + độ lệch giờ (chống phát lại) khi in bảng/báo cáo. Báo cáo sai chữ ký được nêu rõ; báo cáo cũ không ký vẫn nhận (chuyển
  tiếp) nhưng gắn nhãn "chưa ký" và không được dùng để chọn địa chỉ SSH máy chưa ghim. Chữ ký đúng mà giờ ký lệch >10 phút → nhãn "lệch giờ".
- **n8n chỉ nhận báo cáo của máy đã cấp**: quy trình "Nhận tình trạng máy trạm" đọc file đánh dấu theo tên trong `/srv/onebee/may-da-cap/`
  (Box ghi, gắn chỉ đọc vào n8n); tên chưa cấp/đã thu hồi → dừng, không ghi file. Hết đường tạo file tên tùy ý.
- **SSH máy trạm: chứng minh rồi mới ghim.** Bỏ `StrictHostKeyChecking=accept-new`. Lần đầu vào máy: dùng IP trong báo cáo CÓ CHỮ KÝ (≤ 2 giờ),
  SSH đọc mật khẩu kho sao lưu trên máy và so với bản Box giữ; trùng mới ghim khóa SSH. Các lần sau `StrictHostKeyChecking=yes` + chứng minh
  lại (kể cả khóa ghim do bản cũ tạo). Máy giả ở IP đã báo không được ghim và không nhận gì.
- Lệnh mới: `thu-hoi-may` (gỡ kho HTTP, khóa Trợ lý AI, ghim SSH, chỗ báo tình trạng; bền qua `khoi-phuc-toan-bo`), `ghim-lai-may`,
  `dong-bo-may` (đẩy lại `may-tram.env` từ Box, chỉ tới máy đã chứng minh; thiếu bí mật thì bỏ qua máy, không đẩy file thiếu — kiểm cả ở playbook).
  Cấp lại máy đã thu hồi **đổi cả mật khẩu kho sao lưu** (kho + mật khẩu cũ cất riêng). Dấu thu hồi ở `secrets/thu-hoi/<tên>`.
  Sau rà soát: sửa `ssh` nuốt danh sách khiến `--tat-ca` chỉ làm máy đầu (thêm `-n`), file tạm chứa mật khẩu dọn bằng trap EXIT,
  `kho` mặc định đóng, nhãn "lệch giờ".
  `in_cau_hinh_may` tách khỏi `them-may`: chỉ đọc bí mật có sẵn, không tạo tài khoản/khóa. Một hàm `may_da_cap` liệt kê máy cho mọi nơi;
  `secret_co_san` không tự sinh khóa. Nhật ký `/var/log/onebee-box/` chỉ root đọc.
- `onebee-webui.py`: thêm `lay-khoa` (chỉ đọc khóa đã cấp) và `xoa-tai-khoan`.
### Kiểm thử (Pha 1, 2)
- Pha 2: `tests/box/test_onebee_box_shell.py` (12 test chạy các lệnh shell của `onebee-box` với `ssh`/`ansible-playbook`/Open WebUI giả:
  chứng minh trước khi ghim, báo cáo chưa ký, máy giả, khóa SSH đổi, thu hồi–cấp lại, dong-bo-may, danh sách n8n); chữ ký và quy tắc `kho` trong
  `test_onebee_may_tram.py`; khớp chữ ký máy trạm ↔ Box trong `tests/desktop/test_onebee_bao_tinh_trang.py`; `check-quan-ly-tap-trung.sh`
  và `check-khoi-phuc-toan-bo.sh` (Docker lồng, CHƯA chạy) thêm ca ghim, thu hồi, dong-bo-may, báo cáo giả, thu hồi bền qua khôi phục.
  Mã JS của nút Code quy trình 06 đã chạy thử bằng Node với dữ liệu giả và nối đầu-cuối với bộ kiểm chữ ký của Box.
- Pha 1: mới: `tests/box/test_onebee_webui.py` (Open WebUI giả), `tests/desktop/test_onebee_bao_tinh_trang.py`, ca cảnh báo sudo trong
  `test_onebee_may_tram.py`; `verify-box-install.sh` và `check-n8n-inside.sh` thêm kiểm n8n/Open WebUI/CSP sandbox. CI chạy thêm test Desktop.
- Chưa chạy được trong môi trường phát triển (cần Docker lồng/systemd): `run-box-test-in-systemd-container.sh` — chạy trên máy có Docker
  hoặc CI (`workflow_dispatch` với `box`) trước khi phát hành.
### Thêm
- SSH vào Box chỉ bằng khóa, không cho root, tối đa 3 lần thử (`onebee_box_ssh_chi_khoa`) — tự bật khi đã có khóa SSH của
  tài khoản quản trị; chưa có khóa thì giữ mật khẩu + cảnh báo (không tự khóa mình ở ngoài). Test Box thêm bước kiểm cả 2 trường hợp.
- Uptime Kuma lần cài đầu chỉ mở cổng trong Box (127.0.0.1) tới khi đã tạo tài khoản quản trị, rồi mới mở ra LAN — hết khoảng
  vài giây người trong LAN có thể giành trang "tạo tài khoản đầu tiên".
- Tường lửa Box (`roles/box-firewall`, lệnh `onebee-tuong-lua bat|tat|xem`): chỉ mạng LAN cho phép (mặc định: mạng của cổng mạng
  chính; khai báo thêm bằng `onebee_box_lan_cho_phep`) vào được dịch vụ Docker (trang giới thiệu, AI, n8n, giám sát, kho sao lưu)
  và Samba/SSH. Chặn ở `DOCKER-USER` + `INPUT` vì Docker đi vòng ufw. Cổng dịch vụ chỉ mở IPv4 (cổng IPv6 của Docker đi vòng
  tường lửa); cổng UDP NetBIOS của Samba (137/138) cũng chỉ mở cho LAN; tường lửa bật TRƯỚC khi mở dịch vụ (lần cài đầu
  không có lúc dịch vụ mở cho mọi mạng). Test Box thêm bước: máy ngoài mạng cho phép bị chặn hết, Box tự gọi dịch vụ không bị chặn.
- Khóa chặt thêm (rà soát bảo mật 8/10): n8n ghi rõ không có nút chạy lệnh hệ thống/SSH/theo dõi file, nút Code không đọc
  biến môi trường, chỉ đọc/ghi trong `~/.n8n-files`; trang giới thiệu có tiêu đề bảo mật (chống nhúng khung, ẩn tên máy chủ web);
  máy trạm chỉ cho tài khoản quản trị của Box SSH vào (`AllowUsers`), tối đa 3 lần thử khóa.
- Ngưỡng đạt chạy thử v2 (`reports/pilot/nguong-dat.md`, chờ chốt): 9 tiêu chí, 3 bắt buộc, cách kết luận; nhật ký tuần tự tính
  yêu cầu gấp có phản hồi trong 4 giờ làm việc, số máy từng phải quay về Windows (tính dồn, kể cả đã sửa), số phiếu khảo sát ≤ 2 điểm,
  tuổi bản sao lưu của mọi máy; điểm khảo sát in 2 số lẻ.
### Sửa
- Bộ cài Box tự thử lại (5 lần, cách 30 giây) khi tải image Docker và model AI — mạng chập chờn làm hỏng lần cài đầu
  (gặp thật khi thử 8/10: EOF từ Docker Hub, DNS lỗi, TLS quá giờ).
- Script test chạy được trên macOS (bash 3.2: mảng rỗng với `set -u`); test AI tự thử lại khi tải model và in lỗi thật thay vì giấu.
### Kiểm thử (8/10, Docker Desktop trên MacBook, container)
- Desktop cơ bản 40/40 ĐẠT; Desktop mở rộng 5/5 kịch bản ĐẠT; Box 81/81 ĐẠT (bản 1.0.0-rc.1, trước khi thêm tường lửa).
  Lần chạy đầu hỏng vì mạng (không phải lỗi code) → chạy lại các bước Box trên container đã giữ lại.

## [1.0.0-rc.1] — 30/9/2026 — Bản thử trước v1.0 (để thử trên máy ảo/máy thật)
Bản đủ tính năng; mọi mục đã kiểm tự động trong container (không có máy ảo/máy thật). Thử trên máy thật đạt thì phát hành 1.0.0.
### Thêm
- Giám sát: tài khoản quản trị Uptime Kuma tạo sẵn (hết "ai mở trước thành quản trị" ở mọi trang của Box), 5 mục theo dõi dịch vụ,
  email báo khi dịch vụ ngừng; bỏ trang chọn cơ sở dữ liệu lúc mở lần đầu.
- `onebee-box khoi-phuc-toan-bo [file-khóa]`: hỏng ổ Box → cài lại → lấy lại toàn bộ dữ liệu, khóa bí mật, khóa SSH bằng khóa in ra giấy;
  máy trạm chạy tiếp không phải cấu hình lại.
- Trang giới thiệu Box có lối vào 3 biểu mẫu (báo cần hỗ trợ, nhập đơn hàng, tóm tắt PDF).
- Tự phát hành: đẩy tag `v*` (hoặc nhánh `phat-hanh/v*`) → GitHub Actions đóng gói + SHA256SUMS + tạo bản phát hành (tag có `-rc` = bản thử).
- Hướng dẫn tự thử trên máy ảo có danh sách kiểm tra (`docs/huong-dan/thu-nghiem-tren-may-ao.md`); ảnh chụp màn hình thật trong tài liệu.
### Sửa
- Trợ lý OneBee biết ngày hôm nay (biến ngày của Open WebUI, múi giờ Việt Nam) và soạn ngay văn bản khi được nhờ, chỗ thiếu để [ngoặc vuông]
  — trước đó hỏi lại ngày và lấy ví dụ năm sai (phát hiện khi chụp màn hình). Bộ chấm AI thay biến ngày giống Open WebUI.
- Trên giao diện web, Open WebUI v0.11 cho model gọi "công cụ có sẵn" (lịch, ghi chú…) → Gemma gọi nhầm "tạo lịch" thay vì soạn thông báo
  và trả lời tiếng Anh. Tắt công cụ có sẵn cho "Trợ lý OneBee" → web trả lời giống lệnh `hoi` và bộ chấm. (Bộ chấm gọi thẳng Ollama nên
  không bắt được lỗi này — chỉ thấy khi thử trên giao diện; có kiểm tự động cấu hình này.)
- Lời dặn: mở thư mục chung bằng trình quản lý tệp (không phải trình duyệt), ghi đúng chuỗi phím Telex khi được hỏi cách gõ.
- Chấm lại 40 câu × 1 lần với lời dặn mới: ĐẠT 98% (N1 94%, N2 94%, N3–N5 100%, 0 bịa, 0 ý cấm) — `reports/ai/260930-luot3-*`.
### Kiểm thử (30/9, container)
- Box (Docker-in-Docker, systemd): **81/81 bước ĐẠT** — cài 2 lần, dịch vụ, AI hỏi đáp thật, quy trình n8n + email, sổ hỗ trợ,
  Uptime Kuma báo email, quản lý máy trạm qua SSH, sao lưu/khôi phục, diễn tập hỏng ổ Box → khôi phục toàn bộ, khởi động lại.
- Desktop: 5 kịch bản mở rộng (chặn sai máy, Mint, bộ gõ, systemd + SSH quản trị, Ubuntu) ĐẠT; 14 unit test Python ĐẠT; mẫu Jinja đọc được.
- Trợ lý AI: bộ chấm 40 câu ĐẠT 98%.
- Chưa thử: máy ảo/máy thật (phiên Cinnamon thật, phần cứng, LAN thật, email qua máy chủ thư thật, tốc độ AI).

## [0.6.0] — 30/9/2026 — Chuẩn bị đóng gói dịch vụ (trước v1.0)
### Thêm
- `scripts/dong-goi-ban-phat-hanh.sh <phiên-bản>`: gói `dist/onebee-os-<phiên-bản>.tar.gz` + `SHA256SUMS` + ghi chú phát hành
  (chỉ file đã commit; kiểm phiên bản khớp; chặn file giống khóa bí mật).
- Kinh doanh: cách tính giá từ chi phí thật (`docs/kinh-doanh/bang-gia.md`), mẫu hợp đồng triển khai + bảo trì có SLA (**bản nháp,
  cần luật sư xem**), biên bản khảo sát khách hàng. Kịch bản 5 video hướng dẫn.
- CI: chạy unit test Python và kiểm mọi mẫu Jinja đọc được; shellcheck thêm `onebee-ho-tro`.
### Sửa
- CI đỏ từ 0.4.0 (shellcheck SC2015 trong test, ansible-lint `command-instead-of-module`) → xanh lại.
- README viết lại theo sản phẩm thật: bỏ số liệu không có nguồn ("hàng trăm triệu"), bỏ công nghệ không dùng (vLLM, Grafana,
  Rocky, Preseed); trạng thái nói rõ chưa thử máy thật; bảng giấy phép OSI / fair-code.
- Demo web: model mô phỏng đổi sang Gemma 4 (đúng sản phẩm), bỏ câu "tiết kiệm hàng triệu đồng" chưa có nguồn.
### Kiểm thử (30/9)
- Gói `onebee-os-0.6.0.tar.gz`: `sha256sum -c` đạt; giải nén ra thư mục riêng rồi chạy test cài Desktop trên Mint 22.3 (container): đạt.
- CI: lint + unit test xanh.

## [0.5.0] — 30/9/2026 — Chuẩn bị chạy thử tại đơn vị (mô hình điểm)
### Thêm
- Biểu mẫu "Báo cần hỗ trợ" (n8n quy trình 07): ghi sổ `/srv/onebee/ho-tro/yeu-cau.csv`, email cho kỹ thuật (GẤP ghi ở tiêu đề;
  email lỗi không làm mất yêu cầu). Mục menu "Báo cần hỗ trợ (OneBee)" trên máy trạm.
- Biểu mẫu kỹ thuật ghi xử lý (quy trình 08, tài khoản `kythuat` riêng) và khảo sát hài lòng 5 câu ẩn danh (quy trình 09).
- `onebee-box bao-cao-tuan [ngày]`: nhật ký tuần Markdown (yêu cầu theo loại, còn mở, công xử lý, thời gian từ báo đến xong,
  số lần quay về Windows, khảo sát khi ≥ 3 phiếu, tình trạng máy) — không in tên người báo, mô tả, góp ý.
- Tài liệu: quy trình chạy thử 4 tuần, giáo án đào tạo 3 buổi, tờ phím tắt; `reports/pilot/` (ngưỡng đạt đề xuất, mẫu báo cáo).
### Sửa
- Sổ hỗ trợ `/srv/onebee/ho-tro` có trong bản sao lưu Box.
### Kiểm thử (30/9, container)
- Box: 73 mục ĐẠT (thêm 6 mục: báo cần hỗ trợ + email GẤP, kỹ thuật ghi xử lý bằng tài khoản riêng, khảo sát ẩn danh,
  nhật ký tuần không lộ tên/nội dung, chỉ nhận loại sự cố có sẵn, máy chủ email hỏng vẫn ghi sổ + dặn gọi điện; menu máy trạm).
- Unit test: 14 mục ĐẠT (báo cáo máy trạm + nhật ký tuần: không lộ tên/nội dung, mã gõ nhầm, nhiều lần xử lý, nhãn khớp biểu mẫu).

## [0.4.0] — 29/9/2026 — Quản lý tập trung máy trạm, hỗ trợ từ xa, bộ đo trước/sau
### Thêm
- Máy trạm báo tình trạng về Box mỗi giờ (IP, gói chờ cập nhật, bản vá bảo mật, cần khởi động lại, ổ trống, sao lưu cuối)
  qua n8n (quy trình 06, khóa riêng cho máy trạm).
- `onebee-box may-tram`: bảng tình trạng + cảnh báo (quá 3 ngày chưa sao lưu, 2 ngày mất liên lạc, ổ < 10%, bản vá bảo mật
  chưa cài, cần khởi động lại); email báo cáo 23:00 nêu từng máy.
- `onebee-box cap-nhat-may <tên>|--tat-ca`: cập nhật máy trạm qua SSH (Ansible trên Box, khóa riêng từng Box,
  tài khoản `onebee-quantri` chỉ nhận khóa từ IP của Box; SSH máy trạm tắt mật khẩu và root).
- `them-may` in 9 dòng cấu hình (thêm tên máy, IP Box, khóa báo tình trạng, khóa SSH quản trị).
- Hỗ trợ từ xa có đồng ý (`onebee-ho-tro`, x11vnc): mã 1 lần, người dùng bấm "Cho phép" mỗi kết nối, tự đóng (ADR 0004).
- `tests/do-dac/do-may.py` + hướng dẫn đo trước/sau; hướng dẫn cài hàng loạt và đường lui bằng Clonezilla.
### Sửa
- Lệnh sao lưu máy trạm chỉ nạp dòng `RESTIC_` (dán cấu hình có ký tự xuống dòng Windows vẫn chạy).
- Phiên bản ghi trong `/etc/onebee-release` và Box: 0.4.0 (trước đó vẫn ghi 0.1.0).
- Hướng dẫn cài Box: bỏ mục "ai mở trước thành quản trị" cho Trợ lý AI/n8n (đã tạo sẵn từ 0.3.0).
### Kiểm thử (29/9, container)
- Box: 67 mục ĐẠT (thêm 8 mục quản lý tập trung: SSH chỉ nhận khóa Box từ IP Box, báo tình trạng, chặn khóa sai/tên bậy,
  `may-tram` nêu máy cần xử lý, cảnh báo cần khởi động lại, cập nhật qua SSH 30 giây, email nêu máy cần xử lý).
- Desktop mở rộng: 5 kịch bản, 79 mục ĐẠT (có hỗ trợ từ xa 6 mục, bộ đo trước/sau).
- Chưa thử trên máy thật (cài 3 máy, SSH bật kiểu socket, Tailscale, đo trước/sau).

## [0.3.0] — 29/9/2026 — Trợ lý AI Gemma + quy trình n8n qua email
### Thêm
- Trợ lý OneBee trên Box: model `gemma4:e2b-it-qat` (ADR 0003), lời dặn tiếng Việt (có mục soạn văn bản theo NĐ 30/2020),
  tài khoản quản trị tạo sẵn, tắt đăng ký tự do, khóa API riêng từng máy trạm chỉ gọi được hỏi đáp.
- Lệnh `hoi` trên máy trạm (role `ai-cli`, cấu hình `/etc/onebee-hoi.conf`).
- 5 quy trình n8n qua email: báo cáo sao lưu (+ máy trạm quá 3 ngày chưa sao lưu), nhắc hạn thuế/BHXH/báo cáo,
  tóm tắt PDF bằng AI nội bộ, nhập đơn hàng, tổng hợp đơn hàng 17:00; chủ n8n tạo sẵn; `onebee-box dat-mat-khau-email`, `email-thu`.
- Bộ chấm AI: 40 câu tiếng Việt, 5 nhóm, ngưỡng chặt; `tests/ai/cham-diem-model.py` (chấm lại được từ CSV); báo cáo `reports/ai/`.
### Kết quả chấm (máy thử 2 vCPU, không GPU)
- `gemma4:e2b-it-qat` ĐẠT (40 câu × 3 lần: 98% ý bắt buộc, 0 lần bịa); `gemma3:1b`, `gemma3:4b` không đạt.
### Sửa
- Máy trạm v0.1 tự đổi `sao-luu.env` → `may-tram.env`; `/etc/onebee` giữ 0700. Lịch nhắc hạn thêm BHXH (Luật BHXH 2024).
- Test tóm tắt PDF: hỏi trạng thái trước khi mở trang kết quả (mở sớm thì n8n giữ kết nối mãi).
- Lệnh `hoi` bị lỗi 400 "Model not found": Open WebUI v0.11 chặn tài khoản thường dùng Trợ lý khi model nền chưa có bản ghi
  + quyền đọc → bộ cài tạo bản ghi model nền (ẩn khỏi danh sách chọn, mở quyền đọc).
### Kiểm thử (29/9, container)
- Box: 59 mục ĐẠT (cài 2 lần, AI, 7 bước n8n + tóm tắt PDF, sao lưu, máy trạm `hoi`, chỉ-thêm, bản ngày tương lai, khởi động lại).
  Chưa chạy trên máy Box thật.

## [0.2.0] — 28/9/2026 — OneBee Box v0.1 + kiểm thử mở rộng Desktop
### Thêm
- **OneBee Box** (`box/`): bộ cài Ubuntu Server 24.04 + Ansible; Docker Compose gồm trang giới thiệu (Caddy),
  Ollama (không mở cổng ra LAN), Open WebUI (tiếng Việt, tắt AI đám mây, tắt thu thập dữ liệu), n8n, Uptime Kuma,
  rest-server (`--private-repos --append-only`); Samba thư mục chung (bắt buộc mật khẩu); khóa bí mật sinh ngẫu nhiên.
- Lệnh `onebee-box`: `trang-thai`, `them-may`, `sao-luu` (Box → ổ ngoài 23:00 hằng ngày, tạm dừng dịch vụ có CSDL lúc chụp),
  `khoi-phuc-thu`.
- Desktop role `backup-client`: sao lưu `/home` lên Box 12:00 hằng ngày (chạy bù khi máy bật lại).
- Kiểm thử: `tests/desktop/run-desktop-extended-tests.sh` (5 kịch bản, gõ Telex thật qua IBus), `tests/box/…` (Docker lồng + systemd).
- ADR 0002 (nền tảng Box), hướng dẫn cài Box, `tests/README.md`.
### Bảo mật / an toàn dữ liệu (sau code review)
- Sao lưu Box: bắt buộc ổ ngoài đã gắn (mountpoint); kho chỉ tạo bằng `onebee-box khoi-tao`; khóa lệnh chạy chồng (flock).
- Chống bản sao lưu giả mạo ngày tương lai; giữ mọi bản 30 ngày của máy trạm.
- `onebee-box in-khoa` để cất khóa ngoài Box; hướng dẫn khôi phục toàn bộ.
- Chỉ dừng dịch vụ trong lúc chụp dữ liệu CSDL; bẫy chạy lại dịch vụ đặt TRƯỚC khi tạm dừng.
- Mật khẩu rest-server không lộ trong danh sách tiến trình; Samba chỉ nhận dải mạng nội bộ; giới hạn nhật ký Docker;
  IP in cho máy trạm lấy từ cổng ra mạng chính (hoặc `onebee_box_address`); không cài đè khi đã có Docker CE.
### Sửa (phát hiện nhờ kiểm thử)
- Font: Caladea (thay Cambria) thiếu chữ tiếng Việt → chữ có dấu bị lẫn font. Nay thay Cambria bằng Noto Serif
  (fontconfig + bảng thay font của LibreOffice).
- Bộ cài thiếu `python3-debian` trên Ubuntu gốc → lỗi thêm kho PPA. Đã thêm.
- n8n không chạy trên máy tắt IPv6 (mặc định nghe `::`) → đặt `N8N_LISTEN_ADDRESS=0.0.0.0`.

## [0.1.0] — 28/9/2026 — OneBee OS Desktop v0.1
### Thêm
- `desktop/onebee-install.sh` + playbook Ansible: tiếng Việt (locale, gói ngôn ngữ, IBus + Bamboo), font tương thích
  Microsoft, LibreOffice tiếng Việt lưu mặc định .docx/.xlsx/.pptx, hình nền OneBee, tự động cập nhật mintupdate.
- Kiểm thử tự động trong container Linux Mint 22.3 (có mint-artwork như máy thật): cài 2 lần (idempotent), 31 mục kiểm tra + 4 mục LibreOffice kiểm qua UNO.
- Bảo mật: PPA ibus-bamboo bị giới hạn chỉ cấp gói `ibus-bamboo` (apt pin), khóa ký lưu sẵn trong repo.
- Chờ khóa dpkg tối đa 10 phút (máy mới cài thường đang tự cập nhật ngầm).
- CI GitHub Actions: shellcheck, yamllint, ansible-lint, cài thử trên Mint 22.3.
- ADR 0001 (chọn nền tảng), `LICENSES.md` (giấy phép thành phần), hướng dẫn cài đặt.
### Đổi
- Chuyển hồ sơ dự thi vào `docs/hoi-thi/`.
- Demo web: bỏ số "80.000.000đ" và "Giảm 80%" chưa có nguồn đo — thay bằng "Theo báo giá" / "Đo khi thí điểm".
