"""Translate one decision vector to payments and state-dependent prerequisites."""
from ..candidate_mana_costs import _prefix
from ..mana_qualification.evaluation import _lower
from ..procedures import allocation, costs, population, sequence
from ..state_mana import model as m
from . import funding


class Projection:
    """A private branch. No shared mutable state, no session transitions."""

    def __init__(self, domain, candidate):
        self.domain = domain
        self.choice = candidate
        q = domain.q
        self.state = m.own(q['state'])
        self.objects = {o['id']: o for o in self.state['objects']}
        self.checks, self.tapped, self.departed = [], [], []
        self.production, self.terms, self.timing = {}, {}, {}
        self.demands, self.pending, self.unsupported = [], [], []
        self.lots = [dict(lot, after=-1) for lot in q['pool']]
        self.preserve = domain.objective['preserve']
        self.lower, self.possible = [], []
        for lot in self.lots:
            keep = self.preserve.get(lot['id'], 0)
            if keep > lot['amount']:
                self.fact(lot['id'], 'reserve', 'NO')
            keep = min(keep, lot['amount'])
            spendable = dict(lot, amount=lot['amount'] - keep)
            self.lower.append(spendable)
            self.possible.append(spendable)
            if keep:
                # Count the reserve toward the live ceiling but never credit
                # it to a source charge. The proposal follows all sources.
                self.lower.append(dict(lot, amount=keep, uses=candidate['goals']))

    def fact(self, action, field, status):
        self.checks.append(dict(action=action, field=field, status=status))

    def tap(self, item):
        if item['object'] in self.domain.objective.get('protect', []):
            self.fact(item['id'], 'protected_tap', 'NO')
        sequence._tap(self.checks, item, self.objects, self.domain.q['actor'])
        self.tapped.append(item['object'])

    def source(self, item):
        name = item['id']
        variables = self.domain.q['variables']
        if 'when' in item:
            self.terms[name] = sequence._terms(dict(id=name, condition=item['when']),
                                               self.state, variables, self.checks)
        result = population.evaluate(item['definition'], self.state,
                                     self.choice['bindings'][name], variables)
        row, = result['alternatives']
        self.production[name] = row
        if not row['resolved']:
            self.pending.append('PRODUCTION_' + name)
        if name in self.domain.timing:
            _, report = self.domain.timing[name]
            self.timing[name] = report
            self.fact(name, 'payment_exception', {
                'PAYMENT_TIMING_EXCEPTION_APPLIES': 'YES', 'NEEDS_FACTS': 'UNKNOWN'
            }.get(report['decision'], 'NO'))
            current = report['input']['state']['current_mana_output']
            positive = any(_lower(c['trace']) for c in row['components'])
            if current != 'UNKNOWN' and (positive or row['resolved']):
                m.require(positive == (current == 'NONZERO'), 'OUTPUT_DECLARATION_MISMATCH')
        else:
            self.fact(name, 'priority', self.domain.q['window']['priority'])
        prefix = _prefix(item['definition']['cost'])
        index = len(self.demands)
        self.demands.append(dict(id=name, cost=dict(generic=int(prefix['digits']) if prefix else 0)))
        for c in row['components']:
            lot = dict(id=name + ':' + c['id'], kind=c['kind'], amount=_lower(c['trace']),
                       after=index, uses=item['uses'])
            self.lower.append(lot)
            if c['quantity'] is not None:
                self.lots.append(lot)
                self.possible.append(lot)
            else:
                self.possible.append(dict(lot, amount=m.MAX_QUANTITY))
        allocation._check_subtotals(self.lower, self.demands)
        self.tap(item)

    def announce(self, goal, index):
        name = goal['id']
        if name in self.choice['targets']:
            extra = self.domain.additional(name, self.choice['targets'][name])
            goal = dict(goal, targets=goal.get('targets', []) + extra)
        for key, value in self.domain.q['window'].items():
            if key == 'priority' or goal['speed'] == 'main':
                self.fact(name, key, 'NO' if index and key == 'empty_stack' else value)
        if any(t['object'] not in self.objects for t in goal.get('targets', [])):
            self.fact(name, 'target_departed', 'NO')
        else:
            sequence._targets(goal, self.objects, self.checks)
        self.terms[name] = sequence._terms(goal, self.state, self.domain.q['variables'], self.checks)

    def commit_goal(self, goal):
        name, key = goal['id'], goal['object']
        if key not in self.objects:
            self.fact(name, 'origin_departed', 'NO')
            return
        if goal['kind'] == 'cast':
            card = self.objects.pop(key)
            sequence._facts(self.checks, name, card, dict(zone='hand', owner=self.domain.q['actor']))
            tokens = card.get('mana_cost')
            self.departed.append(key)
            self.state['objects'].remove(card)
        else:
            self.tap(goal)
            tokens = goal['cost']
        mode, = costs.options(tokens, self.choice['modes'][name], self.domain.q['variables'],
                              self.terms[name]['surcharge'])
        self.demands.append(dict(id=name, cost=mode['known']))
        self.pending.extend(name + ':' + reason for reason in mode['pending'])
        self.unsupported.extend(name + ':' + reason for reason in mode['unsupported'])

    def project(self):
        first = False
        goals = [self.domain.goals[g] for g in self.choice['goals']]
        for name in self.choice['order']:
            if name in self.domain.timing and not first:
                # Lock the first goal's targets and price before payment taps.
                self.announce(goals[0], 0)
                first = True
            self.source(self.domain.sources[name])
        for index, goal in enumerate(goals):
            if index or not first:
                self.announce(goal, index)
            self.commit_goal(goal)

    def decision(self):
        def reasons(flag):
            return [c['action'] + ':' + c['field'] for c in self.checks if c['status'] == flag]

        if reasons('NO'):
            return 'INFEASIBLE', reasons('NO')
        if self.unsupported:
            return 'UNSUPPORTED', self.unsupported
        unknown = reasons('UNKNOWN') + self.pending
        if unknown:
            # This upper relaxation gives every missing component its own
            # full cap, even if mutually inconsistent, and charges only known
            # cost minima. A remaining shortage rules out every resolution.
            # Success here can never create a witness.
            _, _, _, failed = allocation._flow(self.possible, self.demands)
            if not failed:
                return 'UNRESOLVED', unknown
            plan = dict(feasible=False, failed=failed)
        else:
            plan = funding.solve(self.lots, self.demands, self.preserve)
        if not plan['feasible']:
            return 'INFEASIBLE', ['UNFUNDED:' + r['action'] + ':' + r['requirement']
                                  for r in plan['failed']]
        return 'FEASIBLE', self.witness(plan)

    def witness(self, plan):
        steps = funding.check(self.lots, self.demands, self.preserve, plan)
        spent = sum(a['amount'] for a in plan['assignments'])
        remaining = sum(plan['remaining'].values())
        measures = dict(activations=len(self.choice['order']), spent=spent, max_remaining=-remaining)
        return dict(self.choice, allocation=plan, steps=steps, demands=self.demands,
                    released=[lot for lot in self.lots if lot['after'] >= 0],
                    tapped=self.tapped, departed=self.departed, spent=spent, remaining=remaining,
                    score=[measures[key] for key in self.domain.objective['rank']])
