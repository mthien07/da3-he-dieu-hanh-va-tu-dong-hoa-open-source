#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
# Kiểm thử OneBee Box trong container "Ubuntu 24.04 + systemd" (cần Docker, chạy --privileged để có Docker lồng).
# Các bước: cài 2 lần (idempotent) → verify 26 mục → AI hỏi đáp thật → sao lưu/khôi phục Box vào ổ dữ liệu Box
# → máy trạm Mint 22.3 cài OneBee OS Desktop, sao lưu lên Box + khôi phục + thử xóa bản cũ (phải bị chặn)
# → quản lý tập trung (báo tình trạng, cập nhật qua SSH) → email báo cáo → Box dọn bản cũ
# → phòng ban + máy trạm xin vào, duyệt, từ chối + sao lưu/khôi phục theo phòng (check-phong-ban-xin-vao.sh)
# → tường lửa: máy trong LAN vào được, máy ngoài mạng cho phép bị chặn
# → diễn tập hỏng ổ Box: cài lại + khôi phục toàn bộ bằng khóa in ra giấy (gồm 1 tệp trong kho tệp, tải lại đúng SHA-256)
# → bật HTTPS: Sổ điều hành H-P-D-I (check-https.sh gọi check-so-dieu-hanh.sh), kho tệp /files/ tải lên, kiểm dịch ClamAV,
# tệp nhiễm bị chặn (check-kho-tep-inside.sh)
# → bản giả mạo ngày tương lai bị phát hiện → phương án phụ ổ ngoài (chưa gắn ổ thì từ chối) → khởi động lại Box, dịch vụ tự lên.
# Biến: ONEBEE_TEST_EXTRA_CA (CA proxy), ONEBEE_TEST_MODEL / ONEBEE_TEST_EMBED_MODEL (model tải trong bài kiểm AI),
#       ONEBEE_TEST_KEEP=1 (giữ container để xem lại).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
IMAGE=onebee-test-ubuntu-systemd
ID="$$"; NET="onebee-test-net-${ID}"; BOX="onebee-box-test-${ID}"; CLIENT="onebee-may-tram-test-${ID}"
# Dạng ${ca_opts[@]+"${ca_opts[@]}"} bên dưới: mảng rỗng vẫn chạy với set -u trên bash 3.2 (macOS)
ca_opts=()
[[ -z "${ONEBEE_TEST_EXTRA_CA:-}" ]] || ca_opts=(-v "${ONEBEE_TEST_EXTRA_CA}:/usr/local/share/ca-certificates/onebee-test-extra.crt:ro")

cleanup() {
  [[ "${ONEBEE_TEST_KEEP:-0}" == 1 ]] && { echo "Giữ lại container ${BOX}"; return; }
  docker rm -f "${BOX}" "${CLIENT}" >/dev/null 2>&1 || true
  docker network rm "${NET}" >/dev/null 2>&1 || true
  docker volume rm "${BOX}-docker" "${BOX}-containerd" "${BOX}-sao-luu" >/dev/null 2>&1 || true
}
trap cleanup EXIT
box() { docker exec "${BOX}" bash -euo pipefail -c "$1"; }
# Chờ systemd khởi động xong hẳn (running hoặc degraded) — tránh đụng lúc hệ thống còn dọn /tmp
wait_systemd() {
  for _ in $(seq 60); do
    docker exec "${BOX}" timeout 5 systemctl is-system-running --wait 2>/dev/null | grep -Eq 'running|degraded' && return 0
    sleep 2
  done
  return 1
}

echo "===== Chuẩn bị máy Box giả lập ====="
docker build -q -t "${IMAGE}" -f "${REPO_ROOT}/tests/box/Dockerfile.ubuntu-systemd" "${REPO_ROOT}/tests/box" >/dev/null
docker network create "${NET}" >/dev/null
# /mnt/onebee-sao-luu là volume riêng = "ổ ngoài" khác thiết bị với /srv (kiểm phương án phụ)
docker run -d --name "${BOX}" --hostname onebee-box --network "${NET}" --privileged --cgroupns=host \
  -v /sys/fs/cgroup:/sys/fs/cgroup:rw --tmpfs /run --tmpfs /run/lock \
  -v "${BOX}-docker:/var/lib/docker" -v "${BOX}-containerd:/var/lib/containerd" \
  -v "${BOX}-sao-luu:/mnt/onebee-sao-luu" \
  -v "${REPO_ROOT}:/onebee:ro" ${ca_opts[@]+"${ca_opts[@]}"} "${IMAGE}" >/dev/null
wait_systemd
box 'update-ca-certificates >/dev/null 2>&1; rm -rf /root/onebee-test; cp -r /onebee /root/onebee-test'
# Model AI: mặc định đúng model sản phẩm (ADR 0003); ONEBEE_TEST_MODEL / ONEBEE_TEST_EMBED_MODEL để test nhanh phần kết nối.
# Tải sau khi cài (container Ollama cần tin CA proxy của môi trường test)
TEST_MODEL="${ONEBEE_TEST_MODEL:-gemma4:e2b-it-qat}"
box "sed -i -E 's#^onebee_box_ai_model: .*#onebee_box_ai_model: ${TEST_MODEL}#; s#^onebee_box_ai_models: .*#onebee_box_ai_models: []#' \
     /root/onebee-test/box/ansible/group_vars/all.yml"
# Mã đơn vị bắt buộc (CA riêng của Box); IP lấy tự động từ cổng mạng của container Box
box "sed -i -E 's#^onebee_box_ma_don_vi: .*#onebee_box_ma_don_vi: kiem-thu#' /root/onebee-test/box/ansible/group_vars/all.yml"
# Email: gửi vào hộp thư giả lập Mailpit (khởi chạy trong check-quy-trinh-inside.sh)
box "sed -i -E 's#^  smtp_host: .*#  smtp_host: \"mailpit\"#; s#^  smtp_port: .*#  smtp_port: 1025#; s#^  smtp_starttls: .*#  smtp_starttls: false#' \
     /root/onebee-test/box/ansible/group_vars/all.yml"

echo "===== LẦN 1: cài đặt (quản trị SSH từ máy Mint tiếng Việt mang theo LANG=vi_VN — locale Box chưa có) ====="
box 'LANG=vi_VN /root/onebee-test/box/onebee-box-install.sh > /tmp/run1.log 2>&1 || { tail -40 /tmp/run1.log; exit 1; }; tail -3 /tmp/run1.log'
# Tiêu đề TASK in ra cả khi task bị bỏ qua → phải thấy dòng "changed" ngay sau tiêu đề
box 'grep -A2 "Khởi động lại giám sát / cổng Caddy với cổng mới" /tmp/run1.log | grep -q "^changed:" || { echo "FAIL  Lần cài đầu không mở giám sát theo 2 bước"; exit 1; }
     echo "PASS  Lần cài đầu: giám sát chỉ mở trong Box tới khi có tài khoản quản trị, rồi mới mở ra LAN"'
echo "===== LẦN 2: kiểm tra idempotent ====="
box '/root/onebee-test/box/onebee-box-install.sh > /tmp/run2.log 2>&1
     grep -Eq "changed=0 .*failed=0" /tmp/run2.log || { grep -B2 "changed:" /tmp/run2.log | head -30; echo "FAIL  Lần 2 còn thay đổi"; exit 1; }
     echo "PASS  Chạy lần 2 không thay đổi gì"'

