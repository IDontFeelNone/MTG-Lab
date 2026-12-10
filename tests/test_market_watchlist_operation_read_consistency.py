"""Protocol feasibility probes, never operating grants or policy caches.

Use the actual production HTTPS client and original local services. A candidate
assembled from three separate GETs is data only. These tests record why a
candidate cannot be substituted for a coherent operation authorization.
"""
from copy import deepcopy
import unittest
from urllib.parse import urlsplit,parse_qs

from market import watchlist as w
from market import watchlist_authority as a
from market_production_fixture import ControlledProduction


class ReadConsistencyFixture(ControlledProduction):
    def __init__(self):
        self.race=None;self.review_rows=None;self.event_rows=None;self.trace=[];self.phase='bootstrap';self.pr_reads=0
        super().__init__(25)

    def route(self,method,host,path,raw):
        status,body=self._route(method,host,path,raw)
        self.trace.append(dict(method=method,host=host,path=path,status=status,phase=self.phase))
        return status,body

    def _route(self,method,host,path,raw):
        prefix='/repos/'+a.REPOSITORY
        if host=='api.github.com' and self.github_budget is not None and sum(h=='api.github.com'for _,h,_,_ in self.requests)>self.github_budget:
            return 403,{'message':'Original synthetic exhausted API quota'}
        parsed=urlsplit(path);query=parse_qs(parsed.query)
        if host=='api.github.com' and parsed.path==prefix+'/pulls/4':
            # Copy the actual response before the simulated concurrent change.
            self.pr_reads+=1
            body=deepcopy(self.pr)
            repo=deepcopy(self.repo);repo['full_name']=a.REPOSITORY
            body['base']['repo']=repo
            if self.race=='head':
                self.pr['head']['sha']='9'*40;self.race=None
                # Ordinary fast-forward pushes are not force-push events.
            elif self.race=='visibility':
                self.repo['private']=False;self.race=None
            elif self.race=='aba_force_push'and self.pr_reads==2:
                # A -> B -> A: the visible head returns to A, but the force-push
                # event still invalidates approval until explicitly reviewed.
                self.events.append(dict(id=30,event='head_ref_force_pushed',created_at=w.stamp(self.now)))
                self.race=None
            return 200,body
        if host=='api.github.com' and parsed.path==prefix+'/pulls/4/reviews':
            page=int(query.get('page',['1'])[0]);size=int(query.get('per_page',['100'])[0])
            rows=deepcopy(self.review_rows if self.review_rows is not None else [self.review])
            body=rows[(page-1)*size:page*size]
            if self.race=='review':
                negative=deepcopy(self.review);negative.update(id=7,state='CHANGES_REQUESTED')
                self.review_rows=[deepcopy(self.review),negative];self.race=None
                # The documented issue-events endpoint does not emit "reviewed".
            elif self.race=='dismissal':
                self.review['state']='DISMISSED';self.race=None
                self.events.append(dict(id=20,event='review_dismissed',created_at=w.stamp(self.now),
                    dismissed_review={'review_id':self.review['id']}))
            return 200,body
        if host=='api.github.com' and parsed.path==prefix+'/issues/4/events':
            page=int(query.get('page',['1'])[0]);size=int(query.get('per_page',['100'])[0])
            rows=self.events if self.event_rows is None else self.event_rows
            return 200,deepcopy(rows[(page-1)*size:page*size])
        return super().route(method,host,path,raw)


def read_three(authority):
    """The proposed three GETs; result is evidence data, not a grant."""
    return (authority.get('/pulls/4'),authority.get('/pulls/4/reviews?per_page=100'),
        authority.get('/issues/4/events?per_page=100'))


def pr_view(pr):
    b=pr['base'];r=b['repo']
    return dict(state=pr['state'],draft=pr['draft'],head=pr['head']['sha'],base=b['sha'],base_ref=b['ref'],
        repository_id=r['id'],private=r['private'],owner_id=r['owner']['id'],repository=r['full_name'],labels=pr['labels'])


def candidate_matches(rows,permit):
    pr,reviews,events=rows;p=permit.record['body'];view=pr_view(pr)
    if not(view['state']=='open'and not view['draft']and view['head']==p['approval']['commit']
            and view['repository_id']==12345 and view['private']is True and str(view['owner_id'])==a.OWNER_ID
            and view['repository']==a.REPOSITORY and view['base']==p['workflow_commit']):return False
    if {'market-suspended','market-revoked'}&{x['name']for x in view['labels']}:return False
    owner=[r for r in reviews if str((r.get('user')or{}).get('id'))==a.OWNER_ID
        and r.get('state')in('APPROVED','CHANGES_REQUESTED','DISMISSED')]
    if not owner:return False
    review=max(owner,key=lambda r:r['id'])
    if review['state']!='APPROVED'or review['commit_id']!=view['head']or review['id']!=p['approval']['review_id']:return False
    for event in events:
        if w.time(event['created_at'])<w.time(review['submitted_at']):continue
        if event['event']in('closed','head_ref_force_pushed'):return False
        if event['event']=='review_dismissed'and event['dismissed_review']['review_id']==review['id']:return False
    return True


def read_with_bookends(authority,permit):
    """Five-read diagnostic, not a production authorization implementation."""
    rows=read_three(authority)
    final_pr=authority.get('/pulls/4')
    final_reviews=authority.get('/pulls/4/reviews?per_page=100')
    if pr_view(rows[0])!=pr_view(final_pr)or rows[1]!=final_reviews:
        raise w.WatchlistError('INCONSISTENT_AUTHORITY_READS')
    w.require(candidate_matches(rows,permit),'OWNER_APPROVAL_REQUIRED')
    return rows


