"""Offline job admission on the composed monitor, with synthetic account identities."""
import ast
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1] / 'operations/private-market-watchlist'
MANUAL = """    if: >-
      github.repository == 'Example/Lab-Operations' &&
      github.ref == 'refs/heads/main' &&
      github.actor_id == '111111' &&
      github.event_name == 'workflow_dispatch'
"""
TRIGGER = 'on:\n  workflow_dispatch:\n'
CRON = '17 7 * * *'


def compose(repository, repository_id, owner_id, scheduled_id, release, *, trigger_only=False):
    # Start with the full monitor (checkout, permissions, OIDC and command) and
    # the original four manual checks, without using private workflow bytes.
    base = (ROOT/'workflow.yml.template').read_text()
    manual = MANUAL.replace('Example/Lab-Operations', repository).replace('111111', str(owner_id))
    original, count = re.subn(r'^    if: .*\n', manual, base, flags=re.M)
    assert count == 1 and original.count(TRIGGER) == 1
    result = original.replace(TRIGGER, (ROOT/'recurring.yml.template').read_text())
    if not trigger_only:
        result = result.replace(manual, (ROOT/'recurring-monitor-if.yml.template').read_text())
    values = dict(OWNER_AND_REPOSITORY=repository, REPOSITORY_ID=repository_id,
                  OWNER_ID=owner_id, SCHEDULED_ACTOR_ID=scheduled_id,
                  VALIDATED_40_CHARACTER_COMMIT=release)
    for key,value in values.items():
        result = result.replace('REPLACE_WITH_'+key, str(value))
    assert 'REPLACE_WITH_' not in result
    return result


def job_condition(workflow, context):
    """Evaluate only string equality and boolean operators on this job's folded if."""
    _, condition = workflow.split('jobs:\n  monitor:\n    if: >-\n')
    expression, steps = condition.split('\n    runs-on: ',1)
    assert 'market.watchlist_operation' in steps
    assert all(line.startswith('      ') for line in expression.splitlines())
    source = ' '.join(expression.split()).replace('&&',' and ').replace('||',' or ')

    def visit(node):
        if isinstance(node, ast.BoolOp):
            terms = [visit(item) for item in node.values]
            return all(terms) if isinstance(node.op, ast.And) else any(terms)
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.Eq):
            left, right = visit(node.left), visit(node.comparators[0])
            return isinstance(left,str) and isinstance(right,str) and left.casefold() == right.casefold()
        if isinstance(node, ast.Constant) and type(node.value) is str:
            return node.value
        if isinstance(node, ast.Attribute):
            return visit(node.value).get(node.attr)
        if isinstance(node, ast.Name) and node.id == 'github':
            return context
        raise AssertionError('Unexpected expression in the monitor job')

    return visit(ast.parse(source, mode='eval').body)


def invocation(repository, repository_id, owner_id, actor_id, event):
    owner = repository.split('/')[0]
    actor = owner if str(actor_id) == str(owner_id) else 'TimerEditor'
    return dict(repository=repository, repository_id=str(repository_id),
                repository_owner=owner, repository_owner_id=str(owner_id), ref='refs/heads/main',
                workflow_ref=repository+'/.github/workflows/private-market-watchlist.yml@refs/heads/main',
                actor=actor, triggering_actor=actor, actor_id=str(actor_id), event_name=event,
                event={'schedule':CRON} if event=='schedule' else {})


class MonitorWorkflowTests(unittest.TestCase):
    repo = ('Example/Lab-Operations', '333333', '111111')

    def test_trigger_only_still_skips_schedule_even_for_owner(self):
        old = compose(*self.repo, '111111', 'a'*40, trigger_only=True)
        self.assertIn("  schedule:\n    - cron: '17 7 * * *'",old)
        self.assertTrue(job_condition(old,invocation(*self.repo,'111111','workflow_dispatch')))
        self.assertFalse(job_condition(old,invocation(*self.repo,'111111','schedule')))
        same = compose(*self.repo, '111111', 'a'*40)
        self.assertTrue(job_condition(same,invocation(*self.repo,'111111','schedule')))
        self.assertTrue(job_condition(same,invocation(*self.repo,'111111','workflow_dispatch')))

    def test_complete_monitor_event_and_actor_matrix(self):
        workflow = compose(*self.repo,'222222','a'*40)
        self.assertEqual(workflow.split('on:\n',1)[1].split('permissions:',1)[0],
                         "  workflow_dispatch:\n  schedule:\n    - cron: '17 7 * * *'\n")
        manual = invocation(*self.repo,'111111','workflow_dispatch')
        scheduled = invocation(*self.repo,'222222','schedule')
        for valid in (manual,scheduled):
            self.assertTrue(job_condition(workflow,valid))
            for field,value in [('actor_id','444444'),('triggering_actor','Other'),
                                ('repository','Other/Lab-Operations'),('repository_id','333334'),
                                ('repository_owner_id','111112'),('ref','refs/heads/elsewhere'),
                                ('workflow_ref',valid['workflow_ref'].replace('watchlist','proposal')),
                                ('event_name','push')]:
                with self.subTest(event=valid['event_name'],field=field):
                    self.assertFalse(job_condition(workflow,dict(valid,**{field:value})))
        for refused in [invocation(*self.repo,'111111','schedule'),
                        invocation(*self.repo,'222222','workflow_dispatch'),
                        dict(scheduled,event={}),dict(scheduled,event={'schedule':'0 0 * * *'}),
                        dict(manual,actor='Other',triggering_actor='Other')]:
            self.assertFalse(job_condition(workflow,refused))

    def test_transition_preserves_job_and_proposal_boundaries(self):
        before = compose(*self.repo,'222222','a'*40,trigger_only=True)
        after = compose(*self.repo,'222222','a'*40)
        self.assertEqual(before.split('    runs-on:',1)[1],after.split('    runs-on:',1)[1])
        self.assertEqual(after.count('\nconcurrency:\n'),1)
        self.assertIn('group: private-market-watchlist\n  cancel-in-progress: false',after)
        self.assertIn('timeout-minutes: 15',after)
        self.assertIn('ref: '+'a'*40+'\n          path: implementation\n          fetch-depth: 2',after)
        self.assertEqual(after.count('persist-credentials: false'),3)
        self.assertIn('id-token: write',after)
        self.assertIn('mtg-lab%3Aprivate-market-operation',after)
        instructions = (ROOT/'RECURRING.md').read_text()
        for fragment in ('recurring.yml.template','recurring-monitor-if.yml.template'):
            self.assertIn(']('+fragment+')',instructions)
        self.assertIn('jobs.monitor.if',instructions)
        proposal = (ROOT/'proposal-workflow.yml.template').read_text()
        self.assertIn('on:\n  workflow_dispatch:',proposal)
        self.assertNotIn('\n  schedule:',proposal)
        self.assertIn('if: ${{ false }}',proposal)
        self.assertNotIn('id-token: write',proposal)