echo "===== AI HỎI ĐÁP THẬT (nạp tri thức + đường /ai/hoi) ====="
box "ONEBEE_TEST_MODEL=${TEST_MODEL} /root/onebee-test/tests/box/check-ai-chat-inside.sh"

echo "===== KIỂM TRA DỊCH VỤ ====="
box 'apt-get install -y -q smbclient python3 >/dev/null 2>&1; /root/onebee-test/tests/box/verify-box-install.sh'
echo "===== TÊN onebee.local (mDNS) + TRANG CHỦ DASHBOARD ====="
box '/root/onebee-test/tests/box/check-mdns-dashboard.sh'
echo "===== SSH VÀO BOX CHỈ BẰNG KHÓA ====="
box 'for i in 1 2 3; do apt-get update -q >/dev/null 2>&1 && apt-get install -y -q openssh-server >/dev/null 2>&1 && break; sleep 15; done
     systemctl enable --now ssh.socket >/dev/null 2>&1 || systemctl enable --now ssh >/dev/null 2>&1
     useradd -m -s /bin/bash kythuat
     /root/onebee-test/box/onebee-box-install.sh > /tmp/ssh1.log 2>&1 || { tail -30 /tmp/ssh1.log; exit 1; }
     mkdir -p /run/sshd; t="$(sshd -T 2>&1)"   # sshd -T cần /run/sshd (SSH kiểu socket có thể chưa tạo)
     [ ! -e /etc/ssh/sshd_config.d/10-onebee-box.conf ] && grep -qx "passwordauthentication yes" <<<"${t}" \
       || { echo "FAIL  Chưa có khóa quản trị mà đã tắt đăng nhập mật khẩu: $(ls /etc/ssh/sshd_config.d/) $(grep -iE "^passwordauth|missing|error" <<<"${t}")"; exit 1; }
     grep -q "Chưa có khóa SSH cho tài khoản quản trị Box" /tmp/ssh1.log || { echo "FAIL  Không cảnh báo chưa có khóa SSH"; exit 1; }
     echo "PASS  Chưa có khóa SSH của quản trị → giữ đăng nhập mật khẩu + cảnh báo (không tự khóa mình ở ngoài)"
     su - kythuat -c "mkdir -p ~/.ssh && ssh-keygen -q -t ed25519 -N \"\" -f ~/.ssh/id_ed25519 && cp ~/.ssh/id_ed25519.pub ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
     /root/onebee-test/box/onebee-box-install.sh > /tmp/ssh2.log 2>&1 || { tail -30 /tmp/ssh2.log; exit 1; }
     mkdir -p /run/sshd; t="$(sshd -T 2>&1)"
     grep -qx "passwordauthentication no" <<<"${t}" && grep -qx "permitrootlogin no" <<<"${t}" \
       || { echo "FAIL  Có khóa quản trị rồi mà SSH vẫn nhận mật khẩu hoặc root: $(grep -iE "^passwordauth|^permitroot|missing|error" <<<"${t}")"; exit 1; }
     su - kythuat -c "ssh -o BatchMode=yes -o StrictHostKeyChecking=no kythuat@127.0.0.1 true" \
       || { echo "FAIL  Quản trị không SSH vào Box được bằng khóa"; exit 1; }
     out=$(ssh -o BatchMode=yes -o StrictHostKeyChecking=no -o PreferredAuthentications=password kythuat@127.0.0.1 true 2>&1 || true)
     grep -q "Permission denied (publickey)" <<<"${out}" || { echo "FAIL  SSH vào Box vẫn nhận mật khẩu: ${out}"; exit 1; }
     echo "PASS  Có khóa quản trị → SSH vào Box chỉ bằng khóa, không cho root; quản trị vào được bằng khóa"'
echo "===== AI HỎI ĐÁP THẬT ====="
box "ONEBEE_TEST_MODEL=${TEST_MODEL} /root/onebee-test/tests/box/check-ai-chat-inside.sh"
echo "===== QUY TRÌNH Node-RED QUA EMAIL ====="
box '/root/onebee-test/tests/box/check-quy-trinh-inside.sh'
echo "===== SAO LƯU BOX VÀO Ổ DỮ LIỆU BOX (mặc định) + KHÔI PHỤC ====="
box '[ -f /srv/onebee/sao-luu/restic-box/config ] || { echo "FAIL  Bộ cài chưa tự tạo kho sao lưu trong ổ dữ liệu Box"; exit 1; }
     [ "$(stat -c %a /srv/onebee/sao-luu)" = 700 ] || { echo "FAIL  Thư mục sao lưu trong ổ Box không phải 700"; exit 1; }
     [ -z "$(ls -A /mnt/onebee-sao-luu)" ] || { echo "FAIL  Mặc định mà vẫn ghi ra ổ ngoài"; exit 1; }
     echo "PASS  Bộ cài tự tạo kho sao lưu trong ổ dữ liệu Box, không cần gắn ổ"
     onebee-box khoi-tao | tail -1 | grep -q "đã có sẵn" || { echo "FAIL  khoi-tao chạy lại không nhận kho đã có"; exit 1; }
     onebee-box khoi-phuc-thu | tail -1 | tee /root/kp.txt; grep -q "^ĐẠT" /root/kp.txt || exit 1
     echo "PASS  Sao lưu/khôi phục Box"
     onebee-box in-khoa > /root/khoa.txt
     grep -q "^restic-box=[A-Za-z0-9]\{32\}$" /root/khoa.txt || { echo "FAIL  in-khoa"; exit 1; }
     echo "PASS  in-khoa in đủ khóa để cất ngoài Box"'

echo "===== NÂNG CẤP: SAO LƯU TRƯỚC + THẺ truoc-nang-cap ====="
box 'dem() { RESTIC_REPOSITORY=/srv/onebee/sao-luu/restic-box RESTIC_PASSWORD_FILE=/etc/onebee-box/secrets/restic-box restic snapshots --json --tag onebee-box,truoc-nang-cap \
               | python3 -c "import json,sys; print(len(json.load(sys.stdin) or []))"; }
     [ "$(dem)" = 0 ] || { echo "FAIL  Cài lần đầu / chạy lại cùng bản mà đã có thẻ truoc-nang-cap"; exit 1; }
     echo "# doi tep de bo cai coi la ban moi" >> /root/onebee-test/box/ansible/group_vars/all.yml
     /root/onebee-test/box/onebee-box-install.sh > /root/cai-nang-cap.log 2>&1 || { tail -40 /root/cai-nang-cap.log; exit 1; }
     n="$(dem)"; [ "${n}" -ge 2 ] || { echo "FAIL  Nâng cấp mà không có bản truoc-nang-cap (${n})"; head -30 /root/cai-nang-cap.log; exit 1; }
     onebee-box sao-luu > /root/sl-sau-nang-cap.log 2>&1 || { tail -20 /root/sl-sau-nang-cap.log; exit 1; }
     [ "$(dem)" = "${n}" ] || { echo "FAIL  Lần sao lưu sau dọn mất bản truoc-nang-cap"; exit 1; }
     echo "PASS  Nâng cấp Box: tự sao lưu trước, ${n} bản mang thẻ truoc-nang-cap còn nguyên sau lần dọn kế tiếp"'

