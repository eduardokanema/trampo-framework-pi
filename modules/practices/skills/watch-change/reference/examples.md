# watch-change: example checks

Copy the closest one into `$WATCH_DIR/check.sh` and change what it reads. Each runs once per poll and is read-only.
Both use only flags that Linux and macOS share.

## A scheduled job and the disk it cleans

Watched with `1d 2d --every 10m`: the job's sweep runs once a day, so a 12 h window would never see it. Checking only
the job's exit status is not enough: a clean-up that races its own deletes can exit 0 and still leave errors behind,
so this check also reads the job's new error output and the disk it is meant to free.

```bash
#!/bin/bash
set -u
LOG=/var/log/disk-cleanup.log          # the job appends "<ISO time> done" on each run
ERR=/var/log/disk-cleanup.err.log
STATUS=/var/run/disk-cleanup.status    # the job writes its exit status here
now=$(date +%s)
prev=$(cat "$WATCH_DIR/prev" 2>/dev/null || echo "$now"); echo "$now" > "$WATCH_DIR/prev"
[ -f "$WATCH_DIR/err-start" ] || wc -l < "$ERR" > "$WATCH_DIR/err-start"

free_gb=$(df -Pk / | awk 'NR==2{print int($4 / 1048576)}')
[ "$free_gb" -lt 10 ] && { echo "ISSUE: free space ${free_gb} GB"; exit 1; }
code=$(cat "$STATUS" 2>/dev/null)
[ -z "$code" ] && { echo "ISSUE: the job has not reported a status"; exit 1; }
[ "$code" != 0 ] && { echo "ISSUE: the job last exited $code"; exit 1; }
ran_recently=$(find "$LOG" -mmin -1500 2>/dev/null)
# A gap since the previous poll means the machine slept; the scheduler runs the job again after wake.
[ $((now - prev)) -lt 900 ] && [ -z "$ran_recently" ] && { echo "ISSUE: no run for over 25 h"; exit 1; }
new_err=$(tail -n +"$(( $(cat "$WATCH_DIR/err-start") + 1 ))" "$ERR" | head -3)
[ -n "$new_err" ] && { echo "ISSUE: new error output: $new_err"; exit 1; }
echo "free=${free_gb}G errors=0"
```

## A deployed service (health and errors)

```bash
#!/bin/bash
set -u
code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 https://<service>/health)
[ "$code" != 200 ] && { echo "ISSUE: health check returned $code"; exit 1; }
# Count, never print, what the logs hold: use the team's read-only log query, bounded to the last 10 minutes.
errors=$(<read-only log query that prints the count of error lines in the last 10 minutes>)
[ "$errors" -gt 0 ] && { echo "ISSUE: $errors errors in the last 10 min"; exit 1; }
echo "health=200 errors=0"
```
