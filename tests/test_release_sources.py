"""Factual provenance, data minimization, conditional surfaces and synthetic-only workers."""
from pathlib import Path
import subprocess
import sys
import os
import io
import json
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from release_intelligence import companion, evidence as ev, inference
from research_knowledge import policy
from test_knowledge_population import row, as_data
from test_knowledge_document import sample_release
from test_knowledge_policy import Host, FIRST, NEXT
from test_release_companion import crosswalk


class PublicEvidence(TestCase):
    def test_retained_fragment_identity_and_meaning(self):
        fragments = ev.observations()
        self.assertEqual(len(fragments),9)
        self.assertTrue(all(r['sources'] and r['effective'] for r in fragments.values()))
        self.assertCountEqual([x['fragment']['op'] for x in fragments.values()],
                              'draw draw exiles counters produce produce find damage unsupported'.split())
        shapes = {i:r['fragment'] for i,r in fragments.items()}
        self.assertEqual(ev.evaluate(shapes['6ad8011d-3471-4369-9d68-b264cc027487'],tap_available=True),
                         dict(kind='C',amount=2))
        self.assertEqual(ev.evaluate(shapes['36cd2364-d113-47d1-b2c4-b088d9eb88dd'],library=1,hand=0),
                         dict(library=1,hand=0,drawn=1,failed_draw=True,put_back=1))
        self.assertEqual(ev.evaluate(shapes['5b6bdf5a-2742-4851-92cd-a857a3852836'],library=3,hand=4),
                         dict(library=0,hand=7,drawn=3,failed_draw=False,put_back=0))
        self.assertEqual(ev.evaluate(shapes['0895c9b7-ae7d-4bb3-af17-3b75deb50a25'],palette=[]),
                         dict(choices=[]))
        self.assertIn('gap',ev.evaluate(shapes['0895c9b7-ae7d-4bb3-af17-3b75deb50a25']))
        self.assertEqual(ev.evaluate(shapes['4b515bb0-f275-4400-8032-3173b799ab40'],counters=0),
                         dict(left=0,available=False,damage_pending=0))

    def test_no_prefix_or_title_heuristic(self):
        for text in ('Sol Ring', 'Draws three cards. Extra.', 'Exiles a target if eligible.'):
            self.assertEqual(ev.parse(text),dict(op='unsupported'))
        for target in ('land','creature','spell'):
            self.assertEqual(ev.evaluate(ev.parse('Counters a target spell.'),target=target),
                             dict(target_matches=target=='spell'))

    def test_duplicate_color_restrictions_and_competing_modes(self):
        lots = [dict(id=k,kind=k,amount=1,after=-1,uses=[]) for k in 'UB']
        hybrid = ev._prices('{U/B}')
        blue = ev._prices('{U}')
        self.assertTrue(ev.fund(lots,hybrid,blue))
        self.assertIsNone(ev.fund(lots,blue,blue))
        lots[1]['uses']=['claim1']
        self.assertIsNone(ev.fund(lots,hybrid,blue))
        self.assertTrue(ev.fund(lots,blue,hybrid))
        self.assertFalse(ev._prices('{X}'))

    def test_actual_disjoint_payment_proof(self):
        # V3 separates the installed runtime from the writer's own catalog.
        root = Path(__file__).resolve().parents[1]
        report = json.loads(subprocess.check_output(
            [sys.executable,'-B','-m','release_intelligence','pairs'],
            cwd=root,env=dict(os.environ,PYTHONPATH='src'),timeout=240))
        state = json.loads((root/'data/canonical/state.json').read_bytes())
        for kind in ('card','printing'):
            keys = {p.parent.name for p in (root/'data/canonical/games/magic').glob(
                f'{kind}s/*/{kind}.json')}
            self.assertEqual(report[kind+'s'],len(keys.union(state[kind])))
        self.assertEqual(report['pairs'],report['individual']*(report['individual']-1)//2)
        self.assertEqual(sum(report['outcomes'].values()),report['pairs'])
        self.assertEqual(set(report['outcomes']),{'retained','compete','enabled'})
        self.assertGreaterEqual(report['cards'],399)
        for label,example in report['examples'].items():
            self.assertNotEqual(example['first'],example['second'])
            if label=='compete':
                self.assertIsNone(example['proof'])
                continue
            used = {}
            for row in example['proof']['assignments']:
                k = row['lot']
                used[k] = used.get(k,0)+row['amount']
                self.assertLessEqual(used[k],2 if k=='added' else 1)
            if label=='enabled':
                self.assertIn('added',used)


def original(group,printing,payload='{T}: Add {R}{R}.'):
    return dict(row(group,printing),type_line='Artifact', oracle_text=payload)


class ScopedReduction(TestCase):
    def test_blind_sibling_and_parameter_change(self):
        a = original(1,1)
        self.assertEqual(inference._candidate(a),inference._candidate(dict(a,name='changed')))
        self.assertEqual(inference._candidate(a)['abilities'][0]['amount'],2)
        for payload in ('{T}: Add {C}{G}.','{T}: Add {U}.\nExtra', '{T}: Add {W}. Only at dusk.'):
            self.assertIsNone(inference._candidate(original(1,1,payload)))
        self.assertIsNone(inference._candidate(dict(a,type_line='Land — Forest')))
        self.assertIsNone(inference._candidate(dict(a,type_line='Creature')))
        self.assertEqual(inference._candidate(dict(a,type_line='Creature — Elf',
                                                    toughness='2'))['types'],['creature','elf'])

    def test_conflict_quarantine_vs_review_abstention(self):
        rows = [original(1,1),original(1,2),original(2,3),original(2,4,'{T}: Add {G}.'),
                original(3,5,'{1}, {T}: Draw a card.'),original(4,6,'{T}: Add {R} or {U}.'),
                original(5,7),original(6,7)]
        expected = dict(groups=4,classified=3,abstained=1,with_action=2,with_gaps=0,
                        quarantined=2,unlinked=0)
        for values in (rows,rows[::-1]):
            self.assertEqual(inference._reduce(io.BytesIO(as_data(values)),crosswalk(values)),expected)

    def test_fresh_signed_private_reductions(self):
        records = [original(1,1),original(1,2), original(2,3,'canary')]
        for name, inputs, action in (
                ('scryfall',{FIRST:as_data(records)},'recognize'),
                ('cr',{FIRST:sample_release(FIRST),NEXT:sample_release(NEXT)},'impact')):
            with tempfile.TemporaryDirectory() as folder:
                host = Host(folder,name,inputs)
                with patch.object(companion.pwd,'getpwuid',return_value=SimpleNamespace(pw_dir=folder)):
                    reply = companion.study(action,name)['current']
                    self.assertNotIn('canary',str(reply))
                    if name=='scryfall':
                        self.assertEqual((reply['classified'],reply['abstained']),(1,1))
                    else:
                        self.assertEqual(reply['unresolved'],reply['projections'])
                    host.ledger['revoked']=True
                    host.save()
                    with self.assertRaises(policy.Refused):
                        companion.study(action,name)

    def test_numeric_output_closed(self):
        for bad in (dict(projections=20,changed=False,unresolved=0,review=0),
                    dict(projections=20,changed=1,unresolved=2,review=0),
                    dict(projections=20,changed=1,unresolved=2,review=2,exposure=1)):
            with self.assertRaises(policy.Refused):
                inference._validate(bad,True)

    def test_whole_group_capacity_preflight_not_admission(self):
        from release_intelligence.batches import _preview
        rows = [original(k,k) for k in range(1,202)]
        rows.extend(original(202,i) for i in range(202,228))
        for batch in (rows,rows[::-1]):
            plan = _preview(crosswalk(batch),NEXT,'a'*64)
            self.assertEqual(plan,dict(whole_groups=201,oversize=1,batches=9,
                                       first_eight_groups=200,first_eight_printings=200,
                                       deferred_groups=1))
            self.assertNotIn('admitted',plan)
