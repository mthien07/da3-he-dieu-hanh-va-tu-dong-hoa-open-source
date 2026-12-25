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
DAU_DA_CAI="${TRANG_THAI}/bo-cai-da-cai"           # ghi khi cài XONG: vân tay bộ cài + vân tay lệnh trên Box (khác đi = Box đã về bản khác)
DAU_DO_DANG="${TRANG_THAI}/ap-dung-do-dang"       # ghi trước khi Ansible chạy, xóa khi cài xong → còn dấu = lần trước hỏng giữa chừng
THE='truoc-nang-cap'
GIU_LAN=3                                         # luôn giữ thẻ của chừng này lần gần nhất…
GIU_NGAY=30                                       # …và của mọi lần trong chừng này ngày (sửa cấu hình vài lần không đẩy mất bản trước nâng cấp thật)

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

# Vân tay các tệp lệnh đang nằm trên Box: chỉ bộ cài ghi các tệp này, nên quay về bản cũ hay cài dở là khác
van_tay_box() { cat "${LENH}" "${LIB}/common.sh" "${LIB}/sao-luu.sh" 2>/dev/null | sha256sum | cut -d' ' -f1; }

ghi_tep() {
  install -d -m 0755 "${TRANG_THAI}"
  (umask 077; cat >"$1.moi")
  mv -f "$1.moi" "$1"
}

doc_dau() { sed -n "s/^$1=\\([a-z0-9-]*\\)\$/\\1/p" "${DAU_DO_DANG}" 2>/dev/null | head -1 || true; }

# ghi_do_dang <việc> <thời điểm bắt đầu> [lần nâng cấp đã có bản sao lưu]
ghi_do_dang() { printf 'viec=%s\nbat-dau=%s\nlan=%s\nvan-tay=%s\n' "$1" "$2" "${3:-}" "${VAN_TAY}" | ghi_tep "${DAU_DO_DANG}"; }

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

# In "<ID đủ 64 ký tự> <ID gốc trước mọi lần gắn thẻ> <thẻ,thẻ…>" của mọi bản chụp có đủ các thẻ $1 (cách nhau bằng dấu phẩy).
# Có $2 (giây epoch): chỉ in bộ bản chụp đầy đủ (dữ liệu + thư mục chung) cuối cùng chụp TRƯỚC thời điểm đó
ban_chup() {
  restic snapshots --retry-lock 5m --json --tag "$1" | python3 -I -c '
import datetime, json, re, sys
ds = json.load(sys.stdin) or []
for s in ds:
    if not re.fullmatch(r"[0-9a-f]{64}", s["id"]):
        sys.exit("ID bản chụp không hợp lệ")
if sys.argv[1]:
    def luc(s):
        ngay, mui = re.fullmatch(r"(.{19})(?:\.\d+)?(Z|[+-]\d\d:\d\d)", s["time"]).groups()
        return datetime.datetime.fromisoformat(ngay + mui.replace("Z", "+00:00")).timestamp()
    chon, bo = [], []
    for s in sorted((s for s in ds if luc(s) < int(sys.argv[1])), key=lambda s: (luc(s), s["time"])):
        the = s.get("tags") or []
        if "csdl" in the:                      # mỗi lần sao lưu chụp dữ liệu trước, rồi thư mục chung, rồi từng phòng ban
            bo = []
        bo.append(s)
        if "csdl" in (bo[0].get("tags") or []) and any("chung" in (x.get("tags") or []) for x in bo):
            chon = bo
    ds = chon
for s in ds:
    print(s["id"], s.get("original") or s["id"], ",".join(s.get("tags") or []))' "${2:-}"
}

du_bo() { grep -Eq '[ ,]csdl(,|$)' <<<"$1" && grep -Eq '[ ,]chung(,|$)' <<<"$1"; }

# Gắn thẻ truoc-nang-cap + thẻ của lần này ($1) cho các dòng ban_chup ($2). restic tag trả 0 cả khi không khớp bản nào và đổi ID → đối chiếu lại
gan_the() {
  local id goc da_gan
  local -a ids=()
  while read -r id _; do ids+=("${id}"); done <<<"$2"
  restic tag --retry-lock 5m --add "${THE}" --add "$1" "${ids[@]}" >/dev/null || return 1
  da_gan="$(ban_chup "onebee-box,${THE},$1")" || return 1
  while read -r _ goc _; do
    [[ "${da_gan}" == *" ${goc} "* ]] || { canh_bao "Bản sao lưu ${goc:0:8} chưa mang thẻ ${THE}"; return 1; }
  done <<<"$2"
}