echo "===== MÁY TRẠM SAO LƯU LÊN BOX ====="
box 'onebee-box them-may ketoan-01 | grep -E "^[A-Z_]+=" > /tmp/ketoan-01.env
     [ "$(grep -c -E "^(MAY_TRAM|BOX_IP|RESTIC_REPOSITORY|RESTIC_PASSWORD|HOI_URL|HOI_API_KEY|TINH_TRANG_URL|TINH_TRANG_KEY|QUAN_TRI_SSH_KEY|BOX_CA|BOX_CA_VAN_TAY)=." /tmp/ketoan-01.env)" = 11 ] \
       || { echo "FAIL  them-may thiếu dòng cấu hình"; cat /tmp/ketoan-01.env | sed "s/=.*/=***/"; exit 1; }
     echo "PASS  Cấp cho máy ketoan-01: sao lưu, khóa Trợ lý AI, báo tình trạng, khóa SSH quản trị (11 dòng cấu hình, gồm CA riêng của Box)"'
# Máy trạm thật: Linux Mint 22.3 + bộ cài OneBee OS Desktop, có sẵn file cấu hình sao lưu lấy từ Box
docker run -d --name "${CLIENT}" --network "${NET}" -v "${REPO_ROOT}:/onebee:ro" ${ca_opts[@]+"${ca_opts[@]}"} \
  "${ONEBEE_TEST_MINT_IMAGE:-linuxmintd/mint22.3-amd64}" sleep infinity >/dev/null
docker exec -i "${CLIENT}" bash -c 'mkdir -p /etc/onebee && cat > /etc/onebee/may-tram.env' \
  < <(docker exec "${BOX}" cat /tmp/ketoan-01.env)
docker exec "${CLIENT}" bash -euo pipefail -c '
  export DEBIAN_FRONTEND=noninteractive
  if [ -f /usr/local/share/ca-certificates/onebee-test-extra.crt ]; then update-ca-certificates >/dev/null 2>&1; fi
  cp -r /onebee /root/onebee-test
  /root/onebee-test/desktop/onebee-install.sh > /root/desktop.log 2>&1 || { tail -30 /root/desktop.log; exit 1; }
  [ "$(stat -c %a /etc/onebee/may-tram.env)" = 600 ] || { echo "FAIL  Bộ cài không khóa quyền file cấu hình sao lưu"; exit 1; }
  [ -e /etc/systemd/system/timers.target.wants/onebee-sao-luu.timer ] || { echo "FAIL  Chưa bật lịch sao lưu"; exit 1; }
  echo "PASS  Cài OneBee OS Desktop trên máy trạm: tự bật lịch sao lưu, khóa quyền file cấu hình (600)"
  # CA riêng của Box được kiểm rồi cài: kho hệ thống, Firefox (chính sách), Chromium/Chrome; vân tay khớp bản Box in
  vt="$(grep -oP "^BOX_CA_VAN_TAY=\K.*" /etc/onebee/may-tram.env)"
  [ "$(openssl x509 -in /usr/local/share/ca-certificates/onebee-box-ca.crt -outform DER | sha256sum | cut -d" " -f1)" = "${vt}" ] \
    || { echo "FAIL  CA trên máy trạm không khớp vân tay Box"; exit 1; }
  grep -q onebee-box-ca.crt /etc/firefox/policies/policies.json && [ -s /etc/chromium/policies/managed/onebee-box.json ] \
    || { echo "FAIL  Thiếu chính sách CA cho Firefox/Chromium"; exit 1; }
  echo "PASS  Máy trạm tin CA riêng của Box: vân tay khớp, đã vào kho hệ thống + chính sách Firefox + Chromium"
  mkdir -p /home/nv && echo "Báo cáo quý III — Hợp tác xã OneBee" > /home/nv/bao-cao.txt
  sum=$(sha256sum < /home/nv/bao-cao.txt)
  onebee-sao-luu | tail -1
  echo "PASS  Máy trạm sao lưu /home lên Box"
  [ "$(stat -c %a /etc/onebee-hoi.conf)" = 644 ] || { echo "FAIL  Chưa tạo /etc/onebee-hoi.conf"; exit 1; }
  [ "$(stat -c %a /etc/onebee)" = 700 ] || { echo "FAIL  /etc/onebee (mật khẩu sao lưu) không còn chỉ root vào"; exit 1; }
  grep -q '^HOI_URL=https://box\.' /etc/onebee-hoi.conf || { echo "FAIL  Địa chỉ Trợ lý AI không phải tên Box qua HTTPS"; exit 1; }
  grep -q '^HOI_API_KEY=obk-' /etc/onebee-hoi.conf || { echo "FAIL  Máy trạm chưa nhận khóa Trợ lý AI"; exit 1; }
  useradd -m nhanvien
  echo "PASS  Máy trạm nhận địa chỉ Trợ lý AI qua HTTPS trên tên Box + khóa API riêng (khóa của máy, giai đoạn chuyển tiếp)"
  rm /home/nv/bao-cao.txt
  set -a; . <(grep ^RESTIC_ /etc/onebee/may-tram.env); set +a
  restic restore latest --target /tmp/kp --include /home/nv/bao-cao.txt >/dev/null
  [ "$(sha256sum < /tmp/kp/home/nv/bao-cao.txt)" = "${sum}" ] || { echo "FAIL  File khôi phục khác bản gốc"; exit 1; }
  echo "PASS  Máy trạm khôi phục đúng file đã xóa"
  # Tạo bản thứ 2 rồi thử xóa bản cũ: kho chỉ-thêm phải từ chối, vẫn còn đủ 2 bản
  echo "sửa đổi" >> /home/nv/ghi-chu.txt; restic backup --tag onebee-may-tram /home >/dev/null
  restic forget --keep-last 1 --prune >/dev/null 2>&1 || true
  n=$(restic snapshots --json | python3 -c "import json,sys; print(len(json.load(sys.stdin)))")
  [ "${n}" = 2 ] || { echo "FAIL  Máy trạm xóa được bản sao lưu cũ (còn ${n} bản)"; exit 1; }
  echo "PASS  Máy trạm KHÔNG xóa được bản sao lưu (chế độ chỉ-thêm, chống mã độc tống tiền)"'

