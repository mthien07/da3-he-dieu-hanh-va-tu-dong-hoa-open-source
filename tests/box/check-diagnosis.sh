#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
# shellcheck disable=SC2016  # thân các lệnh giả viết trong nháy đơn: biến phải mở rộng lúc lệnh giả chạy, không phải lúc tạo
# Kiểm thử lệnh "onebee-box chan-doan" (8 hạng mục: mạng, tài nguyên, Docker, Trợ lý AI, Samba, kho tệp, sao lưu, chứng chỉ) mà KHÔNG cần Box thật:
# dựng các mẫu .j2 thành lệnh trong thư mục tạm, thay ping/ip/docker/systemctl/restic/mountpoint/runuser/df/netbird/ss bằng bản GIẢ
# (trạng thái đặt bằng file trong $SIM), openssl và CA riêng của Box là THẬT (onebee-ca.sh).
# Mỗi kịch bản: mọi dịch vụ sống → toàn [OK], mã thoát 0; tắt/làm hỏng ĐÚNG 1 thứ → đúng mục đó báo cảnh báo/lỗi, các mục khác vẫn OK.
# Cần: bash 4+, python3 + jinja2 + pyyaml, openssl (Linux). Trên máy khác: chạy trong container Ubuntu 24.04 có các gói trên.
# Cách dùng: tests/box/check-diagnosis.sh
set -uo pipefail
# Windows (Git-bash): không đổi tham số "-subj /O=..." thành đường dẫn; Linux: vô hại
export MSYS2_ARG_CONV_EXCL="${MSYS2_ARG_CONV_EXCL:-/O}"
HERE="$(cd "$(dirname "$0")" && pwd)"
# pwd -W: đường dẫn dạng Windows để python của Windows đọc được; Linux không có -W → dùng pwd thường
ROOT="$(cd "${HERE}/../.." && { pwd -W 2>/dev/null || pwd; })"
T="$(cd "$(mktemp -d)" && { pwd -W 2>/dev/null || pwd; })"
trap 'rm -rf "${T}"' EXIT
SIM="${T}/sim"
fails=0
pass() { printf 'PASS  %s\n' "$1"; }
fail() { printf 'FAIL  %s\n' "$1"; fails=$((fails + 1)); }

python3 -c 'import jinja2, yaml' 2>/dev/null || { echo "Cần python3 với jinja2 + pyyaml (pip install jinja2 pyyaml)"; exit 2; }
mkdir -p "${T}"/{lib,bin,secrets,ssh,box,proc,sim,log,tu-xa} "${T}/data/chung" "${T}/mnt/onebee-sao-luu/restic-box"

# ---- Dựng lệnh onebee-box từ mẫu (như bộ cài Ansible), đường dẫn máy thật → thư mục tạm, bỏ kiểm quyền root ----
python3 - "${ROOT}" "${T}" <<'PY'
import json, os, shlex, sys
import jinja2, yaml
root, t = sys.argv[1:]
tpl = os.path.join(root, "box/ansible/roles/box-stack/templates")
v = yaml.safe_load(open(os.path.join(root, "box/ansible/group_vars/all.yml"), encoding="utf-8"))
v.update(onebee_box_secrets=f"{t}/secrets", onebee_box_ssh_dir=f"{t}/ssh", onebee_box_data=f"{t}/data", onebee_box_dir=f"{t}/box",
         onebee_box_backup_repo=f"{t}/mnt/onebee-sao-luu/restic-box", onebee_box_ip="127.0.0.1", onebee_box_ma_don_vi="kiem-thu")
env = jinja2.Environment(keep_trailing_newline=True)
env.filters.update(to_json=lambda x: json.dumps(x, ensure_ascii=False), quote=shlex.quote, bool=bool)
def sua(s):
    return (s.replace("/usr/local/lib/onebee-box", f"{t}/lib").replace("/var/log/onebee-box", f"{t}/log")
             .replace("/run/onebee-box-tu-xa.lock", f"{t}/onebee-box-tu-xa.lock").replace("/run/onebee-box.lock", f"{t}/onebee-box.lock")
             .replace("/etc/onebee-box/tu-xa", f"{t}/tu-xa")
             .replace("/etc/onebee-box/tuong-lua-tu-xa.conf", f"{t}/tuong-lua-tu-xa.conf")
             .replace("/etc/onebee-box/samba-tu-xa.conf", f"{t}/samba-tu-xa.conf")
             .replace("[[ ${EUID} -eq 0 ]] ||", "[[ 1 -eq 1 ]] ||"))
for src, dst in (("onebee-box-common.sh.j2", "lib/common.sh"), ("onebee-box-sao-luu.sh.j2", "lib/sao-luu.sh"),
                 ("onebee-box-tu-xa.sh.j2", "lib/tu-xa.sh"), ("onebee-box-chan-doan.sh.j2", "lib/chan-doan.sh"), ("onebee-box-doi-khoa.sh.j2", "lib/doi-khoa.sh"),
                 ("onebee-box.sh.j2", "bin/onebee-box")):
    with open(os.path.join(tpl, src), encoding="utf-8") as f:
        out = sua(env.from_string(f.read()).render(**v))
    with open(os.path.join(t, dst), "w", encoding="utf-8") as f:
        f.write(out)
PY
[[ -s "${T}/lib/chan-doan.sh" ]] || { echo "FAIL  Không dựng được lệnh từ mẫu"; exit 1; }
cp "${ROOT}/box/ansible/roles/box-stack/files/onebee-ca.sh" "${T}/lib/onebee-ca.sh"
"${T}/lib/onebee-ca.sh" "${T}/secrets/ca" kiem-thu 127.0.0.1 >/dev/null 2>&1 || { echo "FAIL  Không tạo được CA thử"; exit 1; }
printf 'mat-khau-kho-box' >"${T}/secrets/restic-box"

