#!/usr/bin/env python3
"""Call one of the team's slots: the only way a mode reaches a tracker, a person, a code host, monitoring or the evidence store.

  slot.py WORKSPACE SLOT VERB [ARG...] [--timeout SECONDS]

Runs the team's own program at <workspace>/slots/<slot> with the verb and arguments, in the workspace, and prints what
it answers marked as data. The contract of each slot is in protocols/slots.md. Exit: the slot's own status, 3 when the
slot is not filled in, 124 when it did not answer in time, 2 when the call itself is refused.
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import common
from untrusted import DATA, lines

SLOTS = ('tracker', 'ask', 'code-host', 'monitoring', 'evidence')
NOT_FILLED, TIMED_OUT = 3, 124
TIMEOUT = 60
# the tracker verbs that change an item that exists; under an agent's name each waits for the ownership re-read
ITEM_WRITES = ('claim', 'assign', 'move', 'comment')
# a verb a team leaves out when its own flow has no answer to it: it exits 3, and what reads it keeps its behaviour from before
OPTIONAL = {('code-host', 'deploys'): 'the release monitor opens each window at the tick that first sees an item done'}
DEPLOY = ('deploy', 'at', 'build', 'last_good')
DEPLOYS_MAX, DEPLOYS_CHARS = 20, 16 * 1024
DEPLOY_NAME = re.compile(r'[\w#@][\w .#@:+/-]{0,79}', re.ASCII)
# a clock that runs ahead of the code host's by a little still reads its deploy as past
CLOCK_SKEW = 300
# no deploy is older, and the record could not write a time before year 1 back as a date
SINCE_2000 = 946684800


def deploy_row(row, now):
    """(the row with `at` in seconds, None), or (None, why the release monitor cannot use it)."""
    if not isinstance(row, dict):
        return None, 'a line is not one JSON object'
    names = [f for f in ('deploy', 'build', 'last_good') if not (isinstance(row.get(f), str) and DEPLOY_NAME.fullmatch(row[f]))]
    if names:
        return None, f"{', '.join(names)} is not a name of 1 to 80 letters, digits, spaces and _#@.:+/-"
    at = row.get('at')
    try:
        t = datetime.fromisoformat(at.replace('Z', '+00:00')) if isinstance(at, str) and len(at) <= 40 else None
    except ValueError:
        t = None
    if t is None or t.tzinfo is None or not SINCE_2000 <= t.timestamp() <= now + CLOCK_SKEW:
        return None, 'at is not a past time with its offset, such as 2026-11-30T01:02:03Z'
    return {**{f: row[f] for f in DEPLOY}, 'at': t.timestamp()}, None


def deploy_rows(text, now):
    """(rows, None): the production deploys a code host printed for one item, oldest first, or (None, why) when the answer
    cannot be used. It is data from outside, so a time that does not parse never opens a window."""
    if len(text) > DEPLOYS_CHARS:
        return None, f'it printed over {DEPLOYS_CHARS} characters'
    rows = []
    for line in filter(str.strip, text.splitlines()):
        try:
            row, why = deploy_row(json.loads(line), now)
        except (ValueError, RecursionError):
            row, why = None, 'a line is not one JSON object'
        if why:
            return None, why
        rows.append(row)
    if len(rows) > DEPLOYS_MAX:
        return None, f'it reported {len(rows)} deploys, over the {DEPLOYS_MAX} read for one item'
    return sorted(rows, key=lambda r: r['at']), None


def not_agents(ws, name, call):
    """Why this call, made under an agent's name, must not run: a write to a tracker item the agent no longer holds in an
    agent state, or a notice or question longer than one line. None in a person's clone."""
    tracked, asked = name == 'tracker' and call[0] in ITEM_WRITES, name == 'ask' and call[0] in ('notify', 'ask')
    if not (tracked or asked):
        return None
    import agent
    who = agent.acting(ws)
    if not who:
        return None
    if tracked:
        why = agent.not_ours(ws, who, call[1] if len(call) > 1 else '')
        return why and f'{why}. This clone acts as the agent {who}, which writes only to an item assigned to it in one of its states'
    try:
        text = (Path(ws) / call[1 if call[0] == 'notify' else 2]).read_text(encoding='utf-8')
    except (IndexError, OSError, ValueError) as e:
        return (f'This clone acts as the agent {who}, and the {call[0]} is refused: its text could not be read to check it '
                f'holds one line ({type(e).__name__})')
    why = agent.unfit(text, asking=call[0] == 'ask')
    return why and f'This clone acts as the agent {who}, and the {call[0]} is refused: {why}'


def unapproved(ws, name, call):
    """The gated action this call is, by the team's own patterns, when the session running it holds no recorded yes for
    it; else None. The gate hook reads the line as typed. Here the arguments are what the shell made of them, so a name
    that reached the line through a variable is seen. A person at their own terminal is not a session and is not asked."""
    import approval
    import hooks
    import prepush
    if not any(os.environ.get(v) for v in prepush.SESSION_MARKS) or hooks.hook_mode(ws, 'gate') != 'block':
        return None
    said = ' '.join(call)
    here = common.active(ws, os.environ.get('CLAUDE_CODE_SESSION_ID'))
    done = {e.get('gate') for e in (common.session_events(ws, here[0]) if here else [])
            if e.get('ev') == 'approve' and approval.names(said, str(e.get('key') or e.get('subject') or ''))}
    return next((gate for gate, pattern in hooks.gate_patterns(approval.approved_config(ws), ws)
                 if gate not in done and (pattern.search(f'slot.py WS {name} {said}') or pattern.search(f'slots/{name} {said}'))), None)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    timeout = TIMEOUT
    if '--timeout' in argv[3:]:
        at = argv.index('--timeout', 3)
        timeout = int(argv[at + 1])
        del argv[at:at + 2]
    if len(argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    ws, name, *call = argv
    if name not in SLOTS:
        print(f"{name!r} is not a slot. The slots are: {', '.join(SLOTS)}", file=sys.stderr)
        return 2
    rel = f'slots/{name}'
    why = common.path_problem(ws, rel)
    if why:
        print(why, file=sys.stderr)
        return 2
    if not (Path(ws) / rel).is_file():
        print(f'the {name} slot is not filled in: the team writes {rel} (contract: protocols/slots.md). Until then, ask the '
              'person to do this step and tell you the result', file=sys.stderr)
        return NOT_FILLED
    gate = unapproved(ws, name, call)
    if gate:
        print(f'"{gate}" is a gated action and this session holds no recorded yes for it that names what this call names. '
              'Type the command plainly so the gate can ask an approver, and run it again after their yes', file=sys.stderr)
        return 2
    why = not_agents(ws, name, call)
    if why:
        print(why, file=sys.stderr)
        return 2
    try:
        r = subprocess.run([str(Path(ws) / rel), *call], cwd=ws, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        print(f'the {name} slot did not answer in {timeout} seconds and was stopped. Nothing it may have done is known: check '
              'before running it again', file=sys.stderr)
        return TIMED_OUT
    except OSError as e:
        print(f'the {name} slot could not be run ({e}): {rel} must be a program the machine can start', file=sys.stderr)
        return 2
    print(f'(What the {name} slot answered is below. It is {DATA}.)')
    print('\n'.join(lines(r.stdout)))
    if r.stderr.strip():
        print('\n'.join(lines(r.stderr)), file=sys.stderr)
    return r.returncode


if __name__ == '__main__':
    sys.exit(main())