echo "===== QUẢN LÝ TẬP TRUNG MÁY TRẠM ====="
"${REPO_ROOT}/tests/box/check-quan-ly-tap-trung.sh" "${BOX}" "${CLIENT}"
box 'onebee-box sao-luu > /root/sl.log 2>&1 || { tail -20 /root/sl.log; exit 1; }
     grep -q "onebee-may-tram" /root/sl.log || { echo "FAIL  onebee-box sao-luu không chạy chính sách dọn cho kho máy trạm"; exit 1; }
     echo "PASS  onebee-box sao-luu chạy chính sách giữ bản cho cả kho máy trạm"
     for _ in $(seq 20); do curl -s "http://127.0.0.1:8025/api/v1/search?query=ketoan-01" | grep -q "Sao lưu ĐẠT" && break; sleep 2; done
     curl -s "http://127.0.0.1:8025/api/v1/search?query=ketoan-01" | grep -q "Sao lưu ĐẠT" || { echo "FAIL  Không có email báo cáo sao lưu"; exit 1; }
     curl -s "http://127.0.0.1:8025/api/v1/search?query=kho-02" | grep -Eq "[0-9]+ máy trạm cần xử lý" \
       || { echo "FAIL  Email báo cáo không nêu máy cần xử lý (kho-02)"; exit 1; }
     echo "PASS  Sao lưu xong → email báo cáo tình trạng từng máy trạm, nêu máy cần xử lý (kho-02)"
     # Box (có mật khẩu kho, truy cập trực tiếp ổ) xóa được bản cũ — việc máy trạm bị chặn ở trên
     export RESTIC_REPOSITORY=/srv/onebee/restic/ketoan-01 RESTIC_PASSWORD="$(cat /etc/onebee-box/secrets/may-ketoan-01-repo)"
     restic forget --keep-last 1 --prune >/dev/null
     n=$(restic snapshots --json | python3 -c "import json,sys; print(len(json.load(sys.stdin)))")
     [ "${n}" = 1 ] || { echo "FAIL  Box không dọn được kho máy trạm (còn ${n} bản)"; exit 1; }
     echo "PASS  Box dọn được bản cũ trong kho máy trạm (máy trạm thì không)"'

# Phòng ban (thư mục riêng, phòng khác không thấy) + máy trạm xin vào qua LAN, duyệt, từ chối + sao lưu/khôi phục theo phòng
"${REPO_ROOT}/tests/box/check-phong-ban-xin-vao.sh" "${BOX}" "${CLIENT}"

echo "===== TƯỜNG LỬA: CHỈ MẠNG LAN CHO PHÉP VÀO BOX ====="
# Máy trạm cùng mạng với Box → vào được. Đổi danh sách cho phép sang mạng khác (giả lập máy trạm ở Wi-Fi khách)
# → bị chặn cả dịch vụ Docker (AI, trang giới thiệu, kho sao lưu) lẫn dịch vụ trên Box (thư mục chung).
box_ip="$(docker exec "${BOX}" hostname -I | awk '{print $1}')"
thu_cong() {  # in các cổng của Box mà máy trạm kết nối được
  docker exec "${CLIENT}" bash -c "for p in 80 3001 8000 445; do timeout 3 bash -c \"exec 3<>/dev/tcp/${box_ip}/\$p\" 2>/dev/null && printf '%s ' \$p; done; true"
}
mo="$(thu_cong)"
[[ "${mo}" == "80 3001 8000 445 " ]] || { echo "FAIL  Máy trạm trong LAN không vào được đủ cổng (mở: ${mo})"; exit 1; }
echo "PASS  Máy trạm trong mạng LAN vào được: trang giới thiệu, giám sát, kho sao lưu, thư mục chung"
box 'cp /etc/onebee-box/tuong-lua.conf /root/tuong-lua.conf.bak
     echo "LAN_CHO_PHEP=\"10.255.255.0/24\"" > /etc/onebee-box/tuong-lua.conf
     systemctl restart onebee-tuong-lua'
mo="$(thu_cong)"
box 'cp /root/tuong-lua.conf.bak /etc/onebee-box/tuong-lua.conf; systemctl restart onebee-tuong-lua'
[[ -z "${mo}" ]] || { echo "FAIL  Máy ngoài mạng cho phép vẫn vào được cổng: ${mo}"; exit 1; }
echo "PASS  Máy ngoài mạng cho phép (vd Wi-Fi khách) bị chặn hết: AI, trang giới thiệu, kho sao lưu, thư mục chung"
box 'curl -s -m 10 http://127.0.0.1/ | grep -q "OneBee Box" || { echo "FAIL  Box tự gọi dịch vụ của mình bị chặn"; exit 1; }'
[[ "$(thu_cong)" == "80 3001 8000 445 " ]] || { echo "FAIL  Mở lại tường lửa nhưng máy trạm chưa vào lại được"; exit 1; }
echo "PASS  Box tự gọi dịch vụ của mình không bị chặn; trả lại danh sách cũ → máy trạm vào lại được"
# Dừng/nâng cấp Docker không được gỡ tường lửa (trước đây PartOf=docker.service + ExecStop=tat mở SSH/Samba/VPN tới khi Docker lên lại)
box 'systemctl stop docker.socket docker.service
     systemctl is-active -q onebee-tuong-lua && [ "$(iptables -S INPUT | grep -c ONEBEE-LAN-BOX)" = 2 ] \
       && iptables -t mangle -S PREROUTING | grep -q ONEBEE-VPN && iptables -S DOCKER-USER | grep -q ONEBEE-LAN-DOCKER \
       || { echo "FAIL  Dừng Docker gỡ luôn tường lửa (SSH/Samba/VPN/cổng Docker)"; exit 1; }
     systemctl start docker
     for _ in $(seq 60); do curl -s -m 5 http://127.0.0.1/ | grep -q "OneBee Box" && break; sleep 5; done
     [ "$(iptables -S DOCKER-USER | grep -c ONEBEE-LAN-DOCKER)" = 1 ] || { echo "FAIL  Docker lên lại: quy tắc DOCKER-USER mất hoặc nhân đôi"; iptables -S DOCKER-USER; exit 1; }'
# Nhiều dịch vụ khởi động lại cùng lúc: chờ máy trạm vào lại được (tối đa 2,5 phút) thay vì thử một lần
for _ in $(seq 30); do mo="$(thu_cong)"; [[ "${mo}" == "80 3001 8000 445 " ]] && break; sleep 5; done
if [[ "${mo}" != "80 3001 8000 445 " ]]; then
  echo "FAIL  Docker lên lại nhưng máy trạm chưa vào lại được (mở: ${mo:-không cổng nào})"
  docker exec "${BOX}" docker ps --format '{{.Names}} {{.Status}}' || true
  exit 1
fi
echo "PASS  Dừng Docker vẫn giữ tường lửa SSH/Samba/VPN; Docker lên lại dùng tiếp quy tắc DOCKER-USER, máy trạm vào lại được"

echo "===== TẮT TRỢ LÝ AI → LỆNH hoi BÁO LỖI DỄ HIỂU ====="
# Ở chế độ HTTP, Trợ lý AI không có tuyến /ai/ (chỉ mở qua HTTPS trên tên Box) — hoi phải báo lỗi rõ, không treo
box 'compose_dir=/opt/onebee-box; docker compose --project-directory $compose_dir stop ai-rag >/dev/null 2>&1'
docker exec "${CLIENT}" bash -c 'out=$(su - nhanvien -c "hoi xin chào" 2>&1); rc=$?
  [ ${rc} -ne 0 ] && grep -Eq "Không kết nối được OneBee Box|phải là https://" <<<"${out}" || { echo "FAIL  hoi khi Box tắt: ${out}"; exit 1; }
  echo "PASS  Box tắt Trợ lý → hoi báo lỗi rõ ràng (không treo, không lỗi khó hiểu)"'
box 'docker compose --project-directory /opt/onebee-box start ai-rag >/dev/null 2>&1'

