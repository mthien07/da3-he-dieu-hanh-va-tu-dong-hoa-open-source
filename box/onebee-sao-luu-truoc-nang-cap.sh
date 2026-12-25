#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
# Sao lưu Box rồi gắn thẻ truoc-nang-cap TRƯỚC khi bộ cài đổi bất cứ gì — onebee-box-install.sh gọi, không cần chạy tay.
# Dùng lệnh onebee-box ĐANG cài trên Box (bản cũ, khớp với dữ liệu đang có), không dùng mã của bản sắp cài.
# Không sao lưu được thì thoát khác 0 để bộ cài dừng. Bỏ qua có chủ ý: sudo ONEBEE_BO_QUA_SAO_LUU=1 ./onebee-box-install.sh
set -euo pipefail
export LC_ALL=C.UTF-8

GOC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LIB=/usr/local/lib/onebee-box
LENH=/usr/local/sbin/onebee-box
TRANG_THAI=/var/lib/onebee-box
DAU_VAN_TAY="${TRANG_THAI}/truoc-nang-cap"        # vân tay bộ cài đã sao lưu trước khi áp dụng (chạy lại cùng bản thì không sao lưu nữa)
DAU_DO_DANG="${TRANG_THAI}/ap-dung-do-dang"       # việc đang áp dụng; onebee-box-install.sh xóa khi cài xong → còn dấu = lần trước hỏng giữa chừng
THE='truoc-nang-cap'
GIU_LAN=3                                         # số lần nâng cấp gần nhất còn giữ thẻ

log() { printf '[OneBee Box] %s\n' "$*"; }
canh_bao() { printf '[OneBee Box] CẢNH BÁO: %s\n' "$*" >&2; }
die() {
  printf '[OneBee Box] LỖI: %s\n' "$*" >&2
  printf '[OneBee Box] Lần chạy này chưa đổi gì trên Box. Sửa lỗi rồi chạy lại bộ cài. Chấp nhận nâng cấp KHÔNG có bản sao lưu: sudo ONEBEE_BO_QUA_SAO_LUU=1 ./onebee-box-install.sh\n' >&2
  exit 1
}

# Vân tay mọi tệp quyết định kết quả cài (đường dẫn + nội dung). Bộ cài Box lấy cả vai trò trong desktop/ansible
van_tay() {
  (
    cd "${GOC}"
    export LC_ALL=C
    find -P box desktop/ansible -type f ! -path '*/__pycache__/*' ! -name '*.retry' -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -d' ' -f1
  )
}

ghi_van_tay() {
  install -d -m 0755 "${TRANG_THAI}"
  (umask 077; printf '%s\n' "${VAN_TAY}" >"${DAU_VAN_TAY}.moi")
  mv -f "${DAU_VAN_TAY}.moi" "${DAU_VAN_TAY}"
}

ghi_do_dang() {
  install -d -m 0755 "${TRANG_THAI}"
  printf '%s\n' "$1" >"${DAU_DO_DANG}"
}

# Tên lệnh onebee-box đang gọi bộ cài (dò các tiến trình cha), rỗng nếu người chạy tay. Dò tiến trình thay vì để lệnh đó báo:
# lệnh đang cài trên Box có thể là bản cũ, chưa biết bước này
lenh_box_dang_goi() {
  local p="${PPID}" i
  local -a ds
  while [[ "${p}" =~ ^[0-9]+$ ]] && (( p > 1 )); do
    ds=(); mapfile -d '' -t ds <"/proc/${p}/cmdline" || return 0
    for (( i = 0; i + 1 < ${#ds[@]}; i++ )); do
      [[ "${ds[i]}" == "${LENH}" ]] || continue
      case "${ds[i + 1]}" in xoay-khoa | tat-sso-tam | bat-sso-lai) printf '%s' "${ds[i + 1]}"; return 0 ;; esac
    done
    p="$(awk '$1 == "PPid:" { print $2 }' "/proc/${p}/status")" || return 0
  done
}

# In "<ID đủ 64 ký tự> <ID gốc trước khi gắn thẻ, hoặc -> <thẻ,thẻ…>" của mọi bản chụp có đủ các thẻ $1 (cách nhau bằng dấu phẩy)
ban_chup() {
  restic snapshots --retry-lock 5m --json --tag "$1" | python3 -I -c '
import json, re, sys
for s in json.load(sys.stdin) or []:
    if not re.fullmatch(r"[0-9a-f]{64}", s["id"]):
        sys.exit("ID bản chụp không hợp lệ")
    print(s["id"], s.get("original") or "-", ",".join(s.get("tags") or []))'
}

case "${ONEBEE_BO_QUA_SAO_LUU:-}" in
  "") ;;
  1)
    canh_bao "BỎ QUA sao lưu trước nâng cấp theo yêu cầu (ONEBEE_BO_QUA_SAO_LUU=1) — nâng cấp hỏng thì chỉ còn bản sao lưu đêm gần nhất"
    logger -t onebee-box "Bộ cài bỏ qua sao lưu trước nâng cấp (ONEBEE_BO_QUA_SAO_LUU=1), người gọi: ${SUDO_USER:-root}" || true
    exit 0 ;;
  *) die "ONEBEE_BO_QUA_SAO_LUU chỉ nhận giá trị 1" ;;
