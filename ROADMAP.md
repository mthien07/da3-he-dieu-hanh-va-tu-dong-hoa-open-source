# Lộ trình OneBee OS

Tài liệu này tách rõ **đã phát hành**, **đang hoàn thiện** và **định hướng**. Chỉ mục đầu có bằng chứng chạy được; hai mục sau là kế hoạch, chưa có cam kết về thời điểm.
Chi tiết thay đổi từng bản: [CHANGELOG.md](CHANGELOG.md). Kiến trúc: [docs/kien-truc-dx-os.md](docs/kien-truc-dx-os.md).

## Đã phát hành
| Bản | Ngày | Nội dung | File tải |
|---|---|---|---|
| 1.0.0 | 15/10/2026 | Bộ cài máy trạm (Linux Mint 22.x: gõ Telex, LibreOffice .docx/.xlsx, `hoi`, tự sao lưu) và OneBee Box (Ubuntu Server 24.04: Trợ lý AI chạy tại chỗ, sao lưu hai tầng, giám sát, thư mục chung, quản lý tập trung máy trạm, HTTPS nội bộ bằng CA riêng) | `.tar.gz` + `SHA256SUMS` |
| 1.1.0 | 22/10/2026 | Trang chủ Box tìm thấy bằng `onebee.local`, bộ tự chẩn đoán, trợ lý mở file Windows, kho mẫu soạn văn bản hành chính, cảnh báo sự cố qua Telegram, bộ cài USB offline | Không có (bản này chưa đính kèm file) |
| 1.2.0 | 14/11/2026 | Trung tâm OneBee, trang Kiểm tra máy, nhắc sao lưu trễ, mẫu soạn văn bản cho Trợ lý AI | `.tar.gz` + `SHA256SUMS` |
| 1.3.0 | 17/11/2026 | Lõi DX-OS Open-Core: đăng nhập một lần, cổng API, PostgreSQL có API tự sinh, kho tệp có kiểm dịch, Node-RED, AI trên lõi, Sổ điều hành H-P-D-I | `.tar.gz` + `SHA256SUMS` |
| 1.3.1 | 17/11/2026 | Sửa cảnh báo giả của Node-RED trong bộ tự chẩn đoán | `.tar.gz` + `SHA256SUMS` |
| 2.0.0 | 18/11/2026 | Sổ kho và sổ kế toán nhật ký kép, máy trạm đi công tác qua VPN, sửa các lỗi tìm ra khi thử trên Box thật | `.tar.gz` + `SHA256SUMS` |
| 2.0.1, 2.0.2, 2.0.3 | 18/11/2026 | Bản vá: quyền cập nhật chữ ký ClamAV, cài lại Box không còn thay đổi, tường lửa Box theo kịp khi đổi mạng | `.tar.gz` + `SHA256SUMS` |
| 2.1.0 | 19/11/2026 | Phòng ban, máy trạm xin vào Box và được duyệt trên web, sao lưu vào ổ Box | `.tar.gz` + `SHA256SUMS` |
| 2.1.1 | 20/11/2026 | Bản vá: Box nâng cấp từ 2.0.x nhận đủ luồng xin vào | `.tar.gz` + `SHA256SUMS` |
| 2.2.0 | 29/11/2026 | Máy trạm đi công tác qua NetBird và giao diện 0 dòng lệnh | `.tar.gz` + `SHA256SUMS` |
| 2.3.0 | 30/11/2026 | Quản trị đơn vị bằng chuột, nhân viên tự lấy lại tệp | `.tar.gz` + `SHA256SUMS` |
| 2.3.1 | 30/11/2026 | Trợ lý AI trên web, đổi mật khẩu, tài liệu không dòng lệnh | `.tar.gz` + `SHA256SUMS` |
| 2.3.2 | 30/11/2026 | Hướng dẫn cài và trang chủ Box theo giao diện mới | `.tar.gz` + `SHA256SUMS` |
| 2.3.3 | 05/12/2026 | Giấy phép từng tệp đủ hơn, dữ liệu nội bộ thôi công khai, gói phát hành chạy được bài kiểm ngoài kho mã | `.tar.gz` + `SHA256SUMS` |
| 2.3.4 | 05/12/2026 | Tài liệu khớp mã có bài kiểm trong CI, việc còn mở chuyển thành issue, kiểm quy ước commit | `.tar.gz` + `SHA256SUMS` |

