"""Explicit production entry, proposal packaging and market-only recovery codec.

No authority is derived from this CLI, a configuration flag or environment. The
platform verifier requires a signed invocation AND an exact Owner review.
"""
import argparse
import base64
from datetime import timedelta
import json
from pathlib import Path
import sys

from . import watchlist as w
from .watchlist_authority import GitHubMarketAuthority,proposal
from .watchlist_pilot import PilotAuthority
from .watchlist_platform import ScryfallHTTPS,GitHubREST,PlatformHTTP,API
from .watchlist_run import WatchlistMonitor,GitHubIssueDelivery,parse_subject_form
from .watchlist_service import ScryfallWatchlistService
from .watchlist_store import WatchlistStore,implementation_identity
from release_validation import MAX_RELEASE_REQUESTS

PROPOSAL_REQUEST_BUDGET=18+MAX_RELEASE_REQUESTS


def configuration_from_policy(permit,previous=None,*,thresholds=None,overrides=None,interval_days=None,subjects=None):
    p=permit.check(action='configure');clock=permit.boundary.clock
    result=w.configuration(p['subjects']if subjects is None else subjects,policy_id=permit.record['record_id'],now=clock.now,
        parent=None if previous is None else previous['record_id'],interval_days=p['interval_days']if interval_days is None else interval_days,
        global_thresholds=p['thresholds']if thresholds is None else thresholds,overrides=p['overrides']if overrides is None else overrides)
    permit.check(config=result,action='configure');return result


def run_verified(authority,configuration=None):
    """One native monitor; these adapters supply only verified external IO."""
    w.require(type(authority)in(GitHubMarketAuthority,PilotAuthority),'VERIFIED_PLATFORM_APPROVAL_REQUIRED')
    permit=authority.issue();store=WatchlistStore(permit)
    existing=store.state()['configs'];previous=store.read(existing[-1])if existing else None
    link = permit.record['body'].get('continuation')
    if link:
        w.require(previous is not None, 'HISTORY_REQUIRED')
    changing = previous is not None and previous['body']['policy_id'] != permit.record['record_id']
    if changing:
        w.require(link and previous['body']['policy_id'] == link['policy_id'], 'POLICY_MISMATCH')
    if configuration is not None:
        w.require(type(configuration)is dict and set(configuration)<={'subjects','thresholds','overrides','interval_days'},'CONFIGURATION_FIELDS')
    if previous is None or configuration is not None or changing:
        desired = configuration_from_policy(permit, previous, **(configuration or {}))
        keys = ('policy_id','subjects','thresholds','overrides','interval_days')
        if previous is None or any(desired['body'][k] != previous['body'][k] for k in keys):
            store.configure(desired)
    service=ScryfallWatchlistService(permit,ScryfallHTTPS(permit))
    delivery=GitHubIssueDelivery(permit,GitHubREST(permit))
    return WatchlistMonitor(store,service,delivery).run()


def proposal_package(subject_text,*,now,platform,expires_at=None):
    """Bot control job supplies independently read platform metadata automatically.

    This returns inert data only: submitting it, running this function or posting
    arbitrary issue text cannot issue a permit. Owner approval remains separate.
    """
    subjects=parse_subject_form(subject_text)
    p=proposal(subjects,effective_at=w.stamp(now),expires_at=expires_at or w.stamp(now+timedelta(days=30)),**platform)
    b=p['body'];summary=['# Proposed private market operation',
        'Review these exact proposal bytes before approving this bot-authored PR.',
        'Purpose: private Scryfall USD market observation; no trades or canonical admission.',
        'Effective: '+b['effective_at']+'; expiry: '+b['expires_at']+'. No automatic renewal.',
        'Cadence: every '+str(b['interval_days'])+' day(s); at most 25 subjects and 75 attempts/day, lower verified provider quota applies.',
        'Destination: '+b['storage']['repository']+' / '+b['storage']['branch'],
        'Digest issue: #'+str(b['recipient']['issue'])+'; email arrival requires separate verification.',
        'Retention through: '+b['retention_until']+'; no silent pruning.',
        'Recovery destination: '+w.mobile_text(b['recovery']['destination']),
        'Implementation: '+b['release_commit'],
        'Source review: '+b['source_review_id'],
        'Rate evidence: '+b['quota'].get('document_url','UNVERIFIED'),
        'Approval grants the exact policy only. Close this PR or request changes to revoke.',
        '', '| Exact Scryfall Printing | Finish | Language |','| --- | --- | --- |']
    for s in b['subjects']:summary.append('| '+s['provider_printing_id']+' | '+s['finish']+' | '+s['language']+' |')
    return {'proposal':p,'summary':'\n'.join(summary)+'\n',
        'files':['proposals/'+p['record_id'][7:]+'.json','proposals/'+p['record_id'][7:]+'.md']}


