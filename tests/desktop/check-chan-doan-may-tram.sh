#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
# shellcheck disable=SC2016  # thân các lệnh giả viết trong nháy đơn: biến phải mở rộng lúc lệnh giả chạy, không phải lúc tạo
# Kiểm thử lệnh máy trạm "onebee-chan-doan" mà không cần Box thật: Box giả ở 127.0.0.1 (cổng TCP thật mở bằng python3:
# Samba 445, nhận sao lưu), ping/ip/systemctl/df/netbird/tailscale GIẢ (trạng thái đặt bằng file trong $SIM). Mỗi kịch bản làm hỏng ĐÚNG 1 thứ → đúng dòng đó
# báo [CẢNH BÁO]/[LỖI], mã thoát đúng. Cần root (mở cổng 445), bash 4+, python3. Cách dùng: sudo tests/desktop/check-chan-doan-may-tram.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CMD="${HERE}/../../desktop/ansible/roles/quan-ly-tap-trung/files/onebee-chan-doan"
[[ ${EUID} -eq 0 ]] || { echo "Cần chạy bằng root (mở cổng 445 giả làm thư mục chung của Box)"; exit 2; }
T="$(mktemp -d)"
SIM="${T}/sim"
NGHE_PID=""
trap '[[ -z "${NGHE_PID}" ]] || kill "${NGHE_PID}" 2>/dev/null; rm -rf "${T}"' EXIT
fails=0
pass() { printf 'PASS  %s\n' "$1"; }
fail() { printf 'FAIL  %s\n' "$1"; fails=$((fails + 1)); }
mkdir -p "${T}/bin" "${T}/bin-restic" "${T}/bin-netbird" "${T}/bin-tailscale" "${T}/etc" "${T}/var"

gia() { printf '#!/usr/bin/env bash\n%s\n' "$2" >"$1"; chmod +x "$1"; }
gia "${T}/bin/ping" 'd="${!#}"; [[ -s "${SIM}/ping-${d}" ]] || { echo "3 packets transmitted, 0 received, 100% packet loss"; exit 1; }
a="$(cat "${SIM}/ping-${d}")"; echo "rtt min/avg/max/mdev = ${a}/${a}/${a}/0.000 ms"'
gia "${T}/bin/ip" 'if [[ "$*" == *"addr show"* ]]; then cat "${SIM}/wt0-addr" 2>/dev/null; exit 0; fi
[[ -s "${SIM}/gateway" ]] && echo "default via $(cat "${SIM}/gateway") dev eth0 proto dhcp metric 100"; exit 0'
gia "${T}/bin/systemctl" '[[ ! -e "${SIM}/dung-${!#}" ]]'
gia "${T}/bin/df" 'p=40; [[ ! -s "${SIM}/df-home" ]] || p="$(cat "${SIM}/df-home")"
echo "Filesystem 1024-blocks Used Available Capacity Mounted on"; echo "/dev/sda2 100 ${p} $((100 - p)) ${p}% /home"'
gia "${T}/bin-restic/restic" 'exit 0'
gia "${T}/bin-netbird/netbird" '[[ -s "${SIM}/netbird-status" ]] && cat "${SIM}/netbird-status" || exit 1'
gia "${T}/bin-tailscale/tailscale" 'exit 0'
gia "${T}/bin/onebee-chon-duong-box" '[[ -s "${SIM}/duong-box" ]] && cat "${SIM}/duong-box" || echo "mạng văn phòng"'
export SIM NO_COLOR=1 ONEBEE_NETBIRD_SOCK="${T}/netbird.sock" ONEBEE_CONF="${T}/etc/may-tram.env" ONEBEE_HOI_CONF="${T}/etc/onebee-hoi.conf" ONEBEE_VAR="${T}/var"
PATH_CO_RESTIC="${T}/bin:${T}/bin-restic:${PATH}"
# Cài netbird giả / Tailscale cũ giả vào PATH (mặc định không có: máy chưa cài NetBird, không còn Tailscale)
co_netbird() { PATH="${T}/bin-netbird:${PATH}"; : >"${T}/netbird.sock"; printf '{"daemonStatus":"%s","netbirdIp":"%s"}' "$1" "$2" >"${SIM}/netbird-status"; }
co_tailscale_cu() { PATH="${T}/bin-tailscale:${PATH}"; }

