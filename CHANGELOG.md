# Changelog

What changes for a team using Trampo, newest first. The format follows Keep a Changelog. The reasons behind each
change are in `docs/decisions.md`. An entry marked (gap filler) or (new) is this product's own and not the practice it
was built from. Unless an entry says more, upgrading means setting `core_version` in `workspace.yaml` to the new version.

## [Unreleased]

### Added

- Pi runtime support (new): `package.json` and `pi/extensions/trampo.ts` wire the core hooks (`index`, `start`, `touch`, `gate`, `needs-you`, `sync-gate`) and all shipped skills into Pi, rewrite `/trampo-<part>:<skill>` inputs to `/skill:<skill>`, and resolve `${CLAUDE_PLUGIN_ROOT}` per part when reading skill files. `approval.py`, `hooks.py`, `prepush.py`, `setup.py`, `event.py` and `session_summary.py` read Pi session ids, `--<path>--/<timestamp>_<sid>.jsonl` transcripts, lowercase tool schemas (`bash`, `write`, `edit`, `ctx_execute`, `ctx_batch`) and `.pi/` and `.agents/` control paths alongside Claude Code's.

### Changed

- Faster hook, commit and ledger paths: `session_events` reads `telemetry/events/<sid>.jsonl` directly on git instead of scanning every session file; `approved_text` reads `origin/<branch>:<path>` in one git call when present; `hooks.py` reuses the parsed config across checks, checks `.git` directly before spawning `git rev-parse`, and accepts `--with-index` and `--with-needs-you` to run paired hooks in one Python process; `prepare-commit-msg` skips replay and stripspace git calls outside an active session; `run.py confirm` scans the ledger once instead of once per end event.

## [0.6.2] - 2026-12-01

### Added

- An optional code-host step, `code-host deploys <item>` (owner decision 2026-11-30). A team's program answers it from its own flow with a row per production deploy of the item's change (`deploy`, `at`, `build`, `last_good`). When it does, the release monitor opens each window at the latest deploy and a FAIL names the last good build first. An item not live yet opens no window: it is asked about for `undeployed_days` after done (14 by default, set in the release definition like `window_hours`), then left unwatched and a person is told once, with "This is not a pass". A team that leaves the step out (exit 3) keeps the window at the tick that first sees the item done, and the contract check passes with a note. The mock answers it after `code-host sim-rule deploys on`, and `code-host sim-deploy <build> <item>...` records a deploy.

### Changed

- `agent.py new <name> release` writes `undeployed_days: 14`. Existing release definitions get the default; a team whose release train runs fortnightly or monthly adds a longer value. Copy the new "The release monitor" lines from the agents mode seed into your `modes/agents.md`, and the `deploys` lines from the `slots/code-host` seed into your own program when you fill the step.
- Card build rules (restore the practice they were built from), each said once in the card mode seed at the step it applies to: a build brief quotes how the repository already handles what it changes and the team's standards, and never prescribes what they forbid; money tests use the card's own figures, and a rounding mutation must fail one of them; a plan check runs before the person sees the plan; a helper's test result is recorded only after the main thread has run it again; an outside field no logged payload has shown gets an explicit fallback; a review finding is checked for a shared cause and fixed where the callers route through; a spike is a build run; the goal file wins over a stale stored goal; optional packaging never delays a handover; no note, plan or runbook goes into a product repository. At close-out, each class of discrepancy the premise check found becomes one rule in the team's house style, which the criteria skill keeps in every draft. Copy the new lines from the card mode seed into your `modes/card.md`, and the new Acceptance criteria line into your own house style if you have one.

### Security

- The deploy answer is checked as outside data: at most 20 rows and 16384 characters, names of 1 to 80 plain characters, and a past time with its offset. An answer that fails these checks, a failed call or a timeout opens the window at that tick and tells a person once.

### Known limits

