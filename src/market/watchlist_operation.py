"""Explicit production entry, proposal packaging and market-only recovery codec.

No authority is derived from this CLI, a configuration flag or environment. The
platform verifier requires a signed invocation AND an exact Owner review.
"""
import argparse
from datetime import timedelta
import json
from pathlib import Path
import sys

from . import watchlist as w
from .watchlist_authority import GitHubMarketAuthority,proposal
from .watchlist_pilot import PilotAuthority
from .watchlist_platform import ScryfallHTTPS,GitHubREST
from .watchlist_run import WatchlistMonitor,GitHubIssueDelivery,parse_subject_form
from .watchlist_service import ScryfallWatchlistService
from .watchlist_store import WatchlistStore,implementation_identity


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
    if configuration is not None:
        w.require(type(configuration)is dict and set(configuration)<={'subjects','thresholds','overrides','interval_days'},'CONFIGURATION_FIELDS')
        desired=configuration_from_policy(permit,previous,**configuration)
        keys=('subjects','thresholds','overrides','interval_days')
        if previous is None or any(desired['body'][k]!=previous['body'][k]for k in keys):store.configure(desired)
    elif previous is None:store.configure(configuration_from_policy(permit))
    service=ScryfallWatchlistService(permit,ScryfallHTTPS(permit))
    delivery=GitHubIssueDelivery(permit,GitHubREST(permit))
    return WatchlistMonitor(store,service,delivery).run()


def proposal_package(subject_text,*,now,platform):
    """Bot control job supplies independently read platform metadata automatically.

    This returns inert data only: submitting it, running this function or posting
    arbitrary issue text cannot issue a permit. Owner approval remains separate.
    """
    subjects=parse_subject_form(subject_text)
    p=proposal(subjects,effective_at=w.stamp(now),expires_at=w.stamp(now+timedelta(days=30)),**platform)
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
    package=proposal_package(subject_text,now=now,platform=fields)
    p=pilot_proposal(parse_subject_form(subject_text),workflow_id=workflow_id,
        effective_at=w.stamp(now),expires_at=w.stamp(now+timedelta(days=30)),**fields)
    summary=package['summary'].replace('Approval grants the exact policy only. Close this PR or request changes to revoke.',
        'Owner approval is checked at every run admission. To stop an active pilot: disable the workflow and separately cancel the active run. Stop remains pending until that run ends. PR closure or a negative review blocks later admission. A successful stop check may be followed by its single already-checked action.')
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


def main(argv=None):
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
