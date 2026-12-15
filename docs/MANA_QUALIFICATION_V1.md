# Composable Mana Qualification and Symbol Intelligence V1

Given an explicitly hypothetical population, determine which objects and
symbol occurrences contribute under a supplied policy. Keep the written
requirements, hypothetical alternatives, contributions and gross output
separate. There is no actual choice, activation, payment, net resource
calculation, semantic approval or game execution.

## Run the demonstration

From the checkout root with project dependencies installed, use compact,
sorted UTF-8 JSON with a final LF. Keep the original request and record the
resulting report ID independently at creation.

```sh
export PYTHONPATH=src
request=tests/fixtures/mana_qualification_v1/example.json
python -m card_intelligence.mana_qualification evaluate "$request" > /tmp/qualification.json
python -m json.tool /tmp/qualification.json
```

Supply the retained identity in EXPECTED_ID for verification.

```sh
python -m card_intelligence.mana_qualification replay "$request" /tmp/qualification.json --expected-id "$EXPECTED_ID"
```

The example includes ten positions and all nine supported families on
controlled battlefield object a. Another controller excludes b. A known
zone mismatch excludes c even without its controller or cost. The independent
expectations below can be checked in the inventory and the projections
of the single alternative.

| Question | Derivation |
| --- | --- |
| White occurrences | Positions 0, 2, 3, 4, 9 give 5 |
| Blue occurrences | Positions 0, 1, 3, 9 give 4 |
| Either color once | Positions 0, 1, 2, 3, 4, 9 give 6. Independent sums would count three shared positions twice |
| Threshold | Six reaches the threshold. Add the supplied X of 3 to get 9 |
| Simultaneous gross output | 5 W, 4 U and 10 C. Two distinct C components contribute 9 and 1 |

With X omitted, only the C total is unresolved. Moving a to exile yields
0 W, 0 U and 1 C even without X, since the unselected variable branch
requires no facts. These are alternative input snapshots. No game state
changes during evaluation. Run the checked variants and original mixed
written example with the following command.

```sh
PYTHONPATH=src:tests python -m unittest -v test_qualification test_qualification_held_out
```

## Bounded public definition

All examples use original project hypotheses. A canonical request contains
state, bindings, variables, premises and exactly one of definition, synthetic
or candidate. Omit no keys. Use null for independent timing premises and
empty objects for absent bindings and variables. Structured input uses
definition with the following fields.

- version is mana-qualification-v1. The cost field is {T} or {1}, {T}
  through {99}, {T} with the inherited exact spacing.
- choices maps up to three identifiers to nonempty lists of distinct WUBRG
  letters. Refer to an identifier with $name in output kind or policy colors,
  and bare name under choice. bindings maps a subset of choice names to
  supplied colors. Unbound domains form at most 25 alternatives in WUBRG
  order. variables maps any of X, Y, Z to explicit nonnegative integers.
- policies maps up to eight names to objects with version contribution-v1,
  families, exclude, colors, match and measure. All policy and choice names
  must be referenced. Identifiers begin with an ASCII letter and contain
  up to 24 ASCII letters, digits or underscores in total.
- outputs is an ordered list of one to eight simultaneous components, each
  with unique id, kind (WUBRGC letter or color reference) and quantity.

State has one objects array using the original state-mana-v1 object schema
and exact identities. A cost is an ordered mana_cost token array. Numeric
tokens span {0} through {99}. Families are colored, colorless, generic,
hybrid, numeric_hybrid, phyrexian, hybrid_phyrexian, variable and snow.
Besides WUBRG, C, numerals, X/Y/Z and S, support pairs W/U, U/B, B/R, R/G,
G/W, W/B, U/R, B/G, R/W and G/U, 2/color, color/P and pair/P in braces.
Other single uppercase letters are unsupported. Invalid combinations fail.

Each policy has distinct family names in each of families and exclude.
Empty families includes all recognized families. Exclusion wins. colors
contains distinct color letters or references. Empty colors applies no color
test. Otherwise match any, all or none of the resolved set. Multiple references
to the same color collapse. Each qualified occurrence contributes according
to its measure. once counts one, matching_colors counts distinct matched
colors (all occurrence colors with no filter), number contributes its numeric
component, variable contributes the binding of its variable component. Absent
components contribute zero. A missing required variable or unknown symbol
does not establish a number.

Quantities are objects with op and the listed operands. All quantities are
nonnegative integers through 1,000,000. Missing facts remain unresolved.

| op | Other keys |
| --- | --- |
| constant | value |
| variable | name |
| sum, product, maximum, minimum | terms of 2–5 quantities |
| by_color | choice and cases keyed by the exact declared colors with quantity values |
| if | condition, then and otherwise, both branches quantities |
| objects | where and optional having |
| symbols | where, policy name under policy, optional having |

where is a conjunction of up to eight original V1 field predicates. Each
has field and exactly one of is, not, in or not_in, with lists for the last
two. No implicit chosen sentinel. Use supplied color values in filters.
having is a condition in the current object's scope. Its numeric leaves may
use cost with policy or mana_value without operands. Population scans are
forbidden inside having. V1 field predicates may also appear directly as
local conditions. All nested quantities retain their surrounding scope.

Conditions use op compare with left and right quantities and test eq, ne, lt,
le, gt or ge. Also supported are all or any with 2–5 conditions under terms,
not with one term and selected with choice and a nonempty in list of declared
colors. Invalid unselected branches fail structural validation. A known
false conjunction member or true disjunction member can decide a result
despite other unknown facts. Unresolved conditions select neither branch.

