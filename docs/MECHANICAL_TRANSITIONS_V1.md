# Composable Mechanical State Transitions and Interaction Intelligence V1

This read-only successor to [planning](MECHANICAL_PLANNING_V1.md) discovers
interactions under supplied hypothetical premises. It recomputes enabled
actions after every commitment and resolution. MTG Lab can now ask whether a
payment changes what can happen next, including which lot paid a generic cost.

## Try it

Run from the checkout root. Retain the original request and report identity
separately for independent verification. The CLI uses canonical JSON with LF.

```sh
export PYTHONPATH=src
d=tests/fixtures/mechanical_transitions_v1
run=card_intelligence.transitions
python -m "$run" compare "$d/dry.json" "$d/cascade.json"
python -m "$run" detail "$d/cascade.json" 0
python -m "$run" changes "$d/dry.json" "$d/edits.json"
python -m "$run" evaluate "$d/cascade.json" > /tmp/interaction.json
id=$(python -c 'import json; print(json.load(open("/tmp/interaction.json"))["report_id"])')
python -m "$run" replay "$d/cascade.json" /tmp/interaction.json --expected-id "$id"
python -m "$run" coverage
```

In Cascade, the objective asks only to commit Prism. Lens starts tapped.
Ignite sacrifices Fuel and spends the one seed unit. The sacrifice queues
Spark. After the supplied pass pair, Spark adds U and untaps Lens. Lens can
now tap for G. Prism costs GU and ends on the stack. Dry removes the seed.
No sacrifice or pending entry survives the failed cost. Restoring one seed
suffices and is minimal among the edits offered. Nothing here asserts that
these definitions are accepted facts or that an opponent will pass.

## Public input contract

Use an exact JSON object. Required fields are `version` equal to
`mechanical-transitions-v1`, `actor`, `state`, `pool`, `actions` and `objective`.
Optional fields are `variables`, `window`, `life`, `opponent_life`, `listeners`,
`passes` and `order`. Unknown fields and unrecognized operations refuse.
The actor is the single acting player. The model assumes no undeclared
interference, retained priority after commitment, and main phase with actor
active, priority and an empty initial stack unless supplied. A window has
`active, main, priority, empty_stack` with YES, NO or UNKNOWN. Initial
empty_stack must be YES. Initial life, if known, is positive.

* State has an `objects` list with unique id and supplied state-mana facts.
  Use hand with owner and mana_cost, battlefield with controller and tapped,
  or graveyard, exile or library. Supply characteristics independently.
  See [state mana](STATE_DEPENDENT_MANA_V1.md) and
  [procedures](MECHANICAL_PROCEDURES_V1.md) for predicates and expressions.
  Missing information stays missing. Use [] for a known empty mana cost.
  Object ids use 1–32 ASCII alphanumerics, underscores or hyphens. Action,
  listener, link and starting lot labels start with a letter and use ASCII
  alphanumerics and underscores up to 24 characters. Action and listener ids
  share one namespace. Actor ids follow the object grammar.
* Each pool lot has id, kind (W U B R G C), amount and uses, a list of
  permitted action ids. Empty uses permits all. Released lots persist in
  this horizon including spent identities. Initial and live combined amounts
  per kind are inclusive up to 1,000,000. Distinguish C from generic.
* Each action has id, kind and object. Sources start bound to incarnation 0.
  Optional `link` uses the latest result of a specific named move. Each link
  has one writer definition. A move increments generation, retaining entity,
  owner and supplied intrinsic characteristics. It removes control and tap
  facts on exit and requires explicit facts on battlefield entry. A later
  return cannot satisfy a stale origin or target. Costs select current
  incarnations anew. Stack objects are outside procedure population queries.
* Optional action fields are `limit` (default 1), `speed` (priority or main),
  `requires` (all listed actions committed earlier), `respond_to` (top entry
  label), `after` (all listed labels resolved at least once), `seen` (all listed
  event types occurred), `available` (gross pool minima by kind), and
  `condition` (procedure gate). Main needs active, main, priority and empty
  stack. Priority needs priority. No implicit opponent actions.
