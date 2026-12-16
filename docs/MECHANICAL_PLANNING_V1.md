# Composable Mechanical Planning and Action Discovery V1

Which available sources should the actor tap, in what order and with which
choices, to meet all the declared goals? Which payments and targets work
together while protecting a reserve? This consumer finds and checks plans
under explicit hypothetical assumptions. It never submits moves.

## Run the examples

Start at the checkout root with repository dependencies installed. Supply
canonical JSON (compact UTF-8, sorted keys, one final LF).

```sh
export PYTHONPATH=src
p=card_intelligence.planning
d=tests/fixtures/mechanical_planning_v1
python -m "$p" compare "$d/reverse.json" "$d/transfer.json"
python -m "$p" explain "$d/joint.json"
python -m "$p" detail "$d/joint.json" 0
python -m "$p" detail "$d/joint.json" 0 --failure
python -m "$p" changes "$d/blocked.json" "$d/edits.json"
python -m "$p" coverage
report=$(mktemp)
python -m "$p" evaluate "$d/joint.json" > "$report"
```

Keep the request and reviewed report ID independently. Replay with the
retained value in REVIEWED_ID.

```sh
python -m "$p" replay "$d/joint.json" "$report" --expected-id "$REVIEWED_ID"
```

For a changes report add `--edits "$d/edits.json"` and use its own request,
report and reviewed ID. Python entry points in `card_intelligence.planning.reports`
are evaluate(request), detail(request, decision), detail(request, plan, verify=True),
changes(request, edits), replay(request, report, expected_id=..., edits=None)
and coverage_panel(). Detail verifies one supplied positive witness by rebuilding
the selected branch and checking each payment directly. It does not optimize.
Failure detail recomputes a sampled decision, ignoring any supplied conclusion.
A plan ID binds the exact request and witness. Full replay rechecks installed
dependencies, fresh applicable timing evidence, search, witnesses and all report
fields. Retain the implementation ID and complete report as well. Hashes do not
authenticate a hypothesis.

## Closed planning language

Start with the [procedure V1](MECHANICAL_PROCEDURES_V1.md) grammar, including
the exact state, cost, contribution, expression and timing contracts. Use
`version` equal to `mechanical-planning-v1`. Retain actor, state, variables,
pool and window. Replace proposal with **goals**, an array of one to three
proposal objects. Supply **sources** and **objective**. No extra fields.
A minimal objective is

```json
{"budget":256,"mandatory":[],"preserve":{},"rank":["activations","spent"]}
```

* Supply zero to six unordered optional sources. Each has id, object,
  definition, bindings, uses and timing. A source may additionally have
  `when`, a pre-tap condition in the procedure language with no local policy
  or choice bindings. Its output definition has its own choices and policies.
  Action IDs are unique across sources and goals. Empty uses permits all
  later demands. Other routes name eligible actions, including optional ones.
  A source may not name itself. No output pays for its release. An unselected
  or earlier destination cannot receive payment.
* All goals must be met. A cast uses the supplied hand object's cost.
  An activation pays the supplied symbol list and taps its object. Use
  speed main or priority. Optional goal condition, surcharge, policies,
  fixed targets and modes have their procedure meanings. Mode keys are
  zero-based positions as strings. Unfixed ordinary and numeric hybrid
  occurrences explore each permitted mode, one per occurrence. Unsupported
  payment rules such as snow qualification remain unsupported.
* Required objective fields are mandatory (distinct source IDs), preserve
  (minimum positive retained amounts by initial lot ID), rank (ordered
  distinct criteria) and budget (1–1024 candidates). Compare lexicographically
  in supplied order. Minimize `activations` (selected sources), `spent`
  (all units spent) or negative total remaining via `max_remaining`.
  Every goal is mandatory so goal activations add a constant. The last
  measure ignores destination and strategic usefulness. An empty list ties
  all solutions. Only complete results report best IDs, including all ties.
* Optional `requires` maps a source to distinct other source IDs required
  earlier if selected. Cycles preclude orders including the cycle.
  `protect` lists objects forbidden to tap. `shared` is a list of
  disjoint groups of at least two distinct `source:choice` strings.
  Selected members must agree on a color. Inactive members impose no
  restrictions. Otherwise even same-named slots are independent.
* Optional `goal_order` is given (default) or any. Optional `select` maps
  goal IDs to records with count (one or two), candidates (distinct object
  IDs, at least count and at most eight), zone and where. Choose one unordered
  subset of the specified size per decision. Fixed targets stay separate
  and disjoint, at most eight targets total per goal. A target in two goals
  must still meet each goal's conditions when announced.

## What a decision means

Enumerate ordered source subsets by length and lexical ID, permitted goal
orders, active color bindings, hybrid modes and extra target sets. Exclude
only orders violating mandatory selection, declared dependencies, timing
order/context or shared domains with no common value. No memoization or
state merging. Exclusion counts cover examined order pairs. Candidate
counts include distinct modes, choices and target sets. Every branch owns
its projected state.

Ordinary sources require priority and precede the goals. Read conditions
and gross production before each tap. Taps persist. A non-null timing
record declares a source used during the **first** goal's payment window.
These sources form a suffix. Lock that goal's targets, condition and surcharge
after ordinary taps and before payment taps. Reuse the reviewed payment
opportunity consumer and its exact context. A mismatch of stated and
computed output refuses the branch. No source may intervene between goals.

