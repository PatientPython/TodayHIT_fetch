#!/bin/zsh
# @brief 输出今日哈工大邮件载荷 JSON。

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON_SCRIPT_PATH="$SCRIPT_DIR/OpenCLI/today-hit/scripts/today_hit_email.py"

cd "$SCRIPT_DIR"
exec python3 "$PYTHON_SCRIPT_PATH" --json "$@"
