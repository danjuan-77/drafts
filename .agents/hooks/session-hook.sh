#!/bin/sh
# Shared Claude Code / Codex / Antigravity hook.
# Usage: session-hook.sh start|stop <claude|codex|agy> (hook JSON on stdin).
# start: print/inject this session's key, its bound dir if resumed, and the workspace report.
# stop:  check the dirs bound to this session (block/continue once on failure), then commit them.
# chats/ is its own local-only repository; session commits go there, never to the skeleton repo.
# Rules and timing: .agents/DOCS.md
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
chats="$root/chats"
event=${1:?event} tool=${2:?tool}
input=$(cat)

case "$tool" in
claude|codex)
  sid=$(printf %s "$input" | jq -r '.session_id // empty')
  ;;
agy)
  sid=$(printf %s "$input" | jq -r '.conversationId // empty')
  ;;
*)
  echo "usage: $0 start|stop <claude|codex|agy>" >&2
  exit 2
  ;;
esac

if [ -z "$sid" ]; then
  if [ "$tool" = agy ]; then
    printf '{}\n'
  fi
  exit 0
fi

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
  msg=$(
    echo "本会话标识：$key"
    if [ -n "$bound" ]; then
      printf '本会话已绑定会话目录：%s，继续在那里工作。\n' "$bound"
    else
      echo "收到第一个实质请求后运行：.agents/bin/new-session.sh <会话名称> ${key}（续接旧话题时把名称换成已有的会话目录名）。"
    fi
    echo "SUMMARY 格式和写作规则：.agents/DOCS.md"
    python3 .agents/bin/check.py || true
  )
  if [ "$tool" = agy ]; then
    jq -n --arg m "$msg" '{injectSteps: [{systemMessage: {systemMessage: $m}}]}'
  else
    printf '%s\n' "$msg"
  fi
  ;;
stop)
  if [ "$tool" = agy ]; then
    if [ "$(printf %s "$input" | jq -r '.continuationActive // false')" != false ]; then
      printf '{}\n'
      exit 0
    fi
    term_reason=$(printf %s "$input" | jq -r '.terminationReason // empty')
    if [ "$term_reason" = USER_CANCELED ] || [ "$term_reason" = ERROR ]; then
      printf '{}\n'
      exit 0
    fi
  else
    [ "$(printf %s "$input" | jq -r '.stop_hook_active // false')" = false ] || exit 0
  fi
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
    stray=$(python3 .agents/bin/check.py --changed-since "$marker") || problems="$problems${problems:+
}根目录有本次会话新增的条目，请移进会话目录的 assets/ 或 .scratch/：$(echo $stray)"
  fi
  if [ -n "$problems" ]; then
    decision=block
    [ "$tool" = agy ] && decision=continue
    jq -n --arg d "$decision" --arg r "收尾检查未通过：
$problems" '{decision: $d, reason: $r}'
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
  if [ "$tool" = agy ]; then
    printf '{}\n'
  fi
  ;;
*)
  echo "usage: $0 start|stop <claude|codex|agy>" >&2
  exit 2
  ;;
esac