def read_with_event_bookend(authority,permit):
    rows=read_with_bookends(authority,permit)
    closing_events=authority.get('/issues/4/events?per_page=100')
    w.require(rows[2]==closing_events,'INCONSISTENT_AUTHORITY_READS')
    return rows


class OperationReadConsistency(unittest.TestCase):
    def fixture(self):
        f=ReadConsistencyFixture();self.addCleanup(f.close)
        authority=f.authority();permit=authority.issue()
        return f,authority,permit

    def test_three_read_head_and_visibility_counterexamples(self):
        f,authority,permit=self.fixture()
        for race in ('head','visibility'):
            pr,repo=deepcopy(f.pr),deepcopy(f.repo)
            f.race=race;start=len(f.requests);rows=read_three(authority)
            self.assertEqual(sum(h=='api.github.com'for _,h,_,_ in f.requests[start:]),3)
            self.assertTrue(candidate_matches(rows,permit))
            # The still-matching evidence does not establish the current state.
            if race=='head':self.assertNotEqual(f.pr['head']['sha'],rows[0]['head']['sha'])
            else:self.assertFalse(f.repo['private'])
            self.assertEqual(f.posts,0)
            self.assertFalse(any(h=='api.scryfall.com'for _,h,_,_ in f.requests))
            f.pr,f.repo=pr,repo

    def test_four_reads_still_miss_new_negative_review(self):
        f,authority,permit=self.fixture();f.race='review'
        rows=read_three(authority);final_pr=authority.get('/pulls/4')
        self.assertEqual(pr_view(rows[0]),pr_view(final_pr))
        self.assertTrue(candidate_matches(rows,permit))
        self.assertEqual(f.review_rows[-1]['state'],'CHANGES_REQUESTED')
        self.assertGreater(f.review_rows[-1]['id'],permit.record['body']['approval']['review_id'])
        self.assertEqual(rows[2],[])
        self.assertEqual(f.posts,0)

    def test_five_read_probe_rejects_each_observed_mutation(self):
        f,authority,permit=self.fixture()
        for race in ('head','visibility','review','dismissal'):
            saved=(deepcopy(f.pr),deepcopy(f.repo),deepcopy(f.review),deepcopy(f.events),deepcopy(f.review_rows))
            f.race=race
            with self.subTest(race=race),self.assertRaisesRegex(w.WatchlistError,'INCONSISTENT_AUTHORITY_READS'):
                read_with_bookends(authority,permit)
            f.pr,f.repo,f.review,f.events,f.review_rows=saved
        self.assertEqual(f.posts,0)

    def test_force_push_and_dismissal_are_not_ignored(self):
        f,authority,permit=self.fixture()
        f.events=[dict(id=21,event='head_ref_force_pushed',created_at=w.stamp(f.now))]
        self.assertFalse(candidate_matches(read_three(authority),permit))
        f.events=[];f.race='dismissal'
        self.assertFalse(candidate_matches(read_three(authority),permit))

    def test_paginated_negative_review_requires_complete_evidence(self):
        f,authority,permit=self.fixture()
        foreign=dict(id=10,user={'id':42,'type':'User'},state='COMMENTED',commit_id=f.proposal_head,submitted_at=w.stamp(f.now))
        negative=deepcopy(f.review);negative.update(id=500,state='CHANGES_REQUESTED')
        f.review_rows=[deepcopy(f.review)]+[dict(foreign,id=10+i)for i in range(99)]+[negative]
        rows=read_three(authority)
        self.assertEqual(len(rows[1]),100);self.assertTrue(candidate_matches(rows,permit))
        second=authority.get('/pulls/4/reviews?per_page=100&page=2')
        self.assertEqual(second,[negative])
        self.assertFalse(candidate_matches((rows[0],rows[1]+second,rows[2]),permit))
        # Production's existing bound refuses a full first page rather than
        # assuming it proves absence of another Owner review. It is preserved.
        with self.assertRaisesRegex(w.WatchlistError,'APPROVAL_SCAN_BUDGET'):authority.verify()

    def test_event_pagination_cannot_hide_revocation(self):
        f,authority,permit=self.fixture()
        neutral=dict(event='mentioned',created_at=w.stamp(f.now))
        f.event_rows=[dict(neutral,id=i+1)for i in range(100)]+[dict(id=101,event='closed',created_at=w.stamp(f.now))]
        rows=read_three(authority)
        self.assertTrue(candidate_matches(rows,permit))
        second=authority.get('/issues/4/events?per_page=100&page=2')
        self.assertFalse(candidate_matches((rows[0],rows[1],rows[2]+second),permit))
        with self.assertRaisesRegex(w.WatchlistError,'APPROVAL_SCAN_BUDGET'):authority.verify()

    def test_stable_five_read_probe_does_not_create_authority(self):
        f,authority,permit=self.fixture();start=len(f.requests)
        evidence=read_with_bookends(authority,permit)
        self.assertEqual(sum(h=='api.github.com'for _,h,_,_ in f.requests[start:]),5)
        from market.watchlist_service import require_permit
        with self.assertRaises(w.WatchlistError):require_permit(evidence)
        self.assertEqual(f.posts,0)

    def test_force_push_between_reads_requires_event_bookend_too(self):
        f,authority,permit=self.fixture();f.pr_reads=0;f.race='aba_force_push'
        rows=read_with_bookends(authority,permit)
        self.assertTrue(candidate_matches(rows,permit))
        self.assertEqual(f.events[-1]['event'],'head_ref_force_pushed')
        self.assertEqual(f.pr['head']['sha'],permit.record['body']['approval']['commit'])
        f.events=[];f.pr_reads=0;f.race='aba_force_push'
        with self.assertRaisesRegex(w.WatchlistError,'INCONSISTENT_AUTHORITY_READS'):
            read_with_event_bookend(authority,permit)
        self.assertEqual(f.posts,0)
