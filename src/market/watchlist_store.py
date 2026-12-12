"""Bounded immutable records and atomic operational heads, separate from canonical."""
from contextlib import contextmanager
from copy import deepcopy
import fcntl
import json
import os
from pathlib import Path
import hashlib

from . import watchlist as w
from .watchlist_service import require_permit

STATE_BYTES=1048576
MAX_RECORDS=4096


def implementation_files():
    """Closed successor dependency inventory; predecessor source remains in Git."""
    return ('market/watchlist.py','market/watchlist_service.py','market/watchlist_store.py',
        'market/watchlist_run.py','market/models.py','market/intelligence.py',
        'market/__init__.py','card_rules_pilot/contract.py',
        'market/watchlist_authority.py','market/watchlist_platform.py','market/watchlist_operation.py','market/watchlist_pilot.py','release_validation.py')


def implementation_identity():
    root=Path(__file__).resolve().parents[1]
    return w.identity('watchlist-pilot-release-evidence-implementation-v5',{
        name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in implementation_files()})


class WatchlistStore:
    def __init__(self,permit):
        require_permit(permit)
        self.permit=permit;self.root=permit.boundary.root/'operations'
        from .watchlist_authority import ProductionPermit
        self.checkpoint=None
        if type(permit)is ProductionPermit:
            from .watchlist_platform import PrivateGitCheckpoint
            self.checkpoint=PrivateGitCheckpoint(permit)
        w.require(not self.root.is_symlink() and not (self.root/'records').is_symlink(),'STORE_PATH')
        self.root.mkdir(exist_ok=True);(self.root/'records').mkdir(exist_ok=True)

    def guard(self):
        require_permit(self.permit)
        w.require(self.root==self.permit.boundary.root/'operations','STORE_PATH')
        w.require(not any(p.is_symlink() for p in (self.root,self.root/'records',self.root/'state.json',self.root/'run.lock')),'STORE_PATH')
    @contextmanager
    def locked(self):
        self.guard()
        with (self.root/'run.lock').open('a+b') as stream:
            try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise w.WatchlistError('RUN_ALREADY_ACTIVE') from None
            try:yield
            finally:fcntl.flock(stream,fcntl.LOCK_UN)

    def state(self):
        self.guard();p=self.root/'state.json'
        if not p.exists():return dict(version=w.VERSION,configs=[],observations=[],previous={},material={},runs={},outbox={},attempts={},acquisition_restriction=None,last_request=None,last_run=None,last_success=None)
        value=w.verify(self._read(p,STATE_BYTES),'market-operational-head-v1')['body']
        return self._checked_history(value)

    def _predecessor(self, state):
        """The independently approved frozen head names all eligible historical records."""
        link = self.permit.record['body']['continuation']
        prior = state.get('predecessor', state)
        w.require(type(prior) is dict and 'predecessor' not in prior
                  and w.identity('market-operational-head-v1', prior) == link['state_id'],
                  'HISTORY_SUBSTITUTION')
        from .watchlist_pilot import _settled
        _settled(prior)
        return prior

    def _checked_history(self, state):
        policy = self.permit.record['body']
        if 'continuation' not in policy:
            return self._validate_state(state)
        prior = self._predecessor(state)
        old_id = policy['continuation']['policy_id']
        current_id = self.permit.record['record_id']
        self._validate_state(prior)
        if 'predecessor' in state:
            self._validate_state({k:v for k,v in state.items() if k != 'predecessor'})
            for key in ('configs','observations'):
                w.require(state[key][:len(prior[key])] == prior[key], 'HISTORY_SUBSTITUTION')
            for key in ('runs','outbox'):
                w.require(all(state[key].get(k) == v for k,v in prior[key].items()), 'HISTORY_SUBSTITUTION')
            w.require(all(state['attempts'].get(k,0) >= v for k,v in prior['attempts'].items())
                      and state['last_run'] >= prior['last_run'], 'HISTORY_SUBSTITUTION')
            w.require(len(state['configs']) == len(prior['configs']) + 1, 'CONFIG_PARENT')
            active = self.read(state['configs'][-1])
            require_permit(self.permit, config=active)
            w.require(active['body']['parent'] == prior['configs'][-1], 'CONFIG_PARENT')
        for rid in prior['configs']:
            config = w.check_config(self.read(rid))['body']
            w.require(config['policy_id'] == old_id, 'HISTORY_POLICY')
        latest = self.read(prior['configs'][-1])['body']
        w.require(all(latest[k] == policy[k] for k in ('subjects','thresholds','interval_days','overrides')),
                  'CONTINUATION_TERMS')
        observations = {}
        for i,rid in enumerate(state['observations']):
            observation = w.check_observation(self.read(rid))['body']
            observations[rid] = observation
            expected = old_id if i < len(prior['observations']) else current_id
            w.require(observation['policy_id'] == expected and observation['subject']['subject_id'] in policy['subject_ids'],
                      'HISTORY_POLICY')
        completed = []
        previous = {}
        charged = 0
        referenced = set()
        for rid,run in state['runs'].items():
            expected = old_id if rid in prior['runs'] else current_id
            w.require(run['config'] in (prior['configs'] if rid in prior['runs'] else state['configs'][-1:])
                      and bool(run['receipts']) == run['complete'], 'HISTORY_POLICY')
            for sid,oid in run['observations'].items():
                w.require(oid in observations and observations[oid]['policy_id'] == expected
                          and observations[oid]['subject']['subject_id'] == sid, 'HISTORY_SUBSTITUTION')
                referenced.add(oid)
            charged += sum(run['attempts'].values())
            for receipt_id in run['receipts']:
                receipt = w.verify(self.read(receipt_id),'watchlist-run-receipt-v1')['body']
                w.require(receipt['run_id'] == rid and receipt['policy_id'] == expected
                          and receipt['config_id'] == run['config']
                          and receipt['digest_id'] in state['outbox'], 'HISTORY_POLICY')
                completed.append((receipt['collected_at'], receipt['digest_id'], rid))
        w.require(len(referenced) == len(observations) == len(state['observations']), 'HISTORY_SUBSTITUTION')
        w.require(charged == sum(state['attempts'].values()), 'HISTORY_ACCOUNTING')
        w.require(set(state['outbox']) == {did for _,did,_ in completed}
                  and state['last_run'] == max(completed)[0], 'HISTORY_SUBSTITUTION')
        for _,did,rid in sorted(completed):
            digest = w.verify(self.read(did),'watchlist-digest-v1')['body']
            expected = old_id if did in prior['outbox'] else current_id
            run = state['runs'][rid]
            w.require(digest['policy_id'] == expected and digest['run_id'] == rid
                      and digest['config_id'] == run['config']
                      and digest['observations'] == sorted(run['observations'].values()), 'HISTORY_POLICY')
            for oid in digest['observations']:
                obs = observations[oid]
                if obs['state'] == 'PRICED':
                    previous[obs['subject']['subject_id']] = oid
            entry = state['outbox'][did]
            if entry['status'] == 'DELIVERED':
                receipt = self.read(entry['receipt'])['body']
                w.require(receipt['recipient'] == policy['recipient'], 'DELIVERY_DESTINATION')
        w.require(previous == state['previous'], 'HISTORY_SUBSTITUTION')
        return state

    def _validate_state(self,value):
        """Validate retained references before a recovery head can be published."""
        w.require(set(value)=={'version','configs','observations','previous','material','runs','outbox','attempts','acquisition_restriction','last_request','last_run','last_success'} and value['version']==w.VERSION,'STATE_SHAPE')
        w.require(len(value['observations'])<=2048 and len(value['configs'])<=128 and len(value['runs'])<=64 and len(value['outbox'])<=128,'STORE_BUDGET')
        for key in ('configs','observations'):
            for rid in value[key]:self.read(rid)
        for rid in (*value['previous'].values(),*value['material'].values()):
            w.require(rid in value['observations'],'BASELINE_NOT_RETAINED');w.check_observation(self.read(rid))
        confirmed={}
        for did,entry in value['outbox'].items():
            digest=self.read(entry['record_id']);w.require(did==digest['record_id'],'OUTBOX_INTEGRITY')
            if entry['status']=='DELIVERED':
                receipt=w.verify(self.read(entry['receipt']),'watchlist-delivery-receipt-v1')['body']
                w.require(receipt['digest_id']==did and receipt['status']=='ISSUE_READBACK_CONFIRMED','DELIVERY_RECEIPT_DRIFT')
                for sid,rid in digest['body']['advance_baselines'].items():
                    obs=w.check_observation(self.read(rid))['body']
                    w.require(obs['subject']['subject_id']==sid and obs['state']=='PRICED','BASELINE_INTEGRITY')
                    if sid not in confirmed or obs['retrieved_at']>=self.read(confirmed[sid])['body']['retrieved_at']:
                        confirmed[sid]=rid
        w.require(value['material']==confirmed,'UNCONFIRMED_MATERIAL_BASELINE')
        return value

    def _read(self,p,limit):
        w.require(p.is_file() and not p.is_symlink() and p.stat().st_size<=limit,'STORE_INTEGRITY')
        try:
            raw=p.read_bytes();value=json.loads(raw)
            w.require(raw==w.documents.owned(value,limit=limit),'STORE_INTEGRITY')
            return value
        except (ValueError,UnicodeError,RecursionError):raise w.WatchlistError('STORE_INTEGRITY') from None

    def read(self,rid):
        w.require(type(rid) is str and __import__('re').fullmatch('sha256:[0-9a-f]{64}',rid),'RECORD_ID')
        record=w.verify(self._read(self.root/'records'/(rid[7:]+'.json'),131072))
        w.require(record['record_id']==rid,'RECORD_ID_MISMATCH')
        return record

    def put(self,record):
        self.guard();r=w.verify(record)
        w.require(r['kind'] in ('provider-market-observation-v1','watchlist-configuration-v1',
            'watchlist-digest-v1','watchlist-run-receipt-v1','watchlist-delivery-receipt-v1'),'RECORD_KIND')
        if r['kind']=='provider-market-observation-v1':
            b=w.check_observation(r)['body'];policy=require_permit(self.permit)
            w.require(b['policy_id']==self.permit.record['record_id'] and b['subject']['subject_id'] in policy['subject_ids'],'OUT_OF_POLICY')
        if r['kind']=='watchlist-configuration-v1':require_permit(self.permit,config=w.check_config(r))
        return self._install(r)

    def _install(self, r):
        path=self.root/'records'/(r['record_id'][7:]+'.json');raw=w.documents.owned(r,limit=131072)
        w.require(not path.is_symlink(),'STORE_PATH')
        if path.exists():w.require(path.read_bytes()==raw,'IMMUTABLE_CONFLICT');return r['record_id']
        w.require(sum(1 for _ in (self.root/'records').iterdir())<MAX_RECORDS,'STORE_BUDGET')
        temporary=path.with_suffix('.next');w.require(not temporary.is_symlink(),'STORE_PATH')
        try:
            with temporary.open('wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
            try:os.link(temporary,path)
            except FileExistsError:w.require(path.read_bytes()==raw,'IMMUTABLE_CONFLICT')
            fd=os.open(path.parent,os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
        finally:
            if temporary.exists():temporary.unlink()
        return r['record_id']

    def commit(self,state):
        self.guard()
        raw=w.documents.owned(w.sealed('market-operational-head-v1',state),limit=STATE_BYTES)
        path=self.root/'state.json';temporary=self.root/'state.next'
        w.require(not temporary.is_symlink(),'STORE_PATH')
        try:
            with temporary.open('wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
            self.guard();os.replace(temporary,path)
            fd=os.open(self.root,os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
        finally:
            if temporary.exists():temporary.unlink()
        if self.checkpoint is not None:self.checkpoint.publish()

    def configure(self,config):
        require_permit(self.permit,config=config,action='configure')
        with self.locked():
            state=self.state();r=w.check_config(config)
            w.require(w.time(r['body']['created_at'])<=self.permit.boundary.clock.now,'FUTURE_CONFIGURATION')
            w.require(r['body']['parent']==(state['configs'][-1] if state['configs'] else None),'CONFIG_PARENT')
            w.require(not state['configs'] or w.time(r['body']['created_at'])>=w.time(self.read(state['configs'][-1])['body']['created_at']),'TIMESTAMP_ORDER')
            if 'continuation' in self.permit.record['body']:
                w.require(state['configs'] and 'predecessor' not in state, 'HISTORY_REQUIRED')
                state['predecessor'] = deepcopy(self._predecessor(state))
            self.put(r);state['configs'].append(r['record_id']);self.commit(state)
        return r['record_id']

    def export(self):
        """Canonical allowlisted synthetic recovery envelope; no filesystem crawl."""
        self.guard()
        with self.locked():
            state=self.state()
            ids=set(state['configs'])|set(state['observations'])
            for run in state['runs'].values():
                ids.update(run.get('receipts',[]))
            for entry in state['outbox'].values():
                ids.add(entry['record_id'])
                if entry.get('receipt'):ids.add(entry['receipt'])
            value=w.sealed('watchlist-synthetic-recovery-v1',dict(implementation=implementation_identity(),
                policy_id=self.permit.record['record_id'],state=state,records=[self.read(r) for r in sorted(ids)],
                scope='ISOLATED_MARKET_RECORDS_ONLY_NO_CREDENTIALS_OR_CANONICAL_ASSETS'))
            w.documents.owned(value,limit=1048576)
            return deepcopy(value)

    def restore(self,archive):
        w.require('continuation' not in self.permit.record['body'], 'PILOT_RECOVERY_REQUIRED')
        self.guard();r=w.verify(archive,'watchlist-synthetic-recovery-v1');b=r['body']
        w.require(b['policy_id']==self.permit.record['record_id'],'RECOVERY_POLICY')
        w.require(b['implementation']==implementation_identity(),'RECOVERY_IMPLEMENTATION')
        with self.locked():
            w.require(not (self.root/'state.json').exists(),'RESTORE_REQUIRES_EMPTY_STORE')
            w.require(len(b['records'])<=MAX_RECORDS,'STORE_BUDGET')
            for record in b['records']:self.put(record)
            self._validate_state(b['state'])
            self.commit(b['state']);self.state()

    def export_production(self):
        """Explicit V2 container; V1 envelope and its byte ceiling are unchanged."""
        self.guard()
        with self.locked():
            state=self.state();ids=set(state['configs'])|set(state['observations'])
            for run in state['runs'].values():ids.update(run.get('receipts',[]))
            for entry in state['outbox'].values():
                ids.add(entry['record_id'])
                if entry.get('receipt'):ids.add(entry['receipt'])
            body=dict(implementation=implementation_identity(),policy_id=self.permit.record['record_id'],
                state=state,records=[self.read(r)for r in sorted(ids)],
                scope='MARKET_ONLY_NO_CREDENTIALS_FACTUAL_OR_ORACLE_ASSETS')
            return production_recovery(body)

    def restore_production(self,archive):
        w.require('continuation' not in self.permit.record['body'], 'PILOT_RECOVERY_REQUIRED')
        self._restore_production(archive)

    def _restore_production(self,archive):
        self.guard();r=check_production_recovery(archive);b=r['body']
        w.require(b['policy_id']==self.permit.record['record_id'],'RECOVERY_POLICY')
        w.require(b['implementation']==implementation_identity(),'RECOVERY_IMPLEMENTATION')
        with self.locked():
            w.require(not(self.root/'state.json').exists(),'RESTORE_REQUIRES_EMPTY_STORE')
            historical = set()
            if 'continuation' in self.permit.record['body']:
                w.require('predecessor' in b['state'], 'HISTORY_REQUIRED')
                prior = self._predecessor(b['state'])
                historical.update(prior['configs'])
                historical.update(prior['observations'])
            for record in b['records']:
                if record['record_id'] in historical:
                    # Exact frozen IDs only. Normal writes still require current policy.
                    self._install(w.verify(record))
                else:
                    self.put(record)
            self._checked_history(b['state'])
            self.commit(b['state']);self.state()


RECOVERY_BYTES=8*1048576
RECOVERY_KIND='watchlist-production-recovery-v2'


def production_recovery(body):
    w.require(type(body)is dict and set(body)=={'implementation','policy_id','state','records','scope'},'RECOVERY_SHAPE')
    w.require(body['scope']=='MARKET_ONLY_NO_CREDENTIALS_FACTUAL_OR_ORACLE_ASSETS','RECOVERY_SCOPE')
    w.require(type(body['records'])is list and len(body['records'])<=MAX_RECORDS,'STORE_BUDGET')
    w.documents.owned(body['state'],limit=STATE_BYTES)
    ids=set()
    for record in body['records']:
        r=w.verify(record);w.documents.owned(r,limit=131072)
        w.require(r['kind']in ('provider-market-observation-v1','watchlist-configuration-v1',
            'watchlist-digest-v1','watchlist-run-receipt-v1','watchlist-delivery-receipt-v1'),'RECORD_KIND')
        w.require(r['record_id']not in ids,'RECOVERY_DUPLICATE');ids.add(r['record_id'])
    raw=w.documents.owned(dict(kind=RECOVERY_KIND,body=body),limit=RECOVERY_BYTES)
    value=dict(kind=RECOVERY_KIND,body=deepcopy(body),record_id='sha256:'+hashlib.sha256(raw).hexdigest())
    w.documents.owned(value,limit=RECOVERY_BYTES)
    return value


def check_production_recovery(value):
    w.require(type(value)is dict and set(value)=={'kind','body','record_id'}and value['kind']==RECOVERY_KIND,'RECOVERY_KIND')
    w.require(value==production_recovery(value['body']),'RECOVERY_INTEGRITY')
    return deepcopy(value)
