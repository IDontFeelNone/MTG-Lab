from unittest import TestCase
from research_knowledge import applicability as a, discovery, examples


class Applicability(TestCase):
    def test_scope(self):
        lots=[dict(id='green',kind='G',amount=1,after=-1,uses=['mana'])]
        self.assertEqual(a.evaluate('{1}',lots)[0],'short')
        lots[0]['uses']=[]
        for cost,status in [('{W/G}','unsupported'),('{G/W}','funded'),('{1}','funded'),('{C}','short'),('{G}{G}','short'),
                            ('{X}','context'),('','missing'),('{?}','unsupported')]:
            self.assertEqual(a.evaluate(cost,lots)[0],status)

    def test_actual_catalog_and_replayed_payment(self):
        q=examples.sample('coffers')
        q['state']['sink']=0
        del q['goals']['spend']
        report=discovery.compare(q)
        r=a.after(q,report,report['report_id'],'tap')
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
