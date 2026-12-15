# Comprehensive Rules Intelligence and Composable Mechanical Evaluation V1

Can the declared player tap a sequence of sources and fund this proposed spell
or activated ability in this window? What changes if the player loses control
of a qualifying object? This read-only consumer connects a supplied population,
gross production, timing, allocation and a proposed stack entry. A feasible plan
is conditional on the hypotheses. No card facts, game legality or execution
authority follow.

## Reproduce a comparison

Use canonical UTF-8 JSON with sorted keys, compact separators and a final LF.
Start at the checkout root with the repository dependencies installed.

```sh
export PYTHONPATH=src
d=tests/fixtures/mechanical_procedures_v1
python -m card_intelligence.procedures compare "$d/gather.json" "$d/transfer.json"
report=$(mktemp)
python -m card_intelligence.procedures evaluate "$d/gather.json" > "$report"
python -m card_intelligence.procedures coverage
```

Keep the original request and independently record the reviewed report ID.
For replay, assign that retained value to `REVIEWED_ID`. Run

```sh
python -m card_intelligence.procedures replay "$d/gather.json" "$report" --expected-id "$REVIEWED_ID"
```

`explain` takes one request. `compare` explains each request independently.
Inspect the evaluate output for predicate traces, excluded and uncertain
objects, occurrence projections, lower bounds, dependencies and checks.
`reports.replay(request, report, expected_id=...)` recomputes with current
code and fresh applicable evidence and compares every field. Checksums
identify bytes. They cannot establish the truth or approval of a declaration.

## Closed input contract

`card_intelligence.procedures.reports.evaluate(request)` accepts one JSON object.
No optional keys except those marked below. Action, initial lot, component,
policy and choice labels use a letter followed by up to 23 letters, digits or
underscores in ASCII. Object and player IDs use 1–32 ASCII letters, digits,
underscores or hyphens. Keep object IDs distinct. Use new IDs for new
identities. There is no linkage by name across snapshots.

* `version` is `mechanical-procedure-v1`, `actor` a player ID. `window` has
  `priority`, `active`, `main`, `empty_stack`, each YES, NO or UNKNOWN.
* `state.objects` uses [state mana](STATE_DEPENDENT_MANA_V1.md) with the
  [qualification](MANA_QUALIFICATION_V1.md) symbol vocabulary. Supply an
  `id` and applicable `controller`, `owner`, `zone`, boolean `tapped`,
  sets `types`, `subtypes`, `colors`, `color_identity`, integer `mana_value`
  and ordered `mana_cost` such as `["{R}","{2}"]`. Omission and explicit
  UNKNOWN, CONTRADICTORY, UNSUPPORTED or UNAVAILABLE status objects preserve
  gaps. Only concrete values count as supplied. Empty cost means zero.
  `variables` binds any needed X, Y or Z. Values are nonnegative integers.
* `pool` lists initial lots with `id`, `kind` (W U B R G C), `amount` and
  `uses`. Uses lists eligible action IDs. Empty permits all subsequent
  demands. An ID denotes one distinct declared lot. No initial availability
  is inferred from objects.
* `sources` lists mandatory actions in proposed order. Each supplies
  `id`, `object`, `definition`, `bindings`, `uses`, `timing`. A source must be
  an untapped battlefield object controlled by the actor. All costs include
  tap. Production reads the pre-tap snapshot. Earlier taps remain visible.
  Source restrictions cover all simultaneous components. A source may
  fund only later actions. Action IDs are unique across the procedure.
* `proposal` has `id`, `kind`, `object`, `speed`. A cast requires a hand
  object owned by the actor and uses that object's supplied mana cost.
  An activate proposal requires an untapped controlled battlefield object
  plus explicit `cost` (symbol list) and consumes its tap. Both require
  priority to propose. Speed priority requires only this window fact.
  Speed main also requires active, main and empty stack. This is a declared
  procedure model without inferred permissions, timing exceptions for
  starting a proposal or permission to reuse the same tap.
* Optional proposal `modes` maps zero-based position strings to a color
  or generic for hybrid and numeric-hybrid costs. Unbound alternatives
  remain separate. Numeric hybrid offers two generic or one colored.
  Variables require supplied values for generic demand. Explicit C needs C.
  Snow, life alternatives and unknown cost families are unsupported.
* Optional `targets` lists up to eight distinct explicit references. Each
  has `object`, `zone` and `where` (conjunctive selector). Optional
  `condition` is a population predicate. Optional `surcharge` is a quantity
  added to generic demand. Both use optional proposal `policies` without
  color choices. Targets and terms are fixed after ordinary activations,
  before payment-window taps. These declared filters cannot adjudicate
  actual target legality or later resolution.

Timing null represents an ordinary priority action. A non-null timing object
supplies the exact `characteristics` and `state` of the existing
[conditional timing question](../tests/fixtures/rules_reasoning_v1/payment.json).
Its payment request must match the final proposal (SPELL_CASTING_MANA_PAYMENT
or ABILITY_ACTIVATION_MANA_PAYMENT). The reasoner rechecks the retained
24-unit context and seven cited references under its own original purpose.
Its priority value concerns the payment opportunity, distinct from initial
priority. Only a positive opportunity allows this route. Conflicting output
declarations are refused. No ordinary source may follow this stage. No
classification generates resources. The declared payment opportunity is
an explicit premise, never inferred from a price or a positive finding.

