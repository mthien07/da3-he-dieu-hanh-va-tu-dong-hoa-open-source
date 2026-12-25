<!-- doi-tuong: ky-thuat -->
# Kỹ thuật: quản lý máy trạm từ OneBee Box bằng dòng lệnh

Dành cho kỹ thuật viên. Quản lý làm các việc thường ngày (xem tình trạng, cập nhật, thu hồi máy) trên trang Quản trị đơn vị: [quan-ly-may-tram.md](quan-ly-may-tram.md).

Cần: Box đã cài; mỗi máy trạm đã xin vào Box và được duyệt ([ky-thuat-phong-ban-va-may-xin-vao.md](ky-thuat-phong-ban-va-may-xin-vao.md)), hoặc
đã dán cấu hình từ `sudo onebee-box them-may <tên>` vào `/etc/onebee/may-tram.env` theo cách cũ ([cai-dat-onebee-box.md](cai-dat-onebee-box.md), mục 4). Thiết kế: [ADR 0004](../adr/0004-quan-ly-tap-trung-va-ho-tro-tu-xa.md).

## 1. Xem tình trạng các máy
```bash
sudo onebee-box may-tram
```
```
ketoan-01  ỔN         sao lưu 5 giờ trước · báo tình trạng 12 phút trước · ổ trống 63% · đã cập nhật
kho-02     CẦN XỬ LÝ
           → chưa từng sao lưu lên Box
           → chưa báo tình trạng (máy chưa cài bản mới hoặc chưa bật lần nào)
```
Giám sát dịch vụ của chính Box (Uptime Kuma, `http://<ip-box>:3001`):

![Giám sát dịch vụ trên Box](anh/04-giam-sat-uptime-kuma.png)

Box cảnh báo máy trạm khi: quá 3 ngày chưa sao lưu · quá 2 ngày không liên lạc · ổ hệ thống còn dưới 10% · có bản vá bảo mật chưa cài
(hoặc từ 30 gói chờ cập nhật) · cần khởi động lại. Bảng này đi kèm **email báo cáo sao lưu 23:00 hằng ngày**.

Máy trạm gửi mỗi giờ: tên, IP, phiên bản, số gói chờ cập nhật, cần khởi động lại không, ổ còn trống, đã bật bao lâu,
lần sao lưu cuối, số tài khoản có quyền sudo. **Không gửi** tên file, nội dung, lịch sử dùng máy. Gửi ngay trên máy trạm: `sudo onebee-bao-tinh-trang`.

**Nâng cấp theo thứ tự: Box trước, máy trạm sau.** Box mới nhận được cả báo cáo cũ lẫn mới. Máy trạm đã nâng cấp mà Box còn bản cũ thì quy trình
Bản cũ bỏ hết trường của báo cáo mới (Box không biết địa chỉ máy, bảng tình trạng trống).

