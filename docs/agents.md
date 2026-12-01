# Setting up a controller and unattended agents

Every step runs against the mock adapters first, so a team can see the whole loop before it connects a real tracker or chat.

## 1. The workspace and the mocks

Run the core `setup` skill. It asks its questions one at a time, shows one summary, and builds the workspace on the person's typed agreement to it: the control files, the founding approval, the first commit and the first share. Nobody types a command. At the slots step choose the mock: it copies `core/mocks/slot` over every slot and points them at one shared folder (`slots/mock-home`, first line). Check any adapter, mock or real, with `python3 core/scripts/slot_contract.py <workspace>`; it names each verb an adapter fails.

## 2. A person who can say yes

List the approvers in `workspace.yaml` under `approvers:`. An agent is never listed: the health check fails a name that is both. Run `python3 core/scripts/doctor.py <workspace>`.

## 3. An epic run (controller)

1. Install `mode-run`. Open a session of kind `run` named for the epic.
2. Create the items in the tracker with their `needs:` links.
3. Run the readiness skill: it looks facts up, proves capabilities with read-only checks, asks every remaining question once with a default, and writes `sessions/<run>/readiness.md` with `Verdict: READY` on its first line. The skill ships in the core, and the card mode runs it on one card at intake and card triage on each draft: the checks and a walk of that item's own steps, its questions in one numbered list with a default each, and the verdict in the Readiness block of the card's record or the draft. The full file is written for a card only when it has a production data step, a new repository, role or secret, or an approval from outside the team. No script reads that block. A run is named for its epic, never for one of its items: each worker may write its item's `sessions/<item>/` folder, so `plan`, `write` and `dispatch` refuse a run named after an item, and an item whose folder holds a run.
4. `python3 core/scripts/run.py --ws . --run <run> plan <items>` prints the steps. Show them to the owner and wait for the word to go.
5. Each host a worker may dial is listed by its full name under `run: allowed_domains` in `workspace.yaml`, and the production hosts under `run: forbidden_domains`. Dispatch and the health check refuse a wildcard and any host on or under a production one. The readiness record gives each item its own hosts under `## Hosts`, one line per item (`- <item>: <host>, <host>`, or `- <item>: none`), and the worker's sandbox allows exactly those. The folders under `run: credential_dirs`, where people keep their own cloud and service credentials, are neither read nor written by any worker. Each worker starts with the variables under `run: credential_env` (`NAME=value` lines, written into its settings, so the spawn check refuses a start without them), and before every start dispatch runs the credential probes described under The backstop.
6. The code repository must be listed under `repositories:` in `workspace.yaml`, and when it is listed by address, the person's copy must sit inside a folder they wrote in their `areas` file; dispatch refuses any other folder, the workspace itself and any folder that holds the workspace or the home folder.
7. For each free item: make a worktree and branch, write the brief from `templates/brief.md`, then `run.py dispatch <item> --brief <file> --worktree <dir>`. Type the command it prints. Record the move with `run.py write`.
8. Each tick: `run.py state`, read reports, `run.py confirm <item>` when a worker reports, `run.py follow` to move the tracker, share with `sync.py`.

### Four one-time steps before a worker can start

Each is done once per machine by the person whose machine it is, at their own terminal. No session and no agent does any of them for the person, and a background start stops at each one that is missing, with nobody there to see the prompt.

1. **Trust the code folder.** Start the runtime in the code repository once and accept its trust prompt. Missing, the start says "Added folder not trusted".
2. **Accept the bypass notice.** The printed command starts the worker with `--permission-mode bypassPermissions`, and the runtime shows a one-time warning for that mode. Start the runtime once with that mode, read the warning and accept it. The worker's sandbox file, which dispatch writes, is what limits it after that.
3. **Trust the workspace folder.** Start the runtime in the workspace folder once and accept its trust prompt. Missing, the start says "Workspace not trusted".
4. **Write your areas line.** The file `areas` in the product's folder under your own config folder (`$XDG_CONFIG_HOME/trampo/areas`, or `~/.config/trampo/areas` when that variable is not set) lists, one full path per line, the folders where your copies of the team's code live. You write it by hand. A session's write to it is refused, because it says where a session may work.

