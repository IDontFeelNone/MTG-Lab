# Release-Bound Rules and Real-Card Semantic Intelligence V1

Architecture v13 remains ACTIVE APPROVED and Decision 017 remains Accepted.
The [standing operation](KNOWLEDGE_INTAKE.md) still distinguishes original
mechanical methods, private source inspection, independent semantic review,
authenticated factual publication and gameplay. Each has its own evidence.
The following tools issue conditional findings only.

## Try the public examples

With the project dependencies on Python 3.12, start at the checkout root.

```sh
export PYTHONPATH=src
python -B -m release_intelligence kitchen
python -B -m release_intelligence clue
python -B -m release_intelligence draw
python -B -m release_intelligence payoff
python -B -m release_intelligence retained
python -B -m release_intelligence pairs
python -B -m release_intelligence feedback
python -B -m release_intelligence inventory
```

| Question | What to look for |
|---|---|
| Can the Cook fund a return and a new creature? | Gilded Goose spends the two supplied units and taps. Food pays Cauldron Familiar's return. Experimental Confectioner creates a creature before the return resolves. The Familiar then drains the opponent. After 14 edges life is 21 against 19. The pool and Food are gone. This is a finite line. |
| Can one Clue buy both a new attacker candidate and growth? | Two mana and one Clue place the draw below Ulvenwald Mysteries and Tireless Tracker consequences. After 10 edges the player has a new creature, a counter and one card drawn. One mana fails. |
| Is losing life relevant even during mana production? | Mana Confluence pays life. Vilis draws and Chasm Skulker gains a counter. A library of one is now empty. A second draw would not repeat this outcome. |
| Which quantities change together? | Sacrificing Brindle Boar with Boon Reflection grants eight life in one event. Hallowed Priest with Hardened Scales gets two counters. The number of life points does not count the triggers. |
| Can the retained tap fragment fund Port and a second expense? | With the stated assumptions, one additional mana leaves enough for Port. Two does not. The targeted opposing land can still produce mana in response. This comparison uses seven joined subjects and selects three by role. |
| Which purchases compete? | The pair experiment combines a retained Sol Ring production fragment with canonical costs. It reserves the same two colored units and two added colorless units across both proposals, so one payment can eliminate the other. |

See [the observation grammar](RELEASE_RECOGNITION.md), [transaction and timing model](RELEASE_DYNAMICS.md),
[private workflow](RELEASE_COMPANION.md) and [corrective review ledger](review/release/correction/README.md).
An observed path is existential under cooperative decisions. Apply any
listed omissions and the declared starting state before interpreting a result.
No conclusion covers omitted abilities, global legality, an adversarial opponent
or infinite repetition.

## Updating a population and asking a question

```python
from release_intelligence import insights, roster, search
from release_intelligence.population import Population

rows = roster.rows()
p = Population(rows, release='study-1')
q = insights.example('clue')
result = search.compare(q, population=p)
assert result['jointly']
assert search.verify(q, result['witness'], population=p) == result['final']
search.replay(q, result, result['report_id'], population=p)
changed = p.revise(rows, release='study-2', changes=['121.2'])
assert 'Thraben Inspector' in changed.delta(p)['lost']
assert 'Soulmender' in changed.descriptors()
```

Supply the full current population as a list or iterable at every revision.
The compiler streams blocks of 256 rows and rejects duplicate normalized
names across blocks. It admits at most 150,000 supplied records and 128 MiB
of canonical row bytes, with the original 8 KiB per-row limit. Both the
working index and the retained rollback snapshot consume memory proportional
to population size. These are ceilings, not guarantees on a particular host.
The query still uses the original board, reachable catalog, horizon and
work bounds. Revisions never replace the previous instance in place.

Use `p.instance(dict(card='Elvish Mystic', token=True))` for a copy's review
dependencies. Pass the actual objects to `select` when modeling copies.
Strings describe ordinary Card projections or built-in templates. Search,
verification and replay inspect all objects and token-reading goals before
they use a descriptor catalog. Changes to 111 reach all token-specific
predicates, payments and generated objects. The 704.5d disappearance check
is specific to token usage. An aggregate 704 change is still conservative.

Use the full current list at every revision. Omitted subjects disappear.
One authored record per normalized name avoids accidental reprint counting.
An explicit release label is a working version only. It supplies no source
authority. Private identities are reconciled separately inside the companion.
The process keeps earlier generations in memory. Roll back a research question
by selecting its original population and request. Reconstruct from a pinned
checkout and the original authored rows after restart. Rebuild from scratch
when software changes. There is no persistent inference cache.

All rows, including partial observations, participate in revision. Only
unchanged descriptors can be reused in an unchanged process. Rules under
review and unavailable families are rechecked across every record, including
the reachable token templates. Pass the complete current review set on
revision. An omitted argument retains the previous blocks. An explicit
empty list removes a scenario block and cannot create semantic acceptance.
The review references are conservative section selectors. They do not prove
that all exceptions or controller-specific rules have been modeled.
Recompute downstream reports after **any** revision. A verified earlier
witness cannot establish a result in a new revision, even when the change
turns out to be immaterial.

The deterministic solver uses the earlier first-hit graph with the new
transaction frontier. It replays concrete witnesses outside the graph and
checks the entire report on demand. A gap or resource stop withholds exact
totals, ranking and negative claims. This version may conservatively leave a
palette unknown where the narrower predecessor can discharge it. Use the
unchanged historical path for historical reports.

## Prioritizing the next observations

The `inventory` output counts exposed names and existing ability slices by
omission. The `study` output separately measures family withdrawal and
restoration. The `feedback` output measures an actual before/after change of
premises in this milestone. Entry trials start with a single arriving object
and test immediate activation before any pending entry trigger resolves.
These trials do not infer a route to play that object.

| Gap | Names / exposed slices | Next test and relative effort |
|---|---:|---|
| Conditional entry | 60 / 60 | Count the other lands, owner and timing conditions. Medium to high, potentially affects immediate funding on all 60. |
| Animation | 50 / 76 | Recompute types, control duration and expiry. High because modifiers can interact. |
| Combat | 42 / 48 | Requires a larger decision and timing model. High, outside this slice. |
| Cycling | 31 / 61 | Hand zone costs, discard and draw events. Medium. |
| Subtypes | 25 / 60 | Verify identity, subtype and controller predicates. Medium. |

These are ranked candidate exposures from authored exclusions. Overlap,
exceptions and missing evidence prevent a defensible interaction forecast
for these five groups. Recommendations grant no authority. Private source
study and independent verification would improve the evidence quality of all
of them. No language model is used by the classifier or search.
