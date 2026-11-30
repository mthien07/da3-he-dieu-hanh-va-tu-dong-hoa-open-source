<!-- doi-tuong: ky-thuat -->
# Chạy thử OneBee OS tại đơn vị (mô hình điểm 4 tuần)

> Tài liệu kỹ thuật. Tài liệu phát cho đơn vị: [quan-tri-don-vi.md](quan-tri-don-vi.md) (quản lý), [dao-tao-buoi-1-3.md](dao-tao-buoi-1-3.md) (nhân viên).

Áp dụng trước hết cho HTX OneBee (2–5 máy + 1 Box), sau đó cho khách hàng đầu tiên. Mục tiêu: **số liệu thật** thay mọi
con số giả định trong hồ sơ, bảng giá, demo.

## 1. Trước khi cài (tuần 0)
**Anh chốt ngưỡng "đạt" trước khi bắt đầu** — 9 tiêu chí, điều kiện bắt đầu (≥ 3 người dùng, danh sách việc bắt buộc)
và cách kết luận ở [`reports/pilot/nguong-dat.md`](../../reports/pilot/nguong-dat.md). Phần lớn số liệu lấy tự động từ
`sudo onebee-box bao-cao-tuan`; phần còn lại ghi tay trong nhật ký tuần.

Khảo sát từng máy (ghi vào bảng ở [cai-hang-loat.md](cai-hang-loat.md), mục 5):
- [ ] Người dùng, công việc chính, **phần mềm đang dùng** (phần mềm kế toán, hóa đơn điện tử, chữ ký số, phần mềm ngân hàng,
      phần mềm chỉ chạy trên Windows → giữ 1 máy Windows hoặc chạy trên web).
- [ ] 3–5 **file mẫu** người dùng hay mở (Word/Excel có bảng, công thức, font lạ) → mở thử bằng LibreOffice trước.
- [ ] Máy in, máy quét, USB token chữ ký số: tên máy, cách kết nối. Thử bằng USB Mint chạy thử (chưa cài).
- [ ] Cấu hình máy (CPU, RAM, ổ HDD/SSD) + **đo "trước"** theo [do-truoc-sau.md](do-truoc-sau.md).
- [ ] Giữ **1 máy Windows dự phòng** cho việc gấp trong 4 tuần.

Cài: Box trước ([huong-dan-cai-dat-tu-a-den-z.md](huong-dan-cai-dat-tu-a-den-z.md) Phần 2), tạo tài khoản quản lý; quản lý cài email
trên **Quản trị đơn vị → Thông báo**. Rồi từng máy theo [cai-hang-loat.md](cai-hang-loat.md) (**sao lưu nguyên ổ Windows bằng Clonezilla
trước**), máy xin vào Box và quản lý duyệt trên web. Quản lý đọc [quan-tri-don-vi.md](quan-tri-don-vi.md). Đào tạo theo
[dao-tao-buoi-1-3.md](dao-tao-buoi-1-3.md), phát [to-phim-tat.md](to-phim-tat.md) (in, dán cạnh màn hình).

## 2. Trong 4 tuần
Hằng ngày (kỹ thuật, 5 phút): đọc email báo cáo 23:00 (sao lưu + tình trạng máy) và email yêu cầu hỗ trợ.
Người dùng báo sự cố bằng **Trung tâm OneBee → Cần giúp đỡ → Báo cần hỗ trợ** (hoặc gọi điện — kỹ thuật tự nhập vào biểu mẫu
**Báo cần hỗ trợ** ở khu [H] của Sổ điều hành để không sót). Xử lý xong: kỹ thuật ghi cách xử lý và số phút vào bảng `onebee.xu_ly_ho_tro`
qua API dữ liệu bằng tài khoản nhóm `ky_thuat` (chưa có màn hình riêng); `bao-cao-tuan` đọc bảng này để tính giờ công.

Cuối mỗi tuần (thứ Sáu):
```bash
sudo onebee-box bao-cao-tuan > nhat-ky-tuan-1.md      # hoặc: sudo onebee-box bao-cao-tuan 2026-10-09
```
Điền phần "Kỹ thuật ghi thêm" (giờ công, phần cứng thay, file không mở được), lưu vào `reports/pilot/nhat-ky-tuan-N.md`.
Nhật ký không chứa tên người báo, nội dung mô tả, góp ý → đưa vào báo cáo được.

![Khảo sát ẩn danh](anh/06-khao-sat-an-danh.png)

Cuối tuần 2 và tuần 4: nhắc mọi người điền **Khảo sát hài lòng** ở khu [H] của Sổ điều hành (ẩn danh, 5 câu, 2 phút).
Cần ít nhất 3 phiếu thì nhật ký mới hiện điểm (giữ ẩn danh ở đơn vị nhỏ). Gửi link cho mọi người cùng lúc, **chạy
`bao-cao-tuan` sau khi đã thu đủ phiếu** (chạy giữa chừng rồi chạy lại sau 1 phiếu mới có thể đoán ra điểm của người đó).

## 3. Đường lui
Việc gấp không làm được trên OneBee OS: dùng máy Windows dự phòng ngay, ghi yêu cầu hỗ trợ loại "Phần mềm chỉ chạy trên Windows".
Người dùng không chịu được: khôi phục ảnh Clonezilla của máy đó (`restoredisk`, khoảng thời gian như lúc sao lưu), ghi lý do.
Dữ liệu đã làm trên OneBee OS: lấy từ bản sao lưu trên Box hoặc thư mục `/home` trước khi khôi phục.

## 4. Kết thúc (tuần 4)
- Đo "sau" trên đúng các máy đã đo "trước".
- Viết `reports/pilot/bao-cao-pilot.md` theo mẫu [../../reports/pilot/mau-bao-cao-pilot.md](../../reports/pilot/mau-bao-cao-pilot.md): so với ngưỡng đã chốt.
- **Dữ liệu thật của đơn vị không đưa lên repo công khai**: chỉ đưa nhật ký tuần (đã ẩn tên) và số đo; không đưa file CSV gốc,
  file mẫu của người dùng, tên khách hàng, số liệu kế toán.