# Box giả: nghe các cổng TCP $@ trên 127.0.0.1 (nhận rồi đóng kết nối)
mo_cong() {
  [[ -z "${NGHE_PID}" ]] || { kill "${NGHE_PID}" 2>/dev/null; wait "${NGHE_PID}" 2>/dev/null; }
  python3 -c 'import selectors, socket, sys
sel = selectors.DefaultSelector()
for p in sys.argv[1:]:
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("127.0.0.1", int(p))); s.listen(); sel.register(s, selectors.EVENT_READ)
print("san-sang", flush=True)
while True:
    for k, _ in sel.select():
        k.fileobj.accept()[0].close()' "$@" >"${T}/nghe.log" 2>&1 &
  NGHE_PID=$!
  for _ in $(seq 50); do grep -q san-sang "${T}/nghe.log" && return; sleep 0.1; done
  echo "Không mở được cổng giả: $(cat "${T}/nghe.log")"; exit 1
}

moi_thu_khoe() {
  rm -rf "${SIM}"; mkdir -p "${SIM}"
  echo 192.168.1.1 >"${SIM}/gateway"; echo 0.5 >"${SIM}/ping-192.168.1.1"; echo 0.8 >"${SIM}/ping-127.0.0.1"
  printf 'MAY_TRAM=ketoan-01\r\nBOX_IP=127.0.0.1\r\nRESTIC_REPOSITORY=rest:http://ketoan-01:mk@127.0.0.1:18000/ketoan-01/\r\nRESTIC_PASSWORD=x\r\n' >"${ONEBEE_CONF}"
  printf '# Quản lý bởi OneBee OS\nHOI_URL=https://127.0.0.1\n\n' >"${ONEBEE_HOI_CONF}"
  echo $(( $(date +%s) - 3 * 3600 )) >"${T}/var/sao-luu-cuoi"
  rm -f "${T}/netbird.sock"
  PATH="${PATH_CO_RESTIC}"
}

chay() { OUT="$(bash "${CMD}" 2>&1)"; RC=$?; }
# Các dòng không OK, dạng "MỨC:tên" nối bằng "; " (theo thứ tự in)
khong_ok() { sed -n 's/^  \[\(CẢNH BÁO\|LỖI\)\] *\([^:]*\):.*/\1:\2/p' <<<"${OUT}" | paste -sd ';' - | sed 's/;/; /g'; }
kich_ban() {
  local mo_ta="$1" rc_mong="$2" mong="$3" thuc
  chay
  thuc="$(khong_ok)"
  if [[ "${RC}" == "${rc_mong}" && "${thuc}" == "${mong}" ]]; then pass "${mo_ta}"
  else fail "${mo_ta} — mã thoát ${RC} (mong ${rc_mong}); không OK: '${thuc}' (mong '${mong}')"; while IFS= read -r d; do printf '      %s\n' "${d}"; done <<<"${OUT}"; fi
}

mo_cong 445 18000
moi_thu_khoe
kich_ban "Mọi thứ khỏe → toàn [OK], mã thoát 0" 0 ""
if [[ "$(grep -c '^  \[OK\]' <<<"${OUT}")" == 10 && "$(grep -c '^[1-4]\. ' <<<"${OUT}")" == 4 ]] && grep -q '^KẾT LUẬN: máy và kết nối tới Box bình thường' <<<"${OUT}" \
   && grep -q 'Nhận sao lưu: Box mở cổng 18000' <<<"${OUT}" && grep -q 'Đường tới Box: mạng văn phòng' <<<"${OUT}" \
   && grep -q 'Làm việc từ xa: chưa bật' <<<"${OUT}"; then
  pass "Đủ 4 hạng mục, 10 mục OK (gồm Đường tới Box, Làm việc từ xa); cổng sao lưu lấy từ cấu hình (file có \\r kiểu Windows)"
else fail "Bảng chữ khi mọi thứ khỏe sai"; echo "${OUT}"; fi

moi_thu_khoe; echo "BOX_TEN=127.0.0.1" >>"${ONEBEE_CONF}"; echo "từ xa qua VPN" >"${SIM}/duong-box"
kich_ban "Máy đi công tác: kiểm theo BOX_TEN và hiện Đường tới Box" 0 ""
if grep -q 'Đường tới Box: từ xa qua VPN' <<<"${OUT}"; then pass "Hiện đúng Đường tới Box: từ xa qua VPN"; else fail "Không hiện đúng Đường tới Box"; fi