* `produce` is immediate and defaults to priority. Supply a
  mechanical-output-v1 `definition`, optionally `bindings` and `uses`.
  It checks current controller and battlefield, evaluates gross quantities
  on the pre-tap population, taps and pays any generic prefix from already
  released lots, then releases compatible components. Each choice stays
  separate. An optional non-null procedure `timing` requires `during` naming
  a cast or activation. Only this reviewed payment exception can insert a
  producer inside that transaction. The source must meet its own conditions,
  context and cost, including current output correspondence. At most one
  such source per commitment. Its tap triggers still wait for commitment.
* `activate` uses a controlled battlefield origin, defaults to priority,
  empty token-list `cost`, immediate effects and no implicit tap. Set
  `stack:true` to defer effects, optionally `retain_source:true` to require
  the same controlled incarnation on resolution. `cast` uses an owned hand
  object's mana_cost, defaults to main, always goes on the stack and moves
  to graveyard on resolution. The explicit priority speed permits responses.
  Both accept `modes` by token index string for hybrid alternatives, an
  optional `spend` list of allowed kinds, `surcharge` quantity, contribution
  `policies`, `targets`, `select`, `extra`, `pay_life` and `effects`.
* Fixed targets have object, zone, where and optional link. `select` adds one
  target from disjoint initial `candidates` with zone and where. Where is a
  list such as `[{"field":"tapped","is":true}]`. Lock target identities,
  population gates and price before the proposed spell leaves hand.
  Stage the casting move, any payment-window source, then each extra cost
  in list order, life and mana. Each extra selects one of the named
  `objects` meeting optional `where` at that point. Its `op` is tap (untapped
  controlled permanent), sacrifice (controlled permanent to graveyard) or
  discard (owned hand object to graveyard). Tap then sacrifice can work.
  Sacrifice then tap cannot. Only bounded supported mana requirements can
  be paid. Life expenditure may reach zero and ends play at the checkpoint.
* Effects are ordered. Use `op` mana with kind, amount and optional uses,
  life with signed delta and optional player actor or opponent, tap or untap
  with object, control with object and controller, or move with object, from,
  to and optional link. A battlefield destination needs controller and
  tapped. Effect references bind at announcement or listener observation.
  An effect sequence can follow its own moves. Recheck pending targets at
  resolution. Stale effects or targets block that step. There is no implied
  fizzle, retargeting, last-known information or general rules engine.

## Commitment, events and responses

Every edge owns a private transaction. Only a successful successor publishes
its new state, emitted events and obligations. A failed response or resolution
cannot erase an already committed cost. Tap, untap and control effects emit
on change. A zone change emits move, plus the appropriate sacrifice or discard
cost event. There are also life, spend (one event per lot used per payment),
mana (one per positive component), activate, cast, produce and resolve
events. Movement records both generations. Trace step, action, event ordinal
and pending cause distinguish occurrences.

### Observation and resolution order

One payment deducts all used lots simultaneously. Each distinct lot emits
one spend for its total, even if it paid several requirements. One producer
releases its positive components simultaneously under the combined ceiling.
Each component emits its own mana event. A multi-event boundary carries the
same `simultaneous` value on its rows (the first event serial). Reconstruct
a snapshot by applying the entire group together. A listener observes the
same before or after state for all members. No action can interleave.

These groups do not combine distinct payments, separate costs or separately
written effects. For example, two successive mana effects are ordered.
An inserted source's payment, release and the enclosing payment also
remain distinct. Listener priority never moves a consequence ahead of
an earlier boundary in fixed mode.

