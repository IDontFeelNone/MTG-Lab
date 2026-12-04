"""Original synthetic source fixtures; no live transport or actual card data."""
from copy import deepcopy
from datetime import datetime,timezone,timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import UUID

from market import watchlist as w
from market.watchlist_service import (SyntheticClock,IsolatedMarketBoundary,SyntheticHTTP,
    OperatingPermit,ScryfallWatchlistService,minimize,request_document,live_operation)
from market.watchlist_store import WatchlistStore
from market.watchlist_run import SyntheticGitHub,GitHubIssueDelivery,WatchlistMonitor,parse_subject_form

NOW=datetime(2026,12,4,7,17,tzinfo=timezone.utc)
EXCLUDED='EXCLUDED_ORACLE_ART_GAMEPLAY_SENTINEL_NEVER_RETAIN'


def subjects(count=10):
    return [w.subject(str(UUID(int=i+1)),('nonfoil','foil','etched')[i%3]) for i in range(count)]


def response(s,price='10',**changes):
    """Deliberately mixed response; older set label and unknown fields are original."""
    d=dict(object='card',id=s['provider_printing_id'],oracle_id=str(UUID(int=9000)),
        name='Original Research Printing '+s['provider_printing_id'][-3:],lang=s['language'],
        finishes=['nonfoil','foil','etched'],set='synthetic-older',collector_number='1',
        scryfall_uri='https://scryfall.com/card/synthetic/1/original',
        prices=dict(usd=price,usd_foil=price,usd_etched=price),released_at='1995-01-01',
        oracle_text=EXCLUDED,printed_text=EXCLUDED,image_uris={'normal':EXCLUDED},
        card_faces=[dict(oracle_text=EXCLUDED)],type_line=EXCLUDED,artist=EXCLUDED)
    d.update(changes)
    return (200,json.dumps(d).encode(),{'Content-Type':'application/json; charset=utf-8'})


class Fixture:
    def __init__(self,*,count=10,price='10',mode='OK'):
        self.temp=tempfile.TemporaryDirectory();self.clock=SyntheticClock(NOW)
        self.boundary=IsolatedMarketBoundary(self.temp,self.clock);self.subjects=subjects(count)
        self.permit=self.boundary.authorize(self.subjects,days=30)
        self.http=SyntheticHTTP(self.boundary,{s['provider_printing_id']:[response(s,price)] for s in self.subjects})
        self.remote=SyntheticGitHub(self.boundary);self.remote.mode=mode
        self.config=w.configuration(self.subjects,policy_id=self.permit.record['record_id'],now=NOW)
        self.store=WatchlistStore(self.permit);self.store.configure(self.config);self.restart()
    def restart(self):
        self.store=WatchlistStore(self.permit)
        self.service=ScryfallWatchlistService(self.permit,self.http)
        self.delivery=GitHubIssueDelivery(self.permit,self.remote)
        self.monitor=WatchlistMonitor(self.store,self.service,self.delivery)
    def prices(self,price,**changes):
        self.http.responses={s['provider_printing_id']:[response(s,price,**changes)] for s in self.subjects}
    def next(self,price='10',days=1):
        self.clock.now+=timedelta(days=days);self.prices(price)
    def close(self):self.temp.cleanup()


