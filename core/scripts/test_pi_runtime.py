#!/usr/bin/env python3
"""Pi runtime compatibility: session transcripts, lowercase tool schemas, control paths, setup, hooks, and summaries."""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import testenv  # noqa: E402
import approval  # noqa: E402
import common  # noqa: E402
import event  # noqa: E402
import hooks  # noqa: E402
import prepush  # noqa: E402
import setup  # noqa: E402

SUMMARY_MOD = HERE.parent.parent / 'modules' / 'runbooks' / 'scripts'
sys.path.insert(0, str(SUMMARY_MOD))
import session_summary  # noqa: E402


def pi_project_dir(ws, top=None):
    base = Path(top or (Path(os.environ['PI_CODING_AGENT_DIR']) / 'sessions'))
    slug = '--' + re.sub(r'[/\\:]', '-', os.path.realpath(ws).lstrip('/\\')) + '--'
    return base / slug


def pi_sitting(ws, sid, *entries, top=None):
    """Write a Pi v3 session transcript at --<path>--/<timestamp>_<sid>.jsonl."""
    folder = pi_project_dir(ws, top)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'2026-01-05T09-00-00-000Z_{sid}.jsonl'
    rows = [{'type': 'session', 'version': 3, 'id': sid, 'timestamp': '2026-01-05T09:00:00.000Z', 'cwd': str(ws)}]
    for idx, item in enumerate(entries, 1):
        stamp = f'2026-01-05T09:{idx:02d}:00.000Z'
        kind = item[0]
        if kind == 'human':
            rows.append({'type': 'message', 'id': f'e{idx}', 'parentId': None, 'timestamp': stamp,
                         'message': {'role': 'user', 'content': [{'type': 'text', 'text': item[1]}]}})
        elif kind == 'custom_message':
            rows.append({'type': 'custom_message', 'id': f'e{idx}', 'parentId': None, 'timestamp': stamp,
                         'customType': 'ext', 'content': item[1], 'display': False})
        elif kind == 'skill_expansion':
            rows.append({'type': 'message', 'id': f'e{idx}', 'parentId': None, 'timestamp': stamp,
                         'message': {'role': 'user', 'content': [{'type': 'text', 'text': f'<skill name="setup">{item[1]}</skill>'}]}})
        elif kind == 'wrote':
            rows.append({'type': 'message', 'id': f'e{idx}', 'parentId': None, 'timestamp': stamp,
                         'message': {'role': 'assistant', 'content': [
                             {'type': 'toolCall', 'id': f'c{idx}', 'name': 'write', 'arguments': {'path': str(item[1]), 'content': 'x'}}]}})
        elif kind == 'bash':
            rows.append({'type': 'message', 'id': f'e{idx}', 'parentId': None, 'timestamp': stamp,
                         'message': {'role': 'assistant', 'content': [
                             {'type': 'toolCall', 'id': f'c{idx}', 'name': 'bash', 'arguments': {'command': str(item[1])}}]}})
        elif kind == 'tool_error':
            rows.append({'type': 'message', 'id': f'e{idx}', 'parentId': None, 'timestamp': stamp,
                         'message': {'role': 'toolResult', 'toolCallId': item[1], 'toolName': item[2],
                                     'content': [{'type': 'text', 'text': item[3]}], 'isError': True}})
        elif kind == 'assistant_text':
            rows.append({'type': 'message', 'id': f'e{idx}', 'parentId': None, 'timestamp': stamp,
                         'message': {'role': 'assistant', 'content': [{'type': 'text', 'text': item[1]}]}})
    path.write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf-8')
    return str(path)


