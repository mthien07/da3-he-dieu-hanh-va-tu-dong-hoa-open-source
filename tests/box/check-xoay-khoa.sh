#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
# Kiểm tra xoay khóa (rà soát bảo mật Pha 4b) trên máy test, sau khi Box + máy trạm ketoan-01 chạy ở chế độ HTTP:
# xoay khóa máy (mật khẩu kho HTTP cũ hết hiệu lực, khóa Trợ lý AI của máy cũ hết hiệu lực, máy nhận mật khẩu mới qua dong-bo-may,
# sao lưu vẫn chạy) → xoay khóa Box (mật khẩu trình soạn luồng mới dùng được, cũ bị từ chối; khóa webhook của động cơ quy trình
# đổi và khóa mới dùng được; dịch vụ chạy lại; email-thu vẫn gửi được) → đổi khóa SSH quản trị (máy trạm từ chối khóa cũ, nhận khóa mới).
# Cách dùng: check-xoay-khoa.sh <container-Box> <container-máy-trạm>   (chưa chạy trên máy tác giả — cần Docker lồng)
set -euo pipefail
BOX="$1"; CLIENT="$2"
# Đọc lệnh từ heredoc ('nháy đơn' → không phải thoát ký tự) rồi chạy bằng -c, KHÔNG dùng 'bash -s': với -s, lệnh nào trong khối đọc stdin
# (vd 'su - nhanvien -c hoi …') sẽ nuốt nốt các dòng còn lại của khối → các dòng kiểm sau đó không chạy mà khối vẫn thoát 0 (đạt giả).
box() { docker exec "${BOX}" bash -euo pipefail -c "$(cat)"; }
tram() { docker exec "${CLIENT}" bash -euo pipefail -c "$(cat)"; }

