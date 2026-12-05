<p align="center">
  <img src="https://img.shields.io/badge/🐝_HTX_OneBee-Open_Source_OS-e85d04?style=for-the-badge&labelColor=0a1628" alt="OneBee Open Source"/>
</p>

<h1 align="center">🐧 Hệ điều hành & Tự động hóa Open Source</h1>

<p align="center">
  <strong>OneBee OS — máy văn phòng Linux tiếng Việt + máy chủ nội bộ có AI chạy tại chỗ, cho HTX và doanh nghiệp nhỏ</strong>
</p>

<p align="center">
  <a href="https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/actions/workflows/ci.yml"><img src="https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
  <a href="https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/releases"><img src="https://img.shields.io/github/v/release/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source?include_prereleases&style=flat-square&label=Ph%C3%A1t%20h%C3%A0nh&color=00d4aa" alt="Phát hành"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=flat-square" alt="License MIT"/></a>
  <a href="https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/commits"><img src="https://img.shields.io/github/last-commit/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source?style=flat-square&label=C%E1%BA%ADp%20nh%E1%BA%ADt" alt="Cập nhật"/></a>
  <img src="https://img.shields.io/badge/AI-ch%E1%BA%A1y%20t%E1%BA%A1i%20ch%E1%BB%97%20(Gemma%204)-8a2be2?style=flat-square" alt="AI chạy tại chỗ"/>
</p>

<p align="center">
  <a href="docs/huong-dan/huong-dan-cai-dat-tu-a-den-z.md"><b>📖 Cài từ A đến Z</b></a> ·
  <a href="#-tài-liệu">Tài liệu</a> ·
  <a href="tests/README.md">Kiểm thử</a> ·
  <a href="SECURITY.md">Bảo mật</a> ·
  <a href="CONTRIBUTING.md">Đóng góp</a>
</p>

---

## 🎯 Vấn đề
- Máy văn phòng ở HTX, hộ kinh doanh, doanh nghiệp nhỏ thường dùng phần mềm không bản quyền → rủi ro pháp lý, dễ nhiễm mã độc.
- Không có người chuyên CNTT: không ai sao lưu, cập nhật, không ai hỗ trợ khi máy hỏng.
- Muốn dùng AI nhưng ngại đưa dữ liệu nội bộ lên dịch vụ nước ngoài.

## 💡 Sản phẩm
| Thành phần | Làm gì |
|---|---|
| **OneBee OS Desktop** | Bộ cài biến Linux Mint 22 thành máy văn phòng tiếng Việt: gõ Telex (IBus + Bamboo), LibreOffice lưu mặc định .docx/.xlsx, font thay thế giữ bố cục file Word, tự cập nhật, tự sao lưu lên Box, nhân viên tự lấy lại tệp lỡ xóa và đổi mật khẩu (Trung tâm OneBee), nút Trợ lý AI mở thẳng khu Trợ lý trên web (lệnh `hoi` cho người quen dòng lệnh), báo cần hỗ trợ, hỗ trợ từ xa có đồng ý |
| **OneBee Box**, **máy trạm đi công tác** dùng dịch vụ của Box qua VPN NetBird (giao diện 0 dòng lệnh trong Trung tâm OneBee & Sổ điều hành, duyệt từng máy, tự thu hồi & xóa peer) | Bộ cài máy chủ nội bộ (Ubuntu Server 24.04) theo kiến trúc **DX-OS Open-Core**: đăng nhập một lần (Authelia), cơ sở dữ liệu PostgreSQL có API tự sinh và phân quyền tới từng dòng, kho tệp có kiểm dịch mã độc, động cơ quy trình Node-RED (duyệt đơn, email báo cáo, nhắc hạn thuế/BHXH), Trợ lý AI tiếng Việt chạy tại chỗ (Gemma 4 qua Ollama), ứng dụng **Sổ điều hành** H-P-D-I (kèm trang **Quản trị đơn vị**: quản lý thêm người, phòng ban, máy trạm, sao lưu, email bằng chuột) kèm **sổ kho và sổ kế toán nhật ký kép** (duyệt đơn tự xuất kho và sinh bút toán, xuất CSV), thư mục chung, **phòng ban** (thư mục riêng mà phòng khác không thấy, phần mềm riêng, sao lưu riêng từng phòng), **máy trạm xin vào Box và được duyệt trên web** (so mã 6 số, không chép cấu hình bằng tay), sao lưu 2 tầng chống mã độc tống tiền, quản lý và cập nhật máy trạm từ 1 lệnh, **máy trạm đi công tác** dùng dịch vụ của Box qua VPN NetBird (giao diện 0 dòng lệnh, duyệt từng máy 14 ngày mặc định, thu hồi tức thì) |
| **Dịch vụ** | Khảo sát → sao lưu nguyên ổ Windows → cài → đào tạo 3 buổi → bảo trì (theo dõi báo cáo hằng ngày, xử lý yêu cầu hỗ trợ có đo thời gian) |