Nguồn: [Releases](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/releases).

## Lõi DX-OS Open-Core (dự thi OLP 2026, phát hành từ 1.3.0)
Biến OneBee Box thành nền tảng lõi chạy ngầm theo Khung kiến trúc DX-OS của Đề thi. Chỉ ghi "đã chạy" khi bộ kiểm Box của bản đó đạt.
- Đăng nhập một lần (Authelia, TOTP hai lớp cho `ky_thuat` và `quan_ly`) và cổng API trên Caddy; cầu nối danh tính ký JWT 60 giây.
- Cơ sở dữ liệu PostgreSQL + pgvector, API tự sinh PostgREST, phân quyền tới cấp dòng (RLS) trên mọi bảng; lệnh chuyển sổ cũ vào CSDL.
- Động cơ quy trình Node-RED (luồng phê duyệt, thư báo cáo, nhắc hạn) thay thành phần fair-code trước đây.
- Kho tệp SeaweedFS và kiểm dịch ClamAV (bản bỏ `libclamunrar`); cập nhật chữ ký ClamAV khi Box không có Internet.
- Trợ lý AI và RAG chạy trên lõi (`onebee-ai-rag`, Ollama, Gemma 4), thay giao diện AI có điều khoản thương hiệu.
- Ứng dụng Sổ điều hành đi trọn bốn không gian H-P-D-I; chế độ bản chạy thử công khai với dữ liệu giả lập tự đặt lại lúc 03:00.
- Dòng giấy phép trong từng tệp mã, gói phát hành có `LICENSE`.

Đã thử trên Box thật và máy Linux Mint thật (phiếu thử giữ nội bộ).

## Định hướng (chưa làm, chưa có lịch)
Xếp theo thứ tự ưu tiên hiện tại.
1. **Dữ liệu lạnh phân tích (Lakehouse):** đẩy dữ liệu lịch sử từ PostgreSQL xuống kho đối tượng theo định dạng bảng mở (Apache Iceberg trên SeaweedFS) cho báo cáo nhiều kỳ. Chưa có. ([#85](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/85))
2. **Kết nối thiết bị hiện trường (IoT / OT):** thu cảm biến nhà kho, vườn trồng theo chuẩn NGSI-LD vào cùng đường ống PostgreSQL và Node-RED. Chưa có; hiện chỉ hội tụ tình trạng máy trạm. ([#86](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/86))
3. **Danh mục dữ liệu và phả hệ (OpenMetadata)** khi một đơn vị có nhiều cơ sở dữ liệu liên phòng ban. ([#87](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/87))
4. **Chuỗi cung ứng bản phát hành:** ký gói phát hành và image (Cosign hoặc Minisign) trong quy trình phát hành. ([#74](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/74))
5. **Tầng Nền tảng Kinh doanh số:** khung phát triển ứng dụng cắm-rút (tệp khai báo, lược đồ riêng, lệnh cài/gỡ, ứng dụng mẫu và hướng dẫn cho người ngoài đội) ([#91](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/91)), rồi ứng dụng cắm-rút đầu tiên (hóa đơn điện tử, thanh toán QR) trên API đã có của Tầng 1 ([#88](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/88)).
6. **Nhiều Box chi nhánh:** đồng bộ giữa các Box qua WireGuard hoặc Tailscale, định danh liên kết. ([#89](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/89))
7. **Bản chạy thử công khai** trên một host thật, chạy chế độ dữ liệu giả lập của Sổ điều hành. ([#90](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/90))

Việc nhỏ cho bản tới (bảo mật, thử trên máy thật, kho tệp): [milestone 2.4.0](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/milestone/1). Mọi việc đang mở: [Issues](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues).

## Đóng góp
- Hướng dẫn đóng góp và cách chạy kiểm thử: [CONTRIBUTING.md](CONTRIBUTING.md)
- Báo lỗi, đề xuất: [Issues](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues)
- Báo lỗ hổng bảo mật (riêng tư): [SECURITY.md](SECURITY.md)
