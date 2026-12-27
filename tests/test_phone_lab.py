"""Device boundary tests exercise the installed native modules with authored inputs."""
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from card_intelligence.state_mana.model import Invalid
from release_intelligence import search
from release_intelligence.population import Population

HERE = Path(__file__).resolve().parents[1]/'mobile'


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE/(name+'.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


lab = load('bridge')


class Phone(unittest.TestCase):
    def test_original_evidence_in_isolation(self):
        with patch.dict(sys.modules, example_scope=load('example_scope')):
            files = load('study_files')
        samples = HERE/'samples'
        before, after = [(samples/(name+'.txt')).read_bytes() for name in ('earlier','later')]
        result = files.inspect(before,after)
        self.assertGreater(result['subjects_reviewed'],0)
        self.assertFalse(result['structure']['semantic_acceptance'])
        with patch.object(files.document,'_parse',side_effect=AssertionError), self.assertRaises(Invalid):
            files.inspect(before+b' ')
        study = files.inspect((samples/'observations.json').read_bytes())
        self.assertEqual((study['census']['supported_groups'],study['research']['classified'],
                          study['research']['enabled_draw']), (3,2,1))
        self.assertEqual(study['census']['admitted'],0)

    def test_conditional_extension_and_reassessment(self):
        notes = [dict(name='Windup', type='Artifact', lines='{T}: Investigate.'),
                 dict(name='Glass', type='Creature', toughness='1',
                      lines='When this creature dies, investigate.'),
                 dict(name='Counterfeit', type='Artifact', lines='{T}: Investigate.\nUnknown')]
        base = dict(notes=notes,investigate=False)
        expanded = dict(notes=notes)
        revision = lab._handle(dict(op='revise', previous=base, library=expanded))
        self.assertEqual(revision['delta']['gained'],['Glass','Windup'])
        self.assertEqual(revision['delta']['gained_abilities'],2)
        self.assertIn('Counterfeit',revision['rejected'])
        self.assertGreater(revision['delta']['new_leads'], revision['delta']['old_leads'])
        for leaf in ('701','111.7','121.1'):
            partial = lab._handle(dict(op='revise',previous=expanded,library=dict(expanded,changes=[leaf])))
            self.assertTrue({'Glass','Windup'} <= set(partial['delta']['lost']))

    def test_payment_and_replay(self):
        q = dict(state=dict(objects=[dict(id='x',card='Blood Pet'),
                                     dict(id='y',card="Ashnod's Altar")]),depth=2,budget=200,
                 goals={k: dict(tests=[dict(field='pool',kind=k,value=n,player='A')])
                        for k,n in [('B',1),('C',2)]})
        reply = lab._handle(dict(library={},op='compare',query=q))
        r = reply['report']
        self.assertTrue(r['separately'])
        self.assertFalse(r['jointly'])
        p = Population(**lab._spec({})[0])
        self.assertEqual(search.verify(q,r['witness'],population=p),r['final'])
        self.assertEqual(lab._handle(dict(library={},op='replay',query=q,report=r)),reply)
        damaged = dict(r, jointly=True)
        self.assertIn('error',json.loads(lab.call(json.dumps(dict(library={},op='replay',
                                                                  query=q,report=damaged)))))

    def test_exclusions_cannot_be_bypassed(self):
        for params in (dict(changes=['605.1a']), dict(unavailable=['fixed-production'])):
            with self.assertRaises(Invalid):
                lab._handle(dict(op='historical',library=params))
        self.assertIn('error',json.loads(lab.call('{"op":"inventory","library":{},"library":{}}')))
        unknown = lab._handle(dict(op='compare',library={},query=dict(
            state=dict(objects=[dict(id='tower',card='Command Tower')]), depth=1,budget=1,
            goals=dict(mana=dict(tests=[dict(field='pool',player='A',value=1)])))))
        self.assertIsNone(unknown['report']['jointly'])
        self.assertFalse(unknown['report']['complete'])

    def test_blind_persist_and_alternative_value(self):
        note = dict(name='Putrid Goblin', type='Creature', toughness='2', lines='Persist')
        q = dict(state=dict(objects=[dict(id='x',card="Ashnod's Altar"),
                                     dict(id='y',card=note['name'])]), depth=5,budget=600,
                 goals=dict(yielding=dict(settled=True,tests=[dict(field='pool',kind='C',
                                                   player='A',value=4,compare='ge')]),
                            keep=dict(settled=True,tests=[dict(field='zone',object='y',
                                                                 value='battlefield')])))
        msg = dict(library=dict(notes=[note]),op='compare',query=q)
        result = lab._handle(msg)
        r = result['report']
        self.assertTrue(r['complete'] and r['separately'])
        self.assertFalse(r['jointly'])
        self.assertEqual(lab._handle(dict(msg,op='replay',report=r)),result)
        thin = lab._handle(dict(msg,library=dict(notes=[dict(note,toughness='1')])))['report']
        self.assertTrue(thin['complete'])
        self.assertFalse(thin['separately'])
        self.assertFalse(thin['jointly'])

    def test_blind_material_siblings_and_target_controls(self):
        def projection(text, label='Goblin Sharpshooter'):
            return lab._project(dict(name=label,type='Creature',toughness='1',lines=text),True)[0]
        line = '{T}: Deal 1 damage to any target.'
        expected = ['tap: deal 1 to target any']
        self.assertEqual(projection(line)['abilities'],expected)
        self.assertEqual(projection(line,'Treasure')['abilities'],expected)
        self.assertEqual(projection('{2}, {T}: Deal 1 damage to target creature.')['abilities'],
                         ['pay 2, tap: deal 1 to target creature'])
        self.assertIsNone(projection('{T}: Deal 1 damage to target creature with flying.'))
        self.assertIsNone(projection(line+'\nThis creature does not untap in your untap step.'
                                     +'\nWhenever a creature dies, untap this creature.'))
        self.assertIsNone(projection('Persist only while you control a black creature.',
                                     'Wingrattle Scarecrow'))
