"""Read-only CI evidence reuse. Any uncertainty selects the unchanged full gate.

Only a single, two-parent main merge of an already successful PR tree qualifies.
GitHub's job log supplies its actual checkout and existing writer receipt; no
caller receipt, cache, branch-head success or current PR merge ref substitutes.
"""
import base64
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import zlib

WORKFLOW = '.github/workflows/python-validation.yml'
V3_POLICY = 'isolated-admission-validation-budget-v3'
V3_FILES = (
    WORKFLOW, 'scripts/ci_merge_tree.py', 'requirements.txt', 'src/release_validation.py',
    'src/production_evidence/__init__.py', 'src/production_evidence/automatic_updates.py',
    'src/production_evidence/admission_validation_v2.py',
    'src/production_evidence/admission_validation_v3.py',
    'src/production_evidence/adapter.py', 'src/production_evidence/repository.py',
    'src/production_evidence/promotion_readiness.py',
    'src/production_evidence/identifier_resolution.py', 'src/production_evidence/candidate_review.py',
    'tests/publication_validation_regression.py', 'tests/fresh_discovery_policy.py',
    'tests/expanded_inputs.py', 'tests/expanded_validation.py',
    'tests/catalog_admission_helpers.py', 'tests/test_automatic_update_publication.py',
    'tests/test_automatic_update_owner_workflow.py', 'tests/test_phase_120_automatic_updates.py',
    'scripts/automatic_canonical_update.py', 'tests/historical_catalog.py',
)


def v3_identity(read):
    """Bind named policy dependencies in addition to the complete tested Git tree."""
    files = {name: hashlib.sha256(read(name)).hexdigest() for name in V3_FILES}
    data = json.dumps(dict(policy=V3_POLICY, files=files), sort_keys=True, separators=(',', ':'))
    return 'sha256:' + hashlib.sha256(data.encode()).hexdigest()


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


def high_risk(paths, *, policy=V3_POLICY):
    return any((policy == V3_POLICY and name in V3_FILES)
               or name in AUTHORITY_DOCUMENTS or name.startswith(HIGH_RISK_PREFIXES)
               or (name.startswith('src/schemas/') and Path(name).name in CANONICAL_SCHEMAS)
               or any(word in name.lower() for word in HIGH_RISK_WORDS) for name in paths)


def v3_decode(raw):
    """Recover the bounded expanded log from one timestamped GitHub or local frame."""
    require(type(raw) is bytes and len(raw) <= MAX_BYTES, 'invalid job log')
    lines = [re.sub(rb'^\d{4}-\S+Z ', b'', line) for line in raw.splitlines()]
    frame = [line for line in lines if line.startswith(b'expanded-log-v3 ')]
    require(len(frame) >= 3 and frame[-1] == b'expanded-log-v3 end', 'incomplete expanded log')
    header = re.fullmatch(rb'expanded-log-v3 begin ([1-9]\d{0,4}) ([a-f0-9]{64})', frame[0])
    require(header and int(header[1]) == len(frame)-2, 'expanded chunk count differs')
    chunks = []
    for index, row in enumerate(frame[1:-1], 1):
        chunk = row.removeprefix(f'expanded-log-v3 {index} '.encode())
        require(chunk != row and 0 < len(chunk) <= 3072
                and (index == len(frame)-2 or len(chunk) == 3072), 'invalid expanded chunk')
        chunks.append(chunk)
    encoded = b''.join(chunks)
    try:
        payload = base64.b64decode(encoded, validate=True)
        decoder = zlib.decompressobj()
        data = decoder.decompress(payload, 8 * 1024 * 1024 + 1)
    except (ValueError, zlib.error) as error:
        raise Inconclusive('invalid expanded encoding') from error
    require(base64.b64encode(payload) == encoded and decoder.eof and not decoder.unused_data
            and not decoder.unconsumed_tail and 0 < len(data) <= 8 * 1024 * 1024
            and hashlib.sha256(data).hexdigest().encode() == header[2], 'expanded digest differs')
    return data