After typing a printed start command, run `run.py state`: an item reads "start command printed, no worker session has opened for it" until the worker has opened its session. If it stays that way, look at the runtime's own list of background sessions for the prompt that stopped it.

What a worker loads: the core plugin, named in the printed command by its folder, so its hooks load whether or not the plugin is installed for that session. The worker may write its own ledger and sitting state in the workspace, never the records an answer is read from and never the runbooks: its close-out stages system facts in `sessions/<item>/runbooks/<system>.md`, and, once the card's session has ended, a step outside the sandbox (the card agent's tick at ready for release, or the controller's `run.py confirm` once QA passed) appends them to `runbooks/systems/` under a dated heading and records each in the ledger. Each staged file is opened without following a link and must be a regular file with one name and at most 64 KB; that, flows, front matter and new runbooks are refused and told to a person once.

Also: the sandbox and flags in the printed command, the hooks only if the plugin is enabled for its session, and the gate hook applies in its worktree through the binding dispatch writes. In a worker's session (bypass mode), the gate hook's worker guard flags four things: a recursive delete on a path that starts with a variable, a kill by pattern, a write to another item's record under `sessions/`, and a call that changes or drops a variable of `run: credential_env` or names a folder of `run: credential_dirs`. It starts as `worker-guard: log` under `hooks:`, writing each hit to `.trampo/state/hook-log.jsonl` and letting the call run; a team sets it to `block` once the hit rate is known. `run.py state` says per worker whether the gate hook was seen. Sub-agents a worker starts are not known to load hooks.

## 4. The card agent

1. In its own clone, set the git user name to the agent's name. That is the identity the tracker and the grants see.
2. Write `agents/<name>.yaml` (kind, assignee, cap, interval, launch, stop), a `launch` program that starts one worker for an item, and a `stop` program that ends the worker on an item (same arguments). The tick runs `stop` only for an item it launched itself, by its record in `.trampo/agents/`, when that item is reassigned away from the agent; with no `stop` program, or one that fails, it tells a person once that the worker may be still running. These are control files: an approver says yes to them, naming `agents/` with its slash or the file's path ("Yes, change agents/card.yaml"). The word "agents" alone does not count.
3. Assign an item to the agent (`tracker assign <id> <agent>`). With the agents mode's gates in place this waits for an approver's yes, as creating an item does. Run `python3 core/scripts/agent.py --ws . tick <name>`: it claims the item, starts the worker, and writes one word when idle.
4. When a worker has asked a person something and cannot go on, it says so with `python3 core/scripts/agent.py --ws . wait <name> <item> <key>`, where the key is the one its question was asked under. The item stays the agent's and still counts in its cap: an agent with a cap of 1 holds that one item and claims no other. Only a reply from someone on the approver list ends the wait and starts the worker again. Anyone else's reply is noted in the tick's output and the wait stays. A reply that asks back (one holding a question mark) is not an answer: the wait stays, and the tick says who asked back on which question in its output and tells a person once, without quoting the reply. The `wait` command leaves a word for the tick and changes no state itself: the next tick that is neither paused nor damaged checks that the agent still works the item and that the question was asked, then moves the item to its waits. A session cannot edit the agent's state files by hand.
5. Install the timer (below). Pause with `agent.py pause <name>`, resume with `resume`.

### An example launch program and worker prompt

The tick runs the `launch` program from the workspace folder with two arguments, `--` and the item's id, no input, and a limit of two minutes. An id that could read as an option or a path (a leading `-`, a `/`, a space) is never passed, and neither is one whose `sessions/<id>/` folder, which its worker may write, would be a folder kept by others: `agents` or `release-monitor` in any case, the name of an agent in `agents/`, or a run's folder. One `sessions/<id>/` folder belongs to one launcher at a time, so an id that another agent holds (working, waiting or launched) or that a run has dispatched and not yet finished is refused too: two workers on the same folder could each leave words the other's tick would apply. The item is left alone, unclaimed, and a person is told once. `collides` in `run.py` is the one check, and a run's plan, item records and dispatch refuse the same ids. Exit 0 means a worker started. It only starts the worker and returns; it does not wait for it. The program runs with the variables under `run: credential_env`, and while a credential probe does not hold (The backstop) the tick claims and starts nothing: it checks the probes once, before its first claim, tells a person once until they hold again, and checks again next tick.