# Đọc nơi lưu của bản ĐANG cài. Bản trước 2.1.0 chưa có BACKUP_O_NGOAI: luôn lưu ra ổ ngoài. Trả 1 kèm LY_DO nếu chưa đọc được kho
mo_kho() {
  mapfile -t BIEN < <(bash -c 'set -eu; . "$1"; printf "%s\n" "${BACKUP_REPO}" "${SECRETS}" "${BACKUP_O_NGOAI:-true}"' _ "${LIB}/common.sh")
  [[ ${#BIEN[@]} -eq 3 && -n "${BIEN[0]}" && -n "${BIEN[1]}" ]] || { LY_DO="Không đọc được cấu hình sao lưu của Box (${LIB}/common.sh)"; return 1; }
  export RESTIC_REPOSITORY="${BIEN[0]}" RESTIC_PASSWORD_FILE="${BIEN[1]}/restic-box"
  if [[ "${BIEN[2]}" == true ]] && ! mountpoint -q "$(dirname "${RESTIC_REPOSITORY}")"; then
    LY_DO="Chưa gắn ổ sao lưu vào $(dirname "${RESTIC_REPOSITORY}") — không sao lưu được trước nâng cấp"; return 1
  fi
  # Mất điện giữa lúc sao lưu để lại khóa restic mồ côi, gắn thẻ sẽ lỗi mãi. Lệnh này chỉ gỡ khóa của tiến trình đã chết hoặc quá cũ
  [[ ! -f "${RESTIC_REPOSITORY}/config" ]] || restic unlock >/dev/null || true
}

# Mã các phòng ban đang có thư mục (bản đang cài chưa có phòng ban thì rỗng)
ds_phong() {
  bash -c 'set -eu; . "$1"; declare -F ds_ma_phong >/dev/null || exit 0
    ds_ma_phong | while read -r ma; do [[ ! -d "${PHONG_DIR}/${ma}" ]] || printf "%s\n" "${ma}"; done' _ "${LIB}/common.sh"
}

# Box đang dở (hoặc khóa sao lưu đang bị giữ) nên không chụp mới được: bảo đảm có bản tốt mang thẻ, chụp trước thời điểm $2.
# Còn bản của lần đang dở ($1) thì giữ nguyên; mất rồi (lịch dọn của bản 2.3.4 trở xuống chưa biết thẻ) hoặc chưa từng có thì gắn thẻ cho
# bản sao lưu gần nhất. Không bao giờ chặn: dừng ở đây là chặn luôn đường sửa Box. Đặt LAN = lần có bản mang thẻ, rỗng nếu chưa có;
# chưa kiểm được kho thì giữ nguyên $1, để lần chạy sau không trỏ nhầm sang bản cũ hơn
giu_ban_tot() {
  local bo lan_moi
  LAN="$1"
  if ! mo_kho; then canh_bao "${LY_DO}. Cài tiếp mà KHÔNG kiểm được bản ${THE}${1:+ (${1})}"; return 0; fi
  if [[ ! -f "${RESTIC_REPOSITORY}/config" ]]; then canh_bao "Không thấy kho sao lưu ${RESTIC_REPOSITORY} — cài tiếp mà KHÔNG chắc có bản để quay lại"; return 0; fi
  if [[ -n "$1" ]]; then
    bo="$(ban_chup "onebee-box,${THE},$1")" || { canh_bao "Không đọc được kho sao lưu — cài tiếp mà KHÔNG kiểm được bản ${THE} ($1)"; return 0; }
    if du_bo "${bo}"; then
      log "Không chụp trạng thái đang dở; bản sao lưu trước nâng cấp ($1) còn nguyên trong kho"
      return 0
    fi
  fi
  bo="$(ban_chup onebee-box "$2")" || { canh_bao "Không đọc được kho sao lưu — cài tiếp mà KHÔNG chắc có bản để quay lại"; return 0; }
  if [[ -z "${bo}" ]]; then canh_bao "KHÔNG có bản sao lưu nào chụp trước lần cài này để quay lại"; return 0; fi
  lan_moi="nang-cap-$(date +%Y%m%d-%H%M%S)"
  if gan_the "${lan_moi}" "${bo}"; then
    LAN="${lan_moi}"
    canh_bao "Không chụp được bản mới lúc này: đã gắn thẻ ${THE} (${LAN}) cho bản sao lưu gần nhất trước đó. Dữ liệu sau bản đó không có trong bản này"
    restic snapshots --compact --tag "onebee-box,${THE},${LAN}" || true
  else
    canh_bao "Có bản sao lưu trước lần cài này nhưng CHƯA gắn được thẻ ${THE}, lịch dọn có thể xóa: $(cut -c1-8 <<<"${bo}" | tr '\n' ' ')"
  fi
}

# onebee-box-install.sh gọi khi Ansible chạy xong
if [[ "${1:-}" == cai-xong ]]; then
  VAN_TAY="$(doc_dau van-tay)"
  [[ "${VAN_TAY}" =~ ^[0-9a-f]{64}$ ]] || die "Không đọc được ${DAU_DO_DANG}"
  printf '%s\n%s\n' "${VAN_TAY}" "$(van_tay_box)" | ghi_tep "${DAU_DA_CAI}"
  rm -f "${DAU_DO_DANG}"
  exit 0
fi

VAN_TAY="$(van_tay)"
[[ "${VAN_TAY}" =~ ^[0-9a-f]{64}$ ]] || die "Không tính được vân tay của bộ cài"
NAY="$(date +%s)"
viec="$(doc_dau viec)" bat_dau="$(doc_dau bat-dau)" lan="$(doc_dau lan)"
[[ "${bat_dau}" =~ ^[0-9]{1,12}$ ]] || viec=""

case "${ONEBEE_BO_QUA_SAO_LUU:-}" in
  "") ;;
  1)
    canh_bao "BỎ QUA sao lưu trước nâng cấp theo yêu cầu (ONEBEE_BO_QUA_SAO_LUU=1) — nâng cấp hỏng thì chỉ còn bản sao lưu đêm gần nhất"
    logger -t onebee-box "Bộ cài bỏ qua sao lưu trước nâng cấp (ONEBEE_BO_QUA_SAO_LUU=1), người gọi: ${SUDO_USER:-root}" || true
    # Còn dấu của lần dở trước thì giữ thời điểm và bản sao lưu của lần đó
    if [[ -n "${viec}" ]]; then ghi_do_dang "${viec}" "${bat_dau}" "${lan}"; else ghi_do_dang bo-qua "${NAY}"; fi
    exit 0 ;;
  *) die "ONEBEE_BO_QUA_SAO_LUU chỉ nhận giá trị 1" ;;
