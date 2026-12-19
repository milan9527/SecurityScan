#!/usr/bin/env bash
set -euo pipefail
patch_root="$(cd "$(dirname "$0")/.." && pwd)"
strix_root="${1:-$patch_root/strix-src}"
for patch_file in strix_bedrock_params.patch strix_context_budget.patch; do
  if git -C "$strix_root" apply --reverse --check "$patch_root/$patch_file" 2>/dev/null; then
    echo "$patch_file already applied."
  else
    git -C "$strix_root" apply --check "$patch_root/$patch_file"
    git -C "$strix_root" apply "$patch_root/$patch_file"
  fi
done
