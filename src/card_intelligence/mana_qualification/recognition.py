"""Explicit successor proposals from fresh, source-bound V1 written readings."""

from ..state_mana import model as m
from ..state_mana import reports as previous

POLICY = 'pending-qualified-mana-reading-v1'


def _kind(value):
    return '$tone' if value == 'chosen' else value


def _quantity(node, policies):
    """Translate only operations produced by the pending written grammar."""
    if node['op'] == 'product':
        return dict(op='product', terms=[_quantity(t, policies) for t in node['terms']])
    if node['op'] == 'symbols':
        symbol = node['symbol']
        policies['written'] = dict(
            version='contribution-v1', match='any', exclude=[], measure='once',
            families=['colorless'] if symbol == 'C' else [],
            colors=[] if symbol == 'C' else [_kind(symbol)])
        return dict(op='symbols', where=node['where'], policy='written')
    m.require(node['op'] in ('constant', 'objects'), 'UNSUPPORTED_WRITTEN_QUANTITY')
    return node


def _fixed(raw, span):
    # Only the V1 witnessed output span is eligible. The earlier aggregate
    # grouping by color cannot recover original order or repeated positions.
    start, end = span['start'], span['end']
    m.require(3 <= end - start <= 24 and (end - start) % 3 == 0, 'INVALID_OUTPUT_SPAN')
    outputs, origins = [], {}
    for position in range(start, end, 3):
        token = raw[position:position+3].decode('utf-8')
        m.require(token in ('{'+k+'}' for k in m.KINDS), 'INVALID_OUTPUT_SYMBOL')
        key = 'out' + str(len(outputs)+1)
        outputs.append(dict(id=key, kind=token[1], quantity=dict(op='constant', value=1)))
        origins[key] = dict(span_ref='mana', span=dict(span, start=position, end=position+3))
    return outputs, origins


def read(request, *, query=None, controls=None):
    """Fresh V1 intake, with no supplied reading, rule premises or choice.

    Calling this successor explicitly proposes a new contribution policy.
    The full V1 report, including any unresolved scalar answer, remains intact.
    """
    request = m.own(request)
    m.fields(request, ('state', 'choice', 'premises'), ('synthetic', 'candidate'))
    m.require(request['choice'] is None and request['premises'] is None, 'WRITTEN_INPUT_ONLY')
    report = previous.evaluate(request, query=query, controls=controls)
    reading = report['reading']
    scalar = reading['definition']
    if scalar is None and 'MULTIPLE_OUTPUT_COLORS_REQUIRE_VECTOR' not in reading['diagnostics']:
        return dict(predecessor=report, definition=None, derivation=None)

    # The predecessor emits the vector diagnostic only after validating
    # the exact selection, its surroundings and any explicit scope assumption.
    raw = reading['field']['value'].encode('utf-8')
    spans = reading['spans']
    cost = spans['cost']
    policies, choices = {}, {}
    if 'mana' in spans:
        outputs, origins = _fixed(raw, spans['mana'])
    else:
        if scalar['choices']:
            choices['tone'] = scalar['choices']
        outputs = [dict(id='out1', kind=_kind(scalar['output']),
                        quantity=_quantity(scalar['quantity'], policies))]
        origins = dict(out1=dict(span_ref='instruction', span=spans['instruction']))
    definition = dict(version='mana-qualification-v1',
                      cost=raw[cost['start']:cost['end']].decode('utf-8'),
                      choices=choices, policies=policies, outputs=outputs)
    derivation = dict(policy=POLICY, review_status='requires_review',
                      report_id=report['report_id'], segment_id=reading['segment_id'],
                      span_refs=sorted(spans), component_origins=origins)
    return dict(predecessor=report, definition=m.own(definition), derivation=m.own(derivation))