Each listener has id, on (one event type) and effects. Optional action and
object filter the causing label and affected entity, kind filters mana or
spend. A `watch` entity must be on the battlefield at observation. The
optional procedure `condition` is evaluated there. Observe before the change
by default or set `observe` to after. Watchers bind the observed incarnation.
Detection creates a distinct obligation per match. An optional listener
(`optional:true`) can be declined independently. Commit pending listeners
above the original entry in reverse of intended resolution order.

* `order:fixed` (also the default) uses boundary chronology, then the
  **declared listener list** within each boundary. This list supplies
  hypothetical priority. For a single payment of R and U with an R tap
  listener followed by a U untap listener, tap resolves first regardless
  of lot names, pool position or written cost order. Reversing the two
  declarations explicitly changes that priority.
* Repeated matches of one listener share the same snapshot and consequence.
  No supported effect can read a cause serial or lot name. Preserve each
  match and cause separately, in trace order for equivalent copies.
* `order:choice` explores permutations of all accepted obligations.
  `order:unknown` leaves a subset with multiple accepted obligations
  unresolved. Neither policy falls back to inventory order.

This is a supplied hypothetical convention. It establishes no official
simultaneity or trigger rule. Terminal checkpoints enqueue no
further listeners. Effects can themselves generate more obligations.

`passes:both` allows an explicit two-pass edge on a nonempty stack. It
checks the pre-resolution boundary, resolves only the top, checks terminal
life and restores actor priority in nonterminal states. Alternatives may
respond before this edge. With none (default) no passes occur. With actor_only
the other player would have priority and no second pass is available.
Unknown leaves resolution uncertain. A lone pass has no playable successor
in this one-actor projection. No universal opponent or priority guarantee.

## Objectives, search and verification

The objective requires `required` (all named action commitments), `depth`
(1–10 edges, including pass pairs) and `budget` (1–1,024 accepted edges).
Optional `times` sets action count minima, `resolved` and `events` require
occurrences, `mana` sets final kind minima, `life_min` tests actor life,
`terminal` tests terminal state and `condition` checks the current population.
At least one positive goal or condition is required. Default `settled:true`
requires empty stack. `protect` prevents changes to named objects and
`reserve` keeps minima on specified starting lots throughout. `shared` groups
two or more producer choice slots like `[["left:hue","right:dye"]]`.
Within each group all uses agree. Unlinked choices remain independent.
Optional `rank` orders actions, steps, spent and max_remaining criteria
lexicographically as supplied. Count inserted sources as actions and score
remaining mana negatively. Empty ranking ties all complete solutions.

Search visits distinct first-goal histories, including every feasible matrix
of lot and requirement amounts, with explicit stack and action order. Units
of a lot paying the same requirement are interchangeable. Every edge sees
one actual remaining inventory. Neither a pending benefit nor future
production can pay an earlier demand. Known nonnegative contributions and
live balances preserve the inclusive ceiling before uncertainty. Repeated
pending shapes compare all future-readable fields including object versions,
usage counts, links, bindings, routes and payment balances. Only listener
serials and cause ids are ignored for annotation. Resource changes are
reported separately. States and payments are never merged or pruned on
recurrence. An equivalent pending cycle suggests possible repetition only.

Identifiers bind references, spending routes, reserves and evidence.
Consistently relabel them together. Initial storage, witness serialization
and traversal order give no event priority or score. Payment splits visit
smaller spendable capacities first so the work of a full split tree is
independent of labels. Equal-capacity traversal ties, action names and
choice keys can still affect which prefixes fit a truncated search. A
limited result never certifies optimality or impossibility. Size ceilings
apply to actual serialized bytes, including the lengths of names.

For transition queries, every reached exists or forall checks arithmetic,
work and trace bounds over its eligible population before relying on
the predecessor's first decisive witness. This avoids a lucky object name
hiding an excessive row. A missing fact can still be irrelevant to a
decisive result. Excluded rows and inactive branches stay inactive.
The historical procedure runtime retains its own short evidence.

To replay reports preceding this ordering correction, use a detached
checkout of `9282abfb7d3fabeb50000b77437716a05977cf1f` and its original
request and report identity. Recompute new reports under the new binding.
Depth defines the question. No claim of infinity or unbounded impossibility.