echo "===== XOAY KHÓA: MÁY TRẠM ====="
box <<'EOF'
S=/etc/onebee-box/secrets
st() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
cp ${S}/may-ketoan-01-http /root/http-cu
cp ${S}/may-ketoan-01-khoa /root/hoi-cu
[ "$(st -u "ketoan-01:$(cat /root/http-cu)" http://127.0.0.1:8000/ketoan-01/)" != 401 ]
onebee-box xoay-khoa --may ketoan-01 --dong-y > /root/xoay-may.log 2>&1 || { tail -30 /root/xoay-may.log; exit 1; }
[ "$(st -u "ketoan-01:$(cat /root/http-cu)" http://127.0.0.1:8000/ketoan-01/)" = 401 ] || { echo 'FAIL  Mật khẩu kho HTTP cũ vẫn dùng được'; exit 1; }
[ "$(st -u "ketoan-01:$(cat ${S}/may-ketoan-01-http)" http://127.0.0.1:8000/ketoan-01/)" != 401 ] || { echo 'FAIL  Mật khẩu mới không dùng được'; exit 1; }
! grep -q "$(cat ${S}/may-ketoan-01-http)" /root/xoay-may.log /var/log/onebee-box/*.log || { echo 'FAIL  Mật khẩu mới lọt vào nhật ký'; exit 1; }
echo 'PASS  xoay-khoa --may: mật khẩu kho HTTP cũ bị từ chối (401), mật khẩu mới dùng được, không lọt vào nhật ký'
# Khóa Trợ lý AI của máy: khóa cũ phải hết hiệu lực, khóa mới dùng được (gọi dịch vụ nội bộ, câu hỏi rỗng → 400 = đã xác thực)
[ "$(cat /root/hoi-cu)" != "$(cat ${S}/may-ketoan-01-khoa)" ] || { echo 'FAIL  Khóa Trợ lý AI của máy không đổi'; exit 1; }
IP_AI="$(docker inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{$v.IPAddress}} {{end}}' onebee-ai-rag \
  | awk '{for (i = 1; i <= NF; i += 2) if ($i ~ /_ai$/) {print $(i + 1); exit}}')"
ai() { curl -s -o /dev/null -w '%{http_code}' -H "X-OneBee-Khoa: $1" -H 'Content-Type: application/json' \
         -d '{"cau_hoi":""}' "http://${IP_AI}:8092/ai/hoi"; }
[ "$(ai "$(cat /root/hoi-cu)")" = 401 ] || { echo 'FAIL  Khóa Trợ lý AI cũ của máy vẫn dùng được'; exit 1; }
[ "$(ai "$(cat ${S}/may-ketoan-01-khoa)")" = 400 ] || { echo 'FAIL  Khóa Trợ lý AI mới của máy không dùng được'; exit 1; }
! grep -qF "$(cat ${S}/may-ketoan-01-khoa)" /root/xoay-may.log || { echo 'FAIL  Khóa Trợ lý AI mới lọt vào nhật ký'; exit 1; }
echo 'PASS  Khóa Trợ lý AI cũ của máy hết hiệu lực, khóa mới dùng được, không lọt vào nhật ký'
EOF
tram <<'EOF'
onebee-sao-luu >/dev/null || { echo 'FAIL  Máy trạm không sao lưu được sau khi nhận mật khẩu mới'; exit 1; }
grep -q '^HOI_API_KEY=obk-' /etc/onebee-hoi.conf || { echo 'FAIL  Máy trạm không nhận khóa Trợ lý AI mới'; exit 1; }
echo 'PASS  Máy trạm nhận mật khẩu + khóa Trợ lý AI mới qua dong-bo-may: sao lưu vẫn chạy'
EOF

echo "===== ĐỔI KHÓA SSH QUẢN TRỊ ====="
box <<'EOF'
SSH=/etc/onebee-box/secrets/ssh
cp -p ${SSH}/quan-tri /root/quan-tri-cu
# Lệnh trả 1 khi còn máy khác chưa vào được (máy cấp thử, không có container): chỉ xét ketoan-01
onebee-box doi-khoa-quan-tri --dong-y > /root/doi-khoa.log 2>&1 || true
grep -q '^Đã đổi khóa: ketoan-01$' /root/doi-khoa.log || { tail -30 /root/doi-khoa.log; echo 'FAIL  Chưa đổi được khóa SSH quản trị của ketoan-01'; exit 1; }
! cmp -s ${SSH}/quan-tri /root/quan-tri-cu || { echo 'FAIL  Khóa SSH quản trị trên Box không đổi'; exit 1; }
if grep -q 'CHƯA đổi:' /root/doi-khoa.log; then
  cmp -s ${SSH}/quan-tri.cu /root/quan-tri-cu || { echo 'FAIL  Còn máy chưa đổi mà Box đã bỏ khóa cũ'; exit 1; }
else
  [ ! -e ${SSH}/quan-tri.cu ] || { echo 'FAIL  Mọi máy đã đổi mà Box còn giữ khóa cũ'; exit 1; }
fi
IP="$(python3 -c 'import json; d = json.load(open("/srv/onebee/tinh-trang-may/ketoan-01.json")); print(json.loads(d["du_lieu"])["ip"])')"
vao() { ssh -n -F /dev/null -i "$1" -o BatchMode=yes -o IdentitiesOnly=yes -o IdentityAgent=none -o ControlPath=none -o ConnectTimeout=10 \
  -o UserKnownHostsFile=${SSH}/known_hosts -o HostKeyAlias=ketoan-01 "onebee-quantri@${IP}" sudo -n true; }
vao ${SSH}/quan-tri || { echo 'FAIL  Khóa SSH mới không vào được máy trạm'; exit 1; }
if vao /root/quan-tri-cu 2>/root/vao-cu.log; then echo 'FAIL  Khóa SSH cũ vẫn vào được máy trạm'; exit 1; fi
grep -q 'Permission denied' /root/vao-cu.log || { cat /root/vao-cu.log; echo 'FAIL  Không rõ máy trạm có từ chối khóa cũ không'; exit 1; }
onebee-box dong-bo-may ketoan-01 > /root/dong-bo-sau-doi.log 2>&1 || { tail -30 /root/dong-bo-sau-doi.log; echo 'FAIL  dong-bo-may không chạy được bằng khóa mới'; exit 1; }
rm -f /root/quan-tri-cu
echo 'PASS  doi-khoa-quan-tri: máy trạm nhận khóa mới, từ chối khóa cũ; dong-bo-may chạy bằng khóa mới'
EOF
tram <<'EOF'
[ "$(grep -c ssh-ed25519 /var/lib/onebee-quantri/.ssh/authorized_keys)" = 1 ] || { echo 'FAIL  Máy trạm còn nhiều hơn một khóa quản trị'; exit 1; }
grep -q '^from="' /var/lib/onebee-quantri/.ssh/authorized_keys || { echo 'FAIL  Khóa mới mất giới hạn địa chỉ Box (from=)'; exit 1; }
echo 'PASS  Máy trạm chỉ còn một khóa quản trị, vẫn giới hạn địa chỉ Box'
EOF

echo "===== XOAY KHÓA: BOX ====="
box <<'EOF'
S=/etc/onebee-box/secrets
st() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
cp ${S}/quy-trinh-soan-luong /root/soan-cu
cp ${S}/quy-trinh-soan-hash /root/soan-hash-cu
cp ${S}/quy-trinh-webhook-key /root/webhook-cu
cp ${S}/authelia-storage-key /root/authelia-storage-key-cu
for f in authelia-session-secret cau-noi-jwt-secret; do cp "${S}/${f}" "/root/${f}-cu"; done
onebee-box xoay-khoa --box --dong-y > /root/xoay-box.log 2>&1 || { tail -40 /root/xoay-box.log; exit 1; }
cmp -s ${S}/quy-trinh-soan-luong /root/soan-cu && { echo 'FAIL  Mật khẩu trình soạn luồng không đổi'; exit 1; }
[ -s ${S}/quy-trinh-soan-luong ] && [ -s ${S}/quy-trinh-soan-hash ] || { echo 'FAIL  Thiếu mật khẩu/bản băm trình soạn luồng sau xoay'; exit 1; }
grep -Eq '^\$2[aby]\$' ${S}/quy-trinh-soan-hash || { echo 'FAIL  Bản băm mật khẩu trình soạn luồng không phải bcrypt'; exit 1; }
cmp -s ${S}/quy-trinh-soan-hash /root/soan-hash-cu && { echo 'FAIL  Bản băm mật khẩu trình soạn luồng không đổi'; exit 1; }
cmp -s ${S}/quy-trinh-webhook-key /root/webhook-cu && { echo 'FAIL  Khóa webhook động cơ quy trình không đổi'; exit 1; }
for f in authelia-session-secret cau-noi-jwt-secret; do
  [ -s "${S}/${f}" ] && ! cmp -s "${S}/${f}" "/root/${f}-cu" || { echo "FAIL  xoay-khoa --box không đổi ${f}"; exit 1; }
done
cmp -s ${S}/authelia-storage-key /root/authelia-storage-key-cu || { echo 'FAIL  xoay-khoa --box đổi authelia-storage-key (mất mọi ghi danh hai lớp)'; exit 1; }
for ct in onebee-authelia onebee-cau-noi onebee-quy-trinh; do
  [ "$(docker inspect -f '{{.State.Running}}' "${ct}")" = true ] || { echo "FAIL  ${ct} không chạy lại sau xoay khóa"; exit 1; }
done
echo 'PASS  xoay-khoa --box: khóa phiên đăng nhập một lần và khóa ký JWT của cầu nối đổi; khóa CSDL định danh giữ nguyên; ba dịch vụ chạy lại'
for _ in $(seq 40); do docker exec onebee-quy-trinh node -e "fetch('http://127.0.0.1:1880/webhook/suc-khoe').then(r => process.exit(r.status === 200 ? 0 : 1), () => process.exit(1))" && break; sleep 3; done
docker exec onebee-quy-trinh node -e "fetch('http://127.0.0.1:1880/webhook/suc-khoe').then(r => process.exit(r.status === 200 ? 0 : 1), () => process.exit(1))" \
  || { echo 'FAIL  Động cơ quy trình không sẵn sàng sau xoay khóa'; exit 1; }
code_sk=$(docker exec onebee-quy-trinh node -e '
const http = require("http");
http.get({host: "127.0.0.1", port: 1880, path: "/webhook/suc-khoe", headers: {"X-OneBee-Key": process.argv[1]}}, r => {
  let d = ""; r.on("data", c => d += c); r.on("end", () => console.log(r.statusCode));
}).on("error", () => console.log(0));' "$(cat ${S}/quy-trinh-webhook-key)")
[ "${code_sk}" = 200 ] || { echo "FAIL  /webhook/suc-khoe với khóa mới không trả 200 (mã ${code_sk})"; exit 1; }
# Hòm thư giả lập phải sẵn sàng trước khi thử điểm nhận cảnh báo (điểm nhận gửi thư ngay trong yêu cầu)
docker rm -f mailpit >/dev/null 2>&1 || true
docker run -d --name mailpit --network onebee-box_default -p 127.0.0.1:8025:8025 axllent/mailpit:latest >/dev/null
for _ in $(seq 30); do curl -sf -m 3 http://127.0.0.1:8025/api/v1/messages >/dev/null && break; sleep 1; done
# Khóa webhook mới phải đã vào mô-đun quy trình (Node-RED chỉ giữ SHA-256): canh-bao bằng khóa mới trả 200, khóa cũ bị 403
code_ma=$(docker exec onebee-quy-trinh node -e '
const http = require("http");
const [key, body] = process.argv.slice(1);
const req = http.request({host: "127.0.0.1", port: 1880, path: "/webhook/onebee-canh-bao", method: "POST",
  headers: {"Content-Type": "application/json", "X-OneBee-Key": key, "Content-Length": Buffer.byteLength(body)}}, r => {
  let d = ""; r.on("data", c => d += c); r.on("end", () => console.log(r.statusCode));
});
req.on("error", () => console.log(0)); req.end(body);' "$(cat ${S}/quy-trinh-webhook-key)" '{"muc_do":"INFO","tieu_de":"Xoay khóa","noi_dung":"thử khóa mới"}')
[ "${code_ma}" = 200 ] || { echo "FAIL  Khóa webhook mới không dùng được (/webhook/onebee-canh-bao trả ${code_ma})"; exit 1; }
code_cu=$(docker exec onebee-quy-trinh node -e '
const http = require("http");
const [key, body] = process.argv.slice(1);
const req = http.request({host: "127.0.0.1", port: 1880, path: "/webhook/onebee-canh-bao", method: "POST",
  headers: {"Content-Type": "application/json", "X-OneBee-Key": key, "Content-Length": Buffer.byteLength(body)}}, r => {
  let d = ""; r.on("data", c => d += c); r.on("end", () => console.log(r.statusCode));
});
req.on("error", () => console.log(0)); req.end(body);' "$(cat /root/webhook-cu)" '{"muc_do":"INFO","tieu_de":"Xoay khóa","noi_dung":"thử khóa cũ"}')
[ "${code_cu}" = 403 ] || { echo "FAIL  Khóa webhook cũ vẫn dùng được (mã ${code_cu})"; exit 1; }
onebee-box email-thu >/dev/null || { echo 'FAIL  Box không gửi được email thử sau khi xoay khóa webhook'; exit 1; }
for _ in $(seq 30); do curl -s http://127.0.0.1:8025/api/v1/messages | grep -q "Email thử" && break; sleep 2; done
curl -s http://127.0.0.1:8025/api/v1/messages | grep -q "Email thử" || { echo 'FAIL  Không nhận được email thử sau khi xoay khóa'; exit 1; }
echo 'PASS  xoay-khoa --box: mật khẩu soạn luồng mới dùng được (băm bcrypt mới), cũ bị từ chối; khóa webhook mới nhận (suc-khoe 200, canh-bao 200), khóa cũ bị chặn (403); email-thu vẫn gửi được'
# Trợ lý AI không phụ thuộc mật khẩu quản trị dịch vụ cũ: sau xoay khóa vẫn nạp được tri thức
onebee-box nap-tri-thuc >/dev/null || { echo 'FAIL  xoay-khoa --box làm hỏng đường nạp tri thức'; exit 1; }
EOF
