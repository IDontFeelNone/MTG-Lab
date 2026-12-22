"""Original examples testing complete-document mechanics, never official text."""
from datetime import date
import unittest


def sample_release(release='2026-12-01'):
    """Authored complete TXT used across policy and parser tests."""
    d = date.fromisoformat(release)
    months = ('January February March April May June July August September '
              'October November December').split()
    return f"""Beacon Circuit Comprehensive Rules

Effective {months[d.month-1]} {d.day}, {d.year}

Introduction

This manual governs a fictional arrangement of luminous pegs.

Contents

1. Lamps
100. Lighting
101. Routing
2. Repairs
200. Replacement
Glossary
Appendix A. Terminal stops
Credits

1. Lamps

100. Lighting

100.1. Put a blue peg on the lens.
100.1a The lens must be flat.
  Exception: a square peg may stand on end.

101. Routing

101.1. See rules 100.1a, 200.1 and 200.2.
101.2. Turn the peg.

2. Repairs

200. Replacement

200.1. Exchange circular pegs.
200.2. A replacement requires rule 101.2.
200.3. Label the shelf.

Glossary

Lens
A hinged chip rack. See rule 100.1.

Filament
A silver clip.
This piece is always removable.

Appendix A. Terminal stops

For this variation see rule 101.1.

Credits
Created for the native processor checks.
""".encode()


def scale_book():
    """9 chapters, 450 sections and 18,000 statements, plus 1,200 terms."""
    toc, body = [], []
    for chapter in range(1, 10):
        title = f'{chapter}. Sector {chapter}'
        toc.append(title)
        body.append(title)
        for offset in range(50):
            base = chapter * 100 + offset
            name = f'{base}. Device {base}'
            toc.append(name)
            body.append(name)
            for n in range(1, 21):
                key = f'{base}.{n}'
                body.extend([f'{key}. When the tower emits a pulse, rotate marker {n} one notch.',
                             f'{key}a Unless there is a gap, repeat rule {key} once.'])
    glossary = [f'Tool {i}\nFor construction use see rule 100.1a.\n' for i in range(1200)]
    return '\n'.join(['Beacon Circuit Comprehensive Rules', 'Effective as of December 1, 2026.',
                      'Contents', *toc, 'Glossary', 'Credits', *body, 'Glossary', *glossary,
                      'Credits', 'Only authored examples.']).encode()