```
 Máy trạm (Linux Mint + OneBee OS)                 OneBee Box (Ubuntu Server 24.04, trong LAN)
 ├─ gõ tiếng Việt, LibreOffice          sao lưu    ├─ Caddy (HTTPS) → Authelia (đăng nhập một lần) → API, kho tệp, AI, Sổ điều hành
 ├─ onebee-sao-luu (12:00)         ───────────────▶├─ restic rest-server (chỉ-thêm) · Box tự sao lưu 23:00 vào ổ Box (ổ ngoài: tùy chọn)
 ├─ onebee-bao-tinh-trang (mỗi giờ) ──────────────▶├─ PostgreSQL + Node-RED: đơn hàng, hỗ trợ, khảo sát, email báo cáo, nhắc hạn
 ├─ hoi "câu hỏi"                   ──────────────▶├─ Ollama (Gemma 4) — không gửi dữ liệu ra ngoài · Samba: thư mục chung
 └─ onebee-ho-tro (khi người dùng bấm)◀──SSH────── └─ Quản trị đơn vị (web) · onebee-box (kỹ thuật): duyet-may, cap-nhat-may …
```

<p align="center">
  <img src="docs/huong-dan/anh/16-workflow-2-phan-he.svg" alt="Sơ đồ workflow triển khai và kết nối 2 phân hệ OneBee OS Desktop và OneBee Box"/>
  <br/><sub>Luồng triển khai và phối hợp giữa 2 phân hệ: Máy trạm OneBee OS Desktop (Linux Mint 22.3) và Máy chủ OneBee Box (Ubuntu Server 24.04)</sub>
</p>

<table>
  <tr>
    <td width="50%"><img src="docs/huong-dan/anh/01-trang-gioi-thieu-box.png" alt="Trang giới thiệu OneBee Box"/><br/><sub>Trang giới thiệu của OneBee Box trong mạng LAN</sub></td>
    <td width="50%"><img src="docs/huong-dan/anh/02-tro-ly-ai-tieng-viet.png" alt="Trợ lý OneBee soạn thông báo tiếng Việt"/><br/><sub>Trợ lý AI tiếng Việt chạy tại chỗ soạn thông báo họp HTX</sub></td>
  </tr>
</table>


## 🏛️ Kiến trúc DX-OS Open-Core
OneBee Box được dựng theo Khung kiến trúc Hệ điều hành Chuyển đổi số (DX-OS) của Đề thi OLP 2026:
- **Tầng Nền tảng Dịch vụ Lõi số** (chạy ngầm, không giao diện người dùng cuối): Caddy, Authelia, PostgreSQL + PostgREST, SeaweedFS + ClamAV, Node-RED, Ollama + dịch vụ RAG, restic.
- **Tầng Không gian Năng lực số**: ứng dụng Sổ điều hành đi trọn bốn không gian H-P-D-I (gửi đơn kèm tệp, duyệt, bảng điều hành, hỏi Trợ lý AI), chỉ gọi API của tầng dưới.
- **Tầng Nền tảng Kinh doanh số**: định hướng, chưa có ứng dụng cắm-rút.

Chi tiết, bốn nguyên lý thiết kế và phần chưa làm: [docs/kien-truc-dx-os.md](docs/kien-truc-dx-os.md) · Lộ trình: [ROADMAP.md](ROADMAP.md).

