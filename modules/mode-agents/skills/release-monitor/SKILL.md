---
name: release-monitor
description: Watch each finished item's systems after its release and post only a failing verdict. Use for a release-monitor tick.
---

Run `python3 ${CLAUDE_PLUGIN_ROOT}/../../core/scripts/agent.py --ws . release <monitor>`. It reads the monitoring slot's checks for the systems the definition lists, keeps one record per item under `sessions/release-monitor/` (WATCHING, FAIL or PASS) and posts only a FAIL. A system that reports no checks is a FAIL: unknown is not passing. It reads checks, never production data. It watches an item once, until its PASS or FAIL, from its production deploy when the code-host slot answers the optional `deploys` step, and a FAIL then names the last good build; an item not live yet opens no window, and one still not live after the definition's `undeployed_days` (14 by default) is left unwatched and a person told once. Without the step, or when its answer cannot be used (said once), it watches from the tick that first sees the item done. Items already done at its first tick were released before it started and are not watched.
