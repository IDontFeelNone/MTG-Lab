"""Public demonstrations only. No user material, files or network."""
import json
import sys
from . import evidence, insights, population, search


def demo(key):
    if key=='retained':
        from .retained import study
        return study()
    if key=='inventory':
        pop = population.Population()
        return dict(pop.report(), priorities=insights.priorities(pop))
    if key=='feedback':
        return insights.feedback()
    if key=='study':
        return population.study()
    if key=='pairs':
        return evidence.research(('U','B'))
    if key not in ('return','coffers','port','tokens','clue','kitchen','payoff','draw'):
        raise SystemExit('Choose retained, inventory, feedback, study, pairs, return, coffers, port, tokens, '
                         'clue, kitchen, payoff or draw')
    request = insights.example(key)
    report = search.compare(request)
    search.replay(request,report,report['report_id'])
    return dict(request=request, report=report, replay=True)


if __name__=='__main__':
    print(json.dumps(demo(sys.argv[1] if len(sys.argv)==2 else ''),indent=2,sort_keys=True))
