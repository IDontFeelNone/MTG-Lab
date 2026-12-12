"""Fixed public test identities. Git traffic terminates inside the fixture."""
import base64
import json
import subprocess
from contextlib import closing
from datetime import timedelta
import time
import unittest

from market import watchlist as w
from market.watchlist_operation import run_verified
from market import watchlist_platform
from market.watchlist_platform import record_git
from market_production_fixture import git
from test_market_watchlist_pilot import PilotFixture


BASE = 'https://github.com/IDontFeelNone/MTG-Lab-Operations'
REF = 'refs/heads/market-state'


def commit(root, message):
    git(root, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
        'commit', '--allow-empty', '-m', message)


class RecordCheckout(unittest.TestCase):
    def fixture(self):
        fixture = PilotFixture()
        self.addCleanup(fixture.close)
        return fixture

    def test_native_shallow_lifecycle_and_restart(self):
        for origin in (BASE, BASE + '.git'):
            with self.subTest(origin=origin), closing(PilotFixture()) as f:
                # Seed additional history so the native fetch really is shallow.
                for step in range(2):
                    commit(f.records, 'Original fixture ancestor ' + str(step))
                git(f.records, 'push', str(f.remote), 'HEAD:' + REF)
                workspace = f.root / 'runner'
                workspace.mkdir()
                git(workspace, 'clone', '--depth=1', f.source.as_uri(), 'control')
                git(workspace, 'clone', '--depth=2', f.source.as_uri(), 'implementation')
                f.source = workspace / 'implementation'
                git(f.source, 'checkout', '--detach', f.release)
                self.assertEqual(git(f.source, 'rev-parse', 'HEAD^{tree}'), f.tree)
                for attempt in (1, 2):
                    target = workspace / ('records' if attempt == 1 else 'fresh-records')
                    target.mkdir()
                    git(target, 'init')
                    git(target, 'remote', 'add', 'origin', origin)
                    git(target, 'config', '--local', 'gc.auto', '0')
                    # Checkout's temporary credential is gone before the monitor starts.
                    env = watchlist_platform.git_environment()
                    token = base64.b64encode(b'x-access-token:original-isolated-token').decode()
                    env.update(GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='http.' + origin + '.extraheader',
                               GIT_CONFIG_VALUE_0='AUTHORIZATION: basic ' + token)
                    subprocess.run(['git', '-C', str(target), 'fetch', '--no-tags', '--depth=2',
                                    'origin', '+' + REF + ':refs/remotes/origin/market-state'],
                                   env=env, capture_output=True, check=True, timeout=30)
                    git(target, 'sparse-checkout', 'disable')
                    subprocess.run(['git', '-C', str(target), 'config', '--local', '--unset-all',
                                    'extensions.worktreeConfig'], capture_output=True, check=False)
                    git(target, 'checkout', '-B', 'market-state', 'refs/remotes/origin/market-state')
                    f.records = target
                    self.assertEqual(git(target, 'rev-parse', '--is-shallow-repository'), 'true')
                    self.assertEqual(git(target, 'symbolic-ref', 'HEAD'), REF)
                    self.assertEqual(git(target, 'status', '--porcelain'), '')
                    f.attempt = attempt
                    result = run_verified(f.authority())
                    self.assertEqual(result['status'], 'SUCCESS' if attempt == 1 else 'REUSED_COMPLETE_RUN')
                    self.assertEqual(git(target, 'rev-parse', 'HEAD'), git(f.remote, 'rev-parse', REF))
                    state = json.loads((target / 'operations/state.json').read_bytes())['body']
                    self.assertEqual(len(state['material']), 10)
                    self.assertEqual(len(state['observations']), 10)
                    self.assertEqual(next(iter(state['outbox'].values()))['status'], 'DELIVERED')
                    self.assertEqual((sum(f.provider_attempts.values()), f.posts), (10, 1))
                self.assertEqual({p for p, _ in f.git_service.transactions}, {origin.removeprefix('https://github.com')})
                self.assertTrue(any(service == '/git-receive-pack' for _, service in f.git_service.transactions))

    def test_ambiguous_or_misdirected_configurations_refuse_before_transport(self):
        f = self.fixture()
        bad = ['https://github.com/Other/MTG-Lab-Operations', BASE + '-2', BASE[:-1],
               BASE.replace('MTG-Lab-', 'Other-MTG-Lab-'), BASE.replace('github.com', 'github.com.invalid'),
               BASE.replace('github.com', 'example.invalid'), BASE.replace('https:', 'http:'),
               'git@github.com:IDontFeelNone/MTG-Lab-Operations.git', f.remote.as_uri(),
               BASE.replace('github.com', 'fixture@github.com'), BASE.replace('.com', '.com:443'),
               BASE + '?x=1', BASE + '#x', BASE + '/', BASE + '/more', BASE.replace('/MTG', '/%4dTG'),
               'malformed', ' ' + BASE, BASE + ' ', BASE + '\t', BASE + '\n']
        for value in bad:
            with self.subTest(value=value):
                git(f.records, 'remote', 'set-url', 'origin', value)
                with self.assertRaisesRegex(w.WatchlistError, '^GIT_DESTINATION_DRIFT$'):
                    record_git(f.records, ('ls-remote',))
        git(f.records, 'remote', 'set-url', 'origin', BASE)
        for key, values in [('remote.origin.url', [BASE]), ('remote.origin.pushurl', [BASE + '/bad']),
                            ('remote.origin.pushurl', [BASE, BASE + '.git']),
                            ('url.https://example.invalid/.insteadOf', [BASE]),
                            ('url.https://example.invalid/.pushInsteadOf', [BASE]),
                            ('include.path', [str(f.root / 'extra.config')]),
                            ('http.followRedirects', ['true']), ('credential.helper', ['fixture'])]:
            with self.subTest(key=key):
                for value in values:
                    git(f.records, 'config', '--add', key, value)
                for operation in [('status', '--porcelain'), ('ls-remote',), ('push', '0' * 40, '1' * 40)]:
                    with self.assertRaisesRegex(w.WatchlistError, '^GIT_DESTINATION_DRIFT$'):
                        record_git(f.records, operation)
                git(f.records, 'config', '--unset-all', key)
                if key == 'remote.origin.url':
                    git(f.records, 'remote', 'set-url', 'origin', BASE)
        self.assertEqual(f.git_service.transactions, [])

    def test_wrong_branch_detached_and_concurrent_remote_revision(self):
        f = self.fixture()
        git(f.records, 'switch', '-c', 'another-branch')
        for ref in ['another-branch', '--detach']:
            git(f.records, 'checkout', ref)
            with self.assertRaisesRegex(w.WatchlistError, '^GIT_DESTINATION_DRIFT$'):
                f.authority().issue()
        self.assertEqual(f.git_service.transactions, [])
        git(f.records, 'switch', 'market-state')
        parent = git(f.records, 'rev-parse', 'HEAD')
        commit(f.records, 'Original concurrent update')
        concurrent = git(f.records, 'rev-parse', 'HEAD')
        git(f.records, 'push', str(f.remote), 'HEAD:' + REF)
        git(f.records, 'checkout', '-B', 'market-state', parent)
        commit(f.records, 'Competing fixture checkpoint')
        result = record_git(f.records, ('push', parent, git(f.records, 'rev-parse', 'HEAD')))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(git(f.remote, 'rev-parse', REF), concurrent)
        with self.assertRaisesRegex(w.WatchlistError, '^GIT_REVISION_CONFLICT$'):
            f.authority().issue()
        self.assertEqual((f.provider_attempts, f.posts), ({}, 0))

    def test_staged_unrelated_file_cannot_enter_first_accounting_push(self):
        f = self.fixture()
        (f.records / 'unrelated').write_text('Original staged fixture')
        git(f.records, 'add', 'unrelated')
        with self.assertRaisesRegex(w.WatchlistError, '^GIT_REVISION_CONFLICT$'):
            f.authority().issue()
        self.assertEqual(f.git_service.transactions, [])
        self.assertEqual((f.provider_attempts, f.posts), ({}, 0))

    def test_pre_effect_rechecks_destination_after_admission(self):
        f = self.fixture()
        authority = f.authority()
        permit = authority.issue()
        transactions = list(f.git_service.transactions)
        git(f.records, 'remote', 'set-url', '--push', 'origin', BASE + '/unexpected')
        with self.assertRaisesRegex(w.WatchlistError, '^GIT_DESTINATION_DRIFT$'):
            authority.before_effect(permit, 'acquire', '', {})
        self.assertEqual(f.git_service.transactions, transactions)
        self.assertEqual((f.provider_attempts, f.posts), ({}, 0))

    def test_bootstrap_checks_numeric_identity_and_private_visibility(self):
        with self.subTest('repository-id'), closing(PilotFixture()) as f:
            f.repo['id'] += 1
            with self.assertRaisesRegex(w.WatchlistError, '^PRIVATE_DESTINATION_REQUIRED$'):
                f.authority().issue()
            self.assertEqual(f.git_service.transactions, [])
        with self.subTest('visibility'), closing(PilotFixture()) as f:
            f.repo['private'] = False
            with self.assertRaisesRegex(w.WatchlistError, '^PRIVATE_DESTINATION_REQUIRED$'):
                f.authority().issue()
            self.assertEqual(f.git_service.transactions, [])


