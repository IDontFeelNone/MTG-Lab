"""Provider-scoped market proposals and pure comparisons; no canonical authority."""
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import hashlib
import json
import re
from uuid import UUID

from card_rules_pilot import contract as documents
from .models import normalize_timestamp
from .intelligence import _decimal

VERSION = 'private-market-watchlist-v1'
SOURCE_REVIEW = 'sha256:' + hashlib.sha256(b'Scryfall-2026-12-04|e5ff5594d309cfd57a6ea62befc72a67397c68ead01f34ce588dc3863155a49e|5cd5801076fc60587a183de5ba57130ba9cb3334b4623e026c26c93a77c137c5|54bdf014cfcd4cd4d213efd9399d2392e197fb844eb3e2c2d603839c2c27162d|d4152798ebc9b3c2e74891ad8177456b7fccdb94fbb078895e46f2d143e11899').hexdigest()
PRICE_FIELDS = {'nonfoil':'usd', 'foil':'usd_foil', 'etched':'usd_etched'}
FIELDS = ('id','lang','finishes','name','set','collector_number','scryfall_uri','selected_price')
MAX_SUBJECTS = 25
OBSERVATION_STATES = ('PRICED','NULL_PRICE','ABSENT_PRICE','MALFORMED_PRICE','UNSUPPORTED_FINISH',
    'IDENTITY_MISMATCH','LANGUAGE_MISMATCH','MALFORMED_RESPONSE','RETRIEVAL_FAILED','RESTRICTED','RATE_LIMITED','DEFERRED')