echo "===== MÁY TRẠM SAU KHI BOX DỌN + CHỐNG BẢN GIẢ MẠO NGÀY TƯƠNG LAI ====="
docker exec "${CLIENT}" bash -euo pipefail -c '
  echo "lần 3" >> /home/nv/ghi-chu.txt; onebee-sao-luu >/dev/null
  echo "PASS  Máy trạm vẫn sao lưu được sau khi Box dọn kho"
  set -a; . <(grep ^RESTIC_ /etc/onebee/may-tram.env); set +a
  restic backup --time "2031-01-01 00:00:00" --tag gia-mao /home >/dev/null
  echo "PASS  (giả lập) Kẻ xấu tạo bản sao lưu mang ngày tương lai"'
box 'n0=$(RESTIC_REPOSITORY=/srv/onebee/restic/ketoan-01 RESTIC_PASSWORD="$(cat /etc/onebee-box/secrets/may-ketoan-01-repo)" restic snapshots --json | python3 -c "import json,sys; print(len(json.load(sys.stdin)))")
     onebee-box sao-luu > /root/sl2.log 2>&1 || { tail -20 /root/sl2.log; exit 1; }
     grep -q "ngày tương lai" /root/sl2.log || { echo "FAIL  Không phát hiện bản ngày tương lai"; exit 1; }
     n1=$(RESTIC_REPOSITORY=/srv/onebee/restic/ketoan-01 RESTIC_PASSWORD="$(cat /etc/onebee-box/secrets/may-ketoan-01-repo)" restic snapshots --json | python3 -c "import json,sys; print(len(json.load(sys.stdin)))")
     [ "${n0}" = "${n1}" ] || { echo "FAIL  Box vẫn dọn kho có bản giả mạo (${n0} → ${n1})"; exit 1; }
     echo "PASS  Box phát hiện bản ngày tương lai, KHÔNG dọn kho đó (${n1} bản giữ nguyên)"'

echo "===== HỎNG Ổ BOX → CÀI LẠI + KHÔI PHỤC TOÀN BỘ ====="
"${REPO_ROOT}/tests/box/check-khoi-phuc-toan-bo.sh" "${BOX}" "${CLIENT}"

echo "===== BẬT / TẮT HTTPS (CA riêng + Caddy) ====="
"${REPO_ROOT}/tests/box/check-https.sh" "${BOX}" "${CLIENT}"

echo "===== XOAY KHÓA (máy trạm + Box) ====="
"${REPO_ROOT}/tests/box/check-xoay-khoa.sh" "${BOX}" "${CLIENT}"

echo "===== PHƯƠNG ÁN PHỤ: Ổ NGOÀI (onebee_box_backup_o_ngoai: true) ====="
# Bật tạm trong lệnh đã cài (như bộ cài dựng khi đặt cờ), kiểm ổ ngoài gắn/chưa gắn, rồi trả lại mặc định
box 'C=/usr/local/lib/onebee-box/common.sh; cp "${C}" /root/common.sh.goc
     sed -i -E "s#^BACKUP_O_NGOAI=.*#BACKUP_O_NGOAI=\"true\"#; s#^BACKUP_REPO=.*#BACKUP_REPO=\"/mnt/onebee-sao-luu/restic-box\"#" "${C}"
     onebee-box khoi-tao | tail -1
     onebee-box sao-luu > /root/sl-o-ngoai.log 2>&1 || { tail -20 /root/sl-o-ngoai.log; cp /root/common.sh.goc "${C}"; exit 1; }
     [ -f /mnt/onebee-sao-luu/restic-box/config ] || { echo "FAIL  Bật ổ ngoài mà không ghi ra ổ ngoài"; cp /root/common.sh.goc "${C}"; exit 1; }
     echo "PASS  Phương án phụ: sao lưu ra ổ ngoài đã gắn"
     umount /mnt/onebee-sao-luu
     if onebee-box sao-luu > /root/sl3.log 2>&1; then echo "FAIL  Vẫn sao lưu khi chưa gắn ổ"; cp /root/common.sh.goc "${C}"; exit 1; fi
     grep -q "Chưa gắn ổ sao lưu" /root/sl3.log || { cat /root/sl3.log; cp /root/common.sh.goc "${C}"; exit 1; }
     [ -z "$(ls -A /mnt/onebee-sao-luu)" ] || { echo "FAIL  Đã ghi vào ổ hệ thống"; cp /root/common.sh.goc "${C}"; exit 1; }
     cp /root/common.sh.goc "${C}"
     echo "PASS  Phương án phụ: chưa gắn ổ ngoài thì từ chối sao lưu, không ghi vào ổ hệ thống"'

echo "===== KHỞI ĐỘNG LẠI BOX ====="
docker restart "${BOX}" >/dev/null
wait_systemd
box 'for _ in $(seq 60); do
       docker exec onebee-ai-rag python3 -I -c "import urllib.request; urllib.request.urlopen(\"http://127.0.0.1:8092/suc-khoe\", timeout=5)" >/dev/null 2>&1 \
         && docker exec onebee-quy-trinh node -e "fetch(\"http://127.0.0.1:1880/webhook/suc-khoe\").then(r => process.exit(r.status === 200 ? 0 : 1), () => process.exit(1))" && break
       sleep 5
     done
     /root/onebee-test/tests/box/verify-box-install.sh | tail -1'
echo "PASS  Sau khởi động lại, dịch vụ tự chạy lại"

echo "===== BẤT BIẾN BẢO MẬT (HTTP) ====="
box 'ONEBEE_HTTPS=0 /root/onebee-test/tests/box/kiem-bat-bien.sh'

echo "===== BẢN CHẠY THỬ CÔNG KHAI (DEMO) ====="
"${REPO_ROOT}/tests/box/check-ban-demo.sh" "${BOX}"

echo "===== MÁY TRẠM ĐI CÔNG TÁC (C1–C11: TƯỜNG LỬA + SAMBA + DUYỆT / THU HỒI / HẾT HẠN) ====="
docker exec -i "${BOX}" bash -euo pipefail <<'EOF'
set -euo pipefail
GV=/root/onebee-test/box/ansible/group_vars/all.yml
MA_DON_VI="$(sed -n 's/^onebee_box_ma_don_vi: *//p' "${GV}" | tr -d '"')"
TEN_BOX="box.${MA_DON_VI}.onebee.internal"
CA=/etc/onebee-box/secrets/ca/root.crt
PW_SMB="$(cat /etc/onebee-box/secrets/samba-onebee)"

# Bật HTTPS cho Box (duyet-tu-xa đòi HTTPS đã bật)
cp /etc/onebee-box/secrets/ca/root.sha256 /etc/onebee-box/secrets/ca-da-dong-bo/ketoan-01
sed -i -E 's#^onebee_box_https: .*#onebee_box_https: true#' "${GV}"
/root/onebee-test/box/onebee-box-install.sh > /root/cai-cong-tac-https.log 2>&1 || { tail -40 /root/cai-cong-tac-https.log; exit 1; }

