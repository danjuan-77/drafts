#!/bin/sh
# Shared Claude Code / Codex hook. Usage: session-hook.sh start|stop (hook JSON on stdin).
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
input=$(cat)
sid=$(printf %s "$input" | jq -r '.session_id // empty')
[ -n "$sid" ] || exit 0
state="${TMPDIR:-/tmp}/drafts-session"
mkdir -p "$state"
marker="$state/$sid"

case "${1:-}" in
start)
  touch "$marker"
  echo "今天是 $(date +%F)。按 AGENTS.md：先运行 .agents/bin/new-session.sh <会话名称> 建会话目录（续接已有会话则沿用原目录）。"
  echo "最近的会话目录："
  find "$root" -mindepth 1 -maxdepth 1 -type d -name '20[0-9][0-9]-[0-9][0-9]-[0-9][0-9]-*' -exec basename {} \; | sort | tail -5
  ;;
stop)
  [ -f "$marker" ] || exit 0
  [ "$(printf %s "$input" | jq -r '.stop_hook_active // false')" = false ] || exit 0
  problems=""
  done_summary=$(find "$root" -mindepth 2 -maxdepth 2 -path "$root/20*-*/SUMMARY.md" -newer "$marker" -exec grep -L '（待填写）' {} + 2>/dev/null || true)
  if [ -z "$done_summary" ]; then
    problems="
- 本次会话还没有写好 SUMMARY.md：用 .agents/bin/new-session.sh <会话名称> 建目录（或沿用已有目录），把所有（待填写）替换成实际内容。"
  fi
  stray=$(find "$root" -mindepth 1 -maxdepth 1 -newer "$marker" ! -name '.*' ! -name AGENTS.md ! -name '20[0-9][0-9]-[0-9][0-9]-[0-9][0-9]-*' -exec basename {} \;)
  if [ -n "$stray" ]; then
    problems="$problems
- 根目录有本次会话新增或改动的非会话条目，请移进会话目录的 assets/ 或 agent_scratch/：$(echo $stray)"
  fi
  [ -n "$problems" ] || exit 0
  jq -n --arg r "收尾检查未通过：$problems" '{decision: "block", reason: $r}'
  ;;
*)
  echo "usage: $0 start|stop" >&2
  exit 2
  ;;
esac
