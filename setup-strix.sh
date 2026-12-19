#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
git submodule update --init strix-src
bash scripts/apply-strix-patches.sh
cd strix-src
uv sync
