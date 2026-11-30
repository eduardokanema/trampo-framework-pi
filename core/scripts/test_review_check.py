#!/usr/bin/env python3
"""The evidence rules of a review: a finding that breaks one is dropped in code, so a wrong one never reaches a person."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_check  # noqa: E402

CODE = '\n'.join(f'line {n}' for n in range(1, 61)) + '\n'
DIFF = '--- a/app.py\n+++ b/app.py\n@@ -10,2 +10,3 @@\n context\n+added\n context\n'


def finding(**kw):
    base = {'path': 'app.py', 'line': 11, 'severity': 'MAJOR', 'category': 'correctness', 'title': 'Wrong total',
            'body': 'The total is doubled for a refund.', 'evidence_quote': 'line 11'}
    return {**base, **kw}


class Rules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tree = Path(self.tmp.name)
        (self.tree / 'app.py').write_text(CODE)
        (self.tree / 'other.py').write_text(CODE)

    def tearDown(self):
        self.tmp.cleanup()

    def verdict(self, *found, comments=(), cap=12):
        rows, _ = review_check.check({'findings': list(found)}, self.tree, DIFF, comments, cap)
        return [why for _, _, why in rows]

    def test_a_finding_that_meets_every_rule_is_kept(self):
        self.assertEqual(self.verdict(finding()), ['KEEP'])

    def test_the_path_and_the_line_must_exist_at_head(self):
        self.assertIn('not a readable file', self.verdict(finding(path='gone.py'))[0])
        self.assertIn('not a readable file', self.verdict(finding(path='../outside.py'))[0])
        self.assertIn('line is not in the file', self.verdict(finding(line=99, evidence_quote='x'))[0])

    def test_the_quote_must_be_the_text_of_the_cited_line(self):
        self.assertIn('not the text', self.verdict(finding(evidence_quote='line 12'))[0])
        self.assertEqual(self.verdict(finding(evidence_quote='  line   11 '))[0], 'KEEP')

    def test_the_line_must_be_near_a_hunk_unless_it_names_the_other_end(self):
        far = finding(line=50, evidence_quote='line 50')
        self.assertIn('more than 10 lines', self.verdict(far)[0])
        self.assertEqual(self.verdict({**far, 'cross_file': {'path': 'other.py', 'line': 3}})[0], 'KEEP')

    def test_a_cross_file_outside_the_worktree_or_through_a_link_reads_as_a_missing_one(self):
        out = tempfile.TemporaryDirectory()
        self.addCleanup(out.cleanup)
        secret = Path(out.name) / 'secret.py'
        secret.write_text(CODE)
        (self.tree / 'link.py').symlink_to(secret)
        far = finding(line=50, evidence_quote='line 50')
        missing = self.verdict({**far, 'cross_file': {'path': 'gone.py', 'line': 3}})
        self.assertIn('more than 10 lines', missing[0])
        for named in (os.path.relpath(secret, self.tree), str(secret), 'link.py'):
            self.assertEqual(self.verdict({**far, 'cross_file': {'path': named, 'line': 3}}), missing, named)
        self.assertEqual(self.verdict(finding(path='link.py')), self.verdict(finding(path='gone.py')))

    def test_a_worktree_file_over_the_cap_is_never_read_whole_and_reads_as_a_missing_one(self):
        (self.tree / 'big.py').write_text(CODE)
        with mock.patch.object(review_check, 'FILE_MAX', len(CODE) - 1, create=True):
            self.assertEqual(self.verdict(finding(path='big.py')), self.verdict(finding(path='gone.py')))
            far = finding(line=50, evidence_quote='line 50')
            self.assertEqual(self.verdict({**far, 'cross_file': {'path': 'big.py', 'line': 3}}),
                             self.verdict({**far, 'cross_file': {'path': 'gone.py', 'line': 3}}))

    def test_a_claim_of_absence_carries_the_search_that_proved_it(self):
        self.assertIn('grep_evidence', self.verdict(finding(body='The refund path is never called.'))[0])
        self.assertEqual(self.verdict(finding(body='The refund path is never called.', grep_evidence='grep -rn refund . : no match'))[0], 'KEEP')

    def test_a_nit_is_never_posted_and_a_style_class_is_never_a_real_severity(self):
        self.assertIn('nit, not MAJOR', self.verdict(finding(category='naming'))[0])
        self.assertIn('never posted', self.verdict(finding(severity='NIT', category='naming'))[0])

    def test_a_finding_a_reply_refuted_is_not_raised_again_while_the_line_is_unchanged(self):
        old = [{'refuted': True, 'path': 'app.py', 'line': 11, 'quote': 'line 11'}]
        self.assertIn('refuted', self.verdict(finding(), comments=old)[0])
        changed = [{'refuted': True, 'path': 'app.py', 'line': 11, 'quote': 'line eleven'}]
        self.assertEqual(self.verdict(finding(), comments=changed)[0], 'KEEP')

    def test_only_the_worst_up_to_the_cap_are_posted(self):
        got = self.verdict(finding(severity='MINOR'), finding(severity='BLOCKER'), finding(severity='MAJOR'), cap=2)
        self.assertEqual(got, ['over the cap', 'KEEP', 'KEEP'])


    def test_a_security_finding_is_posted_over_the_cap_and_never_traded_for_time(self):
        got = self.verdict(finding(severity='BLOCKER'), finding(severity='MINOR', category='security'), finding(severity='MAJOR'), cap=1)
        self.assertEqual(got, ['KEEP', 'KEEP', 'over the cap'])

    def test_a_duplicate_of_an_open_finding_is_dropped(self):
        open_one = [{'open': True, 'path': 'app.py', 'line': 13, 'category': 'correctness'}]
        self.assertIn('duplicates an open finding', self.verdict(finding(), comments=open_one)[0])
        self.assertEqual(self.verdict(finding(category='data-loss'), comments=open_one)[0], 'KEEP')
        far = [{'open': True, 'path': 'app.py', 'line': 15, 'category': 'correctness'}]
        self.assertEqual(self.verdict(finding(), comments=far)[0], 'KEEP')

    def test_a_security_finding_is_never_dropped_as_refuted_or_as_a_repeat_and_still_meets_the_evidence_rules(self):
        refuted = [{'refuted': True, 'path': 'app.py', 'line': 11, 'quote': 'line 11'}]
        open_one = [{'open': True, 'path': 'app.py', 'line': 11, 'category': 'security'}]
        self.assertEqual(self.verdict(finding(category='security'), comments=refuted), ['KEEP'])
        self.assertEqual(self.verdict(finding(category='security'), comments=open_one), ['KEEP'])
        self.assertIn('not the text', self.verdict(finding(category='security', evidence_quote='line 12'), comments=refuted)[0])

    def test_a_suppression_drops_or_downgrades_a_class_but_never_a_security_finding(self):
        rules = review_check.suppressions(SUPPRESSIONS)
        self.assertEqual([r['id'] for r in rules], ['S1', 'S2'])
        rows, post = review_check.check({'findings': [finding(title='Lockfile names an unreleased version', path='app.py'),
                                                      finding(title='Handler not wired yet'),
                                                      finding(title='Token not wired to the check', category='security', severity='BLOCKER')]},
                                        self.tree, DIFF, (), 12, rules)
        self.assertIn('suppressed by S1', rows[0][2])
        self.assertEqual((rows[1][2], rows[1][1]['severity']), ('KEEP', 'MINOR'))
        self.assertEqual((rows[2][2], rows[2][1]['severity']), ('KEEP', 'BLOCKER'))


SUPPRESSIONS = """# Suppressions

| id | action | category | path | title | reason |
| --- | --- | --- | --- | --- | --- |
| S1 | suppress | correctness | *.py | unreleased\\|nonexistent | rejected every time it was raised |
| S2 | downgrade:MINOR | * | * | not wired | staged work is normal |
"""

if __name__ == '__main__':
    unittest.main()
