#!/bin/sh
# Create (or reuse) today's session dir: <root>/YYYY-MM-DD-<name>/{SUMMARY.md,assets/,agent_scratch/}.
set -eu
if [ $# -ne 1 ] || [ -z "$1" ] || [ "${1#*/}" != "$1" ]; then
  echo "usage: $0 <会话名称，不含 />" >&2
  exit 2
fi
root=$(cd "$(dirname "$0")/../.." && pwd)
dir="$root/$(date +%F)-$1"
mkdir -p "$dir/assets" "$dir/agent_scratch"
if [ ! -f "$dir/SUMMARY.md" ]; then
  cat > "$dir/SUMMARY.md" <<TEMPLATE
# $1

- 日期：$(date +%F)

## 问题 / 目标
（待填写）

## 结论
（待填写）

## 产出
（待填写）

## 待跟进
（待填写）
TEMPLATE
fi
echo "$dir"
