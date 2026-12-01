#!/usr/bin/env python3
"""The unattended loop, ticked against the mock slots: pickup, the cap, a wait on a chat answer, a stop at ready for release,
and the monitor that keeps the loop alive."""
import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import testenv  # noqa: E402
import agent  # noqa: E402
import review_agent  # noqa: E402
import common  # noqa: E402
import hooks  # noqa: E402
import doctor  # noqa: E402
import event  # noqa: E402
import run  # noqa: E402
from test_slots import mocked  # noqa: E402


class World(unittest.TestCase):
    bot_extra = ''

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        top = Path(self.tmp.name)
        home = top / 'world'
        self.lead = mocked(testenv.workspace(top / 'lead', who='Robin Vale', extra='approvers:\n  - Robin Vale\n'), home)
        self.bot = mocked(testenv.workspace(top / 'bot', who='Tin Agent', extra=self.bot_extra), home)
        self.watch = mocked(testenv.workspace(top / 'watch', who='Mon Agent'), home)
        (self.bot / 'agents').mkdir()
        (self.bot / 'agents/launch.sh').write_text(f'#!/bin/sh\n[ "$1" = -- ] && shift\necho "$1" >> {top}/launched\n')
        (self.bot / 'agents/launch.sh').chmod(0o755)
        (self.bot / 'agents/card-agent.yaml').write_text('kind: card\nassignee: Tin Agent\ncap: 2\ninterval: 15\nlaunch: agents/launch.sh\n')
        (self.watch / 'agents').mkdir()
        for name in ('card-agent',):
            (self.watch / 'agents' / f'{name}.yaml').write_text('kind: card\ninterval: 15\n')
        (self.watch / 'agents/agents-monitor.yaml').write_text('kind: monitor\nwatches:\n  - card-agent\nstuck_hours: 8\n')
        self.launched = top / 'launched'
        self.items = []
        for title in ('One', 'Two', 'Three'):
            d = top / 'd.md'
            d.write_text(f'title: {title}\nassignee: Tin Agent\n\nbody\n')
            self.items.append(run.slot_rows(self.lead, 'tracker', 'create', str(d))[0]['id'])

    def tearDown(self):
        self.tmp.cleanup()

    def states(self):
        return {r['id']: r['state'] for r in run.slot_rows(self.lead, 'tracker', 'list')}

    def sent(self):
        return self.launched.read_text().split() if self.launched.exists() else []

    def tick(self, now=None):
        return agent.tick(self.bot, 'card-agent', now)[0]


