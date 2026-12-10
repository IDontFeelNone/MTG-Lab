"""Read-only CI evidence reuse. Any uncertainty selects the unchanged full gate.

Only a single, two-parent main merge of an already successful PR tree qualifies.
GitHub's job log supplies its actual checkout and existing writer receipt; no
caller receipt, cache, branch-head success or current PR merge ref substitutes.
"""
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

WORKFLOW = '.github/workflows/python-validation.yml'
DISCOVERY = 'Run python -m unittest discover -s tests -p "test_*.py" -v'
PUBLICATION = 'Real publication validation against disposable writer expansion'
MAX_BYTES = 4 * 1024 * 1024
MAX_REQUESTS = 6
SHA = re.compile(r'[0-9a-f]{40}')
# Existing authority/persistence boundaries, not a new admission classification.
# These require full post-merge validation even with an equivalent passing tree.
HIGH_RISK_PREFIXES = (
    '.github/', 'scripts/', 'data/', 'reference-reviews/', 'migrations/',
    'src/canonical', 'src/ingestion/', 'src/external_ingestion/', 'src/dataset_import/',
    'src/production_evidence/', 'src/repository/', 'src/acquisition/',
    'src/schemas/v2/', 'src/schemas/v3/',
    'src/gameplay_rules/source_evidence/',
)
HIGH_RISK_WORDS = ('permission', 'authorization', 'policy', 'admission', 'migration',
                   'recovery', 'rollback', 'persistence', 'snapshot', 'publication', 'release')
AUTHORITY_DOCUMENTS = {'docs/ARCHITECTURE.md', 'docs/DECISIONS.md', 'docs/GOVERNANCE.md',
                       'docs/AI_CONTRIBUTING.md', 'docs/GAMEPLAY_RULES_SOURCE_VERSIONING.md'}
CANONICAL_SCHEMAS = {'card.schema.json', 'printing.schema.json', 'set.schema.json',
                     'product.schema.json', 'product-version.schema.json', 'slot.schema.json',
                     'print-sheet.schema.json', 'pack-definition.schema.json', 'source-record.schema.json',
                     'normalized-source-record.schema.json', 'normalized-candidate-artifact.schema.json',
                     'parsed-record-artifact.schema.json', 'dataset-identity.schema.json', 'promotion-audit.schema.json'}


class Inconclusive(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Inconclusive(reason)


def sha(value):
    require(type(value) is str and SHA.fullmatch(value), 'invalid commit identity')
    return value


def utc(value):
    require(type(value) is str and value.endswith('Z'), 'missing evidence time')
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00'))


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, account=None, response=None):
        super().__init__()
        self.account, self.count = account, 0
        self.response = response

    def redirect_request(self, request, fp, code, message, headers, newurl):
        if self.response is not None:
            self.response(code, headers)
        self.count += 1
        require(self.count <= 2, 'log redirect budget exceeded')
        target = urllib.parse.urlsplit(newurl)
        require(target.scheme == 'https' and target.hostname and not target.username
                and not target.password and target.port in (None, 443)
                and (target.hostname == 'api.github.com' or target.hostname.endswith(
                    ('.blob.core.windows.net', '.actions.githubusercontent.com', '.githubusercontent.com'))),
                'unexpected GitHub log redirect')
        redirected = super().redirect_request(request, fp, code, message, headers, newurl)
        # Never forward the API credential to artifact/log storage.
        redirected.remove_header('Authorization')
        if self.account is not None:
            self.account(newurl)
        return redirected


class GitHub:
    def __init__(self, repository, token, *, before_request=None, response=None,
                 max_requests=MAX_REQUESTS, max_bytes=MAX_BYTES, handlers=(),
                 user_agent='MTG-Lab-CI-verifier'):
        require(type(repository) is str and re.fullmatch(r'[\w.-]+/[\w.-]+', repository),
                'invalid repository')
        require(bool(token), 'read-only Actions credential unavailable')
        self.root = 'https://api.github.com/repos/' + repository
        self.user_agent = user_agent
        self.token, self.requests = token, 0
        self.before_request, self.response = before_request, response
        self.max_requests, self.max_bytes = max_requests, max_bytes
        self.redirect = SafeRedirect(self.account, self.response)
        self.opener = urllib.request.build_opener(*handlers, self.redirect)

    def account(self, url):
        self.requests += 1
        require(self.requests <= self.max_requests, 'evidence request budget exceeded')
        if self.before_request is not None:
            self.before_request(url)

    def get(self, path, *, text=False):
        require(path.startswith('/') and not path.startswith('//'), 'invalid API path')
        self.account(self.root + path)
        self.redirect.count = 0
        request = urllib.request.Request(self.root + path, headers={
            'Authorization': 'Bearer ' + self.token, 'Accept': 'application/vnd.github+json',
            'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': self.user_agent})
        try:
            with self.opener.open(request, timeout=20) as response:
                if self.response is not None:
                    self.response(response.status, response.headers)
                raw = response.read(self.max_bytes + 1)
        except urllib.error.HTTPError as error:
            if self.response is not None:
                self.response(error.code, error.headers)
            raise
        require(len(raw) <= self.max_bytes, 'evidence response budget exceeded')
        return raw.decode('utf-8') if text else json.loads(raw)