def _v3_inventory(raw, workers):
    """Reconstruct assigned IDs from verbose rows, retaining intervening diagnostics."""
    marks = list(re.finditer(rb'^\{"expanded_worker":', raw, re.M))
    require(len(marks) == len(workers), 'missing or duplicated expanded worker')
    row = re.compile(rb'^(test_\w+) \((test_\w+(?:\.\w+)+)\)', re.M)
    outcome = re.compile(rb'(?: \.\.\. |^)(ok|expected failure|skipped ([\x22\x27]).+\2)$', re.M)
    seen = set()
    start = 0
    for mark, worker in zip(marks, workers):
        block = raw[start:mark.start()]
        start = mark.end()
        found = list(row.finditer(block))
        require(len(found) == worker['count'], 'expanded verbose inventory differs')
        names = []
        skipped = 0
        for i, item in enumerate(found):
            name = item[2].decode('ascii')
            require(name.endswith('.'+item[1].decode('ascii')) and name not in seen,
                    'duplicate or substituted expanded test')
            seen.add(name)
            names.append(name)
            end = found[i+1].start() if i+1 < len(found) else len(block)
            results = outcome.findall(block, item.end(), end)
            require(len(results) == 1, 'missing or duplicate expanded outcome')
            skipped += int(results[0][0].startswith(b'skipped '))
        encoded = json.dumps(names, separators=(',', ':')).encode()
        require(hashlib.sha256(encoded).hexdigest() == worker['assignment']
                and skipped == worker['skipped'], 'expanded assignment differs')
    require(not row.search(raw, start), 'unassigned expanded test')


def v3_report(raw, policy):
    """Check the retained nested execution record locally and on hosted readback."""
    require(type(raw) is bytes and len(raw) <= 8 * 1024 * 1024, 'invalid expanded log')
    summaries = re.findall(rb'^Ran (\d+) tests in (\d+(?:\.\d+)?)s$', raw, re.M)
    records = [json.loads(line) for line in raw.splitlines() if line.startswith(b'{"expanded_v3":')]
    require(len(summaries) == len(records) == 1, 'incomplete or ambiguous expanded discovery')
    report = records[0]['expanded_v3']
    count, suite = summaries[0]
    tests = int(count)
    skips = len(re.findall(rb'^.* \.\.\. skipped [^\r\n]+$', raw, re.M))
    outcome = ('OK (skipped=%d)' % skips if skips else 'OK').encode()
    workers = report['workers']
    require(report['implementation'] == policy
            and raw.endswith(b'\n\n' + outcome + b'\n')
            and 0 <= skips <= tests and tests > 0 and 0 < float(suite) < 7200
            and all(type(report[key]) is int and report[key] == expected for key, expected in
                    dict(skipped=skips, discovered=tests, executed=tests-skips, errors=0,
                         failures=0, reused=0, unresolved=0).items())
            and type(workers) is list and 1 <= len(workers) <= 3
            and all(type(w['count']) is int and w['count'] > 0
                    and type(w['exit']) is int and w['exit'] == 0 for w in workers)
            and sum(w['count'] for w in workers) == tests, 'expanded execution receipt differs')
    # Each worker's own log record must agree with the coordinator record.
    # Worker identity is positional in the ordered, complete assignment vector.
    emitted = [json.loads(line)['expanded_worker'] for line in raw.splitlines()
               if line.startswith(b'{"expanded_worker":')]
    require(len(emitted) == len(workers), 'missing or duplicated expanded worker')
    for i, (worker, original) in enumerate(zip(workers, emitted)):
        require(type(worker['worker']) is int and worker['worker'] == i
                and type(worker['skipped']) is int and 0 <= worker['skipped'] <= worker['count']
                and worker.get('catalog', 'expanded') == 'expanded'
                and type(worker['start']) is float and type(worker['end']) is float
                and 0 <= worker['end'] - worker['start'] < 7200
                and 'exit' not in original and dict(original, exit=0) == worker,
                'incompatible expanded worker')
    for field in ('assignment', 'binding'):
        require(all(type(w[field]) is str and re.fullmatch('[0-9a-f]{64}', w[field]) for w in workers)
                and len({w[field] for w in workers}) == len(workers),
                'missing or duplicated expanded binding')
    _v3_inventory(raw, workers)
    elapsed = max(w['end'] for w in workers) - min(w['start'] for w in workers)
    require(sum(w['skipped'] for w in workers) == skips and f'{elapsed:.3f}'.encode() == suite,
            'expanded worker accounting differs')
    return report, float(suite)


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
    if receipt.get('validation_budget', {}).get('policy') == V3_POLICY:
        data = v3_decode(raw.encode())
        report, suite = v3_report(data, receipt['validation_budget']['implementation_id'])
        require(hashlib.sha256(data).hexdigest() == nested['log_sha256']
                and report['discovered'] == count and report['skipped'] == nested['skipped']
                and suite == nested['suite_seconds'] and len(report['workers']) == nested['workers']
                and all(report[k] == nested[k] for k in ('ids', 'inputs'))
                and all(type(validation[k]) is type(nested[k]) and validation[k] == nested[k]
                        for k in ('ids', 'inputs', 'workers', 'suite_seconds', 'elapsed_seconds')),
                'expanded frame does not match the receipt')
    else:
        require(not any(x.startswith('expanded-log-v3 ') for x in lines)
                and not {'suite_seconds','ids','inputs','workers'}.intersection(nested),
                'unexpected expanded evidence in historical validation')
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