```sh
#!/bin/sh
# agents/launch-<name>.sh ITEM: start one background worker for the item and return
set -eu
[ "$1" = -- ] && shift
item=$1
ws=$(cd "$(dirname "$0")/.." && pwd)
prompt="$ws/agents/worker-prompt.md"
cd "$ws"
env -u CLAUDE_CODE_CHILD_SESSION claude --bg "Item $item. $(cat "$prompt")" \
  --permission-mode bypassPermissions --disallowed-tools AskUserQuestion \
  --plugin-dir <the core plugin's folder> --settings <a settings file with the sandbox on>
```

The worker prompt (`agents/worker-prompt.md`), a starting point to make your own:

```text
You are the card agent <name>, working one tracker item with nobody at the keyboard.
Run the card skill for the item named above and follow modes/card.md.
Never merge, approve, release, or move an item to done: stop at "ready for release".
When you need a person, ask through the ask-a-person slot, park the session, and stop.
A refusal stops the item: when a hook, the sandbox or a permission refuses a command, park with the exact command.
Never reach the same effect through another tool, a script, a peer or a plugin or MCP tool, which run outside the sandbox.
You never read production: a step that needs a production read is an ask in your report, never attempted.
Done when the item's "Done when" is stated with its evidence, or a clean park is stated:
what is missing, who owns it, and what resumes it.
```

Both files sit under `agents/`, so they are control files: an approver says yes to each change. For a worker that works in a code repository, use the command `run.py dispatch` prints in place of the `claude` line: it writes the sandbox and binds the worktree.

### How an agent's own copy keeps up with the team

An agent works in its own clone of the workspace, like a person. A tick runs `sync.py` only when the agent's state changed, and once an hour for its beat; an idle tick in between does not sync. The agent's definition, its launch program and every later change to them reach that clone only when it is synced, so run `python3 core/scripts/sync.py <workspace>` there after the definitions are approved and shared, and on a timer of its own after that (the same kinds of timer as below, a few minutes apart from the tick). A worker's session start also syncs in the background.

### What the team sees of an agent

Each tick writes the agent's pool, waits, pause and last beat to `sessions/agents/<name>.json`, a tracked file, and shares it: one commit named `agent <name>: state` when something changed, none when nothing did. An idle agent shares its beat once an hour, so a quiet agent adds at most one commit an hour. A monitor in another clone syncs and reads that file, and allows the extra hour before it calls a loop stopped. The working copy under `.trampo/agents/` stays in the agent's clone.

### Tracker state words

The scripts read five words from the tracker slot, exactly as written: `open`, `in progress`, `in review`, `ready for release`, `done`. The card agent picks up `open` and `in progress` items assigned to it, leaves `ready for release` for a person, and never writes `done`. A tracker with other words maps them in the slot program.

### Every write re-reads who holds the item

An agent writes to a tracker item only while it still holds it: right before each write the item is read again (`tracker read`), and the write goes through only when the item is assigned to the agent and is `open`, `in progress` or `in review`. The tick does this before it claims an item or starts a worker on one, and `slot.py` does it for every `claim`, `assign`, `move` and `comment` made in a clone whose git user name is an agent's (its `assignee` or its name), which is every write its workers make. So a person's takeover holds from the moment they reassign the item: the worker's next write is refused, and the next tick stops the worker through the `stop` program. `not_ours` in `agent.py` is the one check, and a test fails when the tracker contract gains a verb nobody has classified or when agent code writes to the tracker any other way.

## 5. The monitors

Write `agents/<name>.yaml` with `kind: monitor` and `watches:`, or `kind: release` with `systems:`. Install a timer for `agent.py run <name>`. A monitor can watch the review agent as it watches the card agent.

