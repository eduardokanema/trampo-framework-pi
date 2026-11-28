# Changelog

What changes for a team using Trampo, newest first. The format follows Keep a Changelog. The reasons behind each
change are in `docs/decisions.md`. An entry marked (gap filler) or (new) is this product's own and not the practice it
was built from. Unless an entry says more, upgrading means setting `core_version` in `workspace.yaml` to the new version.

## [0.6.0] - 2026-11-28

### Added

- An unattended review agent in `mode-agents` (new). `agent.py review <name>` lists the open change requests through the code-host slot and starts one review worker per change, never on its own, under a cap; the worker follows the new `review-agent` skill and the `mode-review` rules. It comments and never approves, merges, pushes or resolves. A change it could not review (the worker did not start, did not report within `review_minutes`, or said why) gets "Not reviewed ... This is not a pass" on the change and is tried again a day later; a code host that does not answer is told to a person once a day. Silence never approves. A push that moves a change's head commit gets a fresh review. Set it up from `docs/agents.md` section 6.
- People decide the agent's findings by replying `accept <id>` or `reject <id>: <why>` on the change. Each finding posted and each decision is a `finding` event with a `--verdict` (`posted`, `accepted`, `rejected`, `not-reviewed`) in the ledger, and `event.py stats` and `report` print the counts and how many of the decided findings people accepted.
- A rejection or correction becomes a candidate in `memory/review/lessons.md` (new seed, with its row in `memory/review/review.md`). The agent never accepts one: a person does, by rewriting it as a standard. Copy the two review seeds into the workspace when you upgrade.
- A planning part, `trampo-planning` (new). `write-epic`, `write-task-description` and `write-acceptance-criteria` draft an epic and its items, a task or bug description, and acceptance criteria, and each sizes its draft with `estimate-story-points`, which only proposes. They show drafts and never create or change anything in a tracker. The team's house style (item types, point scale, planning window, markup) is read from the file its CLAUDE.md or AGENTS.md names, else from the default `house-style.md` in the part. It needs nothing: no core, no slot, no mode.
- A practices part, `trampo-practices` (new). `reproduce-first` reproduces a bug before it is fixed, `code-principles` weighs design principles in a set order, `watch-change` watches a change after it lands (its state under `~/.claude/state/watch-change/`, `WATCH_CHANGE_HOME` moves it; only flags Linux and macOS share), and `grill-me` questions a plan until every decision in it is agreed (written after the grilling skill by Matt Pocock, MIT licence, credited in `NOTICE`). It needs nothing: no core, no slot, no mode.
- The modes call these skills as required steps, and a part ships only skills a mode calls, directly or through another skill it ships (owner decision 2026-11-28). Card mode: `write-acceptance-criteria` or `write-task-description` drafts the corrected text when the premise check finds a discrepancy, `reproduce-first` is a bug's first slice, and `code-principles` chooses between fixes and backs every build brief's reuse step, and `watch-change` watches a change whose failures only show over time. Triage drafts its items with `write-task-description`. Agents: card triage drafts with `write-task-description` or `write-acceptance-criteria`, and an item the card agent needs is a `write-task-description` draft. Epic run: readiness tests a plan with `grill-me`, then drafts a run's missing items with `write-epic`, `write-acceptance-criteria` and `write-task-description`. The card mode now depends on `trampo-planning` and `trampo-practices`, the run mode on both, and the triage and agents modes on `trampo-planning`: install them with `claude plugin install trampo-planning@trampo` and `claude plugin install trampo-practices@trampo`. Setup reads each chosen mode's declared dependencies: lite, or a full setup that chooses a mode, is refused while a part it declares is missing, and the refusal names the install command. A workspace's mode files are not rewritten on upgrade: existing teams copy the new lines from the seeds into their own `modes/card.md`, `modes/triage.md`, `modes/agents.md` and `modes/run.md`.

### Changed