**Báo cáo có chữ ký.** Mỗi báo cáo được ký (HMAC-SHA256) bằng khóa suy từ mật khẩu kho sao lưu của máy — mật khẩu này chưa từng đi qua
mạng. Động cơ quy trình (nơi nhận) không giữ khóa nên không giả được; Box tự kiểm chữ ký khi in bảng. Báo cáo sai chữ ký được nêu rõ ("giả mạo, hoặc mật
khẩu sao lưu trên máy khác với Box"); báo cáo chưa ký (máy chạy mã cũ) hiện cảnh báo "chạy lại bộ cài OneBee OS trên máy" và **không** được
dùng để chọn địa chỉ SSH máy chưa ghim (máy đã ghim vẫn dùng được: khóa SSH lệch thì dừng). Chữ ký đúng nhưng giờ ký lệch giờ Box quá 10 phút
→ cảnh báo "đồng hồ máy sai hoặc báo cáo cũ bị gửi lại" (kiểm tra giờ/NTP của máy). Chống phát lại có giới hạn: qua đường bình thường chỉ phát lại
được trong ±10 phút; kẻ chiếm được động cơ quy trình có thể phát lại báo cáo đã ký cũ nhưng địa chỉ nằm trong phần đã ký, cộng khóa SSH đã ghim và bước chứng
minh, nên không lái được SSH tới máy lạ. Box chỉ nhận báo cáo của máy **đã cấp** (`them-may`), máy đã thu hồi hoặc tên lạ bị bỏ.

## 2. Cập nhật phần mềm máy trạm
```bash
sudo onebee-box cap-nhat-may ketoan-01     # 1 máy
sudo onebee-box cap-nhat-may --tat-ca      # mọi máy đã cấp
```
Box vào máy trạm qua SSH (tài khoản `onebee-quantri`), cập nhật toàn bộ gói + ứng dụng Flatpak, rồi gửi lại tình trạng.
**Lần đầu vào một máy**, Box dùng IP trong báo cáo có chữ ký hợp lệ (mới trong 2 giờ), SSH vào và đọc mật khẩu kho sao lưu trên máy; chỉ khi
trùng với mật khẩu Box giữ (máy chứng minh được là máy đã cấp) mới **ghim khóa SSH của máy** (in "Đã ghim khóa SSH của …"). Các lần sau Box
dùng khóa đã ghim (khóa lệch thì dừng) và chứng minh lại mỗi lần. Máy giả đứng ở IP đã báo không biết mật khẩu → không được ghim, không nhận gì.
Máy tắt hoặc mất mạng → báo "không vào được", máy khác vẫn chạy tiếp. Nhật ký: `/var/log/onebee-box/cap-nhat-may-*.log`.
Máy trạm vẫn tự cập nhật hằng ngày (mintupdate) — lệnh này để cập nhật ngay, ví dụ khi có bản vá khẩn.
SSH vào máy trạm **chỉ** cho tài khoản `onebee-quantri`, bằng khóa của Box, từ IP của Box (tắt mật khẩu, tắt root,
tài khoản khác bị từ chối). Kỹ thuật cần vào máy trạm bằng dòng lệnh: SSH vào Box trước, rồi từ Box
`sudo ssh -i /etc/onebee-box/secrets/ssh/quan-tri onebee-quantri@<ip-máy-trạm>`.

- Báo "Bỏ qua …: máy chưa báo tình trạng hợp lệ trong 2 giờ qua": máy tắt, chưa chạy lại bộ cài sau khi dán cấu hình, hoặc máy chạy mã
  cũ (báo cáo chưa ký) → chạy lại bộ cài OneBee OS trên máy rồi chạy `sudo onebee-bao-tinh-trang`.
- Báo "KHÔNG chứng minh được là máy đã cấp": máy ở địa chỉ đó không biết mật khẩu kho sao lưu Box giữ — máy khác đang ở IP đó, hoặc máy
  dán nhầm cấu hình của máy khác. Kiểm tra trước khi làm gì.
- Báo "khóa SSH đã ghim không khớp" / "REMOTE HOST IDENTIFICATION HAS CHANGED": máy đã cài lại hệ điều hành (khóa SSH của máy đổi). **Chỉ khi
  chắc đó là máy của mình**: `sudo onebee-box ghim-lai-may <tên-máy>`; máy cài lại cần dán lại cấu hình (`them-may`), chạy lại bộ cài, báo
  tình trạng; rồi `sudo onebee-box cap-nhat-may <tên-máy>` (Box chứng minh lại rồi ghim khóa mới). Máy không hề cài lại mà vẫn báo → có thể
  máy khác đang giả danh.
- Máy nhân bản từ ảnh đĩa phải tạo khóa SSH riêng (`sudo ssh-keygen -A`, xem cai-hang-loat.md) — hai máy trùng khóa SSH ghim lẫn nhau.

## 2b. Đẩy lại cấu hình, thu hồi máy
```bash
sudo onebee-box dong-bo-may ketoan-01      # đẩy lại /etc/onebee/may-tram.env từ Box xuống máy (cũng chỉ tới máy đã chứng minh được)
sudo onebee-box xoay-khoa --may ketoan-01  # đổi mật khẩu kho HTTP + khóa hoi của máy rồi đẩy xuống máy (--tat-ca: mọi máy; --box: khóa phía Box)
sudo onebee-box doi-khoa-quan-tri          # đổi khóa SSH mà Box dùng để vào mọi máy trạm (nghi lộ khóa, đổi người kỹ thuật, hoặc định kỳ)
sudo onebee-box thu-hoi-may ketoan-01      # mất máy, nhân viên nghỉ, nghi bị giả mạo (hỏi xác nhận; --dong-y để bỏ hỏi)
```
`xoay-khoa` dùng khi nghi lộ khóa, sau khi bật HTTPS (mật khẩu đã đi qua mạng dạng rõ vẫn còn hiệu lực), hoặc định kỳ. `--may/--tat-ca` đổi mật khẩu kho HTTP
(htpasswd) + khóa `hoi` theo máy rồi chạy `dong-bo-may`; máy tắt thì mất quyền sao lưu tới khi bật lên và `dong-bo-may <tên>` — lệnh vẫn chạy hết và in cảnh báo
riêng cho từng máy chưa nhận ("Máy trạm <tên> hiện đang tắt … cần chạy: sudo onebee-box dong-bo-may <tên>"). `--box` đổi mật khẩu giám sát
(trong dịch vụ), mật khẩu CSDL, mật khẩu soạn luồng `kythuat`, khóa webhook động cơ quy trình, khóa phiên đăng nhập một lần (mọi người đăng nhập lại) rồi **chạy lại bộ cài ngay**
để áp dụng — ghi lại mật khẩu mới bằng `sudo onebee-box in-khoa`. Khi khóa gửi tình trạng dùng chung còn bật, `--box` đổi cả khóa này và **tự đẩy xuống mọi máy**
(như `dong-bo-may --tat-ca`) ngay sau bộ cài. `xoay-khoa` không chạy chồng với sao lưu (đang sao lưu thì báo "thử lại sau"). **Không xoay** `RESTIC_PASSWORD` (chưa từng đi qua mạng; đổi là mất bản sao lưu cũ). Khóa gửi tình trạng dùng chung chỉ còn là bộ lọc rác: khi mọi máy đã chạy bản desktop mới, đặt `onebee_box_khoa_tinh_trang_chung: false`
(động cơ quy trình thôi đòi khóa, Box thôi đẩy `TINH_TRANG_KEY`).

`doi-khoa-quan-tri` sao lưu Box trước (phải có cả khóa mới lẫn khóa cũ), rồi với từng máy: thêm khóa mới, vào thử bằng khóa mới, sửa `may-tram.env`,
gỡ khóa cũ và thử lại để chắc khóa cũ bị từ chối. Máy đang tắt, đang đi công tác hoặc lỗi giữa chừng được in tên "CHƯA đổi" và giữ khóa cũ; Box giữ cả
hai khóa (`quan-tri` và `quan-tri.cu` trong `/etc/onebee-box/secrets/ssh`), mọi lệnh khác vẫn vào được máy đó. **Bật máy lên rồi chạy lại đúng lệnh này** để
làm tiếp; khóa cũ chỉ bị bỏ khi mọi máy đã đổi xong. Máy không bao giờ quay lại thì `thu-hoi-may`. Sau khi xong, tệp `may-tram.env` cất từ trước không dùng
lại được: cài lại máy thì in cấu hình mới bằng `them-may`. Nghi khóa đã lộ thì máy trong danh sách "CHƯA đổi" vẫn còn nhận khóa cũ, cần làm sớm.
Đang chạy bộ cài trên máy trạm thì máy đó được tính là "CHƯA đổi"; chờ bộ cài xong rồi chạy lại lệnh.

Đổi xong, khóa cũ cất ở `/etc/onebee-box/secrets/ssh/quan-tri.da-bo` (chỉ root đọc, không lệnh nào tự dùng). Máy bị khôi phục về bản chụp trước
lúc đổi (Timeshift) thì chỉ nhận khóa cũ: chạy `sudo mv /etc/onebee-box/secrets/ssh/quan-tri.da-bo /etc/onebee-box/secrets/ssh/quan-tri.cu` rồi chạy lại
`sudo onebee-box doi-khoa-quan-tri`. Chỉ làm khi lần đổi trước đã xong (không còn tệp `quan-tri.cu`). Chắc chắn không cần nữa thì xóa `quan-tri.da-bo`.

`dong-bo-may` dùng khi đổi khóa/URL: cấu hình dựng từ đúng nguồn của `them-may`, thiếu khóa nào của máy thì bỏ qua máy đó (không đẩy file
thiếu). File cũ trên máy giữ lại bản `.~`. Sau khi ghi file cấu hình, lệnh chạy lại trên máy đúng các task của bộ cài desktop (`ket-noi-box`: CA + trình duyệt;
`cau-hinh-hoi`: `/etc/onebee-hoi.conf`; `muc-menu`) rồi kiểm báo cáo chạy được — **không cần** chạy lại bộ cài desktop bằng tay.

`thu-hoi-may` gỡ: tài khoản kho sao lưu HTTP, tài khoản + khóa Trợ lý AI (`hoi`) của máy, khóa SSH đã ghim, chỗ nhận báo cáo tình trạng, và **quyền kết nối từ xa qua VPN** (nếu máy đang có lượt duyệt công tác, kèm cắt ngay kết nối đang mở); máy
biến khỏi bảng tình trạng, báo cáo và danh sách cập nhật. **Giữ** kho sao lưu và mật khẩu kho của máy (khôi phục dữ liệu, dọn bản cũ).
Thu hồi vẫn có hiệu lực sau `khoi-phuc-toan-bo` **nếu đã có bản sao lưu Box sau lúc thu hồi** — chạy ngay `sudo onebee-box sao-luu` (lệnh nhắc
lúc thu hồi); ổ hỏng trước lần sao lưu kế tiếp thì khôi phục sẽ cấp lại máy. Cấp lại cùng tên: `them-may <tên>` — mật khẩu kho HTTP, khóa
`hoi` **và mật khẩu kho sao lưu** đều mới (mật khẩu kho cũ là khóa ký + bằng chứng danh tính máy, máy cũ bị mất cắp vẫn biết nó); kho cũ cất
sang `/srv/onebee/restic/<tên>.cu-<ngày giờ>`, mật khẩu cũ ở `/etc/onebee-box/secrets/cu-<tên>-repo-<ngày giờ>` (vẫn được `in-khoa` in).
Máy mới sao lưu từ đầu vào kho mới (kho cũ không tự dọn bản — xóa tay khi không cần). Nhật ký các lệnh
này ở `/var/log/onebee-box/` (chỉ root đọc).

### Tên của Box trên máy trạm
Cấu hình máy có dòng `BOX_TEN=box.<mã>.onebee.internal`; công cụ `onebee-chon-duong-box` trên máy trạm tự ghi dòng `/etc/hosts` `<IP> <BOX_TEN> # onebee-box`
(ở văn phòng trỏ IP LAN; khi máy được duyệt đi công tác qua VPN và ra ngoài mạng văn phòng thì tự chuyển sang IP NetBird của Box — xem [may-tram-di-cong-tac.md](may-tram-di-cong-tac.md)). Đăng nhập một lần chỉ mở bằng tên này — tài khoản người dùng:
[cai-dat-onebee-box.md](cai-dat-onebee-box.md) mục 3b. Box cũ chưa in `BOX_TEN`: chạy `sudo onebee-box dong-bo-may --tat-ca` sau khi nâng cấp Box.

## 3. Hỗ trợ từ xa (người dùng phải đồng ý)
1. Người dùng mở menu → **"Cho phép hỗ trợ từ xa (OneBee)"** → hộp thoại hiện **địa chỉ** và **mã 8 số** → đọc cho kỹ thuật.
2. Kỹ thuật mở phần mềm xem VNC bất kỳ (TigerVNC Viewer, Remmina…) → nhập `<địa chỉ>:5900` → nhập mã.
3. Máy người dùng hỏi **"Máy … xin xem và điều khiển màn hình. Cho phép?"** → người dùng bấm **Cho phép**.
4. Xong việc: kỹ thuật đóng cửa sổ VNC, hoặc người dùng bấm **"Dừng hỗ trợ"** → phiên đóng, mã hết hiệu lực.

Chỉ nhận kết nối từ mạng nội bộ (10.x, 172.16–31.x, 192.168.x) và NetBird (100.64–127.x). Hỗ trợ từ xa ngoài đơn vị:
cài NetBird trên máy kỹ thuật và máy trạm (cùng mạng NetBird). Kết nối VNC không mã hóa → **ngoài LAN chỉ dùng qua NetBird**.
Người dùng không có menu (ví dụ đang ở màn hình dòng lệnh): `onebee-ho-tro --khong-hoi` (in địa chỉ + mã ra màn hình).

Khác với trên: máy **mới cài hệ điều hành ở nơi khác mạng, chưa có OneBee** thì chưa có `onebee-ho-tro`. Khi đó kỹ thuật vào tạm bằng
NetBird SSH (cổng `22022`) + chia sẻ màn hình GNOME, theo [truy-cap-tu-xa-khi-cai-may.md](truy-cap-tu-xa-khi-cai-may.md). Đó là cầu nối **tạm**,
tắt (`--tat`) khi bàn giao máy; hỗ trợ lâu dài vẫn là `onebee-ho-tro` ở trên (ADR 0004).

## 4. Máy trạm tự chẩn đoán
Nhân viên báo "không vào được Trợ lý AI / thư mục chung": trên máy đó mở cửa sổ dòng lệnh, gõ `onebee-chan-doan` (không cần sudo).
Lệnh kiểm: router, Box có trả lời không, Box có mở cổng Trợ lý AI / thư mục chung (445) / nhận sao lưu, restic + lịch sao lưu + lần sao lưu cuối
(> 26 giờ là cảnh báo), ổ `/home` — mỗi dòng [OK]/[CẢNH BÁO]/[LỖI] kèm gợi ý. Router không trả lời → lỗi ở dây mạng/router; router trả lời mà
Box không → lỗi ở Box (kiểm thêm từ máy khác); Box trả lời mà cổng đóng → chạy `sudo onebee-box chan-doan` trên Box.
Chạy bằng `sudo` thì đọc thêm cổng nhận sao lưu từ `/etc/onebee/may-tram.env`. Mã thoát: 0 = ổn, 1 = có cảnh báo, 2 = có lỗi.

## Giới hạn
- Đã kiểm trong container (báo tình trạng, cập nhật qua SSH giữa 2 container, VNC giả lập) và trên máy ảo VMware: Box đẩy cấu hình, cập nhật
  và thu hồi máy Mint thật (30/11/2026).
- Phiên Wayland chưa hỗ trợ hỗ trợ từ xa (Mint 22 mặc định X11).
- Khóa ở cửa nhận tình trạng (`TINH_TRANG_KEY`) vẫn dùng chung cho các máy của 1 Box và đi qua HTTP cho tới khi có HTTPS (kế hoạch
  `docs/security-audit.md`, Pha 4); từ bản này nó chỉ còn là bộ lọc rác ở cửa — danh tính máy do **chữ ký** bảo đảm, và địa chỉ SSH chỉ
  lấy từ báo cáo có chữ ký. Tình trạng sao lưu Box tự đọc từ kho sao lưu.
- Máy chạy mã desktop cũ vẫn báo được (dạng chưa ký) trong giai đoạn chuyển tiếp; chạy lại bộ cài trên máy để chuyển sang báo cáo có chữ ký.
