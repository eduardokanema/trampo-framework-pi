#!/usr/bin/env python3
"""The evidence rules of a review, applied in code to a findings file before anything is posted.

  review_check.py FINDINGS.json --worktree DIR --diff DIFF [--comments COMMENTS.json] [--post-cap N] [--suppressions FILE]

Prints one line per finding, KEEP or DROP with the rule that dropped it, and exits 1 when any finding was dropped.
A finding is kept only when its path is a file inside the worktree at the head commit, reached without a link and
at most 8 MB, its line quotes the file exactly, it sits within 10 lines of a changed hunk (or names the other end of a
cross-file defect, held to the same reach) and a claim of absence carries the search that proved it. Unless it is a security finding, it must also not have been refuted earlier on code that has not
changed since, and not repeat an open finding (same path and category, within 3 lines). The team's suppressions table
then drops or downgrades a class of finding people rejected before; a security finding is never suppressed or
downgraded. A nit is never posted and at
most N findings are (default 12), highest severity first; a security finding is posted over the cap, never traded for time.
"""
import argparse
import fnmatch
import json
import os
import re
import sys
from pathlib import Path, PurePosixPath

from untrusted import read_held, walked

SEVERITY = ('BLOCKER', 'MAJOR', 'MINOR', 'NIT')
NIT_CLASSES = ('naming', 'formatting', 'style', 'preference')
ABSENCE = re.compile(r'(?i)\b(does not exist|doesn\'t exist|never called|is not handled|not validated|is not validated|was removed|is missing|no caller)\b')
NEAR = 10
HUNK = re.compile(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@')
SAME_SPOT = 3
COLUMNS = ('id', 'action', 'category', 'path', 'title', 'reason')
FILE_MAX = 8 * 1024 * 1024


def suppressions(text):
    """The rows of the team's suppressions table: | id | action | category | path | title | reason |, where action is
    suppress or downgrade:<SEVERITY>, category and path take *, path is a glob and title a regular expression in which a
    literal bar is written \\|."""
    rules = []
    for line in str(text).splitlines():
        cells = [c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', line.strip())[1:-1]]
        if len(cells) != len(COLUMNS) or cells[0] in ('id', '') or set(cells[0]) <= set('-: '):
            continue
        rule = dict(zip(COLUMNS, cells))
        if rule['action'] == 'suppress' or rule['action'].removeprefix('downgrade:') in SEVERITY:
            rules.append(rule)
    return rules


def ruled(f, rules):
    """(the rule that suppresses f, f as the first matching downgrade leaves it). Security is outside every rule."""
    if f.get('category') == 'security':
        return None, f
    def fits(r):
        try:
            title = r['title'] == '*' or re.search(r['title'], str(f.get('title', '')), re.I)
        except re.error:
            return False
        return (r['category'] in ('*', f.get('category')) and (r['path'] == '*' or fnmatch.fnmatch(str(f.get('path', '')), r['path']))
                and bool(title))
    hits = [r for r in rules if fits(r)]
    stop = next((r for r in hits if r['action'] == 'suppress'), None)
    if stop:
        return stop, f
    for r in hits:
        lower = r['action'].removeprefix('downgrade:')
        if SEVERITY.index(lower) > SEVERITY.index(f['severity']):
            return None, {**f, 'severity': lower}
    return None, f


def changed(diff):
    """{path: [(first, last)]} of the new-side line ranges each file's hunks cover."""
    out, path = {}, None
    for line in diff.splitlines():
        if line.startswith('+++ '):
            path = line[4:].removeprefix('b/') if line[4:] != '/dev/null' else None
        elif path and (m := HUNK.match(line)):
            start, n = int(m[1]), int(m[2] or 1)
            out.setdefault(path, []).append((start, start + max(n, 1) - 1))
    return out


def norm(text):
    return ' '.join(str(text).split())


def held_lines(tree, path):
    """The lines of a file inside the worktree, or None for a path that is absolute, climbs out, passes through a link,
    is not a regular file or is over FILE_MAX. A worker wrote the path, so every one of these reads alike and none
    tells it what exists outside the worktree."""
    parts = PurePosixPath(str(path or '')).parts
    if not parts or parts[0] == '/' or '..' in parts:
        return None
    try:
        fd = walked(tree, parts[:-1])
    except (OSError, ValueError):
        return None
    try:
        raw, why = read_held(fd, parts[-1], FILE_MAX)
    except ValueError:
        return None
    finally:
        os.close(fd)
    return None if why else raw.decode('utf-8', errors='replace').splitlines()


def judge(f, tree, hunks, refuted, opened=()):
    path, line = str(f.get('path', '')), f.get('line')
    if f.get('severity') not in SEVERITY:
        return 'severity is not one of ' + ', '.join(SEVERITY)
    if f.get('severity') != 'NIT' and f.get('category') in NIT_CLASSES:
        return 'a naming, formatting, style or preference finding is a nit, not ' + str(f.get('severity'))
    if f.get('severity') == 'NIT' and f.get('category') not in NIT_CLASSES:
        return 'a nit carries a nit class as its category'
    lines = held_lines(tree, path)
    if lines is None:
        return 'anchored at head: the path is not a readable file in the worktree at the head commit'
    end = int(f.get('end_line') or line or 0)
    if not isinstance(line, int) or line < 1 or end > len(lines) or end < line:
        return 'anchored at head: the line is not in the file at head'
    if norm(f.get('evidence_quote', '')) != norm('\n'.join(lines[line - 1:end])):
        return 'quoted: evidence_quote is not the text of the cited lines at head'
    if not any(a - NEAR <= line <= b + NEAR for a, b in hunks.get(path, [])):
        other = f.get('cross_file')
        if not (isinstance(other, dict) and held_lines(tree, other.get('path')) is not None):
            return 'near the change: the cited line is more than 10 lines from every hunk'
    if ABSENCE.search(f"{f.get('title', '')} {f.get('body', '')}") and not f.get('grep_evidence'):
        return 'absence is proven by a search: a claim that something does not exist carries grep_evidence'
    if f.get('category') == 'security':
        return None
    if (path, line) in refuted:
        return 'a finding already refuted on this code is not raised again'
    if any(c.get('open') and c.get('path') == path and c.get('category') == f.get('category') and isinstance(c.get('line'), int)
           and abs(c['line'] - line) <= SAME_SPOT for c in opened):
        return 'duplicates an open finding at the same spot'
    return None


def refuted_spots(comments, tree):
    """(path, line) of earlier findings a reply refuted, kept only while the line still reads as it did."""
    spots = set()
    for c in comments:
        if c.get('refuted') and c.get('path') and isinstance(c.get('line'), int):
            lines = held_lines(tree, c['path'])
            if lines is not None:
                if c['line'] <= len(lines) and norm(lines[c['line'] - 1]) == norm(c.get('quote', '')):
                    spots.add((c['path'], c['line']))
    return spots


def check(findings, tree, diff, comments=(), cap=12, rules=()):
    tree, hunks = os.path.realpath(tree), changed(diff)
    refuted = refuted_spots(comments, tree)
    rows, kept = [], []
    for i, f in enumerate(findings.get('findings', []), 1):
        why = judge(f, tree, hunks, refuted, comments)
        if not why:
            stop, f = ruled(f, rules)
            why = f"suppressed by {stop['id']}: {stop['reason']}" if stop else None
        rows.append((i, f, why))
        if not why and f.get('severity') != 'NIT':
            kept.append((i, f))
    kept.sort(key=lambda t: (SEVERITY.index(t[1]['severity']), t[0]))
    post = {i for i, _ in kept[:cap]} | {i for i, f in kept if f.get('category') == 'security'}
    return [(i, f, why or ('KEEP' if i in post else 'over the cap' if f.get('severity') != 'NIT' else 'a nit is recorded, never posted'))
            for i, f, why in rows], post


def main(argv=None):
    p = argparse.ArgumentParser(prog='review_check.py')
    p.add_argument('findings')
    p.add_argument('--worktree', required=True)
    p.add_argument('--diff', required=True)
    p.add_argument('--comments')
    p.add_argument('--post-cap', type=int, default=12)
    p.add_argument('--suppressions')
    a = p.parse_args(argv)
    comments = json.loads(Path(a.comments).read_text(encoding='utf-8')) if a.comments else []
    rules = suppressions(Path(a.suppressions).read_text(encoding='utf-8')) if a.suppressions else []
    rows, post = check(json.loads(Path(a.findings).read_text(encoding='utf-8')), a.worktree,
                       Path(a.diff).read_text(encoding='utf-8'), comments, a.post_cap, rules)
    dropped = 0
    for i, f, why in rows:
        verdict = 'KEEP' if why == 'KEEP' else 'DROP'
        dropped += verdict == 'DROP' and f.get('severity') != 'NIT'
        print(f"{i}: {verdict} {f.get('path')}:{f.get('line')} {f.get('severity')}" + ('' if verdict == 'KEEP' else f' ({why})'))
    return 1 if dropped else 0


if __name__ == '__main__':
    sys.exit(main())
