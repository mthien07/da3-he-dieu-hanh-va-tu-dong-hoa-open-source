<!-- doi-tuong: ky-thuat -->
# Cài OneBee OS từ A đến Z — cho người không chuyên

Tài liệu dẫn từng bước, từ lúc chuẩn bị máy đến khi nhân viên dùng được. Áp dụng cho bản **2.3.4**.
Không cần biết Linux: chỗ nào phải gõ lệnh thì **dán đúng khung xám**, mỗi lần một khung, rồi đọc dòng kết quả cuối.

> Lần đầu làm? Hãy thử trên máy ảo hoặc máy cũ trước ([thu-nghiem-tren-may-ao.md](thu-nghiem-tren-may-ao.md)). Gặp lỗi thì gửi
> thư mục nhật ký `/var/log/onebee/` cho kỹ thuật OneBee.

---

## Phần 0. Hiểu nhanh

### Hai loại máy
| Máy | Là gì | Số lượng |
|---|---|---|
| **OneBee Box** | Máy chủ nhỏ đặt tại đơn vị, bật suốt ngày đêm. Chứa Trợ lý AI tiếng Việt chạy tại chỗ, đăng nhập một lần, Sổ điều hành (đơn hàng, duyệt, kho, kế toán), kho tệp có quét mã độc, thư mục chung và thư mục từng phòng, kho sao lưu, email báo cáo | **1 máy** |
| **Máy trạm OneBee OS** | Máy văn phòng (Linux Mint + OneBee): gõ tiếng Việt, mở file Word/Excel, có sẵn thư mục của phòng và phần mềm của phòng, tự sao lưu lên Box, làm việc từ xa khi đi công tác | Mỗi nhân viên 1 máy |

### Ba vai trò — ai làm phần nào
| Vai trò | Làm gì | Ở đâu |
|---|---|---|
| 🧑‍🔧 **Kỹ thuật** (người cài) | Cài Box, cài từng máy trạm, tạo tài khoản quản lý | Gõ lệnh trên Box và máy trạm — **Phần 2, 3** |
| 👔 **Quản lý đơn vị** | Thêm người, tạo phòng, duyệt máy mới, thu hồi máy, sao lưu, email báo cáo | **Bấm chuột** trên trang **Quản trị đơn vị** — **Phần 4** |
| 🧑‍💼 **Nhân viên** | Làm việc hằng ngày, tự lấy lại tệp lỡ xóa, xin làm việc từ xa, báo cần hỗ trợ | Cửa sổ **Trung tâm OneBee** trên máy — **Phần 5** |