class CardAgent(World):
    def test_it_claims_what_is_assigned_to_it_and_starts_one_worker_per_item_up_to_its_cap(self):
        self.assertEqual(self.tick(), 'launched')
        self.assertEqual(self.sent(), self.items[:2])
        self.assertEqual(self.states()[self.items[0]], 'in progress')
        self.assertEqual(self.states()[self.items[2]], 'open')
        self.assertEqual(self.tick(), 'capped')
        self.assertEqual(self.sent(), self.items[:2])

    def test_no_worker_starts_while_a_credential_probe_does_not_hold_and_one_that_starts_gets_the_scoped_environment(self):
        top = Path(self.tmp.name)
        (top / 'probe.sh').write_text('#!/bin/sh\n[ "$CLOUD_PROFILE" = "$1" ]\n')
        (top / 'probe.sh').chmod(0o755)
        (self.bot / 'agents/launch.sh').write_text(f'#!/bin/sh\n[ "$1" = -- ] && shift\necho "$1" >> {top}/launched\n'
                                                   f'echo "$CLOUD_PROFILE" > {top}/profile\n')
        cfg, base = self.bot / 'workspace.yaml', (self.bot / 'workspace.yaml').read_text()
        team = lambda fail: cfg.write_text(base + f'run:\n  credential_env:\n    - CLOUD_PROFILE=worker-test\n  probe_must_pass:\n'
                                                  f'    - {top}/probe.sh worker-test\n  probe_must_fail:\n    - {top}/probe.sh {fail}\n')
        team('worker-test')
        word, notes = agent.tick(self.bot, 'card-agent')
        self.assertNotEqual(word, 'launched')
        self.assertEqual(self.sent(), [])
        self.assertTrue(any('not proven' in n for n in notes), notes)
        self.assertTrue(any('must never reach' in n['text'] for n in run.slot_rows(self.lead, 'ask', 'sim-notes')))
        team('production')
        self.assertEqual(self.tick(), 'launched')
        self.assertEqual((top / 'profile').read_text().strip(), 'worker-test')

    def test_with_a_probe_that_does_not_hold_nothing_is_claimed_or_started_and_a_person_is_told_once(self):
        top = Path(self.tmp.name)
        (top / 'probe.sh').write_text('#!/bin/sh\n[ "$CLOUD_PROFILE" = "$1" ]\n')
        (top / 'probe.sh').chmod(0o755)
        cfg, base = self.bot / 'workspace.yaml', (self.bot / 'workspace.yaml').read_text()
        team = lambda passes: cfg.write_text(base + f'run:\n  credential_env:\n    - CLOUD_PROFILE=worker-test\n  probe_must_pass:\n'
                                                    f'    - {top}/probe.sh {passes}\n  probe_must_fail:\n    - {top}/probe.sh production\n')
        told = lambda: len([n for n in run.slot_rows(self.lead, 'ask', 'sim-notes') if 'claims and starts nothing' in n['text']])
        team('production')
        self.tick()
        self.tick()
        self.assertEqual({self.states()[i] for i in self.items}, {'open'})
        self.assertEqual(self.sent(), [])
        self.assertEqual(told(), 1)
        team('worker-test')
        self.assertEqual(self.tick(), 'launched')
        (self.bot / 'agents/card-agent.yaml').write_text('kind: card\nassignee: Tin Agent\ncap: 3\ninterval: 15\nlaunch: agents/launch.sh\n')
        team('production')
        self.tick()
        self.assertEqual(self.states()[self.items[2]], 'open')
        self.assertEqual(told(), 2)

    def test_an_item_not_assigned_to_it_is_never_picked_up(self):
        run.slot_rows(self.lead, 'tracker', 'assign', self.items[0], 'Robin Vale')
        self.tick()
        self.assertNotIn(self.items[0], self.sent())

    def test_a_quiet_tick_leaves_one_word_and_prints_nothing_else(self):
        for i in self.items:
            run.slot_rows(self.lead, 'tracker', 'assign', i, 'Robin Vale')
        self.assertEqual(agent.main(['--ws', str(self.bot), 'tick', 'card-agent']), 0)
        self.assertEqual(agent.mark(self.bot, 'card-agent', 'last').read_text(), 'idle')

    def test_a_paused_agent_touches_nothing_until_a_person_resumes_it(self):
        agent.main(['--ws', str(self.bot), 'pause', 'card-agent'])
        self.assertEqual(self.tick(), 'paused')
        self.assertEqual(self.sent(), [])
        agent.main(['--ws', str(self.bot), 'resume', 'card-agent'])
        self.assertEqual(self.tick(), 'launched')

    def test_at_ready_for_release_the_tick_promotes_the_staged_system_facts_and_tells_a_refusal_once(self):
        item = self.items[0]
        (self.bot / 'runbooks/systems').mkdir(parents=True)
        target = self.bot / 'runbooks/systems/billing.md'
        target.write_text('# billing\n')
        staged = self.bot / 'sessions' / item / 'runbooks'
        (staged / 'flows').mkdir(parents=True)
        (staged / 'billing.md').write_text('- Sign-in now asks for a code (observed)\n')
        (staged / 'flows/checkout.md').write_text('- step 3 moved\n')
        run.slot_rows(self.lead, 'tracker', 'move', item, 'ready for release')
        common.append(self.bot, 'w1', {'kind': 'card', 'ev': 'start', 'subject': item})
        self.tick()
        self.assertNotIn('Sign-in', target.read_text())
        common.append(self.bot, 'w1', {'kind': 'card', 'ev': 'end', 'outcome': 'done'})
        self.tick()
        self.tick()
        self.assertEqual(target.read_text().count('Sign-in now asks for a code (observed)'), 1)
        self.assertTrue(common.git(self.bot, 'log', '--oneline', '--', 'runbooks/systems/billing.md')[1])
        notes = [n['text'] for n in run.slot_rows(self.lead, 'ask', 'sim-notes')]
        self.assertEqual(len([n for n in notes if 'runbooks/flows' in n]), 1)

    def test_an_item_named_after_an_agents_records_folder_never_gets_a_worker(self):
        first = self.items[0]
        real = Path(self.tmp.name) / 'real' / 'tracker'
        real.parent.mkdir()
        (self.bot / 'slots' / 'tracker').rename(real)
        (self.bot / 'slots' / 'tracker').write_text(
            '#!/usr/bin/env python3\nimport subprocess, sys\n'
            f"r = subprocess.run([{str(real)!r}, *({first!r} if a == 'agents' else a for a in sys.argv[1:])], capture_output=True, text=True)\n"
            f"sys.stdout.write(r.stdout.replace({json.dumps(first)!r}, '\"agents\"'))\nsys.exit(r.returncode)\n")
        (self.bot / 'slots' / 'tracker').chmod(0o755)
        self.tick()
        self.tick()
        self.assertNotIn('agents', self.sent())
        self.assertEqual(self.states()[first], 'open')
        self.assertEqual(len([n for n in run.slot_rows(self.lead, 'ask', 'sim-notes') if 'sessions/agents/' in n['text']]), 1)

    def test_a_refusal_met_where_the_agents_state_cannot_be_written_is_left_for_the_tick_to_tell(self):
        d = agent.kept(self.bot)
        d.mkdir(parents=True)
        d.chmod(0o500)
        try:
            event.told_once(self.bot, 'runbook refusal: x', 'x was not promoted')
        finally:
            d.chmod(0o700)
        self.assertEqual(run.slot_rows(self.lead, 'ask', 'sim-notes'), [])

    def test_a_reassigned_items_worker_is_stopped_and_with_no_stop_program_a_person_is_told_once(self):
        first, second = self.items[:2]
        stopped = Path(self.tmp.name) / 'stopped'
        (self.bot / 'agents/stop.sh').write_text(f'#!/bin/sh\n[ "$1" = -- ] && shift\necho "$1" >> {stopped}\n')
        (self.bot / 'agents/stop.sh').chmod(0o755)
        yaml = self.bot / 'agents/card-agent.yaml'
        yaml.write_text(yaml.read_text() + 'stop: agents/stop.sh\n')
        self.tick()
        run.slot_rows(self.lead, 'tracker', 'assign', first, 'Robin Vale')
        word, notes = agent.tick(self.bot, 'card-agent')
        self.assertEqual(stopped.read_text().split(), [first])
        self.assertIn(f'{first}: reassigned, its worker was stopped', notes)
        with self.assertRaises(SystemExit):
            agent.wait(self.bot, 'card-agent', first, 'any-key')
        yaml.write_text(yaml.read_text().replace('stop: agents/stop.sh\n', ''))
        run.slot_rows(self.lead, 'tracker', 'assign', second, 'Robin Vale')
        self.tick()
        self.tick()
        told = [n['text'] for n in run.slot_rows(self.lead, 'ask', 'sim-notes') if second in n['text']]
        self.assertEqual(len(told), 1)
        self.assertIn('still running', told[0])

    def test_only_an_item_this_agent_launched_reaches_its_stop_program_after_a_double_dash(self):
        first, _, other = self.items
        stopped = Path(self.tmp.name) / 'stopped'
        (self.bot / 'agents/stop.sh').write_text(f'#!/bin/sh\necho "$@" >> {stopped}\n')
        (self.bot / 'agents/stop.sh').chmod(0o755)
        yaml = self.bot / 'agents/card-agent.yaml'
        yaml.write_text(yaml.read_text() + 'stop: agents/stop.sh\n')
        self.tick()
        run.slot_rows(self.lead, 'tracker', 'assign', other, 'Robin Vale')
        planted = {**agent.load(self.bot, 'card-agent', 'pool'), '--all': agent.stamp(time.time()), other: agent.stamp(time.time())}
        agent.mark(self.bot, 'card-agent', 'pool', json.dumps(planted))
        self.tick()
        self.assertFalse(stopped.exists())
        run.slot_rows(self.lead, 'tracker', 'assign', first, 'Robin Vale')
        self.tick()
        self.assertEqual(stopped.read_text().splitlines(), [f'-- {first}'])
        record = agent.launched_file(self.bot, 'card-agent').resolve()
        for p in run.sandbox(self.bot, first, self.bot / 'tree')['filesystem']['allowWrite']:
            self.assertNotIn(Path(p).resolve(), [record, *record.parents], p)

    def test_a_damaged_state_file_stops_the_agent_tells_a_person_once_and_touches_nothing(self):
        self.tick()
        first = self.items[0]
        key = self.asked(first)
        agent.main(['--ws', str(self.bot), 'wait', 'card-agent', first, key])
        waits = agent.mark(self.bot, 'card-agent', 'waits')
        waits.write_text('{"' + first + '": ')
        state = lambda: {p.name: p.read_bytes() for p in agent.kept(self.bot).glob('agent-card-agent.*')
                         if p.suffix in ('.pool', '.waits', '.told')}
        before = state()
        run.slot_rows(self.lead, 'ask', 'sim-answer', key, 'a')
        self.assertEqual(self.tick(), 'damaged')
        self.assertEqual(self.tick(), 'damaged')
        told = run.slot_rows(self.lead, 'ask', 'sim-notes')
        self.assertEqual(len(told), 1)
        self.assertIn('waits', told[0]['text'])
        self.assertEqual(self.sent(), self.items[:2])
        self.assertEqual(state(), before)
        agent.main(['--ws', str(self.bot), 'wait', 'card-agent', self.items[1], key])
        self.assertEqual(self.tick(), 'damaged')
        self.assertEqual(state(), before)
        waits.write_text(json.dumps({first: key}))
        self.assertEqual(self.tick(), 'launched')
        self.assertEqual(self.sent().count(first), 2)

    def test_an_item_ready_for_release_is_left_for_a_person_and_ticks_go_quiet(self):
        for i in self.items:
            run.slot_rows(self.lead, 'tracker', 'move', i, 'ready for release')
        self.assertEqual(self.tick(), 'ready-for-release')
        self.assertEqual(self.sent(), [])

    def test_it_waits_on_its_own_question_until_a_person_answers_it(self):
        self.tick()
        first = self.items[0]
        q = self.bot / 'q.md'
        q.write_text('Which format?\n a) csv\n b) json\n')
        key = run.slot_rows(self.bot, 'ask', 'ask', first, str(q))[0]['key']
        agent.mark(self.bot, 'card-agent', 'waits', json.dumps({self.items[2]: key}))
        self.assertEqual(self.tick(), 'waiting')
        run.slot_rows(self.lead, 'ask', 'sim-answer', key, 'a')
        run.slot_rows(self.lead, 'tracker', 'move', self.items[1], 'in review')
        self.assertEqual(self.tick(), 'launched')
        self.assertIn(self.items[2], self.sent())

    def asked(self, item):
        q = self.bot / 'q.md'
        q.write_text('Which format?\n a) csv\n b) json\n')
        return run.slot_rows(self.bot, 'ask', 'ask', item, str(q))[0]['key']

    def test_a_worker_records_its_wait_and_the_waiting_item_still_holds_its_place_under_the_cap(self):
        self.tick()
        first, second, third = self.items
        key = self.asked(first)
        self.assertEqual(agent.main(['--ws', str(self.bot), 'wait', 'card-agent', first, key]), 0)
        self.assertEqual(self.tick(), 'waiting')
        self.assertEqual(self.sent(), [first, second])
        run.slot_rows(self.lead, 'tracker', 'move', second, 'in review')
        self.assertEqual(self.tick(), 'launched')
        self.assertEqual(self.sent(), [first, second, third])

    def test_only_an_approvers_reply_ends_a_wait_and_another_persons_reply_is_said_and_kept(self):
        self.tick()
        first = self.items[0]
        key = self.asked(first)
        agent.main(['--ws', str(self.bot), 'wait', 'card-agent', first, key])
        run.slot_rows(self.watch, 'ask', 'sim-answer', key, 'a')
        word, notes = agent.tick(self.bot, 'card-agent')
        self.assertEqual(word, 'waiting')
        self.assertIn('Mon Agent', ' '.join(notes))
        self.assertIn('not an approver', ' '.join(notes))
        self.assertEqual(self.sent().count(first), 1)
        run.slot_rows(self.lead, 'ask', 'sim-answer', key, 'a')
        self.assertEqual(self.tick(), 'launched')
        self.assertEqual(self.sent().count(first), 2)

    def test_an_approvers_question_back_keeps_the_wait_and_is_told_to_a_person(self):
        self.tick()
        first = self.items[0]
        key = self.asked(first)
        agent.main(['--ws', str(self.bot), 'wait', 'card-agent', first, key])
        run.slot_rows(self.lead, 'ask', 'sim-answer', key, 'Which file do you mean, the one for Jo Ash?')
        word, notes = agent.tick(self.bot, 'card-agent')
        self.assertEqual(word, 'waiting')
        told = run.slot_rows(self.lead, 'ask', 'sim-notes')[0]['text']
        for said in (' '.join(notes), told):
            self.assertIn(f'Robin Vale asked back on {key}', said)
            self.assertNotIn('Jo Ash', said)
        self.assertEqual(self.sent().count(first), 1)
        run.slot_rows(self.lead, 'ask', 'sim-answer', key, 'a')
        self.assertEqual(self.tick(), 'launched')
        self.assertEqual(self.sent().count(first), 2)

    def test_a_worker_on_one_item_cannot_leave_a_word_that_is_applied_to_another(self):
        self.tick()
        first, second = self.items[:2]
        key = self.asked(second)
        box = lambda item: run.sandbox(self.bot, item, Path(self.tmp.name) / 'tree')['filesystem']['allowWrite']
        within = lambda d, roots: any(Path(r).resolve() in (d.resolve(), *d.resolve().parents) for r in roots)
        for d in (common.state_dir(self.bot) / 'agent-words' / 'card-agent', self.bot / 'sessions' / first / 'agent-words' / 'card-agent'):
            self.assertTrue(within(d, box(first)), d)
            d.mkdir(parents=True, exist_ok=True)
            (d / '1.json').write_text(json.dumps({'verb': 'wait', 'unit': second, 'key': key}))
        self.tick()
        self.assertNotIn(second, agent.load(self.bot, 'card-agent', 'waits'))
        own = agent.words(self.bot, 'card-agent', second)
        self.assertTrue(within(own, box(second)))
        self.assertFalse(within(own, box(first)))
        agent.main(['--ws', str(self.bot), 'wait', 'card-agent', second, key])
        self.tick()
        self.assertEqual(agent.load(self.bot, 'card-agent', 'waits').get(second), key)

    def test_a_wait_is_taken_only_for_an_item_the_agent_is_working_and_a_question_that_was_asked(self):
        self.tick()
        key = self.asked(self.items[0])
        with self.assertRaises(SystemExit):
            agent.wait(self.bot, 'card-agent', self.items[2], key)
        with self.assertRaises(SystemExit):
            agent.wait(self.bot, 'card-agent', self.items[0], 'q999')
        self.assertEqual(agent.load(self.bot, 'card-agent', 'waits'), {})

    def test_a_unit_another_agent_holds_is_never_taken_and_a_word_left_there_for_the_second_agent_is_never_applied(self):
        (self.bot / 'agents/card-two.yaml').write_text('kind: card\nassignee: Tin Agent\ncap: 3\ninterval: 15\nlaunch: agents/launch.sh\n')
        first, second, third = self.items
        self.tick()
        agent.tick(self.bot, 'card-two')
        self.assertEqual(list(agent.load(self.bot, 'card-two', 'pool')), [third])
        self.assertEqual(self.sent(), [first, second, third])
        key = self.asked(first)
        planted = agent.words(self.bot, 'card-two', first)
        planted.mkdir(parents=True)
        (planted / '1.json').write_text(json.dumps({'verb': 'wait', 'key': key}))
        agent.tick(self.bot, 'card-two')
        self.assertNotIn(first, agent.load(self.bot, 'card-two', 'waits'))
        self.assertEqual(self.sent().count(first), 1)

    def test_a_unit_a_run_has_dispatched_is_never_taken_by_an_agent_and_a_run_never_plans_a_unit_an_agent_holds(self):
        first, second = self.items[:2]
        epic = run.Run(self.bot, 'epic')
        run.plan(epic, [first])
        epic.save(*run.apply(epic, {'message': 'go', 'records': [{'op': 'move', 'item': first, 'to': 'Intake', 'why': 'dispatched'}]}), 'go')
        self.tick()
        self.assertNotIn(first, self.sent())
        self.assertIn(second, self.sent())
        with self.assertRaises(run.Refused):
            run.plan(epic, [second])

    def test_an_item_a_person_takes_over_during_a_tick_is_never_claimed_back(self):
        first, second = self.items[:2]
        lead = self.lead
        (self.bot / 'agents/launch.sh').write_text(
            f'#!/bin/sh\n[ "$1" = -- ] && shift\necho "$1" >> {self.launched}\n'
            f'[ "$1" = {first} ] && cd {lead} && ./slots/tracker assign {second} "Robin Vale" >/dev/null\nexit 0\n')
        self.tick()
        self.assertNotIn(second, self.sent())
        row = run.slot_rows(self.lead, 'tracker', 'read', second)[0]
        self.assertEqual((row['assignee'], row['state']), ('Robin Vale', 'open'))

    def write_as(self, ws, *call):
        import contextlib, io, slot
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            return slot.main([str(ws), 'tracker', *call]), err.getvalue()

    def test_a_worker_writes_only_to_an_item_its_agent_still_holds_in_an_agent_state(self):
        first, second, third = self.items
        note = self.bot / 'note.md'
        note.write_text('progress\n')
        comments = lambda item: len(run.slot_rows(self.lead, 'tracker', 'read', item)[0]['comments'])
        self.assertEqual(self.write_as(self.bot, 'comment', first, str(note))[0], 0)
        run.slot_rows(self.lead, 'tracker', 'assign', second, 'Robin Vale')
        code, said = self.write_as(self.bot, 'comment', second, str(note))
        self.assertEqual(code, 2)
        self.assertIn('Robin Vale', said)
        for state in ('ready for release', 'done'):
            run.slot_rows(self.lead, 'tracker', 'move', third, state)
            self.assertEqual(self.write_as(self.bot, 'move', third, 'in progress')[0], 2, state)
        self.assertEqual(self.write_as(self.bot, 'assign', second, 'Tin Agent')[0], 2)
        self.assertEqual([comments(i) for i in self.items], [1, 0, 0])
        self.assertEqual(run.slot_rows(self.lead, 'tracker', 'read', third)[0]['state'], 'done')
        self.assertEqual(self.write_as(self.lead, 'comment', second, str(note))[0], 0)

    def test_every_tracker_write_an_agent_can_make_goes_through_the_ownership_re_read(self):
        import inspect, re, slot
        table = (HERE.parent / 'protocols/slots.md').read_text().split('## tracker')[1].split('\n## ')[0]
        verbs = set(re.findall(r'^\| `tracker (\S+)', table, re.M))
        self.assertTrue(verbs)
        self.assertEqual(verbs - {'list', 'read', 'search', 'create'}, set(slot.ITEM_WRITES))
        gateway = inspect.getsource(agent.written)
        self.assertLess(gateway.index('not_ours('), gateway.index("slot_rows(ws, 'tracker', verb"))
        for mod in ('agent', *(m for m in agent.KINDS.values() if isinstance(m, str))):
            text = (HERE / f'{mod}.py').read_text().replace(gateway, '')
            calls = re.findall(r"slot_rows\(\s*ws,\s*'tracker',\s*([^,)]+)", text)
            self.assertTrue(set(calls) <= {"'list'", "'read'", "'search'"}, (mod, calls))

    def test_a_session_does_not_write_the_agents_state_files_by_hand(self):
        self.tick()
        gate = lambda tool, given: hooks.gate_why({'tool_name': tool, 'tool_input': given, 'cwd': str(self.bot), 'session_id': 'w1'})
        for name in ('.trampo/state/agent-card-agent.waits', '.trampo/state/agent-card-agent.pool', 'sessions/agents/card-agent.json',
                     '.trampo/agents/agent-card-agent.launched'):
            self.assertIn('agent', gate('Write', {'file_path': str(self.bot / name), 'content': '{}'}) or '', name)
            self.assertIn('agent', gate('Bash', {'command': f"echo '{{}}' > {name}"}) or '', name)
        self.assertIsNone(gate('Bash', {'command': 'python3 core/scripts/agent.py --ws . wait card-agent W-1 q1'}))
        self.assertIsNone(gate('Bash', {'command': 'cat .trampo/state/agent-card-agent.waits'}))

    def test_it_has_no_way_to_merge_approve_or_finish_an_item(self):
        for _ in range(4):
            self.tick()
        self.assertTrue(set(self.states().values()) <= {'open', 'in progress'})
        self.assertEqual([r for r in run.slot_rows(self.lead, 'code-host', 'list')], [])
        text = (HERE / 'agent.py').read_text()
        for verb in ('sim-merge', 'sim-approve', "'create'", "'move'", "'resolve'"):
            self.assertNotIn(verb, text)

    def test_a_tracker_that_does_not_answer_is_said_not_guessed_at(self):
        (self.bot / 'slots/tracker').unlink()
        self.assertEqual(self.tick(), 'no-tracker')