## 🚀 Cài đặt
> **Người không chuyên**: làm theo [Hướng dẫn cài từ A đến Z](docs/huong-dan/huong-dan-cai-dat-tu-a-den-z.md) — có sơ đồ, từng lệnh dán được, kết quả phải thấy.

Bản phát hành (file nén + SHA256SUMS): [Releases](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/releases).
Tự thử trên máy ảo trước khi cài cho đơn vị: [thu-nghiem-tren-may-ao.md](docs/huong-dan/thu-nghiem-tren-may-ao.md).

**Máy trạm** — Linux Mint 22.x 64-bit, có Internet. Dán nguyên khối này vào terminal: tải bản phát hành mới nhất, kiểm SHA256 (sai là dừng), giải nén rồi chạy bộ cài:
```bash
cd "$(mktemp -d)" && R=mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source \
 && V=$(curl -fsSL "https://api.github.com/repos/$R/releases/latest" | sed -n 's/.*"tag_name": *"v\([^"]*\)".*/\1/p') \
 && curl -fsSLO "https://github.com/$R/releases/download/v$V/onebee-os-$V.tar.gz" -O "https://github.com/$R/releases/download/v$V/SHA256SUMS" \
 && sha256sum -c SHA256SUMS && tar xzf "onebee-os-$V.tar.gz" && cd "onebee-os-$V" && sudo ./desktop/onebee-install.sh
```
**Box** — Ubuntu Server 24.04 LTS 64-bit trong LAN: như trên, lệnh cuối là `sudo ./box/onebee-box-install.sh`.
Nâng cấp Box từ 2.2.0 lên 2.3.x: lượt cài đầu tạo lại mạng của Docker theo dải riêng `10.213.0.0/16`, dịch vụ gián đoạn vài phút; chạy vào giờ không ai dùng.
Từ 2.3.0 lên 2.3.x chỉ đổi trang web, không tạo lại mạng Docker; nâng Box trước, rồi chạy lại bộ cài trên từng máy trạm để có nút Trợ lý AI trên web và Đổi mật khẩu.
Từ 2.3.1 lên 2.3.2 chỉ cần chạy lại bộ cài Box (trang chủ, lời dặn của Trợ lý AI); máy trạm không bắt buộc.
Từ 2.3.3 lên 2.3.4 chỉ đổi tài liệu và kiểm thử, không cần nâng cấp.
Từ 2.3.2 lên 2.3.3 không đổi chức năng, không bắt buộc nâng cấp; nếu chạy lại bộ cài Box, lượt đầu dựng lại image kiểm dịch ClamAV (cần Internet, vài phút).

**Nối máy trạm với Box** (từ 2.1.0, không chép file cấu hình bằng tay):
1. Tạo phòng ban một lần: quản lý mở Sổ điều hành → **Quản trị đơn vị** → thẻ **Phòng ban** (Box đã bật HTTPS), hoặc kỹ thuật chạy trên Box `sudo onebee-box them-phong ke-toan "Phòng Kế toán" gnucash`. Mỗi phòng có thư mục riêng (phòng khác không vào được, không thấy) và phần mềm riêng.
2. Trên máy trạm, dùng khối lệnh trên nhưng thay lệnh cuối bằng `sudo ./desktop/onebee-xin-vao --ten ketoan-01 --phong ke-toan`. Máy tự tìm Box trong LAN và hiện mã 6 số.
3. Trên Box, mở Sổ điều hành → thẻ **Máy trạm** (hoặc chạy `sudo onebee-box duyet-may` khi chưa bật HTTPS). So mã, chọn phòng, bấm Duyệt.
4. Gõ lại mã trên máy trạm. Máy nhận cấu hình đã ký và mã hóa, rồi tự cài: sao lưu, Trợ lý AI, thư mục phòng `/mnt/phongban`, phần mềm của phòng.

Chi tiết: [phong-ban-va-may-xin-vao.md](docs/huong-dan/phong-ban-va-may-xin-vao.md).

