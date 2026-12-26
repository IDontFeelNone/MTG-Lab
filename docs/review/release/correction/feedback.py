"""Same authored evidence on both commits. No live input and no name inference."""
from collections import Counter
import io
import json
from time import monotonic
from release_intelligence import inference, search
from test_release_companion import crosswalk
from test_knowledge_population import as_data, row

# These are functional exercises, not transcriptions or current Card claims.
panel = [
    ('fixed','Artifact','{T}: Add {C}{C}.'),
    ('paid','Artifact','{2}, {T}: Draw a card.'),
    ('conversion','Artifact','Sacrifice a creature: Add {C}{C}.'),
    ('conversion','Artifact','Sacrifice an artifact: Add {R}.'),
    ('recursion','Creature','Undying'),
    ('recursion','Creature','Persist'),
    ('death','Enchantment','Whenever a creature you control dies, draw a card.'),
    ('death','Enchantment','Whenever a creature an opponent controls dies, you gain 1 life.'),
    ('conversion','Enchantment','sacrifice a creature: deal 1 to any target'),
    ('creation','Artifact','{T}: Create a Food token.'),
    ('creation','Artifact','{T}: Create a Clue token.'),
    ('life','Enchantment','Whenever you gain life, draw a card.'),
    ('life','Creature','Whenever you gain life, put a +1/+1 counter on this creature.'),
    ('incomplete','Creature','Undying\nUnknown.'),
    ('timing','Artifact','{T}: Draw a card. Activate only as a sorcery.'),
    ('invalid','Artifact — Creature','{T}: Add {W}.'),
    ('invalid','Land — island','{T}: Add {U}.'),
]


def measure():
    rows = [dict(row(i,i),type_line=t,oracle_text=s,**({'toughness':'2'} if t=='Creature' else {}))
            for i,(_,t,s) in enumerate(panel,1)]
    def screen():
        return io.BytesIO(as_data(rows)), crosswalk(rows)
    start = monotonic()
    stats = inference._reduce(*screen())
    decisions = [inference._candidate(r) for r in rows]
    result = dict(summary=stats, seconds=round(monotonic()-start,4),
                  bindings=[i for i,d in enumerate(decisions,1) if d],
                  abilities=sum(len(d['abilities']) for d in decisions if d),
                  families=Counter(label for (label,_,_),d in zip(panel,decisions) if d))
    if hasattr(inference,'_assess'):
        # Two controlled removals. No path, sacrifice or trigger order supplied.
        pop, gaps = inference._assess(*screen(), release='feedback')
        result['remaining'] = Counter(gaps.values())
        cards = [f"scryfall.oracle.{r['oracle_id']}" for r in rows]
        questions = {}
        for remove in (None, 5, 7):
            objects = [dict(id=f'o{n}',card=cards[n-1]) for n in (3,5,7) if n!=remove]
            tests = [dict(field=f,player='A',value=v) for f,v in [('pool',2),('drawn',1)]]
            q = dict(state=dict(objects=objects),depth=7,budget=600,
                     goals=dict(both=dict(tests=tests,settled=True)))
            answer = search.compare(q,population=pop)
            search.replay(q,answer,answer['report_id'],population=pop)
            assert answer['jointly'] == (remove is None) and answer['complete']
            questions[str(remove)] = dict(jointly=answer['jointly'],work=answer['metrics']['work'])
        result['conversion_draw'] = questions
        limited,_ = inference._assess(*screen(),release='feedback',previous=pop,unavailable=['convert-creature'])
        restored,_ = inference._assess(*screen(),release='feedback',previous=limited,unavailable=[])
        assert restored.check()==pop.check()
        result['restored_converters'] = len(restored.delta(limited)['gained'])
    return result


if __name__=='__main__':
    print(json.dumps(measure(),sort_keys=True))