moi_thu_khoe; rm -f "${SIM}/ping-192.168.1.1"
kich_ban "Router không trả lời → LỖI router (Box vẫn kiểm)" 2 "LỖI:Cổng mạng (router)"
moi_thu_khoe; : >"${SIM}/gateway"
kich_ban "Máy chưa có mạng (không có gateway) → LỖI" 2 "LỖI:Cổng mạng (router)"
moi_thu_khoe; rm -f "${SIM}/ping-127.0.0.1"
kich_ban "Box không trả lời → LỖI Box, không kiểm dịch vụ trên Box" 2 "LỖI:OneBee Box; LỖI:Dịch vụ trên Box"
mo_cong 18000; moi_thu_khoe
kich_ban "Box không mở cổng 445 → chỉ LỖI thư mục chung" 2 "LỖI:Thư mục chung (Samba)"
mo_cong 445 18000

moi_thu_khoe; rm -f "${ONEBEE_CONF}"
kich_ban "Nhân viên chạy không sudo (không đọc được may-tram.env): lấy Box từ hoi.conf, cổng sao lưu mặc định 8000" 2 "LỖI:Nhận sao lưu"
if grep -q 'Box 127.0.0.1 trả lời' <<<"${OUT}" && grep -q 'cổng 8000' <<<"${OUT}"; then pass "Địa chỉ Box lấy từ HOI_URL"; else fail "Không lấy địa chỉ Box từ HOI_URL"; fi
moi_thu_khoe; rm -f "${ONEBEE_CONF}" "${ONEBEE_HOI_CONF}"
kich_ban "Máy chưa nối Box (không có cấu hình) → LỖI kèm cách nối" 2 "LỖI:OneBee Box; LỖI:Dịch vụ trên Box"
if grep -q 'onebee-box them-may' <<<"${OUT}"; then pass "Gợi ý quản trị chạy them-may"; else fail "Thiếu gợi ý them-may"; fi

