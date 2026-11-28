#!/bin/bash
# Offline tests for watch.sh with second-long schedules. Run: bash watch.test.sh
set -u
W="$(cd "$(dirname "$0")" && pwd -P)/watch.sh"
export WATCH_CHANGE_HOME; WATCH_CHANGE_HOME=$(mktemp -d "${TMPDIR:-/tmp}/wc-tests.XXXXXX")
trap 'rm -rf "${WATCH_CHANGE_HOME:?}"' EXIT
S="$WATCH_CHANGE_HOME"
PASS=0; FAIL=0
check() { local n="$1"; shift; if "$@"; then PASS=$((PASS + 1)); echo "ok   - $n"; else FAIL=$((FAIL + 1)); echo "FAIL - $n"; fi; }
code() { "$@" >"$S/out" 2>&1; echo $?; }

bash "$W" arm demo 1h 3h 12h --every 10m --then "post the summary" >/dev/null
check "arm writes the schedule in seconds" grep -qx 'SCHEDULE="3600 10800 43200"' "$S/demo/config"
check "arm writes the poll interval in seconds" grep -qx 'EVERY=600' "$S/demo/config"
check "arm records the on-pass step" grep -qx 'THEN="post the summary"' "$S/demo/config"
check "arm starts at run 1" test "$(cat "$S/demo/run")" = 1
check "arm installs a check.sh to fill in" test -x "$S/demo/check.sh"
check "arm defaults to 1h 3h 12h every 10m" sh -c "bash '$W' arm dflt >/dev/null && grep -qx 'SCHEDULE=\"3600 10800 43200\"' '$S/dflt/config' && grep -qx 'EVERY=600' '$S/dflt/config'"
check "an unparseable duration is refused" test "$(code bash "$W" arm bad 1x)" != 0

bash "$W" arm ok 2s 4s --every 1s >/dev/null
printf '#!/bin/bash\necho "free=50G"\n' > "$S/ok/check.sh"
check "first wait exits 10 at the first milestone" test "$(code bash "$W" wait ok)" = 10
check "milestone line names the checkpoint and the summary" grep -q 'MILESTONE +2s PASS.*free=50G' "$S/out"
check "second wait exits 0 after the last milestone" test "$(code bash "$W" wait ok)" = 0
check "final pass line" grep -q '^PASS \[ok\] run 1' "$S/out"
check "final pass prints the on-pass step" sh -c "grep -q '^then: ' '$S/out'"
check "a passed monitor is marked done" test -e "$S/ok/done"
check "waiting on a passed monitor returns at once" test "$(code bash "$W" wait ok)" = 0

bash "$W" arm bad1 2s --every 1s >/dev/null
printf '#!/bin/bash\necho "ISSUE: disk full"\nexit 1\n' > "$S/bad1/check.sh"
check "a failing check exits 1" test "$(code bash "$W" wait bad1)" = 1
check "the issue line carries the check output" grep -q 'ISSUE \[bad1\] run 1.*disk full' "$S/out"
check "the run log records the issue" grep -q 'ISSUE' "$S/bad1/run-1.log"

check "restart moves to run 2" sh -c "bash '$W' restart bad1 'real: fixed in abc123' >/dev/null && test \"\$(cat '$S/bad1/run')\" = 2"
check "restart records why" grep -q 'run 2: real: fixed in abc123' "$S/bad1/fixes.md"
bash "$W" restart bad1 x >/dev/null; bash "$W" restart bad1 x >/dev/null
check "the fourth restart is refused" test "$(code bash "$W" restart bad1 x)" = 3
check "the cap leaves the run at 4" test "$(cat "$S/bad1/run")" = 4

check "status lists each monitor with its run" sh -c "bash '$W' status | grep -q 'bad1 .*run 4'"

mkdir -p "$S/stale"; touch "$S/stale/done"; touch -t 0001010000 "$S/stale/done"
bash "$W" arm fresh >/dev/null
check "arm removes monitors finished over 30 days ago" test ! -e "$S/stale"
check "arm keeps live monitors" test -d "$S/bad1"

echo; echo "passed=$PASS failed=$FAIL"
[ "$FAIL" -eq 0 ]