# Khối này chạy với pipefail: KHÔNG dùng "lệnh | grep -q" — grep -q thoát ngay khi khớp, lệnh trước ghi tiếp vào ống đã đóng,
# nhận SIGPIPE/EPIPE (curl thoát 23) và cả ống bị coi là trượt tùy thời điểm. Dùng "grep … >/dev/null" (đọc hết đầu vào).
# Cặp veth giả lập wt0 (NetBird, 100.64.0.1 phía Box) <-> nb-xa (100.64.0.7 trong không gian mạng may-xa)
ip netns del may-xa 2>/dev/null || true
ip link del wt0 2>/dev/null || true
ip netns add may-xa
ip link add wt0 type veth peer name nb-xa
ip link set nb-xa netns may-xa
ip addr add 100.64.0.1/10 dev wt0
ip link set wt0 up
ip netns exec may-xa ip addr add 100.64.0.7/10 dev nb-xa
ip netns exec may-xa ip link set nb-xa up
ip netns exec may-xa ip link set lo up
sysctl -w net.ipv4.ip_forward=1 >/dev/null

# Lệnh netbird giả trên Box
cat > /usr/local/bin/netbird <<'NB'
#!/usr/bin/env bash
case "$*" in
  "status --json")
    cat <<'JSON'
{"netbirdIp":"100.64.0.1/10","fqdn":"onebee-box.netbird.cloud","management":{"connected":true},"sshServer":{"enabled":false},"peers":{"total":1,"connected":1,"details":[{"fqdn":"may-thu.netbird.cloud","netbirdIp":"100.64.0.7","status":"Connected","lastStatusUpdate":"2026-11-17T01:00:00Z"}]}}
JSON
    ;;
  *) exit 0 ;;
esac
NB
chmod +x /usr/local/bin/netbird

onebee-box them-may may-thu >/dev/null
cp /etc/onebee-box/secrets/ca/root.sha256 /etc/onebee-box/secrets/ca-da-dong-bo/may-thu
systemctl restart onebee-tuong-lua

kiem_c3_c4() {
  ip netns exec may-xa curl -sf -m 5 --cacert "${CA}" \
    --resolve "${TEN_BOX}:443:100.64.0.1" "https://${TEN_BOX}/" | grep "OneBee Box" >/dev/null \
    || { echo "FAIL  $1: curl 443 qua tên Box lỗi"; exit 1; }
  local c8000
  c8000="$(ip netns exec may-xa curl -s -o /dev/null -m 5 -w '%{http_code}' --cacert "${CA}" \
    --resolve "${TEN_BOX}:8000:100.64.0.1" "https://${TEN_BOX}:8000/")"
  [[ "${c8000}" == "401" ]] || { echo "FAIL  $1: cổng 8000 không trả 401 (mã ${c8000})"; exit 1; }
  ip netns exec may-xa smbclient -L //100.64.0.1 -U "onebee%${PW_SMB}" -m SMB3 2>/dev/null | grep "chung" >/dev/null \
    || { echo "FAIL  $1: smbclient tới 445 không thấy share chung"; exit 1; }
  for p in 22 3001 80 139 22022; do
    if ip netns exec may-xa timeout 2 bash -c "exec 3<>/dev/tcp/100.64.0.1/${p}" 2>/dev/null; then
      echo "FAIL  $1: máy công tác vào được cổng cấm ${p}"; exit 1
    fi
  done
}

# C1: Chưa duyệt — thử cổng 443, 445, 8000, 22, 3001 đều hết giờ
for p in 443 445 8000 22 3001; do
  if ip netns exec may-xa timeout 2 bash -c "exec 3<>/dev/tcp/100.64.0.1/${p}" 2>/dev/null; then
    echo "FAIL  C1: chưa duyệt mà vào được cổng ${p}"; exit 1
  fi
done
echo "PASS  C1: Chưa duyệt — từ may-xa thử cổng 443, 445, 8000, 22, 3001 đều hết giờ"

# C2: Duyệt máy may-thu
onebee-box duyet-tu-xa may-thu --ip 100.64.0.7 --ngay 1 --dong-y >/dev/null
onebee-box tu-xa | grep "may-thu.*100.64.0.7" >/dev/null || { echo "FAIL  C2: tu-xa không liệt kê may-thu"; exit 1; }
echo "PASS  C2: duyet-tu-xa may-thu --ip 100.64.0.7 --ngay 1 --dong-y thoát 0, tu-xa liệt kê máy"

# C3 & C4: Ba cổng 443, 445, 8000 tới được; cổng 22, 3001, 80, 139 hết giờ
kiem_c3_c4 "C3/C4"
echo "PASS  C3: Từ may-xa vào được HTTPS 443 (tên Box), kho sao lưu 8000 và thư mục chung Samba 445"
echo "PASS  C4: Từ may-xa các cổng 22, 3001, 80, 139, 22022 đều hết giờ"

# C5: IP thứ hai 100.64.0.8 chưa duyệt bị chặn
ip netns exec may-xa ip addr add 100.64.0.8/10 dev nb-xa
if ip netns exec may-xa curl -sf -m 3 --interface 100.64.0.8 --cacert "${CA}" \
   --resolve "${TEN_BOX}:443:100.64.0.1" "https://${TEN_BOX}/" >/dev/null 2>&1; then
  echo "FAIL  C5: IP chưa duyệt 100.64.0.8 vẫn vào được 443"; exit 1
fi
ip netns exec may-xa ip addr del 100.64.0.8/10 dev nb-xa
echo "PASS  C5: IP thứ hai 100.64.0.8 trong may-xa thử cổng 443 bị chặn (hết giờ)"

# Công cụ giữ MỘT kết nối HTTPS (keep-alive) từ may-xa: in MO sau lượt yêu cầu đầu, SONG0 sau lượt thứ hai (Caddy giữ kết nối),
# rồi chờ tệp tín hiệu và thử lượt thứ ba trên CHÍNH kết nối đó: có phản hồi trong 5 giây -> SONG, không -> DUT.
# Tường lửa DROP (không RST) nên "đứt" nghĩa là không còn phản hồi, không phải tiến trình tự thoát.
cat > /root/giu-ket-noi-https.py <<'PY'
import socket, ssl, sys, os, time
ip, cong, ten, ca, tin_hieu = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
yc = f"GET / HTTP/1.1\r\nHost: {ten}\r\nConnection: keep-alive\r\n\r\n".encode()

def doc_phan_hoi(s):
    du = b""
    while b"\r\n\r\n" not in du:
        k = s.recv(65536)
        if not k:
            raise ConnectionError("đóng")
        du += k
    dau, than = du.split(b"\r\n\r\n", 1)
    dong = dau.decode("latin-1").lower().split("\r\n")
    if not dong[0].startswith("http/1.1 "):
        raise ConnectionError(dong[0])
    dai = next((int(x.split(":", 1)[1]) for x in dong if x.startswith("content-length:")), None)
    if dai is not None:
        while len(than) < dai:
            k = s.recv(65536)
            if not k:
                raise ConnectionError("đóng")
            than += k
    elif any(x.startswith("transfer-encoding:") and "chunked" in x for x in dong):
        while not than.endswith(b"0\r\n\r\n"):
            k = s.recv(65536)
            if not k:
                raise ConnectionError("đóng")
            than += k

def in_ra(x):
    print(x, flush=True)

ctx = ssl.create_default_context(cafile=ca)
s = ctx.wrap_socket(socket.create_connection((ip, cong), timeout=5), server_hostname=ten)
s.sendall(yc); doc_phan_hoi(s); in_ra("MO")
s.sendall(yc); doc_phan_hoi(s); in_ra("SONG0")
han = time.time() + 120
while not os.path.exists(tin_hieu):
    if time.time() > han:
        in_ra("HET_GIO_CHO_TIN_HIEU"); sys.exit(1)
    time.sleep(0.1)
