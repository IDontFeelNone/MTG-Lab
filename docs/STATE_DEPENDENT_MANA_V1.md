# Composable State-Dependent Mana Intelligence V1

**Scope.** Given a finite hypothetical population and a pending mechanical
definition, which objects contribute, how much gross mana could result, and
what is still unknown? This consumer answers that question without executing
a card, choosing a color, tapping anything or paying a cost. All examples are
original project hypotheses. They establish no real-card semantics or
population-wide coverage.

## Reproduce the example

Run from the checkout root with installed project dependencies.

```sh
export PYTHONPATH=src
request=tests/fixtures/state_mana_v1/example.json
python -m card_intelligence.state_mana evaluate "$request" > /tmp/mana-report.json
python -m json.tool /tmp/mana-report.json
```

Record the report ID at creation in an independent review record. Replay with
the original request and that retained ID as the shell variable EXPECTED_ID.

```sh
python -m card_intelligence.state_mana replay "$request" /tmp/mana-report.json --expected-id "$EXPECTED_ID"
```

The example asks for occurrences of a hypothetical chosen color in mana costs
of controlled battlefield objects. Object a contributes two green symbols
at positions 1 and 2, b contributes one at position 2. Objects c through e
have explicitly empty costs. Object f is elsewhere and g has another controller.
The alternatives are W 1, U 1, B 0, R 0 and G 3. Without a choice the status
is `CHOICE_REQUIRED`. Supplying G yields 3 gross green mana under the
hypothesis. The separate written cost remains two generic mana and a tap.

The same population gives these independent checks in `test_state_mana.py`.

| Controlled battlefield filter | Qualifying IDs | Proposed gross output |
| --- | --- | --- |
| Creature | a, b | 2 G |
| Artifact | a, d | 2 U |
| Enchantment | b | 1 W |
| Swamp subtype | c, d, e | 3 B |

One multi-type object can qualify for several different questions. Each
selection counts its identity once. Different explicit terms can use that
identity again. Changing a declaration creates a new request. Input objects,
results and evidence from the earlier evaluation remain independent.

## Supported interfaces

Use `card_intelligence.state_mana.reports.evaluate(request)` or the read-only
command above. Files use the existing compact, sorted, UTF-8 JSON contract
with a final LF. Requests contain `state`, `choice`, `premises` and exactly
one source. Unknown keys, floats, callbacks and executable expressions fail.
Use null for omitted choice and independent timing premises.

- **Structured hypothesis.** Supply `definition` directly. No evidence
  provenance or semantic approval is inferred. Example definition only

  ```json
  {"version":"state-mana-v1","cost":"{T}","choices":[],"output":"G","quantity":{"op":"objects","where":[{"field":"controller","is":"you"},{"field":"zone","is":"battlefield"},{"field":"types","is":"Creature"}]}}
  ```

- **Synthetic text.** Supply `synthetic` with `text`, zero-based `index` and
  `scope_assumption` initially null. Use original project text only. For a
  witnessed segment with neighbors or an opaque remainder, inspect the
  boundaries and explicitly supply the exact returned `scope_required` only
  if assuming that surrounding scope. Uncertain continuations fail closed.
  The consumer never searches past an opaque prefix. It accounts for UTF-8
  regions, LF boundaries, occurrence ordinal, component spans and rebasing.
- **Bound original fixture.** Only the Python interface accepts a native
  query and separate pinned controls. The `candidate` request carries the
  native mode, card, printing and evidence IDs, null reasoning, index and
  scope assumption. See `test_state_mana_recognition.py` for exact invocation.
  Only isolated-test original project profiles are eligible. The V3 reader
  rechecks evidence, source, mapping, face, occurrence and permission. This
  consumer repeats intake and compares results before returning. It neither
  opens a real cohort nor grants authority to process one.

The pending written policy reuses tap and generic-plus-tap recognition, the
existing fixed and choice families and segmentation checks. It adds a bounded
projection grammar. One to eight identical output symbols or a color choice
can scale an object count or a projection of ordinary symbols in supplied
costs. Supported controlled nouns include permanent, artifact, battle,
creature, enchantment, land, planeswalker, artifact creature, enchantment
creature and five basic land subtype labels. Ownership in exile is a
separate relation for specific nouns. The identifier `you` denotes an
explicit local actor. Controlled permanents here mean the supplied battlefield
domain under this assumption. No hidden characteristics are derived.
Mixed output vectors, unwitnessed restarts, unsupported syntax and ambiguous
scope cannot supply a usable scalar reading. Inspect `NO_DEFINITION` and
the reading diagnostics. An unsupported grammar may still have a separately
authored structured hypothesis, with its own provenance and review obligation.

## Composition contract