def high_risk(paths):
    return any(name in AUTHORITY_DOCUMENTS or name.startswith(HIGH_RISK_PREFIXES)
               or (name.startswith('src/schemas/') and Path(name).name in CANONICAL_SCHEMAS)
               or any(word in name.lower() for word in HIGH_RISK_WORDS) for name in paths)


def log_evidence(raw):
    """Describe the real GitHub job log; duplicate/partial claims do not qualify."""
    require(type(raw) is str and len(raw.encode()) <= MAX_BYTES, 'invalid job log')
    lines = [re.sub(r'^\d{4}-\S+Z ', '', line).rstrip('\r') for line in raw.splitlines()]
    checkouts = [lines[i + 1] for i, line in enumerate(lines[:-1])
                 if line == '[command]/usr/bin/git log -1 --format=%H']
    require(len(checkouts) == 1, 'one actual checkout identity required')
    checkout = sha(checkouts[0])
    summary_rows = [(i,line) for i,line in enumerate(lines) if re.fullmatch(r'Ran \d+ tests? in [\d.]+s', line)]
    outcome_rows = [(i,line) for i,line in enumerate(lines) if re.fullmatch(r'OK(?: \(skipped=\d+\))?', line)]
    summaries, outcomes = [row[1] for row in summary_rows], [row[1] for row in outcome_rows]
    receipts = [json.loads(line) for line in lines if line.startswith('{"actual_writer_card_count"')]
    require(len(summaries) == len(outcomes) == 2 and len(receipts) == 1
            and re.fullmatch(r'Ran 1 test in [\d.]+s', summaries[1]) and outcomes[1] == 'OK',
            'complete discovery and one successful publication integration required')
    receipt_line = next(line for line in lines if line.startswith('{"actual_writer_card_count"'))
    positions = [summary_rows[0][0], outcome_rows[0][0], lines.index(receipt_line),
                 summary_rows[1][0], outcome_rows[1][0]]
    require(positions == sorted(set(positions)), 'discovery/publication log order differs')
    count = int(summaries[0].split()[1])
    require(count > 0, 'empty discovery is not validation')
    receipt = receipts[0]
    nested, validation = receipt['nested_discovery'], receipt['validation']
    require(receipt['actual_writer_card_count'] == 654 and receipt['simulated_platform_only'] is True
            and receipt['published_to'] == 'disposable_local_bare_remote', 'actual disposable writer required')
    require(sha(receipt['published_head']) == sha(receipt['readback_head']), 'publication readback mismatch')
    require(type(validation['exit_status']) is int and validation['exit_status'] == 0
            and type(nested['tests']) is int and type(validation['tests']) is int
            and nested['tests'] == count == validation['tests']
            and type(nested['skipped']) is int and 0 <= nested['skipped'] <= count
            and type(nested['log_sha256']) is str and re.fullmatch(r'[0-9a-f]{64}', nested['log_sha256'])
            and nested['log_sha256'] == validation['log_sha256'], 'nested validation mismatch')
    return checkout, {'outer_tests': count, 'outer_summary': summaries[0], 'outer_outcome': outcomes[0],
                      'writer': receipt}


