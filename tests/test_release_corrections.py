"""Corrective panels use public project observations and original test records only."""
from copy import deepcopy
import io
from unittest import TestCase

from card_intelligence.state_mana.model import Invalid
from research_knowledge.policy import Refused
from release_intelligence import inference, population, retained, roster, search
from test_knowledge_population import as_data, row
from test_release_companion import crosswalk
from test_release_dynamics_questions import panel, case, mana, life

RULES = ('111', '111.4', '111.7', '704.5d')


def instrument(name, statement):
    return dict(name=name, types=['artifact'], abilities=[statement])


class Tokens(TestCase):
    def test_named_copies_search_and_replay_under_each_revision(self):
        questions = [next(q for label,q,expected in panel()
                          if [o['card'] for o in q['state']['objects']] == ["Ashnod's Altar",'Vorapede']
                          and q['state']['objects'][1].get('token')),
                     case('elf','Elvish Mystic',1,mana('G',1),token='x')[1],
                     case('boar','Brindle Boar',4,life(24),token='x')[1]]
        original = population.Population()
        reports = [search.compare(q,population=original) for q in questions]
        for q,r in zip(questions,reports,strict=True):
            self.assertTrue(r['complete'] and r['jointly'])
            self.assertEqual(r['final'],search.verify(q,r['witness'],population=original))
        for rule in RULES:
            revised = original.revise(roster.rows(), changes=[rule])
            self.assertEqual(revised.check(),population.Population(changes=[rule]).check())
            for q,r in zip(questions,reports,strict=True):
                copy = q['state']['objects'][-1]
                with self.subTest(card=copy['card'],rule=rule):
                    self.assertIn('rule-review',revised.instance(copy)['blocks'])
                    with self.assertRaises(Invalid):
                        revised.select([copy['card'],copy])
                    with self.assertRaises(Invalid):
                        search.compare(q,population=revised)
                    with self.assertRaises(Invalid):
                        search.verify(q,r['witness'],population=revised)
                    with self.assertRaises(Invalid):
                        search.replay(q,r,r['report_id'],population=revised)
            ordinary = deepcopy(questions[1])
            del ordinary['state']['objects'][0]['token']
            self.assertTrue(search.compare(ordinary,population=revised)['jointly'])

    def test_cost_listener_static_creator_and_generated_effect_closure(self):
        rows = [instrument('Device '+str(i),s) for i,s in enumerate((
            'sacrifice token: draw 1','sacrifice token: produce 1 of G',
            'when you sacrifice a token: draw 1', 'when your token enters: draw 1',
            'double your tokens','tap: create 1 clue'))]
        rows.append(instrument('Independent','tap: produce 1 of U'))
        p = population.Population(rows,retained=False)
        self.assertEqual(p.report()['available'],7)
        for rule in RULES:
            new = p.revise(iter(rows),changes=[rule])
            self.assertEqual(new.recompiled,0)
            self.assertEqual(list(new.descriptors()),['Independent'])
            self.assertEqual(new.revise(rows,changes=[]).check(),p.check())
        self.assertNotIn('Device 5',p.revise(rows,changes=['121.2']).descriptors())

    def test_query_and_checkpoint_read_dependencies(self):
        p = population.Population(changes=['111.7'])
        for metric in (dict(field='tokens',value=0,player='A'),
                       dict(field='zone',value='ceased',object='x')):
            for key in ('checkpoint','goal'):
                q = case('ordinary','Elvish Mystic',1,mana('G',1))[1]
                if key=='goal':
                    q['goals']['desired']['tests'].append(metric)
                else:
                    q['checkpoint']=dict(tests=[metric])
                with self.assertRaises(Invalid):
                    search.compare(q,population=p)


def group(i, text='{T}: Add {G}.', **kwargs):
    return dict(row(i,i),oracle_text=text, type_line='Artifact', **kwargs)


def assess(records, **options):
    return inference._assess(io.BytesIO(as_data(records)),crosswalk(records),release='snapshot',
                             **options)


