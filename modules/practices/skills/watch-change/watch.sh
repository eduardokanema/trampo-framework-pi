#!/bin/bash
# watch.sh arm <slug> [checkpoints...] [--every D] [--then STEP] | wait <slug> | restart <slug> <why> | status
# State per monitor in $WATCH_CHANGE_HOME/<slug>/: config, check.sh, run, run-N.started, run-N.log, fixes.md, done.
# wait exits 0 on the final pass, 10 at an earlier milestone, 1 on an issue.
set -u
H="${WATCH_CHANGE_HOME:-$HOME/.claude/state/watch-change}"
HERE="$(cd "$(dirname "$0")" && pwd -P)"
MAX_RUNS=4

secs() { [[ "$1" =~ ^([0-9]+)([smhd])$ ]] || { echo "bad duration: $1 (use 30m, 1h, 2d)" >&2; return 1; }
  case "${BASH_REMATCH[2]}" in s) m=1 ;; m) m=60 ;; h) m=3600 ;; d) m=86400 ;; esac
  echo $((BASH_REMATCH[1] * m)); }
ts() { date '+%F %H:%M:%S'; }

arm() {
  local slug="$1"; shift; local d="$H/$slug" labels=() every=10m then="" s sched=""
  while [ $# -gt 0 ]; do
    case "$1" in --every) every="$2"; shift 2 ;; --then) then="$2"; shift 2 ;; *) labels+=("$1"); shift ;; esac
  done
  [ ${#labels[@]} -eq 0 ] && labels=(1h 3h 12h)
  for l in "${labels[@]}"; do s=$(secs "$l") || exit 2; sched="$sched $s"; done
  every=$(secs "$every") || exit 2
  find "$H" -mindepth 2 -maxdepth 2 -name done -mtime +30 2>/dev/null | while read -r f; do rm -rf "$(dirname "$f")"; done
  [ -d "$d" ] && [ ! -e "$d/done" ] && { echo "$slug is already being watched: $d" >&2; exit 2; }
  rm -rf "$d"; mkdir -p "$d"
  printf 'SCHEDULE="%s"\nLABELS="%s"\nEVERY=%s\nTHEN="%s"\n' "${sched# }" "${labels[*]}" "$every" "$then" > "$d/config"
  echo 1 > "$d/run"
  cp "$HERE/check.template.sh" "$d/check.sh"; chmod +x "$d/check.sh"
  echo "$d"
}

wait_() {
  local slug="$1" d="$H/$1"; . "$d/config"
  [ -e "$d/done" ] && { echo "PASS [$slug] already passed"; exit 0; }
  local n; n=$(cat "$d/run"); local log="$d/run-$n.log" start sched=($SCHEDULE) labels=($LABELS) out rc i now
  [ -f "$d/run-$n.started" ] || date +%s > "$d/run-$n.started"
  start=$(cat "$d/run-$n.started")
  while :; do
    out=$(WATCH_DIR="$d" bash "$d/check.sh" 2>&1); rc=$?
    now=$(date +%s)
    if [ $rc -ne 0 ]; then
      echo "$(ts) ISSUE $(echo "$out" | tr '\n' ' ')" >> "$log"
      echo "ISSUE [$slug] run $n at +$(( (now - start) / 60 ))m: $(echo "$out" | tr '\n' ' ')"; exit 1
    fi
    echo "$(ts) ok $(echo "$out" | tail -1)" >> "$log"
    for i in "${!sched[@]}"; do grep -q "MILESTONE +${labels[$i]} " "$log" || break; done
    if [ $((now - start)) -ge "${sched[$i]}" ]; then
      echo "$(ts) MILESTONE +${labels[$i]} PASS $(echo "$out" | tail -1)" >> "$log"
      if [ "$i" -lt $((${#sched[@]} - 1)) ]; then
        echo "MILESTONE +${labels[$i]} PASS [$slug] run $n: $(echo "$out" | tail -1)"; exit 10
      fi
      touch "$d/done"
      echo "PASS [$slug] run $n: clean through +${labels[$i]}"
      grep ' MILESTONE ' "$log"
      [ -f "$d/fixes.md" ] && { echo "restarts:"; cat "$d/fixes.md"; }
      echo "then: ${THEN:-none}"; exit 0
    fi
    left=$(( start + sched[i] - now )); sleep $(( left < EVERY ? left : EVERY ))
  done
}

restart() {
  local d="$H/$1" n; n=$(cat "$d/run")
  [ "$n" -ge "$MAX_RUNS" ] && { echo "restart cap reached: $1 failed $n runs, report to the user" >&2; exit 3; }
  echo $((n + 1)) > "$d/run"; rm -f "$d/done"
  echo "- run $((n + 1)): ${2:-no reason given}" >> "$d/fixes.md"
  echo "run $((n + 1))"
}

status() {
  for d in "$H"/*/; do
    [ -f "$d/run" ] || continue
    local n; n=$(cat "$d/run"); local st=watching
    [ -e "$d/done" ] && st=passed
    tail -1 "$d/run-$n.log" 2>/dev/null | grep -q ' ISSUE ' && st=issue
    echo "$(basename "$d") $st run $n: $(tail -1 "$d/run-$n.log" 2>/dev/null)"
  done
}

cmd="${1:-}"; shift || true
case "$cmd" in
  arm) arm "$@" ;; wait) wait_ "$@" ;; restart) restart "$@" ;; status) status ;;
  *) sed -n 2,4p "$0" >&2; exit 2 ;;
esac