- One window per item, at the latest deploy reported when it goes live: a later redeploy does not reopen it. The contract check cannot create a deploy, so it checks the rows only for an item the program reports.
- No note, plan or runbook in a product repository is a written rule only: no Trampo code reads a product repository's diff, and telling a note from documentation the change needs is a judgment.

## [0.6.1] - 2026-11-30

### Added

- Seeds (restore the practice they were built from): a review standard for comments (none by default, why never what, no change narration, no condition restated in prose, a comment an edit falsifies is fixed or deleted in that edit); answer legibility in `AGENTS.md` (a Needs-you item answerable alone and never contradicting the body, a reference carrying its claim, facts stated positively, look-alike names in a table, the debugging journey cut, confidence matching the evidence, full absolute paths, times in the team's time zone); a clear request is done now and a named workflow stage is not a stop; a tracker item is scheduled or deleted once its content is captured, and one describing a live exposure is never deleted; a `timezone:` key in `workspace.yaml`. Copy them into your `AGENTS.md`, `workspace.yaml` and `memory/review/standards.md`, the standard under your next free id.
- The needs-you hook logs, and never blocks, a long answer with no Needs-you block that ends on a question.
- Each worker gets only the network hosts its readiness record lists, in a new `## Hosts` section (`- <item>: host, host` or `none`), capped by `run: allowed_domains`. Dispatch and the health check refuse a wildcard host and any host on or under `run: forbidden_domains`, and workers can neither read nor write the folders in `run: credential_dirs`. (restores the practice it was built from)
- Test-only worker credentials, proven: `run: credential_env` holds the variables a worker and an agent's launch program get, and every probe in `run: probe_must_pass` must exit 0 and every one in `run: probe_must_fail` must not, before any dispatch or agent start. A probe that does not hold starts nothing, the card agent claims nothing, and a person is told once until the probes hold again. The health check fails a malformed line and a credential environment with no probes. (restores the practice it was built from)
- Refusal rails: the worker brief and the agent worker prompt say a refusal stops the item, reported with the exact command and never routed around by another tool, script, peer or plugin tool, and that a worker never reads production. A worker guard in the gate hook flags a recursive delete on a variable path, a kill by pattern, a write to another item's record and a call that changes the credential environment or names a credential folder. It logs by default (`hooks: worker-guard: log`) and blocks when the team sets `block`. (restores the practice it was built from)
- An evidence slot, the fifth slot (owner decision 2026-11-28): `slot.py . evidence put <file> <subject>` keeps a production-derived file and prints its key, version and sha256, and the record keeps only that row, in a new Evidence store table in the card record and the incident analysis. A second put adds a version and never replaces one, `get` never writes over a file, and until a team fills the slot its stub refuses. `slot.py` holds the one list of slots that setup, the health check and the contract check read.
- Seeded rules (restore the practice it was built from): one Production reads rule in `AGENTS.md` (only through the redacting monitoring slot, in a person's session or its read-only helper, never in a sandboxed or unattended worker; counts and single values from a source with no filter; going around redaction needs a person's yes), pointed to from every mode and skill that reads; the person's latest scope instruction binds, and a credential the work was not given or a change wider than asked waits for a person (a new approval-gates seed entry); test-environment writes name their item, record their undo and announce and restore what others see; card triage also drops credentials, secrets, infrastructure, cloud and schema changes and production writes; card mode traces the normal sign-in path before it builds fixtures for a sign-in-gated flow.
- Readiness for one card and for a draft, not only an epic run (owner decision 2026-11-28). Card intake runs the `readiness` skill on that card alone: capability checks, a walk of its steps to done, and its questions in one numbered list with a default on each. The verdict goes in a new `## Readiness` block in the card's record. Card triage puts the same into each draft's Readiness block, so approving the draft answers it. A full `sessions/<card>/readiness.md` is needed only for a production data step, a new repository, role or secret, or an outside approval. A gap found mid-run sweeps every item's remaining steps before one ask. Copy the new lines into `modes/card.md` ("1. Intake gate"), `modes/agents.md` ("Card triage") and `modes/run.md` ("Readiness").
- Capability checks read and never write: identity and scopes, never a trial write; a secret's existence, never its value; a database user proven read-only; permissions simulated as the runtime principal. A boundary move, anything irreversible, money, production data and an outside party's cost are always a question, never a default.
- New workspaces start with three team rules in `constitution.md` (owner decision 2026-11-28): Writing (no dashes or machine-written tells), Delegation (hand work to a helper before the context grows: three or more file reads, a search sweep or a long run) and Brevity (short answers, pointing to the core answer shape). An example personal file, `people/example.md`, is pointed to from the people README. Existing workspaces keep their `constitution.md` and can add the rules on an approver's yes naming it.

### Changed

- The session skill sends several items driven together to the run mode and review work to the review mode, reports on open whether it opened or resumed, its session id, its record's full path and the restated state, and when another session's files block a share tells the person the owning session and each file's age (an unattended agent notifies instead).
- The tracker contract: an adapter refuses ids outside the team's project, reads included; search covers closed items; a claim also sets the current iteration, clears the blocked flag and prints the item read back; no credential goes in a program's arguments. `slot_contract.py` checks all of it, with `--foreign <id>` (required with `--write`) and a watch on the arguments of the programs an adapter starts. Upgrading: update the tracker adapter, then run `slot_contract.py . --write --foreign <id>` against a test project.
- Every tracker write an agent makes goes through one helper that first re-reads that the agent still holds the item in an agent state, and a worker's slot calls under an agent's identity do the same. An agent clone's git user name must equal the agent's assignee or its definition's file name, or its writes are refused.
- A notice is one line of at most 300 characters naming its sender, with no body, reply or payload, and the ask contract check refuses a reply or notice row that carries a body.
- One `sessions/<unit>/` folder belongs to one launcher at a time: a unit another agent holds (working, waiting or launched) or a run has dispatched and not finished is refused, in the one shared check.
- The review agent's `launch` program prints the worktree's absolute path as its last line, and the tick reads findings and diff only from that worktree or `sessions/<review>/`. The worker command is `reviewed <agent> <review> --findings <file> --diff <file>`. Upgrading: change the launch program, or every change is "not reviewed".
- Dispatch needs each item's line under `## Hosts` in the run's readiness record, so a run under way stops at its next dispatch until it has one. Nested lists in `workspace.yaml` (`run: allowed_domains` and the new keys) are now read; until now they read as empty.
- The readiness skill and its template move from `mode-run` to the core, so the card, agents and run modes all reach it. `run.py dispatch` reads only the run's full readiness record; the Readiness block is read by the card session and the draft's approver, not by code. The refusal without `Verdict: READY` is unchanged.
- A run can no longer be named after one of its items. Each worker may write its own item's folder, so `run.py plan`, `write` and `dispatch` refuse that name, and also an item whose folder holds another run's records. Upgrading: rename such a run and move its records, for example to `sessions/<item>-run/`.
- Item ids that collide with records the tick keeps are refused wherever an item enters a pool or gets a worker: `agents`, `release-monitor`, any agent's name or a run's folder, in any case. The card agent leaves such an item open and tells a person once.
- Setup appends a team's own rules after the seeded ones.
- `reviewed`, `not-reviewed` and `wait` only leave a word for the next tick, which applies it after its pause and damage checks. A word lives in `sessions/<item>/agent-words/<agent>/`, inside that item's own folder, so it can only come from that item's worker. Keep the findings file, worktree and diff until the tick posts. A review worker is sandboxed under the ref passed to `launch`.
- Everything an agent keeps, the runbook refusal notices and the timer lock live in `.trampo/agents/`, out of every worker's sandbox. The first tick, `pause` or `resume` after upgrading moves the files 0.6.0 kept in `.trampo/state` there, once; a link or a hard link is left behind unread, and a review carried over loses the worktree it was launched in, so it ends not reviewed. Until that move nothing is read from `.trampo/state`. Upgrading: add `.trampo/agents/` and `sessions/*/agent-words/` to `.gitignore` (the seed has both), and copy evidence rules 6 and 7 from the review mode seed and the `.last` path line from the agents mode seed into your mode files.

### Fixed

Found by security reviews of 0.6.0 and of this release's own changes before it shipped.

- Under an agent's name, a notice or question whose text could not be read for the one-line check went through unchecked. It is refused now.
- A run named after its item in another case, or after a unit another launcher's worker writes, an agent or a tick folder, kept its readiness verdict and phase log where that worker could write them. Such run names are refused.
- A question under an agent's name could carry any number of option lines. It carries at most five.
- The new worker guard broke on a person's own session in bypass mode, and a broken hook lets the call through, so every gate check was skipped there. The guard now checks only a worker's own item, and a failure in it is logged and never skips a gate check.
- The tick read the findings and diff files wherever a worker's word pointed, outside the sandbox, so a worker could have a file's text checked or posted. It reads only from the change's own worktree or folder now, link-safe and capped at 8 MB.
- The evidence rules told a worker whether a path outside the worktree existed, and read worktree files with no size cap. Every path they touch goes through one capped, link-safe reader, and anything outside reads as missing.
- Two agents, or an agent and a run, holding the same unit could each leave words for the other. A unit has one launcher now.
- A change's author could decide the review agent's findings on their own change. Only someone other than the author decides now, and a change whose author is unknown counts no decision.
- A security finding could be dropped as a repeat or as refuted. It never is now; it still has to pass the evidence rules.
- A paused or damaged review agent still posted its worker's report. It posts nothing now, and the report waits for the next tick that is neither.
- A worker could change the agent's own records (reviews, pool, intake, notices told) and silence runbook refusal notices. They are out of its reach.
- A worker could leave a word for another item. Words are read only from that item's own folder.
- An item named after an agent, a run or a tick folder got write access to that folder. Such ids are refused.
- The tick reads worker words without following links, removes a word only once it is applied and saved, so it loses none if it stops halfway, and a findings file that cannot be read or makes no sense is "not reviewed" for that change alone.

### Known limits

- The ownership re-read in a worker's own tracker calls, and the one-line check on the notices and questions it sends under an agent's name, guard against mistakes, not a hostile worker, which declares the identity it is read by. The check reads the file a worker names, and the ask program reads it again. The boundary is the tick's own writes and the credentials a worker holds; workers lose tracker writes altogether in 0.7.
- Upgrading from 0.6.0 carries over, once, the agent state 0.6.0 kept where a worker can write. A forged record can delay or quiet the agent's own work and nothing more: a held item counts only while the tracker shows it assigned to the agent and in progress.
- The release monitor still opens its window at the tick that first sees an item done, not at the production deploy: the code-host contract has no deploy rows yet, nor a link from an item to its change.
- An agent's launch program builds its own worker's sandbox, so the per-item hosts reach run workers only. Credential probes run outside the sandbox.
- A worker can write a false run ledger in its own folder. That can block other units from starting there, never take one.
- The contract check samples the process table to catch a credential in an adapter's program arguments, so a very short-lived program can be missed.
- A finding resolved on the code host without an `accept` or `reject` reply counts as accepted, whoever resolved it. It changes the counts only, never what is raised.
- The review worker labels its own findings, and a finding labelled security skips the suppressions, the cap and the refuted and repeat checks, so a mislabelled one can be posted again on code a person already refuted. It still passes every evidence check. The other direction would let a refutation hide a real security finding.
- The two limits listed for 0.6.0 still stand.
- Readiness does not yet let an unattended worker skip the intake wait. That skip needs a verdict a worker cannot write, such as one backed by the recorded approval.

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