### Lộ trình
| Bước | Việc | Ai | Mất khoảng | Xong khi thấy |
|---|---|---|---|---|
| 1 | [Chuẩn bị](#phần-1-chuẩn-bị-làm-1-lần) phần cứng, 2 USB, mã đơn vị | Kỹ thuật | 1 buổi | Đủ đồ trong mục 1.2 |
| 2 | [Cài OneBee Box](#phần-2-cài-onebee-box-làm-1-lần) | Kỹ thuật | 1–4 giờ (phần lớn là chờ tải) | `[OneBee Box] Hoàn tất.` |
| 3 | [Cài từng máy trạm](#phần-3-cài-từng-máy-trạm) | Kỹ thuật + quản lý duyệt | 30–60 phút mỗi máy | Màn hình làm việc OneBee |
| 4 | [Quản trị hằng ngày](#phần-4-quản-lý-làm-việc-hằng-ngày-trên-trang-quản-trị-đơn-vị) | Quản lý | — | — |
| 5 | [Nhân viên tự phục vụ](#phần-5-nhân-viên-tự-làm-được-gì) | Nhân viên | — | — |
| 6 | [Sao lưu](#phần-6-sao-lưu) — in khóa cất két, tùy chọn ổ ngoài | Kỹ thuật | 15 phút | `ĐẠT` |

### Hình 1. Sau khi cài xong, văn phòng của bạn trông như thế này
```mermaid
flowchart LR
    NET(["🌐 Internet"])
    ROUTER["📶 Router / modem<br/>mạng LAN của đơn vị<br/>vd 192.168.1.x"]

    subgraph VP["🏢 Văn phòng — mạng LAN nội bộ"]
        direction LR
        subgraph TRAM["💻 Máy trạm OneBee OS — chia theo phòng ban"]
            direction TB
            T1["ketoan-01 · Phòng Kế toán"]
            T2["kho-01 · Kho vận"]
            T3["banhang-01 · Kinh doanh"]
        end
        subgraph BOX["🗄️ OneBee Box — 1 máy, bật suốt ngày đêm, IP cố định"]
            direction TB
            SSO["🔐 Đăng nhập một lần /dangnhap/<br/>(5 nhóm quyền, mã 2 lớp)"]
            SO["📋 Sổ điều hành, Kho & Kế toán<br/>+ trang Quản trị đơn vị"]
            FILES["🗂️ Kho tệp + quét mã độc /files/"]
            AI["🤖 Trợ lý AI tiếng Việt chạy tại chỗ"]
            QT["⚙️ Quy trình tự động, email báo cáo"]
            SMB["📁 Thư mục chung & thư mục phòng ban"]
            KHO["🔒 Kho sao lưu máy trạm<br/>+ Box tự sao lưu 23:00"]
        end
        USB[("💽 Ổ sao lưu ngoài<br/>tùy chọn (mục 6.2)")]
    end
    REMOTE["🧳 Máy đi công tác<br/>(qua NetBird VPN)"]

    NET --- ROUTER
    ROUTER --- TRAM
    ROUTER --- BOX
    TRAM -- "HTTPS: Sổ điều hành, Kho tệp, AI, thư mục phòng" --> BOX
    TRAM -- "sao lưu /home lúc 12:00" --> KHO
    BOX -. "sao lưu Box 23:00 (khi bật ổ ngoài)" .-> USB
    BOX -. "cập nhật & đồng bộ máy trạm" .-> TRAM
    REMOTE -. "chỉ mở 443, 445, 8000 qua NetBird" .-> BOX
```
Điểm cần nhớ: dữ liệu và câu hỏi gửi Trợ lý AI **chỉ đi trong mạng LAN của văn phòng** (hoặc qua đường hầm NetBird mã hóa cho máy đi
công tác đã được duyệt — không mở cổng nào trên router). Internet chỉ dùng để tải phần mềm, cập nhật và gửi email báo cáo.

### Hình 2. Các bước cài, theo thứ tự

![Sơ đồ workflow 2 phân hệ OneBee OS Desktop và OneBee Box](anh/16-workflow-2-phan-he.svg)

*Màu trắng: hạ tầng hệ điều hành và mạng LAN · Màu vàng: người làm hoặc bấm duyệt · Màu xanh lá: OneBee tự làm.*

```mermaid
flowchart TD
    P1["<b>1</b> · Chuẩn bị<br/>phần cứng, 2 USB, mã đơn vị, tên máy"]
    subgraph B["🗄️ Box — làm 1 lần (kỹ thuật)"]
        P2a["<b>2.1–2.2</b> · Cài Ubuntu Server<br/>+ giữ IP cố định"]
        P2b["<b>2.3–2.4</b> · Khai mã đơn vị, IP, bật HTTPS<br/>→ chạy bộ cài"]
        P2c["<b>2.5</b> · In khóa cất két<br/>thử khôi phục"]
        P2d["<b>2.6</b> · Tạo tài khoản quản lý"]
    end
    subgraph T["💻 Từng máy trạm"]
        P3a["<b>3.1</b> · Cài Linux Mint + tải OneBee"]
        P3b["<b>3.2</b> · Quản lý tạo phòng ban<br/>(trên web, 1 lần mỗi phòng)"]
        P3c["<b>3.3</b> · Máy xin vào Box<br/>hiện mã 6 số"]
        P3d["<b>3.4</b> · Quản lý so mã, bấm Duyệt<br/>→ máy tự cài"]
        P3e["<b>3.5–3.7</b> · Khởi động lại,<br/>tạo tài khoản nhân viên, kiểm tra"]
    end
    P4["<b>4</b> · Quản lý dùng trang Quản trị đơn vị"]

    P1 --> P2a --> P2b --> P2c --> P2d --> P3a --> P3b --> P3c --> P3d --> P3e
    P3e -- "còn máy khác" --> P3a
    P3e -- "đã cài hết" --> P4
```

### Vài điều cần biết trước khi gõ lệnh
- **Mở cửa sổ lệnh (Terminal):** trên máy trạm Linux Mint bấm **Ctrl + Alt + T**. Trên Box (Ubuntu Server), màn hình đen chính là cửa sổ lệnh.
- **Dán lệnh** vào Terminal: **Ctrl + Shift + V** (không phải Ctrl + V), rồi bấm **Enter**.
- Lệnh có chữ `sudo` sẽ hỏi **mật khẩu của tài khoản đang dùng**. Gõ mật khẩu thì màn hình **không hiện gì** (kể cả dấu *) — cứ gõ rồi Enter.
- Trên máy trạm OneBee, **bấm Super + Space sang tiếng Anh trước khi gõ mật khẩu** (khay hệ thống hiện `en`). Nếu không, bộ gõ Telex biến
  `ee`, `aa`, `s`, `f`… thành chữ có dấu và báo sai mật khẩu.
- Chỗ ghi trong dấu `< >` (ví dụ `<ip-box>`) là **phải thay** bằng giá trị thật, **bỏ cả dấu `< >`**.
- Sửa file bằng `nano`: phím mũi tên để di chuyển, sửa chữ như bình thường. **Lưu: Ctrl + O rồi Enter. Thoát: Ctrl + X.**

---

## Phần 1. Chuẩn bị (làm 1 lần)

### 1.1. Phần cứng
| | OneBee Box | Mỗi máy trạm |
|---|---|---|
| CPU | 64-bit, 4 nhân trở lên | 64-bit (máy 32-bit **không** cài được) |
| RAM | **Tối thiểu 8 GB** (Trợ lý AI chiếm khoảng 4 GB). Nên 16 GB *(khuyến nghị)* | 4 GB trở lên |
| Ổ cứng | 120 GB trở lên (thư mục chung + sao lưu của các máy trạm) | 40 GB trở lên |
| Thêm | *(Tùy chọn)* **1 ổ cứng gắn ngoài** để bản sao lưu Box nằm khác ổ hệ thống (mục 6.2) | — |
| Mạng | Cắm dây mạng (LAN), có Internet khi cài | Có Internet khi cài |

Không cần card đồ họa. Trợ lý AI chạy bằng CPU, chỉ trả lời chậm hơn.

### 1.2. Đồ cần chuẩn bị
- **2 USB** (≥ 8 GB): một USB cài **Ubuntu Server 24.04 LTS** (tải ở ubuntu.com), một USB cài **Linux Mint 22.3 Cinnamon** (tải ở linuxmint.com).
  Ghi file cài vào USB bằng **balenaEtcher** hoặc **Rufus**.
- **Mã đơn vị:** tên viết tắt của đơn vị, **chữ thường, không dấu, không cách**. Ví dụ HTX An Phú → `anphu`.
- **Tên từng máy trạm** theo bộ phận: `ketoan-01`, `kho-01`, `banhang-01`… (chữ thường, số, gạch giữa).
- **Danh sách phòng ban** và phần mềm riêng mỗi phòng cần (ví dụ phòng Kế toán cần GnuCash).
- **Giấy và bút:** bạn sẽ chép một số khóa bí mật để cất két (mục 2.5).

### 1.3. Máy đang chạy Windows? Sao lưu trước
Cài OneBee **xóa sạch ổ cứng**. Trước khi cài lên máy đang dùng Windows, sao lưu nguyên ổ bằng Clonezilla theo
[cai-hang-loat.md](cai-hang-loat.md) mục 1 (đường lui nếu muốn quay lại Windows), và chép riêng dữ liệu quan trọng ra ổ ngoài.
Nên thử USB Linux Mint ở chế độ "chạy thử" trước để chắc wifi, máy in, âm thanh hoạt động.

---

## Phần 2. Cài OneBee Box (làm 1 lần)

### 2.1. Cài Ubuntu Server
1. Cắm USB Ubuntu Server, bật máy, bấm phím chọn thiết bị khởi động (thường là **F12**, **F11**, **F8** hoặc **Esc** tùy hãng) → chọn USB.
2. Làm theo trình cài:
   - Ngôn ngữ và bàn phím: **English** (bản Server không có tiếng Việt; không ảnh hưởng OneBee).
   - Kiểu cài: **Ubuntu Server** (không chọn bản "minimized").
   - Mạng: để tự nhận (DHCP).
   - Ổ đĩa: **Use an entire disk** — chọn ổ trong của máy (**không** chọn ổ ngoài dùng để sao lưu).
   - Tài khoản: tên máy `onebee-box`, tên đăng nhập ví dụ `quantri`, một **mật khẩu mạnh**. Ghi lại.
   - **Đánh dấu "Install OpenSSH server".**
   - "Featured server snaps": **không chọn gì**.
3. Cài xong chọn **Reboot**, rút USB, đăng nhập bằng tài khoản vừa tạo.

### 2.2. Giữ cho Box một địa chỉ IP cố định
Máy trạm tìm Box theo địa chỉ IP, nên **IP của Box không được đổi**. Xem IP hiện tại:
```bash
hostname -I
```
Số đầu tiên (ví dụ `192.168.1.50`) là IP của Box. Vào trang quản trị của **router/modem**, tìm mục **"DHCP Reservation"**, **"Gán IP tĩnh"**
hoặc **"Address Reservation"**, rồi gán IP này cho máy Box. Không vào được router thì nhờ bên lắp mạng làm giúp.

### 2.3. Tải bộ cài và khai 3 thông tin
```bash
sudo apt update && sudo apt install -y git
git clone https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source.git onebee
cd onebee
nano box/ansible/group_vars/all.yml
```
Tìm 3 dòng sau (gần đầu file) và sửa như sau:
```yaml
onebee_box_ma_don_vi: "anphu"            # mã đơn vị ở mục 1.2
onebee_box_dia_chi: "192.168.1.50"       # IP cố định của Box ở mục 2.2
onebee_box_https: true                   # bật HTTPS ngay (xem khung dưới)
```
Lưu (**Ctrl + O**, Enter) và thoát (**Ctrl + X**).

> **Vì sao bật HTTPS ngay?** HTTPS mã hóa mật khẩu đi trong mạng LAN, và là điều kiện để mở **Sổ điều hành**, **trang Quản trị đơn vị**,
> **Kho tệp**, **Trợ lý AI**. Box mới chưa có máy trạm nào nên bật được ngay; máy trạm cài sau tự nhận chứng chỉ của Box khi xin vào.
> Box **đã có máy trạm** đang chạy HTTP thì bật theo mục 7.3.

> **Chốt mã đơn vị và IP trước khi cài máy trạm.** Đổi về sau thì mọi máy trạm phải nhận lại chứng chỉ mới
> (dòng "Thay router, Box đổi IP" ở [Phần 8](#phần-8-khi-có-sự-cố)).

Đơn vị có **nhiều mạng** (ví dụ phòng kế toán ở `192.168.2.x`)? Trong cùng file sửa
`onebee_box_lan_cho_phep: ["192.168.1.0/24", "192.168.2.0/24"]`. Mặc định Box chỉ cho máy **cùng mạng** với nó truy cập.

### 2.4. Chạy bộ cài
```bash
sudo ./box/onebee-box-install.sh
```
- Lần đầu **tải nhiều GB** (riêng Trợ lý AI đã hơn 7 GB). Mạng gia đình 0,2–2 MB/s mất **hơn 3 giờ**. **Cứ để máy chạy, không tắt.**
- Thành công khi thấy: `[OneBee Box] Hoàn tất. Mở trình duyệt vào http://<ip-box>/ để xem các dịch vụ.`
- Báo `LỖI: …` thì đọc câu báo (thường chỉ đúng chỗ cần sửa), sửa rồi **chạy lại đúng lệnh trên**. Chạy lại nhiều lần là an toàn.
- Dừng giữa chừng vì `fatal … connection timed out`: mạng chập chờn, kiểm tra mạng rồi chạy lại.

Mở `http://<ip-box>/` từ máy khác trong mạng, bạn thấy trang giới thiệu Box (tự theo giao diện sáng/tối của máy, trên điện thoại xếp một cột):

![Trang giới thiệu OneBee Box (chế độ sáng)](anh/01-trang-gioi-thieu-box.png)

*Ảnh chụp bản 2.3.1. Dòng **Sao lưu** xanh sau lần sao lưu 23:00 đầu tiên. Chế độ tối: [ảnh](anh/07-box-giao-dien-toi.png),
điện thoại: [ảnh](anh/08-box-giao-dien-dien-thoai.png) (hai ảnh này chụp từ bản cũ hơn, bố cục giống).*

### 2.5. In khóa cất két và thử khôi phục
```bash
sudo onebee-box in-khoa
```
**Chép tay hoặc chụp ảnh toàn bộ nội dung, cất két.** Mất tờ này thì bản sao lưu Box **không mở được**. Trong đó có:
- `samba-onebee`: mật khẩu **thư mục chung**;
- `uptime-kuma-password`: mật khẩu trang **Giám sát**;
- `quy-trinh-soan-luong`: mật khẩu **trình soạn luồng** Node-RED;
- `van-tay-ca-onebee-box`: vân tay chứng chỉ của Box, để đối chiếu khi cài chứng chỉ lên điện thoại, laptop riêng.

Thử khôi phục để chắc bản sao lưu dùng được:
```bash
sudo onebee-box khoi-phuc-thu
```
Phải thấy chữ **`ĐẠT`**.

### 2.6. Tạo tài khoản cho quản lý
Tài khoản **quản lý** và **kỹ thuật** chỉ tạo bằng lệnh trên Box (trang web không tự nâng quyền được). Thay `lan` bằng tên đăng nhập của quản lý:
```bash
sudo onebee-box them-nguoi lan quan_ly
```
- Ghi lại **mật khẩu tạm** (chỉ hiện một lần) và đưa cho quản lý.
- Tài khoản quản lý cần **mã 2 lớp** (ứng dụng Google Authenticator hoặc tương tự trên điện thoại). Lần đăng nhập đầu, trang hỏi một
  **mã xác minh 8 ký tự**; kỹ thuật lấy mã bằng `sudo onebee-box ma-xac-nhan` rồi đọc cho quản lý.
- Tạo thêm tài khoản cho chính kỹ thuật: `sudo onebee-box them-nguoi <tên> ky_thuat`.

Tài khoản nhân viên, thủ kho, kế toán: quản lý **tự tạo trên web** (Phần 4), không cần lệnh.

### 2.7. Nâng cấp Box lên bản mới
Box cài bằng `git clone` như mục 2.3 thì nâng cấp như sau. Bước đầu cất bản đã khai vì `git pull` không chạy khi file đó đã bị sửa:
```bash
cd ~/onebee
cp box/ansible/group_vars/all.yml ~/group_vars-sao-luu.yml    # cất bản đã khai
git checkout -- box/ansible/group_vars/all.yml                 # trả về bản gốc để kéo bản mới
git pull --ff-only
nano box/ansible/group_vars/all.yml                            # khai lại đúng 3 dòng như cũ (xem ~/group_vars-sao-luu.yml)
sudo ./box/onebee-box-install.sh
```
- **Trước khi nâng cấp:** Box chạy máy ảo thì chụp snapshot; Box máy thật thì bấm **Sao lưu ngay** (Phần 4) hoặc chạy `sudo onebee-box sao-luu`.
- **Từ 2.2.0 lên 2.3.x:** lượt cài đầu tạo lại mạng của Docker theo dải riêng `10.213.0.0/16`, **dịch vụ ngừng vài phút** — làm vào giờ không ai dùng.
- **Từ 2.3.3 lên 2.3.4:** chỉ đổi tài liệu và kiểm thử, không cần nâng cấp.
- **Từ 2.3.2 lên 2.3.3:** không đổi chức năng, không bắt buộc. Nếu chạy lại bộ cài Box, lượt đầu dựng lại image kiểm dịch ClamAV (cần Internet, vài phút).
- **Từ 2.3.1 lên 2.3.2:** chỉ chạy lại bộ cài Box (trang chủ và lời dặn của Trợ lý AI đổi); máy trạm không bắt buộc.
- **Từ 2.3.0 lên 2.3.1:** chỉ đổi trang web (Sổ điều hành, trang chủ), không tạo lại mạng Docker. Sau Box, trên từng máy trạm tải bản mới (mục 3.1) rồi chạy lại `sudo ./desktop/onebee-install.sh` để có nút
  **Trợ lý AI** mở thẳng trên web và nút **Đổi mật khẩu** trong Trung tâm OneBee.
- Xong, chân trang giới thiệu Box ghi số phiên bản mới. Chạy `sudo onebee-box chan-doan` để xem lại tình trạng.

---

## Phần 3. Cài từng máy trạm

Mỗi máy trạm **tự xin vào Box qua mạng LAN**, quản lý **so mã rồi bấm Duyệt**; không phải chép file cấu hình. Mỗi máy thuộc một
**phòng ban**: chỉ vào được **thư mục riêng** của phòng mình (phòng khác không thấy) và được cài sẵn **phần mềm của phòng**.

**Hình 3.** Máy trạm xin vào, quản lý duyệt:
```mermaid
sequenceDiagram
    autonumber
    actor QL as 👔 Quản lý
    actor KT as 🧑‍🔧 Kỹ thuật
    participant OB as 🗄️ OneBee Box
    participant MT as 💻 Máy trạm ketoan-01
    QL->>OB: Quản trị đơn vị → Phòng ban: tạo phòng Kế toán (1 lần)
    KT->>MT: sudo ./desktop/onebee-xin-vao --ten ketoan-01 --phong ke-toan
    MT->>OB: tìm Box trong LAN, gửi yêu cầu xin vào
    MT-->>KT: hiện mã đối chiếu 6 số
    QL->>OB: Sổ điều hành → [M] Máy trạm: so mã, chọn phòng, bấm Duyệt
    OB-->>MT: cấu hình đã ký + mã hóa riêng cho máy này
    MT-->>MT: tự cài: tiếng Việt, LibreOffice, thư mục phòng,<br/>phần mềm của phòng, lịch sao lưu
    MT->>OB: báo tình trạng mỗi giờ, sao lưu lúc 12:00
```

### 3.1. Cài Linux Mint và tải OneBee
> Máy ở nơi khác (kỹ thuật không ngồi cạnh) và vừa cài xong hệ điều hành? Người tại máy chạy một script để kỹ thuật vào cài tiếp từ xa:
> [truy-cap-tu-xa-khi-cai-may.md](truy-cap-tu-xa-khi-cai-may.md). Đây là cầu nối **tạm** khi cài, tắt khi bàn giao.

1. Cắm USB Linux Mint, khởi động từ USB (như mục 2.1 bước 1) → **Start Linux Mint** → trên màn hình nền bấm **Install Linux Mint**.
2. Làm theo trình cài:
   - Ngôn ngữ **Tiếng Việt**; đánh dấu cài phần mềm bên thứ ba (codec đa phương tiện).
   - **Xóa ổ đĩa và cài Linux Mint** (đã sao lưu ở mục 1.3).
   - Múi giờ **Hồ Chí Minh**.
   - Tên máy: **đúng tên đã chọn ở mục 1.2** (ví dụ `ketoan-01`).
   - Tài khoản đầu tiên: dùng làm **tài khoản quản trị máy**, ví dụ `quantri`. **Không giao tài khoản này cho nhân viên** (mục 3.6).
3. Cài xong khởi động lại, rút USB, đăng nhập. Mở Terminal (**Ctrl + Alt + T**) và tải bộ cài:
   ```bash
   sudo apt update && sudo apt install -y git
   git clone https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source.git onebee
   ```

Máy lúc này vẫn là Linux Mint nguyên bản, chưa có OneBee:

![Linux Mint mới cài, trước khi chạy bộ cài OneBee](anh/09-mint-sach-truoc-khi-cai.png)

### 3.2. Quản lý tạo phòng ban (1 lần cho mỗi phòng)
Trên một máy đã nối Box, mở **Sổ điều hành** (`https://box.<mã-đơn-vị>.onebee.internal/so-dieu-hanh/`) → nút **Quản trị đơn vị** ở góc trên
bên phải → thẻ **Phòng ban** → mục **Thêm phòng**:
- **Mã phòng:** chữ thường không dấu, ví dụ `ke-toan`, `kho`. Không đổi được sau khi tạo.
- **Tên phòng:** tên hiển thị, ví dụ "Phòng Kế toán".
- **Phần mềm của phòng:** tích trong danh sách kỹ thuật đã duyệt sẵn, rồi bấm **Lưu phòng**.

Đơn vị nhỏ, không chia phòng: vẫn tạo một phòng (ví dụ `van-phong`) để các máy dùng chung thư mục phòng.

**Máy trạm đầu tiên** (chưa có máy nào để mở web): kỹ thuật tạo phòng ngay trên Box:
```bash
sudo onebee-box them-phong ke-toan "Phòng Kế toán" gnucash
```

### 3.3. Máy trạm xin vào Box
Thay `ketoan-01` bằng tên máy, `ke-toan` bằng mã phòng:
```bash
cd ~/onebee
sudo ./desktop/onebee-xin-vao --ten ketoan-01 --phong ke-toan
```
- Máy tự tìm Box và in `Đã kết nối OneBee Box <IP>`. Không tìm được thì máy hỏi IP của Box; cũng có thể ghi sẵn `--box <ip-box>`.
- Máy in **MÃ ĐỐI CHIẾU** 6 số rồi chờ. **Chưa gõ vội**, sang bước 3.4.

> **Không muốn giữ thư mục `~/onebee`?** Dán khối này thay cho bước 3.1.3 và 3.3: khối tải bản phát hành mới nhất, kiểm SHA256 (sai là dừng),
> giải nén rồi xin vào Box.
> ```bash
> cd "$(mktemp -d)" && R=mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source \
>  && V=$(curl -fsSL "https://api.github.com/repos/$R/releases/latest" | sed -n 's/.*"tag_name": *"v\([^"]*\)".*/\1/p') \
>  && curl -fsSLO "https://github.com/$R/releases/download/v$V/onebee-os-$V.tar.gz" -O "https://github.com/$R/releases/download/v$V/SHA256SUMS" \
>  && sha256sum -c SHA256SUMS && tar xzf "onebee-os-$V.tar.gz" && cd "onebee-os-$V" \
>  && sudo ./desktop/onebee-xin-vao --ten ketoan-01 --phong ke-toan
> ```

### 3.4. Quản lý so mã và bấm Duyệt
Mở **Sổ điều hành** → khu **[M] Máy trạm**:
1. Thấy dòng `ketoan-01` thì **so mã 6 số** trên web với mã trên màn hình máy trạm.
   **Khác mã thì bấm Từ chối và báo kỹ thuật**: có máy lạ trong mạng.
2. Trùng mã: gõ mã vào ô **Mã trên máy trạm**, chọn phòng, bấm **Duyệt**.
3. Quay lại máy trạm, gõ mã 6 số vào câu hỏi đang chờ, Enter. Máy nhận cấu hình rồi **tự chạy bộ cài OneBee OS** (vài phút đến vài chục phút).

**Máy trạm đầu tiên** (chưa có máy nào để mở web): kỹ thuật duyệt ngay trên Box:
```bash
sudo onebee-box xin-vao                            # bảng yêu cầu: tên máy, IP, mã đối chiếu, mã yêu cầu
sudo onebee-box duyet-may <mã-yêu-cầu> ke-toan     # gõ lại mã 6 số thấy trên máy trạm để xác nhận
```
Từ máy thứ hai trở đi, quản lý duyệt trên web từ máy đầu tiên.

### 3.5. Khởi động lại và xem kết quả
Bộ cài xong khi thấy `[OneBee] Hoàn tất. … Khởi động lại máy để áp dụng ngôn ngữ và bộ gõ tiếng Việt.` → **khởi động lại máy**.
Bộ cài dừng vì `fatal … connection timed out`: mạng chập chờn, chạy lại `sudo ./desktop/onebee-install.sh` trong cùng thư mục là làm tiếp.

Sau khi khởi động lại, bạn thấy lần lượt (ảnh chụp từ máy ảo Linux Mint 22.3 cài mới):

| 1. Màn hình khởi động | 2. Màn hình đăng nhập |
|---|---|
| ![Màn hình khởi động OneBee](anh/10-man-hinh-khoi-dong-plymouth.png) | ![Màn hình đăng nhập](anh/11-man-hinh-dang-nhap.png) |
| **3. Trung tâm OneBee tự mở ở lần đăng nhập đầu** | **4. Màn hình làm việc** |
| ![Trung tâm OneBee](anh/12-trung-tam-onebee-lan-dau.png) | ![Màn hình làm việc OneBee](anh/13-man-hinh-lam-viec.png) |

- Màn hình đăng nhập vẫn là của Mint? Bạn đang xem **trước khi khởi động lại** ([ảnh](anh/14-dang-nhap-cu-truoc-khi-khoi-dong-lai.png)). Khởi động lại là hết.
- Trung tâm OneBee có các thẻ **Bắt đầu, Làm việc từ xa, Lấy lại tệp, Phím tắt, Kiểm tra máy, Cần giúp đỡ**.
- Bấm nút **Bắt đầu** góc dưới bên trái để mở danh sách ứng dụng ([ảnh](anh/15-menu-bat-dau.png)).
- Cả quá trình từ lúc cài Mint đến lúc đăng nhập (ảnh động khoảng 20 giây): [may-sach-tu-dau-den-cuoi.gif](anh/may-sach-tu-dau-den-cuoi.gif).

### 3.6. Tạo tài khoản máy cho nhân viên
Mở **Menu → Cài đặt hệ thống → Người dùng và nhóm** → **Thêm**, chọn loại **Tiêu chuẩn**, đặt tên và mật khẩu cho nhân viên.
Nhân viên chỉ dùng tài khoản này; tài khoản `quantri` để kỹ thuật giữ.

### 3.7. Kiểm tra máy
```bash
sudo ~/onebee/tests/desktop/verify-desktop-install.sh
```
Mọi dòng phải là `PASS`, dòng cuối `KẾT QUẢ: tất cả mục đạt`. Thử thêm bằng tay:
- **Super + Space** bật/tắt tiếng Việt, gõ Telex "Hợp tác xã" ra đúng dấu.
- LibreOffice Writer: gõ vài chữ, Ctrl + S → mặc định lưu `.docx`.
- Thư mục phòng đã gắn sẵn tại `/mnt/phongban` (có lối tắt trong menu).
- Đăng nhập bằng tài khoản nhân viên ở 3.6: cửa sổ **Trung tâm OneBee** phải tự mở.

Trên trang **Quản trị đơn vị → Máy trạm**, máy mới hiện tình trạng sau khoảng 5–10 phút.

**Làm lại Phần 3 cho từng máy trạm.** Nhiều máy giống hệt nhau: xem cách nhân bản ở [cai-hang-loat.md](cai-hang-loat.md).

---

## Phần 4. Quản lý làm việc hằng ngày trên trang Quản trị đơn vị

Mở **Sổ điều hành** trên máy trạm (`https://box.<mã-đơn-vị>.onebee.internal/so-dieu-hanh/`), đăng nhập bằng tài khoản quản lý → bấm nút
**Quản trị đơn vị** ở góc trên bên phải. Nút này chỉ hiện với tài khoản **quản lý** và **kỹ thuật**; nhân viên mở thẳng địa chỉ cũng bị chặn.
Từng việc chi tiết, cho quản lý đọc: [quan-tri-don-vi.md](quan-tri-don-vi.md).

| Việc | Thẻ | Cách làm |
|---|---|---|
| Thêm nhân viên, thủ kho, kế toán | **Người dùng** | Mục **Thêm người**: tên đăng nhập, chọn nhóm, bấm **Tạo tài khoản**. **Mật khẩu tạm chỉ hiện một lần** — đưa ngay cho người đó |
| Nhân viên quên mật khẩu | **Người dùng** | Ở dòng của người đó bấm **Cấp lại mật khẩu** → **Cấp lại ngay**; mật khẩu mới hiện một lần, mật khẩu cũ hết dùng |
| Nhân viên nghỉ việc | **Người dùng** | Bấm **Xóa**, **gõ lại đúng tên đăng nhập** rồi bấm **Xóa hẳn** |
| Nhân viên đăng nhập lần đầu bị hỏi mã xác minh | **Người dùng** | Mục **Mã xác minh hai lớp** → **Xem mã xác minh mới nhất**, đọc mã cho nhân viên |
| Tạo phòng, thêm phần mềm cho phòng | **Phòng ban** | Mục **Thêm phòng** (mục 3.2); phòng đã có thì bấm **Sửa** ở cột Thao tác |
| Chuyển máy sang phòng khác | **Phòng ban** | Ở cột **Máy trong phòng**, chọn phòng mới rồi bấm **Chuyển**. Máy chưa thuộc phòng nào nằm ở bảng **Máy chưa thuộc phòng nào**, bấm **Đưa vào** |
| Đổi mật khẩu thư mục phòng (sau khi thu hồi máy của phòng) | **Phòng ban** | Bấm **Đổi mật khẩu thư mục** → **Đổi ngay**; Box tự gửi mật khẩu mới xuống các máy còn lại trong phòng |
| Cập nhật phần mềm máy trạm | **Máy trạm** | **Cập nhật phần mềm mọi máy**, hoặc bấm **Cập nhật** ở dòng từng máy. Máy cấu hình lỗi: **Đẩy lại cấu hình** |
| Mất máy, máy hỏng bỏ đi | **Máy trạm** | Bấm **Thu hồi**, **gõ lại đúng tên máy** rồi bấm **Thu hồi hẳn**. Máy mất quyền vào sao lưu, Trợ lý AI, làm việc từ xa ngay; Box tự sao lưu lại |
| Sao lưu trước khi thay đổi lớn | **Sao lưu** | **Sao lưu ngay** |
| Lỡ xóa tài liệu trong thư mục phòng | **Sao lưu** | Mục **Lấy lại thư mục phòng**: chọn phòng, bấm nút. Bản sao lưu gần nhất được chép vào thư mục `khoi-phuc-<ngày-giờ>` trong thư mục phòng |
| Nhận email báo cáo, cảnh báo | **Thông báo** | Mục **Email báo cáo**: máy chủ gửi thư (Gmail: `smtp.gmail.com`, cổng 587, **mật khẩu ứng dụng**), địa chỉ gửi tới → **Lưu** → **Gửi thư thử** (xem cả mục Spam) |
| Nhận tin Telegram | **Thông báo** | Mục **Tin nhắn Telegram**: Bot Token, Chat ID → **Lưu** → **Gửi tin thử** |
| Xem ai đã làm gì | **Nhật ký** | 200 việc gần nhất; mật khẩu không bao giờ được ghi |

Việc **ngoài** trang Quản trị đơn vị, vẫn trong Sổ điều hành:
- **Duyệt máy trạm mới xin vào:** khu **[M] Máy trạm** (mục 3.4).
- **Duyệt nhân viên đi công tác:** khu **[M] Máy trạm**, mục **Quản lý làm việc từ xa** — chọn số ngày (7, 14, 30), bấm **Duyệt**; khi họ về bấm **Khóa từ xa ngay**.
  Xem [may-tram-di-cong-tac.md](may-tram-di-cong-tac.md).
- **Duyệt đơn hàng, xem bảng điều hành, kho, kế toán:** các khu [P], [D], Kho, Kế toán — [dung-so-kho-va-ke-toan.md](dung-so-kho-va-ke-toan.md).

---

## Phần 5. Nhân viên tự làm được gì

Mọi việc dưới đây **bấm chuột, không cần gõ lệnh, không cần mật khẩu quản trị**. Tài liệu phát cho nhân viên: [dao-tao-buoi-1-3.md](dao-tao-buoi-1-3.md), [to-phim-tat.md](to-phim-tat.md), [dung-tro-ly-ai-va-quy-trinh-tu-dong.md](dung-tro-ly-ai-va-quy-trinh-tu-dong.md).

| Việc | Cách làm |
|---|---|
| **Lỡ xóa, sửa nhầm tệp của mình** | **Trung tâm OneBee → Lấy lại tệp**: chọn ngày sao lưu, gõ một phần tên tệp → **Tìm**, tích tệp cần lấy → **Lấy lại**. Tệp về thư mục **Đã lấy lại** trong thư mục cá nhân, không ghi đè tệp đang có. Bấm **Mở thư mục Đã lấy lại** để xem |
| Hỏi Trợ lý AI | Bấm **Trợ lý AI** trong Trung tâm OneBee hoặc menu: trình duyệt mở thẳng **Sổ điều hành → [I] Trợ lý AI** (đăng nhập là dùng được). AI có thể sai, hãy đọc lại |
| Đổi mật khẩu đăng nhập | Bấm **Đổi mật khẩu** ở trang *Cần giúp đỡ* của Trung tâm OneBee, hoặc ở đầu Sổ điều hành → **Change password**. Box hỏi một mã xác minh: nhờ quản lý bấm **Xem mã xác minh mới nhất** rồi đọc cho mình. Hộp đổi mật khẩu ghi tiếng Anh: *Old Password* = mật khẩu cũ, *New Password* = mật khẩu mới, *Repeat New Password* = gõ lại mật khẩu mới, *Submit* = lưu |
| Đi công tác, cần làm việc từ xa | **Trung tâm OneBee → Làm việc từ xa → Xin làm việc từ xa**, chờ quản lý duyệt. Máy ở ngoài văn phòng và quản lý gửi mã: **Kích hoạt bằng mã** |
| Máy chạy lạ, không vào được Box | **Trung tâm OneBee → Kiểm tra máy → Kiểm tra ngay**, làm theo gợi ý (→) |
| Cần kỹ thuật giúp | **Trung tâm OneBee → Cần giúp đỡ → Báo cần hỗ trợ**. Kỹ thuật cần xem màn hình: **Cho phép kỹ thuật xem màn hình**, đọc mã cho kỹ thuật |

![Trang Cần giúp đỡ của Trung tâm OneBee có nút Đổi mật khẩu](anh/21-trung-tam-can-giup-do.png)

Lưu ý khi **lấy lại tệp**: bản sao lưu là **theo máy** (12:00 mỗi ngày). Lấy lại trên **đúng máy đã dùng**; tệp tạo và xóa trong cùng một
buổi sáng (trước lần sao lưu 12:00) thì không có trong bản sao lưu.

---

## Phần 6. Sao lưu

### Hình 4. Dữ liệu được sao lưu thế nào
```mermaid
flowchart LR
    subgraph M["💻 Máy trạm"]
        H["Thư mục /home<br/>tài liệu của nhân viên"]
    end
    subgraph BX["🗄️ OneBee Box — ổ dữ liệu"]
        K["Kho sao lưu máy trạm<br/>🔒 chỉ-thêm: máy trạm KHÔNG xóa được bản cũ<br/>→ chống mã độc tống tiền"]
        D["Dữ liệu của Box<br/>đơn hàng, kho, kế toán, kho tệp,<br/>tài khoản, Trợ lý AI, thư mục chung, khóa bí mật"]
        P["Thư mục từng phòng ban"]
        S["Kho sao lưu Box<br/>/srv/onebee/sao-luu · 🔒 mã hóa"]
    end
    O[("💽 Ổ sao lưu ngoài<br/>tùy chọn")]
    G["📄 Tờ in-khoa<br/>cất két"]

    H -- "12:00 hằng ngày" --> K
    K -. "nhân viên: Trung tâm OneBee → Lấy lại tệp" .-> H
    D -- "23:00 hằng ngày" --> S
    P -- "23:00 · mỗi phòng 1 bản riêng" --> S
    S -. "quản lý: Sao lưu → Lấy lại thư mục phòng" .-> P
    D -. "23:00 (khi bật ổ ngoài)" .-> O
    G -. "cần tờ này để mở<br/>bản sao lưu Box" .-> S
```

### 6.1. Mặc định: Box tự sao lưu vào ổ của nó
**Mỗi đêm 23:00 Box tự sao lưu vào chính ổ dữ liệu của nó** (`/srv/onebee/sao-luu`), **không cần gắn ổ nào**. Bản sao lưu cứu được khi xóa
nhầm, sửa nhầm, mã độc trên máy trạm hay lỗi phần mềm. Máy trạm tự sao lưu lúc 12:00 (máy tắt thì làm bù khi bật).

> ⚠️ Bản sao lưu nằm **cùng ổ** với dữ liệu: **hỏng ổ Box là mất cả hai**. Đơn vị có dữ liệu quan trọng nên bật thêm **ổ sao lưu ngoài**
> (mục 6.2). Ổ dữ liệu đã dùng trên 90% thì Box **dừng sao lưu** để không làm đầy ổ (trang chủ và `chan-doan` báo đỏ).

### 6.2. Ổ sao lưu ngoài (tùy chọn)
Bật khi muốn bản sao lưu Box nằm **trên ổ khác**, để hỏng ổ Box vẫn còn. Khi bật, bản sao lưu 23:00 ghi ra ổ ngoài thay cho ổ Box.

1. Cắm ổ ngoài vào Box. Xem tên ổ:
   ```bash
   lsblk -o NAME,SIZE,MODEL,MOUNTPOINT
   ```
   Tìm ổ có **dung lượng đúng với ổ ngoài** và **không có** `/` ở cột MOUNTPOINT (ví dụ `sdb`). **Chọn nhầm ổ sẽ xóa mất hệ thống.**
2. Định dạng ổ ngoài (**xóa sạch dữ liệu trên ổ đó**), thay `sdb` bằng tên bạn thấy:
   ```bash
   sudo mkfs.ext4 -L onebee-sao-luu /dev/sdb
   ```
3. Cho Box tự gắn ổ mỗi lần bật máy (`nofail`: rút ổ ra máy vẫn khởi động được):
   ```bash
   sudo mkdir -p /mnt/onebee-sao-luu
   echo 'LABEL=onebee-sao-luu /mnt/onebee-sao-luu ext4 defaults,nofail,x-systemd.device-timeout=10s 0 2' | sudo tee -a /etc/fstab
   sudo systemctl daemon-reload && sudo mount -a && df -h /mnt/onebee-sao-luu
   ```
   Dòng cuối phải hiện dung lượng của ổ ngoài.
4. Mở `box/ansible/group_vars/all.yml`, sửa `onebee_box_backup_o_ngoai: false` thành `true`, rồi:
   ```bash
   sudo ./box/onebee-box-install.sh
   sudo onebee-box khoi-tao
   sudo onebee-box khoi-phuc-thu
   ```
   Phải thấy **`ĐẠT`**. Kho cũ trong ổ Box vẫn giữ nguyên, mở được bằng cùng tờ `in-khoa`.

Muốn quay về mặc định: đặt lại `false` và chạy lại bộ cài.

---

## Phần 7. Nên làm thêm (tăng an toàn)

### 7.1. Email báo cáo
Cách dễ nhất: quản lý điền trên **Quản trị đơn vị → Thông báo** (Phần 4). Chuẩn bị một hộp thư Gmail riêng cho Box, bật xác minh 2 bước rồi
tạo **"Mật khẩu ứng dụng"** (App password) trong tài khoản Google để dán vào ô mật khẩu.
Cách bằng lệnh cho kỹ thuật: [ky-thuat-tro-ly-ai-va-quy-trinh.md](ky-thuat-tro-ly-ai-va-quy-trinh.md) mục 4.

### 7.2. SSH vào Box chỉ bằng khóa
Box giữ quyền quản trị mọi máy trạm, nên không nên cho đăng nhập Box bằng mật khẩu. Trên **máy của kỹ thuật**:
```bash
ssh-keygen -t ed25519            # Enter 3 lần nếu chưa có khóa
ssh-copy-id quantri@<ip-box>
ssh quantri@<ip-box>             # phải vào được mà không hỏi mật khẩu Box
```
Sau đó trên Box chạy lại `sudo ./box/onebee-box-install.sh`. Box tự **tắt đăng nhập SSH bằng mật khẩu** và không cho đăng nhập root.
Chưa có khóa nào thì Box giữ nguyên mật khẩu và in cảnh báo, để bạn không tự khóa mình ở ngoài.

### 7.3. Bật HTTPS cho Box đã có máy trạm
Chỉ dành cho Box cài **trước đây** với `onebee_box_https: false` và đã có máy trạm (Box mới làm theo mục 2.3 đã bật sẵn).
1. Kiểm mọi máy trạm đã nhận chứng chỉ:
   ```bash
   sudo onebee-box may-chua-nhan-ca
   ```
   Lệnh này **không được in tên máy nào**. Có máy đang tắt thì bật lên rồi chạy `sudo onebee-box dong-bo-may --tat-ca`.
2. Trong `box/ansible/group_vars/all.yml`, đổi `onebee_box_https: false` thành `true`, rồi chạy `sudo ./box/onebee-box-install.sh`.
   Còn máy chưa nhận chứng chỉ thì bộ cài **giữ HTTP** và nêu tên máy đó (không làm hỏng gì).
3. Tạo tài khoản quản lý như mục 2.6.

**Điện thoại, laptop cá nhân** muốn vào Box thì cài chứng chỉ theo [cai-dat-onebee-box.md](cai-dat-onebee-box.md) mục "HTTPS: bật sau cho Box đã có máy trạm" bước 5.
**Đã cài chứng chỉ mà vẫn thấy cảnh báo bảo mật khi vào Box thì không bấm "tiếp tục"** — báo ngay cho kỹ thuật.

---

## Phần 8. Khi có sự cố

| Tình huống | Làm gì |
|---|---|
| Nhân viên lỡ xóa tệp của mình | Nhân viên tự làm: **Trung tâm OneBee → Lấy lại tệp** (Phần 5) |
| Lỡ xóa tài liệu trong thư mục phòng | Quản lý: **Quản trị đơn vị → Sao lưu → Lấy lại thư mục phòng** |
| Mất máy, nhân viên nghỉ việc | Quản lý: **Quản trị đơn vị → Máy trạm** → thu hồi máy; **Người dùng** → xóa tài khoản. Máy thuộc một phòng thì đổi mật khẩu thư mục phòng ở thẻ **Phòng ban** |
| Máy trạm chuyển sang phòng khác | Quản lý: **Quản trị đơn vị → Phòng ban** → chọn phòng mới, bấm **Chuyển**, rồi **Đổi mật khẩu thư mục** của phòng cũ |
| Nghi lộ mật khẩu | Kỹ thuật: `sudo onebee-box xoay-khoa --tat-ca --box`, gõ `xoay khoa` để xác nhận. Máy trạm đang bật tự nhận khóa mới (máy đang tắt: bật lên rồi `sudo onebee-box dong-bo-may --tat-ca`). Sau đó **in lại khóa** (`in-khoa`) cất két |
| **Hỏng ổ Box** | Chỉ cứu được khi đã bật **ổ sao lưu ngoài** (mục 6.2). Cài lại Ubuntu (2.1) và Box (2.3–2.4, **cùng mã đơn vị và IP**, `onebee_box_backup_o_ngoai: true`), gắn lại ổ sao lưu (6.2 bước 3, **không** chạy lại `mkfs`). Chép nội dung tờ `in-khoa` vào file `~/khoa.txt`, rồi: `sudo onebee-box khoi-phuc-toan-bo ~/khoa.txt` → `sudo ./box/onebee-box-install.sh` → `sudo onebee-box khoi-phuc-thu`. **Máy trạm không phải làm gì** |
| **Thay router, Box đổi IP** (máy trạm không vào được Box) | Box tự nhận dải mạng mới trong khoảng **1 phút**. Sau đó: (1) gán lại IP cố định cho Box trên router mới (2.2); (2) IP Box đã khác thì sửa `onebee_box_dia_chi` thành IP mới **và** đặt `onebee_box_xoay_ca: true`, chạy `sudo ./box/onebee-box-install.sh`, rồi đặt lại `onebee_box_xoay_ca: false`; (3) chạy `sudo onebee-box dong-bo-may --tat-ca` để đẩy IP và chứng chỉ mới xuống máy trạm. Đơn vị đã khai `onebee_box_lan_cho_phep` thì sửa danh sách đó theo dải mới rồi chạy lại bộ cài |
| Box nối wifi phát từ điện thoại (`172.20.10.x`) mà máy trạm không vào được | Từ **2.3.0** Docker trên Box dùng dải riêng `10.213.0.0/16` nên không còn trùng. Bản cũ hơn: nâng cấp Box (2.7) |
| Bộ cài dừng, báo dải mạng của Docker trùng mạng Box đang nối | Mạng LAN của đơn vị đang dùng dải `10.212.x`/`10.213.x`. Đổi `onebee_box_docker_dai` và `onebee_box_docker_cau` trong `box/ansible/group_vars/all.yml` sang dải khác (ví dụ `10.223.0.0/16` và `10.222.0.1/24`), chạy lại bộ cài |
| Bộ cài (Box hoặc máy trạm) dừng, báo `fatal` và `connection timed out` | Mạng chập chờn. Kiểm tra mạng rồi **chạy lại đúng lệnh cài**; bộ cài làm tiếp phần còn lại |
| Dịch vụ không vào được | `sudo onebee-box chan-doan` xem dịch vụ nào ngừng. Thử khởi động lại Box. Vẫn lỗi: gửi `/var/log/onebee/` và `journalctl -b > ~/nhat-ky.txt` cho kỹ thuật |
| Box hết chỗ trống | `sudo onebee-box trang-thai` xem dung lượng. Box tự dọn bản sao lưu cũ theo lịch |

---

## Phụ lục: các lệnh trên Box (dành cho kỹ thuật)
Phần lớn việc hằng ngày quản lý đã làm được trên **Quản trị đơn vị**. Các lệnh dưới đây dùng khi chưa bật HTTPS, khi sửa sự cố, hoặc cho
việc chỉ kỹ thuật được làm.

| Lệnh | Việc | Trên web |
|---|---|---|
| `sudo onebee-box chan-doan` / `trang-thai` | Tự kiểm sức khỏe toàn bộ Box / dịch vụ, dung lượng, hạn chứng chỉ | — |
| `sudo onebee-box them-nguoi <tên> <nhóm>` / `danh-sach-nguoi` / `ma-xac-nhan` | Tạo, xem tài khoản; lấy mã xác minh | **Người dùng** (trừ nhóm `quan_ly`, `ky_thuat`) |
| `sudo onebee-box them-phong <mã> "<tên>" [phần-mềm…]` / `danh-sach-phong` | Tạo, xem phòng ban | **Phòng ban** |
| `sudo onebee-box xin-vao` / `duyet-may <mã-yêu-cầu> <mã-phòng>` / `tu-choi-may <mã-yêu-cầu>` | Xem, duyệt, từ chối máy xin vào | Sổ điều hành → **[M] Máy trạm** |
| `sudo onebee-box may-tram` | Tình trạng các máy trạm | **Máy trạm** |
| `sudo onebee-box cap-nhat-may <tên>` / `--tat-ca` | Cập nhật phần mềm máy trạm | **Máy trạm** |
| `sudo onebee-box thu-hoi-may <tên>` | Thu hồi máy | **Máy trạm** |
| `sudo onebee-box chuyen-phong <tên-máy> <mã-phòng>` / `doi-mat-khau-phong <mã>` | Chuyển máy sang phòng khác / đổi mật khẩu thư mục phòng | **Phòng ban** |
| `sudo onebee-box duyet-tu-xa <tên>` / `thu-hoi-tu-xa <tên>` / `tu-xa` | Duyệt, thu hồi, xem máy làm việc từ xa | Sổ điều hành → **Làm việc từ xa** |
| `sudo onebee-box sao-luu` | Sao lưu Box ngay | **Sao lưu** |
| `sudo onebee-box khoi-phuc-phong <mã-phòng>` | Lấy lại bản sao lưu gần nhất của một phòng | **Sao lưu** |
| `sudo onebee-box khoi-phuc-thu` | Thử khôi phục (kiểm sao lưu còn dùng được) | — |
| `sudo onebee-box in-khoa` | In khóa bí mật để cất két | — |
| `sudo onebee-box them-may <tên> [<mã-phòng>]` | Cấp máy theo cách cũ (chép file cấu hình bằng tay, xem [ky-thuat-phong-ban-va-may-xin-vao.md](ky-thuat-phong-ban-va-may-xin-vao.md)) | — |
| `sudo onebee-box bao-cao-tuan` | Nhật ký tuần: yêu cầu hỗ trợ, tình trạng máy | — |

Tài liệu chi tiết cho kỹ thuật: [cai-dat-onebee-box.md](cai-dat-onebee-box.md) · [cai-dat-onebee-os-desktop.md](cai-dat-onebee-os-desktop.md) ·
[ky-thuat-may-tram.md](ky-thuat-may-tram.md) · [ky-thuat-phong-ban-va-may-xin-vao.md](ky-thuat-phong-ban-va-may-xin-vao.md) · [ky-thuat-tro-ly-ai-va-quy-trinh.md](ky-thuat-tro-ly-ai-va-quy-trinh.md).