def _validation_policy(observed, validation_id, policy):
    receipt = observed['writer']
    budget, nested = receipt['validation_budget'], receipt['nested_discovery']
    elapsed = nested['elapsed_seconds']
    require(type(elapsed) in (int,float) and 0 < elapsed < 7200
            and observed['outer_tests'] >= 938
            and budget['policy'] == policy
            and budget['deadline_seconds'] == 7200 and budget['implementation_id'] == validation_id
            and abs(budget['remaining_seconds'] - (7200-elapsed)) < .001,
            'incompatible nested validation policy or implementation')
    if policy == V3_POLICY:
        require(type(nested['workers']) is int and 1 <= nested['workers'] <= 3
                and type(nested['suite_seconds']) in (float,int) and 0 < nested['suite_seconds'] <= elapsed
                and all(type(nested[k]) is str and re.fullmatch(r'[a-f0-9]{64}', nested[k])
                        for k in ('ids', 'inputs')), 'incompatible expanded execution')


def release_evidence(api, repository, commit, tree, parents, paths, run_id, *, validation_id):
    """Historical V2 public evidence. The successor operating release never calls this."""
    return _release_evidence(api, repository, commit, tree, parents, paths, run_id,
                             validation_id, 'isolated-admission-validation-budget-v2')


def release_evidence_v3(api, repository, commit, tree, parents, paths, run_id, *, validation_id):
    """No policy negotiation or downgrade on a V3 checkout."""
    return _release_evidence(api, repository, commit, tree, parents, paths, run_id,
                             validation_id, V3_POLICY)


def _release_evidence(api, repository, commit, tree, parents, paths, run_id, validation_id, policy):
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
        require(len(parents) == 2 and not high_risk(paths, policy=policy), 'release is ineligible for reuse')
        evidence = verify_merge(api, repository, commit, tree, parents, bind_attempt=True)
        legacy = {k:v for k,v in evidence.items() if k not in ('run_attempt','completed_at','merged_at')}
        require(scope.get('evidence') == legacy, 'claimed reuse differs from independently verified evidence')
        require(utc(evidence['merged_at']) <= utc(job['started_at']), 'release ran before merge')
    observed = evidence['validation']
    _validation_policy(observed, validation_id, policy)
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
        root = Path(__file__).resolve().parents[1]
        validation_id = v3_identity(lambda name: (root/name).read_bytes())
        _validation_policy(evidence['validation'], validation_id, V3_POLICY)
    except (Inconclusive, KeyError, ValueError, TypeError, AttributeError, OSError, urllib.error.URLError) as error:
        # Never emit credentials, signed redirect URLs or raw provider error bodies.
        detail = str(error) if isinstance(error, Inconclusive) else type(error).__name__
        return dict(full, reason='prior validation evidence inconclusive: ' + detail)
    return dict(full, full=False, reason='successful exact PR merge tree verified', evidence=evidence)