When the release monitor opens an item's window depends on the team's flow. A team whose code-host program answers the optional `code-host deploys <item>` (the production deploys of the item's change, each with its time, build and the last good build before it; contract in `protocols/slots.md`) gets the window opened at the latest deploy, and a FAIL that names the last good build first, so the notice's length cap never cuts it. An item with no deploy yet is `NOT LIVE` in its record and opens no window; it is asked about each tick for `undeployed_days` after done (14 by default: a team whose release train runs fortnightly or monthly sets it longer in the definition), then left unwatched, and a person is told once that no production deploy was reported, with "This is not a pass". A team that leaves the verb out (exit 3) keeps the window opening at the tick that first sees the item done. The answer is checked before use, and one that cannot be used, a failed call or no answer opens the window at that tick, as without the step, and a person is told once. `python3 -B <core>/scripts/slot_contract.py . --slot code-host` passes either way, with a note when the step is left out.

To try a monitor without telling anyone, add `--dry-run`: `agent.py --ws . monitor <name> --dry-run` prints each notice as `would tell: ...`, posts nothing through the ask slot, writes no record and shares nothing. The card agent's and the review agent's ticks have no trial form, since a tick starts workers.

## 6. The review agent

Start its definition with `agent.py --ws . new <name> review`: `assignee:` (the name the code host shows on the agent's comments), `cap`, `interval`, `review_minutes` (60), `intake_hours` (2), `max_comments` (20) and `launch:`, a program that starts one review worker for a change request (its argument is the review reference) and prints, as the last line of its output, the absolute path of the worktree it made for that change. Install a timer for `agent.py run <name>`. Give the agent's code-host account permission to comment and nothing more: no approve, no merge, no push.

Each tick lists the open change requests through the code-host slot and starts a worker for each one the agent has not reviewed, never its own. The worker follows the `review-agent` skill: it reviews with `mode-review`, writes one findings file and posts nothing, then runs `agent.py --ws . reviewed <name> <review> --findings <file> --diff <file>`, or `agent.py --ws . not-reviewed <name> <review> <why>`. That word is left for the tick and nothing is posted from the worker. The next tick that is neither paused nor damaged takes it: a paused agent, or one whose state is damaged, posts nothing, and the word waits until a person resumes it or repairs the state, so keep the findings file, the worktree and the diff until then. The tick's code applies the evidence rules, drops a repeat of an open finding or of one a person rejected on unchanged code, applies the team's suppressions (`memory/review/suppressions.md`), then posts a summary (never an approval) and what passed. The tick records the worktree the launch program printed and checks the evidence there, whatever folder a worker names. It reads the findings file and the diff only from inside that worktree or `sessions/<review>/`, each opened without following a link, a regular file with one name and at most 8 MB, because the tick runs outside every sandbox and would otherwise read and post whatever file a word named. A file anywhere else, one it cannot read, or a launch program that printed no worktree (a missing folder, a relative path, the workspace, the home folder or one holding them) is "not reviewed", and nothing of the file is posted. A change it could not review gets "Not reviewed ... This is not a pass" on the change and is tried again a day later.

People decide a finding by replying on the change with `accept <finding id>` or `reject <finding id>: <why>` (`correct` and `overrule` count as reject); a finding a person resolves without a word counts as accepted. Only someone other than the change's author decides: the author's word, like the agent's own, is not counted, because a rejected finding is not raised again on unchanged code. A security finding is never dropped as a repeat, as rejected or by a suppression: once it passes the evidence rules it is posted. Each finding and each decision is a `finding` line in the ledger, and `event.py stats` prints the counts and how many of the decided findings people accepted. A finding still undecided when the change closes is counted `ignored`. A rejected BLOCKER is told to a person. A rejection becomes a candidate in `memory/review/lessons.md`, with the person's reason and no account name. A person accepts it, by rewriting it as a standard in the review category, or declines it; the agent never does either.

A change is reviewed once per head commit: the code-host slot's `list` and `status` rows carry `head`, and a push that moves it gets a fresh review. An adapter that returns no `head` cannot show a push, so after the first review the agent says once on the change that later pushes cannot be re-reviewed and tells a person through the ask slot; fix the adapter.

Guards, each told to a person through the ask slot: more than `max_comments` of the agent's comments on one change pauses the agent until a person resumes it; a change whose head waits past `intake_hours` for a free worker is told once per head.

## The agent contract

Every unattended agent goes through the same foundation in `core/scripts/agent.py`, so a new one (the security agent next) starts from it instead of copying another agent.

- **A definition.** `agents/<name>.yaml` names its `kind` and the fields that kind takes. `agent.py --ws . new <name> <kind>` writes one with the defaults. It is a control file: an approver says yes to it.
- **One command for the timer.** `agent.py --ws . run <name>` runs the tick of the definition's kind, under `agent-loop.sh`'s lock, so two ticks never overlap.
- **A tick is deterministic code.** It opens with `begin` (the definition, the beat the agents monitor reads, the pause a person set, and a check of its state files: one that cannot be read ends the tick as `damaged`, touching no state and telling a person once, until a person repairs or removes it), starts workers through `start` (the definition's `launch` program, one unit each, under `cap`), shares its state through `share` (one commit when something changed), and ends with `finish` (one word when nothing happened). Every judgement is in the worker it starts.
- **A person is told, never left to notice.** `tell` sends through the ask slot at most once per subject in a window. Anything the agent could not do (a slot that did not answer, a worker that did not start or report, missing data) is said, with "This is not a pass": silence never approves. Every notice is one line of at most 300 characters that names the agent, what the notice is about, its state and why: no item body, comment, reply or check payload goes in, because a notice reaches more people than the item. `notify` in `agent.py` is the one sender, the runbook refusals included, and a release watch record holds the same: the item, its verdict and one line per failing check. A worker's own notice or question through the ask slot is held to one line (a question adds at most five option lines) by `slot.py`, under the agent's name.
- **It records.** `ledger` writes the session ledger; `candidate` adds a memory entry through the write rules (the journal on a shared folder, a commit on git) that a person accepts or declines. An agent never accepts its own lesson.
- **It never** approves, merges, releases, creates a tracker item on its own call, reads production, or holds an approver role: its account lacks the credential, which is the backstop.
- **Its state is out of every worker's reach.** A worker's sandbox may write `.trampo/state/`, so every file an agent keeps (its pool, waits, notices told, reviews, intake, beat, pause, last word and the timer's lock) lives in `.trampo/agents/`, which no worker's sandbox may write, and `kept` in `agent.py` is the one place that names that folder. The runbook refusals already told (`runbook-refusals.json`) live there too, so a worker cannot silence those notices; a worker's own close cannot write that folder and leaves the telling to the tick or the controller. A worker's word (`wait`, `reviewed`, `not-reviewed`) is left in `sessions/<item>/agent-words/<name>/` and changes nothing until the tick has checked it. The tick reads an item's words only from that item's own folder, which no other item's worker may write, so a worker can speak only for its own item; start a review worker's sandbox under the review reference the tick passed to `launch`, or its word cannot be written. The folder is in that worker's reach, so the tick opens it and each word without following a link: a linked folder, or a word that is a link, a hard link, not a regular file or over 64 KB, is never read or removed and is told to a person once. A word is removed only once the tick has applied it and saved its state, so a tick that stops halfway loses none, and a findings file that cannot be read or makes no sense is "not reviewed" for that change alone. Ignore `.trampo/agents/` in git as `.trampo/state/` is. A workspace from 0.6.0 has its files, and its `runbook-refusals.json`, moved there once, by the first tick, `pause` or `resume` after the upgrade, each copied into a fresh file; one that is a link or a hard link is left behind unread, and a file that appears in `.trampo/state/` after the move is never read.
- **Security, then quality, then velocity.** A security finding or alarm is never dropped, downgraded or delayed to save time or noise.
- **A new kind** is a module in `core/scripts/` with `tick(ws, name, now)` and `FIELDS` (the definition's fields with defaults), named in `agent.py`'s `KINDS`, plus a skill under `modules/mode-agents/skills/` for its worker. `review_agent.py` is the worked example.

## Installing the timer

The timer is outside any session and runs `modules/mode-agents/loop/agent-loop.sh <workspace> <verb> <name>`; the script holds a lock so a slow tick never overlaps the next.

- macOS: a launchd agent with `StartInterval` set to the interval in seconds and `ProgramArguments` the script and its three arguments.
- Linux: a systemd user timer (`OnUnitActiveSec`) with a service that runs the script, or a crontab line.
- Windows: a Task Scheduler task that repeats at the interval and runs the script under a POSIX shell, or `agent.py` directly.

## The backstop

An unattended agent has no person to ask, so each gated action names a backstop outside the hook: a credential its account does not hold, or the other system's own approval step. Setup asks for one per gate and the health check warns while one is missing, and keeps warning while one is recorded as "nothing yet", "none" or the like.

Where workers hold cloud or service credentials, the backstop is proven before every start, never only named. Under `run:` in `workspace.yaml`, `credential_env` gives the variables that point a worker's tools at credentials reaching the test accounts only, `probe_must_pass` lists commands that must exit 0 with those variables (the test account answers) and `probe_must_fail` lists commands that must exit non-zero with them (a production account does not). Each probe is one program and its plain arguments, run from the workspace with a limit of a minute; one that cannot run proves nothing. `run.py dispatch` and every agent's start run them, and any probe that does not hold starts no worker. The health check fails a `credential_env` line that is not `NAME=value`, and a `credential_env` with no probe of either kind. Write the must-fail probe against the same service as the must-pass one, so a network fault fails the must-pass probe instead of passing the must-fail one. The probes run outside any sandbox, so the folders under `run: credential_dirs` are open to them.

## A control-file commit made outside a session

A person who changes a control file at their own terminal has no recorded approval for it, so the boundary check refuses every later push from a session in that clone. An approver settles it in a session: they are shown the commit (`git show <commit>`), type their agreement naming it by at least seven characters of its id ("Yes, I approve commit 1a2b3c4"), and the assistant runs `python3 core/scripts/prepush.py adopt <workspace> <commit>`. The record covers that one commit. It is refused for anyone who is not an approver, for a reply that came through the ask slot, and for an agent: approving stays on the list of things no agent does.

## Skills in the workspace

A file under `.claude/skills/` is a control file. A write there waits for an approver's agreement naming it as `skills/<name>` (or by its path); the name alone does not count, because a skill may be called by an everyday word. A skill's name is lower-case letters, digits and hyphens, three characters or more. One command changes one control file.

## Standing grants: who writes one

An approver decides a grant; the assistant drafts it and writes it only on that approver's typed yes naming `memory/shared/grants.md`, as for any control file. The entry is a second-level heading with a date, then `Gate:`, `Scope:`, `Holder:` and `Approved-by:`, and where they apply `Target:`, `Ceiling:`, `Expires:` and `Reviewed:`. `Holder:` is a way of working (a kind of session such as `triage`), one session id, or `any`. It cannot name a person: who may act under the grant is whoever runs a session of that kind inside the scope. It stands once it is on the team's branch.

## Other files people ask about

- **The earlier-sessions folder** (first load of the runbooks part): any folder the person names that holds the runtime's own session transcripts, read as every `*.jsonl` file under it, one JSON object per line with the message under `message.content`. Only names and counts of tools, connectors, skills and programs leave it; no prompt, reply, path or result does.
- **The handover file** (`incidents/HANDOVER.md`, triage part): three headings, `## Dated items`, `## Undated items` and `## Tooling defects`, one line per item. The person handing the rota on rewrites the whole file each time; nothing is appended.
- **The first push to an empty shared repository**: setup makes it. Give setup the address of a repository that exists and has no branch yet; its build makes the first commit, which carries the founding approval, and the first share. If the share did not go through, arrange what it names (the address, an empty repository, write access) and ask the assistant to share again (`setup.py <workspace> share <address>`). The boundary check lets the first push of the team branch through, because there is no team copy yet for a change to get past.
