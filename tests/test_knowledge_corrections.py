"""Independent expected results for the two PR 282 correction domains."""
from copy import deepcopy
from itertools import product
import unittest

from card_intelligence.state_mana import model as m
from research_knowledge import cards, discovery, document, effects, engine, local, state


def follow(s, defs, op, **fields):
    choices, gaps = engine.edges(s, defs)
    assert not gaps, gaps
    (edge, after), = [(a, t) for a, t in choices
                      if a['op'] == op and all(a.get(k) == v for k, v in fields.items())]
    return edge, after


def position(damage):
    return dict(objects=[
        dict(id='doctor', card='Yawgmoth, Thran Physician'),
        dict(id='cost', card='Silver Myr', tapped=True),
        dict(id='wolf', card='Young Wolf', counters=1, damage=damage)])


class CounterCheckpoint(unittest.TestCase):
    def test_simultaneous_loss_vs_later_death(self):
        defs = cards.descriptors()
        for damage in (0, 1):
            original = engine.initial(position(damage), defs)
            saved = deepcopy(original)
            _, s = follow(original, defs, 'activate', target='wolf', sacrifice='cost')
            for _ in range(2):
                _, s = follow(s, defs, 'pass')
            event, end = follow(s, defs, 'resolve')
            self.assertEqual(original, saved)
            self.assertEqual((end['life']['A'], end['drawn']['A']), (19, 1))
            self.assertEqual(end['stack'], [])
            cancel, = [e for e in event['events'] if e['event'] == 'cancel_counters']
            self.assertEqual((cancel['pairs'], cancel['generation']), (1, 0))
            wolf = state.get(end, 'wolf')
            if damage:
                death, = [e for e in event['events'] if e['event'] == 'death']
                self.assertEqual((death['positive'], death['negative'], death['batch']),
                                 (1, 1, cancel['batch']))
                self.assertEqual((wolf['zone'], wolf['generation']), ('graveyard', 1))
            else:
                self.assertEqual((wolf['zone'], wolf['counters']), ('battlefield', 0))
                _, later = follow(end, defs, 'activate', sacrifice='wolf', target=None)
                self.assertEqual(later['stack'][-1]['effect'], 'undying')

    def test_complete_discovery_and_replay(self):
        steps = [dict(op='activate', object='doctor', target='wolf', sacrifice='cost')]
        q = dict(state=position(1), depth=7, budget=12000, goals=dict(
            return_now=dict(steps=steps, tests=[dict(object='wolf', field='generation', value=2)]),
            draw=dict(steps=steps, settled=True, tests=[dict(player='A', field='drawn', value=1)])))
        report = discovery.compare(q)
        self.assertTrue(report['complete'])
        self.assertEqual(report['counts'], {':joint': 0, 'return_now': 0, 'draw': 1})
        self.assertEqual(discovery.replay(q, report, expected_id=report['report_id']), report)
        changed = deepcopy(report['witness'])
        action = next(a for a in changed['routes']['draw'] if a['op'] == 'resolve')
        next(e for e in action['events'] if e['event'] == 'death')['positive'] = 0
        with self.assertRaises(m.Invalid):
            discovery.verify(q, changed)

    def test_two_stock_differential(self):
        # Independent nonnegative count oracle. Mark damage in the same
        # transaction to cover both signs and multiple counter placements.
        for name, base, condition in [('Young Wolf', 1, 'undying'), ('Safehold Elite', 2, 'persist')]:
            defs = cards.descriptors()
            for pos, neg, damage, reverse in product(range(4), range(4), range(6), (False, True)):
                with self.subTest(name=name, plus=pos, minus=neg, damage=damage, reverse=reverse):
                    s = engine.initial(dict(objects=[dict(id='body', card=name)]), defs)
                    tx = effects.Transaction(s, defs)
                    obj = state.get(tx.s, 'body')
                    obj['damage'] = damage
                    for delta in ([1]*pos + [-1]*neg)[::(-1 if reverse else 1)]:
                        tx.counter(obj, delta)
                    tx.checkpoint()
                    dead = damage >= base + pos - neg
                    permitted = (pos == 0 if condition == 'undying' else neg == 0)
                    self.assertEqual(obj['zone'] == 'graveyard', dead)
                    self.assertEqual([p['effect'] for p in tx.pending],
                                     [condition] if dead and permitted else [])
                    self.assertEqual(obj['counters'], 0 if dead else pos-neg)
                    self.assertEqual(sum(e['pairs'] for e in tx.events
                                         if e['event'] == 'cancel_counters'), min(pos, neg))
                    self.assertFalse(tx.pairs)

    def test_lost_bonus_creates_a_distinct_checkpoint(self):
        defs = cards.descriptors()
        defs['helper'] = dict(types=['creature'], toughness=1, abilities=[dict(op='pump')])
        q = dict(objects=[dict(id='h', card='helper'),
                          dict(id='x', card='Young Wolf', damage=1, counters=1)])
        tx = effects.Transaction(engine.initial(q, defs), defs)
        tx.counter(state.get(tx.s, 'x'), -1)
        tx.counter(state.get(tx.s, 'h'), -1)
        tx.checkpoint()
        deaths = [e for e in tx.events if e['event'] == 'death']
        self.assertEqual([e['object'] for e in deaths], ['h', 'x'])
        self.assertLess(deaths[0]['batch'], deaths[1]['batch'])
        self.assertEqual((deaths[1]['positive'], deaths[1]['negative']), (0, 0))
        self.assertEqual([p['effect'] for p in tx.pending], ['undying'])

    def test_opposing_stock_bound_is_not_a_net_limit(self):
        s = engine.initial(position(0), cards.descriptors())
        tx = effects.Transaction(s, cards.descriptors())
        body = state.get(tx.s, 'wolf')
        tx.counter(body, -1)
        with self.assertRaises(m.Invalid):
            tx.counter(body, m.MAX_QUANTITY)
        self.assertEqual(state.get(s, 'wolf')['counters'], 1)