# Máy chạy kiểm thử có thể đã cài restic → PATH gồm mọi lệnh hệ thống trừ restic
mkdir "${T}/bin-khong-restic"; ln -sf /bin/* /usr/bin/* "${T}/bin-khong-restic/"; rm -f "${T}/bin-khong-restic/restic"
moi_thu_khoe; PATH="${T}/bin:${T}/bin-khong-restic"
kich_ban "Chưa cài restic → LỖI" 2 "LỖI:Phần mềm sao lưu (restic)"
moi_thu_khoe; : >"${SIM}/dung-onebee-sao-luu.timer"
kich_ban "Lịch sao lưu tắt → LỖI" 2 "LỖI:Lịch sao lưu hằng ngày"
moi_thu_khoe; echo $(( $(date +%s) - 80 * 3600 )) >"${T}/var/sao-luu-cuoi"
kich_ban "Lần sao lưu cuối cách 80 giờ (quá 72 giờ) → CẢNH BÁO, mã thoát 1" 1 "CẢNH BÁO:Lần sao lưu cuối"
moi_thu_khoe; echo $(( $(date +%s) - 30 * 3600 )) >"${T}/var/sao-luu-cuoi"
kich_ban "Lần sao lưu cuối cách 30 giờ (máy tắt cuối tuần chưa quá 72 giờ) → mọi mục OK, mã thoát 0" 0 ""
moi_thu_khoe; rm -f "${T}/var/sao-luu-cuoi"
kich_ban "Chưa sao lưu lần nào → LỖI" 2 "LỖI:Lần sao lưu cuối"
moi_thu_khoe; echo 85 >"${SIM}/df-home"
kich_ban "Ổ /home 85% → CẢNH BÁO" 1 "CẢNH BÁO:Ổ chứa /home"
moi_thu_khoe; echo 95 >"${SIM}/df-home"
kich_ban "Ổ /home 95% → LỖI" 2 "LỖI:Ổ chứa /home"

# Làm việc từ xa (NetBird) và Tailscale cũ
moi_thu_khoe; co_netbird Connected 100.64.0.7/16
kich_ban "NetBird đang nối → OK, hiện IP VPN" 0 ""
if grep -q 'Làm việc từ xa: đang bật (IP VPN 100.64.0.7)' <<<"${OUT}"; then pass "Hiện đúng 'Làm việc từ xa: đang bật' kèm IP, bỏ /tiền-tố"; else fail "Không hiện đúng Làm việc từ xa đang bật"; echo "${OUT}"; fi
moi_thu_khoe; co_netbird Idle ""
kich_ban "NetBird đã cài nhưng chưa nối → OK, chưa bật" 0 ""
if grep -q 'Làm việc từ xa: chưa bật' <<<"${OUT}"; then pass "Hiện đúng 'Làm việc từ xa: chưa bật'"; else fail "Không hiện đúng Làm việc từ xa chưa bật"; echo "${OUT}"; fi
moi_thu_khoe; co_netbird NeedsLogin ""
kich_ban "NetBird cần đăng nhập lại → CẢNH BÁO, mã thoát 1" 1 "CẢNH BÁO:Làm việc từ xa"
moi_thu_khoe; co_netbird Connected ""; rm -f "${SIM}/netbird-status"; echo "    inet 100.64.0.9/16 scope global wt0" >"${SIM}/wt0-addr"
kich_ban "Không đọc được trạng thái netbird (không có quyền) nhưng wt0 có IP → vẫn nhận là đang bật" 0 ""
if grep -q 'Làm việc từ xa: đang bật (IP VPN 100.64.0.9)' <<<"${OUT}"; then pass "Suy ra từ giao diện wt0"; else fail "Không suy ra được từ wt0"; echo "${OUT}"; fi
moi_thu_khoe; co_netbird Connected 100.64.0.7/16; rm -f "${T}/netbird.sock"
kich_ban "NetBird đã cài nhưng dịch vụ tắt (không có socket) → không hỏi netbird, OK chưa bật" 0 ""
if grep -q 'Làm việc từ xa: chưa bật' <<<"${OUT}"; then pass "Dịch vụ NetBird tắt → 'chưa bật', không chờ lệnh netbird"; else fail "Dịch vụ tắt mà vẫn hỏi netbird"; echo "${OUT}"; fi
moi_thu_khoe; co_tailscale_cu
kich_ban "Còn Tailscale cũ → CẢNH BÁO kèm cách gỡ, mã thoát 1" 1 "CẢNH BÁO:VPN cũ (Tailscale)"
if grep -q 'chạy lại bộ cài OneBee OS' <<<"${OUT}"; then pass "Gợi ý chạy lại bộ cài để gỡ Tailscale"; else fail "Thiếu gợi ý gỡ Tailscale"; fi

# --json: chỉ stdout (stderr bỏ đi để lỗi cú pháp không lẫn vào JSON)
chay_json() { OUT="$(bash "${CMD}" --json 2>/dev/null)"; RC=$?; }
moi_thu_khoe; chay_json
if [[ "${RC}" == 0 ]] && ! grep -q $'\x1b' <<<"${OUT}" && python3 -c 'import json, sys
d = json.load(sys.stdin)
assert d["phien_ban"] == 1, d["phien_ban"]
assert d["ket_luan"] == "ok", d["ket_luan"]
assert len(d["muc"]) == 10, d["muc"]
khoa = {"nhom", "ten", "trang_thai", "chi_tiet", "goi_y"}
assert all(khoa <= set(m) for m in d["muc"]), d["muc"]' <<<"${OUT}" 2>"${T}/json.err"; then
  pass "--json khi mọi thứ khỏe: ket_luan ok, 10 mục đủ khóa, mã thoát 0, không có mã màu"
else fail "--json khi mọi thứ khỏe sai — mã thoát ${RC}: $(cat "${T}/json.err")"; echo "${OUT}"; fi
moi_thu_khoe; : >"${SIM}/dung-onebee-sao-luu.timer"; chay_json
if [[ "${RC}" == 2 ]] && python3 -c 'import json, sys
d = json.load(sys.stdin)
assert d["ket_luan"] == "loi", d["ket_luan"]
loi = [m for m in d["muc"] if m["trang_thai"] == "loi"]
assert len(loi) == 1 and "Lịch sao lưu" in loi[0]["ten"], loi
assert d["dem"]["loi"] == 1, d["dem"]' <<<"${OUT}" 2>"${T}/json.err"; then
  pass "--json khi lịch sao lưu tắt: ket_luan loi, đúng 1 mục loi (Lịch sao lưu), mã thoát 2"
else fail "--json khi lịch sao lưu tắt sai — mã thoát ${RC}: $(cat "${T}/json.err")"; echo "${OUT}"; fi

echo "---"
echo "Kết quả: ${fails} mục không đạt"
exit $((fails > 0))