esac

VAN_TAY="$(van_tay)"
[[ "${VAN_TAY}" =~ ^[0-9a-f]{64}$ ]] || die "Không tính được vân tay của bộ cài"
if [[ -f "${DAU_VAN_TAY}" && "$(cat "${DAU_VAN_TAY}")" == "${VAN_TAY}" ]]; then
  log "Bộ cài không đổi từ lần chạy trước — không cần sao lưu trước nâng cấp"
  exit 0
fi

# Được xoay-khoa/tat-sso-tam/bat-sso-lai gọi: lệnh đó đang giữ khóa sao lưu, đã đổi bí mật và dịch vụ có thể đang hỏng; bắt sao lưu là
# chặn luôn đường sửa. Không ghi vân tay: lần chạy sau vẫn sao lưu
lenh_goi="$(lenh_box_dang_goi)"
if [[ -n "${lenh_goi}" ]]; then
  canh_bao "Đang áp dụng lệnh onebee-box ${lenh_goi} — bỏ qua sao lưu trước nâng cấp lần này"
  ghi_do_dang "${lenh_goi}"
  exit 0
fi

# Lần cài trước hỏng giữa chừng trong vòng một ngày: đang sửa để cài cho xong. Bản trước nâng cấp đã chụp là bản tốt, trạng thái lúc này
# thì dở → không chụp thêm (và không để dịch vụ hỏng chặn việc cài lại)
if [[ -n "$(find "${DAU_DO_DANG}" -maxdepth 0 -mmin -1440 2>/dev/null)" ]]; then
  viec="$(head -c 40 "${DAU_DO_DANG}" | tr -cd 'a-z-')"
  canh_bao "Lần chạy bộ cài trước (${viec}) chưa xong — không sao lưu trạng thái đang dở; bản sao lưu đã có vẫn giữ nguyên"
  case "${viec}" in nang-cap | cai-lan-dau) ghi_van_tay ;; esac
  exit 0
fi

# Chưa cài Box bao giờ: chưa có gì để sao lưu
if [[ ! -x "${LENH}" || ! -f "${LIB}/common.sh" || ! -f /etc/systemd/system/onebee-box-sao-luu.timer ]]; then
  ghi_van_tay
  ghi_do_dang cai-lan-dau
  exit 0
fi

