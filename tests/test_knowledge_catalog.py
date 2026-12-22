import json
import os
from pathlib import Path
import subprocess
import sys
from unittest import TestCase
from research_knowledge import applicability as a


class Applicability(TestCase):
    def test_scope(self):
        lots=[dict(id='green',kind='G',amount=1,after=-1,uses=['mana'])]
        self.assertEqual(a.evaluate('{1}',lots)[0],'short')
        lots[0]['uses']=[]
        for cost,status in [('{W/G}','unsupported'),('{G/W}','funded'),('{1}','funded'),('{C}','short'),('{G}{G}','short'),
                            ('{X}','context'),('','missing'),('{?}','unsupported')]:
            self.assertEqual(a.evaluate(cost,lots)[0],status)

    def test_actual_catalog_and_replayed_payment(self):
        # V3 separates installed source support files from the live writer
        # tree. Run the actual public CLI against each worker's own checkout.
        root=Path(__file__).resolve().parents[1]
        state=json.loads((root/'data/canonical/state.json').read_bytes())
        r=json.loads(subprocess.check_output(
            [sys.executable,'-B','-m','research_knowledge','screen'],
            cwd=root,env=dict(os.environ,PYTHONPATH='src'), timeout=240))
        # The native query unions the typed game tree with the writer delta.
        typed=root/'data/canonical/games/magic'
        for kind in ('card','printing'):
            keys={p.parent.name for p in typed.glob(f'{kind}s/*/{kind}.json')}
            self.assertEqual(r['after'][kind+'s'],len(keys.union(state[kind])))
        before,after=r['before'],r['after']
        self.assertEqual(before['snapshot'],after['snapshot'])
        self.assertGreaterEqual(after['screened'],250)
        self.assertGreater(after['outcomes']['funded'],before['outcomes']['funded'])
        self.assertEqual(after['cards'],sum(after['outcomes'].values()))
        self.assertEqual(after['screened'],after['outcomes']['funded']+after['outcomes']['short'])
        self.assertNotEqual(after['census_id'],before['census_id'])
        if after['cards']==399:
            self.assertEqual((before['outcomes']['funded'],after['outcomes']['funded'],
                              after['screened'],after['distinct_names']),(11,63,325,398))