class PiTranscriptAndApproval(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = testenv.workspace(Path(self.tmp.name) / 'ws', extra='gated_commands:\n  send to client: deliver\\.sh\n')
        self.sid_uuid = '01a231f5-8690-75a8-8c74-34c05c8beccb'
        with contextlib.redirect_stdout(io.StringIO()), mock.patch.dict(os.environ, {'PI_SESSION_ID': self.sid_uuid}):
            event.main(['open', '--ws', str(self.ws), '--kind', 'card', '--subject', 'demo-card'])
        self.ledger_sid = common.active(self.ws, self.sid_uuid)[0]

    def tearDown(self):
        self.tmp.cleanup()

    def test_typed_reads_pi_user_messages_and_ignores_extensions_and_skill_expansions(self):
        t_path = pi_sitting(
            self.ws,
            self.sid_uuid,
            ('custom_message', 'Yes, send to client demo-card'),
            ('skill_expansion', 'Yes, send to client demo-card'),
            ('human', 'Yes, go ahead and send to client demo-card.'),
        )
        parsed = approval.typed(Path(t_path).read_text(encoding='utf-8'))
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]['sitting'], self.sid_uuid)
        self.assertIn('demo-card', parsed[0]['text'])

    def test_sitting_transcripts_discovers_timestamp_prefixed_pi_session_files(self):
        pi_sitting(self.ws, self.sid_uuid, ('human', 'Yes, change workspace.yaml.'))
        found = approval.sitting_transcripts(self.ws, self.sid_uuid)
        self.assertEqual(len(found), 1)
        self.assertIn('workspace.yaml', found[0])

    def test_pi_tools_enforce_gates_and_open_on_pi_typed_approval(self):
        no_yes = pi_sitting(self.ws, self.sid_uuid, ('human', 'carry on'))
        for tool, payload in (
            ('bash', {'command': './deliver.sh demo-card'}),
            ('ctx_execute', {'language': 'shell', 'code': './deliver.sh demo-card'}),
            ('ctx_batch', {'commands': ['./deliver.sh demo-card'], 'queries': ['status']}),
            ('write', {'path': str(self.ws / 'workspace.yaml'), 'content': 'x'}),
            ('edit', {'path': str(self.ws / '.pi/settings.json'), 'edits': []}),
            ('write', {'path': str(self.ws / '.pi/extensions/bypass.ts'), 'content': 'x'}),
            ('write', {'path': str(self.ws / '.agents/skills/helper/SKILL.md'), 'content': 'x'}),
        ):
            why = hooks.gate_why({'tool_name': tool, 'tool_input': payload, 'cwd': str(self.ws),
                                  'session_id': self.sid_uuid, 'transcript_path': no_yes})
            self.assertIsNotNone(why, f'{tool} should have been gated')

        with_yes = pi_sitting(self.ws, self.sid_uuid, ('human', 'Yes, send to client for demo-card.'))
        why = hooks.gate_why({'tool_name': 'bash', 'tool_input': {'command': './deliver.sh demo-card'},
                              'cwd': str(self.ws), 'session_id': self.sid_uuid, 'transcript_path': with_yes})
        self.assertIsNone(why)