`state.objects` is the entire supplied domain. Each object needs a unique
`id`. IDs, owners and controllers use 1–32 ASCII letters, digits, underscores
or hyphens. Zone is battlefield, exile, hand, graveyard or library. Types and
subtypes are independent case-sensitive sets of labels starting with an
ASCII letter, followed by letters, digits or hyphens, up to 32 characters.
Colors and color identity are separate sets of W, U, B, R, G. Tapped is a
boolean. Mana value is a nonnegative integer. Only supplied values count.

Absent characteristics remain missing. Explicit gaps take the form
`{"status":"UNKNOWN"}` or use UNAVAILABLE, CONTRADICTORY or UNSUPPORTED.
Known empty lists are different. A known failing conjunct proves exclusion
even if another characteristic is missing. Otherwise unresolved membership
or relevant cost prevents a numeric answer. Unselected branches need no
state facts. Every branch must be structurally valid.

The closed `state-mana-v1` definition separates `cost` (tap or 1–99 generic
plus tap), `output` (WUBRG, C or chosen), `choices` (distinct colors, empty
without a dependency) and `quantity`. One hypothetical color binds all
chosen references. Only color-valued slots treat `chosen` specially.
No supplied choice means enumerate alternatives in WUBRG order. A fixed
answer can be zero. Check each alternative for unresolved inputs.

| Quantity operation | Inputs and result |
| --- | --- |
| constant | Bounded integer value |
| objects | Count objects matching every predicate in where |
| symbols | Count symbol occurrences in the mana_cost arrays of that selection |
| sum, product, minimum, maximum | Combine 2–5 integer terms. Any unresolved operand propagates |
| by_color | Select the quantity under cases for each declared choice. Exact domain required |

A predicate names one `field` and exactly one of `is`, `not`, `in` or
`not_in`. The last two take nonempty lists. A positive predicate tests
equality or any overlap for sets. Negative predicates invert the known
result. Repeat different predicates for intersections. Mana cost is available
only to the symbol projection. A cost is an ordered list of braced tokens.
WUBRG and C are distinct. Generic numerals 0–99 each contribute one
occurrence to the `generic` projection. A relevant unsupported class such as
hybrid, variable, snow or Phyrexian leaves the quantity unresolved. No
conversion from mana value, object color, color identity, produced mana or
activation cost supplies a missing symbol.

## Evidence and limits

`state-mana-report-v1` binds the request, canonical definition, source reading,
implementation, dependencies and result. Read the trace for indexed failed
predicates, qualifying IDs, unresolved fields, cost positions, selected
branches and intermediate values. Replay recomputes the whole report from
independently retained inputs and checks exact bytes and ID. A self-reported
checksum grants no trust. The new inventory extends the 354 predecessor files
with seven modules. The historical runtimes and identities remain reproducible
under their original contracts. The test-only inverse verifies exact added
bytes and recovers predecessor document content without changing a ledger.

The consumer reopens the six retained packages in the 24-unit rules context
`sha256:59eb902055e8f597f9b0761ac176ad37406365c53a87098e3dcf621a1c5df478`.
Optional independent `characteristics` and `state` premises invoke the existing
conditional timing reasoner with references 605.1a, 605.2, 605.3a, 605.3c,
606.2, 115.6 and 614.15. Its report binds exact unit identities. A declared
payment scenario can satisfy that timing exception while output remains
unknown in an actual game. Neither answer supplies premises for the other.

The feature-indexed dependency report keeps general colors, choice procedure,
effective object characteristics, legal symbol counting, devotion, activation
and payment evidence open where applicable. No legal choice, payable cost,
tap eligibility, same-event behavior, replacement result, net resources or
strategic value follows. A pending interpretation cannot authorize gameplay,
semantic promotion or admission.

Limits are cumulative. Requests are bounded at 64 KiB, evaluations at 256 KiB
and reports at 512 KiB, subject to the shared JSON depth, node and string
bounds. A field has at most 8,192 UTF-8 bytes and 16 segments. At most 64
objects, 16 members per set or predicate list, 32 tokens per cost, eight
predicates per projection, five expression levels, 32 expression nodes and
1,000,000 per quantity or mana value are supported. Work is capped at 32,768
units across alternatives, charging expression visits, object scans, predicates
and inspected cost tokens. Excess, malformed structure or duplicate identities
are refused. These ceilings need not be simultaneously attainable.

Routine state changes reuse one definition. New combinations within the
closed representation require only structured input and applicable review.
See `tests/fixtures/state_mana_v1/held_out.json` for independent examples
designed after the implementation freeze. Multi-color vector outputs or
new symbol contribution policies need additional computation and evidence.
The feature gaps are inputs to future capability review, with no self-approval
or autonomous production change.