class Contracts(unittest.TestCase):
    def setUp(self):self.f=Fixture();self.addCleanup(self.f.close)
    def obs(self,price='10',s=None,offset=0,state='PRICED'):
        return w.observation(s or self.f.subjects[0],state=state,retrieved_at=NOW+timedelta(seconds=offset),
            policy_id=self.f.permit.record['record_id'],projection={'price':price if state=='PRICED' else None})

    def test_exact_subject_namespace_and_all_price_fields(self):
        for s in self.f.subjects:
            o=minimize(response(s)[1],s,NOW,self.f.permit.record['record_id'])['body']
            self.assertEqual(o['subject'],s);self.assertEqual(o['provider_field'],w.PRICE_FIELDS[s['finish']])
            self.assertIsNone(o['canonical_link']);self.assertEqual(o['price'],'10')
            self.assertNotIn('canonical_printing_id',s)
        for bad in ('named-card','oracle-id','PRINTING.ONE',str(UUID(int=1)).upper()+'x'):
            with self.subTest(bad=bad),self.assertRaises(w.WatchlistError):w.subject(bad)
        s=deepcopy(self.f.subjects[0]);s['canonical_printing_id']=s.pop('provider_printing_id')
        with self.assertRaises(w.WatchlistError):w.check_subject(s)

    def test_exact_request_headers_and_safe_size_tls(self):
        r=request_document(self.f.subjects[0]);self.assertEqual(r['method'],'GET')
        self.assertEqual(r['tls_minimum'],'TLSv1_2');self.assertEqual(r['headers']['Accept'],'application/json')
        self.assertIn('MTGLab-Watchlist',r['headers']['User-Agent']);self.assertEqual(r['response_byte_limit'],65536)
        self.assertEqual(r['url'],'https://api.scryfall.com/cards/'+self.f.subjects[0]['provider_printing_id'])

    def test_identity_language_finish_and_oracle_substitution_refuse(self):
        s=self.f.subjects[0]
        for changes,status in (({'id':str(UUID(int=9000))},'IDENTITY_MISMATCH'),
            ({'lang':'ja'},'LANGUAGE_MISMATCH'),({'finishes':['foil']},'UNSUPPORTED_FINISH'),
            ({'object':'error'},'IDENTITY_MISMATCH')):
            with self.subTest(changes=changes):
                o=minimize(response(s,**changes)[1],s,NOW,self.f.permit.record['record_id'])['body']
                self.assertEqual(o['state'],status);self.assertIsNone(o['price'])
        changed=deepcopy(s);changed['provider_printing_id']=str(UUID(int=9000))
        with self.assertRaises(w.WatchlistError):w.check_subject(changed)

    def test_null_absent_malformed_and_zero_are_distinct(self):
        s=self.f.subjects[0]
        for prices,status,value in (({'usd':None},'NULL_PRICE',None),({},'ABSENT_PRICE',None),
            ({'usd':'NaN'},'MALFORMED_PRICE',None),({'usd':'0'},'PRICED','0'),
            ({'usd':4.5},'MALFORMED_PRICE',None),({'usd':'1e4'},'MALFORMED_PRICE',None)):
            b=minimize(response(s,prices=prices)[1],s,NOW,self.f.permit.record['record_id'])['body']
            self.assertEqual((b['state'],b['price']),(status,value))

    def test_decode_limits_duplicates_utf8_nonfinite_and_safe_diagnostics(self):
        s=self.f.subjects[0]
        for raw in (b'x'*65537,b'\xff',b'{"id":1,"id":2}',b'{"x":NaN}',b'['*40+b']'*40):
            b=minimize(raw,s,NOW,self.f.permit.record['record_id'])['body']
            self.assertEqual(b['state'],'MALFORMED_RESPONSE');self.assertEqual(b['projection'],{})
            self.assertNotIn(EXCLUDED,json.dumps(b))

    def test_oversized_response_rejected_before_hashing_and_finish_fields_distinct(self):
        s=self.f.subjects[0];hashes=[];original=__import__('hashlib').sha256
        def bounded(raw=b'',*a,**kw):
            hashes.append(len(raw));return original(raw,*a,**kw)
        with patch('market.watchlist_service.hashlib.sha256',side_effect=bounded):
            b=minimize(b'x'*65537,s,NOW,self.f.permit.record['record_id'])['body']
        self.assertIsNone(b['source_sha256']);self.assertLessEqual(max(hashes),65536)
        for s in self.f.subjects[:3]:
            b=minimize(response(s,prices={'usd':'1','usd_foil':'2','usd_etched':'3'})[1],s,NOW,self.f.permit.record['record_id'])['body']
            self.assertEqual(b['price'],{'nonfoil':'1','foil':'2','etched':'3'}[s['finish']])

    def test_malformed_dimensions_policy_and_coherent_canonical_link_refuse(self):
        for finish in ([],{},None,1):
            with self.assertRaises(w.WatchlistError):w.subject(self.f.subjects[0]['provider_printing_id'],finish)
        for policy in ('APPROVED',1,None):
            with self.assertRaises(w.WatchlistError):w.observation(self.f.subjects[0],state='NULL_PRICE',retrieved_at=NOW,policy_id=policy)
        with self.assertRaises(w.WatchlistError):w.observation(self.f.subjects[0],state='NULL_PRICE',retrieved_at=NOW,policy_id=self.f.permit.record['record_id'],projection=[])
        r=self.obs();r['body']['canonical_link']={'canonical_printing_id':'printing.guessed'}
        with self.assertRaises(w.WatchlistError):self.f.store.put(w.sealed(r['kind'],r['body']))

    def test_timestamp_basis_unknown_update_not_release_time(self):
        b=minimize(response(self.f.subjects[0])[1],self.f.subjects[0],NOW,self.f.permit.record['record_id'])['body']
        self.assertEqual(b['retrieved_at'],'2026-12-04T07:17:00Z')
        self.assertIsNone(b['provider_price_updated_at']);self.assertNotIn('released_at',b)
        with self.assertRaises(w.WatchlistError):w.time('2026-12-04')

    def test_malformed_optional_permalink_and_unicode_labels_are_minimized(self):
        s=self.f.subjects[0]
        for uri in ('https://[malformed','https://scryfall.com/card/x\n@owner',
            'https://scryfall.com/card/x[mention]','https://other.example/card/x'):
            b=minimize(response(s,scryfall_uri=uri,name='\ud800')[1],s,NOW,self.f.permit.record['record_id'])['body']
            self.assertEqual(b['state'],'PRICED');self.assertNotIn('source_permalink',b['projection'])
            self.assertNotIn('name',b['projection'])

    def test_decimal_and_or_direction_precision_and_elapsed(self):
        base=self.obs('10.000000000001');current=self.obs('12.000000000001',offset=60)
        a=w.compare(current,base,w.thresholds());self.assertTrue(a['material'])
        self.assertEqual(a['absolute_change'],'2.000000000000');self.assertEqual(a['elapsed_seconds'],60)
        self.assertEqual(a['direction'],'increased')
        t={'absolute_usd':'3','percentage':'10','mode':'AND'}
        self.assertFalse(w.compare(current,base,t)['material']);t['mode']='OR'
        self.assertTrue(w.compare(current,base,t)['material'])
        self.assertEqual(w.compare(self.obs('8',offset=60),self.obs('10'),t)['direction'],'decreased')

    def test_zero_baseline_and_missing_never_fabricate_percent_or_price(self):
        for mode,expected in (('AND',False),('OR',True)):
            b=w.compare(self.obs('2',offset=1),self.obs('0'),{'absolute_usd':'1','percentage':'10','mode':mode})
            self.assertEqual(b['state'],'ZERO_BASELINE');self.assertIsNone(b['percentage_change'])
            self.assertEqual(b['material'],expected)
        b=w.compare(self.obs(state='NULL_PRICE',offset=2),self.obs(),w.thresholds())
        self.assertEqual(b['state'],'UNAVAILABLE');self.assertIsNone(b['absolute_change'])
        self.assertEqual(w.compare(self.obs(state='NULL_PRICE'),None,w.thresholds())['state'],'UNAVAILABLE')

    def test_incompatible_dimensions_and_time_reversal_refuse(self):
        with self.assertRaises(w.WatchlistError):w.compare(self.obs(offset=-1),self.obs(),w.thresholds())
        with self.assertRaises(w.WatchlistError):w.compare(self.obs(s=self.f.subjects[1]),self.obs(),w.thresholds())
        for field,value in (('currency','EUR'),('price_type','sale'),('provider_field','usd_foil')):
            r=deepcopy(self.obs());r['body'][field]=value;r=w.sealed(r['kind'],r['body'])
            with self.assertRaises(w.WatchlistError):w.compare(r,self.obs(),w.thresholds())

    def test_config_count_duplicates_overrides_policy_and_revision(self):
        for bad in (self.f.subjects[:9],subjects(26),self.f.subjects[:-1]+[self.f.subjects[0]]):
            with self.assertRaises(w.WatchlistError):w.configuration(bad,policy_id=self.f.permit.record['record_id'],now=NOW)
        sid=self.f.subjects[0]['subject_id'];t={'absolute_usd':'2','percentage':'5','mode':'OR'}
        cfg=w.configuration(self.f.subjects,policy_id=self.f.permit.record['record_id'],now=NOW,
            parent=self.f.config['record_id'],overrides={sid:t},interval_days=7)
        self.f.store.configure(cfg);self.assertEqual(self.f.store.state()['configs'],[self.f.config['record_id'],cfg['record_id']])
        with self.assertRaises(w.WatchlistError):self.f.store.configure(cfg)
        for interval in (0,8,True):
            with self.assertRaises(w.WatchlistError):w.configuration(self.f.subjects,policy_id=self.f.permit.record['record_id'],now=NOW,interval_days=interval)

    def test_mobile_form_generates_subjects_without_internal_auth_metadata(self):
        text='\n'.join(','.join((s['provider_printing_id'],s['finish'],s['language'])) for s in self.f.subjects)
        self.assertEqual(parse_subject_form(text),self.f.subjects)
        for bad in ('@owner approve',text+'\n'+text,'a'*8193):
            with self.assertRaises(w.WatchlistError):parse_subject_form(bad)

    def test_live_disabled_even_with_serialized_policy_or_approval_strings(self):
        for v in ('APPROVED',self.f.permit.record,{'LIVE':True,'approval':'Owner'}):
            with self.assertRaisesRegex(w.WatchlistError,'LIVE_DISABLED'):live_operation(v)
        with self.assertRaises(w.WatchlistError):OperatingPermit(self.f.permit.record)
        with self.assertRaises(w.WatchlistError):WatchlistStore(self.f.permit.record)
        self.f.permit.record['body']['scope']='PRODUCTION'
        with self.assertRaisesRegex(w.WatchlistError,'POLICY_INTEGRITY'):self.f.monitor.run()

    def test_expiry_revocation_and_authorized_subject_envelope(self):
        self.f.clock.now+=timedelta(days=31)
        with self.assertRaisesRegex(w.WatchlistError,'POLICY_EXPIRED'):self.f.monitor.run()
        self.f.clock.now=NOW;self.f.boundary.revoked=True
        with self.assertRaisesRegex(w.WatchlistError,'POLICY_REVOKED'):self.f.monitor.run()
        self.f.boundary.revoked=False
        cfg=w.configuration(subjects(11),policy_id=self.f.permit.record['record_id'],now=NOW,parent=self.f.config['record_id'])
        with self.assertRaisesRegex(w.WatchlistError,'OUT_OF_POLICY'):self.f.store.configure(cfg)
        with self.assertRaisesRegex(w.WatchlistError,'OUT_OF_POLICY'):
            self.f.service.collect(subjects(11)[-1],started=0,begin_attempt=lambda:None)


if __name__=='__main__':unittest.main()
