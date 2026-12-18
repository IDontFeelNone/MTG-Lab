"""Closed family questions and independent, path-only transition checks."""
from copy import copy

from card_rules_pilot import contract
from ..state_mana import model as m
from ..transitions import engine, schema, search, state

VERSION = 'mechanical-families-v1'
MAX_HORIZON = 16
MAX_STAGES = 8
FRESH = ('fresh_event', 'fresh_action', 'fresh_resolution')


def step(d, before, number, decision, audit):
    """Follow a claim, never an optimization or a previously supplied state."""
    m.require(type(decision) is dict and not before['terminal'], 'INVALID_PATH')
    try:
        out = next(engine.edges(d, before, number, audit, decision), None)
        m.require(out is not None, 'INVALID_PATH')
        actual, after, tx = out
        contract.exact(decision, actual)
        return after, tx.events
    except (KeyError, TypeError, AttributeError, IndexError, state.Blocked,
            contract.PilotError, search.Stop) as exc:
        raise m.Invalid('INVALID_PATH') from exc


def stage_domain(d, spec):
    """Use the original goal grammar, with fresh occurrences as extra conjuncts."""
    m.fields(spec, (), ('required', 'resolved', 'events', 'times', 'mana', 'condition',
                        'terminal', 'settled', 'life_min', 'protect', *FRESH))
    obj = {k: v for k, v in spec.items() if k not in FRESH}
    obj.setdefault('required', [])
    obj.update(budget=d.obj['budget'], depth=d.obj['depth'])
    for field, allowed in zip(FRESH, (schema.EVENTS, d.actions, d.labels)):
        if field in spec:
            m.require(type(spec[field]) is str and spec[field] in allowed, 'INVALID_OCCURRENCE')
    # A fresh observation implies its cumulative occurrence. It also makes
    # an otherwise empty objective a valid V1 goal.
    for field, key in zip(FRESH, ('events', 'required', 'resolved')):
        if field in spec:
            values = obj.get(key, [])
            m.require(type(values) is list, 'INVALID_STAGE')
            if spec[field] not in values:
                obj[key] = values + [spec[field]]
    schema.Domain(dict(d.q, objective=obj))
    current = copy(d)
    current.obj = dict(obj, protect=sorted(set(obj.get('protect', [])) |
                                            set(d.obj.get('protect', []))),
                       reserve=d.obj.get('reserve', {}))
    return current


def label(before, decision):
    return decision['action'] if 'action' in decision else before['stack'][-1]['action']


class Question:
    """One immutable request. Explicit stages consume at least one new edge each."""

    def __init__(self, raw):
        self.request = q = m.own(raw)
        m.fields(q, ('version', 'root'), ('horizon', 'prefix', 'stages'))
        m.require(q['version'] == VERSION, 'UNSUPPORTED_VERSION')
        self.id = contract.identity(VERSION, q, 'input_id')
        self.base = d = search.domain(q['root'])
        self.limit = q.get('horizon', d.obj['depth'])
        schema.number(self.limit, 1, MAX_HORIZON)
        self.specs = q.get('stages', [])
        self.explicit = 'stages' in q
        if self.explicit:
            m.require(type(self.specs) is list and 1 <= len(self.specs) <= MAX_STAGES,
                      'STAGE_LIMIT')
        self.domains = [stage_domain(d, s) for s in self.specs] or [d]
        self.origin = state.initial(d)
        self.start = self.origin
        self.prefix = []
        self.history = []
        if 'prefix' in q:
            p = q['prefix']
            m.fields(p, ('expected_id', 'through', 'plan'), ('source',))
            m.require(self.explicit and type(p['plan']) is dict and
                      type(p['expected_id']) is str and p['expected_id'] == p['plan'].get('id'),
                      'INVALID_PREFIX')
            # Verify the entire original first-hit plan, including any discarded tail.
            if 'source' in p:
                # A prior family may itself span more than ten transitions.
                # Reject nested attestations, and derive the original binding
                # from the same V1 root. Replay the complete path, even when
                # only an intermediate boundary is requested.
                m.fields(p['source'], (), ('horizon', 'stages'))
                prior = Question(dict(version=VERSION, root=q['root'], **p['source']))
                old, trace = reconstruct(prior, p['plan'].get('decisions'))
                m.require(contract.canonical(old) == contract.canonical(p['plan']), 'INVALID_PREFIX')
                schema.number(p['through'], 1, min(self.limit, len(trace)))
                self.prefix = old['decisions'][:p['through']]
                self.history = trace[:p['through']]
                self.start = self.history[-1][0]
                return
            search.verify(q['root'], p['plan'])
            schema.number(p['through'], 1, min(self.limit, len(p['plan']['decisions'])))
            self.prefix = p['plan']['decisions'][:p['through']]
            audit = search.Run(audit=True)
            for i, decision in enumerate(self.prefix, 1):
                self.start, events = step(d, self.start, i, decision, audit)
                self.history.append((self.start, events))

    def advance(self, index, before, decision, after, events):
        if self.explicit:
            spec = self.specs[index]
            if ('fresh_action' in spec and spec['fresh_action'] not in
                    (decision.get('action'), decision.get('during', {}).get('action'))):
                return index
            if 'fresh_resolution' in spec and ('resolve' not in decision or
                                               label(before, decision) != spec['fresh_resolution']):
                return index
            if ('fresh_event' in spec and
                    all(x['type'] != spec['fresh_event'] for x in events)):
                return index
        return index + int(search.goal(self.domains[index], after))

    def initial_index(self):
        return int(not self.explicit and search.goal(self.base, self.origin))


def score(q, s, depth):
    terms = dict(actions=sum(s['counts'].values()), steps=depth, spent=s['spent'],
                 max_remaining=-sum(state.balances(s).values()))
    return [terms[k] for k in q.base.obj.get('rank', [])]


def reconstruct(q, decisions):
    """Rebuild every boundary in the requested history, including its original prefix."""
    m.require(type(decisions) is list and len(q.prefix) <= len(decisions) <= q.limit
              and contract.canonical(decisions[:len(q.prefix)]) == contract.canonical(q.prefix)
              and search.reserved(q.base, q.origin), 'INVALID_PATH')
    try:
        return _follow(q, decisions)
    except (state.Blocked, search.Stop) as exc:
        raise m.Invalid('INVALID_PATH') from exc


def _follow(q, decisions):
    s = q.start
    index = q.initial_index()
    history = list(q.history)
    reached = [0] if index else []
    audit = search.Run(audit=True)
    for n in range(len(q.prefix), len(decisions)):
        m.require(index < len(q.domains), 'AFTER_FIRST_HIT')
        decision = decisions[n]
        after, events = step(q.domains[index], s, n+1, decision, audit)
        nxt = q.advance(index, s, decision, after, events)
        if nxt != index:
            reached.append(n+1)
        index, s = nxt, after
        history.append((s, events))
    m.require(index == len(q.domains), 'INCOMPLETE_PATH')
    order = []
    for row in decisions:
        if 'during' in row:
            order.append(row['during']['action'])
        if 'action' in row:
            order.append(row['action'])
    plan = dict(input_id=q.id, decisions=decisions, order=order, final=s,
                score=score(q, s, len(decisions)), reached=reached)
    return contract.seal('mechanical-family-path-v1', plan, 'id'), history