# ---- Lệnh GIẢ ----
gia() { printf '#!/usr/bin/env bash\n%s\n' "$2" >"${T}/bin/$1"; chmod +x "${T}/bin/$1"; }
# ping: $SIM/ping-<đích> chứa thời gian trả lời trung bình (ms); không có file = mất gói
gia ping 'd="${!#}"; [[ -s "${SIM}/ping-${d}" ]] || { echo "3 packets transmitted, 0 received, 100% packet loss"; exit 1; }
a="$(cat "${SIM}/ping-${d}")"; echo "3 packets transmitted, 3 received, 0% packet loss"; echo "rtt min/avg/max/mdev = ${a}/${a}/${a}/0.000 ms"'
gia ip '[[ -s "${SIM}/gateway" ]] && echo "default via $(cat "${SIM}/gateway") dev eth0 proto dhcp src 127.0.0.1 metric 100"; exit 0'
# netbird status --json: $SIM/netbird-dung = daemon không chạy (bản thật in lỗi, thoát 1); $SIM/nb-ssh = NetBird SSH server đang bật
gia netbird '[[ "$1 $2" == "status --json" ]] || exit 2
[[ ! -e "${SIM}/netbird-dung" ]] || { echo "Error: failed to connect to daemon" >&2; exit 1; }
b=false; [[ ! -e "${SIM}/nb-ssh" ]] || b=true
d=Connected; [[ ! -e "${SIM}/nb-can-dang-nhap" ]] || d=NeedsLogin
printf "{\"netbirdIp\":\"100.92.1.5/16\",\"daemonStatus\":\"%s\",\"management\":{\"connected\":true},\"sshServer\":{\"enabled\":%s},\"peers\":{\"details\":[]}}\n" "${d}" "${b}"'
# ss -ltn: $SIM/cong-22022 = có tiến trình đang lắng nghe cổng 22022 (NetBird SSH)
gia ss 'echo "State  Recv-Q Send-Q Local Address:Port Peer Address:Port"; echo "LISTEN 0 128 0.0.0.0:445 0.0.0.0:*"
[[ ! -e "${SIM}/cong-22022" ]] || echo "LISTEN 0 4096 100.92.1.5:22022 0.0.0.0:*"'
# df -P <thư mục>: $SIM/df-<tên> chứa % đã dùng (mặc định 40)
gia df 'd="${!#}"; k="${d//\//_}"; p=40; [[ ! -s "${SIM}/df${k}" ]] || p="$(cat "${SIM}/df${k}")"
echo "Filesystem 1024-blocks Used Available Capacity Mounted on"; echo "/dev/sda1 100000000 $((p * 1000000)) $(((100 - p) * 1000000)) ${p}% ${d}"'
gia systemctl 'u="${!#}"; [[ ! -e "${SIM}/dung-${u}" ]] || exit 3; [[ "$*" == *--quiet* ]] || echo active'
gia mountpoint '[[ ! -e "${SIM}/o-sao-luu-chua-gan" ]]'
gia runuser 'while [[ $# -gt 0 && "$1" != -- ]]; do shift; done; shift; [[ ! -e "${SIM}/chung-khong-ghi" ]] || exit 1; exec "$@"'
gia restic '[[ -s "${RESTIC_PASSWORD_FILE:-}" && "${RESTIC_REPOSITORY:-}" == */restic-box ]] || { echo "Fatal: thiếu mật khẩu/kho" >&2; exit 1; }
[[ ! -e "${SIM}/restic-chua-tao" ]] || { echo "Fatal: unable to open config file: no such file" >&2; exit 10; }
cat "${SIM}/restic-snapshots"'
# docker: $SIM/docker-tat = dịch vụ docker ngừng; $SIM/ct-<tên> = "<Status> [<Health>]" (mặc định running); $SIM/ct-<tên>-mat = không có container
# docker exec onebee-ai-rag python3 ... kiem-ollama → in "<mã HTTP> <giây>" từ $SIM/ai (mặc định "200 1.2"); ghi lại tham số
gia docker '[[ ! -e "${SIM}/docker-tat" ]] || { echo "Cannot connect to the Docker daemon" >&2; exit 1; }
case "$1" in
  info) echo ok ;;
  inspect) shift; echo "[" ; sep=""; rc=0
    for c in "$@"; do
      [[ ! -e "${SIM}/ct-${c}-mat" ]] || { echo "Error: No such object: ${c}" >&2; rc=1; continue; }
      read -r st he <<<"$(cat "${SIM}/ct-${c}" 2>/dev/null || echo running)"
      h=""; [[ -z "${he:-}" ]] || h=",\"Health\":{\"Status\":\"${he}\"}"
      printf "%s{\"Name\":\"/%s\",\"State\":{\"Status\":\"%s\"%s}}\n" "${sep}" "${c}" "${st}" "${h}"; sep=","
    done; echo "]"; exit "${rc}" ;;
  exec) printf "%s\n" "$*" >>"${SIM}/docker-exec.log"
    st="$(cat "${SIM}/ct-$2" 2>/dev/null || echo running)"
    [[ "${st}" == running* && ! -e "${SIM}/ct-$2-mat" ]] || { echo "Error response from daemon: container $2 is not running" >&2; exit 1; }
    # PostgreSQL: $SIM/pg-hong = không nhận kết nối; PostgREST (hỏi /ready qua cầu nối): $SIM/postgrest-hong = không trả lời
    [[ "$2 $3" != "onebee-postgres pg_isready" ]] || { [[ ! -e "${SIM}/pg-hong" ]] || { echo "127.0.0.1:5432 - no response"; exit 2; }; exit 0; }
    [[ "$2" != onebee-cau-noi ]] || { [[ "$*" == *"http://postgrest:3001/ready"* && ! -e "${SIM}/postgrest-hong" ]] || exit 1; exit 0; }
    read -r ma giay <<<"$(cat "${SIM}/ai" 2>/dev/null || echo "200 1.2")"
    printf "%s %s" "${ma}" "${giay}"; [[ "${ma}" != 000 ]] || exit 28 ;;
  *) exit 0 ;;