Muốn lấy mã nguồn mới nhất (chưa phát hành) để thử hoặc đóng góp, dùng `git clone`:
```bash
sudo apt install -y git
git clone https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source.git onebee
cd onebee && sudo ./desktop/onebee-install.sh
```

## 📚 Tài liệu
Hai bộ: **dùng hằng ngày** (nhân viên, quản lý: chỉ bấm chuột, không có dòng lệnh) và **kỹ thuật** (cài đặt, lệnh trên Box).
Bài kiểm `tests/test_khong_dong_lenh.py` chặn dòng lệnh lọt vào bộ dùng hằng ngày.

**Dùng hằng ngày**
| Việc | Tài liệu |
|---|---|
| **Quản trị đơn vị** bằng chuột: người dùng, phòng ban, máy trạm, sao lưu, thông báo | [quan-tri-don-vi.md](docs/huong-dan/quan-tri-don-vi.md) |
| Trợ lý AI trên web, quy trình tự động, email báo cáo | [dung-tro-ly-ai-va-quy-trinh-tu-dong.md](docs/huong-dan/dung-tro-ly-ai-va-quy-trinh-tu-dong.md) |
| Xem tình trạng, cập nhật, thu hồi máy trạm; kỹ thuật xem màn hình giúp | [quan-ly-may-tram.md](docs/huong-dan/quan-ly-may-tram.md) |
| **Phòng ban** (thư mục riêng, phần mềm riêng) và duyệt **máy trạm xin vào** trên web | [phong-ban-va-may-xin-vao.md](docs/huong-dan/phong-ban-va-may-xin-vao.md) |
| **Máy trạm đi công tác** | [may-tram-di-cong-tac.md](docs/huong-dan/may-tram-di-cong-tac.md) |
| **Sổ kho và sổ kế toán** (nhập kho, duyệt đơn tự trừ tồn, nhật ký kép, xuất CSV) | [dung-so-kho-va-ke-toan.md](docs/huong-dan/dung-so-kho-va-ke-toan.md) |
| Cảnh báo qua Telegram | [cai-dat-thong-bao-telegram.md](docs/huong-dan/cai-dat-thong-bao-telegram.md) |
| Đào tạo nhân viên, tờ phím tắt, kịch bản video | [dao-tao-buoi-1-3.md](docs/huong-dan/dao-tao-buoi-1-3.md) · [to-phim-tat.md](docs/huong-dan/to-phim-tat.md) · [kich-ban-video-huong-dan.md](docs/huong-dan/kich-ban-video-huong-dan.md) |

**Kỹ thuật**
| Việc | Tài liệu |
|---|---|
| **Cài từ A đến Z cho người không chuyên** | [huong-dan-cai-dat-tu-a-den-z.md](docs/huong-dan/huong-dan-cai-dat-tu-a-den-z.md) |
| Cài máy trạm / Box | [cai-dat-onebee-os-desktop.md](docs/huong-dan/cai-dat-onebee-os-desktop.md) · [cai-dat-onebee-box.md](docs/huong-dan/cai-dat-onebee-box.md) |
| Cài nhiều máy, sao lưu Windows bằng Clonezilla | [cai-hang-loat.md](docs/huong-dan/cai-hang-loat.md) |
| Trợ lý AI (khóa `hoi`, kho tri thức), trình soạn quy trình, email và cảnh báo bằng lệnh | [ky-thuat-tro-ly-ai-va-quy-trinh.md](docs/huong-dan/ky-thuat-tro-ly-ai-va-quy-trinh.md) |
| Quản lý máy trạm bằng lệnh: SSH, cập nhật, xoay khóa, thu hồi, hỗ trợ từ xa VNC | [ky-thuat-may-tram.md](docs/huong-dan/ky-thuat-may-tram.md) |
| Phòng ban, máy xin vào bằng lệnh | [ky-thuat-phong-ban-va-may-xin-vao.md](docs/huong-dan/ky-thuat-phong-ban-va-may-xin-vao.md) |
| Máy đi công tác: NetBird, tường lửa, lệnh dự phòng | [ky-thuat-may-tram-di-cong-tac.md](docs/huong-dan/ky-thuat-may-tram-di-cong-tac.md) |
| Vào máy từ xa để cài tiếp (máy mới cài hệ điều hành, ở nơi khác) | [truy-cap-tu-xa-khi-cai-may.md](docs/huong-dan/truy-cap-tu-xa-khi-cai-may.md) |