class Provider(TestCase):
    def test_type_line_end_to_end_abstention(self):
        lines = ('Land — Island','Land — island','Land — ISLAND','Artifact — Creature',
                 'Artifact — Artifact','Land — Gate','Artifact — Powerstone')
        records = [dict(group(i), type_line=s) for i,s in enumerate(lines,1)]
        for batch in (records,records[::-1]):
            result = inference._reduce(io.BytesIO(as_data(batch)),crosswalk(batch))
            self.assertEqual((result['groups'],result['abstained'],result['with_action']),(7,5,2))
            pop, diagnostics = assess(batch)
            self.assertEqual(pop.report()['population'],2)
            self.assertCountEqual(diagnostics.values(),['implicit-land-ability','type-spelling',
                                                        'type-spelling','type-placement','duplicate-label'])

    def test_complete_printing_disagreement_independent_of_position(self):
        a = group(1)
        b = dict(a,id=row(1,20)['id'],collector_number='20')
        links = crosswalk([a,b])
        for field,value in (('oracle_text','{T}: Add {B}.'),('type_line','Artifact — Food'),
                            ('mana_cost','{1}'),('oracle_text','{T}: Add {G}.\nUnresolved.')):
            changed = dict(b,**{field:value})
            for records in ([a,changed],[changed,a]):
                p,gaps = assess(records)
                self.assertEqual(list(gaps.values()),['printing-disagreement'])
                self.assertFalse(p.descriptors())
        for rows in ([a],[a,a],[a,dict(b,name='substitution')]):
            with self.assertRaises(Refused):
                inference._reduce(io.BytesIO(as_data(rows)),links)

    def test_independent_activation_comparison_and_stale_evidence(self):
        x,y = group(1,'{T}: Add {C}{C}.'),group(2,'{2}, {T}: Draw a card.')
        p,gaps = assess([x,y])
        self.assertFalse(gaps)
        result = inference._discovery(p)
        self.assertTrue(result['enabled'])
        report = result['pair']
        self.assertTrue(report['complete'] and report['separately'])
        self.assertFalse(report['jointly'])
        for rows in ([x,dict(y,oracle_text='{3}, {T}: Draw a card.')],
                     [x,dict(y,oracle_text=y['oracle_text']+'\nUnknown.')],
                     [x,dict(y,collector_number='22')]):
            new,_ = assess(rows,previous=p)
            self.assertEqual(new.check(),assess(rows[::-1])[0].check())
            with self.assertRaises(Invalid):
                search.verify(result['request'],report['witness'],population=new)

    def test_5000_in_one_revision_plus_cross_block_siblings(self):
        rows = [group(i) for i in range(1,5001)]
        rows.append(dict(rows[0],id=row(1,7000)['id'],collector_number='7000'))
        p, gaps = assess(rows)
        self.assertFalse(gaps)
        self.assertEqual(p.report()['available'],5000)
        rows[1] = group(2,'{T}: Draw a card.')
        del rows[2]
        rows[-1]['oracle_text'] = '{T}: Add {W}.'
        rows.append(group(7001,'{T}: Draw a card.'))
        new, gaps = assess(rows,previous=p,unavailable=['fixed-production'])
        self.assertEqual(new.recompiled,2)
        self.assertEqual(new.report()['population'],4999)
        self.assertEqual(new.report()['available'],2)
        self.assertEqual(len(gaps),4998)
        clean, _ = assess(rows[::-1],unavailable=['fixed-production'])
        self.assertEqual(clean.check(),new.check())
        reduced,_ = assess(rows,previous=new,changes=['121.5b'],unavailable=[])
        self.assertEqual(reduced.report()['available'],4997)
        self.assertEqual(reduced.recompiled,0)

    def test_interruption_keeps_rollback_and_never_returns_partial_revision(self):
        p = population.Population([instrument('Kept','tap: draw 1')])
        pin = p.check()

        def interrupted():
            for i in range(513):
                yield instrument(f'Stream {i}','tap: draw 1')
            raise OSError('failed input')

        with self.assertRaises(OSError):
            p.revise(interrupted())
        self.assertEqual(p.check(),pin)
        self.assertIn('Kept',p.descriptors())
        rows = [instrument(f'Stream {i}','tap: draw 1') for i in range(513)]
        with self.assertRaises(Invalid):
            p.revise(iter([*rows,rows[0]]))
        self.assertEqual(p.revise(iter(rows)).check(),population.Population(rows[::-1]).check())


class Retained(TestCase):
    def test_pinned_tap_fragment_with_historical_target_and_response(self):
        result = retained.study()
        self.assertFalse(result['current'] or result['execution'])
        self.assertEqual((len(result['links']),result['inventory']['abilities']),(7,10))
        yes,no = [c['report'] for c in result['comparisons']]
        self.assertTrue(yes['complete'] and yes['jointly'])
        self.assertTrue(no['complete'] and no['separately'])
        self.assertFalse(no['jointly'])


class Conservatism(TestCase):
    def test_reassessment_retains_both_withdrawals(self):
        rows = [group(1), group(2,'{2}: Draw a card.')]
        p,_ = assess(rows,changes=['121'],unavailable=['fixed-production'])
        revised,_ = assess(rows[::-1],previous=p)
        self.assertEqual(revised.check(),p.check())
        self.assertFalse(revised.descriptors())
        restored,_ = assess(rows,previous=revised,changes=[],unavailable=[])
        self.assertEqual(len(restored.descriptors()),2)

    def test_drawing_to_a_loss_is_not_a_safe_funding_probe(self):
        for text in ('{1}: You lose 20 life, then draw a card.',
                     '{1}: Draw 999 cards.', '{1}, {Q}: Draw a card.'):
            p,_ = assess([group(1), group(2,text)])
            self.assertIsNone(inference._discovery(p))

    def test_isolated_two_version_study_reassesses_and_withholds(self):
        from tempfile import TemporaryDirectory
        from test_knowledge_policy import FIRST, NEXT, Host
        from release_intelligence import companion
        old = [group(1),group(2,'Extra.'),group(3),group(4),group(5)]
        new = [group(1),group(2,'{1}: Draw a card.'),group(3,'Extra.'),
               group(4,'{T}: Add {R}.'),group(6)]
        with TemporaryDirectory() as tmp:
            host = Host(tmp,'scryfall',{FIRST:as_data(old),NEXT:as_data(new)})
            with host.home():
                current = companion.study('reassess','scryfall')['current']
                self.assertEqual(current,dict(previous=4,current=4,gained=2,lost=2,revised=1,
                    compiled=3,previously_withheld=1,withheld=1,strengthened=1,weakened=1))
                self.assertEqual(companion.study('recognize','scryfall')['current']['enabled_draw'],1)
                host.ledger['releases'][FIRST]['revoked'] = True
                host.save()
                with self.assertRaises(Refused):
                    companion.study('reassess','scryfall')
