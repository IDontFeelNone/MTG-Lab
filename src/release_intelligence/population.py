"""Revisioned conditional knowledge. No private ingestion or admission privileges."""
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from card_intelligence.state_mana import model as m
from card_rules_pilot import contract
from query.engine import normalize_name
from research_knowledge import cards, discovery, document
from . import dynamics_schema as schema, recognition, roster


def pin(data):
    return 'sha256:' + sha256(contract.canonical(data)).hexdigest()


# Historical byte inventory remains owned and checked by the predecessor.
# Re-open the full closure on construction and at each request trust boundary.
def implementation():
    root = Path(__file__).parent
    paths = sorted(root.glob('*.py'))
    m.require(all(p.is_file() and not p.is_symlink() and p.stat().st_size <= 131072
                  for p in paths), 'INVALID_IMPLEMENTATION')
    return pin(dict(predecessor=discovery.implementation(),
                    files={p.name:sha256(p.read_bytes()).hexdigest() for p in paths}))


LOADED = implementation()


def refs(ability, existing):
    """Section-level conservative review leads, including generated procedures."""
    op, event = ability['op'], ability.get('on','')
    rules = set(existing.get(cards._family(ability), []))
    rules.update(('109','110','113','117','400','704'))
    if event:
        rules.update(('603','405','608'))
    elif op not in schema.STATIC:
        rules.update(('602','118'))
        if op != 'mana':
            rules.update(('405','608'))
    if op in schema.STATIC:
        rules.update(('611','613','614','616'))
    if ability.get('tap') or op in ('tap','untap','untap_all','haste'):
        rules.update(('107','302','702'))
    if op == 'mana' or 'cost' in ability:
        rules.update(('106','107','605'))
    if 'target' in ability or op == 'shrink_draw':
        rules.add('115')
    if op in ('token','treasure','food','clue') or 'token' in event:
        rules.update(('111','614','616'))
    if op in ('damage','counter','shrink_draw','undying','persist') or event == 'counter':
        rules.update(('120','122','614','616','702'))
    if op in ('drain','gain','lose','damage') or event in schema.LIFE or any(
            k in ability for k in ('loss','life')):
        rules.update(('119','614','616'))
    if op in ('draw','shrink_draw','mill') or 'draw' in event:
        rules.update(('121','401'))
    if 'sacrifice' in ability or op in ('blink','return','return_target','regrow','scry',
                                       'destroy','bounce','mill') or event:
        rules.update(('700','701'))
    if 'sacrifice' in event or ability.get('sacrifice') in ('food','clue','treasure'):
        rules.update(('111','205','701'))
    if 'enter' in event or op=='enter_tapped':
        rules.update(('603','614','616'))
    return rules


def _requirements(desc, review):
    families, dependencies, generated = set(), set(), set()
    # Object existence and state-based processing matter even for a token
    # with no abilities. Generated templates and initial tokens share these.
    dependencies.update(('109','110','205','400','704'))
    if 'creature' in desc['types']:
        dependencies.add('302')
    pending = list(desc['abilities'])
    while pending:
        a = pending.pop()
        families.add(cards._family(a))
        dependencies.update(refs(a, review))
        token = schema.token_name(a)
        if token and token not in generated:
            dependencies.add('111')
            if 'creature' in schema.TOKENS[token]['types']:
                dependencies.add('302')
            generated.add(token)
            pending.extend(schema.TOKENS[token]['abilities'])
    return sorted(families), sorted(dependencies), sorted(generated)


def _affected(deps, changes):
    # A changed child invalidates consumers of its aggregate, never an unrelated sibling.
    return any(k in changes or not changes.isdisjoint(document.ancestors(k)) for k in deps) or any(
        not set(deps).isdisjoint(document.ancestors(k)) for k in changes)


def _key(name):
    m.require(type(name) is str and 0 < len(name) <= 128 and not name.startswith('#')
              and name.strip() == name, 'INVALID_NAME')
    normalized = normalize_name(name)
    m.require(normalized and not normalized.startswith('#'), 'INVALID_NAME')
    return normalized


def _record(result, review):
    d = result['descriptor']
    if d:
        groups, dependencies, tokens = _requirements(d, review)
    else:
        groups, dependencies, tokens = [], [], []
    return dict(result, families=groups, depends=dependencies, tokens=tokens)


def _bind(rows, old, review):
    original = cards.descriptors()
    seen = {_key(name) for name in original}
    m.require(type(rows) is list and len(rows) <= 3500, 'POPULATION_LIMIT')
    out, n = {}, 0
    for row in rows:
        item = m.own(row, 8192)
        m.require(type(item) is dict, 'ROW')
        name = item.get('name')
        key = _key(name)
        m.require(key not in seen, 'AMBIGUOUS_CARD')
        seen.add(key)
        identity = pin(item)
        if name in old and old[name]['evidence'] == identity:
            out[name] = deepcopy(old[name])
        else:
            n += 1
            out[name] = dict(_record(recognition.recognize(item), review),
                             evidence=identity, origin='authored-observation')
    for name,d in original.items():
        if name in old:
            out[name] = deepcopy(old[name])
            continue
        result = dict(descriptor=d, status='recognized', exclusions=['historical-slice'],
                      gaps=[], observations=[])
        out[name] = dict(_record(result, review), evidence=pin(d),
                         origin='historical' if name in cards.HISTORICAL else 'pr282')
    return dict(sorted(out.items())), n


