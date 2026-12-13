"""Original private-pilot history on the native offline Git and TLS services."""
from contextlib import closing
from copy import deepcopy
from datetime import timedelta
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from uuid import UUID

from market import watchlist as w
from market import watchlist_authority as a
from market import watchlist_pilot as pilot
from market.watchlist_operation import run_verified, create_pilot_proposal
from market.watchlist_store import WatchlistStore, implementation_identity, production_recovery
from market_production_fixture import git
from test_market_watchlist import response
from test_market_watchlist_revision import ProposalFixture
from test_market_recurring_workflow import compose, invocation, job_condition

THRESHOLDS = dict(absolute_usd='5', percentage='5', mode='OR')
TEMPLATES = Path(__file__).resolve().parents[1] / 'operations/private-market-watchlist'


class Recurring(ProposalFixture):
    def __init__(self, count=10, *, resume=False):
        super().__init__()
        self.subjects = [w.subject(str(UUID(int=i+1)), 'foil', 'en') for i in range(count)]
        self.prices()
        self.event = 'workflow_dispatch'
        self.actor = '1234567'
        self.number = 3
        if not resume:
            self.propose()
            self.approve(100)
        self.schedule = {}

    def prices(self, **values):
        for i, subject in enumerate(self.subjects):
            price = values.get('p'+str(i), '100')
            self.provider[subject['provider_printing_id']] = response(subject,
                prices=dict(usd='1', usd_foil=price, usd_etched='2'))

    def claims(self):
        c = super().claims()
        c['event_name'] = self.event
        if self.event == 'schedule':
            c['actor_id'] = self.actor
            c['sub'] = 'repo:' + a.REPOSITORY + ':ref:refs/heads/main'
        return c

    def route(self, method, host, path, raw):
        prefix = '/repos/' + a.REPOSITORY
        if host == 'api.github.com' and path == prefix + '/actions/runs/' + str(self.run_id) and self.event == 'schedule':
            run = dict(id=self.run_id, run_attempt=self.attempt, event='schedule', head_sha=self.workflow,
                       path=a.WORKFLOW, head_branch='main', workflow_id=987, actor=dict(id=1234567,type='User'))
            return 200, dict(run, **self.schedule)
        if host == 'api.github.com' and self.number == 3:
            path = path.replace('/pulls/3','/pulls/4').replace('/issues/3/','/issues/4/')
        result = super().route(method,host,path,raw)
        if method == 'POST' and path == prefix+'/pulls':
            return 201, dict(self.pr,number=self.number)
        return result

    def authority(self, token=None):
        return pilot.PilotAuthority(token or self.token(), source_root=self.source,
                                    record_root=self.records, policy_pr=self.number)

    def propose(self):
        text = '\n'.join(s['provider_printing_id']+',foil,en' for s in self.subjects)
        return create_pilot_proposal(text, source_root=self.source, control_root=self.control,
                                     settings=self.settings, run_id=456, run_attempt=1, thresholds=THRESHOLDS)

    def approve(self, review_id):
        self.review.update(id=review_id, state='APPROVED', commit_id=self.proposal_head, submitted_at=w.stamp(self.now))

    def document(self, name):
        return json.loads((self.records/'operations'/name).read_bytes())

    def read(self, rid):
        return self.document('records/'+rid[7:]+'.json')['body']

    def state(self):
        return self.document('state.json')['body']

    def prepare(self):
        self.original = deepcopy(self.policy)
        self.settings['continuation'] = pilot.continuation_settings(
            self.policy, self.number, self.review, self.document('state.json'),
            self.document('pilot-budget.json'), self.actor)
        self.number = 4
        self.review['state'] = 'COMMENTED'
        self.event = 'schedule'
        monitor = self.control / a.WORKFLOW
        monitor.write_text(compose(a.REPOSITORY, self.settings['repository_id'], a.OWNER_ID,
                                   self.actor, self.release))
        git(self.control,'add','.')
        git(self.control,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-m','Trusted successor')
        self.workflow = git(self.control,'rev-parse','HEAD')
        self.workflow_blob = git(self.control,'rev-parse','HEAD:'+a.WORKFLOW)
        self.sleep(60)
        self.new_run(0)
        return self.propose()

    def new_run(self, days=1):
        self.sleep(days*86400)
        self.run_id += 1
        self.attempt = 0
        self.restart()

    def observe(self, config=None):
        return run_verified(self.authority(), config)


def seed_history():
    """Executed only in a child process importing the original checkout implementation."""
    with closing(Recurring(22)) as f:
        f.prices(p1='40',p2='200',p3='0',p4='20')
        first = f.observe()
        for directory in (f.remote, f.control):
            shutil.copytree(directory, directory.name)
        return dict(result=first, now=w.stamp(f.now), implementation=implementation_identity(),
                    policy=f.policy, review=f.review, comments=f.comments, posts=f.posts,
                    attempts=f.provider_attempts)


def resume_history(f):
    from recurring_preservation import reviewed_runtime
    with reviewed_runtime() as (root, env):
        script = 'import test_market_recurring as t; print(t.json.dumps(t.seed_history()))'
        data = json.loads(subprocess.check_output([sys.executable,'-c',script],cwd=root,env=env,timeout=180))
        for directory in (f.remote, f.control):
            directory.rename(directory.with_suffix('.empty'))
            shutil.copytree(root/directory.name, directory)
    f.now = w.time(data['now'])
    f.policy, f.review = data['policy'], data['review']
    f.comments, f.posts = data['comments'], data['posts']
    f.provider_attempts = data['attempts']
    f.new_run(0)
    return data['result'], data['implementation']


class RecurringTests(unittest.TestCase):
    def test_daily_comparisons_across_approval_and_missed_window(self):
        with closing(Recurring(22, resume=True)) as f:
            first, previous_implementation = resume_history(f)
            self.assertEqual(previous_implementation,
                'sha256:8ad26fac26d4befcf14f7e28cb37ec5056e93bf44020f643e95fec0767f0676d')
            self.assertNotEqual(previous_implementation, implementation_identity())
            self.assertEqual(f.read(first['digest_id'])['implementation_id'], previous_implementation)
            self.assertEqual(first['status'],'SUCCESS')
            original = f.state()
            self.assertEqual(len(original['material']),22)
            self.assertEqual(original['previous'],original['material'])
            self.assertEqual(f.posts,1)
            self.assertTrue(all(row['material']['state']=='INITIAL_BASELINE'
                                for row in f.read(first['digest_id'])['comparisons']))
            old = f.read(original['configs'][0])['policy_id']
            self.assertEqual(f.prepare()['authority'],'NONE_PENDING_OWNER_REVIEW')
            for key in ('expires_at','retention_until'):
                self.assertEqual(f.policy['body'][key],f.original['body'][key])
            with self.assertRaisesRegex(w.WatchlistError,'OWNER_APPROVAL_REQUIRED'):
                f.observe()
            f.approve(101)
            f.new_run(0)
            self.assertEqual(f.observe({})['status'],'NO_ACQUISITION_NOT_DUE')
            self.assertEqual((sum(f.provider_attempts.values()),f.posts),(22,1))
            current = f.state()
            self.assertEqual(current['predecessor'],original)
            self.assertEqual(current['material'],original['material'])
            new = f.read(current['configs'][-1])
            self.assertEqual(new['parent'],original['configs'][0])
            self.assertNotEqual(new['policy_id'],old)
            f.new_run()
            f.prices(p1='42',p2='195',p3='5',p4=None,p5='103')
            def comparisons(result):
                self.assertEqual(result['status'],'SUCCESS')
                digest = f.read(result['digest_id'])
                self.assertEqual(digest['policy_id'],new['policy_id'])
                self.assertEqual(digest['implementation_id'],implementation_identity())
                return {x['subject_id']:x for x in digest['comparisons']}
            # The exact workflow blob approved by the fixture must admit both
            # invocations before either is handed to the signed Python verifier.
            workflow = git(f.control,'show',f.workflow+':'+a.WORKFLOW)
            def admitted():
                claims = f.claims()
                ctx = invocation(claims['repository'],claims['repository_id'],claims['repository_owner_id'],
                                 claims['actor_id'],claims['event_name'])
                self.assertTrue(job_condition(workflow,ctx))
                return f.observe()
            second = comparisons(admitted())
            ids = [s['subject_id'] for s in f.subjects]
            # Hand-calculated from the original prices, including the two OR arms.
            for i,delta,pct,significant in [(0,'0','0.000000',False),(1,'2','5.000000',True),
                                           (2,'-5','-2.500000',True),(3,'5',None,True),
                                           (4,None,None,False),(5,'3','3.000000',False)]:
                change = second[ids[i]]['material']
                self.assertEqual(change['reference'], original['material'][ids[i]])
                self.assertEqual((change['absolute_change'],change['percentage_change'],change['material']),
                                 (delta,pct,significant))
            self.assertEqual(second[ids[3]]['material']['state'],'ZERO_BASELINE')
            self.assertEqual(second[ids[4]]['material']['state'],'UNAVAILABLE')
            f.new_run(0)
            f.event='workflow_dispatch'
            self.assertEqual(admitted()['status'],'REUSED_COMPLETE_RUN')
            self.assertEqual((sum(f.provider_attempts.values()),f.posts),(44,2))
            f.event='schedule'
            f.new_run(2)
            f.prices(p1='42',p2='195',p3='5',p4='22',p5='105')
            result = f.observe()
            third = comparisons(result)
            self.assertIn('MISSED_OR_LATE_WINDOW',f.read(result['digest_id'])['health'])
            self.assertEqual(third[ids[4]]['previous']['reference'], original['previous'][ids[4]])
            self.assertEqual(third[ids[4]]['material']['percentage_change'],'10.000000')
            self.assertFalse(third[ids[5]]['previous']['material'])
            self.assertEqual(third[ids[5]]['previous']['absolute_change'],'2')
            self.assertTrue(third[ids[5]]['material']['material'])
            self.assertEqual(third[ids[5]]['material']['absolute_change'],'5')
            self.assertEqual((sum(f.provider_attempts.values()),f.posts),(66,3))
            final = f.state()
            self.assertEqual(final['outbox'][first['digest_id']],original['outbox'][first['digest_id']])
            self.assertEqual(len(final['observations']),66)
            for i,oid in enumerate(final['observations']):
                self.assertEqual(f.read(oid)['policy_id'],old if i<22 else new['policy_id'])
            self.assertEqual(git(f.remote,'rev-parse','market-state'),git(f.records,'rev-parse','HEAD'))

    def test_inactive_schedule_and_manual_trigger(self):
        base = (TEMPLATES/'workflow.yml.template').read_text()
        fragment = (TEMPLATES/'recurring.yml.template').read_text()
        self.assertEqual(fragment.splitlines()[1:], ['on:', '  workflow_dispatch:', '  schedule:',
                                                      "    - cron: '17 7 * * *'"])
        self.assertIn('if: ${{ false }}',base)
        self.assertIn('group: private-market-watchlist\n  cancel-in-progress: false',base)
        self.assertIn('timeout-minutes: 15',base)

    def test_signed_event_and_run_identity_refusals(self):
        with closing(Recurring()) as f:
            f.observe()
            f.prepare()
            f.approve(101)
            for override,reason in [
                    (dict(actor=dict(type='User',id=7)),'SCHEDULE_IDENTITY'),
                    (dict(actor=dict(type='Bot',id=1234567)),'SCHEDULE_IDENTITY'),
                    (dict(path='another.yml'),'SCHEDULE_IDENTITY'),
                    (dict(workflow_id=988),'SCHEDULE_IDENTITY'),
                    (dict(head_branch='feature'),'SCHEDULE_IDENTITY'),
                    (dict(event='workflow_dispatch'),'PLATFORM_RUN_DRIFT'),
                    (dict(head_sha='f'*40),'PLATFORM_RUN_DRIFT')]:
                with self.subTest(override=override):
                    f.schedule=override
                    f.sleep(3700)
                    f.new_run(0)
                    with self.assertRaisesRegex(w.WatchlistError,reason):
                        f.observe()
            f.schedule={}
            f.actor='7654321'
            with self.assertRaisesRegex(w.WatchlistError,'SCHEDULE_IDENTITY'):
                f.observe()
            f.actor='1234567'
            f.new_run()
            with self.assertRaisesRegex(w.WatchlistError,'PLATFORM_CONTEXT'):
                run_verified(f.authority(f.token(dict(f.claims(),event_name='push'))))
            f.workflow_state='disabled_manually'
            with self.assertRaisesRegex(w.WatchlistError,'POLICY_REVOKED'):
                f.observe()
            f.workflow_state='active'
            f.new_run(30)
            with self.assertRaisesRegex(w.WatchlistError,'POLICY_EXPIRED'):
                f.observe()
            self.assertEqual((sum(f.provider_attempts.values()),f.posts),(10,1))

    def test_no_scope_expansion_or_renewal(self):
        with closing(Recurring()) as f:
            f.observe()
            f.prepare()
            f.approve(101)
            current=f.policy['body']
            for key,value in [('thresholds',dict(THRESHOLDS,mode='AND')),
                              ('recipient',dict(current['recipient'],issue=91)),
                              ('interval_days',2),
                              ('expires_at',w.stamp(w.time(current['expires_at'])+timedelta(seconds=1))),
                              ('retention_until',w.stamp(w.time(current['retention_until'])+timedelta(days=1)))]:
                with self.subTest(key=key),self.assertRaisesRegex(w.WatchlistError,'PROPOSAL_SHAPE'):
                    pilot.check_proposal(w.sealed(pilot.PROPOSAL_KIND,dict(current,**{key:value})))
            with self.assertRaisesRegex(w.WatchlistError,'CONTINUATION_TERMS'):
                f.observe(dict(subjects=f.subjects[:-1]+[w.subject(str(UUID(int=999)),'foil','en')]))
            f.new_run()
            f.approve(100)
            with self.assertRaisesRegex(w.WatchlistError,'FRESH_APPROVAL_REQUIRED'):
                f.observe()
            self.assertEqual((sum(f.provider_attempts.values()),f.posts),(10,1))

    def test_restart_readback_and_mixed_recovery(self):
        with closing(Recurring()) as f:
            f.observe()
            original=f.state()
            f.prepare()
            f.approve(101)
            f.new_run()
            f.prices(p0='106')
            f.post_mode='DROP'
            did=f.observe()['digest_id']
            self.assertEqual(f.state()['outbox'][did]['status'],'DELIVERY_UNCERTAIN')
            self.assertEqual(f.state()['material'],original['material'])
            f.restart()
            f.post_mode='OK'
            self.assertEqual(f.observe()['status'],'REUSED_COMPLETE_RUN')
            self.assertEqual(f.state()['outbox'][did]['status'],'DELIVERED')
            self.assertNotEqual(f.state()['material'],original['material'])
            f.restart()
            store=WatchlistStore(f.authority().issue())
            archive=pilot.export_recovery(store)
            expected=store.state()
            before=f.charged()
            for path in (store.root/'records').glob('*.json'):
                path.unlink()
            (store.root/'state.json').unlink()
            git(f.records,'add','operations')
            git(f.records,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid',
                'commit','-m','Empty isolated recovery target')
            git(f.records,'push',str(f.remote),'HEAD:refs/heads/market-state')
            b=archive['body']
            with self.assertRaisesRegex(w.WatchlistError,'PILOT_RECOVERY_REQUIRED'):
                store.restore(b['market'])
            with self.assertRaisesRegex(w.WatchlistError,'PILOT_RECOVERY_REQUIRED'):
                store.restore_production(b['market'])
            with self.assertRaisesRegex(w.WatchlistError,'RECOVERY_EXPECTED_ID'):
                pilot.restore_recovery(store,archive,expected_id='sha256:'+'0'*64)
            reset=w.sealed(pilot.CONTROL_KIND,dict(b['accounting']['body'],blocks=[]))
            bad=pilot.recovery(b['market'],reset,b['revision'])
            with self.assertRaisesRegex(w.WatchlistError,'CONTINUATION_ACCOUNTING'):
                pilot.restore_recovery(store,bad,expected_id=bad['record_id'])
            for field,reason in [('predecessor','HISTORY_SUBSTITUTION'),('previous','HISTORY_SUBSTITUTION'),
                                 ('attempts','HISTORY_SUBSTITUTION'),('material','UNCONFIRMED_MATERIAL_BASELINE')]:
                with self.subTest(field=field):
                    changed=deepcopy(b['market']['body'])
                    changed['state'][field]={}
                    bad=pilot.recovery(production_recovery(changed),b['accounting'],b['revision'])
                    with self.assertRaisesRegex(w.WatchlistError,reason):
                        pilot.restore_recovery(store,bad,expected_id=bad['record_id'])
                    self.assertFalse((store.root/'state.json').exists())
            pilot.restore_recovery(store,archive,expected_id=archive['record_id'])
            self.assertEqual(store.state(),expected)
            self.assertGreaterEqual(f.charged(),before)
            self.assertEqual((sum(f.provider_attempts.values()),f.posts),(20,2))

    def test_unsettled_history_and_reset_ledger_cannot_transition(self):
        with closing(Recurring()) as f:
            f.post_mode='DROP'
            f.observe()
            self.assertEqual(f.posts,1)
            with self.assertRaisesRegex(w.WatchlistError,'HISTORY_UNSETTLED'):
                f.prepare()
            f.restart()
            f.post_mode='OK'
            self.assertEqual(f.observe()['status'],'REUSED_COMPLETE_RUN')
            f.prepare()
            f.approve(101)
            f.new_run()
            path=f.records/'operations/pilot-budget.json'
            reset=dict(f.document('pilot-budget.json')['body'],blocks=[])
            path.write_bytes(w.documents.owned(w.sealed(pilot.CONTROL_KIND,reset)))
            git(f.records,'add','operations')
            git(f.records,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid',
                'commit','-m','Attempted accounting reset')
            git(f.records,'push',str(f.remote),'HEAD:refs/heads/market-state')
            with self.assertRaisesRegex(w.WatchlistError,'CONTINUATION_ACCOUNTING'):
                f.observe()
            self.assertEqual((sum(f.provider_attempts.values()),f.posts),(10,1))