class WatchlistError(ValueError):
    """Only stable safe codes cross this boundary; never response bodies/errors."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(value, code='INVALID_INPUT'):
    if not value: raise WatchlistError(code)


def owned(value, limit=131072):
    try: return json.loads(documents.owned(value, limit=limit))
    except (ValueError,TypeError,RecursionError,UnicodeError): raise WatchlistError('RESOURCE_OR_JSON_LIMIT') from None


def identity(domain, value):
    return 'sha256:' + hashlib.sha256(documents.owned({'domain':domain,'value':value},limit=1048576)).hexdigest()


def sealed(kind, body):
    value = owned(body,1048576)
    return dict(kind=kind, body=value, record_id=identity(kind,value))


def verify(record, kind=None):
    r=owned(record,1048576)
    require(type(r) is dict and set(r)=={'kind','body','record_id'},'RECORD_SHAPE')
    require(kind is None or r['kind']==kind,'RECORD_KIND')
    require(r==sealed(r['kind'],r['body']),'RECORD_INTEGRITY')
    return r


def stamp(value):
    try: return normalize_timestamp(value).isoformat().replace('+00:00','Z')
    except (ValueError,TypeError): raise WatchlistError('TIMESTAMP') from None


def time(value):
    try:
        require(type(value) is str and len(value)<=40,'TIMESTAMP')
        d=datetime.fromisoformat(value.replace('Z','+00:00'))
        require(stamp(d)==value,'TIMESTAMP')
        return d
    except (ValueError,TypeError): raise WatchlistError('TIMESTAMP') from None


def subject(provider_printing_id, finish='nonfoil', language='en'):
    require(type(provider_printing_id) is str and len(provider_printing_id)==36,'PRINTING_UUID')
    try: require(str(UUID(provider_printing_id))==provider_printing_id,'PRINTING_UUID')
    except ValueError: raise WatchlistError('PRINTING_UUID') from None
    require(type(finish) is str and finish in PRICE_FIELDS and type(language) is str and re.fullmatch('[a-z]{2,3}',language),'SUBJECT_DIMENSIONS')
    b=dict(kind='PROVIDER_PRINTING',provider='scryfall',provider_printing_id=provider_printing_id,finish=finish,language=language)
    return dict(b,subject_id=identity('provider-market-subject-v1',b))


def check_subject(value):
    require(type(value) is dict and set(value)=={'kind','provider','provider_printing_id','finish','language','subject_id'},'SUBJECT_SHAPE')
    require(value==subject(value['provider_printing_id'],value['finish'],value['language']),'SUBJECT_INTEGRITY')
    return owned(value)


def money(value):
    require(type(value) is str and len(value)<=40 and re.fullmatch(r'[0-9]{1,12}(\.[0-9]{1,12})?',value),'DECIMAL')
    try: result=_decimal(value,'watchlist amount',optional=False)
    except ValueError: raise WatchlistError('DECIMAL') from None
    return format(result,'f')


def thresholds(value=None):
    v={'absolute_usd':'1','percentage':'10','mode':'AND'} if value is None else owned(value)
    require(type(v) is dict and set(v)=={'absolute_usd','percentage','mode'} and v['mode'] in ('AND','OR'),'THRESHOLDS')
    return dict(absolute_usd=money(v['absolute_usd']),percentage=money(v['percentage']),mode=v['mode'])


def configuration(subjects, *, policy_id, now, parent=None, interval_days=1, global_thresholds=None, overrides=None):
    require(type(subjects) is list and 10<=len(subjects)<=MAX_SUBJECTS,'WATCHLIST_COUNT')
    subjects=[check_subject(s) for s in subjects]
    require(len({s['subject_id'] for s in subjects})==len(subjects),'DUPLICATE_SUBJECT')
    require(type(interval_days) is int and 1<=interval_days<=7,'INTERVAL')
    require(type(policy_id) is str and re.fullmatch('sha256:[0-9a-f]{64}',policy_id),'POLICY_ID')
    require(parent is None or type(parent) is str and re.fullmatch('sha256:[0-9a-f]{64}',parent),'CONFIG_PARENT')
    overrides={} if overrides is None else owned(overrides)
    require(type(overrides) is dict and len(overrides)<=25 and set(overrides)<={s['subject_id'] for s in subjects},'OVERRIDES')
    result=sealed('watchlist-configuration-v1',dict(configuration_id='owner-private-market-watchlist-v1',
        subjects=sorted(subjects,key=lambda s:s['subject_id']),
        policy_id=policy_id,source_review_id=SOURCE_REVIEW,created_at=stamp(now),parent=parent,
        interval_days=interval_days,thresholds=thresholds(global_thresholds),
        overrides={k:thresholds(v) for k,v in sorted(overrides.items())},authority='CONFIGURATION_IS_NOT_AUTHORIZATION'))
    owned(result,16384)
    return result


def check_config(value):
    r=verify(value,'watchlist-configuration-v1');b=r['body']
    try:
        expected=configuration(b['subjects'],policy_id=b['policy_id'],now=time(b['created_at']),parent=b['parent'],
            interval_days=b['interval_days'],global_thresholds=b['thresholds'],overrides=b['overrides'])
        require(r==expected,'CONFIGURATION_INTEGRITY')
    except (KeyError,TypeError): raise WatchlistError('CONFIGURATION_SHAPE') from None
    return r


def observation(s, *, state, retrieved_at, policy_id, source_digest=None, projection=None):
    s=check_subject(s);require(state in OBSERVATION_STATES,'OBSERVATION_STATE')
    require(type(policy_id) is str and re.fullmatch('sha256:[0-9a-f]{64}',policy_id),'POLICY_ID')
    projection={} if projection is None else owned(projection)
    require(type(projection) is dict and set(projection)<={'name','set','collector_number','source_permalink','price'},'PROJECTION_FIELDS')
    for k,v in projection.items():
        require(v is None or type(v) is str and len(v)<=160 and all(ord(c)>=32 for c in v),'PROJECTION_VALUE')
    price=money(projection['price']) if state=='PRICED' else None
    require(state=='PRICED' or projection.get('price') is None,'UNAVAILABLE_PRICE')
    require(source_digest is None or type(source_digest) is str and re.fullmatch('[0-9a-f]{64}',source_digest),'SOURCE_DIGEST')
    return sealed('provider-market-observation-v1',dict(subject=s,currency='USD',
        price_type='scryfall_daily_reference',provider_field=PRICE_FIELDS[s['finish']],state=state,price=price,
        retrieved_at=stamp(retrieved_at),provider_price_updated_at=None,timestamp_basis='RETRIEVAL_NOT_PROVIDER_UPDATE',
        source_url='https://api.scryfall.com/cards/'+s['provider_printing_id'],source_sha256=source_digest,
        projection_sha256=hashlib.sha256(documents.owned(projection)).hexdigest(),projection=projection,
        source_review_id=SOURCE_REVIEW,policy_id=policy_id,canonical_link=None,
        authority='PROVIDER_ASSERTION_NOT_CANONICAL_FACT_OR_EXECUTABLE_OFFER'))


def check_observation(value):
    r=verify(value,'provider-market-observation-v1');b=r['body']
    try:
        expected=observation(b['subject'],state=b['state'],retrieved_at=time(b['retrieved_at']),policy_id=b['policy_id'],
            source_digest=b['source_sha256'],projection=b['projection'])
        require(r==expected,'OBSERVATION_INTEGRITY')
    except (KeyError,TypeError): raise WatchlistError('OBSERVATION_SHAPE') from None
    return r


def compare(current, baseline, policy):
    current=check_observation(current);policy=thresholds(policy)
    if baseline is None:return dict(state='INITIAL_BASELINE' if current['body']['state']=='PRICED' else 'UNAVAILABLE',
        reference=None,absolute_change=None,percentage_change=None,material=False)
    baseline=check_observation(baseline);a,b=current['body'],baseline['body']
    require(all(a[k]==b[k] for k in ('subject','currency','price_type','provider_field','source_review_id')),'INCOMPATIBLE_COMPARISON')
    require(time(a['retrieved_at'])>=time(b['retrieved_at']),'TIMESTAMP_ORDER')
    result=dict(reference=baseline['record_id'],reference_time=b['retrieved_at'],current_time=a['retrieved_at'],
        elapsed_seconds=int((time(a['retrieved_at'])-time(b['retrieved_at'])).total_seconds()),material=False)
    if a['state']!='PRICED' or b['state']!='PRICED':return dict(result,state='UNAVAILABLE',absolute_change=None,percentage_change=None)
    with localcontext() as ctx:
        ctx.prec=50
        delta=Decimal(a['price'])-Decimal(b['price'])
        pct=None if Decimal(b['price'])==0 else delta/Decimal(b['price'])*100
        absolute=abs(delta)>=Decimal(policy['absolute_usd'])
        percentage=pct is not None and abs(pct)>=Decimal(policy['percentage'])
        material=delta!=0 and ((absolute and percentage) if policy['mode']=='AND' else (absolute or percentage))
        return dict(result,state='ZERO_BASELINE' if pct is None else 'COMPARABLE',
            absolute_change=format(delta,'f'),percentage_change=None if pct is None else format(pct.quantize(Decimal('0.000001')),'f'),
            direction='increased' if delta>0 else 'decreased' if delta<0 else 'unchanged',material=material)


def mobile_text(value):
    # No mentions, HTML, markdown links or executable source text from labels.
    return str(value).replace('@','＠').translate(str.maketrans({'<':'‹','>':'›','[':'(',']':')','`':"'"}))
