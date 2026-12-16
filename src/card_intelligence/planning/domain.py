"""Closed, finite decision space. No equivalence assumptions about states."""
from collections import Counter
from itertools import combinations, permutations, product
from card_rules_pilot import contract

from ..mana_qualification import model
from ..procedures import costs, population, sequence
from ..state_mana import model as m

VERSION = 'mechanical-planning-v1'
RANK = ('activations', 'spent', 'max_remaining')
MAX_CANDIDATES = 1024


def _subset(items, allowed):
    m.require(type(items) is list and all(type(i) is str and i in allowed for i in items)
              and len(items) == len(set(items)), 'INVALID_SELECTION')


def _condition(p):
    # Validate even an optional, unreachable gate, without executing its branches.
    one = dict(op='constant', value=1)
    gate = dict(op='if', condition=p['condition'], then=one,
                otherwise=dict(op='constant', value=0)) if 'condition' in p else one
    population.validate(sequence._query(
        [('gate', gate), ('extra', p.get('surcharge', dict(op='constant', value=0)))],
        p.get('policies', {})), {})


class Domain:
    """Own a normalized request and its state-independent branch domains."""

    def __init__(self, request):
        q = self.q = m.own(request)
        m.fields(q, ('version', 'actor', 'state', 'pool', 'variables', 'window',
                     'sources', 'goals', 'objective'))
        m.require(q['version'] == VERSION, 'UNSUPPORTED_PLANNING_VERSION')
        self.input_id = contract.identity(VERSION, q, "input_id")
        sources, goals = q['sources'], q['goals']
        m.require(type(sources) is list and len(sources) <= 6 and type(goals) is list
                  and 1 <= len(goals) <= 3 and type(q['pool']) is list
                  and len(q['pool']) <= 24, 'PLANNING_DOMAIN')
        for s in sources:
            m.fields(s, ('id', 'object', 'definition', 'uses', 'bindings', 'timing'), ('when',))
        for g in goals:
            m.require(type(g) is dict and 'id' in g and 'object' in g, 'INVALID_GOAL')
        for a in sources + goals:
            model.name(a['id'])
            m.check_value('id', a['object'])
        ids = {a['id'] for a in sources + goals}
        m.require(len(ids) == len(sources) + len(goals), 'DUPLICATE_ACTION')
        for lot in q['pool']:
            m.fields(lot, ('id', 'kind', 'amount', 'uses'))
            _subset(lot['uses'], ids)
        # Procedure routes are order-specific. Validate the full static route
        # graph above and keep it intact for actual release-time matching.
        self.modes = {}
        for g in goals:
            sequence._validate(dict(version=sequence.VERSION, actor=q['actor'], state=q['state'],
                                    variables=q['variables'], window=q['window'], sources=[],
                                    proposal=g, pool=[dict(x, uses=[]) for x in q['pool']]))
        objects = {o['id']: o for o in q['state']['objects']}
        m.require(all(a['object'] in objects for a in sources + goals), 'MISSING_OBJECT')
        for g in goals:
            sequence._targets(g, objects, [])
            _condition(g)
            symbols = (g['cost'] if g['kind'] == 'activate'
                       else objects[g['object']].get('mana_cost'))
            # Hybrid domains depend on spelling only. Calculate the actual
            # price later, including variables and the state-specific surcharge.
            self.modes[g['id']] = [mode['modes'] for mode in costs.options(
                symbols, g.get('modes', {}), {}, dict(value=0))]
        self.sources = {s['id']: s for s in sources}
        self.goals = {g['id']: g for g in goals}
        self.timing = {}
        slots = set()
        for s in sources:
            label = s['id']
            _subset(s['uses'], ids - {label})
            d = population.validate(s['definition'], s['bindings'])
            s['definition'] = d
            slots.update(label + ':' + k for k in d['choices'])
            if 'when' in s:
                _condition(dict(condition=s['when']))
            if s['timing'] is not None:
                m.fields(s['timing'], ('state', 'characteristics'))
                state = s['timing']['state']
                m.require(type(state) is dict, 'INVALID_TIMING')
                kind = ('activate' if state.get('mana_payment_request') ==
                        'ABILITY_ACTIVATION_MANA_PAYMENT' else 'cast')
                self.timing[label] = kind, sequence._timing(s, kind)
        obj = self.objective = q['objective']
        m.fields(obj, ('mandatory', 'preserve', 'rank', 'budget'),
                 ('requires', 'shared', 'protect', 'goal_order', 'select'))
        _subset(obj['mandatory'], self.sources)
        _subset(obj.get('protect', []), objects)
        _subset(obj['rank'], RANK)
        m.require(obj.get('goal_order', 'given') in ('given', 'any'), 'INVALID_GOAL_ORDER')
        m.require(type(obj['budget']) is int and 1 <= obj['budget'] <= MAX_CANDIDATES,
                  'SEARCH_BUDGET')
        pool = {lot['id']: lot for lot in q['pool']}
        keep = obj['preserve']
        m.require(type(keep) is dict and keep.keys() <= pool.keys()
                  and all(type(n) is int and 1 <= n <= m.MAX_QUANTITY for n in keep.values()),
                  'INVALID_RESERVE')
        self.requires = obj.get('requires', {})
        m.require(type(self.requires) is dict and self.requires.keys() <= self.sources.keys(),
                  'INVALID_PREREQUISITE')
        for key, values in self.requires.items():
            _subset(values, self.sources.keys() - {key})
        self.groups = {}
        links = obj.get('shared', [])
        m.require(type(links) is list, 'INVALID_LINK')
        for group in links:
            _subset(group, slots - self.groups.keys())
            m.require(len(group) > 1, 'INVALID_LINK')
            self.groups.update(dict.fromkeys(group, min(group)))
        self.pruned = Counter()
        # Additional unordered distinct targets are selected only from
        # explicitly authorized pools. Eligibility depends on earlier taps.
        self.select = obj.get('select', {})
        m.require(type(self.select) is dict and self.select.keys() <= self.goals.keys(),
                  'INVALID_TARGET_POOL')
        for key, spec in self.select.items():
            m.fields(spec, ('count', 'candidates', 'zone', 'where'))
            fixed = self.goals[key].get('targets', [])
            _subset(spec['candidates'], objects.keys() - {t['object'] for t in fixed})
            m.require(type(spec['count']) is int and 1 <= spec['count'] <= 2
                      and spec['count'] <= len(spec['candidates']) <= 8
                      and len(fixed) + spec['count'] <= 8, 'INVALID_TARGET_POOL')
            sequence._targets(dict(id=key, targets=self.additional(key, spec['candidates'])),
                              objects, [])

    def additional(self, key, chosen):
        spec = self.select[key]
        return [dict(object=o, zone=spec['zone'], where=spec['where']) for o in chosen]

    def _exclude(self, order, goals):
        seen = set()
        window = False
        for name in order:
            if not seen.issuperset(self.requires.get(name, [])):
                return 'MISSING_EARLIER_ACTION'
            if name in self.timing:
                if self.timing[name][0] != self.goals[goals[0]]['kind']:
                    return 'PAYMENT_CONTEXT_MISMATCH'
                window = True
            elif window:
                return 'PROCEDURE_ORDER'
            seen.add(name)

    def _bindings(self, order):
        slots, groups = {}, {}
        for name in order:
            s = self.sources[name]
            for key, colors in sorted(s['definition']['choices'].items()):
                slot = name + ':' + key
                group = self.groups.get(slot, slot)
                slots[name, key] = group
                domain = [s['bindings'][key]] if key in s['bindings'] else colors
                groups[group] = [color for color in groups.get(group, domain) if color in domain]
        for selected in product(*groups.values()):
            lookup = dict(zip(groups, selected))
            bindings = {name: {} for name in order}
            for (name, key), group in slots.items():
                bindings[name][key] = lookup[group]
            yield bindings

    def candidates(self):
        """One row per order, active color assignment and hybrid mode vector."""
        mandatory = set(self.objective['mandatory'])
        goals = tuple(self.goals)
        options = (list(permutations(sorted(goals))) if self.objective.get('goal_order') == 'any'
                   else [goals])
        selections = [list(combinations(sorted(spec['candidates']), spec['count']))
                      for _, spec in sorted(self.select.items())]
        for count in range(len(self.sources) + 1):
            for order in permutations(sorted(self.sources), count):
                if not mandatory.issubset(order):
                    self.pruned['MANDATORY'] += len(options)
                    continue
                for targets in options:
                    reason = self._exclude(order, targets)
                    if reason:
                        self.pruned[reason] += 1
                        continue
                    active = False
                    for bindings in self._bindings(order):
                        active = True
                        for modes in product(*(self.modes[n] for n in targets)):
                            for picks in product(*selections):
                                chosen = dict(zip(sorted(self.select), map(list, picks)))
                                yield dict(order=list(order), goals=list(targets), bindings=bindings,
                                           modes=dict(zip(targets, modes)), targets=chosen)
                    if not active:
                        self.pruned['INCOMPATIBLE_SHARED_CHOICES'] += 1
