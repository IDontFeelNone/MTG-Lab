"""Closed declaration domains. Validate optional and unreachable definitions too."""
from ..mana_qualification import model, symbols
from ..state_mana import model as m
from ..procedures import costs, population, sequence
from ..planning.domain import _condition, _subset

VERSION = 'mechanical-transitions-v1'
EVENTS = ('tap', 'untap', 'sacrifice', 'discard', 'move', 'activate', 'produce',
          'cast', 'mana', 'spend', 'life', 'control', 'resolve')
RANK = ('actions', 'spent', 'max_remaining', 'steps')
MAX_DEPTH = 10
MAX_BUDGET = 1024


def require(ok):
    m.require(ok, 'INVALID_INTERACTION')


def number(n, minimum=0, maximum=m.MAX_QUANTITY):
    require(type(n) is int and minimum <= n <= maximum)


def _flag(spec, field):
    require(type(spec.get(field, False)) is bool)


def _names(rows, limit):
    require(type(rows) is list and len(rows) <= limit)
    for r in rows:
        require(type(r) is dict and 'id' in r)
        model.name(r['id'])
    index = {r['id']: r for r in rows}
    require(len(index) == len(rows))
    return index


class Domain:
    def __init__(self, raw):
        q = self.q = m.own(raw)
        m.fields(q, ('version', 'actor', 'state', 'pool', 'actions', 'objective'),
                 ('variables', 'window', 'passes', 'listeners', 'order', 'life', 'opponent_life'))
        m.require(q['version'] == VERSION, 'UNSUPPORTED_VERSION')
        self.actor = q['actor']
        m.check_value('id', self.actor)
        self.variables = q.setdefault('variables', {})
        model.context(q['state'], {}, self.variables)
        symbols.inventory(q['state'])
        self.objects = {o['id']: o for o in q['state']['objects']}
        for field in ('life', 'opponent_life'):
            if field in q:
                number(q[field], 1)
        self.window = q.setdefault('window', dict(priority='YES', main='YES', active='YES',
                                                  empty_stack='YES'))
        m.fields(self.window, ('priority', 'active', 'main', 'empty_stack'))
        require(all(v in ('YES', 'NO', 'UNKNOWN') for v in self.window.values()))
        require(self.window['empty_stack'] == 'YES')
        self.passes = q.setdefault('passes', 'none')
        self.order = q.setdefault('order', 'fixed')
        require(self.passes in ('none', 'both', 'unknown', 'actor_only'))
        require(self.order in ('fixed', 'choice', 'unknown'))
        self.actions = _names(q['actions'], 10)
        self.listeners = _names(q.setdefault('listeners', []), 6)
        self.labels = self.actions.keys() | self.listeners.keys()
        require(not self.actions.keys() & self.listeners.keys())
        pool = _names(q['pool'], 24)
        totals = dict.fromkeys(m.KINDS, 0)
        for x in pool.values():
            m.fields(x, ('id', 'kind', 'amount', 'uses'))
            self.lot(x)
            totals[x['kind']] += x['amount']
        m.require(max(totals.values()) <= m.MAX_QUANTITY, 'QUANTITY_LIMIT')
        self.timing, self.links = {}, set()
        for a in self.actions.values():
            self.action(a)
        for listener in self.listeners.values():
            self.listener(listener)
        self.obj = obj = q['objective']
        m.fields(obj, ('required', 'budget', 'depth'),
                 ('reserve', 'protect', 'rank', 'settled', 'condition', 'mana', 'life_min',
                  'resolved', 'times', 'events', 'terminal', 'shared'))
        slots = {a['id'] + ':' + k for a in self.actions.values() if a['kind'] == 'produce'
                 for k in a['definition']['choices']}
        self.groups = {}
        require(type(obj.get('shared', [])) is list)
        for group in obj.get('shared', []):
            _subset(group, slots - self.groups.keys())
            require(len(group) > 1)
            self.groups.update(dict.fromkeys(group, min(group)))
        _subset(obj['required'], self.actions)
        _subset(obj.get('rank', []), RANK)
        _subset(obj.get('protect', []), self.objects)
        _subset(obj.get('resolved', []), self.labels)
        _subset(obj.get('events', []), EVENTS)
        _flag(obj, 'settled')
        _flag(obj, 'terminal')
        if 'life_min' in obj:
            number(obj['life_min'])
        for field, keys in [('reserve', pool), ('mana', m.KINDS), ('times', self.actions)]:
            spec = obj.get(field, {})
            require(type(spec) is dict and spec.keys() <= set(keys))
            for value in spec.values():
                number(value, 1, MAX_DEPTH if field == 'times' else m.MAX_QUANTITY)
        require(any(obj.get(k) for k in ('required', 'times', 'events', 'resolved',
                                        'condition', 'mana', 'terminal', 'life_min')))
        if 'condition' in obj:
            _condition(obj)
        number(obj['budget'], 1, MAX_BUDGET)
        number(obj['depth'], 1, MAX_DEPTH)

    def lot(self, x):
        number(x['amount'])
        require(x['kind'] in m.KINDS)
        _subset(x.get('uses', []), self.actions)

    def ref(self, key):
        require(type(key) is str and key in self.objects)

    def effects(self, parent):
        effects = parent.get('effects', [])
        require(type(effects) is list and len(effects) <= 6)
        for op in effects:
            require(type(op) is dict)
            kind = op.get('op')
            if kind == 'mana':
                m.fields(op, ('op', 'kind', 'amount'), ('uses',))
                self.lot(op)
            elif kind == 'life':
                m.fields(op, ('op', 'delta'), ('player',))
                number(op['delta'], -m.MAX_QUANTITY)
                require(op.get('player', 'actor') in ('actor', 'opponent'))
            else:
                self.ref(op.get('object'))
                if kind == 'move':
                    m.fields(op, ('op', 'object', 'from', 'to'), ('controller', 'tapped', 'link'))
                    for f in ('from', 'to'):
                        m.check_value('zone', op[f])
                    require(op['from'] != op['to'])
                    if 'link' in op:
                        model.name(op['link'])
                        require(op['link'] not in self.links)
                        self.links.add(op['link'])
                    if op['to'] == 'battlefield':
                        m.check_value('controller', op.get('controller'))
                        require(type(op.get('tapped')) is bool)
                    else:
                        require('controller' not in op and 'tapped' not in op)
                elif kind == 'control':
                    m.fields(op, ('op', 'object', 'controller'))
                    m.check_value('controller', op['controller'])
                else:
                    m.require(kind in ('tap', 'untap'), 'UNSUPPORTED_EFFECT')
                    m.fields(op, ('op', 'object'))

    def action(self, a):
        key, kind = a['id'], a.get('kind')
        self.ref(a.get('object'))
        common = ('requires', 'respond_to', 'condition', 'limit', 'speed', 'link', 'after', 'seen', 'available')
        if kind == 'produce':
            m.fields(a, ('id', 'object', 'kind', 'definition'),
                     (*common, 'bindings', 'uses', 'timing', 'during'))
            _subset(a.get('uses', []), self.actions.keys() - {key})
            a['definition'] = population.validate(a['definition'], a.get('bindings', {}))
            if a.get('timing') is not None:
                dest = a.get('during')
                require(type(dest) is str and dest in self.actions)
                operation = self.actions[dest].get('kind')
                require(operation in ('cast', 'activate') and 'respond_to' not in a)
                self.timing[key] = sequence._timing(a, operation)
            else:
                require('during' not in a)
        else:
            m.require(kind in ('activate', 'cast'), 'UNSUPPORTED_ACTION')
            m.fields(a, ('id', 'object', 'kind'),
                     (*common, 'extra', 'effects', 'cost', 'modes', 'surcharge', 'policies',
                      'targets', 'select', 'stack', 'retain_source', 'pay_life', 'spend'))
            _flag(a, 'stack')
            _flag(a, 'retain_source')
            if kind == 'cast':
                require('cost' not in a and a.get('stack', True) and 'retain_source' not in a)
                tokens = self.objects[a['object']].get('mana_cost')
            else:
                tokens = a.get('cost', [])
                require(type(tokens) is list)
                require(not a.get('retain_source') or a.get('stack'))
            number(a.get('pay_life', 0))
            costs.options(tokens, a.get('modes', {}), {}, dict(value=0))
            if 'spend' in a:
                _subset(a['spend'], m.KINDS)
            clauses = a.get('extra', [])
            require(type(clauses) is list and len(clauses) <= 4)
            for c in clauses:
                m.fields(c, ('op', 'objects'), ('where',))
                require(c['op'] in ('tap', 'sacrifice', 'discard'))
                _subset(c['objects'], self.objects)
                require(1 <= len(c['objects']) <= 8)
                if 'where' in c:
                    flags = set()
                    m._selector(c['where'], flags)
                    require('choice' not in flags)
            targets = a.get('targets', [])
            require(type(targets) is list and len(targets) <= 4)
            for t in targets:
                m.fields(t, ('object', 'zone', 'where'), ('link',))
                if 'link' in t:
                    model.name(t['link'])
            sequence._targets(dict(id=key, targets=[
                {k: t[k] for k in ('object', 'zone', 'where')} for t in targets]), self.objects, [])
            if 'select' in a:
                pick = a['select']
                m.fields(pick, ('candidates', 'zone', 'where'))
                _subset(pick['candidates'], self.objects.keys() - {t['object'] for t in targets})
                require(1 <= len(pick['candidates']) <= 8)
                sequence._targets(dict(id=key, targets=[
                    dict(object=name, zone=pick['zone'], where=pick['where'])
                    for name in pick['candidates']]), self.objects, [])
            self.effects(a)
        if 'link' in a:
            model.name(a['link'])
        number(a.get('limit', 1), 1, MAX_DEPTH)
        require(a.get('speed', 'priority') in ('main', 'priority'))
        _subset(a.get('requires', []), self.actions.keys() - {key})
        if 'respond_to' in a:
            require(type(a['respond_to']) is str and a['respond_to'] in self.labels)
        _subset(a.get('after', []), self.labels)
        _subset(a.get('seen', []), EVENTS)
        amounts = a.get('available', {})
        require(type(amounts) is dict and amounts.keys() <= set(m.KINDS))
        for value in amounts.values():
            number(value, 1)
        _condition(a)

    def listener(self, row):
        m.fields(row, ('id', 'on', 'effects'), ('object', 'action', 'watch', 'observe',
                                                   'kind', 'optional', 'condition'))
        require(row['on'] in EVENTS)
        require(row.get('observe', 'before') in ('before', 'after'))
        if 'kind' in row:
            require(row['kind'] in m.KINDS and row['on'] in ('mana', 'spend'))
        if 'action' in row:
            require(type(row['action']) is str and row['action'] in self.labels)
        for key in ('watch', 'object'):
            if key in row:
                self.ref(row[key])
        _flag(row, 'optional')
        _condition(row)
        self.effects(row)