**Khác**
| Việc | Tài liệu |
|---|---|
| Kiểm trải nghiệm trên máy thật (phiên Cinnamon, Trợ lý AI, trang chủ Box) | [kiem-thu-trai-nghiem-may-that.md](docs/kiem-thu-trai-nghiem-may-that.md) · kết quả: [reports/trai-nghiem/](reports/trai-nghiem/) |
| Chạy thử tại đơn vị | [chay-thu-tai-don-vi.md](docs/huong-dan/chay-thu-tai-don-vi.md) |
| Đo trước/sau | [do-truoc-sau.md](docs/huong-dan/do-truoc-sau.md) |
| **Kiến trúc DX-OS Open-Core** (3 tầng, 4 nguyên lý), giao diện API, lộ trình | [kien-truc-dx-os.md](docs/kien-truc-dx-os.md) · [openapi-dxos.md](docs/api/openapi-dxos.md) · [ROADMAP.md](ROADMAP.md) |
| **Tự chấm theo tiêu chí OLP 2026** (có lệnh kiểm) | [olp-2026-tu-cham-pof.md](docs/olp-2026-tu-cham-pof.md) |
| Quyết định kiến trúc | [docs/adr/](docs/adr/) · Lõi DX-OS open-core (SSO, cổng API, dữ liệu, kho tệp, quy trình): [ADR 0006](docs/adr/0006-loi-dx-os-open-core.md) · Thay đổi: [CHANGELOG.md](CHANGELOG.md) |

## 📌 Trạng thái (2.3.4)
- ✅ **Đủ tính năng cho một đơn vị**: máy trạm, Box, Trợ lý AI chạy tại chỗ, quy trình email, quản lý máy trạm, hỗ trợ từ xa, sổ hỗ trợ + khảo sát,
  giám sát, HTTPS nội bộ (CA riêng của Box), xoay khóa, **khôi phục toàn bộ Box khi hỏng ổ**; giao diện quen thuộc như Windows
  (thanh tác vụ ghim sẵn ứng dụng, Win+E/D/L, LibreOffice dạng Ribbon).
- ✅ **Lõi DX-OS Open-Core** (từ 1.3.0): đăng nhập một lần, API dữ liệu phân quyền tới từng dòng, kho tệp có kiểm dịch mã độc,
  quy trình Node-RED, AI trên lõi, ứng dụng Sổ điều hành — [kiến trúc](docs/kien-truc-dx-os.md), [ADR 0006](docs/adr/0006-loi-dx-os-open-core.md).
- 🆕 **Mới ở 2.0.0**:
  **máy trạm đi công tác** qua VPN (hiện hành dùng NetBird `wt0`: chỉ mở 3 cổng, thu hồi cắt cả kết nối đang mở, máy tự chọn đường LAN/VPN —
  [hướng dẫn](docs/huong-dan/may-tram-di-cong-tac.md), [ADR 0008](docs/adr/0008-may-tram-di-cong-tac-qua-vpn.md));
  **sổ kho và sổ kế toán nhật ký kép** trong Sổ điều hành — duyệt đơn tự trừ tồn và ghi bút toán, thủ kho nhập kho, xuất CSV
  ([hướng dẫn](docs/huong-dan/dung-so-kho-va-ke-toan.md)); sửa các lỗi tìm ra khi thử trên Box thật ([CHANGELOG.md](CHANGELOG.md)).
- 🔧 **Bản vá 2.0.1–2.0.3** (lỗi tìm ra khi thử trên máy ảo Linux): tải chữ ký ClamAV lần đầu không còn hỏng; cài lại Box báo `changed=0`;
  **Box đổi mạng khi đang chạy** (thay router, đổi dải DHCP) tường lửa tự nhận dải LAN mới trong vòng 1 phút, không còn chặn SSH và trang chủ
  ([CHANGELOG.md](CHANGELOG.md)).