def closeout_instructions():
    return dict(automatic_renewal=False,automatic_deletion=False,
        on_expiry='STOP_ACQUISITION_AND_DELIVERY; retain bounded records until approved retention end',
        approaching_ceiling='REFUSE_NEW_WORK_WITHOUT_TRUNCATION; Owner closeout required',
        recovery='Explicitly authorized V2 package download to Owner Files/iCloud; verify integrity after restore in approved private destination',
        independent_backup='Private Git is not independent recovery; GitHub-only copies share a failure domain',
        deletion='Separate Owner decision must address working copies, private Git history, platform retention and recovery copies')


def pilot_proposal_package(subject_text,*,now,platform):
    """Generate exact pilot bytes/metadata automatically; never a grant."""
    from .watchlist_pilot import proposal as pilot_proposal
    fields=dict(platform);workflow_id=fields.pop('workflow_id')
    continuation = fields.pop('continuation', None)
    expiry = w.stamp(now + timedelta(days=30))
    if continuation is not None:
        expiry = continuation['previous']['expires_at']
        fields['retention_until'] = continuation['previous']['retention_until']
    package=proposal_package(subject_text,now=now,platform=fields,expires_at=expiry)
    p=pilot_proposal(parse_subject_form(subject_text),workflow_id=workflow_id,
        effective_at=w.stamp(now),expires_at=expiry,continuation=continuation,**fields)
    summary=package['summary'].replace('Approval grants the exact policy only. Close this PR or request changes to revoke.',
        'Owner approval is checked at every run admission. To stop an active pilot: disable the workflow and separately cancel the active run. Stop remains pending until that run ends. PR closure or a negative review blocks later admission. A successful stop check may be followed by its single already-checked action.')
    if continuation:
        threshold = p['body']['thresholds']
        summary += ('\nSignificance USD ' + threshold['absolute_usd'] + ' ' + threshold['mode']
                    + ' ' + threshold['percentage'] + '%'
                    + '\nContinue approved history from PR #' + str(continuation['pr'])
                    + ' at ' + continuation['head'] + '\nFrozen state ' + continuation['state_id']
                    + '\nDaily schedule 07:17 UTC, best effort. Scheduled actor ID ' + continuation['scheduled_actor_id']
                    + '\nOriginal expiry and retention cutoff preserved.\n')
    return dict(proposal=p,summary=summary,files=['proposals/'+p['record_id'][7:]+'.json','proposals/'+p['record_id'][7:]+'.md'])


def parse_settings(document):
    """Human settings omit hashes/authorization metadata; omitted fields use policy defaults."""
    w.require(type(document)is dict and set(document)<={'subjects','thresholds','overrides','interval_days'},'CONFIGURATION_FIELDS')
    value=dict(document)
    def subject(row):
        w.require(type(row)is dict and set(row)=={'printing_id','finish','language'},'SUBJECT_FORM')
        return w.subject(row['printing_id'],row['finish'],row['language'])
    if 'subjects'in value:
        w.require(type(value['subjects'])is list and 10<=len(value['subjects'])<=25,'WATCHLIST_COUNT')
        value['subjects']=[subject(s)for s in value['subjects']]
    if 'overrides'in value:
        rows=value['overrides'];w.require(type(rows)is list and len(rows)<=25,'OVERRIDE_BUDGET')
        overrides={}
        for row in rows:
            w.require(type(row)is dict and set(row)=={'printing_id','finish','language','absolute_usd','percentage','mode'},'OVERRIDE_FIELDS')
            sid=subject({k:row[k]for k in('printing_id','finish','language')})['subject_id']
            w.require(sid not in overrides,'DUPLICATE_SUBJECT')
            overrides[sid]=w.thresholds({k:row[k]for k in('absolute_usd','percentage','mode')})
        value['overrides']=overrides
    return value