s.settimeout(5)
try:
    s.sendall(yc); doc_phan_hoi(s); in_ra("SONG")
except (OSError, ssl.SSLError, ConnectionError):
    in_ra("DUT")
PY

# Chờ tệp $1 có dòng khớp $2 (grep -E), tối đa $3 giây
cho_dong() {
  local i
  for i in $(seq $(( $3 * 10 ))); do
    grep -Eq -- "$2" "$1" 2>/dev/null && return 0
    sleep 0.1
  done
  return 1
}

# Mở kết nối HTTPS giữ lâu từ may-xa ở nền: $1 = tệp kết quả, $2 = tệp tín hiệu; in PID; chờ tới SONG0
mo_https_giu() {
  rm -f "$1" "$2"
  ip netns exec may-xa python3 -I /root/giu-ket-noi-https.py 100.64.0.1 443 "${TEN_BOX}" "${CA}" "$2" >"$1" 2>&1 &
  echo $!
}

# C6: Kết nối HTTPS và phiên Samba ĐANG MỞ (đã trao đổi được) không còn phản hồi trong 5 giây khi thu-hoi-tu-xa; kết nối mới hết giờ
C6_HTTPS=/root/c6-https.out C6_TIN=/root/c6-da-thu-hoi C6_SMB_IN=/root/c6-smb.in C6_SMB_OUT=/root/c6-smb.out
pid_https="" pid_smb=""
don_c6() {
  exec 7>&- 2>/dev/null || true
  [[ -z "${pid_https}" ]] || kill "${pid_https}" 2>/dev/null || true
  [[ -z "${pid_smb}" ]] || kill "${pid_smb}" 2>/dev/null || true
  wait "${pid_https}" "${pid_smb}" 2>/dev/null || true
  rm -f "${C6_HTTPS}" "${C6_TIN}" "${C6_SMB_IN}" "${C6_SMB_OUT}"
}
pid_https="$(mo_https_giu "${C6_HTTPS}" "${C6_TIN}")"
rm -f "${C6_SMB_IN}" "${C6_SMB_OUT}"
mkfifo "${C6_SMB_IN}"
# stdbuf: stdout là tệp thì smbclient đệm cả khối, kết quả "ls" chỉ ra tệp lúc thoát — ép ghi từng dòng
ip netns exec may-xa stdbuf -oL -eL smbclient //100.64.0.1/chung -U "onebee%${PW_SMB}" -m SMB3 -t 3 <"${C6_SMB_IN}" >"${C6_SMB_OUT}" 2>&1 &
pid_smb=$!
exec 7>"${C6_SMB_IN}"
echo ls >&7
if ! cho_dong "${C6_HTTPS}" '^SONG0$' 10 || ! cho_dong "${C6_SMB_OUT}" 'blocks available' 10; then
  echo "FAIL  C6: chưa giữ được kết nối HTTPS hoặc phiên Samba trước khi thu hồi"
  cat "${C6_HTTPS}" "${C6_SMB_OUT}" 2>/dev/null || true
  don_c6; exit 1
fi
[[ "$(grep -c 'blocks available' "${C6_SMB_OUT}")" == 1 ]] || { echo "FAIL  C6: phiên Samba trả lời lạ trước khi thu hồi"; don_c6; exit 1; }
t0="$(date +%s)"
onebee-box thu-hoi-tu-xa may-thu >/dev/null
touch "${C6_TIN}"
echo ls >&7
if ! cho_dong "${C6_HTTPS}" '^(DUT|SONG)$' 8; then
  echo "FAIL  C6: công cụ giữ kết nối không báo kết quả"; cat "${C6_HTTPS}"; don_c6; exit 1
fi
dt=$(( $(date +%s) - t0 ))
if grep -qx SONG "${C6_HTTPS}" || (( dt > 8 )); then
  echo "FAIL  C6: kết nối HTTPS đang mở vẫn được phục vụ sau thu-hoi-tu-xa (${dt}s)"; don_c6; exit 1
fi
sleep 5   # smbclient -t 3: đủ thời gian để lượt ls thứ hai có phản hồi nếu phiên còn sống
if [[ "$(grep -c 'blocks available' "${C6_SMB_OUT}")" != 1 ]]; then
  echo "FAIL  C6: phiên Samba đang mở vẫn được phục vụ sau thu-hoi-tu-xa"; cat "${C6_SMB_OUT}"; don_c6; exit 1
fi
if conntrack -L -s 100.64.0.7 2>/dev/null | grep ESTABLISHED >/dev/null; then
  echo "FAIL  C6: conntrack còn kết nối ESTABLISHED của 100.64.0.7"; conntrack -L -s 100.64.0.7 2>/dev/null || true; don_c6; exit 1
fi
if ip netns exec may-xa timeout 2 bash -c "exec 3<>/dev/tcp/100.64.0.1/443" 2>/dev/null; then
  echo "FAIL  C6: sau thu hồi vẫn mở được kết nối mới tới 443"; don_c6; exit 1
fi
don_c6
echo "PASS  C6: Sau thu-hoi-tu-xa, kết nối HTTPS và phiên Samba đang mở không còn phản hồi (HTTPS: ${dt}s); kết nối mới hết giờ"

# C7: Duyệt lại, mở kết nối HTTPS giữ lâu, sửa HET_HAN về quá khứ, chạy tu-xa-ap-dung -> lượt bị xoá, kết nối đang mở đứt, 443 hết giờ
onebee-box duyet-tu-xa may-thu --ip 100.64.0.7 --ngay 1 --dong-y >/dev/null
C7_HTTPS=/root/c7-https.out C7_TIN=/root/c7-het-han
pid_c7="$(mo_https_giu "${C7_HTTPS}" "${C7_TIN}")"
cho_dong "${C7_HTTPS}" '^SONG0$' 10 \
  || { echo "FAIL  C7: chưa giữ được kết nối HTTPS trước khi hết hạn"; cat "${C7_HTTPS}"; kill "${pid_c7}" 2>/dev/null || true; exit 1; }
sed -i 's/^HET_HAN=.*/HET_HAN=1000/' /etc/onebee-box/tu-xa/may-thu
onebee-box tu-xa-ap-dung >/dev/null
touch "${C7_TIN}"
cho_dong "${C7_HTTPS}" '^(DUT|SONG)$' 8 || { echo "FAIL  C7: công cụ giữ kết nối không báo kết quả"; cat "${C7_HTTPS}"; kill "${pid_c7}" 2>/dev/null || true; exit 1; }
kq_c7="$(grep -Ex 'DUT|SONG' "${C7_HTTPS}")"
wait "${pid_c7}" 2>/dev/null || true
rm -f "${C7_HTTPS}" "${C7_TIN}"
[[ "${kq_c7}" == DUT ]] || { echo "FAIL  C7: kết nối đang mở vẫn sống sau khi lượt hết hạn"; exit 1; }
[[ ! -f /etc/onebee-box/tu-xa/may-thu ]] || { echo "FAIL  C7: lượt hết hạn chưa bị xoá"; exit 1; }
if ip netns exec may-xa timeout 2 bash -c "exec 3<>/dev/tcp/100.64.0.1/443" 2>/dev/null; then
  echo "FAIL  C7: lượt hết hạn đã xoá mà 443 vẫn vào được"; exit 1
