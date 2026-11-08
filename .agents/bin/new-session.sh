#!/bin/sh
# Create today's session dir (or reuse an existing one) and bind it to the calling agent session.
# Usage: new-session.sh <会话名称 | 已有会话目录名> <claude|codex>:<session_id>
# Prints the session dir. Format rules: .agents/DOCS.md
set -eu
usage() { echo "usage: $0 <会话名称|已有会话目录名> <claude|codex>:<session_id>" >&2; exit 2; }
[ $# -eq 2 ] || usage
name=$1 key=$2
case "$name" in "" | */*) usage ;; esac
case "$key" in claude:?* | codex:?*) ;; *) usage ;; esac
root=$(cd "$(dirname "$0")/../.." && pwd)
case "$name" in
  [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-*) dir="$root/$name"; [ -d "$dir" ] || { echo "no such session dir: $name" >&2; exit 1; } ;;
  *) dir="$root/$(date +%F)-$name" ;;
esac
mkdir -p "$dir/assets" "$dir/agent_scratch"
if [ ! -f "$dir/SUMMARY.md" ]; then
  base=$(basename "$dir")
  cat > "$dir/SUMMARY.md" <<TEMPLATE
# ${base#????-??-??-}

状态：进行中
类型：（待填写）

## 结论
（待填写）

## 背景
（待填写）

## 产出
（待填写）

## 待跟进
（待填写）
TEMPLATE
fi
grep -qxF "$key" "$dir/.session" 2>/dev/null || echo "$key" >> "$dir/.session"
echo "$dir"
