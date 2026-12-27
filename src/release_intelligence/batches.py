"""Dry preparation for one Scryfall identity-only snapshot. Never a grant or write."""
from dataclasses import asdict
from research_knowledge.policy import _require
from .companion_scryfall import _Candidates
from .population import pin

FIELDS = ('oracle_id', 'name', 'layout', 'ordered_face_names',
          'printing_id', 'set', 'collector_number', 'lang')


def _preview(candidates, release, digest, *, size=25):
    """Only inside the identity-checked worker. Return counts, never cohort pins.

    Do not serialize _Candidates to an admission record. No provider writer
    can be selected on the basis of these unapproved identity projections.
    """
    _require(type(candidates) is _Candidates and type(size) is int and 1<=size<=25)
    pages, child = [], []
    held = used = 0
    for key,item in sorted(candidates.cards.items()):
        width = len(item.printings)
        if not 1<=width<=size:
            held += 1
            continue
        if used+width>size:
            pages.append(child)
            child, used = [],0
        # Every group binds the same release, all siblings and every selected
        # field. This transaction plan is distinct from factual authorization.
        child.append((pin(dict(source='scryfall',release=release,sha256=digest,fields=list(FIELDS),
                               parent=key,group=asdict(item))),width))
        used += width
    if child:
        pages.append(child)
    return dict(whole_groups=sum(map(len,pages)),oversize=held,batches=len(pages),
                first_eight_groups=sum(map(len,pages[:8])),
                first_eight_printings=sum(n for batch in pages[:8] for _,n in batch),
                deferred_groups=sum(map(len,pages[8:])))
