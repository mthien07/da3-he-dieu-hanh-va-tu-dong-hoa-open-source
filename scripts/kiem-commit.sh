#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
# Kiểm tiêu đề commit theo Conventional Commits (xem CONTRIBUTING.md, mục Quy ước). CI chạy ở mỗi lần đẩy và mỗi PR.
# Cách dùng: scripts/kiem-commit.sh [khoảng-commit]      mặc định v2.3.3..HEAD (commit trước mốc giữ nguyên, không viết lại lịch sử)
#            KIEM_TIEU_DE="<tiêu đề PR>" scripts/kiem-commit.sh   kiểm thêm tiêu đề PR (gộp kiểu squash lấy tiêu đề PR làm commit)
# Bỏ qua commit gộp (merge). Thoát 1 nếu có tiêu đề sai.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
khoang="${1:-v2.3.3..HEAD}"
mau='^(feat|fix|docs|test|chore|refactor|perf|ci|build|style|revert)(\([a-z0-9-]+\))?!?: .+'
sai=0

kiem() {
  if [[ ! "$2" =~ ${mau} ]]; then
    printf 'SAI quy ước — %s: %s\n' "$1" "$2" >&2
    sai=1
  fi
}

while IFS=$'\t' read -r ma tieu_de; do
  [[ -n "${ma}" ]] || continue
  kiem "commit ${ma}" "${tieu_de}"
done < <(git log --no-merges --format='%h%x09%s' "${khoang}")

if [[ -n "${KIEM_TIEU_DE:-}" ]]; then
  kiem "tiêu đề PR" "${KIEM_TIEU_DE}"
fi

if (( sai )); then
  printf '%s\n' "Tiêu đề phải có dạng <loại>(<phạm vi>): <mô tả>, ví dụ 'docs: sửa hướng dẫn cài' hoặc 'fix(box): …'." \
    "Loại: feat fix docs test chore refactor perf ci build style revert. Xem CONTRIBUTING.md, mục Quy ước." >&2
  exit 1
fi
echo "Đạt: tiêu đề commit theo Conventional Commits (${khoang})"
