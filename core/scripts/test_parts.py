#!/usr/bin/env python3
"""The parts a team can install without the core: each is listed in the marketplace at the core's version, declares no
dependency, ships exactly the skills it names, reaches nothing outside its own folder, and ships only skills a mode
calls as a step, directly or through another skill it ships."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import testenv  # noqa: E402

ROOT = HERE.parent.parent
PARTS = {'planning': ['estimate-story-points', 'write-acceptance-criteria', 'write-epic', 'write-task-description'],
         'practices': ['code-principles', 'grill-me', 'reproduce-first', 'watch-change']}
WORKSPACE = ('core/', 'modules/', 'slot.py', 'slots/', 'sessions/', 'memory/', 'modes/', 'workspace.yaml', '.trampo/',
             'runbooks/', 'incidents/', 'telemetry/', 'CLAUDE_PLUGIN_ROOT}/..')
NOT_SHIPPED = ('bdd-scenario-checker', 'review-loop')
WATCH = ROOT / 'modules/practices/skills/watch-change'
MAC_ONLY = (r'\bdate\s+-[A-Za-z]*[vj]', r'\bstat\s+-f\b', r"\bsed\s+-i\s*''", r'\bdf\s+-g\b', r'\blaunchctl\b',
            r'\bosascript\b', r'\bpbcopy\b')
MODES = sorted(d for d in (ROOT / 'modules').glob('mode-*') if d.is_dir())
STEP = re.compile(r'/trampo-(' + '|'.join(PARTS) + r'):([\w-]+)')


def files(part):
    return [f for f in sorted((ROOT / 'modules' / part).rglob('*')) if f.is_file()]


def mode_texts(mode):
    return {f.relative_to(ROOT).as_posix(): f.read_text() for f in sorted(mode.rglob('*.md')) if f.is_file()}


def other_skills(part):
    tops = [ROOT / 'core'] + [d for d in (ROOT / 'modules').iterdir() if d.is_dir() and d.name != part]
    return sorted({s.parent.name for top in tops for s in top.glob('skills/*/SKILL.md')} | set(NOT_SHIPPED))


class Listed(unittest.TestCase):
    def test_each_part_is_in_the_marketplace_under_its_own_name(self):
        listed = {p['source']: p for p in json.loads((ROOT / '.claude-plugin/marketplace.json').read_text())['plugins']}
        for part in PARTS:
            entry = listed.get(f'./modules/{part}')
            self.assertIsNotNone(entry, part)
            self.assertEqual(entry['name'], f'trampo-{part}')
            self.assertTrue(entry['description'])

    def test_each_manifest_carries_the_core_version_and_needs_nothing(self):
        for part in PARTS:
            meta = json.loads((ROOT / 'modules' / part / '.claude-plugin/plugin.json').read_text())
            self.assertEqual((meta['name'], meta['version'], meta['license']), (f'trampo-{part}', testenv.VERSION, 'Apache-2.0'))
            self.assertNotIn('dependencies', meta, part)
            module = (ROOT / 'modules' / part / 'module.md').read_text()
            self.assertIn(f'name: {part}\n', module)
            self.assertIn(f'version: {testenv.VERSION}\n', module)
            self.assertNotIn('kind:', module)
            self.assertTrue((ROOT / 'modules' / part / 'README.md').is_file(), part)

    def test_each_part_ships_exactly_its_skills_each_named_for_its_folder(self):
        for part, skills in PARTS.items():
            top = ROOT / 'modules' / part / 'skills'
            self.assertEqual(sorted(d.name for d in top.iterdir() if d.is_dir()), skills)
            for name in skills:
                head = (top / name / 'SKILL.md').read_text().split('---')[1]
                self.assertIn(f'\nname: {name}\n', head)
                self.assertRegex(head, r'\ndescription: \S')


class Boundary(unittest.TestCase):
    def test_nothing_names_the_core_a_workspace_path_or_another_parts_skill(self):
        for part in PARTS:
            names = other_skills(part)
            plugins = [p['name'] for p in json.loads((ROOT / '.claude-plugin/marketplace.json').read_text())['plugins']
                       if p['name'] != f'trampo-{part}']
            self.assertTrue(files(part), f'modules/{part} ships nothing')
            for f in files(part):
                text, rel = f.read_text(), f.relative_to(ROOT).as_posix()
                for token in WORKSPACE:
                    self.assertNotRegex(text, r'(?<![\w.-])' + re.escape(token), f'{rel} names {token}')
                for name in plugins:
                    self.assertNotIn(name, text, f'{rel} names the {name} plugin')
                for name in names:
                    self.assertNotRegex(text, r'[`/:]' + re.escape(name) + r'\b' if '-' not in name else re.escape(name),
                                        f'{rel} names the {name} skill')

    def test_every_file_a_skill_points_to_is_shipped(self):
        for part in PARTS:
            top = ROOT / 'modules' / part
            self.assertTrue(files(part), f'modules/{part} ships nothing')
            for f in files(part):
                text = f.read_text()
                for rel in re.findall(r'\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+\w)', text):
                    self.assertTrue((top / rel).is_file(), f'{f.relative_to(ROOT)} points to {rel}')
                for rel in re.findall(r'`(reference/[\w.-]+\.md)`', text) if f.name == 'SKILL.md' else []:
                    self.assertTrue((f.parent / rel).is_file(), f'{f.relative_to(ROOT)} points to {rel}')


class Wired(unittest.TestCase):
    def test_every_skill_a_part_ships_is_a_step_a_mode_calls_directly_or_through_another(self):
        called = set()
        for mode in MODES:
            for rel, text in mode_texts(mode).items():
                if rel.split('/')[2] not in ('skills', 'seeds'):
                    continue
                self.assertIsNone(re.search(r'(planning|practices) part is installed', text), f'{rel} makes a step optional')
                called |= set(STEP.findall(text))
        shipped = {(part, skill) for part, skills in PARTS.items() for skill in skills}
        self.assertEqual(sorted(called - shipped), [], 'called, but not shipped')
        todo = sorted(called)
        while todo:
            part, skill = todo.pop()
            text = (ROOT / 'modules' / part / 'skills' / skill / 'SKILL.md').read_text()
            for other in PARTS[part]:
                if (part, other) not in called and f'`{other}`' in text:
                    called.add((part, other))
                    todo.append((part, other))
        self.assertEqual(sorted(shipped - called), [], 'shipped, but no mode calls it')

    def test_every_mode_that_calls_a_part_declares_it(self):
        for mode in MODES:
            needs = json.loads((mode / '.claude-plugin/plugin.json').read_text()).get('dependencies', [])
            called = {f'trampo-{part}' for text in mode_texts(mode).values() for part, _ in STEP.findall(text)}
            self.assertEqual(sorted(called - set(needs)), [], f'{mode.name} calls a part it does not declare')


class WatchChange(unittest.TestCase):
    def test_its_scripts_and_examples_use_no_flag_only_one_system_has(self):
        scripts = sorted(WATCH.glob('*.sh'))
        self.assertTrue(scripts, 'watch-change ships no scripts')
        found = [f'{f.name}: {p}' for f in sorted(WATCH.rglob('*')) if f.is_file() for p in MAC_ONLY if re.search(p, f.read_text())]
        self.assertEqual(found, [])

    def test_its_own_tests_pass_here_with_the_home_folder_in_a_temp_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run(['bash', str(WATCH / 'watch.test.sh')], env={'PATH': os.environ['PATH'], 'HOME': tmp, 'TMPDIR': tmp},
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('failed=0', r.stdout)


if __name__ == '__main__':
    unittest.main()
