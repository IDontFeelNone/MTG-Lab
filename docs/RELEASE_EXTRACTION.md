# From a provider-shaped row to a conditional premise

[Extraction](../src/release_intelligence/extraction.py) takes one eligible row,
checks characteristics, and translates each complete ability into the
[observation grammar](RELEASE_RECOGNITION.md). The recognizer checks costs,
target classes, event bindings, duplicates and the resulting descriptor.
The extractor uses no names, roster entries, printing IDs or imported records
to infer behavior. Its grammar and the following examples are authored.
Passing the checks establishes compatibility with the
[conditional engine](RELEASE_DYNAMICS.md) only.

## Try a row

From the project root, using the project environment, run

```sh
PYTHONPATH=src python -B - <<'PY'
from release_intelligence.extraction import extract

row = dict(layout='normal', type_line='Artifact',
           oracle_text='Sacrifice a creature: This artifact deals 1 damage to any target.')
r = extract(row)
assert r['normalized'] == dict(types=['artifact'],
    abilities=['sacrifice creature: deal 1 to target any'])
assert r['descriptor']['abilities'] == [
    dict(op='damage', sacrifice='creature', target='any')]
assert extract(dict(row, oracle_text='sacrifice a creature: deal 1 to any target')) == r
land = dict(layout='normal', type_line='Land — Island', oracle_text='{T}: Add {U}.')
assert extract(land)['reason'] == 'implicit-land-ability'
assert extract(dict(row, oracle_text=row['oracle_text'] + '\nUnknown'))['status'] == 'partial'
PY
```

Only `recognized` carries a descriptor and a normalized premise. For
`partial`, `unsupported` and `conflict`, both are null. The reason is a
short code. No raw clause, label or isolated parsed ability is returned on
failure. A conflicting pair of parsed abilities survives as a diagnostic
even alongside an unknown line.

[The release reducer](../src/release_intelligence/inference.py) separately
checks membership and agreement across the complete printing group. The
single-row function cannot authorize a source, settle identity, overrule
disagreement, persist an approval or establish gameplay legality.

## Which characteristics matter here?

* Only normal, single-face rows qualify. The presence of `card_faces` always
  withholds the projection. A type line has at most 200 characters, exact
  capitalization, single spaces and at most one spaced em dash.
* Before the dash, the ordered base must be an enumerated combination of
  Artifact, Creature, Enchantment and Land. Snow and a leading Basic on Land
  are accepted within the restricted scope. There are no snow spending
  requirements or basic-status selectors in this slice. Legendary and World
  have additional state checks and are withheld.
* After the dash, each distinct label requires a compatible base. Elf,
  Treasure, Clue and Food survive as mechanical tags. The finite parent
  tables also cover subtypes such as Locus, Cave, Shrine, Powerstone and
  Squirrel that none of the supported effects query. Unknown spellings,
  misplaced types, repeated labels and incompatible parents withhold the
  row. Even a correctly spelled basic land subtype can supply an implicit
  ability. All five withhold the row, including in a longer subtype list.
* A creature needs printed integer toughness from 1 through 999. Supplied
  power must be a fixed integer from −999 through 999. Power never supplies
  toughness or a combat outcome. Creature stats on other types, loyalty and
  defense fall outside the profile.
* The optional `keywords` and `produced_mana` lists must agree as distinct
  sets with recognized keywords and potential mana kinds. For a palette,
  all five colors are potential outputs. A particular choice still requires
  the declared palette. Metadata cannot fill a missing ability.

## Text coverage and boundaries

[The translator](../src/release_intelligence/extraction_text.py) accepts one to
eight complete lines of at most 256 ASCII characters each and at most 2,048
characters total. A period ends a provider-style sentence. Persist and
Undying stand alone. A separate lowercase shorthand allows a sacrifice,
tap, untap or supported event before a colon. Both
`sacrifice creature: deal 1 to target any` and the article-bearing form in
the example compile through that shorthand. A typed self-reference must
match a supplied type. Proper names are never substituted.

| Component | Supported distinctions |
| --- | --- |
| Activation | Mana symbols including supported hybrids, tap, untap, life payment and specific sacrifice selectors |
| Production | Homogeneous lots, equal-size alternatives, any color, palette, selected population counts, loss following production |
| Triggers | Entry, death, sacrifice, graveyard movement of an artifact, tap changes, positive counters, life changes and draws |
| Outcomes | Draw, scry, mill, gain, loss, drain, damage, counters, creation of Treasure, Food, Clue or a plain 1/1 creature |
| Movement | Destruction, bounce, immediate blink, recovery to hand, return to the battlefield, Persist and Undying |
| Static effects | Tapped entry, team haste and selected token, life-gain and positive-counter replacements |

The engine counts Elves on the entire battlefield. A producer counting only
friendly Elves therefore fails extraction. Targeted and untargeted drains
have different choices. An optional instruction, extra outcome, timing
restriction, unsupported target qualifier or reminder cannot be stripped
to make an otherwise familiar sentence fit. Additional faces, arbitrary
keywords and variable characteristics need separate support.

## Checks

Run `PYTHONPATH=.:src:tests python -B -m unittest -v test_release_extraction`.
The [authored panel](../tests/test_release_extraction.py) includes a victim
chosen as the damage target before sacrifice. Its death places Undying and
a draw above the pending damage. It returns with a counter, the player draws,
and the old target reference fails. Other controls vary scope, metadata and
costs and recombine events with effects. Two mutation checks vary every
letter's case in selected reserved labels and insert qualifiers at each
position of four observations. These variants exercise rejection boundaries.
The panel provides no estimate of coverage on independent source material.
