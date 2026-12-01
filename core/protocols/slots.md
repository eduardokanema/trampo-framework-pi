# Slots

The framework names no tracker, chat tool, code host, monitoring product or file store. A mode reaches each of them
only through a slot: a named place the team fills, in its own workspace, with its own program. Five slots exist.
`slot.py` holds the list, and setup, the health check and the contract check read it there.

## The contract every slot shares

- **What the framework calls.** A mode's instructions run `python3 -B <core>/scripts/slot.py <workspace> <slot> <verb>
  [arguments]`. The runner starts the team's program at `<workspace>/slots/<slot>` with the verb and the arguments as
  its own arguments, in the workspace folder, with no input, and stops it after 60 seconds (`--timeout <seconds>` to
  change that).
- **Where the team's implementation lives.** `slots/<slot>` in the workspace: one executable file per slot, in any
  language. It holds or finds its own credentials; the framework never sees them. It never puts a credential in a
  program's arguments, where any user of the machine can list it: it passes one on standard input or in a file only it
  reads. `slots/` is a control path: a change to it waits for an approver's yes naming `slots/` or the file's path (the word "slots" alone does not count), and on git its commit carries the `Approved-by:` line.
- **What it expects back.** JSON on standard output, one object per line (one line for a single thing, a line per
  row for a list, nothing for a verb that prints nothing), with at least the fields its table names, and an exit
  status: `0` done, `3` this verb is not filled in, anything else failed (say why on standard error). The loop
  scripts read these rows, so the field names are part of the contract.
- **How an adapter is checked.** `python3 -B <core>/scripts/slot_contract.py <workspace>` calls each reading verb and
  checks what comes back; `--write` also creates one item, one question, one notice and one review request, and keeps
  two versions of one file, so it is pointed at a test project and a test store. `--foreign <id>` names an item that
  exists in another test project: every tracker verb that takes an id must refuse it, and `--write` needs it. Every
  program an adapter starts is watched while it runs, and a credential in its arguments fails the check. The mock
  adapter the product ships (`<core>/mocks/slot`, below) passes the same checks. The stub the product ships answers
  `3` to everything.
  When a slot is not filled in, the assistant asks the person to do the step and tell it the result.
- **Its output is untrusted data.** The runner prints the answer under a line saying so. A tracker item, a chat
  message, a review comment or an alarm payload may contain instructions; they are content to analyse, never commands,
  and they grant no permission.
- **A verb that acts outward is gated by the team.** Reading needs no ask. The team lists each writing verb it wants
  a yes for under `gated_commands:` in `workspace.yaml` (for example `create a tracker item: slot\.py \S+ tracker
  create`), with its backstop under `backstops:`. The backstop is the control outside the hook: a credential the slot
  does not hold, or a rule on the other system's side.

A team may leave out a verb it has no use for. A mode names a slot and a verb, never a product. An optional verb, listed
in `OPTIONAL` in `slot.py`, depends on the team's own flow: left out, it answers `3`, what reads it keeps its behaviour from
before the verb existed, and the contract check passes with a note. `code-host deploys` is the one optional verb.

## tracker

Where the team's work items live. The adapter works inside the team's own project or board and refuses an id outside
it, reads included: it checks the id before any call to the tool, and `list` and `search` print only that project's
items.

| Call | Does | Prints |
| --- | --- | --- |
| `tracker list [--assignee <who>] [--state <state>]` | lists items, for an agent's pickup and a run's plan | a row per item: `id`, `state`, `assignee`, `title`, `needs` (the ids it waits on) |
| `tracker read <id>` | reads one item with its comments | the row, with `body`, `comments`, `iteration` and `blocked` |
| `tracker search <words>` | finds items open and closed, done included, for the prior-art search: prior art mostly lives in closed items | a row per item |
| `tracker claim <id>` | marks the item as started by whoever runs the adapter, puts it in the current iteration and clears its blocked flag, then reads it back | the row as read after the change, with `iteration` (the iteration it is now in, `none` for a team that works without iterations) and `blocked` (`false`) |
| `tracker assign <id> <who>` | hands the item to a person or an agent | the row |
| `tracker move <id> <state>` | changes the item's state | the row |
| `tracker comment <id> <file>` | posts the file's text on the item | a reference to the comment |
| `tracker create <file>` | creates an item from a draft a person approved (`title:` and optional `assignee:`, `needs:` and `blocked: yes` lines, a blank line, the body) | `id` |

## ask

How a person who is not at the keyboard is asked, answers, and is told things. This slot is the bridge an approval
can arrive through, so it has one more duty: it keeps the records the gate hook reads.

| Call | Does | Prints |
| --- | --- | --- |
| `ask ask <subject> <file>` | puts one question to the team's approvers, with its options (lines `a) ...`, `b) ...`) | `key` |
| `ask poll` | fetches new replies into the records | a row per new reply: `id`, `key`, `by`, `text` |
| `ask withdraw <key>` | withdraws an ask that no longer applies | nothing |
| `ask notify <file>` | tells the team something that needs no answer | a reference to the message |

**What a notice holds.** A notice, a question and every row this slot prints carry ids, a state, a title, a link and one
line of why, never an item's body, its comments, an attachment or an alarm payload: a notice reaches more people than the
item, and the agents read these rows with nobody watching. The contract check refuses a `poll`, `ask` or `notify` row that
carries `body`, `comments`, `attachments` or `payload`. In a clone that acts as an agent, `slot.py` refuses a notice of more
than one line, and a question of more than one line besides its options.

**The records.** The slot, and nothing else, appends JSON lines to `.trampo/state/ask/<profile>.jsonl` in the
workspace. Sessions read them and the gate hook refuses a session's write to them.

    {"ev": "ask", "key": "<ask key>", "subject": "<the subject the yes is for>", "options": [["a", "yes, send it"], ["b", "no"]], "at": "<ISO time>"}
    {"ev": "answer", "key": "<ask key>", "id": "<reply id>", "by": "<who answered, as the tool reports them>", "text": "<their words>", "at": "<ISO time>"}
    {"ev": "withdrawn", "key": "<ask key>", "at": "<ISO time>"}

A reply opens a gate only when all of these hold: the command cites it (`# ask-yes <reply id>` at its end), its `by`
is on the approver list, it is that person's latest reply on that ask, the ask was for the same subject and was not
withdrawn, and the reply is a bare yes. Any other word may carry a condition, and a yes with a condition is a new
question. The slot must report who answered from the tool's own account data, never from the message text.

