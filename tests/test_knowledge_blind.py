"""Sealed analytical challenges specified after the computational freeze.

Inputs and expected answers are derived from the declared projections and
independent functional knowledge. No claim of current source verification.
"""
from copy import deepcopy
import unittest

from research_knowledge import cards, engine
from research_knowledge.discovery import compare, verify


def obj(key, card, **facts):
    return dict(id=key, card=card, **facts)


def activation(source, **costs):
    return dict(op='activate', object=source, **costs)


def player(field, value, who='A', **criteria):
    return dict(field=field, value=value, player=who, **criteria)


def prop(key, field, value):
    return dict(field=field, value=value, object=key)


def query(objects, depth, tests, *, steps=(), settled=False, **state):
    return dict(state=dict(objects=objects, **state), depth=depth, budget=12000,
                goals=dict(line=dict(steps=list(steps), tests=tests, settled=settled)))


class Blind(unittest.TestCase):
    def check(self, request, expected, *, complete=True):
        original = deepcopy(request)
        response = compare(request)
        self.assertEqual(request, original)
        self.assertIs(response['jointly'], expected)
        self.assertIs(response['complete'], complete)
        if expected:
            self.assertIn(':joint', verify(request, response['witness']))
        return response

    def test_cross_controller_population_after_spending(self):
        # Two friendly creatures at Cradle. Priest counts the third Elf
        # across the table. Tap both and spend three to keep two green.
        for foreign_elf in (False, True):
            roster = [obj('vine', "Gaea's Cradle"), obj('count', 'Priest of Titania'),
                      obj('first', 'Llanowar Elves', tapped=True),
                      obj('other', 'Fyndhorn Elves' if foreign_elf else 'Silver Myr',
                          controller='B', tapped=True)]
            for retained in (1, 2, 3):
                with self.subTest(elf=foreign_elf, retained=retained):
                    q = query(roster, 3, [player('pool', retained, kind='G', compare='ge')],
                              steps=[dict(op='spend')], sink=3)
                    self.check(q, retained <= 1 + foreign_elf)

    def test_borrowed_speed_before_conversion(self):
        # Palladium Myr taps for two then converts into another two.
        # Its nontoken death costs one life and yields a draw on resolution.
        # Haste must be granted by the matching controller.
        roster = [obj('metal', 'Palladium Myr', ready=False),
                  obj('forge', 'Krark-Clan Ironworks'), obj('scribe', 'Midnight Reaper')]
        for who, depth, expected in [('A', 5, True), ('A', 4, False), ('B', 5, True)]:
            with self.subTest(who=who, depth=depth):
                q = query(roster + [obj('heat', 'Fervor', controller=who)], depth, [
                    player('pool', 4, kind='C'), player('drawn', 1),
                    player('life', 19), prop('metal', 'zone', 'graveyard')], settled=True)
                # Corrected control after the seal. If losing the outlet
                # is allowed, first feed the Myr and then the outlet itself.
                self.check(q, expected)
                q['goals']['line']['tests'].append(prop('forge','zone','battlefield'))
                self.check(q, expected and who == 'A')

    def test_replacement_then_entry_across_controllers(self):
        # A sacrifices Witness. Parallel Lives doubles the new body.
        # Two Warden triggers, one Witness trigger and one life activation
        # each require two passes and a resolution. Thus 1 + 4*3 edges.
        roster = [obj('market', 'High Market'), obj('guard', 'Hunted Witness'),
                  obj('copy', 'Parallel Lives'), obj('watch', 'Soul Warden', controller='B')]
        for depth, expected in [(12, False), (13, True)]:
            q = query(roster, depth, [player('tokens', 2), player('life', 21),
                                     player('life', 22, 'B')], settled=True)
            self.check(q, expected)
        # Moving only replacement control prevents the second token.
        roster[2]['controller'] = 'B'
        self.check(query(roster, 13, [player('tokens', 2)]), False)

    def test_response_preserves_extra_unit_or_removes_target(self):
        # A pays Icy. B may release U before sacrificing its artifact land
        # to make two C. A's committed costs survive the failed resolution.
        # Pay, target, pass, [produce], convert, pass, pass, resolve.
        roster = [obj('fee', 'Mox Emerald'), obj('rod', 'Icy Manipulator'),
                  obj('tile', 'Seat of the Synod', controller='B'),
                  obj('works', 'Krark-Clan Ironworks', controller='B')]
        for depth, blue, expected in [(7, 0, True), (7, 1, False), (8, 1, True)]:
            with self.subTest(depth=depth, blue=blue):
                q = query(roster, depth, [prop('tile', 'zone', 'graveyard'),
                          prop('rod', 'tapped', True), player('pool', 0),
                          player('pool', 2, 'B', kind='C'), player('pool', blue, 'B', kind='U')],
                          steps=[activation('rod', target='tile'),
                                 dict(op='resolve', outcome='failed_target')], settled=True)
                self.check(q, expected)
        # Island can release U but is ineligible for this sacrifice.
        roster[2]['card'] = 'Island'
        self.check(query(roster, 8, [prop('tile', 'zone', 'graveyard')]), False)

    def test_retrieval_followed_by_second_sacrifice(self):
        # Tower commits the first sacrifice for BB. Both units pay for
        # retrieval. The Warden observes re-entry, and a tapped newcomer
        # is still valid food for Market. Three ordinary stack entries.
        roster = [obj('tower', 'Phyrexian Tower'), obj('joint', 'Reassembling Skeleton'),
                  obj('watch', 'Soul Warden'), obj('well', 'High Market')]
        steps = [activation('tower', sacrifice='joint'), activation('joint'),
                 activation('well', sacrifice='joint')]
        tests = [prop('joint', 'zone', 'graveyard'), player('pool', 0), player('life', 22)]
        for depth, expected in [(11, False), (12, True)]:
            self.check(query(roster, depth, tests, steps=steps, settled=True), expected)

    def test_persist_and_targeted_drain(self):
        # Sacrifice Finks. If persist resolves first, its entry gain is
        # above the older drain and must resolve before that drain. If
        # drain resolves first, the returned body can coexist with a
        # pending gain at depth seven. Both orders settle by depth ten.
        roster = [obj('tower', 'Phyrexian Tower'), obj('cook', 'Kitchen Finks'),
                  obj('paint', 'Blood Artist')]
        for depth, life, done, expected in [(7, 21, False, True), (7, 23, True, False),
                                            (10, 23, True, True)]:
            q = query(roster, depth, [player('life', life), player('life', 19, 'B'),
                      prop('cook', 'zone', 'battlefield'), prop('cook', 'counters', -1)],
                      steps=[activation('tower', sacrifice='cook')], settled=done)
            self.check(q, expected)

    def test_independent_payment_vs_joint_resource(self):
        # With Lotus alone the retained unit after spending two is one
        # color. A Pearl or Jet bridges the other option, a Wastes cannot.
        goals = {name: dict(steps=[dict(op='spend')],
                            tests=[player('pool', 1, kind=color, compare='ge')])
                 for name, color in [('light', 'W'), ('dark', 'B')]}
        for extra, joint in [(None, False), ('Mox Pearl', True), ('Mox Jet', True),
                              ('Wastes', False)]:
            with self.subTest(extra=extra):
                roster = [obj('bloom', 'Black Lotus')]
                if extra:
                    roster.append(obj('bridge', extra))
                q = dict(state=dict(objects=roster, sink=2), depth=3, budget=12000, goals=goals)
                answer = self.check(q, joint)
                witnesses = verify(q, answer['witness'])
                self.assertTrue({'light', 'dark'} <= witnesses.keys())
                if not extra:
                    for label, count in [('light', 1), ('dark', 1), (':joint', 0)]:
                        self.assertEqual(answer['counts'][label], count)

    def test_opaque_sibling_and_pending_liability(self):
        # A palette gap cannot erase an explicit flyer choice. Without
        # readiness that choice vanishes and only an unknown route remains.
        for ready, expected in [(True, True), (False, None)]:
            q = query([obj('rock', 'Arcane Signet'),
                       obj('wings', 'Ornithopter of Paradise', ready=ready)],
                      1, [player('pool', 1, kind='B')])
            # One initial prefix, so the flyer alone proves full coverage.
            self.check(q, expected, complete=ready)
            # In contrast, prefix multiplicities now depend on the palette.
            q['checkpoint']=dict(steps=[dict(op='activate')])
            self.check(q, expected, complete=False)
        # City owes a pending loss. Confluence has already paid it.
        roster = [obj('river', 'Mana Confluence'), obj('metal', 'City of Brass')]
        goal = [player('pool', 1, kind='G'), player('life', 20)]
        self.check(query(roster, 1, goal), True)
        self.check(query(roster, 4, goal, settled=True), False)

    def test_data_only_new_pair(self):
        # Two held-out partial readings. Ignore creature types, combat,
        # token subtypes and unrelated card fields. No ability authority
        # derives from the names. The engine sees only generic descriptors.
        book = deepcopy(cards.descriptors())
        self.assertNotIn('Zuran Spellcaster', book)
        self.assertNotIn('Garrison Cat', book)
        book['Zuran Spellcaster'] = dict(types=['creature'], toughness=1, abilities=[
            dict(op='damage', target='any', tap=True)])
        book['Garrison Cat'] = dict(types=['creature'], toughness=1, abilities=[
            dict(op='token', on='self_death')])

        def shots(ready):
            before = engine.initial(dict(objects=[
                obj('wizard', 'Zuran Spellcaster', ready=ready),
                obj('cat', 'Garrison Cat'), obj('patient', 'Essence Warden')]), book)
            snap = deepcopy(before)
            choices, gaps = engine.edges(before, book)
            self.assertFalse(gaps)
            self.assertEqual(snap, before)
            return [child for action, child in choices
                    if action.get('object') == 'wizard' and action.get('target') == 'cat']

        self.assertFalse(shots(False))
        state, = shots(True)
        # First resolve the damage, then the departure trigger, then gain.
        for zone, quantity, health in [('graveyard', 0, 20), ('graveyard', 1, 20),
                                       ('graveyard', 1, 21)]:
            for op in ('pass', 'pass', 'resolve'):
                choices, gaps = engine.edges(state, book)
                self.assertFalse(gaps)
                state, = [child for action, child in choices if action['op'] == op]
            cat, = [o for o in state['objects'] if o['id'] == 'cat']
            self.assertEqual(cat['zone'], zone)
            self.assertEqual(sum(o['token'] and o['zone'] == 'battlefield'
                                 for o in state['objects']), quantity)
            self.assertEqual(state['life']['A'], health)
        self.assertEqual(len(state['stack']), 0)