def book(day, change=None):
    headings = ['1. Modules', '121. Windows', '4. Disks', '405. Gates', '6. Lights', '605. Markers']
    body = [*headings[:2], '121.1. Slide a bead.', *headings[2:4], '405.6. Push.', '405.6c Turn.',
            *headings[4:], '605.1. Signal.', '605.1a Hold.', '605.3. Rotate.',
            '605.3a Open.', '605.3b Shut.', '605.3c Rest.']
    lines = [*headings, 'Glossary', 'Credits', *body, 'Glossary', 'Widget', 'A red bead.',
             'Credits', 'Invented.']
    text = [s+' Again.' if s.split(' ')[0].rstrip('.') == change else s for s in lines]
    raw = '\n'.join(['Beacon Circuit Comprehensive Rules', f'Effective December {day}, 2026',
                     'Contents', *text])
    return document._parse(raw.encode(), f'2026-12-0{day}')


class DependencyClosure(unittest.TestCase):
    def test_direct_parent_and_sibling_selectors(self):
        for ref in ('6', '605', '605.3', '605.1', '4', '405', '405.6', '605.3b'):
            self.assertIn('fixed-production', cards.invalidated([ref]), ref)
        for ref in ('605.30', '605.3d', '605.3aa', '405.60', '605.1b', '606', '60'):
            self.assertNotIn('fixed-production', cards.invalidated([ref]), ref)
        for item in ('', '605.', '605.3!', ' 605.1'):
            with self.assertRaises(m.Invalid):
                cards.invalidated([item])

    def test_document_and_direct_change_agree(self):
        # The authored book has no cross-links. Its structural edit closure
        # must agree with the direct-selector path for all present keys.
        original = book(1)
        for ref in original.graph():
            changed = book(2, ref)
            impact = changed.graph()
            self.assertEqual(set(impact), set(original.graph()))
            families = {k for k, v in original.impact(changed, cards.review_map())['subjects'].items()
                        if v['impacted']}
            # A heading can also invalidate candidate references below the
            # heading that are absent from this deliberately partial index.
            present = {k for k, v in cards.review_map().items()
                       if set(v) & set(impact)}
            direct = set(cards.invalidated([ref]))
            self.assertTrue(families <= direct, ref)
            if len(ref) > 2:
                self.assertEqual(families, direct & present, ref)
            self.assertEqual(cards.invalidated([ref, ref]), sorted(direct))

    def test_numeric_projection_counts_and_overlap(self):
        original = book(1)
        for ref, families, affected, reachable in [
                ('121.1', 4, 9, 9), ('605.3', 9, 72, 73), ('405.6', 32, 106, 106)]:
            with self.subTest(ref=ref):
                result = local._counts(local._impact(original, book(2, ref)))
                self.assertEqual(result['candidate_changed'], families)
                self.assertEqual(result['affected_projections'], affected)
                self.assertEqual(result['reachable_affected_projections'], reachable)
                self.assertEqual(result['retained_affected_projections'], 0 if ref == '121.1' else 72)
                self.assertTrue(all(type(v) in (int, bool) for v in result.values()))
                self.assertEqual(result['unresolved_projections'], 110)
                self.assertEqual(result['retained_unresolved_projections'], 0)

    def test_review_gate_and_unrelated_mechanics(self):
        q = dict(state=dict(objects=[dict(id='p', card='Pitiless Plunderer')]),
                 depth=1, budget=100, goals=dict(g=dict(steps=[dict(op='activate')])))
        with self.assertRaisesRegex(m.Invalid, 'DEPENDENCY_REVIEW_REQUIRED'):
            discovery.compare(dict(q, invalidate=cards.invalidated(['605.3'])))
        self.assertTrue(discovery.compare(dict(q, invalidate=cards.invalidated(['121'])))['complete'])

    def test_private_child_emits_only_aggregate_impact(self):
        import tempfile
        from test_knowledge_document import sample_release
        from test_knowledge_policy import FIRST, NEXT, Host

        def fixture(date):
            return sample_release(date).replace(b'100.', b'120.').replace(b'101.', b'121.')

        with tempfile.TemporaryDirectory() as root:
            host = Host(root, 'cr', {FIRST: fixture(FIRST), NEXT: fixture(NEXT).replace(
                b'Turn the peg', b'Invert the triangle')})
            with host.home():
                impact = local.inspect_release('cr', NEXT, previous=FIRST)['impact']
            self.assertEqual(impact['candidate_changed'], 4)
            self.assertEqual(impact['affected_projections'], 9)
            self.assertEqual(impact['retained_affected_projections'], 0)
            self.assertTrue(all(type(v) in (int, bool) for v in impact.values()))
            self.assertNotIn('triangle', str(impact))