esac

# Chưa cài Box bao giờ, hoặc lần cài đầu còn dở và kho chưa có bản sao lưu đầy đủ nào: chưa có gì để giữ. Lần cài đầu hỏng ở bước cuối mà
# Box vẫn được dùng (đã có bản sao lưu đêm) thì xử lý như mọi lần cài dở khác
co_box() { [[ -x "${LENH}" && -f "${LIB}/common.sh" && -f /etc/systemd/system/onebee-box-sao-luu.timer ]]; }
co_ban_sao_luu() { mo_kho && [[ -f "${RESTIC_REPOSITORY}/config" ]] && du_bo "$(ban_chup onebee-box)"; }
if ! co_box || { [[ "${viec}" == cai-lan-dau ]] && ! co_ban_sao_luu; }; then
  [[ "${viec}" == cai-lan-dau ]] || bat_dau="${NAY}"
  log "Box chưa cài xong lần đầu, chưa có dữ liệu để sao lưu trước"
  ghi_do_dang cai-lan-dau "${bat_dau}"
  exit 0
fi

lenh_goi="$(lenh_box_dang_goi)"
if [[ -z "${viec}" && -f "${DAU_DA_CAI}" && "$(cat "${DAU_DA_CAI}")" == "${VAN_TAY}"$'\n'"$(van_tay_box)" ]]; then
  log "Bộ cài không đổi từ lần cài xong gần nhất — không cần sao lưu trước nâng cấp"
  ghi_do_dang "${lenh_goi:-chay-lai}" "${NAY}"
  exit 0
fi

# Hai trường hợp không chụp mới: xoay-khoa/tat-sso-tam/bat-sso-lai gọi bộ cài (lệnh đó đang giữ khóa sao lưu, đã đổi bí mật, dịch vụ có thể
# đang hỏng); hoặc lần cài trước hỏng trong vòng một ngày, đang sửa để cài cho xong (trạng thái lúc này là dở, không phải bản tốt)
if [[ -n "${lenh_goi}" ]] || { [[ -n "${viec}" ]] && (( NAY >= bat_dau && NAY - bat_dau < 86400 )); }; then
  [[ -n "${viec}" ]] || { viec="${lenh_goi}"; bat_dau="${NAY}"; lan=""; }
  canh_bao "Box đang áp dụng dở (${viec}) — không sao lưu trạng thái lúc này"
  giu_ban_tot "${lan}" "${bat_dau}"
  ghi_do_dang "${viec}" "${bat_dau}" "${LAN}"
  exit 0
