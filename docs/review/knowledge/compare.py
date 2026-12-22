"""Read-only independent review from either the canonical or reviewed checkout."""
import json
from importlib.util import find_spec

from private_research import lands, routes

groups = routes.catalog()
assert len(groups) == 6 and sum(len(x['subjects']) for x in groups.values()) == 9
assert lands.family()['result']['jointly'] is False
try:
    lands.family(funding='coffers-mana')
except ValueError as exc:
    assert 'OUTSIDE_FAMILY_SLICE' in str(exc)
else:
    raise AssertionError('predecessor behavior changed')
print('original family path: six groups, nine subjects, single C cannot fund both, paid input refused')

if find_spec('research_knowledge') is None:
    print('No successor installed.')
    raise SystemExit(0)

from research_knowledge import cards, discovery as d, examples
from knowledge_questions import panels

print('active', d.implementation())
print(len(cards.descriptors()), 'projections',len(cards.review_map()), 'review families')
for label, request, expected in panels():
    answer=d.compare(request)
    assert answer['complete'] and answer['jointly']==expected, label
    if expected:
        assert d.verify(request,answer['witness'])==answer['final']
    print(label,expected,answer['report_id'])
for name, joint in [('port',0),('coffers',1),('tokens',2),('return',1)]:
    q=examples.sample(name)
    result=d.compare(q)
    assert result['counts'][d.JOINT]==joint
    print(name,json.dumps({k:result[k] for k in ('report_id','counts','metrics')}))
