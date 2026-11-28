#!/usr/bin/env python3
"""The review agent: the first agent built on the agent foundation in agent.py. It reviews each open change request at
its head commit, one worker per change, and comments; it never approves, merges, pushes or resolves.

  agent.py --ws W run NAME            one tick (agents/NAME.yaml says kind: review)
  agent.py --ws W reviewed NAME REVIEW --findings FILE --worktree DIR --diff FILE
                                      a worker's last word: this code checks its findings and posts what passes
  agent.py --ws W not-reviewed NAME REVIEW WHY
                                      a worker's word that it could not review the change, and why

agents/NAME.yaml (kind: review): assignee (the name the code host shows on the agent's comments), cap, interval, launch
(a program that starts one worker for a review request), review_minutes, intake_hours, max_comments.
"""
import json
import re
import time
from pathlib import Path

import event
import review_check
from agent import (DAY, NOT_A_PASS, begin, candidate, finish, ledger, load, mark, share, stamp, start, tell, when)
from run import slot_rows
from untrusted import shown

KIND = 'review'
FIELDS = '''assignee: {name}
cap: 1
interval: 15
launch: agents/launch-{name}.sh
review_minutes: 60
intake_hours: 2
max_comments: 20
'''
LESSONS = 'memory/review/lessons.md'
SUPPRESSIONS = 'memory/review/suppressions.md'
SEEDS = Path(__file__).resolve().parent.parent / 'seeds'
# a person's word on one of the agent's findings: "reject F2: why", "accept F1"; correct and overrule are rejections
DECIDED = re.compile(r'^\s*(accept|reject|overrule|correct)\w*\s+([\w.-]+)[\s:.,-]*(.*)', re.I | re.S)
SPOT = re.compile(r'\(([^()\s]+):(\d+)\)\s*$')
POST_CAP = 12


def subject_of(ref):
    """The code host's name for a change as a ledger subject and file name: it is someone else's text."""
    return re.sub(r'[^A-Za-z0-9_.-]', '-', str(ref))[:40] or 'unnamed'


def log(ws, rec, ev, **fields):
    return ledger(ws, rec['sid'], KIND, ev, **fields)


def post(ws, ref, name, text):
    note = Path(ws) / '.trampo' / 'state' / f'agent-{name}.post'
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(text, encoding='utf-8')
    return slot_rows(ws, 'code-host', 'comment', ref, str(note)) is not None


def not_reviewed(ws, name, ref, rec, why, now):
    """Said on the change itself, so nobody reads the agent's silence as a pass; a person is told when even that fails."""
    text = (f'Not reviewed by {name}: {shown(why, 200)}. {NOT_A_PASS}: a person reviews this change, or {name} tries again '
            'in a day.')
    said = [] if post(ws, ref, name, f'severity: note\n{text}\n') else [f'{ref}: the code host refused the note too']
    if said:
        tell(ws, name, [f'not-reviewed:{ref}'], f'{ref}: {text}', now)
    rec.update(state='not-reviewed', at=now)
    return log(ws, rec, 'finding', verdict='not-reviewed', subject=rec['subject'], note=shown(why, 140)), said


def no_head(ws, name, ref, now):
    """Without a head commit a new commit cannot be told from none, so the review stops counting for anything later."""
    said = [] if post(ws, ref, name, f'severity: note\n{name} reviewed this change once. Later pushes cannot be re-reviewed '
                      f'because the code-host adapter gives no head commit: anything pushed after this review is not reviewed. '
                      f'{NOT_A_PASS}.\n') else [f'{ref}: the code host refused the note']
    tell(ws, name, [f'no-head:{ref}'], f'{name}: the code-host adapter gives no head commit, so commits added after a review of '
         f'{ref} are not reviewed. The adapter needs to return head on list and status.', now, every=float('inf'))
    return [f'{ref}: the adapter gives no head, said on the change and told', *said]


def lesson(ws, rec, finding, why, now):
    """A candidate only. The heading quotes nothing, because the health check reads a heading as a claim, and the entry
    names no account: the change on the code host says who."""
    spot = SPOT.search(str(finding.get('text') or ''))
    entry = (f"\n## candidate: finding {shown(finding.get('id'), 20)} on {rec['subject']} overruled ({stamp(now)[:10]}, {rec['sid']})\n"
             'Status: candidate\n'
             f"Finding: {rec['subject']} {shown(finding.get('id'), 20)}, {shown(finding.get('severity'), 20)}"
             f"{', at ' + shown(spot[1], 120) if spot else ''}: {shown(finding.get('text'), 300)}\n"
             f'Overruled by a person: {shown(why, 400)}\n'
             '**How to apply:** none yet. A person accepts or declines it; until then no review checks against it.\n')
    return candidate(ws, rec['sid'], LESSONS, SEEDS / LESSONS, entry)