fi

mo_kho || die "${LY_DO}"
if [[ ! -f "${RESTIC_REPOSITORY}/config" ]]; then
  canh_bao "Box CHƯA có kho sao lưu (${RESTIC_REPOSITORY}) nên lần này không có bản để quay lại. Cài xong chạy: sudo onebee-box khoi-tao"
  ghi_do_dang chua-co-kho "${NAY}"
  exit 0
fi

log "Sao lưu Box trước khi nâng cấp (dịch vụ có dữ liệu tạm dừng ít phút)..."
truoc="$(ban_chup onebee-box)" || die "Không đọc được kho sao lưu Box"
# Không để hai biến kho lọt sang: restic ưu tiên RESTIC_PASSWORD_FILE hơn RESTIC_PASSWORD, kho của máy trạm sẽ bị mở bằng mật khẩu kho Box
env -u RESTIC_REPOSITORY -u RESTIC_PASSWORD_FILE "${LENH}" sao-luu || die "Sao lưu trước nâng cấp không thành công (xem lỗi ở trên)"
sau="$(ban_chup onebee-box)" || die "Không đọc được kho sao lưu Box sau khi sao lưu"

# Bản mới = có sau mà không có trước. Bắt buộc có cả bản CSDL (kèm khóa bí mật) lẫn bản thư mục chung; phòng ban nào có thì gắn luôn
moi="$(while read -r id con_lai; do [[ "${truoc}" == *"${id}"* ]] || printf '%s %s\n' "${id}" "${con_lai}"; done <<<"${sau}")"
du_bo "${moi}" || die "Sao lưu báo xong nhưng kho không có đủ bản mới (dữ liệu, thư mục chung)"
# Lệnh sao-luu có thể báo xong dù một phòng ban chụp lỗi → tự đối chiếu
phong="$(ds_phong)" || die "Không đọc được danh sách phòng ban"
for ma in ${phong}; do
  grep -Eq "[ ,]phong-${ma}(,|\$)" <<<"${moi}" || die "Phòng ${ma} không có trong bản sao lưu vừa chụp"
done
LAN="nang-cap-$(date +%Y%m%d-%H%M%S)"
gan_the "${LAN}" "${moi}" || die "Không gắn được thẻ ${THE} vào bản sao lưu"

# Gỡ thẻ khỏi các lần vừa cũ hơn GIU_NGAY ngày vừa ngoài GIU_LAN lần gần nhất; lịch dọn thường lệ sẽ xóa dần. Lỗi ở đây không chặn nâng cấp.
# Lần cài trước còn dở: chưa gỡ gì, vì bản tốt gần nhất có thể nằm trong các lần cũ
if [[ -z "${viec}" ]] && co_the="$(ban_chup "onebee-box,${THE}")"; then
  moc="nang-cap-$(date -d "-${GIU_NGAY} days" +%Y%m%d-%H%M%S)"
  giu="$(grep -oE 'nang-cap-[0-9]{8}-[0-9]{6}' <<<"${co_the}" | sort -ru | head -n "${GIU_LAN}" || true)"
  go=()
  while read -r id _ the; do
    cuoi="$(grep -oE 'nang-cap-[0-9]{8}-[0-9]{6}' <<<"${the}" | sort | tail -1 || true)"   # một bản có thể mang thẻ của nhiều lần
    [[ -z "${cuoi}" || ! "${cuoi}" < "${moc}" || "${giu}" == *"${cuoi}"* ]] || go+=("${id}")
  done <<<"${co_the}"
  (( ${#go[@]} == 0 )) || restic tag --retry-lock 5m --remove "${THE}" "${go[@]}" >/dev/null || canh_bao "Chưa gỡ được thẻ ${THE} khỏi các lần cũ"
fi

ghi_do_dang nang-cap "${NAY}" "${LAN}"
log "Đã sao lưu trước nâng cấp: $(wc -l <<<"${moi}") bản mang thẻ ${THE} (${LAN}); lịch dọn không xóa các bản này"