The optional root exclusion applies only to constant, untimed, listener-free
production and fixed ordinary demands without other effects or conditions.
Even granting every possible output, ignoring order, taps, routes, ownership
and costs, insufficient capacity for any mandatory kind proves exclusion.
`search.verify_cut` rederives it against the original input. The reference
route `reports.evaluate(q, prune=False)` disables this cut. Six W producers
have 1,957 distinct partial orders and no C. Adding a delayed C listener
invalidates the proof. The positive control reaches a witness but the full
list exceeds storage. No optimality claim survives a cut for capacity.

FEASIBLE means at least one witness. Only complete searches return best ties.
INFEASIBLE applies solely within the declared depth after exclusion or
exhaustion without gaps. INCOMPLETE denotes a safety stop without a witness.
REFUSED, UNSUPPORTED and UNRESOLVED distinguish exceeded or inconsistent
bounds, unavailable mechanics and missing dependencies. Inspect gaps,
obstacles and rejected prefix samples even on successful reports.
Malformed declarations raise Invalid. Report or trace contract violations
refuse. The request limit is 64 KiB with 64 objects, ten definitions,
24 initial and 40 live lots, six listeners, six pending per transaction,
12 stack entries and 48 events per edge. Each definition has up to six
effects, four fixed targets, eight selectable candidates and four extra
clauses with eight options each. Existing population and choice limits
remain. Search charges up to 32,768 branch and split operations, retaining
up to 256 KiB and 48,000 witness nodes. Reports are bounded to 512 KiB.

The public Python API is `card_intelligence.transitions.reports`.
`detail(q, plan)` audits only that history. It rebuilds payment edges using
the predecessor replay checker without calling matching or optimizing.
It checks first-hit, queue order, references, state, costs and result.
Large population details retain recomputed digests above 16 KiB per step.
A trace above 384 KiB or 60,000 nodes retains compact step receipts after
full verification. `replay(q, report, expected_id=...)` requires an
independently retained id and exact fresh recomputation. For `changes`
supply up to four distinct explicit edits as in planning. Minimum cardinality
requires conclusive failure of all smaller subsets. A digest alone grants
no authority.

## Measurement and continuity

The separately sealed development panel retains 22 questions. The predecessor
answered seven, including fixed history and route reductions. The successor
answers all 22, including identifying missing order in 8c. Five entire
families newly close there. Two supplemental controls retain a zero-output
reduction. The separate seven integration questions extend families 1, 2
and 7 with control transfer, spend-triggered production and discovery across
passes. All seven have the expected results. No predecessor integration
family there was complete. Together the eight mechanisms are demonstrated.
Keep each denominator separate. See panel.json for every question and
test_transitions for the intermediate consequences.

The coverage command carries forward all six historical dimensions. Source
availability is unchanged under the full-corpus HOLD. Structured representation
remains 104 distinct historical units across 16 projections. No new semantic
admissions. The 24-unit context retains its narrow timing role. Computational
gains are the bounded questions above. No new execution profile. Six native
fictional histories compare 24 decision boundaries without generalizing the
projection into a session engine. One native refusal precedes the hypothetical
resolution check. Independent interaction testing includes 55 unit-payment
domains, 458 histories, order enumeration and sealed post-freeze challenges.
No global rulebook denominator is available. Unknown information, unsupported
effects and many histories exceeding storage identify distinct future needs.

Preserve Architecture v13, Accepted Decision 017, independent review and
all source, admission and operational boundaries. Use commit
`77e1d4a5f8e491370a76340d1166403aea5b0bb5` for native predecessor
reproduction with the original planning CLI and joint.json. The 393-file
predecessor identity extends to 401 files here. Retain full fresh outer and
expanded-catalog validation, separate log decoding, actual publication and
independent Git readback. No real-card execution or monitoring changes.
