#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
# OneBee OS Desktop — bộ cài chạy trên Linux Mint 22.x (nền Ubuntu 24.04 "noble").
# Cách dùng:  sudo ./onebee-install.sh
# Chạy lại nhiều lần an toàn: lần sau chỉ sửa những gì bị lệch so với chuẩn OneBee.
# Script cài ansible-core từ kho chính thức rồi chạy playbook tại chỗ (localhost).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLAYBOOK_DIR="${SCRIPT_DIR}/ansible"
LOG_DIR="/var/log/onebee"
LOG_FILE="${LOG_DIR}/install-$(date +%Y%m%d-%H%M%S).log"

log() { printf '[OneBee] %s\n' "$*"; }
die() { printf '[OneBee] LỖI: %s\n' "$*" >&2; exit 1; }

# 1. Phải chạy bằng quyền root (sudo)
[[ ${EUID} -eq 0 ]] || die "Hãy chạy bằng quyền quản trị: sudo $0"

# 2. Kiểm tra hệ điều hành: Linux Mint 22.x hoặc nền Ubuntu 24.04 (noble), 64-bit
[[ -r /etc/os-release ]] || die "Không đọc được /etc/os-release"
# shellcheck disable=SC1091
. /etc/os-release
codename="${UBUNTU_CODENAME:-${VERSION_CODENAME:-}}"
if [[ "${ID:-}" == "linuxmint" && "${VERSION_ID:-}" == 22* ]]; then
  log "Phát hiện ${PRETTY_NAME:-Linux Mint}"
elif [[ "${codename}" == "noble" ]]; then
  log "CẢNH BÁO: không phải Linux Mint (${PRETTY_NAME:-?}) — chạy trên nền Ubuntu 24.04, giao diện có thể khác"
else
  die "Chỉ hỗ trợ Linux Mint 22.x (nền Ubuntu 24.04). Máy này: ${PRETTY_NAME:-không rõ}"
fi
[[ "$(dpkg --print-architecture)" == "amd64" ]] || die "Chỉ hỗ trợ máy 64-bit (amd64)"

# 3. Không nhận tham số
[[ $# -eq 0 ]] || die "Script không nhận tham số. Cách dùng: sudo $0"

# 4. Cài ansible-core + thư viện Python mà các module apt/deb822 cần (nếu chưa có gói)
#    Máy mới cài thường đang tự cập nhật ngầm → chờ khóa dpkg tối đa 10 phút thay vì báo lỗi ngay.
export DEBIAN_FRONTEND=noninteractive
apt_opts=(-q -o DPkg::Lock::Timeout=600)
ansible_pkgs=(ansible-core python3-apt python3-debian)
if ! dpkg-query -W -f='${Status}\n' "${ansible_pkgs[@]}" 2>/dev/null | grep -c 'install ok installed' | grep -qx "${#ansible_pkgs[@]}"; then
  log "Đang cài ansible-core từ kho chính thức..."
  apt-get "${apt_opts[@]}" update
  apt-get "${apt_opts[@]}" install -y --no-install-recommends "${ansible_pkgs[@]}"
fi

# 5. Chạy playbook, ghi log. Giữ khóa trong lúc chạy: Box đổi khóa SSH quản trị sẽ bỏ qua máy này và làm lại sau.
#    Tiến trình con không kế thừa khóa (8>&-), để dịch vụ nền không giữ khóa mãi.
exec 8>>/run/onebee-install.lock
flock -w 120 8 || die "Đang có bộ cài khác hoặc lệnh từ Box chạy trên máy này — thử lại sau ít phút"
mkdir -p "${LOG_DIR}"
log "Bắt đầu cài đặt — nhật ký: ${LOG_FILE}"
cd "${PLAYBOOK_DIR}"
# Ansible chỉ chạy khi bảng mã của locale là UTF-8. Mint cài bằng tiếng Việt ghi LANG=vi_VN (Python hiểu là bảng mã TCVN),
# người khác có thể đặt locale chưa được tạo trên máy → chạy Ansible bằng C.UTF-8 (có sẵn trong glibc, không cần locale-gen).
set +e
LC_ALL=C.UTF-8 ANSIBLE_CONFIG="${PLAYBOOK_DIR}/ansible.cfg" ansible-playbook site.yml 8>&- 2>&1 | tee "${LOG_FILE}" 8>&-
status=${PIPESTATUS[0]}
exec 8>&-
set -e

# Áp hình nền OneBee ngay cho các phiên đồ họa đang mở để người cài thấy giao diện mới mà không cần đăng xuất.
# Người dùng lấy từ chính phiên (loginctl), không đoán từ biến môi trường của sudo. Không có phiên đồ họa thì bỏ qua.
ap_giao_dien_phien_dang_mo() {
  command -v loginctl >/dev/null 2>&1 || return 0
  local id uid user loai
  while read -r id uid user _; do
    [[ "$(loginctl show-session "${id}" -p Class --value 2>/dev/null)" == "user" ]] || continue
    loai="$(loginctl show-session "${id}" -p Type --value 2>/dev/null)"
    [[ "${loai}" == "x11" || "${loai}" == "wayland" ]] || continue
    [[ -S "/run/user/${uid}/bus" ]] || continue
    runuser -u "${user}" -- env "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/${uid}/bus" "XDG_RUNTIME_DIR=/run/user/${uid}" \
      /usr/local/bin/onebee-ap-giao-dien || true
  done < <(loginctl list-sessions --no-legend 2>/dev/null)
}

if [[ ${status} -eq 0 ]]; then
  # 6. Cài đặt Trợ lý tập tin Windows (.exe, .msi) và đăng ký MIME handler
  log "Cài đặt Trợ lý tập tin Windows (onebee-windows-app-helper)..."
  install -d /usr/local/bin /usr/share/applications /etc/xdg
  install -m 0755 "${SCRIPT_DIR}/scripts/onebee-windows-app-helper" /usr/local/bin/onebee-windows-app-helper
  install -m 0644 "${SCRIPT_DIR}/assets/onebee-exe-handler.desktop" /usr/share/applications/onebee-exe-handler.desktop

  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database /usr/share/applications || true
  fi

  mime_types=(
    application/vnd.microsoft.portable-executable
    application/x-msdownload
    application/x-ms-dos-executable
    application/x-dosexec
    application/x-msdos-program
    application/x-msi
  )

  for mime in "${mime_types[@]}"; do
    if command -v xdg-mime >/dev/null 2>&1; then
      xdg-mime default onebee-exe-handler.desktop "${mime}" 2>/dev/null || true
    fi
  done

  mime_conf="/etc/xdg/mimeapps.list"
  touch "${mime_conf}"
  sed -i '\|^application/x-executable=onebee-exe-handler.desktop$|d' "${mime_conf}"   # bản 1.1.0 trở về trước đăng ký nhầm kiểu của chương trình Linux
  if ! grep -q '\[Default Applications\]' "${mime_conf}"; then
    printf '[Default Applications]\n' >> "${mime_conf}"
  fi
  for mime in "${mime_types[@]}"; do
    if ! grep -q "^${mime}=" "${mime_conf}"; then
      printf '%s=onebee-exe-handler.desktop\n' "${mime}" >> "${mime_conf}"
    fi
  done

  ap_giao_dien_phien_dang_mo

  log "Hoàn tất. Giao diện OneBee đã áp cho phiên đang mở. Khởi động lại máy để áp dụng ngôn ngữ và bộ gõ tiếng Việt."
else
  die "Cài đặt chưa xong (mã lỗi ${status}). Gửi file ${LOG_FILE} cho kỹ thuật OneBee."
fi