- Code-host adapters need to return `head`, the change's head commit, on `list` and `status` rows (the contract check now requires it; the mock adapter has it, with `sim-push` to move it). The review agent keys "already reviewed" on the review and its head. An adapter with no `head` is said once on the change and told to a person, and pushes after the first review go unreviewed until it is fixed.
- The review agent's worker writes one findings file and posts nothing: `agent.py reviewed <name> <review> --findings --worktree --diff` runs the evidence rules in code and posts a summary (never an approval) and what passed, so a worker cannot post past the checker. Matching the reference review: a repeat of an open finding (same path and category, within 3 lines) is dropped; a finding a person rejected is not raised again on unchanged code; a finding still undecided when the change closes is counted `ignored` (a new `--verdict`); a rejected BLOCKER, a change waiting past `intake_hours` for a review, and more than `max_comments` of the agent's comments on one change (it pauses itself) are told to a person; a candidate lesson names no account. New review seeds `memory/review/standards.md` and `memory/review/suppressions.md`; `review_check.py --suppressions` applies the table, never to a security finding. Copy the review seeds when you upgrade.
- The agent foundation: every agent goes through shared code in `agent.py` (`begin`, `start`, `tell`, `ledger`, `candidate`), `agent.py run <name>` runs any agent by its definition's kind (point timers at it), and `agent.py new <name> <kind>` writes a definition with its kind's fields. The contract is in `docs/agents.md`, "The agent contract"; the review agent's code moved to `review_agent.py` as its first kind built on it. The release monitor now honours a pause.
- Security, then quality, then velocity: `review_check.py` posts a security finding over the post cap, and the review mode never downgrades or leaves out a security finding to save time; one the evidence rules drop goes into the summary as unchecked.
- Launch and stop programs get `--` before the item's id (start them with `[ "$1" = -- ] && shift`), and an id that could read as an option or a path (a leading `-`, a `/`, a space) is never passed to either: the card agent leaves that item alone and tells a person once.

### Fixed

- The release monitor takes up each done item once: an item that ended as a PASS is no longer watched again on the next tick, so a later failure elsewhere does not FAIL it.
- The release monitor's first tick no longer watches every item in the tracker's history, which made one failing system FAIL all of them: it watches only items done after it started. The tracker's rows carry no done time, so a lookback window is not offered.
- The card close-out's runbook step works for a sandboxed worker without opening `runbooks/` to it: the worker stages system facts in `sessions/<item>/runbooks/<system>.md`, and the card close, the controller's `run.py confirm` once QA passed, or the card agent's tick at ready for release appends them to `runbooks/systems/<system>.md` under a dated heading, once, as a journal write in the ledger. Promotion waits until the card's session has ended, and opens each staged file without following a link, on the descriptor: a link, a hard link, anything but a regular file, a file over 64 KB, a flow, front matter or a new runbook is refused and told to a person once. The worker sandbox never holds the runbooks.
- An approver's question back on a waiting item no longer ends the wait and restarts the worker on a guess: a reply holding a question mark keeps the wait, shows in the tick's output and is told to a person once.
- A card item reassigned away from the agent while its worker runs no longer leaves that worker running unseen: the tick runs the definition's new `stop` program with the item, and with none (or one that fails) tells a person once. It stops only items it launched, read from its record in `.trampo/agents/`, outside every worker's sandbox, never from the pool a worker could write.
- A damaged agent state file no longer reads as empty, which restarted a wait without its answer and repeated notices: the agent stops on it (`damaged`), changes no state, takes no answer off the ask slot, `wait` or `reviewed` refuses when it would read the damaged file, and it tells a person once until the file is repaired or removed.

### Known differences

What the practice this was built from does and 0.6.0 does not do yet, with the release that brings it. Until then a team
that wants the rule keeps it by hand, in its own `CLAUDE.md` or `AGENTS.md`.

- Next, in 0.6.x, security first:
  - Production reads run only through the redacting monitoring slot, in a person's session or its read-only helper, never
    in a sandboxed or unattended worker. A source with no filter gives counts and single values, and no personal data
    goes into a record.
  - One command puts a production-derived file in the team's evidence store and returns its key, version and checksum;
    the record keeps only that row.
  - Workers get no wildcard host, no production host and no cloud credential folder, and each item only the hosts its
    readiness lists. Their credentials are test-only, proven by must-pass and must-fail probes before a run or an agent
    starts.
  - An agent re-reads that it still owns an item before every tracker write.
  - Notifications and asks carry only id, source, state, title, link and a one-line reason.
  - The tracker contract refuses ids outside the team's project on reads too, keeps credentials out of program
    arguments, searches closed items, and a claim also sets the current iteration.
  - A worker brief says a refusal stops the item, with no route around it by another tool; a guard hook, in log mode,
    flags risky commands.
  - Seeded rules: the person's latest scope instruction binds (review only, no edits, pause, stop), and a credential the
    work was not given or a change wider than asked waits for a yes. The working rules the product was built under (no
    dashes or machine tells, a helper past three file reads, short answers in a set shape) become seeded team rules,
    with personal examples under `people/`.
  - A test-environment write names its item and records its undo.
  - Readiness for a single card or a draft, not only an epic run, with capability checks that read and never write, and
    a secret's existence, never its value.
  - Card triage also drops credentials, secrets, infrastructure, cloud and schema changes and production writes.
  - Card mode traces the normal sign-in path before it builds fixtures for a sign-in-gated flow, and its build briefs
    quote the repository's own standards.
  - The release monitor opens each window at the production deploy, and a FAIL names the last good build.
  - The session skill sends run and review work to their own modes.
