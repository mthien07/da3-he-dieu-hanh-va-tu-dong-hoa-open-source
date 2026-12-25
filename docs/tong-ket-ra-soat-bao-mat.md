# Tổng kết rà soát bảo mật — đã làm, chưa làm, cách clone về test

Nhánh rà soát bảo mật đã gộp vào `main` qua PR #3. Kế hoạch gốc và phiếu kiểm chi tiết giữ nội bộ; bảng dưới cập nhật theo bản 2.3.3 (05/12/2026).
Quy ước: [Unverified] = chưa có bằng chứng. "CI Box" = job `box` của `.github/workflows/ci.yml` (`gh workflow run ci.yml -f box=true`),
chạy `tests/box/run-box-test-in-systemd-container.sh` trên Docker lồng; lượt xanh gần nhất ngày 30/11/2026 trên bản tích hợp 2.3.0.

## 1. Đã làm

| Pha | Nội dung | Trạng thái kiểm |
|---|---|---|
| 1 | Thay động cơ quy trình fair-code bằng Node-RED 5.0.9 (Apache-2.0), ghim digest mọi image, gỡ giao diện Trợ lý AI cũ (thay bằng dịch vụ RAG trên lõi), cảnh báo tài khoản sudo | Chạy thử đã được kiểm và rà soát |
| 2 | Báo cáo tình trạng có chữ ký; SSH máy trạm phải chứng minh biết mật khẩu kho rồi mới ghim khóa; `thu-hoi-may`, `dong-bo-may` | Chạy thử đã được kiểm và rà soát chéo; CI Box |
| 3 | CA riêng mỗi Box, giới hạn chỉ cấp cho IP Box và `<mã>.onebee.internal`; role `ket-noi-box` cài CA lên máy trạm | Thử chuỗi CA thật bằng openssl, Python, curl |
| 4 | HTTPS qua Caddy, bật bằng `onebee_box_https: true` (mặc định `false`) | Caddy 2.11.4 thật; CI Box (`check-https.sh`) |
| 4b | `onebee-box xoay-khoa [--may\|--tat-ca] [--box]` | CI Box (`check-xoay-khoa.sh`) |
| 4c | `hoi --dang-nhap`, `--dan-khoa`, `--dang-xuat` (khóa riêng từng nhân viên) | 10 test qua TLS thật |
| 5 | Tường lửa lọc mọi cổng mạng; Samba chỉ SMB 3.1.1 + mã hóa; `no-new-privileges` cho container; làm sạch CSV/email; ghim GitHub Actions theo SHA; `renovate.json`; nhật ký giữ 90 ngày | Test giả lập (iptables giả, node thật cho CSV); CI Box (tường lửa + Samba thật, kịch bản C1–C11) |

Chi tiết quan trọng:
- Khóa gốc CA nằm ở `/etc/onebee-box/secrets/ca`, không gắn vào container nào. CA trung gian tự gia hạn khi còn dưới 60 ngày.
- Bật HTTPS có chốt chặn: còn máy chưa nhận CA thì bộ cài giữ HTTP và nêu tên máy. Hoàn tác bằng `onebee_box_https: false`.
- Máy trạm (`hoi`, báo tình trạng, `onebee-sao-luu`) chỉ tin CA OneBee và từ chối `http://` khi đã bật HTTPS.
- Chuyển tiếp: khóa `hoi` theo máy (`onebee_box_hoi_khoa_may`) và khóa gửi tình trạng dùng chung (`onebee_box_khoa_tinh_trang_chung`) vẫn bật mặc định.
- Rà soát chéo Pha 3–4 tìm ra 2 lỗi nghiêm trọng, đã sửa: CA giả qua mặt bước kiểm tra tên bằng dòng `Excluded:` chèn vào tên DNS; gia hạn CA trung gian không tới được Caddy. Các lỗi vừa cũng đã sửa: bộ cài không idempotent, chuyển HTTP↔HTTPS kẹt, khôi phục còn chứng chỉ cũ của Caddy, máy mất liên lạc khi CA mới không đạt.
- Sau phiếu kiểm đã sửa thêm: N1 (xoay CA khi mã/IP không đổi), N3 (cài `certutil`), một phần N10 (tài liệu).
- Lỗi nghi ngờ trong phiếu kiểm đã đóng:
  - N2: gỡ CA cũ khỏi từng hồ sơ Firefox bằng `certutil` khi gỡ hoặc xoay CA, không dựa vào dấu lần cài trước (`desktop/ansible/roles/ket-noi-box/files/onebee-chinh-sach-trinh-duyet.py`).
  - N4: gia hạn CA chạy trước mọi kiểm tra ổ sao lưu, Box chưa gắn ổ vẫn gia hạn mỗi đêm; từ 2.1.0 Box sao lưu mặc định vào ổ của Box (`onebee-box-sao-luu`).
  - N6: không còn áp dụng — kỹ thuật vào Box qua NetBird (`wt0`, biến `onebee_box_vpn_ky_thuat`), bộ lọc `wt0` nằm ở bảng `mangle` nên vẫn đúng khi NetBird khởi động lại.
