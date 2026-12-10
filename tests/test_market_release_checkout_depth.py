"""Exercise the inactive templates' public implementation checkout with native Git."""
from copy import deepcopy
from pathlib import Path
import re
import unittest

from market import watchlist
from market_production_fixture import git
from release_evidence_fixture import REPO
from test_market_release_evidence import install_reuse
from test_market_watchlist_pilot import PilotFixture
from test_market_watchlist_revision import ProposalFixture


TEMPLATES = Path(__file__).resolve().parents[1] / 'operations/private-market-watchlist'


class ReleaseCheckoutDepthTests(unittest.TestCase):
    def template_depth(self, filename):
        # Read only the with: block of the public checkout. The records checkout
        # has its own depth and must never satisfy the implementation contract.
        workflow = (TEMPLATES / filename).read_text()
        blocks = re.findall(
            r'^      - uses: actions/checkout@v4\n        with:\n((?:          [^\n]*\n)+)',
            workflow, re.MULTILINE)
        public = []
        for block in blocks:
            pairs = re.findall(r'^          ([\w-]+): ([^\n]+)$', block, re.MULTILINE)
            inputs = dict(pairs)
            self.assertEqual(len(pairs), len(inputs))
            if inputs.get('path') == 'implementation':
                public.append(inputs)
        self.assertEqual(len(public), 1)
        inputs = public[0]
        self.assertEqual(inputs['repository'], REPO)
        self.assertEqual(inputs['ref'], 'REPLACE_WITH_VALIDATED_40_CHARACTER_COMMIT')
        self.assertEqual(inputs['persist-credentials'], 'false')
        self.assertEqual(inputs.get('fetch-depth'), '2')
        return int(inputs['fetch-depth'])

    def release(self, fixture_type=PilotFixture, changed_path='docs/fixture-note.md'):
        fixture = fixture_type()
        self.addCleanup(fixture.close)
        # The merge and its second parent share this change. Only a diff
        # against the first parent sees it.
        path = fixture.source / changed_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('Isolated checkout-depth fixture.\n')
        git(fixture.source, 'add', '--', changed_path)
        fixture.tree = git(fixture.source, 'write-tree')
        fixture.policy = watchlist.sealed(fixture.policy['kind'],
                                         dict(fixture.policy['body'], release_tree=fixture.tree))
        return fixture, install_reuse(fixture)

    def checkout(self, fixture, origin, depth):
        destination = fixture.root / f'depth-{depth}'
        destination.mkdir()
        git(destination, 'init', '--quiet')
        git(destination, 'fetch', '--no-tags', '--depth', str(depth), origin.as_uri(), fixture.release)
        git(destination, 'checkout', '--detach', 'FETCH_HEAD')
        self.assertEqual(git(destination, 'rev-parse', '--is-shallow-repository'), 'true')
        self.assertEqual(git(destination, 'rev-parse', 'HEAD'), fixture.release)
        self.assertEqual(git(destination, 'rev-parse', 'HEAD^{tree}'), fixture.tree)
        fixture.source = destination
        return git(destination, 'show', '-s', '--format=%P', 'HEAD').split()

    def test_same_release_direct_and_reuse_at_both_depths(self):
        fixture, graph = self.release()
        origin = fixture.source
        reuse = dict(fixture.overrides)
        for depth in (1, self.template_depth('workflow.yml.template')):
            with self.subTest(depth=depth):
                parents = self.checkout(fixture, origin, depth)
                self.assertEqual(parents, [] if depth == 1 else graph.parents)
                fixture.overrides = {}
                direct = fixture.authority()
                direct.verify_release(fixture.policy['body'])
                self.assertFalse(direct.release_evidence['reused'])

                fixture.overrides = reuse
                monitor = fixture.authority()
                if depth == 1:
                    with self.assertRaisesRegex(watchlist.WatchlistError, '^RELEASE_NOT_VALIDATED$'):
                        monitor.issue()
                else:
                    monitor.issue()
                    self.assertTrue(monitor.release_evidence['reused'])
        self.assertEqual(fixture.provider_attempts, {})
        self.assertEqual(fixture.posts, 0)

    def test_proposal_accepts_reuse_at_its_own_template_depth(self):
        fixture, graph = self.release(ProposalFixture)
        parents = self.checkout(fixture, fixture.source, self.template_depth('proposal-workflow.yml.template'))
        self.assertEqual(parents, graph.parents)
        self.assertEqual(fixture.propose()['authority'], 'NONE_PENDING_OWNER_REVIEW')
        self.assertEqual(fixture.provider_attempts, {})
        self.assertEqual(fixture.posts, 0)

    def test_depth_two_rejects_either_incorrect_tested_parent(self):
        fixture, graph = self.release()
        self.checkout(fixture, fixture.source, 2)
        path = '/git/commits/' + '4' * 40
        for index in (0, 1):
            with self.subTest(parent=index):
                changed = deepcopy(graph.rows[path])
                changed['parents'][index]['sha'] = '9' * 40
                fixture.overrides['GET', 'api.github.com', '/repos/' + REPO + path] = (200, changed)
                with self.assertRaisesRegex(watchlist.WatchlistError, '^RELEASE_NOT_VALIDATED$'):
                    fixture.authority().verify_release(fixture.policy['body'])

    def test_depth_two_sees_ineligible_first_parent_change(self):
        path = 'scripts/fixture-check.py'
        fixture, graph = self.release(changed_path=path)
        self.checkout(fixture, fixture.source, 2)
        self.assertEqual(git(fixture.source, 'diff', '--name-only', graph.parents[0], 'HEAD'), path)
        self.assertEqual(git(fixture.source, 'diff', '--name-only', graph.parents[1], 'HEAD'), '')
        with self.assertRaisesRegex(watchlist.WatchlistError, '^RELEASE_NOT_VALIDATED$'):
            fixture.authority().verify_release(fixture.policy['body'])

    def test_exact_template_successors_recover_owning_ledger_bytes(self):
        import release_evidence_preservation as release
        import watchlist_activation_preservation as activation

        historical = activation.ledger()
        for template in release.DEPTH_TEMPLATES:
            raw = (release.ROOT / template).read_bytes()
            prior = release.preceding_bytes(template, raw)
            expected = (historical['replacements'][template]['new']
                        if template in historical['replacements'] else historical['additions'][template])
            with self.subTest(template=template):
                self.assertEqual(release.pin(prior), expected)
                self.assertEqual(len(raw) - len(prior), len(b'          fetch-depth: 2\n'))
                for changed in (raw.replace(b'path: implementation', b'path: another-source'),
                                raw.replace(b'fetch-depth: 2', b'fetch-depth: 0'), raw[:-1]):
                    with self.assertRaises(AssertionError):
                        release.preceding_bytes(template, changed)
