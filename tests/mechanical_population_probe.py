"""Independent checks for a bounded hypothetical population. Run with PYTHONPATH=src."""
from copy import deepcopy
import itertools
from card_intelligence.procedures import population
from card_intelligence.state_mana.model import Invalid


def definition(q):
    return dict(version=population.VERSION, cost='{T}', choices={}, policies={},
                outputs=[dict(id='answer', kind='C', quantity=q)])


def evaluate(q, rows):
    result = population.evaluate(definition(q), dict(objects=rows), {}, {})
    return result['alternatives'][0]['totals']['C']


def certain(outcomes):
    return next(iter(outcomes)) if len(outcomes) == 1 else None


def declarations(bits):
    for flags in itertools.product((False, True), repeat=bits.count(None)):
        stream = iter(flags)
        yield tuple(next(stream) if bit is None else bit for bit in bits)


def boolean_checks():
    selector = {'field': 'zone', 'is': 'hand'}
    test = {'field': 'controller', 'is': 'you'}
    cases = 0
    for bits in itertools.product((None, True, False), repeat=6):
        rows = [dict(id=str(i)) for i in range(3)]
        for i, (member, qualifies) in enumerate(zip(bits[:3], bits[3:])):
            if member is not None:
                rows[i]['zone'] = 'hand' if member else 'exile'
            if qualifies is not None:
                rows[i]['controller'] = 'you' if qualifies else 'them'
        for op, reduce in [('exists', any), ('forall', all)]:
            cond = dict(op=op, where=[selector], having=test)
            q = dict(op='if', condition=cond, then=dict(op='constant', value=1),
                     otherwise=dict(op='constant', value=0))
            expected = certain({int(reduce(b[3+i] for i in range(3) if b[i]))
                                for b in declarations(bits)})
            assert evaluate(q, rows) == expected
            cases += 1
    print('Quantified cases matched all complete assignments:', cases)


def nodes(root):
    yield ()
    if type(root) in (list, dict):
        for key in range(len(root)) if type(root) is list else root:
            for rest in nodes(root[key]):
                yield (key, *rest)


def structural_checks():
    q = dict(op='aggregate', where=[], term=dict(op='mana_value'), reduce='median',
             having=dict(op='exists', where=[{'field': 'owner', 'is': 'you'}],
                         having=dict(op='related', field='colors', outer_field='color_identity',
                                     test='overlaps', up=1)))
    second = dict(op='set_size', operation='difference',
                  left=dict(op='groups', field='colors', at_least=2, where=[]),
                  right=dict(op='distinct', field='color_identity', where=[]))
    count = accepted = 0
    for sample in [q, second]:
        args = [definition(sample), {'objects': [{'id': 'a', 'mana_value': 3}]}, {}, {}]
        for path in nodes(args):
            if not path:
                continue
            for x in (None, 1, True, False, -1, 0, 1.2, 'id', 'yes', '', [], {}, [1], {'a': 2}):
                mutated = deepcopy(args)
                cursor = mutated
                for key in path[:-1]:
                    cursor = cursor[key]
                cursor[path[-1]] = x
                try:
                    population.evaluate(*mutated)
                except Invalid:
                    pass
                else:
                    accepted += 1
                count += 1
    print('Structural mutations returning only Invalid or an owned evaluation:', count)
    print('Accepted mutations, including no-op substitutions:', accepted)


if __name__ == '__main__':
    boolean_checks()
    structural_checks()