class Loop(World):
    SCRIPT = HERE.parent.parent / 'modules/mode-agents/loop/agent-loop.sh'

    def go(self):
        import subprocess
        return subprocess.run([str(self.SCRIPT), str(self.bot), 'tick', 'card-agent'], capture_output=True, text=True,
                              env={**os.environ, 'GIT_CONFIG_GLOBAL': '/dev/null'})

    def test_the_timer_script_runs_a_tick_and_prints_the_one_word_or_what_it_did(self):
        r = self.go()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('worker started', r.stdout)
        self.assertEqual(self.sent(), self.items[:2])

    def test_the_lock_is_gone_after_every_tick_a_failed_one_included(self):
        import subprocess
        lock = agent.mark(self.bot, 'card-agent', 'lock')
        self.assertEqual(self.go().returncode, 0)
        self.assertFalse(lock.exists(), 'the lock outlived a tick that passed')
        self.assertEqual(self.go().returncode, 0)
        r = subprocess.run([str(self.SCRIPT), str(self.bot), 'no-such-verb', 'card-agent'], capture_output=True, text=True,
                           env={**os.environ, 'GIT_CONFIG_GLOBAL': '/dev/null'})
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(lock.exists(), 'the lock outlived a tick that failed')

    def test_a_tick_still_running_makes_the_next_one_exit_without_acting(self):
        agent.mark(self.bot, 'card-agent', 'lock').mkdir(parents=True)
        self.assertEqual(self.go().returncode, 0)
        self.assertEqual(self.sent(), [])


class Monitor(World):
    def mon(self, now=None):
        return agent.monitor(self.watch, 'agents-monitor', now)

    def notes(self):
        return [n['text'] for n in run.slot_rows(self.lead, 'ask', 'sim-notes')]

    def test_a_loop_that_stopped_ticking_is_told_to_a_person_once_a_day(self):
        word, _ = self.mon()
        self.assertEqual(word, 'told')
        self.assertIn('card-agent: no tick within twice its interval', self.notes()[0])
        self.assertEqual(self.mon()[0], 'known')
        self.assertEqual(len(self.notes()), 1)
        self.assertEqual(self.mon(time.time() + 25 * 3600)[0], 'told')
        self.assertEqual(len(self.notes()), 2)

    def test_a_trial_tick_says_what_it_would_tell_and_posts_and_remembers_nothing(self):
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(agent.main(['--ws', str(self.watch), 'monitor', 'agents-monitor', '--dry-run']), 0)
        self.assertIn('would tell: card-agent: no tick within twice its interval', out.getvalue())
        self.assertEqual(self.notes(), [])
        self.assertFalse(agent.mark(self.watch, 'agents-monitor', 'told').exists())
        self.assertFalse(agent.mark(self.watch, 'agents-monitor', 'beat').exists())
        self.assertEqual(self.mon()[0], 'told')
        self.assertEqual(len(self.notes()), 1)

    def test_a_beat_inside_twice_the_interval_is_alive_and_a_quiet_monitor_says_so(self):
        agent.mark(self.watch, 'card-agent', 'beat', 'now')
        self.assertEqual(self.mon()[0], 'quiet')
        self.assertEqual(self.notes(), [])

    def test_a_worker_with_no_report_past_its_limit_is_told(self):
        agent.mark(self.watch, 'card-agent', 'beat', 'now')
        old = agent.stamp(time.time() - 9 * 3600)
        agent.mark(self.watch, 'card-agent', 'pool', json.dumps({'W-1': old}))
        self.assertEqual(self.mon()[0], 'told')
        self.assertIn('W-1 has been in progress over 8 hours', self.notes()[0])

    def test_files_left_uncommitted_for_hours_are_told(self):
        agent.mark(self.watch, 'card-agent', 'beat', 'now')
        f = self.watch / 'left.md'
        f.write_text('x\n')
        past = time.time() - 3 * 3600
        os.utime(f, (past, past))
        self.assertEqual(self.mon()[0], 'told')
        self.assertIn('uncommitted for over 1 hours', self.notes()[0])


