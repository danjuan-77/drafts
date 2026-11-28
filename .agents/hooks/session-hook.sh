#!/bin/sh
# Shared Claude Code / Codex hook. Usage: session-hook.sh start|stop <claude|codex> (hook JSON on stdin).
# start: print this session's key, its bound dir if resumed, and the workspace report.
# stop:  check the dirs bound to this session (block once on failure), then commit them.
# chats/ is its own local-only repository; session commits go there, never to the skeleton repo.
# Rules and timing: .agents/DOCS.md
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
chats="$root/chats"
event=${1:?event} tool=${2:?tool}
input=$(cat)
sid=$(printf %s "$input" | jq -r '.session_id // empty')
[ -n "$sid" ] || exit 0
key="$tool:$sid"
cd "$root"
bound=$(python3 .agents/bin/sessions.py bound "$key")
if [ "$event" = start ]; then
  python3 .agents/bin/sessions.py prepare >/dev/null
fi
state="$root/.scratch/session-hooks"
mkdir -p "$state"
marker="$state/$tool-$sid"

case "$event" in
start)
  touch "$marker"
  echo "本会话标识：$key"
  if [ -n "$bound" ]; then
    printf '本会话已绑定会话目录：%s，继续在那里工作。\n' "$bound"
  else
    echo "收到第一个实质请求后运行：.agents/bin/new-session.sh <会话名称> ${key}（续接旧话题时把名称换成已有的会话目录名）。"
  fi
  echo "SUMMARY 格式和写作规则：.agents/DOCS.md"
  python3 .agents/bin/check.py || true
  ;;
stop)
  [ "$(printf %s "$input" | jq -r '.stop_hook_active // false')" = false ] || exit 0
  problems=""
  if [ -z "$bound" ]; then
    problems="本会话还没有绑定会话目录：运行 .agents/bin/new-session.sh <会话名称> ${key}，再按 .agents/DOCS.md 写 SUMMARY.md。"
  else
    old_ifs=$IFS; IFS='
'
    # shellcheck disable=SC2086 # split the newline-separated dir list
    set -- $bound
    IFS=$old_ifs
    report=$(python3 .agents/bin/check.py "$@") || problems="$report"
  fi
  if [ -f "$marker" ]; then
    stray=$(find . -mindepth 1 -maxdepth 1 -newer "$marker" ! -name '.*' ! -name AGENTS.md ! -name chats -exec basename {} \;)
    [ -z "$stray" ] || problems="$problems${problems:+
}根目录有本次会话新增的条目，请移进会话目录的 assets/ 或 .scratch/：$(echo $stray)"
  fi
  if [ -n "$problems" ]; then
    jq -n --arg r "收尾检查未通过：
$problems" '{decision: "block", reason: $r}'
    exit 0
  fi
  for dir in "$@"; do
    relative=${dir#chats/}
    [ -n "$(git -C "$chats" status --porcelain -- "$relative")" ] || continue
    tries=0
    title=${relative##*/}; title=${title#??-??-}
    until git -C "$chats" add -- "$relative" && git -C "$chats" commit -q -m "docs(session): $title" -- "$relative" >/dev/null 2>&1; do
      tries=$((tries + 1))
      [ "$tries" -lt 3 ] || { echo "auto-commit failed: $dir" >&2; break; }
      sleep 1
    done
  done
  ;;
*)
  echo "usage: $0 start|stop <claude|codex>" >&2
  exit 2
  ;;
esac