class WallClockFixture(PilotFixture):
    """The fixture date is fixed. TLS, Git, REST pacing and retries cost real time."""
    def __init__(self, count):
        self.clock_running = False
        super().__init__(count)
        self.anchor_time = time.monotonic()
        self.clock_running = True

    @property
    def now(self):
        if not self.clock_running:
            return self.anchor_date
        return self.anchor_date + timedelta(seconds=time.monotonic() - self.anchor_time)

    @now.setter
    def now(self, value):
        self.anchor_time = time.monotonic()
        self.anchor_date = value

    @property
    def elapsed(self):
        return time.monotonic() - self.start_time

    @elapsed.setter
    def elapsed(self, value):
        self.start_time = time.monotonic() - value

    def sleep(self, seconds):
        time.sleep(seconds)


class CheckoutTiming(unittest.TestCase):
    def test_full_75_attempts_on_one_300_second_assertion(self):
        with closing(WallClockFixture(25)) as f:
            for subject in f.subjects:
                key = subject['provider_printing_id']
                f.queues[key] = [(503, b'', {}), (503, b'', {}), f.provider[key]]
            start = time.monotonic()
            authority = f.authority()
            result = run_verified(authority)
            elapsed = time.monotonic() - start
            claims = authority.admission_claims
            self.assertEqual(claims['exp'] - claims['iat'], 300)
            self.assertLess(f.now.timestamp(), claims['exp'])
            self.assertEqual(result['status'], 'SUCCESS')
            self.assertEqual(sorted(f.provider_attempts.values()), [3] * 25)
            self.assertEqual(f.posts, 1)
            self.assertLessEqual(f.charged(), 925)
            self.assertEqual(git(f.remote, 'rev-parse', REF), git(f.records, 'rev-parse', 'HEAD'))
            print(json.dumps(dict(wall_seconds=round(elapsed, 3), assertion_margin=round(claims['exp']-f.now.timestamp(), 3),
                                  charged=f.charged(), provider=75, git_http_transactions=len(f.git_service.transactions))))
