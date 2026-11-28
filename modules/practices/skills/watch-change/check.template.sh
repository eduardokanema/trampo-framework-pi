#!/bin/bash
# One check of the change being watched. Runs every poll, so keep it fast and read-only.
# $WATCH_DIR is the monitor folder, for state between polls. Problem: print "ISSUE: <what is wrong>" and exit 1. Healthy: exit 0, last line a short summary (free=54G, errors=0).
set -u
echo "ISSUE: check.sh is still the template, write the checks for this change"
exit 1