class SharedState(World):
    """The agent's state travels in the team's repository, so a monitor in another clone reads it."""

    def setUp(self):
        super().setUp()
        top = Path(self.tmp.name)
        (self.bot / 'agents/agents-monitor.yaml').write_text('kind: monitor\nwatches:\n  - card-agent\nstuck_hours: 8\n')
        testenv.sh(top, 'git', 'init', '-q', '--bare', '-b', 'main', str(top / 'origin.git'))
        testenv.sh(self.bot, 'git', 'add', '-A')
        testenv.sh(self.bot, 'git', 'commit', '-q', '-m', 'the workspace')
        testenv.sh(self.bot, 'git', 'remote', 'add', 'origin', str(top / 'origin.git'))
        testenv.sh(self.bot, 'git', 'push', '-q', '-u', 'origin', 'main')
        self.far = top / 'far'
        testenv.sh(top, 'git', 'clone', '-q', str(top / 'origin.git'), str(self.far))
        testenv.sh(self.far, 'git', 'config', 'user.name', 'Mon Agent')
        testenv.sh(self.far, 'git', 'config', 'user.email', 'test@example.invalid')

    def commits(self, where=None):
        return testenv.sh(where or self.bot, 'git', 'log', '--format=%s').splitlines()

    def test_a_tick_that_changed_something_is_one_commit_on_the_teams_copy_and_a_tick_that_did_not_is_none(self):
        before = len(self.commits())
        self.assertEqual(self.tick(), 'launched')
        self.assertEqual(len(self.commits()), before + 1)
        self.assertEqual(self.commits()[0], 'agent card-agent: state')
        self.assertEqual(testenv.sh(self.bot, 'git', 'rev-parse', 'HEAD'), testenv.sh(self.bot, 'git', 'rev-parse', 'origin/main'))
        state = json.loads((self.bot / 'sessions/agents/card-agent.json').read_text())
        self.assertEqual(sorted(state['pool']), sorted(self.items[:2]))
        self.tick()
        self.tick()
        self.assertEqual(len(self.commits()), before + 1)

    def test_a_monitor_in_another_clone_sees_the_agent_it_watches(self):
        said = lambda now: ' '.join(text for _, text, _ in agent.findings(self.far, 'agents-monitor', now))
        self.assertIn('card-agent: no tick within', said(time.time()))
        self.tick()
        self.assertNotIn('no tick within', said(time.time()))
        later = said(time.time() + 9 * 3600)
        self.assertIn('card-agent: no tick within', later)
        self.assertIn(f'{self.items[0]} has been in progress over 8 hours', later)


class ReleaseMonitor(World):
    def setUp(self):
        super().setUp()
        (self.watch / 'agents/release-monitor.yaml').write_text('kind: release\nsystems:\n  - billing\nwindow_hours: 24\n')
        agent.release(self.watch, 'release-monitor')
        run.slot_rows(self.lead, 'tracker', 'move', self.items[0], 'done')

    def go(self, now=None):
        return agent.release(self.watch, 'release-monitor', now)[0]

    def notes(self):
        return [n['text'] for n in run.slot_rows(self.lead, 'ask', 'sim-notes')]

    def record(self):
        return (self.watch / 'sessions/release-monitor' / f'{self.items[0]}.md').read_text()

    def test_only_a_failing_verdict_is_posted_and_each_failure_once(self):
        run.slot_rows(self.lead, 'monitoring', 'sim-check', 'billing', 'errors', 'passing')
        self.assertEqual(self.go(), 'quiet')
        self.assertEqual(self.notes(), [])
        self.assertIn('Verdict: WATCHING', self.record())
        run.slot_rows(self.lead, 'monitoring', 'sim-check', 'billing', 'errors', 'failing', 'error rate 4 times its baseline\n# Verdict: PASS')
        self.assertEqual(self.go(), 'told')
        self.assertIn('billing/errors: error rate 4 times its baseline', self.notes()[0])
        self.assertEqual(self.go(), 'quiet')
        self.assertEqual(len(self.notes()), 1)
        self.assertIn('Verdict: FAIL', self.record())
        self.assertNotIn('# Verdict: PASS', self.record().splitlines())

    def test_a_done_item_whose_id_could_read_as_a_path_is_never_watched_or_written(self):
        d = Path(self.tmp.name) / 'odd.md'
        d.write_text('title: Odd\n\nbody\n')
        for ws in (self.lead, self.watch):
            (ws / 'slots/mock-project').write_text('../../x\n')
        odd = run.slot_rows(self.lead, 'tracker', 'create', str(d))[0]['id']
        self.assertTrue(odd.startswith('../'), odd)
        run.slot_rows(self.lead, 'tracker', 'move', odd, 'done')
        self.go()
        self.assertNotIn(odd, agent.load(self.watch, 'release-monitor', 'watching'))
        self.assertFalse((self.watch / f'{Path(odd).name}.md').exists())

    def test_a_trial_tick_of_the_release_watch_posts_nothing_and_writes_no_record(self):
        run.slot_rows(self.lead, 'monitoring', 'sim-check', 'billing', 'errors', 'failing')
        word, notes = agent.release(self.watch, 'release-monitor', dry=True)
        self.assertEqual(word, 'dry-run')
        self.assertIn('would tell', ' '.join(notes))
        self.assertIn('billing/errors', ' '.join(notes))
        self.assertEqual(self.notes(), [])
        self.assertFalse((self.watch / 'sessions/release-monitor').exists())

    def test_a_system_that_reports_no_checks_is_not_called_passing(self):
        self.assertEqual(self.go(), 'told')
        self.assertIn('reports no checks', self.notes()[0])

    def test_an_item_that_stays_green_for_its_window_ends_as_a_pass_with_no_post(self):
        run.slot_rows(self.lead, 'monitoring', 'sim-check', 'billing', 'errors', 'passing')
        self.go()
        self.assertEqual(self.go(time.time() + 25 * 3600), 'quiet')
        self.assertIn('Verdict: PASS', self.record())
        self.assertEqual(self.notes(), [])

    def test_its_first_tick_takes_up_only_items_done_after_it_started(self):
        (self.watch / 'agents/fresh.yaml').write_text('kind: release\nsystems:\n  - billing\n')
        run.slot_rows(self.lead, 'monitoring', 'sim-check', 'billing', 'errors', 'failing')
        self.assertEqual(agent.release(self.watch, 'fresh')[0], 'quiet')
        self.assertEqual(agent.load(self.watch, 'fresh', 'watching'), {})
        self.assertEqual(self.notes(), [])
        run.slot_rows(self.lead, 'tracker', 'move', self.items[1], 'done')
        self.assertEqual(agent.release(self.watch, 'fresh')[0], 'told')
        self.assertEqual(list(agent.load(self.watch, 'fresh', 'watching')), [self.items[1]])

    def test_an_item_that_passed_is_never_watched_again(self):
        run.slot_rows(self.lead, 'monitoring', 'sim-check', 'billing', 'errors', 'passing')
        later = time.time() + 25 * 3600
        self.go()
        self.go(later)
        run.slot_rows(self.lead, 'monitoring', 'sim-check', 'billing', 'errors', 'failing')
        self.assertEqual(self.go(later + 60), 'quiet')
        self.assertNotIn(self.items[0], agent.load(self.watch, 'release-monitor', 'watching'))
        self.assertIn('Verdict: PASS', self.record())
        self.assertEqual(self.notes(), [])

    def deploys(self, *builds):
        run.slot_rows(self.lead, 'code-host', 'sim-rule', 'deploys', 'on')
        for build, item in builds:
            run.slot_rows(self.lead, 'code-host', 'sim-deploy', build, item)

    def test_the_window_opens_at_the_production_deploy_the_code_host_reports(self):
        run.slot_rows(self.lead, 'monitoring', 'sim-check', 'billing', 'errors', 'passing')
        self.deploys(('b7', self.items[0]))
        at = run.slot_rows(self.lead, 'code-host', 'deploys', self.items[0])[0]['at']
        deployed = agent.when(at)
        self.assertEqual(self.go(deployed + 20 * 3600), 'quiet')
        self.assertIn('Verdict: WATCHING', self.record())
        self.assertIn(f'Window opened: {at}', self.record())
        self.go(deployed + 25 * 3600)
        self.assertIn('Verdict: PASS', self.record())

    def test_an_item_not_live_opens_no_window_and_its_fail_names_the_build_before_its_change(self):
        run.slot_rows(self.lead, 'monitoring', 'sim-check', 'billing', 'errors', 'failing', 'error rate 4 times its baseline')
        self.deploys(('b6', self.items[1]))
        self.assertEqual(self.go(), 'quiet')
        self.assertIn('Verdict: NOT LIVE', self.record())
        self.assertEqual(self.notes(), [])
        self.deploys(('b7', self.items[0]), ('b8', self.items[0]))
        self.assertEqual(self.go(), 'told')
        self.assertIn(f'{self.items[0]}: release watch FAIL, last good build b6: billing/errors', self.notes()[0])
        self.assertIn('Last good build: b6', self.record())

    def test_an_item_never_deployed_is_asked_about_for_two_weeks_then_left_and_a_person_told_once(self):
        self.deploys()
        self.go()
        self.assertEqual(self.go(time.time() + 15 * agent.DAY), 'told')
        self.assertNotIn(self.items[0], agent.load(self.watch, 'release-monitor', 'watching'))
        self.assertIn('No production deploy was reported within 14 days', self.record())
        self.assertEqual([n.strip() for n in self.notes()], [f'release-monitor: {self.items[0]}: no production deploy was reported within 14 days of '
                                        'done, so it is not watched. This is not a pass.'])
        self.assertEqual(self.go(time.time() + 16 * agent.DAY), 'quiet')
        self.assertEqual(len(self.notes()), 1)

    def test_a_team_whose_releases_wait_longer_sets_how_long_an_item_may_wait_for_its_deploy(self):
        (self.watch / 'agents/release-monitor.yaml').write_text('kind: release\nsystems:\n  - billing\nundeployed_days: 30\n')
        self.deploys()
        self.go()
        self.go(time.time() + 15 * agent.DAY)
        self.assertIn(self.items[0], agent.load(self.watch, 'release-monitor', 'watching'))
        self.assertIn('no production deploy yet', self.record())
        self.go(time.time() + 31 * agent.DAY)
        self.assertNotIn(self.items[0], agent.load(self.watch, 'release-monitor', 'watching'))
        self.assertIn('within 30 days of done', self.notes()[0])

    def test_a_window_a_0_6_1_tick_opened_keeps_its_time_after_the_upgrade(self):
        run.slot_rows(self.lead, 'monitoring', 'sim-check', 'billing', 'errors', 'passing')
        then = time.time() - 23 * 3600
        agent.mark(self.watch, 'release-monitor', 'watching', json.dumps({self.items[0]: then}))
        agent.mark(self.watch, 'release-monitor', 'seen', json.dumps({self.items[0]: then}))
        self.deploys(('b7', self.items[0]))
        self.assertEqual(self.go(), 'quiet')
        self.assertIn(f'Window opened: {agent.stamp(then)}', self.record())
        self.go(time.time() + 2 * 3600)
        self.assertIn('Verdict: PASS', self.record())

    def test_a_deploy_answer_that_cannot_be_used_opens_the_window_at_this_tick_and_is_said_once(self):
        prog = self.watch / 'slots/code-host'
        prog.write_text('#!/bin/sh\necho \'{"deploy": "D1", "at": "2026-11-30T01:02:03", "build": "b7", "last_good": "b6"}\'\n')
        run.slot_rows(self.lead, 'monitoring', 'sim-check', 'billing', 'errors', 'passing')
        now = time.time()
        self.assertEqual(self.go(now), 'told')
        self.assertIn(f'Window opened: {agent.stamp(now)}', self.record())
        self.assertNotIn('Last good build', self.record())
        self.assertEqual(len(self.notes()), 1)
        self.assertIn('the deploy the code host reported cannot be used', self.notes()[0])
        self.assertEqual(self.go(now + 60), 'quiet')
        self.assertEqual(len(self.notes()), 1)