class CompleteDocument(unittest.TestCase):
    def load(self, raw=None, release='2026-12-01'):
        from research_knowledge.document import _parse
        return _parse(sample_release(release) if raw is None else raw, release)

    def test_inventory_and_minimization(self):
        raw = sample_release()
        idx = self.load(raw)
        report = idx.report()
        # 3 section-to-chapter, 6 rule-to-section, 1 subrule-to-rule,
        # 3 route references, one repair, one definition, one appendix.
        self.assertEqual(report, dict(chapters=2, sections=3, rules=6, subrules=1, definitions=2,
                                     appendices=1, parsed_units=15, unparsed_units=0,
                                     continuations=3, references=6, resolved_references=6,
                                     unresolved_references=0, exceptions=1, dependency_edges=16,
                                     structural_gaps=0, semantic_acceptance=False, execution=False))
        other = self.load(b'\xef\xbb\xbf'+raw.replace(b'\n', b'\r\n'))
        self.assertEqual(idx, other)
        self.assertEqual(idx.graph()['100.1a']['parent'], '100.1')
        self.assertTrue(idx.graph()['100.1a']['exception_marker'])
        self.assertEqual(idx.graph()['101.1']['references'], ['100.1a', '200.1', '200.2'])
        idx.graph()['101.1']['references'].clear()
        report.clear()
        self.assertEqual(idx.graph(), other.graph())
        self.assertEqual(idx.report(), other.report())
        for secret in ('Filament', 'square peg', 'Terminal stops', 'Lamps'):
            self.assertNotIn(secret, repr((idx, idx.graph(), idx.report())))
        self.assertTrue(all(type(v) in (int, bool) for v in idx.report().values()))

    def test_reference_ranges_definitions_and_unknowns(self):
        raw = sample_release().replace(b'100.1a The lens must be flat.',
                                       b'100.1a. Flat.\n100.1b Spot.\n100.1c Dot.')
        raw = raw.replace(b'100.1a, 200.1 and 200.2',
                          '100.1a–c, 200.1 through 200.3'.encode())
        raw = raw.replace(b'A silver clip.', b'1. A silver clip.\n2. An extra marker.')
        raw = raw.replace(b'Turn the peg.', 'See “Filament”. See section 200.'.encode())
        full = self.load(raw)
        self.assertEqual(full.graph()['101.1']['references'],
                         ['100.1a', '100.1b', '100.1c', '200.1', '200.2', '200.3'])
        listed = self.load(raw.replace('100.1a–c'.encode(), b'100.1a, b and c'))
        self.assertEqual(listed.graph(), full.graph())
        self.assertEqual(full.report()['references'], 11)
        self.assertEqual(full.report()['unresolved_references'], 0)
        flawed = self.load(raw.replace(b'200.3. Label', b'200.4. Label')
                            .replace(b'section 200.', b'section 200. See rule 101.1z.'))
        self.assertGreaterEqual(flawed.report()['unresolved_references'], 2)
        self.assertTrue(flawed.graph()['101.2']['gap'])
        self.assertTrue(flawed.graph()['101.1']['gap'])
        new = self.load(raw.replace(b'December 1', b'December 2').replace(b'silver', b'copper'),
                        '2026-12-02')
        affected = full.impact(new, {'reader': ['101.2'], 'reverse': ['200.2'],
                                     'elsewhere': ['100.1a']})['subjects']
        self.assertEqual(affected['reader']['impacted'], ['101.2'])
        self.assertEqual(affected['reverse']['impacted'], ['200.2'])
        self.assertEqual(affected['elsewhere']['impacted'], [])

    def test_changes_moves_lineage_and_stale_dependencies(self):
        prior = self.load()
        source = sample_release('2027-01-01')
        raw = source.replace(b'200.3. Label', b'200.4. Label')
        raw = raw.replace(b'100.1a The', b'100.1a The revised')
        raw = raw.replace(b'101.2. Turn the peg.', b'101.3. Lift the peg.')
        revised = self.load(raw, '2027-01-01')
        dependencies = {'lamp': ['100.1a'], 'whole': ['100'], 'move': ['200.3'],
                        'dangling': ['200.2'], 'intact': ['200.1'], 'chain': ['101.1']}
        self.assertEqual(prior.possible_moves(revised), {'200.3': '200.4'})
        review = prior.impact(revised, dependencies, renumbered={'200.3': '200.4'})
        self.assertEqual((review['inserted'], review['deleted'], review['changed']), (2, 2, 1))
        self.assertEqual((review['renumber_candidates'], review['checked_renumbers']), (1, 1))
        self.assertTrue(review['refresh_all_release_bindings'])
        self.assertFalse(review['semantic_acceptance'])
        subjects = review['subjects']
        for name in ('lamp', 'whole', 'move', 'dangling', 'chain'):
            self.assertEqual(subjects[name]['impacted'], dependencies[name])
        self.assertEqual(subjects['move']['superseded'], ['200.3'])
        for name in ('move', 'dangling', 'chain'):
            self.assertEqual(subjects[name]['unavailable'], dependencies[name])
        self.assertEqual(subjects['intact']['impacted'], [])
        self.assertEqual(subjects['intact']['unavailable'], [])
        same = prior.impact(self.load(source, '2027-01-01'), dependencies)
        self.assertTrue(same['refresh_all_release_bindings'])
        self.assertEqual(same['affected'], 0)
        duplicate = self.load(raw.replace(b'Lift the peg.', b'Label the shelf.'), '2027-01-01')
        self.assertEqual(prior.impact(duplicate, {})['renumber_candidates'], 0)
        for book, change in ((revised, {'101.2': '101.3'}), (revised, {'100': '100'}),
                             (duplicate, {'200.3': '200.4'})):
            with self.assertRaisesRegex(ValueError, 'RENUMBER'):
                prior.impact(book, dependencies, renumbered=change)
        with self.assertRaisesRegex(ValueError, 'RELEASE_ORDER'):
            revised.impact(prior, {})

    def test_independent_forward_walks(self):
        # Compare the index's reverse impact propagation to independent
        # forward reachability in every three-node, at-most-one-link graph.
        from itertools import product
        ids = ['200.1', '200.2', '200.3']
        bindings = {f'piece{i}': [key] for i, key in enumerate(ids)}
        fixed = sample_release().split(b'200.1. Exchange')[0]
        suffix = sample_release().split(b'200.3. Label the shelf.')[1]
        for edges in product(range(4), repeat=3):
            records = [f'{key}. Pointer {i}. ' +
                       (f'See rule {ids[edges[i]]}.' if edges[i] != 3 else 'Stop.')
                       for i, key in enumerate(ids)]
            raw = fixed + '\n'.join(records).encode() + suffix
            original = self.load(raw)
            for target in range(3):
                update = raw.replace(b'December 1', b'December 2')
                update = update.replace(f'Pointer {target}'.encode(), b'Updated')
                revised = self.load(update, '2026-12-02')
                actual = original.impact(revised, bindings)['subjects']
                for i in range(3):
                    seen = set()
                    j = i
                    while j != 3 and j not in seen:
                        seen.add(j)
                        j = edges[j]
                    self.assertEqual(bool(actual[f'piece{i}']['impacted']), target in seen,
                                     (edges, target, i))

    def test_malformed_or_incompatible(self):
        raw = sample_release()
        for source, replacement in (
                (b'Beacon Circuit', b'Not compatible'), (b'2026', b'2025'),
                (b'December 1', b'December 32'), (b'Lens\n', b'Filament\n'),
                (b'100.1. Put', b'100.1b Put'), (b'100.1a The', b'100.1 The'),
                (b'101.1. See', b'101.0. See'), (b'200.1.', b'200.1aaa.'),
                (b'200.1.', b'300.1.'), (b'200.1.', b'200.3.'),
                (b'Contents', b'Index'), (b'Credits', b'Afterword'),
                (b'Filament\n', b'\nFilament\n\n'), (b'clip', b'clip\x00'),
                (b'clip', b'clip\xff'), (b'clip', b'x'*16385)):
            self.assertIn(source, raw)
            with self.subTest(source=source, replacement=replacement[:16]), self.assertRaises(ValueError):
                self.load(raw.replace(source, replacement, 1))
        with self.assertRaisesRegex(ValueError, 'CONTENTS_MISMATCH'):
            self.load(raw.replace(b'101. Routing', b'101. Broken', 1))
        with self.assertRaisesRegex(ValueError, 'CREDITS'):
            self.load(raw.rsplit(b'Credits', 1)[0]+b'Credits\n')
        with self.assertRaisesRegex(ValueError, 'SOURCE_MISMATCH'):
            self.load().impact(self.load(sample_release('2026-12-03').replace(
                b'Beacon Circuit', b'Magic: The Gathering'), '2026-12-03'), {})
        for bindings in ({'x': ['100.1', '100.1']}, {'x': ['100.0']}, {'': ['200.1']},
                         {'x': ['100.1'] * 65}, {'x': 100}):
            with self.assertRaisesRegex(ValueError, 'DEPENDENCY'):
                self.load().impact(self.load(release='2026-12-02'), bindings)

    def test_population_scale_and_limits(self):
        raw = scale_book()
        self.assertGreater(len(raw), 1_000_000)
        book = self.load(raw)
        summary = book.report()
        self.assertEqual((summary['chapters'], summary['sections'], summary['rules'],
                          summary['subrules'], summary['definitions']), (9, 450, 9000, 9000, 1200))
        self.assertEqual(summary['references'], 10200)
        self.assertEqual(summary['structural_gaps'], 0)
        changed = raw.replace(b'December 1', b'December 2').replace(b'tower', b'lantern', 1)
        next_book = self.load(changed, '2026-12-02')
        selectors = {f'candidate-{n}': ['100.1a' if n % 2 else '100.2'] for n in range(50_000)}
        impact = book.impact(next_book, selectors)
        self.assertEqual((impact['changed'], impact['affected']), (1, 1204))
        for n, result in enumerate(impact['subjects'].values()):
            self.assertEqual(result['impacted'], ['100.1a'] if n % 2 else [])
        with self.assertRaisesRegex(ValueError, 'DOCUMENT_SIZE'):
            self.load(b' '*((8 << 20)+1))
        # 950 is outside this fixture. A missing end cannot expand a
        # range, so that case must signal uncertainty, not a work refusal.
        def wide(endpoint):
            return raw.replace(b'100.1. When', b'100.1. ' +
                               (b'rules 100.1-' + endpoint + b'. ')*40 + b'When')

        self.assertGreater(self.load(wide(b'950.20a')).report()['unresolved_references'], 0)
        with self.assertRaisesRegex(ValueError, 'LINK_LIMIT'):
            self.load(wide(b'949.20a'))