The aggregate budget is 64 nodes including selectors, 32 predicate nodes,
six levels, 64 objects, 32 tokens per cost, 256 tokens overall, 32,768 work
units, 64 KiB input, 256 KiB evaluation and 512 KiB report, subject to
the inherited JSON bounds. Use modest cases. Python reports.evaluate(request)
returns status EVALUATED, UNRESOLVED, CHOICE_REQUIRED or NO_DEFINITION.
evaluation.alternatives (JSON keys) holds rows with bindings, components,
totals keyed by produced kind, resolved and projections. A missing component
leaves that kind's total null. Structural refusals raise ValueError.

## Evidence and extension

The inherited [object vocabulary and source guards](STATE_DEPENDENT_MANA_V1.md)
remain in force. Each field predicate names a V1 field and uses the original
exact comparison or set membership semantics. A known empty mana cost has
zero occurrences. An absent, unknown, unavailable, contradictory or unsupported
relevant cost remains unresolved. No printed characteristic supplies an
effective characteristic. Supplied color, identity, mana value, controller,
owner, cost and production remain independent. Use local comparisons against
mana_value or cost for numeric thresholds. A known subtotal above the quantity
limit refuses a sum even when another contribution is missing. An unresolved
trace can carry a positive `lower_bound` while its value stays null. This
bound proves excess only. It never supplies a missing operand or decides
a comparison. Only confirmed objects, selected branches and compatible
components within one alternative contribute. Sums, products and extrema
use the same operation over nonnegative bounds. An unknown factor can
still be zero. A bound of exactly 1,000,000 permits an unresolved result.

For example, with X equal to 600,000 and Y missing, X + (X + Y) exceeds
the limit even when the two terms are split across simultaneous components
of the same kind. For the original pre-correction reports and sealed
examples use the reviewed checkout `6a8bdbd9b4be25e871b199b96dc10eac3cc310ab`.
The corrected evaluator has its own implementation identity. Keep the
original reports separate from fresh evaluation of the same questions.

The Python entry is `card_intelligence.mana_qualification.reports.evaluate`.
Use a structured definition or the synthetic source object with exact text,
index and scope_assumption from the original consumer. The latter reopens
the original pending reading, preserving the predecessor report and unresolved
results. Only a witnessed fixed mana span can be separated into ordered output
tokens. Each component has its own original UTF-8 position. The written
symbol projection proposes the explicit once policy and uses tone for a
shared chosen color. Ambiguous or unsupported continuations remain blocked.
A candidate request requires the original separate native query and controls
for isolated project-authored fixtures. Its source, permissions, occurrence,
face, segment, surroundings, component origins and derivation are rechecked.
There is no new source-use permission. Structured hypotheses have no written
evidence authority. The CLI cannot supply candidate credentials or controls.

The report binds the exact inputs, normalized definition, policy identities,
dependency inventory and family assumptions. Within each alternative, use
policy name and object ID to find a projection. Each contribution points
to an ordered inventory position with a distinct occurrence identity.
Each component retains its ID and intermediate trace. Repeated kinds add
only within an alternative. Unresolved membership, cost gaps and excluded
rows are visible. The report separates the alternatives and the currently
supplied bindings. Repeated references to one name share a binding. Other
names vary independently. Static dependency diagnostics cover inactive
branches too. Actual contributions and missing facts are in the selected
traces. A failed structural check returns a refusal instead of a report.
Replay needs an independently retained ID and request and recomputes every
binding and result.

The successor retains the inherited byte, JSON, state, quantity, cost,
selection and work bounds. Its extra expression capacity supports eight
outputs and a condition around a projection. Only explicitly versioned new
requests get the new node and depth limits. Linear population scans cannot
nest. The work meter covers visits, object scans, criteria and new projections.
An alternative reuses only its own immutable input projections. Token length
is at most five characters inside braces. The implementation inventory
extends 361 files by eight modules with an 8 MiB total and 512 KiB cap per
new module. The byte ceilings can refuse a detailed explanation before
all individual count limits are reached.

## Evidence gaps and historical reproduction

The 24-unit context remains
`sha256:59eb902055e8f597f9b0761ac176ad37406365c53a87098e3dcf621a1c5df478`.
Only the prior timing question under independent premises uses 605.1a,
605.2, 605.3a, 605.3c, 606.2, 115.6 and 614.15. Native reports retain
their exact evidence identities. No timing premise is inferred from counts.
The retained context does not authorize general color or choice rules, legal
devotion, effective eligible objects, contribution or variable conventions,
special payment, snow provenance or replacement effects. Each family entry
describes the local assumption and remaining evidence gap. The life and
snow descriptors do not decide legality, cost or whether resources exist.

For historical reproduction, use the original state-mana interface on
`784ccd0493d9066bca01f4f4e1722525688d9dce` or these same predecessor
modules. Its 361-file identity is
`sha256:4e3e97c3f9f97e9cec714a5d07d301a255a2c1c20e76416eb144456aea2e9c4f`.
The original envelope containing choice dispatches directly to that runtime.
No implicit migration occurs. The original held-out hybrid state remains
unresolved there. Re-authoring the question with a reviewed hypothetical
once policy yields two W-bearing positions and a gross quantity of three.
See test_successor_policy for both paths.

Applying a known question is routine computation. A new combination within
the vocabulary can use reviewed structured data alone, as illustrated by
the independently sealed examples in held_out.json. A missing symbol family
or new measure requires explicit review. A useful future capability report
could distinguish repeated missing facts from requests for new primitives or
missing authority, then compare gains against independent cases and cost.
The diagnostics do not authorize automatic learning or changes.

The ordinary preservation and both fresh validation gates in the development
playbook apply. Keep the original publisher, isolated 7,200-second deadline,
complete test accounting and operational 1 MiB log ceiling. No market runtime,
release pin, architecture decision or governance role changes here.
