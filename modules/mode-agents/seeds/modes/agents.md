# Mode: unattended agents

Agents here run with nobody at the keyboard. Each is defined in `agents/<name>.yaml` (a control file: changing it waits for an approver), acts under its own tracker identity, holds no approver role (the health check fails otherwise) and has no credential for anything it must not do: that, not a hook, is the backstop.

## The tick

A timer outside any session starts a tick on an interval (`loop/agent-loop.sh`, installed per platform in the docs). The tick is deterministic code: pause file, pickup of items assigned to the agent (open change requests, for the review agent), claim, a worker started through the agent's `launch` program up to its `cap`, items waiting on a chat answer left alone, items at ready for release left for a person, and one word written to `.trampo/agents/agent-<name>.last` when nothing happened. Every judgement goes into the worker the tick starts.

## The foundation

Every agent goes through `core/scripts/agent.py`: a definition started with `agent.py new <name> <kind>`, a timer that runs `agent.py run <name>`, a tick that opens with its beat and pause, starts workers under its cap, tells a person at most once per subject, says "not a pass" whenever it could not do its job, and writes the ledger and candidate lessons through the write rules. Security, then quality, then velocity. The contract is in the docs (`docs/agents.md`).

## The card agent

Works items assigned to it, from the entry point their state gives, with the card mode's rules. It asks a person only through the ask slot, into the item's own thread, and the item waits. It never merges, approves, moves an item to done, reads production data or creates an item: an item it needs is a draft from `/trampo-planning:write-task-description` in `sessions/<item>/` and one ask on the item's thread, and a person creates it. Its last act on an item is ready for release.

## The agents monitor

Each tick: is each watched agent alive (a tick within twice its interval), moving (a worker with no report past `stuck_hours`), tidy (nothing uncommitted or unshared past `dirty_hours`), and unpaused. It acts on the one highest finding and posts it once a day. It never edits an agent's definition on its own.

## The release monitor

After an item is done it reads the checks of the systems the definition lists for `window_hours`, writes `sessions/release-monitor/<item>.md`, and posts only a failing verdict. No checks reported counts as failing. The window opens at the item's production deploy when the code-host slot answers `deploys` from the team's own flow, and a FAIL names the last good build; an item with no deploy within `undeployed_days` of done (14 by default) is left unwatched and a person told once. A team without that step watches from the tick that first sees the item done.

## Card triage

Sweeps new alerts, known issues and unassigned items, grades each against the team's approval rules, drops anything that touches data, money, credentials, secrets, infrastructure, cloud or schema changes or production writes, drafts small items from the template, and shows the drafts. On a recorded approval naming the draft it creates the item, assigned to the agent, in the active sprint or one of the next two. It never creates an item on its own call.

Each draft's body comes from `/trampo-planning:write-task-description` (a task or a bug) or `/trampo-planning:write-acceptance-criteria` (a story); the drafts still wait for the same approval.

Before a draft is shown, the core `readiness` skill runs on that draft alone: its capability checks and a walk of its steps to done. The checks and the remaining questions, each with a default, go in the draft's Readiness block, so the approval that creates the item answers them. A question only a person may decide (a boundary move, anything irreversible, money, production data, an outside party's cost) stays a question in that block, never a default.

## Test-environment writes

Production reads (rule in `AGENTS.md`) never happen in an unattended agent. A write to a test environment needs no ask per write, on these terms.

- Each write names its item, and its undo is recorded with it in the item's record before the next step.
- A write that others see is announced to every worker that reads it, with its window, and restored afterwards.
- A denial is one ask, never routed around with another tool or path.
- Secrets are never printed, logged or committed.
- A write that names no item is not covered by this rule. A team that wants it gated lists a pattern for it under `gated_commands:` in `workspace.yaml`, with its backstop.

## The review agent

Reviews each open change request the code-host slot lists (never its own), one worker per change and head commit under its `cap` (a push that moves `head` gets a fresh review; an adapter that gives no `head` is said once on the change and told to a person), with the review mode's rules and the team's accepted standards in `memory/review/`. The `launch` program prints the worktree it made for the change as its last line. A worker writes one findings file and the diff inside that worktree or `sessions/<review>/`, never as a link, and reports `reviewed` or `not-reviewed`; a file anywhere else is not read and the change is not reviewed; the tick's code applies the evidence rules, repeats and the team's suppressions (never to a security finding) and posts the summary and what passed. A finding left undecided when the change closes counts as ignored; a rejected BLOCKER, more than `max_comments` on one change (the agent pauses itself) and a change waiting past `intake_hours` are told to a person. A change it could not review (the worker did not start, did not report within `review_minutes`, or said why it could not) gets "Not reviewed, this is not a pass" on the change itself and is tried again a day later; silence never approves. A code host that does not answer is told to a person once a day. It writes each finding it posted, and each one a person accepted or rejected, to the ledger, so `event.py stats` counts the accept rate. A person's rejection or correction becomes a candidate in `memory/review/lessons.md`, which a person accepts or declines; it never accepts one itself. Security, then quality, then velocity: a security finding is never downgraded or dropped to save time. It never approves, merges, pushes to a change or resolves a finding.

## What a worker loads

A worker started in a worktree outside the workspace loads the plugin's hooks only when the plugin is enabled for that session. The gate hook finds its workspace through the binding the run's dispatch writes in the machine's config folder, and `run.py state` says per worker whether the gate hook was seen. Sub-agents a worker starts are not known to load the hooks; the sandbox and the missing credentials are the backstop.