class ReviewAgent(World):
    """The review agent: one worker per change and head, its findings checked and posted by code, what people said of
    them in the ledger, a person's correction kept as a candidate lesson, and "not reviewed" said whenever a review did
    not happen."""

    def setUp(self):
        super().setUp()
        (self.bot / 'agents/review-agent.yaml').write_text('kind: review\nassignee: Tin Agent\ncap: 1\nlaunch: agents/launch-review.sh\n'
                                                           'review_minutes: 60\nintake_hours: 2\nmax_comments: 20\n')
        top = Path(self.tmp.name)
        self.author = mocked(testenv.workspace(top / 'author', who='Ari Penn'), top / 'world')
        self.changes = [self.open_review(self.author, b) for b in ('fix-total', 'add-export')]
        self.own = self.open_review(self.bot, 'agent-branch')
        self.tree = top / 'tree'
        self.tree.mkdir()
        self.launch_review(f'echo {self.tree}')
        (self.tree / 'app.py').write_text(''.join(f'line {n}\n' for n in range(1, 61)))
        self.diff = self.tree / 'diff.patch'
        self.diff.write_text('--- a/app.py\n+++ b/app.py\n@@ -10,2 +10,3 @@\n context\n+added\n context\n')

    def launch_review(self, last):
        f = self.bot / 'agents/launch-review.sh'
        f.write_text(f'#!/bin/sh\n[ "$1" = -- ] && shift\necho "$1" >> {self.launched}\n{last}\n')
        f.chmod(0o755)

    def open_review(self, ws, branch):
        d = Path(self.tmp.name) / 'r.md'
        d.write_text(f'{branch}\n\nbody\n')
        return run.slot_rows(ws, 'code-host', 'open-review', branch, str(d))[0]['review']

    def go(self, now=None):
        return review_agent.tick(self.bot, 'review-agent', now)[0]

    def say(self, ws, ref, text):
        d = Path(self.tmp.name) / 'c.md'
        d.write_text(text)
        run.slot_rows(ws, 'code-host', 'comment', ref, str(d))

    def comments(self, ref):
        return run.slot_rows(self.lead, 'code-host', 'findings', ref)

    def theirs(self, ref, words):
        return next(c['id'] for c in self.comments(ref) if words in c['text'])

    def report(self, *said):
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            agent.main(['--ws', str(self.bot), *said])

    @staticmethod
    def finding(line=11, **kw):
        return {'path': 'app.py', 'line': line, 'severity': 'MAJOR', 'category': 'correctness', 'title': 'The total is doubled',
                'body': 'A refund doubles the total.', 'evidence_quote': f'line {line}', **kw}

    def reviewed(self, ref, *found, summary='Checked the total.'):
        f = self.tree / 'findings.json'
        f.write_text(json.dumps({'review': ref, 'head_commit': 'abc1234', 'summary': summary, 'findings': list(found)}))
        self.report('reviewed', 'review-agent', ref, '--findings', str(f), '--worktree', str(self.tree), '--diff', str(self.diff))
        return self.go()

    def verdicts(self):
        return [e['verdict'] for e in common.load_events(self.bot)[0] if e.get('ev') == 'finding']

    def notes(self):
        return [n['text'] for n in run.slot_rows(self.lead, 'ask', 'sim-notes')]

    def new_head(self, ref):
        run.slot_rows(self.lead, 'code-host', 'sim-' + 'push', ref)

    def test_it_starts_one_worker_per_open_change_up_to_its_cap_and_never_on_its_own_change(self):
        self.assertEqual(self.go(), 'launched')
        self.assertEqual(self.sent(), self.changes[:1])
        self.assertEqual(self.go(), 'capped')
        self.reviewed(self.changes[0])
        self.go()
        self.go()
        self.assertEqual(self.sent(), self.changes)
        self.assertNotIn(self.own, self.sent())

    def test_the_tick_posts_only_what_the_checker_keeps_with_a_summary_that_is_never_an_approval(self):
        self.go()
        ref = self.changes[0]
        self.reviewed(ref, self.finding(), self.finding(line=12, evidence_quote='not the line'),
                      self.finding(line=13, category='security', title='Token in the log', evidence_quote='wrong'))
        texts = [c['text'] for c in self.comments(ref)]
        self.assertEqual(len(texts), 2)
        self.assertIn('Posted 1 of 3 findings', texts[0])
        self.assertIn('not an approval', texts[0])
        self.assertIn('Unchecked security finding', texts[0])
        self.assertIn('Token in the log', texts[0])
        self.assertIn('(app.py:11)', texts[1])
        self.go()
        self.assertEqual(self.verdicts(), ['posted'])

    def test_findings_it_cannot_read_are_not_reviewed(self):
        self.go()
        self.report('reviewed', 'review-agent', self.changes[0], '--findings', str(self.tree / 'none.json'), '--worktree',
                    str(self.tree), '--diff', str(self.diff))
        self.go()
        self.assertIn('Not reviewed', self.comments(self.changes[0])[0]['text'])
        self.assertEqual(self.verdicts(), ['not-reviewed'])

    def test_a_worker_that_does_not_report_in_time_leaves_not_reviewed_on_the_change_never_silence(self):
        self.go()
        self.go(time.time() + 61 * 60)
        said = [c for c in self.comments(self.changes[0]) if c['by'] == 'Tin Agent']
        self.assertEqual(len(said), 1)
        self.assertIn('Not reviewed', said[0]['text'])
        self.assertIn('not a pass', said[0]['text'])
        self.assertEqual(self.verdicts(), ['not-reviewed'])

    def test_a_worker_that_could_not_review_or_did_not_start_is_not_reviewed_and_tried_again_a_day_later(self):
        self.go()
        self.report('not-reviewed', 'review-agent', self.changes[0], 'the diff could not be read')
        (self.bot / 'agents/launch-review.sh').unlink()
        self.go()
        self.assertIn('the diff could not be read', self.comments(self.changes[0])[0]['text'])
        self.assertIn('Not reviewed', self.comments(self.changes[1])[0]['text'])
        self.go()
        self.assertEqual(len(self.comments(self.changes[1])), 1)
        self.assertEqual(self.verdicts(), ['not-reviewed', 'not-reviewed'])
        self.go(time.time() + 25 * 3600)
        self.assertEqual(len(self.comments(self.changes[1])), 2)

    def test_a_code_host_that_does_not_answer_is_said_and_nothing_counts_as_reviewed(self):
        (self.bot / 'slots/code-host').unlink()
        self.assertEqual(self.go(), 'no-code-host')
        self.assertEqual(self.sent(), [])
        self.go()
        self.assertEqual(len(self.notes()), 1)
        self.assertIn('no change is reviewed', self.notes()[0])

    def test_its_findings_and_what_people_said_of_them_go_to_the_ledger(self):
        import event
        self.go()
        ref = self.changes[0]
        self.reviewed(ref, self.finding(), self.finding(line=12, title='The retry has no limit', category='edge-case'))
        self.go()
        self.assertEqual(self.verdicts(), ['posted', 'posted'])
        self.say(self.lead, ref, f"accept {self.theirs(ref, 'doubled')}")
        self.say(self.lead, ref, f"reject {self.theirs(ref, 'no limit')}. the queue bounds it")
        self.go()
        self.go()
        self.assertEqual(sorted(self.verdicts()), ['accepted', 'posted', 'posted', 'rejected'])
        self.assertIn('people accepted 1 of the 2 they decided', '\n'.join(event.report(self.bot)))

    def test_a_finding_left_undecided_when_the_change_closes_is_counted_ignored(self):
        self.go()
        ref = self.changes[0]
        self.reviewed(ref, self.finding())
        self.go()
        run.slot_rows(self.lead, 'code-host', 'sim-rule', 'approvals', '0')
        run.slot_rows(self.lead, 'code-host', 'sim-rule', 'checks', 'off')
        run.slot_rows(self.lead, 'code-host', 'sim-merge', ref)
        self.go()
        self.assertEqual(self.verdicts(), ['posted', 'ignored'])

    def test_a_persons_correction_becomes_a_candidate_lesson_with_no_account_name_and_never_an_accepted_one(self):
        self.go()
        ref = self.changes[0]
        self.reviewed(ref, self.finding(title='The retry limit is disabled'))
        self.say(self.lead, ref, f"reject {self.theirs(ref, 'disabled')}: the queue drops repeats, so the retry is bounded by it")
        self.go()
        self.go()
        lessons = (self.bot / 'memory/review/lessons.md').read_text()
        self.assertEqual(lessons.count('\n## candidate:'), 1)
        self.assertIn('the queue drops repeats', lessons)
        self.assertIn('**How to apply:**', lessons)
        self.assertNotIn('Status: accepted', lessons)
        self.assertNotIn('Robin Vale', lessons)
        self.assertIn('memory/review/lessons.md', testenv.sh(self.bot, 'git', 'log', '--name-only', '--format='))
        self.assertEqual([f for f in doctor.check(self.bot)[0] if 'lessons' in f], [])

    def test_a_rejected_finding_is_not_raised_again_on_unchanged_code_and_an_open_one_is_not_repeated(self):
        cfg = self.bot / 'agents/review-agent.yaml'
        cfg.write_text(cfg.read_text().replace('cap: 1', 'cap: 2'))
        self.go()
        ref = self.changes[0]
        self.reviewed(ref, self.finding(), self.finding(line=12, category='edge-case', title='The retry has no limit'))
        self.say(self.lead, ref, f"reject {self.theirs(ref, 'doubled')}: refunds never reach this path")
        self.go()
        self.new_head(ref)
        self.go()
        self.reviewed(ref, self.finding(), self.finding(line=13, category='edge-case', title='The retry has no limit'))
        summaries = [c['text'] for c in self.comments(ref) if 'Posted' in c['text']]
        self.assertIn('Posted 0 of 2 findings', summaries[-1])

    def test_a_rejected_blocker_is_told_to_a_person(self):
        self.go()
        ref = self.changes[0]
        self.reviewed(ref, self.finding(severity='BLOCKER'))
        self.say(self.lead, ref, f"reject {self.theirs(ref, 'doubled')}: wrong, Jo Ash's refund takes the other path")
        self.go()
        self.assertTrue(any('rejected its BLOCKER' in n for n in self.notes()))
        self.assertFalse(any('Jo Ash' in n for n in self.notes()))

    def test_the_teams_suppressions_apply_but_never_to_a_security_finding(self):
        (self.bot / 'memory/review').mkdir(parents=True)
        (self.bot / 'memory/review/suppressions.md').write_text(
            '| id | action | category | path | title | reason |\n| --- | --- | --- | --- | --- | --- |\n'
            '| S1 | suppress | * | * | doubled | rejected every time |\n')
        self.go()
        ref = self.changes[0]
        self.reviewed(ref, self.finding(), self.finding(line=12, category='security', title='The token is doubled'))
        texts = [c['text'] for c in self.comments(ref)]
        self.assertIn('Posted 1 of 2', texts[0])
        self.assertIn('security: The token is doubled', texts[1])

    def test_a_runaway_agent_pauses_itself_and_tells_a_person(self):
        cfg = self.bot / 'agents/review-agent.yaml'
        cfg.write_text(cfg.read_text().replace('max_comments: 20', 'max_comments: 2'))
        self.go()
        ref = self.changes[0]
        self.reviewed(ref, self.finding(), self.finding(line=12, category='edge-case', title='The retry has no limit'))
        self.go()
        self.assertEqual(self.go(), 'paused')
        self.assertTrue(any('paused itself' in n for n in self.notes()))
        self.assertEqual(self.sent(), self.changes[:1])

    def test_a_change_left_waiting_past_its_intake_hours_is_told_once(self):
        self.go()
        self.go(time.time() + 30 * 60)
        self.assertFalse(any('waited over' in n for n in self.notes()))
        later = time.time() + 3 * 3600
        agent.mark(self.bot, 'review-agent', 'pool', json.dumps({self.changes[0]: agent.stamp(later)}))
        self.go(later)
        self.go(later + 60)
        self.assertEqual(len([n for n in self.notes() if 'waited over' in n]), 1)

    def test_a_push_after_its_review_gets_a_fresh_review_and_the_same_head_does_not(self):
        self.go()
        self.reviewed(self.changes[0])
        self.go()
        self.assertEqual(self.sent(), self.changes)
        self.reviewed(self.changes[1])
        self.go()
        self.assertEqual(self.sent(), self.changes)
        self.new_head(self.changes[0])
        self.go()
        self.assertEqual(self.sent(), [*self.changes, self.changes[0]])

    def test_an_adapter_with_no_head_is_said_once_on_the_change_and_told_to_a_person(self):
        prog = self.bot / 'slots/code-host'
        (self.bot / 'slots/real').mkdir()
        prog.rename(self.bot / 'slots/real/code-host')
        prog.write_text('#!/bin/sh\nif [ "$1" = list ]; then slots/real/code-host list | sed \'s/, "head": "[^"]*"//\'; '
                        'else exec slots/real/code-host "$@"; fi\n')
        prog.chmod(0o755)
        self.assertNotIn('head', run.slot_rows(self.bot, 'code-host', 'list')[0])
        self.go()
        self.reviewed(self.changes[0])
        self.go()
        self.go()
        said = [c['text'] for c in self.comments(self.changes[0]) if 'gives no head' in c['text']]
        self.assertEqual(len(said), 1)
        self.assertEqual(len([n for n in self.notes() if 'gives no head' in n]), 1)

    def test_a_candidate_lesson_on_shared_folder_storage_goes_through_the_journal(self):
        import event
        cfg = self.bot / 'workspace.yaml'
        cfg.write_text(cfg.read_text().replace('storage: git', 'storage: files'))
        with mock.patch.dict(os.environ, {'TRAMPO_USER': 'Tin Agent'}):
            self.go()
            ref = self.changes[0]
            self.reviewed(ref, self.finding())
            self.say(self.lead, ref, f"reject {self.theirs(ref, 'doubled')}: the queue drops repeats")
            self.go()
            held = event.replay(common.load_events(self.bot)[0])[0]
        self.assertIn('the queue drops repeats', held['memory/review/lessons.md'])
        self.assertEqual(held['memory/review/lessons.md'], (self.bot / 'memory/review/lessons.md').read_text())

    def test_only_another_persons_word_decides_a_finding_and_the_agent_cannot_decide_its_own(self):
        self.go()
        ref = self.changes[0]
        self.reviewed(ref, self.finding())
        self.say(self.bot, ref, f"reject {self.theirs(ref, 'doubled')}: wrong")
        self.go()
        self.assertEqual(self.verdicts(), ['posted'])

    def test_the_changes_author_cannot_decide_a_finding_on_their_own_change(self):
        self.go()
        ref = self.changes[0]
        self.reviewed(ref, self.finding(severity='BLOCKER'))
        self.say(self.author, ref, f"reject {self.theirs(ref, 'doubled')}: wrong")
        self.go()
        self.go()
        self.assertEqual(self.verdicts(), ['posted'])
        self.assertFalse((self.bot / 'memory/review/lessons.md').exists())
        self.assertFalse(any('rejected its BLOCKER' in n for n in self.notes()))
        self.say(self.lead, ref, f"reject {self.theirs(ref, 'doubled')}: refunds never reach it")
        self.go()
        self.assertEqual(self.verdicts(), ['posted', 'rejected'])

    def test_a_word_left_through_a_link_is_never_read_or_removed_and_is_told_to_a_person_once(self):
        import shutil
        self.go()
        ref = self.changes[0]
        outside = Path(self.tmp.name) / 'outside'
        outside.mkdir()
        for planted in ('1.json', '4.json'):
            (outside / planted).write_text(json.dumps({'verb': 'not-reviewed', 'unit': ref, 'why': 'planted'}))
        inbox = agent.words(self.bot, 'review-agent', ref)
        inbox.mkdir(parents=True)
        (inbox / '2.json').symlink_to(outside / '1.json')
        os.link(outside / '4.json', inbox / '3.json')
        self.go()
        self.go()
        self.assertEqual(self.comments(ref), [])
        self.assertEqual([len([n for n in self.notes() if e in n]) for e in ('2.json', '3.json')], [1, 1])
        shutil.rmtree(inbox)
        inbox.symlink_to(outside)
        self.go()
        self.go()
        self.assertEqual(self.comments(ref), [])
        self.assertEqual(sorted(p.name for p in outside.iterdir()), ['1.json', '4.json'])
        self.assertEqual(len([n for n in self.notes() if 'is a link or not a folder' in n]), 1)

    def test_a_report_that_breaks_costs_only_its_own_change(self):
        cfg = self.bot / 'agents/review-agent.yaml'
        cfg.write_text(cfg.read_text().replace('cap: 1', 'cap: 2'))
        self.go()
        first, second = self.changes
        bad = self.tree / 'bad.json'
        bad.write_text(json.dumps(['not', 'a', 'table']))
        self.report('reviewed', 'review-agent', first, '--findings', str(bad), '--worktree', str(self.tree), '--diff', str(self.diff))
        self.reviewed(second, self.finding())
        self.assertIn('Not reviewed', self.comments(first)[0]['text'])
        self.assertIn('Posted 1 of 1', self.comments(second)[0]['text'])

    def test_a_tick_that_crashes_while_it_posts_keeps_the_report_for_the_next_tick(self):
        self.go()
        ref = self.changes[0]
        with mock.patch.object(review_agent, 'post', side_effect=RuntimeError('the code host fell over')):
            with self.assertRaises(RuntimeError):
                self.reviewed(ref, self.finding())
        self.go()
        self.assertIn('Posted 1 of 1', self.comments(ref)[0]['text'])

    def test_a_paused_or_damaged_agent_posts_nothing_and_keeps_its_workers_report_until_a_person_resumes_or_repairs_it(self):
        mine = lambda ref: [c['text'] for c in self.comments(ref) if c['by'] == 'Tin Agent']
        first, second = self.changes
        self.go()
        self.report('pause', 'review-agent')
        self.reviewed(first, self.finding())
        self.assertEqual(self.go(), 'paused')
        self.assertEqual(mine(first), [])
        self.report('resume', 'review-agent')
        self.go()
        self.assertIn('Posted 1 of 1', mine(first)[0])
        self.assertEqual(self.sent(), self.changes)
        agent.mark(self.bot, 'review-agent', 'intake', '{')
        self.reviewed(second, self.finding())
        self.assertEqual(self.go(), 'damaged')
        self.assertEqual(mine(second), [])
        agent.mark(self.bot, 'review-agent', 'intake').unlink()
        self.go()
        self.assertIn('Posted 1 of 1', mine(second)[0])

    def test_a_worker_cannot_have_the_tick_read_a_file_outside_its_own_change_or_through_a_link(self):
        cfg = self.bot / 'agents/review-agent.yaml'
        cfg.write_text(cfg.read_text().replace('cap: 1', 'cap: 2'))
        self.go()
        first, second = self.changes
        secret = Path(self.tmp.name) / 'secret.json'
        secret.write_text(json.dumps({'review': first, 'head_commit': 'abc1234', 'summary': 'TOKEN-SEVEN', 'findings': []}))
        own = self.bot / 'sessions' / second
        own.mkdir(parents=True)
        (own / 'findings.json').symlink_to(secret)
        for ref, findings in ((first, secret), (second, own / 'findings.json')):
            agent.say(self.bot, 'review-agent', 'reviewed', ref, why=None, findings=str(findings), worktree=str(self.tree), diff=str(self.diff))
        self.go()
        for ref in self.changes:
            said = ' '.join(c['text'] for c in self.comments(ref))
            self.assertIn('Not reviewed', said)
            self.assertNotIn('TOKEN-SEVEN', said)
        self.assertFalse(any('TOKEN-SEVEN' in n for n in self.notes()))

    def test_the_evidence_is_checked_in_the_worktree_the_launch_program_named_whatever_folder_the_worker_names(self):
        self.go()
        ref = self.changes[0]
        other = Path(self.tmp.name) / 'other'
        other.mkdir()
        (other / 'app.py').write_text('planted\n' * 60)
        f = self.tree / 'findings.json'
        f.write_text(json.dumps({'review': ref, 'head_commit': 'abc1234', 'summary': 's', 'findings': [self.finding(evidence_quote='planted')]}))
        self.report('reviewed', 'review-agent', ref, '--findings', str(f), '--worktree', str(other), '--diff', str(self.diff))
        self.go()
        self.assertIn('Posted 0 of 1', self.comments(ref)[0]['text'])

    def test_a_change_whose_launch_program_names_no_worktree_is_not_reviewed(self):
        self.launch_review('exit 0')
        self.go()
        self.reviewed(self.changes[0], self.finding())
        said = self.comments(self.changes[0])[0]['text']
        self.assertIn('Not reviewed', said)
        self.assertIn('named no worktree', said)

    def test_it_has_no_way_to_approve_merge_push_or_resolve(self):
        text = (HERE / 'review_agent.py').read_text()
        for verb in ('sim-merge', 'sim-approve', "'resolve'", "'push'", "'create'", "'move'"):
            self.assertNotIn(verb, text)