esac'
export SIM PATH="${T}/bin:${PATH}" ONEBEE_PROC="${T}/proc" NO_COLOR=1

# ---- Trạng thái "mọi thứ khỏe" ----
moi_thu_khoe() {
  rm -rf "${SIM}"; mkdir -p "${SIM}"
  rm -f "${T}/bin/tailscale"; rm -f "${T}"/tu-xa/*
  echo 192.168.1.1 >"${SIM}/gateway"
  echo 0.4 >"${SIM}/ping-192.168.1.1"; echo 12.0 >"${SIM}/ping-1.1.1.1"; echo 15.0 >"${SIM}/ping-8.8.8.8"
  printf 'MemTotal:       16000000 kB\nMemFree:         4000000 kB\nMemAvailable:    8000000 kB\n' >"${T}/proc/meminfo"
  echo "0.50 0.40 0.30 1/200 12345" >"${T}/proc/loadavg"
  ban_sao_luu 2
  mkdir -p "${T}/data/postgres-ket-xuat"; echo "kết xuất" >"${T}/data/postgres-ket-xuat/onebee.dump"   # kết xuất CSDL vừa làm
  mkdir -p "${T}/data/seaweedfs" "${T}/data/kho-tep" "${T}/data/clamav"
  touch -d '1 hour ago' "${T}/data/clamav/daily.cvd"   # chữ ký ClamAV vừa cập nhật
  rm -rf "${T}/secrets/ca"; "${T}/lib/onebee-ca.sh" "${T}/secrets/ca" kiem-thu 127.0.0.1 >/dev/null 2>&1
  rm -f "${T}/secrets/https-da-bat" "${T}/secrets/sso-tam-tat"
}
# Bản sao lưu Box mới nhất cách đây $1 giờ (rỗng = kho chưa có bản nào)
ban_sao_luu() {
  if [[ -z "${1:-}" ]]; then echo "[]" >"${SIM}/restic-snapshots"; return; fi
  python3 -c 'import datetime, json, sys
t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=float(sys.argv[1]))
cu = t - datetime.timedelta(days=3)
print(json.dumps([{"time": cu.isoformat().replace("+00:00", "Z"), "tags": ["onebee-box", "chung"]},
                  {"time": t.strftime("%Y-%m-%dT%H:%M:%S.123456789+00:00"), "tags": ["onebee-box", "csdl"]}]))' "$1" >"${SIM}/restic-snapshots"
}

# Chạy lệnh, lưu stdout + mã thoát
chay() { OUT="$(bash "${T}/bin/onebee-box" chan-doan "$@" 2>"${T}/stderr")"; RC=$?; }
# trang_thai <hạng mục> <mã mục> → ok | canh_bao | loi | (không có)
trang_thai() {
  python3 -c 'import json, sys
d = json.loads(sys.argv[1])
for h in d["hang_muc"]:
    if h["ma"] == sys.argv[2]:
        for m in h["muc"]:
            if m["ma"] == sys.argv[3]:
                print(m["trang_thai"]); sys.exit()
print("khong-co")' "${OUT}" "$1" "$2" 2>/dev/null || echo "json-hong"
}
# Các mục KHÔNG ok, dạng "hạng_mục/mã=trạng_thái" cách nhau dấu cách
khong_ok() {
  python3 -c 'import json, sys
d = json.loads(sys.argv[1])
print(" ".join(h["ma"] + "/" + m["ma"] + "=" + m["trang_thai"] for h in d["hang_muc"] for m in h["muc"] if m["trang_thai"] != "ok"))' "${OUT}" 2>/dev/null || echo "json-hong"
}
# kich_ban <mô tả> <mã thoát mong đợi> <danh sách mục không ok mong đợi> — chạy --json sau khi đã đặt trạng thái giả
kich_ban() {
  local mo_ta="$1" rc_mong="$2" mong="$3" thuc
  chay --json
  thuc="$(khong_ok)"
  if [[ "${RC}" == "${rc_mong}" && "${thuc}" == "${mong}" ]]; then pass "${mo_ta}"
  else fail "${mo_ta} — mã thoát ${RC} (mong ${rc_mong}); mục không OK: '${thuc}' (mong '${mong}')"; sed 's/^/      /' "${T}/stderr" | head -5; fi
}

# ===== 1. Mọi dịch vụ sống =====
moi_thu_khoe
chay --json
if python3 -c 'import json, sys
d = json.loads(sys.argv[1])
assert [h["ma"] for h in d["hang_muc"]] == ["mang", "tai_nguyen", "docker", "ai", "samba", "kho_tep", "sao_luu", "ssl"], d["hang_muc"]   # 8 hạng mục
assert d["ket_luan"] == "ok" and d["dem"]["loi"] == 0 and d["dem"]["canh_bao"] == 0 and d["dem"]["ok"] >= 17, d["dem"]
for h in d["hang_muc"]:
    assert h["ten"] and h["trang_thai"] == "ok" and h["muc"], h
    for m in h["muc"]:
        assert set(m) == {"ma", "ten", "trang_thai", "chi_tiet", "goi_y"} and m["ten"] and m["chi_tiet"], m
assert d["thoi_diem"][:2] == "20"' "${OUT}" 2>"${T}/py-loi"; then pass "Mọi dịch vụ sống: JSON đủ 8 hạng mục, toàn OK"
else fail "Mọi dịch vụ sống: JSON sai — $(tail -1 "${T}/py-loi")"; echo "${OUT}" | head -c 600; echo; fi
if [[ "${RC}" == 0 ]]; then pass "Mọi dịch vụ sống: mã thoát 0"; else fail "Mọi dịch vụ sống: mã thoát ${RC} (mong 0)"; fi
[[ "$(khong_ok)" == "" ]] || fail "Mọi dịch vụ sống: có mục không OK: $(khong_ok)"
for c in onebee-portal onebee-ollama onebee-ai-rag onebee-quy-trinh onebee-uptime-kuma onebee-rest-server onebee-authelia onebee-cau-noi \
         onebee-postgres onebee-postgrest onebee-seaweedfs onebee-kho-tep postgres_ket_noi postgrest_tra_loi; do
  [[ "$(trang_thai docker "${c}")" == ok ]] || fail "Thiếu mục ${c} trong hạng mục Docker"
done
[[ "$(trang_thai kho_tep chu_ky_clamav)" == ok ]] || fail "Thiếu mục chữ ký ClamAV trong hạng mục Kho tệp"
[[ "$(trang_thai kho_tep thu_muc)" == ok ]] || fail "Thiếu mục thư mục kho tệp trong hạng mục Kho tệp"
[[ "$(trang_thai sao_luu ket_xuat_csdl)" == ok ]] || fail "Thiếu mục kết xuất CSDL trong hạng mục Sao lưu"
if grep -q 'onebee-postgres pg_isready -q -h 127.0.0.1 -U postgres -d onebee' "${SIM}/docker-exec.log" \
   && grep -q 'onebee-cau-noi python3 -I -c .*http://postgrest:3001/ready' "${SIM}/docker-exec.log"; then
  pass "Thử CSDL: pg_isready qua TCP trong onebee-postgres; PostgREST hỏi /ready (cổng quản trị) từ cầu nối danh tính"
else fail "Thử CSDL/PostgREST không gọi đúng: $(grep -E 'postgres|cau-noi' "${SIM}/docker-exec.log")"; fi
if grep -q 'onebee-ai-rag python3 -I /app/onebee-ai-rag.py kiem-ollama' "${SIM}/docker-exec.log"; then pass "Thử AI: gọi dịch vụ Trợ lý AI, dịch vụ hỏi Ollama cổng 11434 bằng model trong group_vars"; else fail "Thử AI không gọi đúng dịch vụ: $(cat "${SIM}/docker-exec.log" 2>/dev/null)"; fi

chay
if [[ "${RC}" == 0 ]] && grep -q '\[OK\]' <<<"${OUT}" && ! grep -q 'LỖI\|CẢNH BÁO' <<<"${OUT}" \
   && grep -q '^KẾT LUẬN' <<<"${OUT}" && [[ "$(grep -c '^[1-8]\. ' <<<"${OUT}")" == 8 ]]; then pass "Bảng chữ: 8 hạng mục, [OK], có kết luận"
else fail "Bảng chữ sai (mã ${RC}):"; echo "${OUT}"; fi
if grep -q $'\e\[' <<<"${OUT}"; then fail "Có mã màu khi không phải terminal / NO_COLOR"; else pass "Không in mã màu khi ra file / NO_COLOR"; fi

# ===== 2. Tắt đúng 1 dịch vụ → báo đúng chỗ =====
moi_thu_khoe; echo "exited" >"${SIM}/ct-onebee-quy-trinh"
kich_ban "Tắt động cơ quy trình (Node-RED) → chỉ container quy-trinh LỖI, mã thoát 2" 2 "docker/onebee-quy-trinh=loi"
chay
if grep -q '\[LỖI\].*onebee-quy-trinh' <<<"${OUT}" && grep -q 'docker compose' <<<"${OUT}" && grep -q '^KẾT LUẬN.*1 lỗi' <<<"${OUT}"; then pass "Bảng chữ: dòng [LỖI] động cơ quy trình kèm gợi ý chạy lại, kết luận nêu 1 lỗi"; else fail "Bảng chữ khi tắt động cơ quy trình thiếu [LỖI]/gợi ý/kết luận"; echo "${OUT}"; fi

moi_thu_khoe; echo "exited" >"${SIM}/ct-onebee-ai-rag"
kich_ban "Tắt dịch vụ Trợ lý AI → container LỖI và không thử được AI (LỖI)" 2 "docker/onebee-ai-rag=loi ai/ollama=loi"
moi_thu_khoe; echo "running unhealthy" >"${SIM}/ct-onebee-ollama"
kich_ban "Container Ollama unhealthy → LỖI" 2 "docker/onebee-ollama=loi"
moi_thu_khoe; echo "running starting" >"${SIM}/ct-onebee-rest-server"
kich_ban "Container đang khởi động (health starting) → CẢNH BÁO, mã thoát 1" 1 "docker/onebee-rest-server=canh_bao"
moi_thu_khoe; : >"${SIM}/ct-onebee-portal-mat"
kich_ban "Mất container portal → LỖI" 2 "docker/onebee-portal=loi"
moi_thu_khoe; : >"${SIM}/docker-tat"
chay --json
if [[ "${RC}" == 2 && "$(trang_thai docker docker)" == loi && "$(trang_thai ai ollama)" == loi ]]; then pass "Dịch vụ Docker ngừng → Docker LỖI, AI LỖI, lệnh vẫn chạy hết các hạng mục"; else fail "Docker ngừng: mã ${RC}, docker=$(trang_thai docker docker), ai=$(trang_thai ai ollama)"; fi
[[ "$(trang_thai samba smbd)" == ok && "$(trang_thai sao_luu ban_moi_nhat)" == ok ]] || fail "Docker ngừng làm hỏng kết quả các hạng mục khác"

# ===== Dữ liệu cấu trúc =====
moi_thu_khoe; : >"${SIM}/pg-hong"
kich_ban "PostgreSQL không nhận kết nối → LỖI" 2 "docker/postgres_ket_noi=loi"
chay; if grep -q 'docker logs --tail 50 onebee-postgres' <<<"${OUT}"; then pass "Gợi ý xem nhật ký onebee-postgres"; else fail "Thiếu gợi ý nhật ký onebee-postgres"; fi
moi_thu_khoe; : >"${SIM}/postgrest-hong"
kich_ban "PostgREST không trả lời /ready → LỖI" 2 "docker/postgrest_tra_loi=loi"
moi_thu_khoe; echo "exited" >"${SIM}/ct-onebee-postgres"; : >"${SIM}/pg-hong"; : >"${SIM}/postgrest-hong"
kich_ban "Container PostgreSQL dừng → container, kết nối CSDL, PostgREST đều LỖI" 2 "docker/onebee-postgres=loi docker/postgres_ket_noi=loi docker/postgrest_tra_loi=loi"
moi_thu_khoe; touch -d '50 hours ago' "${T}/data/postgres-ket-xuat/onebee.dump"
kich_ban "Kết xuất CSDL gần nhất cách 50 giờ (> 48 giờ) → CẢNH BÁO" 1 "sao_luu/ket_xuat_csdl=canh_bao"
moi_thu_khoe; touch -d '47 hours ago' "${T}/data/postgres-ket-xuat/onebee.dump"
kich_ban "Kết xuất CSDL cách 47 giờ → vẫn OK" 0 ""
moi_thu_khoe; rm -f "${T}/data/postgres-ket-xuat/onebee.dump"
kich_ban "Chưa có tệp kết xuất CSDL → CẢNH BÁO" 1 "sao_luu/ket_xuat_csdl=canh_bao"
chay; if grep -q 'onebee-box sao-luu' <<<"${OUT}"; then pass "Gợi ý sao lưu ngay khi thiếu kết xuất"; else fail "Thiếu gợi ý sao-luu khi thiếu kết xuất"; fi

# ===== Kho tệp =====
moi_thu_khoe; rm -f "${T}/data/clamav"/*.cvd
kich_ban "Chưa có chữ ký ClamAV → LỖI" 2 "kho_tep/chu_ky_clamav=loi"
chay; if grep -q 'cap-nhat-chu-ky-clamav' <<<"${OUT}"; then pass "Gợi ý nộp chữ ký ClamAV ngoại tuyến"; else fail "Thiếu gợi ý cap-nhat-chu-ky-clamav"; fi
moi_thu_khoe; touch -d '10 days ago' "${T}/data/clamav/daily.cvd"
kich_ban "Chữ ký ClamAV cũ 10 ngày → CẢNH BÁO" 1 "kho_tep/chu_ky_clamav=canh_bao"
moi_thu_khoe; rm -rf "${T}/data/kho-tep"
kich_ban "Thiếu thư mục kho tệp → LỖI" 2 "kho_tep/thu_muc=loi"

# ===== Mạng =====
moi_thu_khoe; rm -f "${SIM}/ping-192.168.1.1"
kich_ban "Router không trả lời → mạng LỖI" 2 "mang/gateway=loi"
moi_thu_khoe; echo 9.5 >"${SIM}/ping-192.168.1.1"
kich_ban "Router trả lời chậm (≥ 5 ms) → CẢNH BÁO" 1 "mang/gateway=canh_bao"
moi_thu_khoe; : >"${SIM}/gateway"
kich_ban "Không có gateway (chưa có đường ra mạng) → LỖI" 2 "mang/gateway=loi"
moi_thu_khoe; rm -f "${SIM}/ping-1.1.1.1"
kich_ban "Chỉ 1 trong 2 DNS công cộng trả lời → Internet vẫn OK" 0 ""
rm -f "${SIM}/ping-8.8.8.8"
kich_ban "Không ping được 1.1.1.1 lẫn 8.8.8.8 → Internet CẢNH BÁO (Box vẫn phục vụ LAN)" 1 "mang/internet=canh_bao"
moi_thu_khoe; : >"${SIM}/netbird-dung"
kich_ban "Đã cài NetBird nhưng chưa nối → CẢNH BÁO" 1 "mang/netbird=canh_bao"
moi_thu_khoe; : >"${SIM}/nb-can-dang-nhap"
kich_ban "NetBird daemon chạy nhưng cần đăng nhập (daemonStatus NeedsLogin) → CẢNH BÁO" 1 "mang/netbird=canh_bao"
moi_thu_khoe; mv "${T}/bin/netbird" "${T}/bin/netbird.tat"
kich_ban "Chưa cài NetBird → không dùng, vẫn OK" 0 ""
mv "${T}/bin/netbird.tat" "${T}/bin/netbird"
moi_thu_khoe; gia tailscale 'exit 0'
kich_ban "Tailscale cũ còn trên Box → CẢNH BÁO" 1 "mang/tailscale_cu=canh_bao"
chay; if grep -q 'sudo onebee-box don-tailscale' <<<"${OUT}"; then pass "Gợi ý gỡ Tailscale cũ bằng don-tailscale"; else fail "Thiếu gợi ý don-tailscale"; fi
moi_thu_khoe; gia tailscaled 'exit 0'
kich_ban "Chỉ còn tailscaled cũ (không còn lệnh tailscale) → vẫn CẢNH BÁO" 1 "mang/tailscale_cu=canh_bao"
rm -f "${T}/bin/tailscaled"

# ===== Máy công tác (ADR 0008): lượt duyệt từ xa =====
# luot <tên> <ip> <het_han|0> <duyet_luc> — đặt đúng MỘT lượt duyệt (xoá lượt cũ)
luot() { rm -f "${T}"/tu-xa/*; printf 'IP=%s\nHET_HAN=%s\nDUYET_LUC=%s\nNGUOI_DUYET=kiem-thu\n' "$2" "$3" "$4" >"${T}/tu-xa/$1"; }

moi_thu_khoe; luot ketoan-01 100.64.0.7 0 "$(( $(date +%s) - 31 * 86400 ))"
kich_ban "Lượt duyệt không hạn đã mở quá 30 ngày → CẢNH BÁO" 1 "mang/tu_xa_khong_han=canh_bao"
chay; if grep -q 'thu-hoi-tu-xa ketoan-01' <<<"${OUT}"; then pass "Gợi ý thu hồi kèm tên máy"; else fail "Thiếu gợi ý thu-hoi-tu-xa"; fi

moi_thu_khoe; luot ketoan-01 100.64.0.7 0 "$(date +%s)"; : >"${SIM}/netbird-dung"
kich_ban "Còn lượt duyệt nhưng NetBird chưa nối → CẢNH BÁO" 1 "mang/netbird=canh_bao mang/tu_xa_netbird=canh_bao"

moi_thu_khoe; luot ketoan-01 100.64.0.7 0 "$(date +%s)"; : >"${SIM}/nb-ssh"
kich_ban "NetBird SSH server đang bật trong khi còn lượt duyệt → CẢNH BÁO" 1 "mang/tu_xa_ssh=canh_bao"

moi_thu_khoe; luot ketoan-01 100.64.0.7 0 "$(date +%s)"; : >"${SIM}/cong-22022"
kich_ban "Cổng 22022 đang lắng nghe (NetBird SSH) trong khi còn lượt duyệt → CẢNH BÁO" 1 "mang/tu_xa_ssh=canh_bao"

moi_thu_khoe; : >"${SIM}/nb-ssh"; : >"${SIM}/cong-22022"
kich_ban "NetBird SSH bật nhưng không có máy công tác nào → không cảnh báo" 0 ""

moi_thu_khoe; luot ketoan-01 100.64.0.7 "$(( $(date +%s) + 10 * 3600 ))" "$(date +%s)"
chay
if [[ "${RC}" == 0 ]] && grep -q 'sắp hết hạn trong 24 giờ' <<<"${OUT}"; then
  pass "Lượt sắp hết hạn trong 24 giờ được nêu trong mục máy công tác"
else fail "Lượt sắp hết hạn trong 24 giờ không được nêu (mã ${RC})"; fi

# ===== Tài nguyên =====
moi_thu_khoe; echo 85 >"${SIM}/df_"
kich_ban "Ổ hệ thống 85% → CẢNH BÁO" 1 "tai_nguyen/o_dia_he_thong=canh_bao"
moi_thu_khoe; echo 95 >"${SIM}/df${T//\//_}_data"
kich_ban "Ổ dữ liệu 95% → LỖI (cả nơi lưu sao lưu: kho nằm trong ổ dữ liệu, sao lưu đêm dừng)" 2 "tai_nguyen/o_dia_du_lieu=loi sao_luu/o_sao_luu=loi"
moi_thu_khoe; echo 80 >"${SIM}/df_"
kich_ban "Ổ đúng 80% → vẫn OK (ngưỡng là > 80%)" 0 ""
moi_thu_khoe; printf 'MemTotal:        8000000 kB\nMemAvailable:    1200000 kB\n' >"${T}/proc/meminfo"
kich_ban "RAM trống 1,2 GB (< 1,5 GB) → CẢNH BÁO" 1 "tai_nguyen/ram=canh_bao"
moi_thu_khoe; echo "$(( $(nproc) * 3 )).00 1.0 1.0 1/200 1" >"${T}/proc/loadavg"
kich_ban "Tải CPU vượt số nhân → CẢNH BÁO" 1 "tai_nguyen/cpu=canh_bao"

# ===== Trợ lý AI =====
moi_thu_khoe; echo "200 8.4" >"${SIM}/ai"
kich_ban "AI trả lời sau 8,4 giây (> 5 giây) → CẢNH BÁO chậm" 1 "ai/ollama=canh_bao"
moi_thu_khoe; echo "404 0.1" >"${SIM}/ai"
kich_ban "Model chưa tải (Ollama 404) → LỖI" 2 "ai/ollama=loi"
chay; if grep -q 'ollama pull gemma4:e2b-it-qat' <<<"${OUT}"; then pass "Gợi ý tải lại đúng model"; else fail "Thiếu gợi ý 'ollama pull <model>'"; fi
moi_thu_khoe; echo "000 120" >"${SIM}/ai"
kich_ban "Ollama không trả lời (hết giờ) → LỖI" 2 "ai/ollama=loi"

# ===== Samba =====
moi_thu_khoe; : >"${SIM}/dung-smbd"
kich_ban "smbd ngừng → LỖI" 2 "samba/smbd=loi"
moi_thu_khoe; : >"${SIM}/chung-khong-ghi"
kich_ban "Tài khoản thư mục chung không ghi được → LỖI" 2 "samba/ghi_thu_muc_chung=loi"
moi_thu_khoe; chay --json
if [[ -z "$(find "${T}/data/chung" -mindepth 1 -print -quit)" ]]; then pass "Thử ghi thư mục chung không để lại file"; else fail "Thử ghi để lại file trong thư mục chung"; fi

# ===== Sao lưu =====
moi_thu_khoe; ban_sao_luu 30
kich_ban "Bản sao lưu mới nhất cách 30 giờ (> 26 giờ) → CẢNH BÁO" 1 "sao_luu/ban_moi_nhat=canh_bao"
moi_thu_khoe; ban_sao_luu ""
kich_ban "Kho chưa có bản sao lưu nào → LỖI" 2 "sao_luu/ban_moi_nhat=loi"
moi_thu_khoe; : >"${SIM}/restic-chua-tao"
kich_ban "Chưa tạo kho sao lưu → LỖI" 2 "sao_luu/ban_moi_nhat=loi"
chay; if grep -q 'onebee-box khoi-tao' <<<"${OUT}"; then pass "Gợi ý chạy khoi-tao khi chưa có kho"; else fail "Thiếu gợi ý khoi-tao"; fi
moi_thu_khoe; : >"${SIM}/o-sao-luu-chua-gan"
kich_ban "Mặc định (kho trong ổ dữ liệu Box): không cần gắn ổ → OK" 0 ""
chay; if grep -q "${T}/data/sao-luu/restic-box" <<<"${OUT}"; then pass "Chẩn đoán nêu nơi lưu là ổ dữ liệu Box"; else fail "Chẩn đoán không nêu nơi lưu trong ổ Box"; fi
# Phương án phụ: ổ ngoài (onebee_box_backup_o_ngoai: true) — bật tạm trong lệnh đã dựng
cp "${T}/lib/common.sh" "${T}/common.sh.goc"
sed -i.bak -E "s#^BACKUP_O_NGOAI=.*#BACKUP_O_NGOAI=\"true\"#; s#^BACKUP_REPO=.*#BACKUP_REPO=\"${T}/mnt/onebee-sao-luu/restic-box\"#" "${T}/lib/common.sh"
moi_thu_khoe
kich_ban "Ổ ngoài đã gắn → OK" 0 ""
moi_thu_khoe; : >"${SIM}/o-sao-luu-chua-gan"
kich_ban "Ổ ngoài chưa gắn → LỖI (không đọc kho); kết xuất CSDL trên ổ dữ liệu vẫn kiểm" 2 "sao_luu/o_sao_luu=loi sao_luu/ban_moi_nhat=loi"
cp "${T}/common.sh.goc" "${T}/lib/common.sh"

# ===== Chứng chỉ =====
# CA trung gian còn 10 ngày (ký lại bằng khóa CA gốc thật, giữ nguyên khóa trung gian)
moi_thu_khoe
openssl x509 -in "${T}/secrets/ca/inter.crt" -x509toreq -signkey "${T}/secrets/ca/inter.key" -out "${T}/inter.csr" 2>/dev/null
printf 'basicConstraints=critical,CA:TRUE,pathlen:0\nkeyUsage=critical,keyCertSign,cRLSign\n' >"${T}/inter.ext"
openssl x509 -req -in "${T}/inter.csr" -CA "${T}/secrets/ca/root.crt" -CAkey "${T}/secrets/ca/root.key" -CAcreateserial \
  -days 10 -extfile "${T}/inter.ext" -out "${T}/secrets/ca/inter.crt" 2>/dev/null
kich_ban "CA trung gian còn 10 ngày (< 15) → CẢNH BÁO" 1 "ssl/ca_trung_gian=canh_bao"
chay; if grep -q 'onebee-box gia-han-ca' <<<"${OUT}"; then pass "Gợi ý gia hạn CA"; else fail "Thiếu gợi ý gia-han-ca"; fi
moi_thu_khoe; rm -f "${T}/secrets/ca/root.crt"
kich_ban "Mất chứng chỉ CA gốc → LỖI" 2 "ssl/ca_goc=loi"
moi_thu_khoe; : >"${T}/secrets/sso-tam-tat"
kich_ban "Đăng nhập một lần đang tạm tắt (tat-sso-tam) → CẢNH BÁO" 1 "ssl/sso=canh_bao"
chay; if grep -q 'onebee-box bat-sso-lai' <<<"${OUT}"; then pass "Gợi ý bat-sso-lai"; else fail "Thiếu gợi ý bat-sso-lai"; fi
moi_thu_khoe; echo "exited" >"${SIM}/ct-onebee-authelia"
kich_ban "Dịch vụ định danh dừng → chỉ container authelia LỖI" 2 "docker/onebee-authelia=loi"

# HTTPS đang bật: đọc chứng chỉ thật đang phục vụ ở cổng 443 (cần quyền root để mở cổng 443)
if [[ ${EUID} -eq 0 ]] && command -v openssl >/dev/null; then
  moi_thu_khoe; : >"${T}/secrets/https-da-bat"
  # CA thử riêng + khóa lá; chứng chỉ lá có thời điểm bắt đầu trong QUÁ KHỨ phải ký bằng "openssl ca -startdate/-enddate"
  # (OpenSSL 3.0 của Ubuntu 24.04 chưa có -not_before cho "req -x509")
  mkdir -p "${T}/la-ca"; : >"${T}/la-ca/index.txt"; echo 01 >"${T}/la-ca/serial"
  printf '[ca]\ndefault_ca=ca_thu\n[ca_thu]\ndatabase=%s/la-ca/index.txt\nnew_certs_dir=%s/la-ca\nserial=%s/la-ca/serial\ndefault_md=sha256\npolicy=chinh_sach\nunique_subject=no\n[chinh_sach]\ncommonName=supplied\n' \
    "${T}" "${T}" "${T}" >"${T}/la-ca/ca.cnf"
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -keyout "${T}/la-ca/ca.key" -out "${T}/la-ca/ca.crt" -days 30 -subj /CN=CA-thu 2>/dev/null
  openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -keyout "${T}/la.key" -out "${T}/la.csr" -subj /CN=127.0.0.1 2>/dev/null
  # chung_chi_la <bắt đầu> <kết thúc> — hai đối số dạng "date -d" (ví dụ "1 hour ago", "11 hours")
  chung_chi_la() {
    rm -f "${T}/la.crt"
    openssl ca -batch -config "${T}/la-ca/ca.cnf" -cert "${T}/la-ca/ca.crt" -keyfile "${T}/la-ca/ca.key" -in "${T}/la.csr" -out "${T}/la.crt" -notext \
      -startdate "$(date -u -d "$1" +%Y%m%d%H%M%SZ)" -enddate "$(date -u -d "$2" +%Y%m%d%H%M%SZ)" >/dev/null 2>&1
  }
  # phuc_vu_443 — mở cổng 443 trả chứng chỉ lá hiện tại (-naccept dư để đủ cho một lần chẩn đoán)
  phuc_vu_443() {
    openssl s_server -accept 443 -cert "${T}/la.crt" -key "${T}/la.key" -quiet -naccept 5 >/dev/null 2>&1 &
    srv=$!
    sleep 1
  }
  dung_443() { kill "${srv}" 2>/dev/null; wait "${srv}" 2>/dev/null; }

  # Lá 12 giờ của Caddy (tls internal): cấp cách đây 1 giờ, còn 11 giờ, Caddy tự gia hạn → OK, báo bằng giờ
  chung_chi_la "1 hour ago" "11 hours" && phuc_vu_443
  kich_ban "HTTPS bật, lá 12 giờ cấp cách đây 1 giờ (còn 11 giờ) → OK" 0 ""
  chay; if grep -q 'Chứng chỉ HTTPS (cổng 443): Còn 11 giờ (Caddy tự gia hạn)' <<<"${OUT}"; then pass "Lá 12 giờ: báo 'Còn 11 giờ (Caddy tự gia hạn)', không báo ngày"
  else fail "Lá 12 giờ: dòng chứng chỉ không báo giờ: $(grep 'cổng 443' <<<"${OUT}")"; fi
  dung_443
  # Lá 12 giờ cấp cách đây 10 giờ: còn 2 giờ < T/3 = 4 giờ → Caddy đáng lẽ đã gia hạn, gia hạn đang hỏng → CẢNH BÁO
  chung_chi_la "10 hours ago" "2 hours" && phuc_vu_443
  kich_ban "HTTPS bật, lá 12 giờ cấp cách đây 10 giờ (còn 2 giờ < T/3) → CẢNH BÁO" 1 "ssl/https=canh_bao"
  chay; if grep -q 'docker restart onebee-portal' <<<"${OUT}"; then pass "Lá sắp hết hạn: giữ gợi ý khởi động lại cổng web"; else fail "Lá sắp hết hạn: thiếu gợi ý khởi động lại cổng web"; fi
  dung_443
  # Lá sống dài 90 ngày còn 7 ngày: dưới min(15 ngày, T/3 = 30 ngày) → CẢNH BÁO
  chung_chi_la "83 days ago" "7 days" && phuc_vu_443
  kich_ban "HTTPS bật, lá 90 ngày còn 7 ngày (< 15 ngày) → CẢNH BÁO" 1 "ssl/https=canh_bao"
  dung_443
  # Lá 90 ngày còn 60 ngày: đủ xa → OK, báo bằng ngày
  chung_chi_la "30 days ago" "60 days 1 hour" && phuc_vu_443
  kich_ban "HTTPS bật, lá 90 ngày còn 60 ngày → OK" 0 ""
  chay; if grep -q 'Chứng chỉ HTTPS (cổng 443): Còn 60 ngày' <<<"${OUT}"; then pass "Lá sống dài: báo 'Còn 60 ngày'"
  else fail "Lá sống dài: dòng chứng chỉ không báo ngày: $(grep 'cổng 443' <<<"${OUT}")"; fi
  dung_443
  kich_ban "HTTPS bật nhưng cổng 443 không trả chứng chỉ → LỖI" 2 "ssl/https=loi"
else
  echo "BỎ QUA  Chứng chỉ HTTPS cổng 443 (cần chạy bằng root)"
fi

# ===== Cách gọi =====
moi_thu_khoe
OUT="$(bash "${T}/bin/onebee-box" chan-doan --sai 2>&1)"; RC=$?
if [[ "${RC}" != 0 ]] && grep -q 'chan-doan \[--json\]' <<<"${OUT}"; then pass "Tham số lạ → báo cách dùng"; else fail "Tham số lạ không báo cách dùng (mã ${RC})"; fi
OUT="$(bash "${T}/bin/onebee-box" 2>&1)"
if grep -q 'chan-doan' <<<"${OUT}"; then pass "Trợ giúp onebee-box có lệnh chan-doan"; else fail "Trợ giúp onebee-box thiếu chan-doan"; fi

echo "---"
echo "Kết quả: ${fails} mục không đạt"
exit $((fails > 0))
