# Mechanical recognition of authored observations

The roster contains hypotheses about selected mechanics of named Cards.
Recognition answers a narrow question. Can the engine represent every stated
observation in this row? It has no way to determine whether the observations
are complete, current, authoritative or true of a particular printing.
A supported descriptor can be used for conditional analysis only. Recognition
confers no identity match, source authorization, canonical admission or
gameplay authority.

## Try an anonymous observation

Run from the project root with the project environment.

```sh
PYTHONPATH=src python - <<'PY'
from release_intelligence.recognition import recognize

row = dict(types=['artifact'], abilities=[
    'pay 1 life, tap: produce 1 of R/U',
    'when you sacrifice a clue: draw 1',
])
result = recognize(row)
assert result['status'] == 'recognized'
print(result['descriptor'])
row['abilities'][0] += ' only once per turn'
result = recognize(row)
assert result['status'] == 'partial' and result['descriptor'] is None
print(result['gaps'])
PY
```

Life is a cost in this example. In `tap: produce 1 of R/U and lose 1 life`
the life change follows production. The engine can therefore produce different
legal successors at low life. In the second run of the example, an unsupported
frequency restriction withholds the entire descriptor. The independently
parsed Clue trigger remains visible in the diagnostic observations.

## Input and result

`release_intelligence.recognition.recognize(row)` takes a bounded JSON object
with the following fields. Additional fields are rejected.

| Field | Meaning |
| --- | --- |
| `types` | Distinct lowercase labels, including at least one of land, artifact, creature and enchantment. The supported subtype labels require their associated type. |
| `abilities` | One to eight exact observation strings of up to 200 characters each. A string describes one event and effect, one activation or one static property. |
| `toughness` | Optional creature toughness from 1 through 999. Missing or null means unknown. |
| `name` | Optional display label up to 128 characters. Removing or changing a valid label leaves classification unchanged. The population layer separately checks label uniqueness. |
| `exclusions` | Optional list of up to 12 short scope tags. These are human review notes. The parser cannot derive abilities or enforce scenario restrictions from them. |

The algorithm copies the input within an 8 KiB limit. It checks types, then
parses the complete context and effect of each statement. The schema validates
each candidate and the resulting Card, including generated token references.
A malformed envelope can fail before any individual observations are read.

| Status | Meaning |
| --- | --- |
| `recognized` | All observations parsed, with a validated descriptor. |
| `partial` | Some observations parsed and at least one could not be represented. |
| `unsupported` | No usable observations, invalid input or failed composition. |
| `conflict` | Incompatible premises or a repeated claim, including a repeated choice with reordered colors. This takes precedence over a partial match. |

Only `recognized` returns a descriptor. Other results carry gaps. Individual
gaps use a zero-based observation index when available. Isolated parses in
`observations` are diagnostics. A repeated ability might be intentional, but
this grammar has no occurrence identifiers to disambiguate it.

## Controlled language

Exact spacing, punctuation and case matter. The vocabulary and accepted
combinations live in [recognition.py](../src/release_intelligence/recognition.py)
and [dynamics_schema.py](../src/release_intelligence/dynamics_schema.py).
The examples below are original analytical statements.

| Distinction | Examples |
| --- | --- |
| Costs joined by comma and space | `pay 2 B, tap, sacrifice self: draw 2` · `pay W/U W/U: draw 1` |
| Production and choice | `tap: produce 2 of C` · `tap: produce 1 of any color` · `tap: produce elves of G` |
| Scope of a trigger | `when this dies: persist` · `when another creature you control dies: create 1 treasure` |
| Captured event amount | `when you lose life: draw that many` · `when an opponent loses life: gain that much life` |
| Target and destination | `pay 2 C: blink target other creature tapped` · `pay 1 B, pay 2 life: regrow target creature` |
| Resource exchange | `sacrifice food: return self from your graveyard` · `when you sacrifice a clue: create 1 creature` |
| Static property | `enters tapped` · `double your life gain` · `one extra positive counter on your creatures` |

A slash separates alternatives. For a production amount above one, each
activation chooses a single kind for the whole lot. A price uses separate
space-delimited symbols and can contain supported hybrid symbols. Cost
components form one conjunction, paid in engine order. Quantities use
positive decimal integers up to 999, subject to the engine's own limits.
The nouns after `create` are singular even for larger quantities.
`regrow` moves a card from its owner's graveyard to hand. A graveyard
`return` moves it to the battlefield. A targeted drain requires a choice.
An untargeted drain applies to the other player in a two-player scenario.

The recognizer does not recover fragments by dropping clauses. Optional
effects, additional timing windows, unmodeled target restrictions, unknown
events and extra outcomes need explicit support before a sentence containing
them can compile. The separate source reducer has its own syntax and review
boundary. These examples say nothing about accuracy on source documents.

## Reading the named roster

[roster.py](../src/release_intelligence/roster.py) groups observations by
function. Slots in a color cycle associate labels with authored alternatives.
The parser neither imports the roster nor searches Card names. The same
statement can apply to many Cards, and distinct Cards can have identical
descriptors. Compare names, exact descriptor values and mechanical families
separately. A multi-event ability can contribute several observations.
Observation totals do not count printed abilities.

Use a settled initial state. Entry effects need an actual entry event in the
analysis. A starting permanent's tapped state is declared independently.
Examples of scope limits include the following.

* For `entry-payment` or `entry-condition`, restrict the scenario to positions
  where the entry decision is already settled and any new entry is irrelevant.
* For `unmodified-damage-only`, the life delta is the only observed consequence.
  Exclude prevention, redirection and damage-specific triggers.
* For `token-traits`, the ordinary creature token has toughness one. Avoid
  questions that depend on its name, subtype, color, power or combat abilities.
* For `creature-counters-only`, restrict positive counter events to creatures.
  For `created-tokens-only`, restrict token entries to creation.
* Omitted activated abilities, replacement effects, other faces and delayed
  effects can change reachable states. Discard conclusions that depend on
  an omitted effect. Even an empty exclusion list carries no completeness claim.

The expanded roster incorporates a separate review of specific earlier
omissions. Compare `roster.rows(expanded=False)` with `roster.rows()` to
inspect the added premises. Exclusion tags supplied directly to the recognizer
never add behavior.

## Reproduce the checks

```sh
PYTHONPATH=.:src:tests python -m unittest tests/test_release_recognition.py
```

The suite checks anonymous examples with hand-derived descriptors, name
ablation, cost and target changes, unresolved qualifiers, malformed inputs,
successor differences, and disjointness from the earlier roster. A successful
round trip on the authored roster establishes mechanical compatibility.
Independent held-out observations and human review are needed for broader
claims about accuracy.