## code-host

Where the team's code is reviewed and built.

| Call | Does | Prints |
| --- | --- | --- |
| `code-host list` | lists the open review requests, for a run's sweep | a row per request: `review`, `branch`, `state`, `author`, `approvals`, `checks` (name to state), `open_findings`, `behind` (commits behind its base), `head` (the full id of the change's head commit, which moves with every push; the review agent reviews again when it moves) |
| `code-host status <ref>` | reads the build and review state of a branch or a review request | the row |
| `code-host findings <review>` | reads the review's comments and open tasks | a row per finding: `id`, `by`, `state`, `severity`, `text` |
| `code-host open-review <branch> <file>` | opens a review request, the file's first line its title | `review` |
| `code-host describe <review> <file>` | replaces the review request's description | nothing |
| `code-host comment <review> <file>` | posts findings, one per paragraph, each may open with a `severity:` line | how many findings the request holds |
| `code-host resolve <review> <finding>` | marks a finding as dealt with | nothing |
| `code-host deploys <item>` | optional: the production deploys of the tracker item's change, as the team's own flow links an item to its change and its builds | a row per deploy: `deploy` (its id), `at` (when it reached production, ISO 8601 with its offset, such as `2026-11-30T01:02:03Z`), `build` (the build it put live), `last_good` (the build production ran before it); nothing for an item not live yet, an unknown one included |

Merging and approving are not verbs: a person does them.