def create_pilot_proposal(subject_text,*,source_root,control_root,settings,run_id,run_attempt,
        thresholds=None,interval_days=1):
    """Create data for separate Owner review, never an operating grant.

    Only the inactive, pinned proposal job calls this path. No proposal content
    is executed; no approval API or market dispatch is available here. Ambiguous
    mutations stop for reconciliation, without automatic retries or overwrites.
    """
    from . import watchlist_authority as a
    import subprocess
    w.require(a._id(run_id)and a._id(run_attempt),'PROPOSAL_INVOCATION')
    w.require(type(settings)is dict and set(settings)-{'continuation'}=={
        'repository_id','issue','validation_run','quota','retention_days','recovery_destination'},'PROPOSAL_SETTINGS')
    w.require(all(a._id(settings[k])for k in('repository_id','issue','validation_run')),'PROPOSAL_SETTINGS')
    w.require(type(settings['retention_days'])is int and 30<=settings['retention_days']<=366,'POLICY_PERIOD')
    w.documents.owned(settings,limit=8192)
    http=PlatformHTTP();base=API+'/repos/'+a.REPOSITORY
    def get(path):
        result=http.json('GET',base+path);w.require(type(result)is dict,'PROPOSAL_RESPONSE');return result
    def repository():
        repo=get('')
        w.require(repo.get('private')is True and str(repo.get('id'))==str(settings['repository_id'])
            and str(repo.get('owner',{}).get('id'))==a.OWNER_ID,'PRIVATE_DESTINATION_REQUIRED')
        try:
            w.require(int(http.response_headers['x-ratelimit-remaining'])>=PROPOSAL_REQUEST_BUDGET
                and int(http.response_headers['x-ratelimit-reset'])>a.utcnow().timestamp(),'PROPOSAL_QUOTA_UNAVAILABLE')
        except (KeyError,ValueError,TypeError):raise w.WatchlistError('PROPOSAL_QUOTA_UNAVAILABLE')from None
    def git(root,*args):
        result=subprocess.run(['git','-C',str(root),*args],capture_output=True,timeout=15)
        w.require(result.returncode==0,'PROPOSAL_CHECKOUT');return result.stdout.decode().strip()
    repository()
    control=git(control_root,'rev-parse','HEAD');w.require(a._sha(control),'PROPOSAL_CHECKOUT')
    w.require(not git(control_root,'status','--porcelain','--untracked-files=all'),'PROPOSAL_CHECKOUT')
    run=get('/actions/runs/'+str(run_id))
    w.require(str(run.get('id'))==str(run_id)and str(run.get('run_attempt'))==str(run_attempt)
        and run.get('event')=='workflow_dispatch'and run.get('head_sha')==control
        and run.get('path')=='.github/workflows/private-market-proposal.yml'
        and all(str((run.get(k)or{}).get('id'))==a.OWNER_ID and(run.get(k)or{}).get('type')=='User'
            for k in('actor','triggering_actor')),'PROPOSAL_OWNER_INPUT')
    w.require(get('/git/ref/heads/main').get('object',{}).get('sha')==control,'WORKFLOW_DRIFT')
    workflow=get('/actions/workflows/private-market-watchlist.yml')
    w.require(a._id(workflow.get('id'))and workflow.get('path')==a.WORKFLOW,'WORKFLOW_DRIFT')
    blob=get('/contents/'+a.WORKFLOW+'?ref='+control).get('sha')
    issue=get('/issues/'+str(settings['issue']))
    w.require(a._id(issue.get('id'))and issue.get('state')=='open'and'pull_request'not in issue,'DELIVERY_DESTINATION')
    now=a.utcnow();fields=dict(repository_id=settings['repository_id'],issue=settings['issue'],issue_id=issue['id'],
        release_commit=git(source_root,'rev-parse','HEAD'),release_tree=git(source_root,'rev-parse','HEAD^{tree}'),
        validation_run=settings['validation_run'],workflow_commit=control,workflow_blob=blob,workflow_id=workflow['id'],
        quota=settings['quota'],retention_until=w.stamp(now+timedelta(days=settings['retention_days'])),
        recovery_destination=settings['recovery_destination'],thresholds=thresholds,interval_days=interval_days)
    if 'continuation' in settings:
        link = settings['continuation']
        w.require(type(link) is dict and type(link.get('previous')) is dict
                  and {'effective_at','expires_at','retention_until'} <= set(link['previous']), 'CONTINUATION_SHAPE')
        old = link['previous']
        w.require(w.time(old['retention_until']) == w.time(old['effective_at']) + timedelta(days=settings['retention_days']),
                  'CONTINUATION_PERIOD')
        fields['continuation'] = link
    package=pilot_proposal_package(subject_text,now=now,platform=fields)
    p=package['proposal'];a.quota_checked(p['body']['quota'],p['body']['subjects'])
    w.require(w.time(p['body']['quota']['captured_at'])<=now,'SOURCE_QUOTA_UNVERIFIED')
    # Reuse the owning exact release/code/hosted-validation verifier, without
    # constructing a permit or treating proposal creation as authenticated approval.
    verifier=a.GitHubMarketAuthority('',source_root=source_root,record_root=control_root,policy_pr=1)
    verifier.api=http;verifier.verify_release(p['body'])
    tree=get('/git/commits/'+control).get('tree',{}).get('sha');w.require(a._sha(tree),'PROPOSAL_COMMIT')
    repository() # Current exact private destination before the first mutation.
    def post(path,body):
        try:
            result=http.json('POST',base+path,body);w.require(type(result)is dict,'PROPOSAL_RESPONSE');return result
        except w.WatchlistError:raise w.WatchlistError('PROPOSAL_CREATION_UNCERTAIN_RECONCILE_NO_RETRY')from None
    entries=[]
    for name,raw in zip(package['files'],(w.documents.owned(p,limit=32768),package['summary'].encode('utf-8'))):
        w.require(len(raw)<=32768,'PROPOSAL_BUDGET')
        result=post('/git/blobs',dict(content=base64.b64encode(raw).decode(),encoding='base64'))
        w.require(result.get('sha')==a.blob_id(raw),'PROPOSAL_BLOB')
        entries.append(dict(path=name,mode='100644',type='blob',sha=result['sha']))
    built=post('/git/trees',dict(base_tree=tree,tree=entries));w.require(a._sha(built.get('sha')),'PROPOSAL_COMMIT')
    committed=post('/git/commits',dict(message='Propose bounded private market policy '+p['record_id'],tree=built['sha'],parents=[control]))
    head=committed.get('sha');w.require(a._sha(head),'PROPOSAL_COMMIT')
    checked=get('/git/commits/'+head)
    w.require([r.get('sha')for r in checked.get('parents',[])]==[control]
        and checked.get('tree',{}).get('sha')==built['sha'],'PROPOSAL_COMMIT')
    for row in entries:
        item=get('/contents/'+row['path']+'?ref='+head)
        try:raw=base64.b64decode(item['content'],validate=False)
        except (KeyError,ValueError,TypeError):raise w.WatchlistError('PROPOSAL_BLOB')from None
        w.require(len(raw)<=32768 and item.get('sha')==row['sha']==a.blob_id(raw),'PROPOSAL_BLOB')
    branch='market-proposal/'+p['record_id'][7:]
    post('/git/refs',dict(ref='refs/heads/'+branch,sha=head))
    created=post('/pulls',dict(title='Review bounded private market policy',head=branch,base='main',body=package['summary'],draft=False))
    number=created.get('number');w.require(a._id(number),'PROPOSAL_PR')
    pr=get('/pulls/'+str(number))
    w.require(pr.get('user',{}).get('login')=='github-actions[bot]'and pr.get('user',{}).get('type')=='Bot'
        and pr.get('head',{}).get('sha')==head and str(pr.get('head',{}).get('repo',{}).get('id'))==str(settings['repository_id'])
        and pr.get('base',{}).get('ref')=='main'and pr.get('state')=='open'and not pr.get('draft'),'PROPOSAL_PR')
    return dict(policy_id=p['record_id'],proposal_commit=head,policy_pr=int(number),authority='NONE_PENDING_OWNER_REVIEW',
        url='https://github.com/'+a.REPOSITORY+'/pull/'+str(number))