def outcomes(ws, name, cfg, rec, now):
    """Ledger lines for what the agent posted and what people said of it, and the runaway check."""
    rows = slot_rows(ws, 'code-host', 'findings', rec['ref'])
    if rows is None:
        return [], []
    seen, posted, touched, notes = rec.setdefault('seen', {}), rec.setdefault('posted', {}), [], []
    me = str(cfg['assignee'])
    by_me = [r for r in rows if str(r.get('by') or '').strip().casefold() == me.strip().casefold()]
    mine = {str(r.get('id')): r for r in by_me if str(r.get('severity')).lower() != 'note'}
    ref_of = lambda i: [f"{rec['subject']}:{shown(i, 20)}"]
    for i in mine:
        if i not in seen:
            seen[i] = 'posted'
            touched.append(log(ws, rec, 'finding', verdict='posted', subject=rec['subject'], refs=ref_of(i)))
    for r in rows:
        m = DECIDED.match(str(r.get('text') or ''))
        i = m[2].rstrip('.') if m else None
        if r in by_me or not m or seen.get(i) != 'posted':
            continue
        verdict = 'accepted' if m[1].lower() == 'accept' else 'rejected'
        seen[i] = verdict
        touched.append(log(ws, rec, 'finding', verdict=verdict, subject=rec['subject'], refs=ref_of(i)))
        if verdict == 'rejected':
            spot = SPOT.search(str(mine[i].get('text') or ''))
            if spot and spot[0].strip('() ') in posted:
                posted[spot[0].strip('() ')]['refuted'] = True
            touched.append(lesson(ws, rec, mine[i], m[3] or 'no reason given', now))
            if str(mine[i].get('severity')).upper() == 'BLOCKER':
                tell(ws, name, [f'refuted-blocker:{rec["ref"]}:{i}'], f'{name}: a person rejected its BLOCKER {i} on {rec["ref"]}: '
                     f'{shown(m[3], 200)}. Worth a look at what the agent got wrong.', now, every=float('inf'))
                notes.append(f"{rec['ref']}: a rejected BLOCKER told")
    for i, r in mine.items():
        if seen[i] == 'posted' and r.get('state') == 'resolved':
            seen[i] = 'accepted'
            touched.append(log(ws, rec, 'finding', verdict='accepted', subject=rec['subject'], refs=ref_of(i)))
    if len(by_me) > int(cfg.get('max_comments', 20)) and not rec.get('ceiling'):
        rec['ceiling'] = True
        mark(ws, name, 'pause', stamp(now))
        tell(ws, name, [f'ceiling:{rec["ref"]}'], f'{name} paused itself: {len(by_me)} of its comments on {rec["ref"]}, over its '
             f'limit of {cfg.get("max_comments", 20)}. A person reads the change, then resumes it with agent.py resume {name}.',
             now, every=float('inf'))
        notes.append(f"{rec['ref']}: over {cfg.get('max_comments', 20)} comments, paused")
    return touched, notes


def tick(ws, name, now=None):
    now = now or time.time()
    cfg, held = begin(ws, name, now)
    if held:
        return finish(ws, name, held, share(ws, name, now) if held == 'paused' else [])
    rows = slot_rows(ws, 'code-host', 'list')
    if rows is None:
        said = f'{name}: the code-host slot gave no answer, so no change is reviewed this tick and none counts as reviewed'
        tell(ws, name, ['code-host'], said, now)
        return finish(ws, name, 'no-code-host', [said])
    pool, recs, intake = load(ws, name, 'pool'), load(ws, name, 'reviews'), load(ws, name, 'intake')
    notes, touched, word = [], [], 'idle'
    still = {str(r.get('review')) for r in rows}
    for ref, rec in list(recs.items()):
        t, said = outcomes(ws, name, cfg, rec, now)
        touched, notes = touched + t, notes + said
        if ref in pool and now - when(pool[ref]) > float(cfg.get('review_minutes', 60)) * 60:
            del pool[ref]
            t, said = not_reviewed(ws, name, ref, rec, f"the worker did not report within {cfg.get('review_minutes', 60)} minutes", now)
            touched.append(t)
            notes += [f'{ref}: not reviewed, the worker did not report in time', *said]
        if ref not in still:
            pool.pop(ref, None)
            intake.pop(ref, None)
            for i, verdict in rec.get('seen', {}).items():
                if verdict == 'posted':
                    touched.append(log(ws, rec, 'finding', verdict='ignored', subject=rec['subject'], refs=[f"{rec['subject']}:{shown(i, 20)}"]))
            done = rec['state'] == 'reviewed'
            touched.append(log(ws, rec, 'end', outcome='done' if done else 'abandoned',
                               goal_met='reviewed, and every finding left with the people' if done else None))
            del recs[ref]
    paused = mark(ws, name, 'pause').exists()
    for row in rows:
        ref, head = str(row.get('review')), str(row.get('head') or '')
        rec = recs.get(ref)
        if str(row.get('author') or '').strip().casefold() == str(cfg['assignee']).strip().casefold():
            continue
        if rec and rec['state'] == 'reviewed' and not head and not rec.get('headless'):
            rec['headless'] = True
            notes += no_head(ws, name, ref, now)
        moved = rec and head and rec.get('head') and head != rec['head'] and rec['state'] != 'working'
        if rec and not moved and (rec['state'] != 'not-reviewed' or now - rec['at'] < DAY):
            continue
        if intake.get(ref, [None])[0] != head:
            intake[ref] = [head, now]
        if paused:
            continue
        if len(pool) >= int(cfg['cap']):
            word = 'capped' if word == 'idle' else word
            if now - intake[ref][1] > float(cfg.get('intake_hours', 2)) * 3600 and tell(
                    ws, name, [f'intake:{ref}:{head}'], f'{name}: {ref} has waited over {cfg.get("intake_hours", 2)} hours for a '
                    f'review at its head, with every worker busy. It is not reviewed yet; {NOT_A_PASS}.', now, every=float('inf')):
                notes.append(f'{ref}: waiting for a review, told')
            continue
        if not rec:
            subject = subject_of(ref)
            rec = recs[ref] = {'ref': ref, 'subject': subject, 'sid': f'{subject}-{event.stamp()}', 'seen': {}}
            touched.append(log(ws, rec, 'start', subject=subject))
        rec['head'] = head
        ok, said = start(ws, cfg, pool, ref, now)
        if ok:
            rec.update(state='working', at=now)
            intake.pop(ref, None)
            word = 'launched'
            notes.append(f'{ref}: review worker started')
        else:
            t, told = not_reviewed(ws, name, ref, rec, f'the worker did not start ({said or "no reason given"})', now)
            touched.append(t)
            notes += [f'{ref}: not reviewed, the worker did not start', *told]
    mark(ws, name, 'pool', json.dumps(pool))
    mark(ws, name, 'reviews', json.dumps(recs))
    mark(ws, name, 'intake', json.dumps(intake))
    return finish(ws, name, word, notes + share(ws, name, now, sorted(set(map(str, touched)))))


