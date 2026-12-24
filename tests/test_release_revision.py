"""Declarative changes, withdrawals, incremental/clean equivalence and witness corruption."""
from copy import deepcopy
from itertools import permutations
from unittest import TestCase

from card_intelligence.state_mana.model import Invalid
from release_intelligence import population, insights, search, roster
from research_knowledge import discovery
from card_rules_pilot.contract import PilotError


def claim(name,*observations):
    return dict(name=name,types=['artifact'],abilities=list(observations))


class Revisions(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pop = population.Population()

    def test_feedback_is_a_change_in_behavior_not_names(self):
        result = insights.feedback()
        self.assertEqual(result['predicted_tap_losses'],178)
        self.assertEqual(result['measured_tap_losses'],178)
        self.assertEqual(result['tap_events'],0)
        self.assertEqual(result['opportunities'],dict(kitchen=[False,True],clue=[False,True]))
        self.assertEqual(result['recompiled'],182)
        self.assertTrue(result['matches_rebuild'])
        self.assertEqual(result['before'],result['after'])

    def test_activation_windows_across_full_roster(self):
        pop = self.pop
        inventory = pop.report()
        self.assertEqual(inventory['available'],inventory['population'])
        self.assertGreaterEqual(inventory['reusable'],50)
        for name,d in pop.descriptors().items():
            if any(a['op']=='enter_tapped' for a in d['abilities']):
                state = insights.entry(d)
                self.assertTrue(state['tapped'])
                self.assertEqual((state['choices'],state['gaps'],state['tap_events']),([],[],0))

    def test_changed_observations_and_whole_group_downgrade(self):
        full = 'tap: produce 1 of R'
        base = [claim('X',full,'when you draw: undefined'),claim('Y',full)]
        p = population.Population(base)
        self.assertEqual(p.record('X')['status'],'partial')
        promoted = [claim('X',full,'when you draw: gain 1 life'),base[1]]
        stronger = p.revise(promoted,release='project-v2')
        self.assertEqual(stronger.delta(p)['gained'],['X'])
        self.assertEqual(stronger.recompiled,1)
        lost = stronger.revise(base)
        self.assertEqual(lost.delta(stronger)['lost'],['X'])
        self.assertEqual(lost.check(),population.Population(base[::-1],release='project-v2').check())
        self.assertEqual(p.check(),population.Population(base).check())
        self.assertNotIn('X',stronger.revise([base[1]]).descriptors())
        with self.assertRaises(Invalid):
            p.revise([*base,claim('x',full)])

    def test_pr282_parent_and_generated_token_fanout(self):
        rows = roster.rows()
        for rule in ('121','121.5','121.5b'):
            revised = self.pop.revise(rows,changes=[rule])
            self.assertEqual(revised.recompiled,0)
            self.assertNotIn('Tireless Tracker',revised.descriptors())
            self.assertNotIn('Thraben Inspector',revised.descriptors())
            self.assertIn('Soulmender',revised.descriptors())
            self.assertEqual(revised.check(),population.Population(rows,changes=[rule]).check())
            with self.assertRaises(Invalid):
                revised.select(['#clue'])
        self.assertFalse(population._affected(['121.5'],{'121.50'}))
        self.assertTrue(population._affected(['121.5b'],{'121'}))
        self.assertTrue(population._affected(['121.5'],{'1'}))
        self.assertTrue(population._affected(['121'],{'121.5b'}))

    def test_withdraw_generated_family_invalidate_replay(self):
        p = self.pop.revise(roster.rows(),unavailable=['draw'])
        self.assertNotIn('Thraben Inspector',p.descriptors())
        self.assertIn('Gilded Goose',p.descriptors())
        with self.assertRaises(Invalid):
            search.compare(insights.example('clue'),population=p)
        self.assertEqual(self.pop.check(),p.revise(roster.rows(),unavailable=[]).check())

    def test_revoked_analysis_never_replays_under_different_release(self):
        question = insights.example('kitchen')
        result = search.compare(question,population=self.pop)
        self.assertEqual(result['final'],search.verify(question,result['witness'],population=self.pop))
        self.assertTrue(result['jointly'])
        finale = result['final'][':joint']
        self.assertEqual((finale['life']['B'],len(finale['pool'])),(19,0))
        newer = self.pop.revise(roster.rows(),release='next-release')
        with self.assertRaises(Invalid):
            search.verify(question,result['witness'],population=newer)
        forged = deepcopy(result)
        forged['final'][':joint']['life']['A'] = 29
        with self.assertRaises(PilotError) as refused:
            search.replay(question,forged,result['report_id'],population=self.pop)
        self.assertIn('MISMATCH',str(refused.exception).upper())
        forged = deepcopy(result['witness'])
        forged['routes'][':joint'][0]['object']='cat'
        with self.assertRaises(Invalid):
            search.verify(question,forged,population=self.pop)

    def test_transfer_unknown_and_spent_food(self):
        q = insights.example('kitchen')
        q['state']['objects'][0]['ready']=None
        limited = search.compare(q,population=self.pop)
        self.assertFalse(limited['complete'])
        self.assertIsNone(limited['jointly'])
        q['state']['objects'][0]['ready']=False
        self.assertFalse(search.compare(q,population=self.pop)['jointly'])
        for player,answer in (('A',True),('B',False)):
            q['state']['objects'].append(dict(id='food',card='#food',controller=player))
            result = search.compare(q,population=self.pop)
            self.assertIs(result['jointly'],answer)
            if answer:
                self.assertEqual(result['final'][':joint']['objects'][-1]['zone'],'battlefield')
                self.assertEqual(next(o['zone'] for o in result['final'][':joint']['objects']
                                      if o['id']=='food'),'ceased')
            q['state']['objects'].pop()

    def test_finite_clue_witness_paid_once_no_partial_refund(self):
        q = insights.example('clue')
        report = search.compare(q,population=self.pop)
        self.assertTrue(report['jointly'])
        state = report['final'][':joint']
        self.assertFalse(state['pool'])
        self.assertEqual(state['library']['A'],39)
        q['state']['pool'][0]['amount'] = 1
        self.assertFalse(search.compare(q,population=self.pop)['jointly'])

    def test_incomplete_positive_no_negative_or_ranking(self):
        q = insights.example('draw')
        q['budget']=1
        r = search.compare(q,population=self.pop)
        self.assertFalse(r['complete'])
        self.assertIsNone(r['jointly'])
        self.assertIsNone(r['classes'])
        self.assertFalse(any(v is not None for v in r['counts'].values()))
        self.assertEqual(r['stop'],'SEARCH_BUDGET')
        self.assertIn('stock',r['examples'])
        self.assertEqual(search.verify(q,r['witness'],population=self.pop),r['final'])

    def test_replacement_order_reference_without_search_helpers(self):
        # Independently enumerate noncommuting one-use transformations, including
        # ties. DP comparison uses real transition search through two passes.
        base = [dict(id='x',card='Soulmender'),dict(id='y',card='Boon Reflection'),
                dict(id='z',card='Cleric Class')]
        outcomes = set()
        for order in permutations(('add','double')):
            n = 1
            for op in order:
                n = n+1 if op=='add' else 2*n
            outcomes.add(n+20)
        for variant in (base,base[::-1]):
            goals = {f'g{v}':dict(tests=[dict(player='A',field='life',value=v)]) for v in range(22,26)}
            q = dict(state=dict(objects=variant),depth=4,budget=100,goals=goals)
            r = search.compare(q,population=self.pop)
            self.assertTrue(r['complete'])
            self.assertEqual(set(r['examples']),{f'g{n}' for n in outcomes})
            self.assertFalse(r['jointly'])
            self.assertFalse(r['separately'])  # also asked about two impossible totals
            q['goals'] = {k:v for k,v in goals.items() if int(k[1:]) in outcomes}
            both = search.compare(q,population=self.pop)
            self.assertTrue(both['separately'])
            self.assertFalse(both['jointly'])

    def test_unchanged_return_discovery(self):
        q = insights.example('return')
        old = discovery.compare(q)
        new = search.compare(q,population=self.pop)
        for key in ('counts','examples','complete','jointly','classes','irreversible'):
            self.assertEqual(old[key],new[key])
