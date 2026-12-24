"""Derivations use declared projections, never current-source assertions."""
from copy import deepcopy
from itertools import combinations, permutations
from math import factorial
from unittest import TestCase
from unittest.mock import patch

from card_intelligence.state_mana import model as m
from card_rules_pilot import contract
from knowledge_questions import panels
from research_knowledge import cards, discovery as d, engine
from research_knowledge.examples import subject, sample, step, test as measure


def question(objects, kind='C', **options):
    return dict(state=dict(objects=objects, **options), depth=1, budget=100,
                goals=dict(pay=dict(tests=[measure('pool',1,kind=kind,player='A',compare='ge')])))


class Discovery(TestCase):
    def test_cross_card_ledger(self):
        questions = list(panels())
        self.assertEqual(len({x[0] for x in questions}),37)
        for label,q,expected in questions:
            with self.subTest(case=label):
                r = d.compare(q)
                self.assertTrue(r['complete'], r['gaps'])
                self.assertIs(r['jointly'],expected)
                if expected:
                    self.assertEqual(r['final'],d.verify(q,r['witness']))
                else:
                    self.assertIsNone(r['witness'])

    def test_nine_instead_of_ten_is_insufficient(self):
        _,q,_ = list(panels())[9]
        self.assertIs(d.compare(dict(q,depth=9))['jointly'],False)
        actions=d.compare(q)['witness']['routes']['desired']
        self.assertEqual([x['op'] for x in actions],[
            'activate','activate','pass','activate','pass','pass','resolve','pass','pass','resolve'])
        self.assertEqual(actions[-1]['outcome'],'failed_target')
        self.assertEqual(actions[1]['payment'],{'mana:1':1})

    def test_paid_producer_vs_commitment(self):
        for variant, joint in [('port',0),('coffers',1)]:
            q = sample(variant)
            q['prefer'] = ['reply','tap']
            r = d.compare(q)
            self.assertTrue(r['separately'])
            self.assertEqual(r['counts'],{d.JOINT:joint,'tap':1,'spend':3,'reply':1})
            self.assertEqual(sum(c['histories'] for c in r['classes']),3)
            self.assertTrue(r['irreversible']['tap'])
            if joint:
                s = d.verify(q,r['witness'])[d.JOINT]
                self.assertEqual([(x['kind'],x['amount'],x['player']) for x in s['pool']],[('G',1,'B')])
                self.assertTrue(next(o['tapped'] for o in s['objects'] if o['id']=='foe'))
                # No mana-production payment route when one seed is removed.
                q['state']['pool'][0]['amount']=1
                self.assertFalse(d.compare(q)['jointly'])

    def test_recurrence_is_finite_evidence(self):
        q = sample('return')
        r = d.compare(q)
        self.assertTrue(r['jointly'])
        s = d.verify(q,r['witness'])[d.JOINT]
        obj = next(o for o in s['objects'] if o['id']=='fuel')
        self.assertEqual((obj['zone'],obj['generation'],obj['tapped']),('battlefield',2,True))
        self.assertEqual([(x['amount'],x['kind']) for x in s['pool']],[(1,'C')])
        self.assertTrue(any(o['token'] and o['zone']=='ceased' for o in s['objects']))

    def test_palette_extremes(self):
        for name in ('Command Tower','Arcane Signet'):
            src=subject('t',name)
            q=question([src])
            r=d.compare(q)
            self.assertEqual(r['palette_proof'],'EQUAL_MONOTONE_EXTREMES')
            self.assertIs(r['jointly'], False)
            self.assertIsNone(d.compare(question([src],'U'))['jointly'])
            # All 32 completions evaluated independently through transaction expansion.
            catalog=cards.descriptors()
            for n in range(6):
                for kinds in combinations('WUBRG',n):
                    st=engine.initial(dict(q['state'],palette={'A':list(kinds)}),catalog)
                    rows,gaps=engine.edges(st,catalog)
                    self.assertFalse(gaps)
                    self.assertEqual(sorted(x['kind'] for _,s in rows for x in s['pool']),sorted(kinds))
        q=question([subject('t','Arcane Signet'),subject('s','Mox Emerald')],'G')
        q['goals']['red']=question([],'R')['goals']['pay']
        partial=d.compare(q)
        self.assertIsNone(partial['jointly'])
        self.assertIn('NEED_PALETTE',partial['gaps'])
        self.assertIn('pay', d.verify(q,partial['witness']))
        self.assertIsNone(partial['classes'])
        self.assertIsNone(partial['prefix_count'])

    def test_partial_and_malformed(self):
        q=question([subject('a','Sol Ring'),subject('b','Mox Ruby')])
        q.update(budget=1,checkpoint=dict(steps=[step('activate')]))
        partial=d.compare(q)
        self.assertIs(partial['jointly'],True)
        self.assertEqual(partial['stop'],'SEARCH_BUDGET')
        self.assertIsNone(partial['irreversible'])
        self.assertEqual(set(partial['counts'].values()),{None})
        self.assertIn(d.JOINT,d.verify(q,partial['witness']))
        q['state']['objects'].reverse()
        q['state']['objects'][0]['id']='aa'
        q['state']['objects'][1]['id']='zzz'
        self.assertIsNone(d.compare(q)['jointly'])
        for opts in (dict(depth=True),dict(depth=d.MAX_DEPTH+1),dict(budget=d.MAX_WORK+1),
                     dict(prefer=['pay','pay']),dict(approved=True),dict(goals={':joint':q['goals']['pay']})):
            with self.assertRaises(m.Invalid):
                d.compare(dict(q,**opts))

    def test_invalidation_and_new_objects(self):
        mask=cards.invalidated(['605.3b'])
        for group in ([subject('t','#treasure')], [subject('a','Arcane Signet')],
                      [subject('p','Pitiless Plunderer'),subject('v','Viscera Seer')]):
            with self.assertRaisesRegex(m.Invalid,'DEPENDENCY_REVIEW_REQUIRED'):
                d.compare(dict(question(group),invalidate=mask))
        q=question([subject('d','Jayemdae Tome')])
        self.assertFalse(d.compare(dict(q,invalidate=mask))['jointly'])
        with self.assertRaisesRegex(m.Invalid,'DEPENDENCY_REVIEW_REQUIRED'):
            d.compare(dict(q,invalidate=cards.invalidated(['121.2'])))
        self.assertEqual(set(cards.review_map()),set().union(*cards.families().values()))

    def test_trigger_target_isolation(self):
        catalog=cards.descriptors()
        catalog['watch']=dict(types=['artifact'],abilities=[dict(op='tap',on='death',target='creature')])
        objs=[subject('w','watch'),subject('a',"Ashnod's Altar")]+[
            subject(i,'Young Wolf',eligible=flag) for i,flag in zip('bcde',(None,None,True,True))]
        initial=engine.initial(dict(objects=objs),catalog)
        saved=deepcopy(initial)
        rows,gaps=engine.edges(initial,catalog)
        self.assertEqual(initial,saved)
        self.assertIn('TRIGGER_TARGET_ELIGIBILITY',gaps)
        targets={r['target'] for action,_ in rows for r in action['placed'] if 'target' in r}
        self.assertEqual(targets,{'d','e'})

    def test_evidence(self):
        q=question([subject('a','Snow-Covered Wastes')])
        r=d.compare(q)
        self.assertFalse(r['current_source'] or r['gameplay'])
        self.assertTrue(r['historical'])
        self.assertEqual(r,d.replay(q,r,expected_id=r['report_id']))
        with patch.object(cards.routes,'catalog',side_effect=ValueError('historical drift')):
            with self.assertRaises(ValueError):
                d.verify(q,r['witness'])
        bad = deepcopy(r)
        bad['witness']['routes']['pay'][0]['kind']='R'
        with self.assertRaises(m.Invalid):
            d.verify(q,bad['witness'])
        bad['gameplay']=True
        bad=contract.seal(d.VERSION,bad,'report_id')
        with self.assertRaises(ValueError):
            d.replay(q,bad,expected_id=bad['report_id'])
        with self.assertRaises(m.Invalid):
            d.verify(dict(q,budget=99),r['witness'])

    def test_first_hit_multiplicities(self):
        # Independently enumerate all ordered subsets before a distinguished
        # tap. Only histories leaving the unique blue source retain a U action.
        # A second activation consumes the remaining step, so discount full prefixes.
        for n in range(2,6):
            keys='abcde'[:n]
            histories=[x+('p',) for i in range(n+1) for x in permutations(keys,i)]
            self.assertEqual(len(histories),sum(factorial(n)//factorial(n-i) for i in range(n+1)))
            expected=sum('a' not in h for h in histories)
            for renamed in (False,True):
                p='aa' if renamed else 'p'
                objects=[subject(k,'Mox Sapphire' if k=='a' else 'Mox Ruby') for k in keys]
                objects.append(subject(p,'Sol Ring'))
                if renamed:
                    objects.reverse()
                request=dict(state=dict(objects=objects),depth=n+1,budget=3000,
                    checkpoint=dict(steps=[step('activate',object=p)]),
                    goals=dict(blue=dict(steps=[step('activate',kind='U')])))
                r=d.compare(request)
                self.assertTrue(r['complete'])
                self.assertEqual(r['prefix_count'],len(histories))
                self.assertEqual(r['counts'],{'blue':expected,d.JOINT:expected})
                self.assertEqual(sum(sum(x['steps'].values()) for x in r['irreversible'].values()),
                                 2*(len(histories)-expected))