- F9 (tài khoản biểu mẫu theo phòng hoặc người): biểu mẫu nay nằm trong ứng dụng Sổ điều hành, mỗi người đăng nhập tài khoản riêng (Authelia), quyền tới từng dòng dữ liệu (RLS của PostgreSQL).
- Đổi khóa SSH quản trị máy trạm (`onebee-box doi-khoa-quan-tri`): hai khóa chạy song song tới khi mọi máy đã đổi, khóa cũ phải bị từ chối mới tính là xong.
  Đã kiểm bằng lệnh giả và sshd trong container, [Unverified] trên máy trạm thật. ([#76](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/76))

## 2. Chưa làm

- Ký bản phát hành (hiện chỉ có `SHA256SUMS`), cờ phiên bản desktop tối thiểu, thẻ restic `truoc-nang-cap`, nâng Ollama 0.40 (đang ghim 0.34.4), quét image rest-server. ([#74](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/74), [#79](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/79), [#78](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/78), [#75](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/75), [#77](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/77))
- N5, N7, N8, N9: lỗi mức thấp còn mở, mô tả trong phiếu kiểm nội bộ.

## 3. Chưa kiểm được

- [Unverified] Firefox và Chrome có áp ràng buộc tên của CA hay không; Windows có áp cho CA tự cài hay không. ([#82](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/82))
- Samba với máy Windows 10; restic tải lớn qua Caddy. ([#80](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/80), [#81](https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source/issues/81))

## 4. Clone về test

```bash
git clone https://github.com/mthien07/da3-he-dieu-hanh-va-tu-dong-hoa-open-source.git onebee
cd onebee
```

1. **Khai biến bắt buộc** trong `box/ansible/group_vars/all.yml`: `onebee_box_ma_don_vi` (viết tắt tên khách, thiếu thì bộ cài dừng) và `onebee_box_dia_chi` (IP tĩnh).
2. **Test tự động trước:**
   ```bash
   pip install -r requirements-dev.txt
   python3 -m unittest discover -s tests/box -p 'test_*.py'
   python3 -m unittest discover -s tests/desktop -p 'test_*.py'
   ONEBEE_TEST_CADDY=/đường/dẫn/caddy python3 -m unittest tests.box.test_onebee_caddy_https
   ```
3. **Script Docker lồng** (xem [tests/README.md](../tests/README.md)):
   - `tests/desktop/run-desktop-test-in-mint-container.sh`
   - `tests/box/run-box-test-in-systemd-container.sh`
4. **Sau đó** thử trên máy thật theo [phiếu kiểm trải nghiệm](kiem-thu-trai-nghiem-may-that.md).

Hai thay đổi có thể làm mất đường vào:
- Box có NetBird mà chưa khai `onebee_box_vpn_ky_thuat` thì mọi kết nối mới qua `wt0` tới Box bị chặn.
- Samba bắt buộc SMB 3.1.1 + mã hóa nên Windows 7/8 và máy quét cũ không nối được. Tắt bằng `onebee_box_samba_smb3: false`.