def checked(ws, rec, findings, worktree, diff):
    """(summary paragraph, finding paragraphs, what to remember of each posted finding): the evidence rules and the team's
    suppressions applied in code, so a worker cannot post past them."""
    data = json.loads(Path(findings).read_text(encoding='utf-8'))
    rules_file = Path(ws) / SUPPRESSIONS
    rules = review_check.suppressions(rules_file.read_text(encoding='utf-8')) if rules_file.is_file() else []
    before = [{**p, 'open': not p.get('refuted')} for p in rec.get('posted', {}).values()]
    rows, keep = review_check.check(data, worktree, Path(diff).read_text(encoding='utf-8'), before, POST_CAP, rules)
    kept = [f for i, f, _ in rows if i in keep]
    unchecked = [f"Unchecked security finding, dropped by the evidence rules: {shown(f.get('title'), 120)} "
                 f"({shown(f.get('path'), 120)}:{f.get('line')}): {why}." for i, f, why in rows if i not in keep and f.get('category') == 'security']
    summary = (f"Reviewed at {shown(data.get('head_commit'), 40)}: {shown(data.get('summary'), 1500)} Posted {len(kept)} of "
               f"{len(rows)} findings. {' '.join(unchecked)} This is not an approval.")
    paragraphs = [f"severity: {f['severity'].lower()}\n{shown(f.get('category'), 30)}: {shown(f.get('title'), 160)}. "
                  f"{shown(f.get('body'), 1200)} ({shown(f.get('path'), 160)}:{f['line']})" for f in kept]
    remember = {f"{f['path']}:{f['line']}": {'path': f['path'], 'line': f['line'], 'category': f.get('category'),
                                             'quote': f.get('evidence_quote', '')} for f in kept}
    return summary, paragraphs, remember


def reported(ws, name, ref, why=None, findings=None, worktree=None, diff=None, now=None):
    """A worker's last word on its change: the checked findings posted, or not reviewed and why."""
    now = now or time.time()
    begin(ws, name, now, dry=True)
    pool, recs = load(ws, name, 'pool'), load(ws, name, 'reviews')
    if ref not in pool or ref not in recs:
        raise SystemExit(f'agent.py: {name} has no worker on {ref}, so there is nothing to report')
    rec, touched = recs[ref], []
    del pool[ref]
    if why is None:
        try:
            summary, paragraphs, remember = checked(ws, rec, findings, worktree, diff)
        except (OSError, ValueError, TypeError, KeyError) as e:
            why = f'its findings, worktree or diff could not be read ({type(e).__name__})'
    if why is None:
        if not post(ws, ref, name, f'severity: note\n{summary}\n') or (paragraphs and not post(ws, ref, name, '\n\n'.join(paragraphs) + '\n')):
            why = 'the code host refused the comment'
        else:
            rec.setdefault('posted', {}).update(remember)
            rec.update(state='reviewed', at=now)
    if why is not None:
        touched.append(not_reviewed(ws, name, ref, rec, why, now)[0])
    mark(ws, name, 'pool', json.dumps(pool))
    mark(ws, name, 'reviews', json.dumps(recs))
    share(ws, name, now, [str(t) for t in touched])
    return f'{ref}: ' + ('reviewed' if why is None else 'not reviewed')