- Later: the security agent and a before-and-after security proof (0.7); approval colours, a ready-for-release gate in
  code, worker claims and test-environment locks (0.8); unattended delivery of Green work (0.9). `ROADMAP.md` has each.
- Known limits of 0.6.0: a worker can write a false session-end event, so runbook promotion can run before its session
  really ended; the link-safe read keeps that to the worker's own staged text. A reassigned item that is waiting keeps its
  place under the agent's cap until its wait ends.

## [0.5.0] - 2026-11-27

### Changed

- The product is renamed Trampo, and its repository is now `trampo-framework/trampo`. The marketplace, the plugin names and the commands (`/trampo-core:setup` and so on), the environment variables (`TRAMPO_USER`, `TRAMPO_SID`), the per-machine folder (`~/.config/trampo/`) and the workspace folder (`.trampo/`) all carry the new name. Names from before the rename are not read.
- Known issues: a finding outside the work's scope that is urgent (a live exposure, data at risk, or what the team's approval rules call urgent) is told to a person straight away and its entry marked `escalated (<to whom, when>)`; it is still not fixed inside the work. Constitution rule 10, write protocol rule 5, the session skill and the seeds say so. Copy the known-issues seed header and `AGENTS.md` into the workspace when you upgrade. (restores the practice it was built from)
- Documentation: How it works gains "Found on the way"; Measured results and How it was built gain two relative figures for what card work recorded outside its scope.

## [0.4.9] - 2026-11-25

### Changed

- Setup suggests a workspace name only from the folder's own name, printed by the new `setup.py WORKSPACE name`, or suggests none. It never takes a name from the signed-in account, an email, a connector or the environment. (new, gap filler, owner decision 2026-11-25)
- Card mode: a person narrowing, widening or correcting a card's scope or direction is a counted interaction, so its close-out needs a lesson. Calling it "a product decision" is not by itself a reason for `no durable lesson`: the lesson is about how the session scoped the work. Copy the card mode's seeds and templates into the workspace when you upgrade. (counting restores the practice it was built from; the product-decision rule is new, gap filler, owner decision 2026-11-25)
- Card mode and the runbooks first load: a question the session settles on the person's behalf (from a README, by inference from another answer, or by choosing a design) is written down with `assumed, not asked` in the By column: in the record's Decisions table, and in `sessions/first-load/questions.md`, which gains Answer and By columns. (new, gap filler, owner decision 2026-11-25)
- Documentation: the lite setup page says it was run end to end on 2026-11-25; the video storyboard is ready to record.

## [0.4.8] - 2026-11-24

### Added

- Setup offers a lite path for one person: the core, the card mode and the runbooks part. It asks three questions (the name, the code repository folders, the approver) and sets the rest; the summary and the typed agreement are as before. (new, gap filler, owner decision 2026-11-24)
- Lite writes the named repository folders into the person's own `areas` file, so edits in their code go ahead while a change outside them still waits. Every other setting equals the full interview's recommended answers for one person: no gated commands are added. (gap filler)
- Lite is refused when the card mode or the runbooks part is not installed, and the message names the install command.

## [0.4.7] - 2026-11-20

### Changed

- A card session closes as done only when the last verdict line in `sessions/<card>/qa-report.md` is `Verdict: PASS`. A missing report, a report with no verdict line, `Verdict: FAIL` and `Verdict: CANNOT-VERIFY` are refused, and the message says what to do. A card whose QA cannot run now is parked. Parks and other kinds of session are not asked. (gap filler)
- Each QA pass ends with one line at the start of a line: `Verdict: PASS`, `Verdict: FAIL` or `Verdict: CANNOT-VERIFY`, with nothing after the word. Tell your QA helper to write it; the card mode, the new `qa-report.md` template and the worker brief say so. Copy the card mode's seeds and templates into the workspace when you upgrade.
- In an epic run, `run.py confirm` also lists an item whose last QA verdict is not PASS.
- When there is no local path to test, QA is recorded as `Verdict: SKIPPED: <reason>`. Such a card may close as done once an approver says yes to closing it that way, naming the card; the close command asks for that yes. FAIL and CANNOT-VERIFY are never closed by a yes. The yes is read from the conversation and recorded by the gate hook, the same trust as every other approval. (new, gap filler, owner decision 2026-11-20)
- What this check is: the close command reads one line of a file the assistant itself can write. It cannot tell whether QA ran, or whether the helper was independent. It catches a forgotten QA step, not a dishonest one.