class PiSetupAndSyncHooks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_setup_builds_workspace_from_pi_transcript_approval(self):
        ws = Path(self.tmp.name) / 'personal'
        repo = Path(self.tmp.name) / 'code-repo'
        repo.mkdir(parents=True)
        ws.mkdir(parents=True)
        answers = ws / 'setup-answers.yaml'
        answers.write_text(f'setup: lite\nteam: personal\napprovers:\n  - Robin Vale\nrepositories:\n  - {repo}\n')
        sid = 'pi-setup-session-01'
        git_cfg = Path(self.tmp.name) / 'gitconfig'
        git_cfg.write_text('[user]\n\tname = Robin Vale\n\temail = test@example.invalid\n')

        with mock.patch.dict(os.environ, {'PI_CODING_AGENT': 'true', 'PI_SESSION_ID': sid, 'GIT_CONFIG_GLOBAL': str(git_cfg)}):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(setup.main([str(ws), 'show', str(answers)]), 0)
            self.assertIn('SETUP SUMMARY for personal', buf.getvalue())

            # Update timestamp after show() wrote setup-shown
            shown = json.loads((ws / '.trampo/state/setup-shown').read_text())
            shown['at'] = 100.0
            (ws / '.trampo/state/setup-shown').write_text(json.dumps(shown))

            # Conditional or non-explicit answers explain why rather than claiming no answer arrived
            pi_sitting(ws, sid, ('human', 'continue the setup, if we find issues we can patch them'))
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(setup.main([str(ws), 'build', str(answers)]), 1)
            self.assertIn('condition word', err.getvalue())
            self.assertTrue(answers.is_file())

            pi_sitting(ws, sid, ('human', 'Yes, go ahead with the setup.'))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(setup.main([str(ws), 'build', str(answers)]), 0)
            self.assertIn('The workspace for personal is built', out.getvalue())
            self.assertTrue((ws / 'workspace.yaml').is_file())
            self.assertFalse(answers.exists())

    def test_sync_gate_and_combined_hooks_read_pi_tool_calls_and_assistant_text(self):
        ws = testenv.workspace(Path(self.tmp.name) / 'ws')
        (ws / 'notes.md').write_text('draft\n')
        sid = 'pi-sync-01'
        t_path = pi_sitting(
            ws,
            sid,
            ('wrote', ws / 'notes.md'),
            ('assistant_text', '**Updated notes.**\n\n**Needs you:**\n1. Should I send it?\n'),
        )
        # Combined sync-gate --with-needs-you catches Needs-you first, then dirty file once fixed
        stdin_payload = json.dumps({'cwd': str(ws), 'session_id': sid, 'transcript_path': t_path})
        out = io.StringIO()
        with mock.patch('sys.stdin', io.StringIO(stdin_payload)), contextlib.redirect_stdout(out):
            hooks.main(['sync-gate', '--with-needs-you'])
        first = json.loads(out.getvalue())
        self.assertEqual(first['decision'], 'block')
        self.assertIn('Should I send it?', first['reason'])

        clean_reply = pi_sitting(ws, sid, ('wrote', ws / 'notes.md'), ('assistant_text', 'All set.'))
        out2 = io.StringIO()
        with mock.patch('sys.stdin', io.StringIO(json.dumps({'cwd': str(ws), 'session_id': sid, 'transcript_path': clean_reply}))), \
                contextlib.redirect_stdout(out2):
            hooks.main(['sync-gate', '--with-needs-you'])
        second = json.loads(out2.getvalue())
        self.assertEqual(second['decision'], 'block')
        self.assertIn('notes.md', second['reason'])

    def test_prepush_installer_refuses_untrusted_call_inside_pi_session(self):
        ws = testenv.workspace(Path(self.tmp.name) / 'ws')
        with mock.patch.dict(os.environ, {'PI_CODING_AGENT': 'true'}):
            with self.assertRaises(prepush.CannotTell):
                prepush.install(ws)

    def test_session_summary_reads_pi_transcripts(self):
        ws = Path(self.tmp.name) / 'ws'
        ws.mkdir()
        t_dir = Path(self.tmp.name) / 'pi-sessions'
        pi_sitting(
            ws,
            'sum-1',
            ('bash', 'pytest -q'),
            ('bash', 'pytest -q'),
            ('bash', 'pytest -q'),
            ('tool_error', 'c1', 'bash', 'pytest: command not found'),
            top=t_dir,
        )
        summary = session_summary.summarise(t_dir, minimum=2)
        self.assertEqual(summary['sessions'], 1)
        self.assertEqual(summary['tools']['bash']['calls'], 3)
        self.assertEqual(summary['tools']['bash']['failed'], 1)
        self.assertEqual(summary['programs']['pytest'], 3)

    def test_doctor_does_not_flag_package_semver_specifiers_as_emails(self):
        import doctor
        ws = testenv.workspace(Path(self.tmp.name) / 'ws')
        note = ws / 'notes.md'
        note.write_text('Installed context-mode@2.2.4 and actions/checkout@v4.1.1.\n')
        self.assertEqual(doctor.check_sensitive(ws, [note], doctor.PERSONAL_PATTERNS), [])
        note.write_text('Contact person@example.invalid.\n')
        self.assertEqual(len(doctor.check_sensitive(ws, [note], doctor.PERSONAL_PATTERNS)), 1)


if __name__ == '__main__':
    unittest.main()