## Population and production grammar

A definition has `version: mechanical-output-v1`, `cost` such as
`{T}` or `{2}, {T}` (prefix 1–99), `choices`, `policies` and `outputs`.
Each output supplies a unique `id`, a `kind` (literal or dollar-prefixed
choice label), and a `quantity`. Keep the qualification grammar, including
`constant`, `variable`, `sum`, `product`, `minimum`, `maximum`, `by_color`,
`if`, `symbols`, `objects`, local `cost` and `mana_value`. Each choice
maps to a nonempty list of distinct colors. The source's `bindings` fixes
any selected choices. Names are local to that definition. The same name
in two different sources does not link them.

The successor adds the following operations.

* contribution-v1 measure position weights a qualifying occurrence by its one-based
  position in the supplied cost before any filtering.
* Quantities distinct, intersection, groups take field, where and optional having.
  Scalars are singleton projections. List fields contribute each member separately.
  distinct counts union members. intersection counts members shared by every selected
  object, zero on empty population. groups also takes at_least (integer 1..64) and counts
  members shared by at least that many selected objects.
* Quantity median takes field mana_value, where and optional having. Empty population
  is unresolved. An even population uses the lower middle observation.
* Quantity aggregate takes reduce (sum/minimum/maximum/median), term (local quantity),
  where and optional having. Sum on empty is zero. Other empty reductions are unresolved.
* All scans nest. Having and aggregate term bind the current scanned object. cost
  and mana_value may take up (0 current, 1 parent, etc.) within scope.
* Condition related takes field and test (eq, ne or for sets overlaps, disjoint, subset)
  comparing current object to enclosing object. Optional up (default 1, positive) and
  outer_field (default same field, compatible fields required). To exclude self, use
  related field id test ne. Nested scans include self by default.
* Conditions exists, forall take where and having. A row witnesses exists when where
  and having both hold. A counterexample to forall satisfies where and fails having.
  Empty exists is false and empty forall true. Unknowns propagate unless decided.
* Quantity set_size takes left and right (distinct, intersection, groups or nested
  set_size) and operation (union, intersection, difference). Set operands must project
  compatible fields. Unknown right operand never contributes a difference bound.
  Compatible means same field, owner/controller or colors/color_identity throughout.
  Traced members are confirmed only. Lower bounds never decide predicates.

Groups include confirmed counts for each observed member. For forall, qualifying
records a counterexample if one exists. For exists, qualifying records a witness.
The first decisive row terminates the quantifier and unevaluated counts remaining
rows. Empty reductions with no membership gaps use EMPTY_POPULATION except sum.
All occurrence positions in traces use zero-based inventory indices. The numeric
weight of a qualifying position is its index plus one.

## Reproduction

Run from the integrated checkout root using the same Python environment.

```sh
PYTHONPATH=src python -m unittest discover -s tests -p test_mechanical_population.py -v
PYTHONPATH=src python tests/mechanical_population_probe.py
PYTHONPATH=src:tests python -m unittest -v test_mechanical_deductions test_mechanical_unseen
```

The 12 focused tests exercise the four prior unsupported examples (3, 5, 1 and 21
in fixture order), all 33 earlier composition cases and eight subtotal cases,
30 seeded set-algebra examples checked against direct Python sets and counts,
bounded three-scope comparisons, exclusion, uncertainty and refusals. The probe
compares 1,458 quantifier results to enumeration over complete assignments and
checks that 868 mutated requests return an evaluation or the bounded Invalid error.
These checks cover bounded examples. The deductions tests compare ordered
histories with independent enumeration under partial information.

Use `population.evaluate(definition, state, bindings, variables)` for
a gross-only projection. `where` lists field predicates with one of
`is`, `not`, `in`, `not_in`. Within a scan use optional `having` for
conditions. For example, `{"op":"related","field":"subtypes","test":"overlaps"}`
in an inner scan checks membership against the enclosing row. Unknown
membership adds no guaranteed contribution. Decisive witnesses and
counterexamples cut off further search. Empty sums are zero. Empty minima,
maxima and medians stay unresolved. Only selected branches are evaluated.
All branches must be structurally valid.

## Result and limits

`status` is FEASIBLE, INFEASIBLE, UNRESOLVED, UNSUPPORTED or CHOICE_REQUIRED.
Inspect each member of `alternatives` for its own status, bindings by action,
hybrid modes, known lots, known demands, pending information and unsupported
requirements. A failed prerequisite blocks a procedure even if an assignment
exists. Missing quantities withhold an exact plan. On resolved inputs
`allocation` covers every demand together. Each assignment identifies
action, lot, kind, requirement and amount. Remaining quantities use the
initial lot label or `action:component`. Infeasibility reports the unfilled
demands of one maximum matching. Alternatives never share resources.
Only a feasible row receives a conditional consequence. No plan submits
actions, selects a legal cost or demonstrates real spell resolution.

