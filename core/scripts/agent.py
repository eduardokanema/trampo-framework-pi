#!/usr/bin/env python3
"""The timed loop an unattended agent runs: one tick, deterministic, with the decisions in code and the thinking in a launched worker.

  agent.py --ws W run NAME        one tick of agent NAME, of the kind agents/NAME.yaml names; what a timer runs
  agent.py --ws W new NAME KIND   write agents/NAME.yaml with the fields KIND takes and their defaults
  agent.py --ws W tick|monitor|release|review NAME
                                  one tick of the card agent, agents monitor, release monitor or review agent NAME
  agent.py --ws W reviewed NAME REVIEW --findings FILE --worktree DIR --diff FILE
  agent.py --ws W not-reviewed NAME REVIEW WHY   a review worker's last word (review_agent.py)
  agent.py --ws W monitor|release NAME --dry-run
                                  a trial tick: prints what it would tell; posts, shares and remembers nothing
  agent.py --ws W wait NAME ITEM KEY   a worker's own word that ITEM waits on the answer to the question it asked as KEY
  agent.py --ws W pause NAME      stop NAME's ticks until `resume`; a person's switch
  agent.py --ws W resume NAME
  agent.py --ws W last NAME       the one word the last tick left

agents/NAME.yaml:
  kind: card | monitor | release | review
  assignee: the tracker name the agent's items are assigned to, and for a review agent the name the code host shows on its
            comments (default NAME)
  cap: most units worked at once (default 1)
  interval: minutes between ticks (default 15)
  launch: a program in the workspace that starts one worker for a unit (args: UNIT), run by the tick
  review_minutes / intake_hours / max_comments: (review) see review_agent.py
  watches: (monitor) one agent name per line
  stuck_hours / dirty_hours: (monitor) limits, default 8 and 1
  systems / window_hours: (release) the systems whose checks are read, and how long an item is watched after it is done (default 24)

The foundation every agent goes through: `begin` (definition, beat, pause), `start` (one worker under the cap), `tell`
(a person told at most once per subject per window), `ledger`, `candidate` (a memory entry a person accepts or
declines), `share` and `finish`. A kind is a tick function, here or in a module of its own named in KINDS, with the
fields its definition takes. The contract is in docs/agents.md.

The card agent picks up items assigned to it, claims an open one, starts a worker through `launch` while under the cap, and
records its tick. It never merges, approves, moves an item to done, reads production or creates an item: this script has no code path
that does, and the slots' own rules refuse the rest. A tick with nothing to do writes one word to
.trampo/state/agent-NAME.last and prints nothing else.
"""
import argparse
import importlib
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import approval
import common
import event
from run import slot_rows
from untrusted import shown

# the order every agent keeps when goals pull apart
PRIORITY = ('security', 'quality', 'velocity')
NOT_A_PASS = 'This is not a pass'

WORDS = ('idle', 'paused', 'launched', 'waiting', 'capped', 'ready-for-release', 'no-tracker', 'no-code-host')
OUR_LIMIT_STATES = ('open', 'in progress')
DAY = 24 * 3600
# an idle agent shares its beat this often: each share is a commit, and a tick comes every few minutes
BEAT_SHARED = 3600
SYNC = Path(__file__).resolve().parent / 'sync.py'


def spec(ws, name):
    f = Path(ws) / 'agents' / f'{name}.yaml'
    if not f.is_file():
        raise SystemExit(f'agent.py: agents/{name}.yaml does not exist')
    cfg = common.parse_yaml(f.read_text(encoding='utf-8'))
    cfg.setdefault('assignee', name)
    cfg.setdefault('cap', 1)
    cfg.setdefault('interval', 15)
    return cfg


# a worker's sandbox may write .trampo/state, so what only the tick may decide on lives beside it, out of the worker's reach
TICK_ONLY = ('launched',)
# an id passed to a program as one argument: never an option (a leading -), a path (a /) or more than one word
ITEM_ID = re.compile(r'[\w#][\w.#:-]*')


def mark(ws, name, suffix, text=None):
    f = (common.state_dir(ws).parent / 'agents' if suffix in TICK_ONLY else common.state_dir(ws)) / f'agent-{name}.{suffix}'
    if text is not None:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding='utf-8')
    return f