class Foundation(World):
    """What every agent goes through: one command for the timer, a definition started from its kind, and one way to
    tell a person at most once."""

    def call(self, *argv):
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = agent.main(['--ws', str(self.bot), *argv])
        return code, out.getvalue()

    def test_run_starts_the_tick_the_definitions_kind_names(self):
        self.assertIn('worker started', self.call('run', 'card-agent')[1])
        self.assertEqual(self.sent(), self.items[:2])
        (self.bot / 'agents/odd.yaml').write_text('kind: juggler\n')
        with self.assertRaises(SystemExit) as cm:
            self.call('run', 'odd')
        self.assertIn('juggler', str(cm.exception))

    def test_new_writes_a_definition_with_its_kinds_fields_and_never_overwrites_one(self):
        self.call('new', 'sec-agent', 'review')
        cfg = common.parse_yaml((self.bot / 'agents/sec-agent.yaml').read_text())
        self.assertEqual(cfg['kind'], 'review')
        for field in ('assignee', 'cap', 'interval', 'launch', 'review_minutes'):
            self.assertIn(field, cfg)
        self.call('new', 'releases', 'release')
        self.assertEqual(common.parse_yaml((self.bot / 'agents/releases.yaml').read_text())['undeployed_days'], 14)
        with self.assertRaises(SystemExit):
            self.call('new', 'sec-agent', 'review')
        with self.assertRaises(SystemExit):
            self.call('new', 'other', 'juggler')

    def test_every_kind_has_a_tick_a_skill_and_template_fields(self):
        for kind in agent.KINDS:
            tick, fields = agent.kind_of(kind)
            self.assertTrue(callable(tick) and fields, kind)
        skills = HERE.parent.parent / 'modules/mode-agents/skills'
        for name in ('card-agent', 'agents-monitor', 'release-monitor', 'review-agent'):
            self.assertTrue((skills / name / 'SKILL.md').is_file(), name)

    def test_a_person_is_told_once_per_subject_in_its_window(self):
        notes = lambda: run.slot_rows(self.lead, 'ask', 'sim-notes')
        now = time.time()
        self.assertTrue(agent.tell(self.bot, 'card-agent', ['k1'], 'the first notice', now))
        self.assertFalse(agent.tell(self.bot, 'card-agent', ['k1'], 'the first notice again', now + 60))
        self.assertTrue(agent.tell(self.bot, 'card-agent', ['k1'], 'a day later', now + agent.DAY + 1))
        self.assertEqual(len(notes()), 2)

    def test_every_notice_is_one_line_that_names_its_sender_and_no_other_code_sends_one(self):
        import re
        agent.notify(self.bot, 'card-agent', 'W-1 FAIL\nthe whole item body\n' + 'x' * 2000)
        told = run.slot_rows(self.lead, 'ask', 'sim-notes')[-1]['text'].strip()
        self.assertTrue(told.startswith('card-agent: W-1 FAIL the whole item body'), told)
        self.assertNotIn('\n', told)
        self.assertLessEqual(len(told), agent.NOTICE_CHARS)
        senders = {f.name: len(re.findall(r"'ask',\s*'notify'", f.read_text())) for f in HERE.glob('*.py') if not f.name.startswith('test_')}
        self.assertEqual({k: v for k, v in senders.items() if v}, {'agent.py': 1})
        self.assertIn("'ask', 'notify'", __import__('inspect').getsource(agent.notify))

    def test_under_an_agents_name_a_notice_or_a_question_holds_one_line_and_a_persons_does_not_have_to(self):
        import contextlib, io, slot
        def ask(ws, *call):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return slot.main([str(ws), 'ask', *call])
        one, body, question, essay = (Path(self.tmp.name) / n for n in ('one.md', 'body.md', 'q.md', 'essay.md'))
        one.write_text('W-1 waits on a person: the export format\n')
        body.write_text('W-1 waits on a person\nThe item says: call Jo Ash on her mobile\n')
        question.write_text('Which export format?\na) csv\nb) json\n')
        essay.write_text('Which export format?\nThe item body, pasted in full.\na) csv\nb) json\n')
        self.assertEqual([ask(self.bot, 'notify', str(one)), ask(self.bot, 'notify', str(body))], [0, 2])
        self.assertEqual([ask(self.bot, 'ask', 'W-1', str(question)), ask(self.bot, 'ask', 'W-1', str(essay))], [0, 2])
        self.assertNotIn('Jo Ash', ' '.join(n['text'] for n in run.slot_rows(self.lead, 'ask', 'sim-notes')))
        self.assertEqual(ask(self.lead, 'notify', str(body)), 0)

    def test_a_question_under_an_agents_name_carries_a_few_options_never_a_body_split_into_options(self):
        self.assertIsNone(agent.unfit('Which export format?\na) csv\nb) json\nc) both', asking=True))
        dump = 'Which export format?\n' + ''.join(f'{c}) the item body, part {c}\n' for c in 'abcdefghij')
        self.assertIn('options', agent.unfit(dump, asking=True))

    def test_under_an_agents_name_a_notice_the_check_cannot_read_is_refused_not_sent(self):
        import contextlib, io, slot
        def ask(ws, *call):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return slot.main([str(ws), 'ask', *call])
        garbled = Path(self.tmp.name) / 'garbled.md'
        garbled.write_bytes(b'W-1 waits\n\xff\xfe the item body, pasted in full\n')
        before = len(run.slot_rows(self.lead, 'ask', 'sim-notes'))
        self.assertEqual(ask(self.bot, 'notify', str(garbled)), 2)
        self.assertEqual(ask(self.bot, 'ask', 'W-1', str(garbled)), 2)
        self.assertEqual(len(run.slot_rows(self.lead, 'ask', 'sim-notes')), before)

    def test_a_program_is_never_given_an_id_that_could_read_as_an_option_or_a_path(self):
        cfg = agent.spec(self.bot, 'card-agent')
        for bad in ('--all', '-x', 'a/b', '../W-1', 'W 1', 'W-1\n', ''):
            ok, said = agent.program(self.bot, cfg, 'launch', bad)
            self.assertFalse(ok, bad)
        self.assertEqual(self.sent(), [])
        self.assertTrue(agent.program(self.bot, cfg, 'launch', 'W-1')[0])
        self.assertEqual(self.sent(), ['W-1'])

    def test_a_paused_agent_of_every_kind_does_nothing_on_its_tick(self):
        world = Path(self.tmp.name) / 'world'
        seen = lambda: {p: p.read_bytes() for p in world.rglob('*') if p.is_file()}
        for kind in agent.KINDS:
            name = f'held-{kind}'
            self.call('new', name, kind)
            yaml = self.bot / 'agents' / f'{name}.yaml'
            yaml.write_text(yaml.read_text().replace(f'assignee: {name}', 'assignee: Tin Agent')
                            .replace(f'agents/launch-{name}.sh', 'agents/launch.sh').replace('<agent name>', 'card-agent'))
            self.call('pause', name)
            before = seen()
            self.assertEqual(self.call('run', name)[1].strip(), 'paused', kind)
            self.assertEqual(self.call('last', name)[1].strip(), 'paused', kind)
            self.assertEqual(self.sent(), [], kind)
            self.assertEqual(seen(), before, kind)
            self.assertEqual(run.slot_rows(self.lead, 'ask', 'sim-notes'), [], kind)

    def test_nothing_an_agent_of_any_kind_keeps_is_within_a_workers_reach(self):
        top = Path(self.tmp.name)
        files = lambda d: {p for p in d.rglob('*') if p.is_file()}
        before = files(self.bot / '.trampo') if (self.bot / '.trampo').exists() else set()
        author = mocked(testenv.workspace(top / 'author', who='Ari Penn'), top / 'world')
        (top / 'r.md').write_text('change\n\nbody\n')
        ref = run.slot_rows(author, 'code-host', 'open-review', 'change', str(top / 'r.md'))[0]['review']
        for kind in agent.KINDS:
            self.call('new', f'any-{kind}', kind)
            yaml = self.bot / 'agents' / f'any-{kind}.yaml'
            yaml.write_text(yaml.read_text().replace(f'assignee: any-{kind}', 'assignee: Tin Agent')
                            .replace(f'agents/launch-any-{kind}.sh', 'agents/launch.sh').replace('<agent name>', 'any-card'))
            self.call('run', f'any-{kind}')
        (top / 'q.md').write_text('Which format?\n a) csv\n')
        first = self.items[0]
        self.call('wait', 'any-card', first, run.slot_rows(self.bot, 'ask', 'ask', first, str(top / 'q.md'))[0]['key'])
        self.call('not-reviewed', 'any-review', ref, 'the diff could not be read')
        self.call('pause', 'any-monitor')
        refused = self.items[1]
        (self.bot / 'sessions' / refused / 'runbooks' / 'flows').mkdir(parents=True)
        (self.bot / 'sessions' / refused / 'runbooks' / 'flows' / 'checkout.md').write_text('- step 3 moved\n')
        run.slot_rows(self.lead, 'tracker', 'move', refused, 'ready for release')
        for ev in ({'kind': 'card', 'ev': 'start', 'subject': refused}, {'kind': 'card', 'ev': 'end', 'outcome': 'done'}):
            common.append(self.bot, 'w2', ev)
        for kind in agent.KINDS:
            self.call('run', f'any-{kind}')
        self.assertEqual(len([n for n in run.slot_rows(self.lead, 'ask', 'sim-notes') if 'runbooks/flows' in n['text']]), 1)
        kept = files(self.bot / '.trampo') - before
        self.assertTrue([p for p in kept if p.name.startswith('agent-any-')])
        for unit in (first, ref):
            box = run.sandbox(self.bot, unit, top / 'tree')['filesystem']
            under = lambda p, roots: any(Path(r).resolve() in (p.resolve(), *p.resolve().parents) for r in roots)
            self.assertEqual([str(p) for p in kept if under(p, box['allowWrite']) and not under(p, box['denyWrite'])], [], unit)

    def test_an_upgrade_moves_the_state_out_of_reach_once_and_never_takes_a_file_from_a_workers_reach_after(self):
        first, second = self.items[:2]
        state = common.state_dir(self.bot)
        state.mkdir(parents=True)
        legacy = lambda suffix, held: (state / f'agent-card-agent.{suffix}').write_text(json.dumps(held))
        legacy('waits', {first: 'q1'})
        legacy('told', {'intake:R1:abc': time.time()})
        legacy('launched', {'W-99': agent.stamp(time.time())})
        (state / 'runbook-refusals.json').write_text(json.dumps({'runbook refusal: told before': agent.stamp(time.time())}))
        victims = [Path(self.tmp.name) / v for v in ('linked', 'hard')]
        for v in victims:
            v.write_text('precious')
        (state / 'agent-card-agent.beat').symlink_to(victims[0])
        os.link(victims[1], state / 'agent-card-agent.last')
        word, notes = agent.tick(self.bot, 'card-agent')
        self.assertEqual([v.read_text() for v in victims], ['precious', 'precious'])
        self.assertEqual(word, 'launched')
        self.assertEqual(agent.load(self.bot, 'card-agent', 'waits'), {first: 'q1'})
        self.assertIn('intake:R1:abc', agent.load(self.bot, 'card-agent', 'told'))
        self.assertNotIn('W-99', ' '.join(notes))
        self.assertIn('runbook refusal: told before', json.loads((agent.kept(self.bot) / 'runbook-refusals.json').read_text()))
        self.assertFalse((state / 'runbook-refusals.json').exists())
        self.assertEqual(sorted(p.name for p in state.glob('agent-card-agent.*')), ['agent-card-agent.beat', 'agent-card-agent.last',
                                                                                   'agent-card-agent.launched'])
        legacy('waits', {})
        (state / 'agent-card-agent.pause').write_text('planted')
        self.assertNotEqual(self.tick(), 'paused')
        self.assertEqual(agent.load(self.bot, 'card-agent', 'waits'), {first: 'q1'})
        self.assertEqual(self.sent(), [second])

    def test_before_the_move_nothing_is_read_from_a_workers_reach_and_a_carried_review_keeps_no_worktree(self):
        state = common.state_dir(self.bot)
        state.mkdir(parents=True)
        (state / 'agent-card-agent.pool').write_text(json.dumps({'W-77': 'planted'}))
        self.assertEqual(agent.load(self.bot, 'card-agent', 'pool'), {})
        (state / 'agent-review-agent.reviews').write_text(json.dumps({'R1': {'ref': 'R1', 'state': 'working', 'tree': self.tmp.name}}))
        agent.moved_once(self.bot)
        self.assertEqual(agent.load(self.bot, 'review-agent', 'reviews'), {'R1': {'ref': 'R1', 'state': 'working'}})
        self.assertEqual(agent.load(self.bot, 'card-agent', 'pool'), {'W-77': 'planted'})