class Population:
    """One in-memory lineage. Revisions take a complete input, never a caller cache.

    Rows carry authored premises only. No persistent approvals. Keep a previous
    instance for rollback or reconstruct it from its original row set and inputs.
    """
    def __init__(self, rows=None, *, release='project-v1', unavailable=(), changes=()):
        self._refresh(roster.rows() if rows is None else rows, release, unavailable, changes, {})

    def revise(self, rows, *, release=None, unavailable=None, changes=None):
        self.check()
        dest = object.__new__(Population)
        dest._refresh(rows, self.release if release is None else release,
                      self.unavailable if unavailable is None else unavailable,
                      self.changes if changes is None else changes, self._records)
        return dest

    def _refresh(self, rows, release, unavailable, changes, old):
        m.require(implementation()==LOADED, 'RESTART_FOR_NEW_CODE')
        m.require(type(release) is str and 0<len(release)<=96, 'RELEASE')
        m.require(type(changes) in (tuple,list) and len(changes)<=256 and all(
            type(r) is str and len(r)<=32 and document._LABEL.fullmatch(r) for r in changes),
            'RULES')
        m.require(type(unavailable) in (tuple,list) and len(unavailable)<=256 and all(
            type(k) is str and 0<len(k)<=128 for k in unavailable), 'UNAVAILABLE')
        self.changes = tuple(sorted(set(changes)))
        self.unavailable = tuple(sorted(set(unavailable)))
        self.release = release
        self._records, self.recompiled = _bind(rows, old, cards.review_map())
        self._excluded = {}
        changed = set(changes)
        for name,r in self._records.items():
            gaps = list(r['gaps'])
            if _affected(r['depends'],changed):
                gaps.append('rule-review')
            gaps.extend('family/'+k for k in sorted(set(unavailable).intersection(r['families'])))
            if gaps or r['descriptor'] is None:
                self._excluded[name] = gaps
        self._revision = self._digest()

    def _digest(self):
        return pin(dict(implementation=LOADED, release=self.release, records=self._records,
                        excluded=self._excluded, unavailable=list(self.unavailable),
                        changes=list(self.changes)))

    def check(self):
        m.require(self._digest()==self._revision and implementation()==LOADED, 'STALE_POPULATION')
        return self._revision

    def descriptors(self):
        return {name:deepcopy(rec['descriptor']) for name,rec in self._records.items()
                if name not in self._excluded}

    def record(self, name):
        return deepcopy(dict(self._records[name], blocks=self._excluded.get(name,[])))

    def select(self, names):
        self.check()
        out, review = {}, cards.review_map()
        for name in names:
            if name in schema.TOKENS:
                families, deps, _ = _requirements(schema.TOKENS[name],review)
                deps.append('111')
                m.require(not set(families).intersection(self.unavailable)
                          and not _affected(deps,set(self.changes)), 'TOKEN_REVIEW')
            else:
                m.require(name in self._records and name not in self._excluded, 'NO_BINDING')
                out[name] = deepcopy(self._records[name]['descriptor'])
        if set(names).intersection(cards.HISTORICAL):
            cards.inventory()
        return schema.catalog(out)

    def report(self):
        enabled = self.descriptors()
        groups, obstacles = defaultdict(set), defaultdict(set)
        for name,r in self._records.items():
            if name in enabled:
                for a in enabled[name]['abilities']:
                    groups[cards._family(a)].add(name)
            else:
                for reason in self._excluded[name]:
                    obstacles[reason.split('/',1)[1] if reason[:1].isdigit() else reason].add(name)
        return dict(revision=self.check(), release=self.release, population=len(self._records),
                    available=len(enabled), abilities=sum(len(d['abilities']) for d in enabled.values()),
                    reusable=sum(len(ns)>1 for ns in groups.values()),
                    families={k:len(v) for k,v in sorted(groups.items())},
                    ranked=[dict(gap=k, subjects=len(ns), independently_unblocked=sum(
                        len(self._excluded[n])==1 for n in ns),
                        ability_exposure=sum(len(self._records[n]['descriptor']['abilities'])
                            if self._records[n]['descriptor'] else len(self._records[n]['observations'])
                            for n in ns)) for k,ns in sorted(obstacles.items(),
                                                           key=lambda kv:(-len(kv[1]),kv[0]))],
                    exclusions=dict(Counter(tag for r in self._records.values() for tag in r['exclusions'])),
                    authority='CONDITIONAL_ONLY')

    def delta(self, previous):
        before, after = previous.descriptors(), self.descriptors()
        new = after.keys()-before.keys()
        removed = before.keys()-after.keys()
        revised = [n for n in before.keys() & after.keys()
                   if self._records[n]!=previous._records[n]]
        return dict(previous=previous.check(), current=self.check(), gained=sorted(new),
                    gained_abilities=sum(len(after[n]['abilities']) for n in new),
                    lost=sorted(removed), revised=sorted(revised), recompiled=self.recompiled)


def study(rows=None):
    """Measured all-family ablation. Each withheld family is restored independently."""
    rows = roster.rows() if rows is None else rows
    full = Population(rows)
    results = []
    for family in ('paid-production','choice-production','self_enter-draw','self_enter-food',
                   'gain-counter','draw-gain','double_life','opponent_loss-gain'):
        limited = full.revise(rows, unavailable=[family])
        gaps = limited.report()['ranked']
        gap = next((r for r in gaps if r['gap']=='family/'+family),None)
        if gap is None:
            continue
        revised = limited.revise(rows,unavailable=[])
        m.require(revised.check()==full.check(), 'REBUILD_DISAGREEMENT')
        delta = revised.delta(limited)
        results.append(dict(gap, achieved=len(delta['gained']), abilities=delta['gained_abilities']))
    return dict(inventory=full.report(), ablations=results)
