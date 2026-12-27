"""One ephemeral whole-file operation per selected release. Public examples only."""
import hashlib
import io
import json

from card_intelligence.state_mana import model as m
from release_intelligence import companion_scryfall as crosswalk, inference
from release_intelligence.population import Population
from research_knowledge import document, population

# This manifest is installed with the processor. It is never selected by the
# caller or supplied as part of an input. No official or private record here.
from example_scope import SCOPE


def inspect(first, second=None):
    def open_release(blob):
        raw = bytes(blob)
        m.require(0 < len(raw) <= document.MAX_BYTES, 'SIZE')
        digest = hashlib.sha256(raw).hexdigest()
        m.require(digest in SCOPE, 'SOURCE')
        kind, day = SCOPE[digest]
        if kind == 'rules':
            return kind, document._parse(raw, day)
        m.require(kind == 'cards', 'SOURCE')
        index = population.analyze(io.BytesIO(raw), day)
        links = crosswalk._map(index, io.BytesIO(raw))
        counts = crosswalk._validate(links.report())
        outcome = inference._reduce(io.BytesIO(raw), links, release=digest)
        return kind, dict(census=counts, research=outcome)

    kind, item = open_release(first)
    if kind == 'cards':
        m.require(second is None, 'SOURCE')
        return item
    result = dict(structure=item.report())
    if second is not None:
        source, other = open_release(second)
        m.require(source == kind, 'SOURCE')
        p = Population()
        keys = {f's{i}':v['depends'] for i,v in enumerate(p._records.values())}
        impact = item.impact(other, keys)
        result.update(replacement=other.report(), affected=impact['affected'],
                      moves=impact['renumber_candidates'],
                      subjects_reviewed=sum(bool(x['impacted']) for x in impact['subjects'].values()))
    return result


def files(a, b):
    try:
        return json.dumps(inspect(a.to_py(), b.to_py() if b is not None else None))
    except Exception:
        return '{"error":"SOURCE"}'