def proposal_main(argv=None):
    import os
    parser=argparse.ArgumentParser(description='Create a bot proposal for separate authenticated Owner review')
    for name in('source-root','control-root','settings'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        w.require(args.settings.is_file()and not args.settings.is_symlink()and args.settings.stat().st_size<=8192,'PROPOSAL_SETTINGS')
        settings=json.loads(args.settings.read_bytes())
        text=os.environ.get('MTG_PROPOSAL_SUBJECTS','');w.require(len(text.encode())<=8192,'SUBJECT_FORM')
        thresholds=w.thresholds(dict(absolute_usd=os.environ.get('MTG_PROPOSAL_ABSOLUTE','1'),
            percentage=os.environ.get('MTG_PROPOSAL_PERCENTAGE','10'),mode=os.environ.get('MTG_PROPOSAL_MODE','AND')))
        result=create_pilot_proposal(text,source_root=args.source_root,control_root=args.control_root,settings=settings,
            run_id=os.environ.get('GITHUB_RUN_ID'),run_attempt=os.environ.get('GITHUB_RUN_ATTEMPT'),thresholds=thresholds,
            interval_days=int(os.environ.get('MTG_PROPOSAL_INTERVAL','1')))
        print(json.dumps(result));return 0
    except (w.WatchlistError,ValueError,UnicodeError)as error:
        print(json.dumps(dict(status='BLOCKED',code=error.code if isinstance(error,w.WatchlistError)else'PROPOSAL_SETTINGS')));return 2


def main(argv=None):
    argv=sys.argv[1:]if argv is None else argv
    if argv and argv[0]=='propose':return proposal_main(argv[1:])
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--record-root',type=Path,required=True)
    parser.add_argument('--policy-pr',type=int,required=True)
    parser.add_argument('--configuration',type=Path)
    # A token is passed through stdin rather than a command argument/log. It is
    # untrusted input until independently verified against fixed GitHub keys.
    args=parser.parse_args(argv)
    try:
        token=sys.stdin.read(16385).strip();w.require(0<len(token)<=16384,'PLATFORM_SIGNATURE')
        authority=PilotAuthority(token,source_root=args.source_root,record_root=args.record_root,policy_pr=args.policy_pr)
        configuration=None
        if args.configuration is not None:
            w.require(args.configuration.is_file()and not args.configuration.is_symlink()and args.configuration.stat().st_size<=8192,'CONFIGURATION_BUDGET')
            try:configuration=parse_settings(w.owned(json.loads(args.configuration.read_bytes()),8192))
            except (ValueError,UnicodeError):raise w.WatchlistError('CONFIGURATION_FIELDS')from None
        result=run_verified(authority,configuration)
        print(json.dumps({'status':result['status'],'implementation':implementation_identity(),'email_arrival':'NOT_ESTABLISHED'}))
        return 0
    except w.WatchlistError as error:
        print(json.dumps({'status':'BLOCKED','code':error.code,'authority':'MARKET_ONLY','email_arrival':'NOT_ESTABLISHED'}))
        return 2


if __name__=='__main__':sys.exit(main())