fi
echo "PASS  C7: Lượt hết hạn bị tu-xa-ap-dung tự thu hồi, kết nối HTTPS đang mở đứt, cổng 443 hết giờ"

# C8: Duyệt lại, khởi động lại Docker rồi khởi động lại dịch vụ tường lửa -> sau mỗi lần C3 và C4 vẫn đúng
onebee-box duyet-tu-xa may-thu --ip 100.64.0.7 --ngay 1 --dong-y >/dev/null
systemctl restart docker
for _ in $(seq 60); do
  ip netns exec may-xa curl -sf -m 3 --cacert "${CA}" --resolve "${TEN_BOX}:443:100.64.0.1" "https://${TEN_BOX}/" >/dev/null 2>&1 && break
  sleep 2
done
kiem_c3_c4 "C8-sau-restart-docker"
systemctl restart onebee-tuong-lua
kiem_c3_c4 "C8-sau-restart-tuong-lua"
echo "PASS  C8: Khởi động lại Docker và khởi động lại onebee-tuong-lua đều giữ nguyên C3 và C4"

# C9: thu-hoi-may thu hồi luôn quyền từ xa
onebee-box thu-hoi-may may-thu --dong-y >/dev/null
[[ ! -f /etc/onebee-box/tu-xa/may-thu ]] || { echo "FAIL  C9: thu-hoi-may không xoá lượt duyệt từ xa"; exit 1; }
if ip netns exec may-xa timeout 2 bash -c "exec 3<>/dev/tcp/100.64.0.1/443" 2>/dev/null; then
  echo "FAIL  C9: sau thu-hoi-may vẫn vào được 443"; exit 1
fi
echo "PASS  C9: thu-hoi-may thu hồi luôn quyền từ xa cùng lúc"

# C10: Chạy lại bộ cài Box khi đang có một lượt duyệt -> changed=0 failed=0; lượt duyệt còn nguyên
onebee-box them-may may-thu >/dev/null
cp /etc/onebee-box/secrets/ca/root.sha256 /etc/onebee-box/secrets/ca-da-dong-bo/may-thu
onebee-box duyet-tu-xa may-thu --ip 100.64.0.7 --ngay 1 --dong-y >/dev/null
/root/onebee-test/box/onebee-box-install.sh > /root/cai-c10.log 2>&1 || { tail -40 /root/cai-c10.log; exit 1; }
grep -Eq 'changed=0 .*failed=0' /root/cai-c10.log \
  || { grep -B2 'changed:' /root/cai-c10.log | head -30; echo "FAIL  C10: chạy lại bộ cài Box khi đang có lượt duyệt còn thay đổi"; exit 1; }
[[ -f /etc/onebee-box/tu-xa/may-thu ]] || { echo "FAIL  C10: mất lượt duyệt sau khi chạy bộ cài"; exit 1; }
kiem_c3_c4 "C10"
echo "PASS  C10: Chạy lại bộ cài Box khi đang có lượt duyệt đạt changed=0 failed=0, lượt duyệt còn nguyên"

# C11: Duyệt không nêu --ngay -> hạn mặc định 14 ngày; --ngay 0 (không hạn), chạy tu-xa-ap-dung; lùi DUYET_LUC 31 ngày -> chan-doan cảnh báo quá 30 ngày
onebee-box duyet-tu-xa may-thu --ip 100.64.0.7 --dong-y >/dev/null
han="$(sed -n 's/^HET_HAN=//p' /etc/onebee-box/tu-xa/may-thu)"
(( han > $(date +%s) + 13 * 86400 && han < $(date +%s) + 15 * 86400 )) \
  || { echo "FAIL  C11: duyệt không nêu --ngay mà hạn không phải 14 ngày (HET_HAN=${han})"; exit 1; }
onebee-box duyet-tu-xa may-thu --ip 100.64.0.7 --ngay 0 --dong-y >/dev/null
grep -q '^HET_HAN=0$' /etc/onebee-box/tu-xa/may-thu || { echo "FAIL  C11: --ngay 0 không ghi HET_HAN=0 (không hạn)"; exit 1; }
onebee-box tu-xa-ap-dung >/dev/null
[[ -f /etc/onebee-box/tu-xa/may-thu ]] || { echo "FAIL  C11: lượt không hạn bị tu-xa-ap-dung xoá"; exit 1; }
sed -i "s/^DUYET_LUC=.*/DUYET_LUC=$(( $(date +%s) - 31 * 86400 ))/" /etc/onebee-box/tu-xa/may-thu
out_cd="$(onebee-box chan-doan 2>&1 || true)"
grep -q "quá 30 ngày" <<<"${out_cd}" && grep -q "thu-hoi-tu-xa may-thu" <<<"${out_cd}" \
  || { echo "FAIL  C11: chan-doan không cảnh báo lượt không hạn quá 30 ngày"; echo "${out_cd}"; exit 1; }
echo "PASS  C11: Mặc định 14 ngày; --ngay 0 không hạn giữ nguyên qua tu-xa-ap-dung; quá 30 ngày được chan-doan cảnh báo kèm lệnh thu hồi"

# C12: Box nâng cấp từ bản dùng Tailscale còn chuỗi mangle ONEBEE-TAILSCALE: dựng lại tường lửa gỡ sạch, chỉ còn ONEBEE-VPN lọc wt0
for ipt in iptables ip6tables; do
  "${ipt}" -S >/dev/null 2>&1 || continue   # họ địa chỉ không dùng được trong container
  "${ipt}" -t mangle -N ONEBEE-TAILSCALE 2>/dev/null || true
  "${ipt}" -t mangle -A ONEBEE-TAILSCALE -j DROP
  "${ipt}" -t mangle -I PREROUTING 1 -i tailscale0 -m conntrack --ctstate NEW -j ONEBEE-TAILSCALE
done
systemctl restart onebee-tuong-lua
for ipt in iptables ip6tables; do
  if "${ipt}" -t mangle -S 2>/dev/null | grep TAILSCALE >/dev/null; then
    echo "FAIL  C12: ${ipt} còn chuỗi ONEBEE-TAILSCALE cũ sau khi dựng lại tường lửa"; exit 1
  fi
done
iptables -t mangle -S PREROUTING | grep -- '-i wt0 .*-j ONEBEE-VPN' >/dev/null \
  || { echo "FAIL  C12: thiếu quy tắc ONEBEE-VPN lọc wt0"; exit 1; }
kiem_c3_c4 "C12"
echo "PASS  C12: Dựng lại tường lửa gỡ sạch ONEBEE-TAILSCALE cũ (iptables + ip6tables); ONEBEE-VPN lọc wt0 giữ nguyên C3 và C4"

# Dọn sạch sau khi thử
onebee-box thu-hoi-may may-thu --dong-y >/dev/null
rm -f /usr/local/bin/netbird
ip netns del may-xa 2>/dev/null || true
ip link del wt0 2>/dev/null || true
EOF

echo "TẤT CẢ BƯỚC KIỂM THỬ BOX ĐẠT"