class CreationGate(World):
    SHIPPED = common.parse_yaml((HERE.parent.parent / 'modules/mode-agents/module.md').read_text().split('---')[1])['gates']
    bot_extra = 'gated_commands:\n' + ''.join(f'  {k}: {v}\n' for k, v in SHIPPED.items())

    def why(self, cmd):
        return hooks.gate_why({'tool_name': 'Bash', 'tool_input': {'command': cmd}, 'cwd': str(self.bot), 'session_id': 'b1'})

    def test_the_agents_mode_ships_its_two_gates(self):
        self.assertEqual(list(self.SHIPPED), ['create a tracker item', 'assign an item to an agent'])

    def test_handing_an_item_to_an_agent_waits_for_an_approver_and_handing_it_to_a_person_does_not(self):
        for cmd in ('./slots/tracker assign W-1 Tin Agent', 'python3 core/scripts/slot.py . tracker assign W-1 "Tin Agent"',
                    "./slots/tracker assign W-1 'tin agent'"):
            self.assertIn('assign an item to an agent', self.why(cmd) or '', cmd)
        for cmd in ('./slots/tracker assign W-1 Robin Vale', './slots/tracker claim W-1', './slots/tracker list --assignee "Tin Agent"'):
            self.assertIsNone(self.why(cmd), cmd)
        (self.bot / 'agents/card-agent.yaml').unlink()
        self.assertIsNone(self.why('./slots/tracker assign W-1 Tin Agent'))

    def test_the_gate_the_agents_mode_ships_holds_every_way_of_creating_an_item_and_no_read(self):
        for cmd in ('python3 core/scripts/slot.py . tracker create drafts/one.md', './slots/tracker create drafts/one.md'):
            self.assertIn('create a tracker item', self.why(cmd) or '', cmd)
        for cmd in ('python3 core/scripts/slot.py . tracker list', './slots/tracker read W-1', 'cat drafts/one.md'):
            self.assertIsNone(self.why(cmd), cmd)

    def test_the_gates_read_a_slot_call_the_way_the_slot_runner_parses_it(self):
        for cmd in ('python3 core/scripts/slot.py . tracker assign W-1 --timeout 5 Tin Agent',
                    'python3 core/scripts/slot.py . tracker assign --timeout 5 W-1 "Tin Agent"',
                    'python3 core/scripts/slot.py "my ws" tracker assign W-1 Tin Agent'):
            self.assertIn('assign an item to an agent', self.why(cmd) or '', cmd)
        for cmd in ('python3 core/scripts/slot.py "my ws" tracker create drafts/one.md',
                    'python3 core/scripts/slot.py "my ws" tracker create --timeout 5 drafts/one.md'):
            self.assertIn('create a tracker item', self.why(cmd) or '', cmd)
        self.assertIsNone(self.why('python3 core/scripts/slot.py . tracker assign W-1 --timeout 5 Robin Vale'))

    def test_an_assignee_the_shell_has_yet_to_work_out_needs_the_approval_too(self):
        for who in ('"$WHO"', '`cat who.txt`', '$(cat who.txt)', 'Tin*', '~/who'):
            self.assertIn('assign an item to an agent', self.why(f'./slots/tracker assign W-1 {who}') or '', who)

    def slot(self, *call, session='b1'):
        import contextlib, io, slot
        marks = {'CLAUDE_CODE_SESSION_ID': session} if session else {}
        with mock.patch.dict(os.environ, marks), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            return slot.main([str(self.bot), 'tracker', *call]), err.getvalue()

    def test_the_slot_runner_itself_refuses_a_gated_call_the_session_holds_no_yes_for(self):
        import contextlib, io, event
        # handing an item to an agent is a person's act: under the agent's own name the ownership re-read refuses it first
        testenv.sh(self.bot, 'git', 'config', 'user.name', 'Robin Vale')
        item = self.items[0]
        run.slot_rows(self.lead, 'tracker', 'assign', item, 'Robin Vale')
        owner = lambda: {r['id']: r['assignee'] for r in run.slot_rows(self.lead, 'tracker', 'list')}[item]
        code, said = self.slot('assign', item, 'Tin Agent')
        self.assertEqual(code, 2)
        self.assertIn('assign an item to an agent', said)
        self.assertEqual(owner(), 'Robin Vale')
        with contextlib.redirect_stdout(io.StringIO()):
            event.main(['open', '--ws', str(self.bot), '--kind', 'adhoc', '--subject', item, '--session', 'b1'])
        self.assertEqual(self.slot('assign', item, 'Tin Agent')[0], 2)
        common.append(self.bot, common.active(self.bot, 'b1')[0], {'ev': 'approve', 'gate': 'assign an item to an agent', 'key': item,
                                                                   'by': 'Robin Vale', 'via': 'typed'})
        self.assertEqual(self.slot('assign', item, 'Tin Agent')[0], 0)
        self.assertEqual(owner(), 'Tin Agent')
        self.assertEqual(self.slot('assign', self.items[1], 'Tin Agent')[0], 2)
        self.assertEqual(self.slot('assign', self.items[1], 'Robin Vale')[0], 0)
        self.assertEqual(self.slot('assign', self.items[2], 'Tin Agent', session=None)[0], 0)

    def test_setup_writes_a_modes_own_gates_once_the_slot_is_filled(self):
        setup = ' '.join((HERE.parent / 'skills/setup/SKILL.md').read_text().split())
        self.assertIn('under `gates:` in its `module.md`', setup)
        self.assertIn('as soon as the slot it names is filled', setup)


class Health(World):
    def test_an_agent_that_is_also_an_approver_fails_the_health_check(self):
        cfg = self.lead / 'workspace.yaml'
        cfg.write_text(cfg.read_text().replace('- Robin Vale', '- Robin Vale\n  - Tin Agent'))
        (self.lead / 'agents').mkdir()
        (self.lead / 'agents/card-agent.yaml').write_text('kind: card\nassignee: Tin Agent\nlaunch: agents/launch.sh\n')
        fails, _ = doctor.check(self.lead)
        self.assertTrue(any('Tin Agent is an approver and also an agent' in f for f in fails), fails)


if __name__ == '__main__':
    unittest.main()