### Added

- Documentation: a visual README, and pages with diagrams under `docs/wiki/` (how it works, the parts, adopting it, controllers and agents, the security model, several teams, slots and adapters). No change to the product.

## [0.4.6] - 2026-11-19

### Changed

- Approvers name a control folder by its path with the slash, or by the path of the file being changed: "Yes, change slots/" or "Yes, change agents/card.yaml". The words "slots", "agents" and "hooks" alone no longer open anything. This applies to `slots/`, `agents/`, `.claude/hooks/` and `.claude/agents/`. (gap filler)
- The settings file is approved as `.claude/settings.json`; "settings.json" alone no longer counts. (gap filler)
- An approval given before the upgrade for a control-folder change that was not pushed yet is asked for again.
- A card session writes the system facts it learned into the system or flow runbook before it closes, marks what nobody has seen replayed as unverified, and writes a `runbook:` line in its record: the paths changed, or `none learned`.
- Closing a card as done prints a warning when its record has no `runbook:` line, and still closes. The close is refused only when the line names a runbook that does not exist. A workspace without the runbooks part writes `runbook: left in <where>`. (gap filler)

### Fixed

- The card mode pointed at `qa/runbooks/`; the runbooks live in `runbooks/`.
- `scripts/deny-scan.sh` finds ticket-key and 12-digit shapes on macOS as it does on Linux. On macOS it found none, whatever the tree held, so a contributor's local "clean" said nothing about shapes. Run it again before your next pull request.

## [0.4.5] - 2026-11-19

### Added

- A plain yes in the gated action's own words opens the gate without the item's id, while only one gated action is waiting in the sitting. With two or more waiting, the yes names the item.
- An unattended worker can wait for a person: `agent.py wait NAME ITEM KEY`. A waiting item still counts in the agent's cap, and only an approver's reply ends the wait.
- An agent's pool, waits and last beat are shared in `sessions/agents/<name>.json`, so a monitor in another copy of the workspace sees the agents it watches. At most one commit per tick, and one an hour while idle.
- Assigning an item to an agent waits for an approver. The agents mode ships the gate; run setup again, or add it under `gated_commands:`, to turn it on in an existing workspace.
- An approver can record a yes for a control-file commit made outside a session: `prepush.py adopt <workspace> <commit>`, so later pushes from that copy are not refused. (gap filler)
- `--dry-run` on `agent.py monitor` and `agent.py release`: a trial tick that prints what it would tell and posts nothing. (gap filler)
- The health check warns while a backstop is recorded as "nothing yet" or "none". (gap filler)

### Changed

- A file under `.claude/skills/` in the workspace is a control file: writing one waits for an approver's yes naming it as `skills/<name>`. A skill's name is lower-case letters, digits and hyphens, three characters or more. (gap filler)
- One command changes one control file. A command that writes two is refused: run one command for each.
- A session can no longer edit an agent's state files by hand; they change through `agent.py`. (gap filler)

### Fixed

- The review's count of repeated causes joins causes that differ only in letter case or spacing, and sessions about the same dated subject.

### Security

- A gated call through the slot runner is checked as the runner reads it, so an option placed between its words no longer gets it past the gate. Inside a session the runner refuses a gated call that has no recorded yes. (gap filler)
- Control files are guarded whatever letter case their path is typed in.

## [0.4.4] - 2026-11-19

### Changed

- A question someone may come back to now leaves an ad-hoc record; only a question about using the assistant leaves nothing. A sitting with no record is reminded at each prompt. (gap filler)
- The state of a run names a worker only once its session has opened. Before that it says the start command was printed.

### Fixed

- The agent loop releases its lock after every tick. Before, every tick after the first found the lock held.
- A yes for one gated action is no longer refused because the same message holds back another ("Yes, post the notice. Hold the ticket for now").
- A gated command is still checked after the shell moves to a folder outside the workspace.
- A worker started from inside a session keeps its transcript: the printed start command drops the mark it inherited.