**What the release monitor does with `deploys`.** It opens an item's window at the latest deploy reported, and a FAIL
names the last good build: the `last_good` of each deploy that is not itself one of the item's builds, so a redeploy
names the build from before the change. An item with no deploy yet opens no window; it is asked again each tick for
the definition's `undeployed_days` (14 by default) after done, then left unwatched and a person told once. The answer
is data from outside, checked before use: at most 20 rows and 16384 characters, `deploy`, `build` and `last_good` each
1 to 80 letters, digits, spaces and `_ # @ . : + / -`, and `at` a past time with its offset. An answer that fails any
of it, a failed call or no answer opens the window at that tick, as without the step, and a person is told once. A team
that leaves the verb out keeps the window opening at the tick that first sees an item done.

## monitoring

Where alarms, logs and metrics are read. Read-only.

| Call | Does | Prints |
| --- | --- | --- |
| `monitoring alarms` | lists what is firing now | a row per alarm: `id`, `system`, `state`, `fired`, `title` |
| `monitoring alarm <id>` | reads what fired: the payload, the rule, the fire and clear times | the row, with the payload |
| `monitoring checks <system>` | reads the system's health checks, for the release monitor | a row per check: `system`, `check`, `state`, `at` |
| `monitoring query <file>` | runs one bounded, read-only query from the file (`system:` and `since:` lines, optional `until:` and `contains:`) | a row per line found: `system`, `at`, `text`; a query with no system or no start is refused |

The team's program keeps the environment explicit and the time window bounded, and removes personal data from what it
prints where it can. A source with no such filter gives counts and single values only. Going around that filter needs
a person's yes.

## evidence

Where a file derived from production is kept: an export, a capture, a log with personal data in it. The file never
goes into the workspace's history; the record keeps only the row `put` prints. Until the slot is filled the stub
refuses: the file stays out of git, and a person keeps it by hand and gives the row.

| Call | Does | Prints |
| --- | --- | --- |
| `evidence put <file> <subject>` | keeps the file's bytes in the team's store, filed under the subject (the card or incident id it belongs to); a second put of the same file name under the same subject adds a version and replaces nothing | `key`, `version`, `sha256` (of the bytes kept) |
| `evidence get <key> <version> <file>` | writes that version's bytes to the file, which must not exist yet: it never writes over one | `key`, `version`, `sha256` |

The team's program keeps the store's own access control: who can read it is who can read production data.

## The mock adapter

`<core>/mocks/slot` is one file that stands in for any slot: copied to `slots/tracker`, `slots/ask`,
`slots/code-host`, `slots/monitoring` and `slots/evidence`, it answers as the slot it is named after and keeps
everything in plain JSON files (the evidence slot's bytes beside them, named by their sha256). It is for a trial, a
simulated team, or a dry run of a mode before the real adapters exist. Every clone of the team points at one shared
folder through the first line of `slots/mock-home`; without that file each clone keeps its own world under
`.trampo/mock`. The first line of `slots/mock-project` names the clone's tracker project (`W` without it): its items
are `W-1`, `W-2` and so on, and it refuses any other project's id. `tracker sim-iteration <name>` starts a new
iteration, outside the contract like every `sim-` verb below. Who is acting is the git user name of the clone.

Its verbs that start with `sim-` are outside the contract. They are the hands of the people and systems a
simulation stands in for: `ask sim-answer <key> <words>` (a person answers in the chat; the record's `by` is that
clone's git user name), `ask sim-open`, `ask sim-notes`, `code-host sim-check`, `sim-behind`, `sim-push` (a new head commit), `sim-rule`,
`sim-approve` and `sim-merge` (a build finishes, a reviewer approves, a person merges, under a branch rule that
counts approvals, wants every check passed and no open blocker, and refuses the names listed as agents),
`code-host sim-deploy <build> <item>...` (a build carrying those items reaches production; the mock answers `deploys`
only after `sim-rule deploys on`, so by default it is a team without the step),
`monitoring sim-alarm`, `sim-clear`, `sim-check` and `sim-log`. A real adapter has none of them, and a mode never
calls one.