- 🆕 **Mới ở 2.1.0**: **phòng ban** — mỗi phòng có thư mục riêng (phòng khác không vào được, không thấy), phần mềm riêng, sao lưu
  và khôi phục riêng từng phòng; **máy trạm xin vào Box**, quản trị so mã 6 số rồi bấm duyệt trên Sổ điều hành, máy tự nhận cấu hình đã ký
  và mã hóa ([hướng dẫn](docs/huong-dan/phong-ban-va-may-xin-vao.md), [ADR 0009](docs/adr/0009-phong-ban-va-may-tram-xin-vao.md));
  **Box tự sao lưu vào ổ dữ liệu của Box** ngay từ đêm đầu, ổ ngoài thành tùy chọn để chống hỏng ổ.
- 🔧 **Bản vá 2.1.1** (thử 2.1.0 trên Box thật và máy Mint thật): Box nâng cấp từ 2.0.x nay nhận đủ luồng máy trạm xin vào
  (trước đó trả 404); máy bỏ dở rồi xin lại cùng tên không còn bị chặn; sao lưu máy trạm có bộ nhớ đệm riêng ([CHANGELOG.md](CHANGELOG.md)).
- 🆕 **Mới ở 2.2.0**: chuyển kết nối công tác & hỗ trợ từ xa từ Tailscale sang **NetBird (`wt0`)** (thương mại 0 đồng, hạn mặc định 14 ngày, tự dọn Tailscale cũ khi nâng cấp);
  thống nhất tên `BOX_TEN` qua LAN và VPN để không hỏi lại mật khẩu Samba; **giao diện 0 dòng lệnh** trên thẻ *Làm việc từ xa* của Trung tâm OneBee và **Sổ điều hành → `[M] Máy trạm`** (2 lớp TOTP);
  tự động cấp setup key / xóa peer fail-closed qua NetBird REST API ([hướng dẫn](docs/huong-dan/may-tram-di-cong-tac.md), [ADR 0008](docs/adr/0008-may-tram-di-cong-tac-qua-vpn.md), [CHANGELOG.md](CHANGELOG.md)).
- 🆕 **Mới ở 2.3.0**: **trang Quản trị đơn vị** — quản lý thêm người, phòng ban, máy trạm, sao lưu, email bằng chuột trên Sổ điều hành;
  **nhân viên tự lấy lại tệp lỡ xóa** trong Trung tâm OneBee; Docker trên Box dùng dải mạng riêng nên vào được khi Box nối wifi điện thoại
  ([CHANGELOG.md](CHANGELOG.md)).
- 🆕 **Mới ở 2.3.1**: nút **Trợ lý AI** mở thẳng khu Trợ lý trên trình duyệt, nút **Đổi mật khẩu** trong Trung tâm OneBee và Sổ điều hành;
  tài liệu chia hai bộ — **dùng hằng ngày** chỉ bấm chuột ([quan-tri-don-vi.md](docs/huong-dan/quan-tri-don-vi.md)) và **kỹ thuật**; bài kiểm chặn dòng lệnh lọt vào
  tài liệu và giao diện người dùng ([CHANGELOG.md](CHANGELOG.md)).
- 🔧 **2.3.2–2.3.4**: hướng dẫn cài và trang chủ Box theo giao diện mới; dòng giấy phép SPDX cho cả tệp cấu hình, dữ liệu chấm AI và hồ sơ nội bộ
  thôi công khai, gói phát hành chạy được bài kiểm đơn vị ngoài kho mã; CI kiểm tài liệu khớp mã và quy ước commit, việc còn mở theo dõi trên [Issues](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues) ([CHANGELOG.md](CHANGELOG.md)).
- ✅ **Đã kiểm tự động** ở mỗi thay đổi ([CI](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/actions/workflows/ci.yml)):
  Box cài thật trong Docker lồng (đăng nhập một lần, API, kho tệp, AI, sao lưu/khôi phục, tường lửa, máy công tác C1–C11),
  máy trạm cài thật trong container Linux Mint 22.3; cả hai bộ cài chạy lần 2 `changed=0 failed=0`; lint sạch. Cách chạy: [tests/README.md](tests/README.md).