def verify_merge(api, repository, commit, tree, parents, *, bind_attempt=False):
    """Return evidence only for the latest complete successful equivalent PR run."""
    base, head = parents
    prs = api.get('/commits/' + commit + '/pulls?per_page=100')
    require(type(prs) is list and len(prs) < 100, 'ambiguous associated PR inventory')
    selected = [p for p in prs if p.get('merged_at') and p.get('merge_commit_sha') == commit
                and p['head']['sha'] == head and p['base']['sha'] == base
                and p['base']['ref'] == 'main' and p['base']['repo']['full_name'] == repository]
    require(len(selected) == 1, 'single exact merged PR required')
    pr = selected[0]
    runs = api.get('/actions/workflows/python-validation.yml/runs?event=pull_request&head_sha='
                   + head + '&per_page=100')
    require(type(runs['total_count']) is int and 0 < runs['total_count'] < 100
            and len(runs['workflow_runs']) == runs['total_count'], 'complete PR run inventory required')
    run = max(runs['workflow_runs'], key=lambda row: row['id'])
    require(run['event'] == 'pull_request' and run['path'] == WORKFLOW and run['head_sha'] == head
            and run['repository']['full_name'] == repository and run['status'] == 'completed'
            and run['conclusion'] == 'success', 'latest PR validation is not successful')
    require(type(run['id']) is int and run['id'] > 0, 'invalid run identity')
    attempt = run.get('run_attempt')
    if bind_attempt:
        require(type(attempt) is int and attempt > 0, 'missing original attempt')
    attempt_path = '/attempts/' + str(attempt) if bind_attempt else ''
    jobs = api.get('/actions/runs/' + str(run['id']) + attempt_path + '/jobs?per_page=100')
    require(jobs['total_count'] == len(jobs['jobs']) and 0 < len(jobs['jobs']) < 100
            and all(j['status'] == 'completed' and j['conclusion'] == 'success' for j in jobs['jobs']),
            'incomplete or unsuccessful workflow jobs')
    tests = [j for j in jobs['jobs'] if j['name'] == 'test']
    require(len(tests) == 1, 'original test check required')
    job = tests[0]
    if bind_attempt:
        require(job.get('run_id') == run['id'] and job.get('run_attempt') == attempt,
                'original job belongs to a different run or attempt')
    require(utc(job['completed_at']) <= utc(pr['merged_at']), 'validation did not finish before merge')
    for name in (DISCOVERY, PUBLICATION):
        steps = [s for s in job['steps'] if s['name'] == name]
        require(len(steps) == 1 and steps[0]['status'] == 'completed'
                and steps[0]['conclusion'] == 'success', 'required validation step did not run')
    require(type(job['id']) is int and job['id'] > 0, 'invalid job identity')
    checkout, observed = log_evidence(api.get('/actions/jobs/' + str(job['id']) + '/logs', text=True))
    tested = api.get('/git/commits/' + checkout)
    require(tested['sha'] == checkout and tested['tree']['sha'] == tree
            and [p['sha'] for p in tested['parents']] == [base, head], 'tested merge tree or ancestry differs')
    result = dict(pr=pr['number'], run_id=run['id'], job_id=job['id'], tested_commit=checkout,
                tested_tree=tree, workflow_url='https://github.com/' + repository + '/actions/runs/' + str(run['id']),
                validation=observed)
    if bind_attempt:
        closing = api.get('/actions/runs/' + str(run['id']))
        require(all(closing.get(k) == run.get(k) for k in
                    ('id','run_attempt','head_sha','event','path','status','conclusion','repository')),
                'original run changed during verification')
        result.update(run_attempt=attempt, completed_at=job['completed_at'], merged_at=pr['merged_at'])
    return result


MAX_RELEASE_REQUESTS = 14  # ten API reads plus at most two redirects per job log