# Nơi lưu của bản ĐANG cài. Bản trước 2.1.0 chưa có BACKUP_O_NGOAI: luôn lưu ra ổ ngoài
mapfile -t BIEN < <(bash -c 'set -eu; . "$1"; printf "%s\n" "${BACKUP_REPO}" "${SECRETS}" "${BACKUP_O_NGOAI:-true}"' _ "${LIB}/common.sh")
[[ ${#BIEN[@]} -eq 3 && -n "${BIEN[0]}" && -n "${BIEN[1]}" ]] || die "Không đọc được cấu hình sao lưu của Box (${LIB}/common.sh)"
export RESTIC_REPOSITORY="${BIEN[0]}" RESTIC_PASSWORD_FILE="${BIEN[1]}/restic-box"
if [[ "${BIEN[2]}" == true ]]; then
  mountpoint -q "$(dirname "${RESTIC_REPOSITORY}")" || die "Chưa gắn ổ sao lưu vào $(dirname "${RESTIC_REPOSITORY}") — không sao lưu được trước nâng cấp"
fi
if [[ ! -f "${RESTIC_REPOSITORY}/config" ]]; then
  canh_bao "Box CHƯA có kho sao lưu (${RESTIC_REPOSITORY}) nên lần này không có bản để quay lại. Cài xong chạy: sudo onebee-box khoi-tao"
  exit 0
fi

log "Sao lưu Box trước khi nâng cấp (dịch vụ có dữ liệu tạm dừng ít phút)..."
truoc="$(ban_chup onebee-box)" || die "Không đọc được kho sao lưu Box"
# Không để hai biến kho lọt sang: restic ưu tiên RESTIC_PASSWORD_FILE hơn RESTIC_PASSWORD, kho của máy trạm sẽ bị mở bằng mật khẩu kho Box
env -u RESTIC_REPOSITORY -u RESTIC_PASSWORD_FILE "${LENH}" sao-luu || die "Sao lưu trước nâng cấp không thành công (xem lỗi ở trên)"
sau="$(ban_chup onebee-box)" || die "Không đọc được kho sao lưu Box sau khi sao lưu"

# Bản mới = có sau mà không có trước. Bắt buộc có cả bản CSDL (kèm khóa bí mật) lẫn bản thư mục chung; phòng ban nào có thì gắn luôn
moi=() co_csdl=0 co_chung=0
while read -r id _ the; do
  [[ -n "${id}" && "${truoc}" != *"${id}"* ]] || continue
  moi+=("${id}")
  [[ ",${the}," != *,csdl,* ]] || co_csdl=1
  [[ ",${the}," != *,chung,* ]] || co_chung=1
done <<<"${sau}"
(( co_csdl && co_chung )) || die "Sao lưu báo xong nhưng kho không có đủ bản mới (dữ liệu, thư mục chung)"

# restic tag trả 0 cả khi không khớp bản nào, và đổi ID bản chụp (ID cũ nằm ở trường original) → đối chiếu lại từng bản
the_lan="nang-cap-$(date +%Y%m%d-%H%M%S)"
restic tag --retry-lock 5m --add "${THE}" --add "${the_lan}" "${moi[@]}" >/dev/null || die "Không gắn được thẻ ${THE} vào bản sao lưu"
da_gan="$(ban_chup "onebee-box,${THE},${the_lan}")" || die "Không đọc lại được bản sao lưu vừa gắn thẻ"
for id in "${moi[@]}"; do
  [[ "${da_gan}" == *" ${id} "* ]] || die "Bản sao lưu ${id:0:8} chưa mang thẻ ${THE}"
done

# Chỉ giữ thẻ cho vài lần nâng cấp gần nhất: gỡ thẻ khỏi lần cũ, lịch dọn thường lệ sẽ xóa dần. Lỗi ở đây không chặn nâng cấp.
# Lần cài trước hỏng mà để quá một ngày: chưa gỡ gì, vì bản tốt gần nhất có thể nằm trong các lần cũ
co_the=""
[[ -e "${DAU_DO_DANG}" ]] || co_the="$(ban_chup "onebee-box,${THE}")" || co_the=""
while read -r cu; do
  [[ -n "${cu}" ]] || continue
  restic tag --retry-lock 5m --remove "${THE}" --tag "onebee-box,${THE},${cu}" >/dev/null || canh_bao "Chưa gỡ được thẻ ${THE} khỏi lần ${cu}"
done < <(grep -oE 'nang-cap-[0-9]{8}-[0-9]{6}' <<<"${co_the}" | sort -ru | tail -n "+$((GIU_LAN + 1))" || true)

ghi_van_tay
ghi_do_dang nang-cap
log "Đã sao lưu trước nâng cấp: ${#moi[@]} bản mang thẻ ${THE} (${the_lan}), được giữ qua ${GIU_LAN} lần nâng cấp gần nhất"