- ✅ **Đã thử trên Box thật và máy Linux Mint thật** (12/2026: cài đặt, máy trạm xin vào Box, sao lưu, Trợ lý AI đều đạt) **và trên máy ảo VMware** (phiếu thử chi tiết giữ nội bộ): máy Mint sạch cài từ đầu bằng đúng lệnh ở mục Cài đặt và Box nâng cấp 1.2.0 → 1.3.1; máy công tác qua NetBird `wt0`, nâng cấp 2.1.x → 2.2.0 và luồng E2E Sổ điều hành/Trung tâm OneBee; sổ kho và kế toán đầu-cuối với 4 vai trò trên Box; bài kiểm Box đầy đủ (bản 2.0.2, máy ảo Linux) đạt **251/251 mục**,
  Box thật nâng sạch lên 2.0.2 kèm xoay CA sang IP mới, cài lại `changed=0`;
  Box nâng cấp tại chỗ 2.2.0 → 2.3.0: mạng Docker chuyển sang dải riêng, cài lại `changed=0 failed=0`, trang web và thư mục chung chạy bình thường;
  bản 2.3.1 trên Box và máy Mint: nút Trợ lý AI mở đúng khu và hỏi được, nút Đổi mật khẩu tới trang đổi mật khẩu, cả hai bộ cài lần 2 `changed=0`.
- ✅ Model AI chọn bằng bộ chấm 40 câu tiếng Việt (98%): [ADR 0003](docs/adr/0003-chon-model-ai-gemma.md). Câu trả lời và phiếu chấm giữ riêng, không công khai.


## 🤝 Đóng góp và bảo mật
- Báo lỗi / đề xuất: [Issues](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues) (có mẫu sẵn) · Hướng dẫn đóng góp, cách chạy kiểm thử: [CONTRIBUTING.md](CONTRIBUTING.md)
- Lỗ hổng bảo mật: **báo riêng**, không mở Issue — [SECURITY.md](SECURITY.md) · Quy tắc ứng xử: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- Thấy dự án hữu ích? Bấm ⭐ để nhiều HTX biết tới hơn.

## ⚖️ Giấy phép
**Vì sao MIT:** đơn vị nhỏ (HTX, hộ kinh doanh) được dùng, sửa, cài lại cho đơn vị khác và bán dịch vụ cài đặt, bảo trì mà không phải công bố lại mã riêng; MIT tương thích với mọi thành phần Apache-2.0, BSD, PostgreSQL License bên dưới. Thành phần GPL (ClamAV, Samba, Ansible) chạy như chương trình riêng, không liên kết vào mã của dự án.
Mã nguồn repo: **MIT** ([LICENSE](LICENSE)). Thành phần giữ giấy phép của tác giả ([LICENSES.md](LICENSES.md)). Lưu ý khi giới thiệu "mã nguồn mở":
| Thành phần | Giấy phép |
|---|---|
| Linux Mint/Ubuntu, LibreOffice, IBus/Bamboo, restic, Samba, x11vnc | Nguồn mở (chuẩn OSI) |
| Gemma 4 | Apache-2.0 (theo model card) |
| Node-RED | Apache-2.0 — nguồn mở chuẩn OSI; thay động cơ quy trình fair-code cũ |
| PostgreSQL, pgvector | PostgreSQL License (kiểu BSD/MIT) |
| PostgREST, Uptime Kuma, Ollama | MIT |
| Authelia, Caddy, SeaweedFS | Apache-2.0 |
| ClamAV | GPL-2.0-only; image dựng cục bộ **bỏ `libclamunrar`** (giấy phép UnRAR không thuộc OSI) |

## 📞 Liên hệ

**Tác giả dự án: Dương Minh Thiện**
- 📱 0777 794 089
- 📩 thien20071005@gmail.com

**Hợp tác xã OneBee**
- 📍 45 đường số 6, KDC Thái Dương, Phường Long An, Tây Ninh
- 📱 0385 944 909
- 🔢 MST: 1102128064
- 👤 Người đại diện: Dương Minh Thiện