# every state file an agent keeps as JSON: one that cannot be read stops the agent rather than read as empty
STATE = ('pool', 'waits', 'told', 'watching', 'seen', 'reviews', 'intake', 'launched')


class Damaged(SystemExit):
    pass


def load(ws, name, suffix):
    f = mark(ws, name, suffix)
    try:
        held = json.loads(f.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise Damaged(f'agent.py: {f.name} cannot be read ({type(e).__name__}): repair or remove it; nothing was changed')
    if not isinstance(held, dict):
        raise Damaged(f'agent.py: {f.name} holds no table of entries: repair or remove it; nothing was changed')
    return held


def when(text):
    try:
        return datetime.strptime(str(text), '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return 0


def shared(ws, name):
    """The agent's state as the team's repository carries it, for a monitor that runs in another clone."""
    f = Path(ws) / 'sessions' / 'agents' / f'{name}.json'
    try:
        state = json.loads(f.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        state = {}
    return f, state if isinstance(state, dict) else {}


def level(ws):
    """Bring this clone level with the team's copy, when it has one. A failure is the caller's to mention, never to stop on."""
    if common.storage_of(ws) != 'git' or not common.git(ws, 'remote', 'get-url', 'origin')[0]:
        return True
    try:
        return subprocess.run([sys.executable, '-B', str(SYNC), str(ws)], capture_output=True, text=True, timeout=300).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def share(ws, name, now, also=()):
    """Write the agent's state into the tracked file and send it: one commit for a tick that changed something, none
    for one that did not. The beat alone is shared once an hour."""
    f, old = shared(ws, name)
    state = {'pool': load(ws, name, 'pool'), 'waits': load(ws, name, 'waits'), 'paused': mark(ws, name, 'pause').exists()}
    if {k: old.get(k) for k in state} != state or now - when(old.get('beat')) >= BEAT_SHARED:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({**state, 'beat': stamp(now)}, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    if common.storage_of(ws) != 'git':
        return []
    paths = [str(p) for p in (f, *also) if Path(p).exists()]
    common.git(ws, 'add', '--', *paths)
    if common.git(ws, 'diff', '--cached', '--quiet', '--', *paths)[0]:
        return []
    if not common.git(ws, 'commit', '-q', '-m', f'agent {name}: state', '--', *paths)[0]:
        return [f'{name}: its state could not be committed']
    return [] if level(ws) else [f'{name}: its state is committed and was not shared this tick']


def stamp(now):
    return datetime.fromtimestamp(now, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def launched_file(ws, name):
    return mark(ws, name, 'launched')


def program(ws, cfg, field, item):
    if not ITEM_ID.fullmatch(str(item)):
        return False, f'{shown(item, 60)!r} could read as an option or a path, so it is never passed to a program'
    prog = Path(ws) / str(cfg.get(field) or '')
    if not cfg.get(field) or not prog.is_file():
        return False, f'the agent definition names no {field} program in the workspace'
    r = subprocess.run([str(prog), '--', item], cwd=ws, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    return r.returncode == 0, (r.stderr or r.stdout).strip()[:200]


def launch(ws, cfg, item):
    return program(ws, cfg, 'launch', item)


def begin(ws, name, now, dry=False):
    """Every tick opens here: its definition, the beat the monitor reads, and why it must not act: 'damaged' when a state
    file cannot be read (a person is told once), 'paused' when a person paused it, else None."""
    cfg = spec(ws, name)
    if not dry:
        mark(ws, name, 'beat', stamp(now))
    bad = []
    for suffix in STATE:
        try:
            load(ws, name, suffix)
        except Damaged as e:
            bad.append(str(e.code))
    told = mark(ws, name, 'damaged')
    if not bad:
        told.unlink(missing_ok=True)
        return cfg, 'paused' if mark(ws, name, 'pause').exists() else None
    if not dry and not told.exists() and notify(ws, name, f'{name} stopped and acts on nothing until a person repairs or removes '
                                                          'the file. Removing it forgets what it held.\n' + '\n'.join(bad)):
        mark(ws, name, 'damaged', stamp(now))
    return cfg, 'damaged'


def start(ws, cfg, pool, unit, now):
    """One worker for one unit through the definition's launch program; the unit holds a place under the cap."""
    ok, said = launch(ws, cfg, unit)
    if ok:
        pool[unit] = stamp(now)
    return ok, said


def tell(ws, name, keys, text, now, every=DAY):
    """Tell a person through the ask slot, unless every subject in keys was told within `every` seconds. True when sent."""
    told = load(ws, name, 'told')
    if all(k in told and now - told[k] < every for k in keys) or not notify(ws, name, text):
        return False
    mark(ws, name, 'told', json.dumps({**told, **dict.fromkeys(keys, now)}))
    return True


def notify(ws, name, text):
    note = common.state_dir(ws) / f'agent-{name}.note'
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(text.rstrip('\n') + '\n', encoding='utf-8')
    return slot_rows(ws, 'ask', 'notify', str(note)) is not None


def ledger(ws, sid, kind, ev, **fields):
    """One line in the session ledger `sid`; the path, so the tick shares it."""
    event.emit(ws, event.emit_args(sid=sid, kind=kind, ev=ev, **fields))
    return Path(ws) / 'telemetry' / 'events' / f'{sid}.jsonl'


def candidate(ws, sid, rel, seed, entry):
    """Append a candidate entry to a memory file through the write rules: the journal on a shared folder, a file the
    tick commits on git. A candidate is never a standard: a person accepts or declines it."""
    f = Path(ws) / rel
    text = (f.read_text(encoding='utf-8') if f.is_file() else Path(seed).read_text(encoding='utf-8')) + entry
    if common.storage_of(ws) == 'files':
        event.journal_write(ws, sid, rel, text)
    else:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding='utf-8')
    return f


def tick(ws, name, now=None):
    now = now or time.time()
    cfg, held = begin(ws, name, now)
    if held:
        return finish(ws, name, held, share(ws, name, now) if held == 'paused' else [])
    mine = slot_rows(ws, 'tracker', 'list', '--assignee', str(cfg['assignee']))
    if mine is None:
        return finish(ws, name, 'no-tracker', ['the tracker slot gave no answer: nothing is picked up this tick'])
    pool, waits, notes = load(ws, name, 'pool'), load(ws, name, 'waits'), []
    approvers = common.listed(approval.approved_config(ws), 'approvers')
    for row in slot_rows(ws, 'ask', 'poll') or []:
        held = [i for i, k in waits.items() if k == row.get('key')]
        if not any(common.same(str(row.get('by') or ''), a) for a in approvers):
            notes += [f"{i}: {shown(row.get('by'), 60)} replied to {row.get('key')} and is not an approver, so the wait stays"
                      for i in held]
        # a question back is not an answer: restarting the worker on it would have the worker guess
        elif '?' in str(row.get('text') or ''):
            for i in held:
                said = (f"{i}: {shown(row.get('by'), 60)} asked back on {row.get('key')}: {shown(row.get('text'), 200)}. "
                        'The wait stays until an answer comes.')
                notes.append(said)
                tell(ws, name, [f"asked-back:{row.get('id')}"], said, now, every=float('inf'))
        else:
            waits = {i: k for i, k in waits.items() if i not in held}
    by_id, ran = {r['id']: r for r in mine}, load(ws, name, 'launched')
    for item in [i for i in ran if i not in by_id]:
        ok, said = program(ws, cfg, 'stop', item)
        if ok:
            notes.append(f'{item}: reassigned, its worker was stopped')
            continue
        text = (f'{item} was reassigned away from {name} while its worker ran, and the worker was not stopped ({said}). '
                f'It may be still running and writing to {item}: stop it by hand.')
        notes.append(text)
        tell(ws, name, [f'reassigned:{item}'], text, now, every=float('inf'))
    pool = {i: at for i, at in pool.items() if by_id.get(i, {}).get('state') == 'in progress'}
    ran = {i: at for i, at in ran.items() if by_id.get(i, {}).get('state') == 'in progress'}
    word, promoted = 'idle', []
    for row in mine:
        item, state = row['id'], row['state']
        if state == 'ready for release':
            word = 'ready-for-release' if word == 'idle' else word
            done = event.promote_runbooks(ws, item)[0]
            notes += [f'{item}: promoted {p}' for p in done]
            promoted += [Path(ws) / p for p in done] + ([Path(ws) / 'telemetry' / 'events' / f'{event.card_sid(ws, item)}.jsonl'] if done else [])
            continue
        if state not in OUR_LIMIT_STATES or item in pool:
            continue
        if item in waits:
            word = 'waiting' if word in ('idle', 'capped') else word
            continue
        if len(pool) + len(waits) >= int(cfg['cap']):
            word = 'capped' if word == 'idle' else word
            continue
        if not ITEM_ID.fullmatch(item):
            tell(ws, name, [f'odd-id:{item}'], f'{name} leaves the item {shown(item, 60)!r} alone: an id that could read as an '
                 'option or a path is never passed to a program. Rename it or hand it to a person.', now, every=float('inf'))
            continue
        if state == 'open' and slot_rows(ws, 'tracker', 'claim', item) is None:
            notes.append(f'{item}: the claim was refused, so it is left alone')
            continue
        ok, said = start(ws, cfg, pool, item, now)
        if ok:
            ran[item] = pool[item]
            word = 'launched'
            notes.append(f'{item}: worker started')
        else:
            notes.append(f'{item}: the worker did not start ({said})')
    mark(ws, name, 'pool', json.dumps(pool))
    mark(ws, name, 'waits', json.dumps(waits))
    mark(ws, name, 'launched', json.dumps(ran))
    return finish(ws, name, word, notes + share(ws, name, now, promoted))


def wait(ws, name, item, key):
    """A worker's word that its item waits on a person. The item leaves the pool, so the answer starts a worker for it
    again, and keeps its place under the cap until then."""
    spec(ws, name)
    pool, waits = load(ws, name, 'pool'), load(ws, name, 'waits')
    if item not in pool:
        raise SystemExit(f'agent.py: {name} has no worker on {item}, so there is nothing to hold')
    try:
        asked = {e.get('key') for es in approval.bridge_events(ws) for e in es if e.get('ev') == 'ask'}
    except (OSError, ValueError):
        asked = set()
    if key not in asked:
        raise SystemExit(f'agent.py: no question was asked from here as {key}: ask it through the ask-a-person slot first')
    waits[item] = key
    del pool[item]
    mark(ws, name, 'pool', json.dumps(pool))
    mark(ws, name, 'waits', json.dumps(waits))
    return 'waiting', [f'{item}: waits on the answer to {key}']


def finish(ws, name, word, notes):
    mark(ws, name, 'last', word)
    return word, notes


def age_hours(ws, rel, now):
    try:
        return (now - (Path(ws) / rel).stat().st_mtime) / 3600
    except OSError:
        return 0


def findings(ws, name, now, fetch=True):
    cfg = spec(ws, name)
    found = []
    if fetch:
        level(ws)
    stuck, dirty = float(cfg.get('stuck_hours', 8)), float(cfg.get('dirty_hours', 1))
    for watched in common.listed(cfg, 'watches'):
        w = spec(ws, watched)
        beat, far = mark(ws, watched, 'beat'), shared(ws, watched)[1]
        # an agent in this clone is read from its own files; one in another clone from what it shared, an hour coarser
        here = beat.exists() and beat.stat().st_mtime >= when(far.get('beat'))
        seen, grace = (beat.stat().st_mtime, 0) if here else (when(far.get('beat')), BEAT_SHARED)
        if now - seen > 2 * 60 * float(w['interval']) + grace:
            found.append((1, f'{watched}: no tick within twice its interval', f'alive:{watched}'))
        try:
            pool = load(ws, watched, 'pool') if here else far.get('pool') or {}
        except Damaged:
            pool = {}  # the damaged agent tells a person itself
        for item, at in pool.items():
            launched = when(at)
            if now - launched > stuck * 3600:
                found.append((2, f'{watched}: {item} has been in progress over {cfg.get("stuck_hours", 8)} hours with no report', f'stuck:{item}'))
        if mark(ws, watched, 'pause').exists() or (not here and far.get('paused')):
            found.append((4, f'{watched} is paused', f'paused:{watched}'))
    ok, status = common.git(ws, 'status', '--porcelain')
    old = [l[3:] for l in status.splitlines() if age_hours(ws, l[3:], now) > dirty] if ok else []
    if old:
        found.append((3, f'{len(old)} files uncommitted for over {cfg.get("dirty_hours", 1)} hours, such as {old[0]}', 'dirty'))
    ok, ahead = common.git(ws, 'rev-list', '--count', '@{u}..HEAD')
    if ok and ahead.isdigit() and int(ahead) and age_hours(ws, '.git/HEAD', now) > dirty:
        found.append((3, f'{ahead} commits not shared for over {cfg.get("dirty_hours", 1)} hours', 'unshared'))
    return sorted(found)


def monitor(ws, name, now=None, dry=False):
    """`dry` is a trial tick: it says what it would tell, and posts, shares and remembers nothing."""
    now = now or time.time()
    if dry:
        return 'dry-run', [f'would tell: {text}' for _, text, _ in findings(ws, name, now, fetch=False)]
    held = begin(ws, name, now)[1]
    if held:
        return finish(ws, name, held, [])
    found = findings(ws, name, now)
    for _, text, key in found:
        if tell(ws, name, [key], text, now):
            return finish(ws, name, 'told', [text])
    return finish(ws, name, 'quiet' if not found else 'known', [t for _, t, _ in found])


def release(ws, name, now=None, dry=False):
    now = now or time.time()
    cfg, held = begin(ws, name, now, dry)
    if held and not dry:
        return finish(ws, name, held, [])
    watching, seen, notes = load(ws, name, 'watching'), load(ws, name, 'seen'), []
    told, started = load(ws, name, 'told'), mark(ws, name, 'seen').exists()
    # the tracker holds every item ever done: what was done before the first tick was released before the watch began
    for row in slot_rows(ws, 'tracker', 'list', '--state', 'done') or []:
        if row['id'] not in seen:
            seen[row['id']] = now
            if started:
                watching[row['id']] = now
    for item, since in list(watching.items()):
        bad = []
        for system in common.listed(cfg, 'systems'):
            checks = slot_rows(ws, 'monitoring', 'checks', system)
            if not checks:
                bad.append(f'{system}: the monitoring slot reports no checks, so nothing can be called passing')
            bad += [f"{system}/{c['check']}: {c.get('detail') or c['state']}" for c in checks or [] if c['state'] != 'passing']
        over = now - since > float(cfg.get('window_hours', 24)) * 3600
        verdict = 'FAIL' if bad else 'PASS' if over else 'WATCHING'
        if dry:
            notes += [f'would tell: {item}: {b}' for b in bad if f'{item}:{b}' not in told] or [f'{item}: {verdict}, nothing to tell']
            continue
        rec = Path(ws) / 'sessions' / 'release-monitor' / f'{item}.md'
        rec.parent.mkdir(parents=True, exist_ok=True)
        rec.write_text(f'# Release watch: {item}\n\nVerdict: {verdict}\n\n' + ''.join(f'- {b}\n' for b in bad), encoding='utf-8')
        if bad and tell(ws, name, [f'{item}:{b}' for b in bad], f'Release watch FAIL for {item}\n' + ''.join(f'- {b}\n' for b in bad),
                        now, every=float('inf')):
            notes.append(f'{item}: FAIL told')
        if over and not bad:
            del watching[item]
    if dry:
        return 'dry-run', notes
    mark(ws, name, 'watching', json.dumps(watching))
    mark(ws, name, 'seen', json.dumps(seen))
    records = sorted((Path(ws) / 'sessions' / 'release-monitor').glob('*.md'))
    said = share(ws, name, now, records)
    return finish(ws, name, 'told' if notes else 'quiet', notes + said)


# a kind's tick and the fields its definition takes; a string names the module that holds both (tick, FIELDS)
KINDS = {'card': tick, 'monitor': monitor, 'release': release, 'review': 'review_agent'}
FIELDS = {'card': 'assignee: {name}\ncap: 1\ninterval: 15\nlaunch: agents/launch-{name}.sh\nstop: agents/stop-{name}.sh\n',
          'monitor': 'interval: 15\nwatches:\n  - <agent name>\nstuck_hours: 8\ndirty_hours: 1\n',
          'release': 'interval: 15\nsystems:\n  - <system name>\nwindow_hours: 24\n'}


def kind_of(kind):
    """(tick function, definition fields) of a kind, or SystemExit naming the kinds there are."""
    if kind not in KINDS:
        raise SystemExit(f"agent.py: {kind!r} is not a kind of agent. The kinds are: {', '.join(KINDS)}")
    held = KINDS[kind]
    if isinstance(held, str):
        mod = importlib.import_module(held)
        return mod.tick, mod.FIELDS
    return held, FIELDS[kind]


def run_tick(ws, name, now=None):
    return kind_of(str(spec(ws, name).get('kind')))[0](ws, name, now)


def new(ws, name, kind):
    """agents/NAME.yaml from the kind's fields. A control file: the gate asks an approver before it is shared."""
    fields = kind_of(kind)[1]
    f = Path(ws) / 'agents' / f'{name}.yaml'
    if f.exists():
        raise SystemExit(f'agent.py: agents/{name}.yaml exists already; edit it instead')
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f'kind: {kind}\n' + fields.format(name=name), encoding='utf-8')
    return f'wrote agents/{name}.yaml: fill in its launch program, then an approver says yes to agents/'


def main(argv=None):
    p = argparse.ArgumentParser(prog='agent.py')
    p.add_argument('--ws', default='.')
    p.add_argument('verb', choices=('run', 'new', 'tick', 'monitor', 'release', 'review', 'reviewed', 'not-reviewed', 'wait', 'pause',
                                    'resume', 'last'))
    p.add_argument('name')
    p.add_argument('rest', nargs='*', help='new: KIND; wait: ITEM KEY; reviewed: REVIEW; not-reviewed: REVIEW WHY')
    for flag in ('--findings', '--worktree', '--diff'):
        p.add_argument(flag, help='reviewed: what the review worker wrote and read')
    p.add_argument('--dry-run', action='store_true', help='monitor, release: a trial tick that posts, shares and remembers nothing')
    a = p.parse_args(argv)
    ws = Path(a.ws).resolve()
    if a.verb == 'wait':
        if len(a.rest) != 2:
            p.error('wait takes NAME ITEM KEY')
        print(wait(ws, a.name, *a.rest)[1][0])
    elif a.verb == 'new':
        if len(a.rest) != 1:
            p.error('new takes NAME KIND')
        print(new(ws, a.name, a.rest[0]))
    elif a.verb in ('reviewed', 'not-reviewed'):
        import review_agent
        if a.verb == 'not-reviewed' and len(a.rest) < 2:
            p.error('not-reviewed takes NAME REVIEW WHY')
        if a.verb == 'reviewed' and (len(a.rest) != 1 or not (a.findings and a.worktree and a.diff)):
            p.error('reviewed takes NAME REVIEW --findings FILE --worktree DIR --diff FILE')
        print(review_agent.reported(ws, a.name, a.rest[0], ' '.join(a.rest[1:]) if a.verb == 'not-reviewed' else None,
                                    a.findings, a.worktree, a.diff))
    elif a.verb == 'pause':
        mark(ws, a.name, 'pause', stamp(time.time()))
    elif a.verb == 'resume':
        mark(ws, a.name, 'pause').unlink(missing_ok=True)
    elif a.verb == 'last':
        print(mark(ws, a.name, 'last').read_text(encoding='utf-8') if mark(ws, a.name, 'last').exists() else 'never')
    else:
        if a.dry_run and a.verb not in ('monitor', 'release'):
            p.error('--dry-run is for monitor and release: a card or review tick starts workers')
        word, notes = {'run': run_tick, 'tick': tick, 'monitor': monitor, 'release': release,
                       'review': kind_of('review')[0]}[a.verb](ws, a.name, **({'dry': True} if a.dry_run else {}))
        print('\n'.join(notes) if notes else word)
    return 0


if __name__ == '__main__':
    sys.exit(main())
