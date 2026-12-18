"""Fresh public computations. Serialized graphs cannot authorize their own reuse."""
import hashlib
from pathlib import Path

from card_rules_pilot import contract
from ..state_mana import model as m
from ..transitions import reports as prior
from . import domain, graph, analysis

_MODULES = ('__init__', '__main__', 'analysis', 'domain', 'graph', 'reports')
_VERSION = 'mechanical-families-report-v1'


def dependency_inventory():
    files = prior.dependency_inventory()
    for name in _MODULES:
        key = 'card_intelligence/families/' + name + '.py'
        path = prior._ROOT / key
        m.require(path.resolve() == path and path.is_file() and key not in files,
                  'IMPLEMENTATION_MISMATCH')
        with path.open('rb') as f:
            raw = f.read(524289)
        m.require(len(raw) == path.stat().st_size <= 524288, 'IMPLEMENTATION_LIMIT')
        files[key] = hashlib.sha256(raw).hexdigest()
    m.require(len(files) == 407 and sum((prior._ROOT / k).stat().st_size for k in files)
              <= 8 * 1024**2, 'IMPLEMENTATION_LIMIT')
    return files


def implementation_identity():
    return contract.identity('mechanical-families-implementation-v1',
                             dict(files=dependency_inventory()), 'implementation_id')


_IMPORTED = implementation_identity()


def _report(operation, request, build):
    request = m.own(request)
    m.require(implementation_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    try:
        result = build(request)
        result.update(operation=operation, version=_VERSION, request=request,
                      implementation_id=_IMPORTED, predecessor_id=prior.implementation_identity(),
                      authority=dict(prior._AUTHORITY, legal_cast='NOT_ESTABLISHED',
                                     feasibility='CONDITIONAL_ON_DECLARATIONS'),
                      assumptions=['DECLARED_PASSES', 'RETAINED_PRIORITY', 'PERSISTENT_LOTS',
                                   'SUPPLIED_CHARACTERISTICS', 'NO_UNDECLARED_INTERFERENCE',
                                   'ORDERED_COSTS', 'DEFERRED_LISTENERS', 'FIRST_HIT'])
        record = contract.seal(_VERSION, result, 'report_id')
    except (TypeError, KeyError, IndexError, AttributeError, contract.PilotError) as exc:
        raise m.Invalid('INVALID_OR_EXCESSIVE_REPORT') from exc
    m.require(implementation_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    return m.own(record, m.REPORT_BYTES)


def evaluate(request, *, optimize=True):
    return _report('evaluate', request, lambda q: graph.compute(q, optimize))


def page(request, start=0, limit=1, *, best=False, optimize=True):
    def read(data):
        m.require(type(limit) is int and 1 <= limit <= 8 and type(best) is bool
                  and type(start) is int and start >= 0 and type(optimize) is bool, 'INVALID_PAGE')
        q = domain.Question(data)
        result = graph.Builder(q, optimize).build()
        total = result['best_count'] if best else result['found']
        m.require(total is not None and start < total, 'INVALID_INDEX')
        paths = [domain.reconstruct(q, graph.select(result, i, best))[0]
                 for i in range(start, min(total, start+limit))]
        return dict(witnesses=paths, start=start, limit=limit, best=best, optimize=optimize,
                    complete=result['complete'], stop=result['stop'], gaps=result['gaps'],
                    count=result['best_count' if best else 'count'])
    return _report('page', request, read)


def verify(request, witness):
    """One path only. No discovery, selection, counting or matching."""
    def check(data):
        plan = m.own(witness, m.REPORT_BYTES)
        m.require(type(plan) is dict and 'decisions' in plan, 'INVALID_WITNESS')
        q = domain.Question(data)
        expected, history = domain.reconstruct(q, plan['decisions'])
        m.require(contract.canonical(expected) == contract.canonical(plan), 'INVALID_WITNESS')
        return analysis.observations(q, expected, history)
    return _report('verify', request, check)


def compare(request, options, horizon, *, settled=True):
    return _report('compare', request, lambda data: analysis.compare(
        data, m.own(options), horizon, settled))


def replay(request, report, *, expected_id):
    saved = m.own(report, m.REPORT_BYTES)
    m.require(type(saved) is dict and type(expected_id) is str
              and saved.get('report_id') == expected_id, 'EXPECTED_REPORT_MISMATCH')
    op = saved.get('operation')
    if op == 'evaluate':
        fresh = evaluate(request, optimize=saved.get('optimize'))
    elif op == 'page':
        fresh = page(request, saved.get('start'), saved.get('limit'),
                     best=saved.get('best'), optimize=saved.get('optimize'))
    elif op == 'compare':
        fresh = compare(request, saved.get('options'), saved.get('horizon'),
                        settled=saved.get('settled'))
    elif op == 'verify':
        q = domain.Question(request)
        path = saved.get('trace')
        m.require(type(path) is list and all(type(x) is dict for x in path), 'INVALID_TRACE')
        plan, _ = domain.reconstruct(q, [x.get('decision') for x in path])
        fresh = verify(request, plan)
    else:
        raise m.Invalid('INVALID_OPERATION')
    m.require(fresh == saved and contract.canonical(fresh) == contract.canonical(saved),
              'STALE_REPORT')
    return fresh


def coverage_panel():
    """Keep the existing six dimensions and the new bounded panel separate."""
    folder = prior._ROOT.parent / 'tests/fixtures/mechanical_families_v1'
    cases = {k: contract.read_json(folder / (k + '.json'), limit=m.REQUEST_BYTES)
             for k in ('gate', 'delayed', 'kiln', 'coil', 'pendulum', 'pending')}
    digest = hashlib.sha256(contract.canonical(cases)).hexdigest()
    m.require(digest == '8054d8e231e5da0c1eabdfa92a31f18e71d0761327e9ab328eb04585cbd28e04',
              'PANEL_DRIFT')
    results = {}
    for name, q in cases.items():
        r = evaluate(q)
        results[name] = {key: r[key] for key in ('input_id', 'report_id', 'status', 'complete',
                                                  'count', 'depths', 'stop', 'evaluated', 'hits')}
    comparison = compare(cases['gate'], ['sail', 'sink'], 3)
    return dict(implementation_id=_IMPORTED, predecessor=prior.coverage_panel(),
                new_source_units=0, new_rule_representations=0, new_semantic_admissions=0,
                new_execution_profiles=0, global_cr_denominator=None,
                computational_questions=results, opportunity_comparison=comparison['report_id'],
                verification=['test_family_reference', 'test_family_interactions',
                              'test_family_invariance', 'test_family_evidence'])