### Added

- `docs/agents.md` covers the one-time steps before a worker starts, an example launch program, standing grants, how an agent's copy keeps up, and the first push to an empty shared repository.

## [0.4.3] - 2026-11-19

### Added

- Setup builds a new workspace from its interview with one command, on the person's typed agreement to one summary. Nobody types a git command or edits a file by hand. (gap filler)
- Setup asks for the team's own rules and for the shared repository's address, and sets a missing git user name for the new workspace only.

### Changed

- Git's hooks are installed only inside the workspace repository, never in a machine-wide hooks folder. A machine where an earlier version installed them machine-wide runs the health check, which prints the commands that restore it.
- The machine's other hooks still run for the workspace, through stubs kept inside the repository.

## [0.4.2] - 2026-11-19

### Security

- A background worker start must name, once, the whole settings file that dispatch wrote; an edited file or a second settings flag is refused.
- A repository listed by its address binds a worktree only inside a working area the person declared. A person whose repositories are listed by address adds the folders that hold their copies to their `areas` file.

## [0.4.1] - 2026-11-19

### Security

- A run binds only a worktree of a repository the team listed. List your code repositories under `repositories:` in `workspace.yaml`.
- A command that only mentions the event script is read whole by the gates.
- A background worker start must use the settings file dispatch wrote for that item.

## [0.4.0] - 2026-11-19

### Added

- Epic runs: a controller starts one worker per item on the dependency graph, with run records and a readiness check before a worker starts.
- Unattended agents: a card agent that works the items assigned to it, a monitor that watches the agents, a release monitor that watches finished items, and card triage that drafts items for approval. Creating a tracker item waits for an approver.
- Review mode, with its evidence rules checked in code, and a support-week handover in the triage mode.
- The runbooks part: a first load, replay, and suggestions for new skills. It installs with only the core.
- A file-backed mock for the four slots and a checker any adapter can be run against. (new)
- A standing grant's holder may be an agent's name. The health check fails an agent that is also an approver. (gap filler)

## [0.3.2] - 2026-11-19

Add `retro:` to `workspace.yaml` as in the seed.

### Added

- The periodic review is back beside learning at each close, with a totals line the health check recounts from the ledger.

### Fixed

- A yes is judged by the sentence that carries it. One refusal word elsewhere in the message no longer makes the whole message a no.
- A yes does not need the file's name when one item is waiting.
- The stop check covers the ledger and files a shell command wrote, not only file-tool edits.
- A gate pattern no longer fires on reads, commit messages and closing notes.
- A push may set a variable on its own command line.

## [0.3.1] - 2026-11-18

### Security

- The push check reads the transcript behind a control-file approval, and refuses when it cannot. A person pushing someone else's approved change pushes after the approver's own session has shared its ledger.
- One approval record covers one commit.
- A session cannot write the runtime's transcripts, and the pushing process does not choose where they are read from.

## [0.3.0] - 2026-11-18

A rebuild around one real team's working practice. Upgrading from 0.2.8 is a set of steps done by a person in one sitting: see "Upgrading from 0.2.8" in `docs/decisions.md`.

### Changed

- Approval is the approver's own typed message, read by the gate hook. The approve command the assistant ran is gone.
- On git, a control file changes on an approver's yes naming the file, with an `Approved-by:` line checked at push. On a shared folder the journal with an approved proposal stays. (gap filler)
- Identity is the git user name; a declared name is used only without git.
- Sharing on git goes through `sync.py`, a start step and a stop check.
- The ledger has one id per session, grouped by subject, and a hook counts the prompts.
- Memory is four categories routed by read triggers. Size caps are warnings.
- Modes are ad-hoc session, card session and triage. Outside systems are reached through four slots the team fills: tracker, ask, code-host and monitoring.
- When a hook is unsure it lets the call through; only the push check refuses.

### Added

- Standing grants: a written grant with a scope and a holder opens a gate later. No grant can open approving, granting, or changing gates, approvers, agents, grants, slots or core rules.

### Removed

- Declared live company systems and their guard, the identity binding of 0.2.7, hash-bound approvals, and the task and support modes.
- Asking first outside the workspace is now an option, off by default.

## [0.2.8] - 2026-11-18

The first tagged version. Most of what it held was replaced in 0.3.0; its history is the first part of `docs/decisions.md`.