Project each commitment with retained priority, no intervening actions,
no resolution and a nonempty stack after the first goal. Later main-speed
goals therefore fail. A cast removes its origin from subsequent object
queries. Later goals cannot target or reuse that departed identity. No new
stack object characteristics, triggers, replacements, continuous effects,
permissions or effective characteristics are inferred. The detail trace
for failed decisions shows the consequences **assuming** the steps,
including steps whose prerequisites failed.

One joint matching covers all demands. Protected minima remain in their
original initial lots throughout. Known lower bounds include them in live
balances and exclude them from deductions. Source charges cannot deduct
the same capacity across competing kinds or incompatible prefixes. The
inclusive per-kind limit is 1,000,000. A representative payment that
overflows yields a conservative refusal. Another assignment might work.
For missing contributions an optimistic matching may prove a shortage
even granting every missing component its full cap and charging only known
minima. It cannot establish success. A reported deficit describes a
particular maximum matching. It need not be the unique obstruction.

Each positive decision carries one independently auditable payment, including
lot identities, eligible releases, remaining capacities and procedure traces.
Ranking uses quantities invariant across valid payments for that decision.
Alternative allocations within one decision are outside the enumeration.
Specify protected minima when a particular lot must survive.

## Evidence and gaps

A witness establishes FEASIBLE even when search is incomplete. Only exhaustive
search with every candidate resolved can establish INFEASIBLE or optimality.
A known false prerequisite can settle a decision despite other gaps.
UNRESOLVED covers missing facts, UNSUPPORTED covers unsupported payment
mechanics, REFUSED covers evaluation bounds and inconsistent output evidence,
and INDETERMINATE combines gap classes. Without a witness a stopped search
is INCOMPLETE. Check complete, exhausted, stop, withheld and counts together.
The storage limit counts the final discovered witness but omits it from
plans. Invalid shapes, unknown operators and oversized inputs fail at the
interface. No partial report is accepted on replay.

The contract retains at most 64 objects, 24 initial lots, eight outputs per
source, 25 alternatives per definition or goal, 64 expression nodes, 32
predicates and depth eight per procedure definition. Nested evaluators retain
their individual limits. The witness list has 262,144 canonical bytes and
48,000 value nodes. Up to twelve unsuccessful samples carry eight reasons
each. Inputs have 65,536 bytes and reports 524,288 with bounded JSON depth.
An excessive detail trace may itself be refused.

Changes accepts one to four edits to distinct paths, each with subject,
field and value. Subjects are window, variables, `lot:ID` (amount) or
`object:ID` (supplied characteristics except identity). Every subset
including the unchanged control is checked. Budget times subset count
must fit 1024. Sufficient subsets have witnesses. A minimum requires proof
against every smaller subset. Necessity requires a success and exclusion
of every subset omitting that change. Claims are local to those edits.

## Evidence panel and continuity

The coverage command verifies the historical six dimensions and recomputes
four distinct planning questions. The historical 104 units across 16
projections are unchanged. No added source ingestion, representation,
semantic acceptance or execution profile. The source-use HOLD and unknown
global denominator remain. Operational discovery is measured separately
from rule understanding.

* PR #276 can evaluate a manually ordered pair. The reversed list violates
  payment order and neither source alone works. Here discovery finds gather
  before focus, computes three distinct subtypes and two matching symbol
  occurrences, pays the charge and funds the cast. Transfer of control
  removes the shared group and defeats every plan.
* Joint discovery considers 216 decisions. Only seed then loom then send
  then finish works, with two matching color and hybrid choices. Seed taps
  supply the loom charge and determine production. The other source sharing
  that tap cannot help. Beacon remains eligible at targeting. Casting clears
  the hand for finish. One protected unit remains. The blocked variant has
  no solution. Untapping seedSite and restoring priority suffice together.
  Adding a unit alone cannot repair either condition.
* PR #276 accepts zero of these four discovery requests. The native fixed
  order controls remain evaluable. The new computational panel checks four
  answers. Independent interactions use the separate unit-payment reference
  in test_planning_reference over 176 bounded synthetic requests. Count
  each request once, irrespective of payments, ties or assertion count.
  Tests also compare the read-only fictional.fictional_request projection
  with the existing Fictional Duel session on project-authored inputs.
  Explicit hypothetical declarations do not inherit session authority.

Group recurring obstacles by action, field, requirement and stop reason.
For example, exhausted searches with many incompatible source pairs motivate
proving earlier exclusions against the unit enumerator. Unknown state and
missing rules evidence require different remedies. Recommendations grant
no authority to change behavior or sources.

For native reproduction use the PR #276 checkout at
`ac6b25446fb4cc1a3877b23b93b90dfc50669846` and its original procedure CLI.
The additive planning inventory hashes all 384 predecessor dependencies plus
nine planning modules. Run `PYTHONPATH=src:tests python -m unittest test_planning_preservation`
to check the original report, replay, additive files and reversible document
prefixes. All historical ledgers and market bindings retain their scope.