def release_evidence(api, repository, commit, tree, parents, paths, run_id, *, validation_id):
    """Verify a trusted push and, when eligible, independently reproduce its chain.

    No success is inferred from skipped steps or from a logged reuse claim.
    The caller supplies Git-derived release parents/paths and exact installed bytes.
    """
    sha(commit); sha(tree)
    require(type(run_id) is int and run_id > 0, 'invalid release run')
    run = api.get('/actions/runs/' + str(run_id))
    require(run.get('id') == run_id and run.get('head_sha') == commit
            and run.get('head_branch') == 'main' and run.get('event') == 'push'
            and run.get('path') == WORKFLOW and run.get('repository',{}).get('full_name') == repository
            and run.get('status') == 'completed' and run.get('conclusion') == 'success',
            'release is not a successful exact main push')
    attempt = run.get('run_attempt')
    require(type(attempt) is int and attempt > 0, 'missing release attempt')
    jobs = api.get('/actions/runs/' + str(run_id) + '/attempts/' + str(attempt) + '/jobs?per_page=100')
    require(jobs.get('total_count') == 1 and len(jobs.get('jobs',[])) == 1, 'incomplete release jobs')
    job = jobs['jobs'][0]
    require(type(job.get('id')) is int and job['id'] > 0 and job.get('name') == 'test'
            and job.get('run_id') == run_id and job.get('run_attempt') == attempt
            and job.get('status') == 'completed' and job.get('conclusion') == 'success',
            'release job binding differs')
    def step(name):
        rows = [s for s in job.get('steps',[]) if s.get('name') == name]
        require(len(rows) == 1 and rows[0].get('status') == 'completed', 'missing release step')
        return rows[0].get('conclusion')
    require(step('Verify validation scope') == 'success', 'scope verifier did not run')
    raw = api.get('/actions/jobs/' + str(job['id']) + '/logs', text=True)
    require(type(raw) is str and len(raw.encode()) <= MAX_BYTES, 'incomplete release log')
    lines = [re.sub(r'^\d{4}-\S+Z ', '', x).rstrip('\r') for x in raw.splitlines()]
    checkouts = [lines[i+1] for i,x in enumerate(lines[:-1]) if x == '[command]/usr/bin/git log -1 --format=%H']
    require(checkouts == [commit], 'release checkout differs')
    scopes = [json.loads(x) for x in lines if x.startswith('{') and '"schema_version"' in x
              and json.loads(x).get('schema_version') == 'ci-validation-scope-v1']
    require(len(scopes) == 1 and scopes[0].get('commit') == commit
            and scopes[0].get('tree') == tree and type(scopes[0].get('full')) is bool,
            'missing exact release scope')
    scope = scopes[0]
    if scope['full']:
        require(step(DISCOVERY) == step(PUBLICATION) == 'success', 'release validation did not run')
        checkout, observed = log_evidence(raw)
        require(checkout == commit, 'direct validation checkout differs')
        evidence = dict(tested_commit=commit, tested_tree=tree, validation=observed)
    else:
        require(step(DISCOVERY) == step(PUBLICATION) == 'skipped', 'incompatible reuse steps')
        require(len(parents) == 2 and not high_risk(paths), 'release is ineligible for reuse')
        evidence = verify_merge(api, repository, commit, tree, parents, bind_attempt=True)
        legacy = {k:v for k,v in evidence.items() if k not in ('run_attempt','completed_at','merged_at')}
        require(scope.get('evidence') == legacy, 'claimed reuse differs from independently verified evidence')
        require(utc(evidence['merged_at']) <= utc(job['started_at']), 'release ran before merge')
    observed = evidence['validation']
    receipt = observed['writer']
    budget, nested = receipt['validation_budget'], receipt['nested_discovery']
    elapsed = nested['elapsed_seconds']
    require(type(elapsed) in (int,float) and 0 < elapsed < 7200
            and observed['outer_tests'] >= 938
            and budget['policy'] == 'isolated-admission-validation-budget-v2'
            and budget['deadline_seconds'] == 7200 and budget['implementation_id'] == validation_id
            and abs(budget['remaining_seconds'] - (7200-elapsed)) < .001,
            'incompatible nested validation policy or implementation')
    closing = api.get('/actions/runs/' + str(run_id))
    require(closing == run, 'release run changed during verification')
    return dict(release_commit=commit, release_tree=tree, run_id=run_id, run_attempt=attempt,
                job_id=job['id'], reused=not scope['full'], evidence=evidence)


def decide(event_name, event, repository, commit, tree, parents, paths, api=None):
    full = dict(schema_version='ci-validation-scope-v1', full=True, commit=commit, tree=tree)
    if event_name != 'push':
        return dict(full, reason='PR and manual runs always execute full validation')
    if (event.get('ref') != 'refs/heads/main' or len(parents) != 2
            or event.get('before') != parents[0] or event.get('after') != commit):
        return dict(full, reason='direct, batched or unexpected main history requires full validation')
    if high_risk(paths):
        return dict(full, reason='authority, CI, import, persistence, recovery or release boundary changed')
    try:
        require(api is not None, 'Actions evidence unavailable')
        evidence = verify_merge(api, repository, sha(commit), sha(tree), [sha(p) for p in parents])
    except (Inconclusive, KeyError, ValueError, TypeError, OSError, urllib.error.URLError) as error:
        # Never emit credentials, signed redirect URLs or raw provider error bodies.
        detail = str(error) if isinstance(error, Inconclusive) else type(error).__name__
        return dict(full, reason='prior validation evidence inconclusive: ' + detail)
    return dict(full, full=False, reason='successful exact PR merge tree verified', evidence=evidence)