The fixed order allows capacity matching from released lots to later
requirements. Reverse edges can reassign earlier generic jobs to preserve
a scarce specific resource. Independently replay each successful witness
through the existing pure mana payment planner. For small eligible full
populations also check native distinct-copy assignment, with one copy per
available unit and every copy observed. A single assignment can carry many
units. No probabilistic inference determines actual availability.

Requests are capped at 64 KiB, reports at 512 KiB and JSON depth at 20
including wrappers. Each output definition admits 64 nodes, depth eight,
32 predicates, eight components, eight policies, three color choices and
32,768 work units. A scan ranges over at most 64 objects, 16 values per
set and 256 cost symbols total, at most 32 per object. Limit each trace
to 256 KiB. A procedure permits six sources, one proposal, 24 starting
lots, 72 lots in total and 25 joint alternatives. Limits compose and
the first one reached can refuse an otherwise valid request.

The inclusive 1,000,000 cap applies to each quantity, compatible aggregate,
demand channel and live mana kind. Even with missing contributions a proven
excess refuses. At each prefix, the cumulative release of each kind above
the cap gives its minimum required withdrawals. Each increase must fit a
generic activation slot at or before that stage. All kinds share the slots.
A lot can fund only permitted actions strictly after its release. For each
kind and every subset of stages, the assigned withdrawals cannot exceed
the total capacity of distinct lots usable by those stages. The solver
refines a conflicting assignment within the fixed order, with at most 63
subset checks per kind per candidate and 1,024 distinct flow candidates
per prefix. Work exhaustion raises ALLOCATION_LIMIT. No consistent history
raises QUANTITY_LIMIT. Passing this check only rules out a forced excess
on the known amounts. It cannot establish funding. The later proposal
cannot repair a previous excess. Each alternative is checked separately.

A representative assignment exceeding a bound also refuses
without deciding whether another assignment could avoid the excess.
The solver searches neither alternative source orders nor legal game states.

See [the evidence boundary](MECHANICAL_COVERAGE_V1.md) for source authority.
The original proposed-spell packet workspaces, candidate intake and private
admission interfaces keep their existing identities. A caller cannot import
a packet verdict, historical report or conditional explanation as a
procedure result. Use original structured declarations. The separate
`fictional.fictional_request` adapter consumes explicit native session
inputs for a pinned Fictional Duel subset only. Cross-checks use the
existing engine to test transitions, priority passing and resolution.
Continuous effects, replacement application, triggers, state-based actions
and arbitrary stack behavior remain outside this projection.

Historical replay uses the predecessor checkout at
`981bd44b3f84e8d4bc27c6891e0c92dff45cede4` with its original dependencies.
Run `PYTHONPATH=src python -m card_intelligence.mana_qualification evaluate tests/fixtures/mana_qualification_v1/example.json`
and use its matching replay command. New reports bind the 369 predecessor
files, six additional existing dependencies and nine procedure modules.
The original procedure runtime is reproducible at
`bdeddf876cad764ce344096538061a39e2112499` with its own tests and reports.
The correction replaces only the allocation module in the 384-file
identity. Replay each report with its matching checkout.
Test-only finite inverses check exact additions and restore historical
document bytes. No historical definition opts in implicitly.

## Worked outcome

In the comparison above two controlled creatures share Scout and together
supply three distinct subtype labels. The first tap offers three C. A
second tap costs one generic and offers two W because the shared group
exists and the two qualifying occurrences each count once. C, W, W and
one generic remain payable with nothing left. Changing only the second
creature's controller leaves two labels and no shared group. Production
falls to two C and zero W. After the activation charge, one C remains.
The spell is short two W and one generic. Both examples keep ownership
and the proposed payment timing fixed.

## Validation capacity

The fresh discovery runner retains its original worker and serial
completion checks. Successful verbose output now uses `outer-ok-v1` for
runs of ordinary successes where encoding saves bytes. Each numbered
chunk restores at most 32 original rows. Decode a complete local or
GitHub log from the checkout root with

```sh
PYTHONPATH=src:tests python -c 'from fresh_discovery_policy import expand_log; import sys; sys.stdout.buffer.write(expand_log(sys.stdin.buffer.read()))' < job.log > expanded.log
```

Both frame hashes, chunk order and the decoded size bound must verify.
Compare the sorted decoded identities, outcomes and explicit skip reasons
to independent discovery, the summary fingerprint and the trusted run's
checkout. This independent row audit requires the expected frame on a
compacted run. The production release parser checks trusted checkout,
summaries and publication evidence separately. It does not decode the
frame and can still accept those intact receipts with a missing or altered
chunk. Release acceptance alone cannot certify row integrity. The frame
alone grants no evidence reuse. Small, incompressible,
legacy and failed transcripts stay verbose. Nested execution and its
digest, the publication receipt and the original production deadline
remain unchanged. This change touches the discovery policy, so a merge
requires full post-merge validation under the existing classification.
