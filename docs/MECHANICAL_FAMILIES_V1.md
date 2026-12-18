# Composable Mechanical Continuation and Plan-Family Intelligence V1

The [transition evaluator](MECHANICAL_TRANSITIONS_V1.md) can find a path.
This successor answers which histories lead to a supplied goal, which
decisions preserve a future option, and how to reconstruct a single history
without printing the whole family. All results are conditional on explicit
hypothetical declarations. No execution or strategic value is inferred.

## Run a question

From a clean checkout use the standard environment. Inputs and saved
reports use canonical JSON with a final LF. Keep expected IDs separately.

```sh
export PYTHONPATH=src
d=tests/fixtures/mechanical_families_v1
run=card_intelligence.families
python -m "$run" explain "$d/kiln.json"
python -m "$run" compare "$d/gate.json" 3 sail sink
python -m "$run" detail "$d/pending.json" 0
python -m "$run" detail "$d/coil.json" 0 --best
python -m "$run" page "$d/delayed.json" 5054 --limit 2
python -m "$run" evaluate "$d/delayed.json" > /tmp/mtg-family.json
id=$(python -c 'import json; print(json.load(open("/tmp/mtg-family.json"))["report_id"])')
python -m "$run" replay "$d/delayed.json" /tmp/mtg-family.json --expected-id "$id"
python -m "$run" coverage
```

**Gate.** Open consumes one of two U lots. Spending North retains only
the route to Sink. Spending South retains only Sail. If both lots are
unrestricted, either path preserves each option separately. One remaining
unit cannot buy both. A third unit can change that conclusion. In the
Bank variation a longer prefix irreversibly commits a different payment
and preserves both routes. The one-step prefix loses Sail.

**Kiln.** The system discovers Open, three firings, Nexus and the linked
exit. Each firing sacrifices Ember and spends R. Rebirth returns Ember
and releases C. Temper releases G. Each listener needs its own pass pair.
Three cycles change Ember's generation to six. Casting and resolving
Nexus costs the six new units and two more edges. Only the opening that
kept North can reach Sail on step 13. Pending starts inside this interaction
after the opening and first sacrifice. A second sacrifice on step five
satisfies its first new checkpoint. No prior event can satisfy that clause.

**Coil and Pendulum.** Pulse creates a U lot and untaps a device. Drain
retaps it and costs life. The solver discovers when to spend three lots
and sacrifice the switch to stop further pulses. Even the last queued
Drain must resolve. With seven life there are 35 distinct surviving routes
at depths 8, 10, 12 and 14. Pendulum has optional repeated obligations
with 15 distinct exits through depth 16. These are finite computations.

## Request and public API

Use `card_intelligence.families.reports`. A request has `version` equal to
`mechanical-families-v1` and a complete V1 transition `root`. Optional
`horizon` is the **total** number of edges including any prefix, 1–16,
defaulting to the root depth. A pass pair resolving the top is one edge.
Root V1 limits remain in force, including at most ten uses per definition.
Root ranking always covers the entire history including inserted producers.

Absent `stages` the historical goal is tested initially and after every
edge. A list of 1–8 explicit stages replaces its goal clauses while
preserving global protections, reserves, shared choices, ranking and budget.
Each stage consumes at least one new edge and ends at its first satisfied
boundary. No two checkpoints consume one edge. Its fields are the V1
cumulative `required` (default empty), `times`, `events`, `resolved`, `mana`,
`life_min`, `terminal`, `condition` and `settled` (default true). At least one
positive requirement is needed. Optional `fresh_event`, `fresh_action` and
`fresh_resolution` each name one type or label that must occur on the
matching edge itself. The inserted producer is also an action. All clauses
are conjunctive. `protect` adds object protection during this stage including
its matching edge. No silent reset of previous uses, links, observations
or resources occurs.

Optional `prefix` requires stages. Supply a complete first-hit V1 `plan`,
its independently retained `expected_id` and positive `through` step.
The original plan is fully checked against the exact root, including any
discarded tail. Only the verified prefix is committed. For a family
witness from a question without its own prefix, also supply `source`
containing exactly its supplied horizon and/or stages, or an empty object
if both were omitted. Nested attestations are refused. A different
through value asks a different question. A valid hypothetical history
proves no prior external action occurred.

* `evaluate(q, optimize=True)` returns a bounded decision graph. Index zero
  is the reconstructed start. Each edge is a decision and child index.
  `count` is the number of first-hit histories. `depths` counts absolute
  lengths. `best_score` is lexicographically minimal and `best_count` counts
  all ties. `mandatory` intersects committed labels over all successes.
  `minimum_spent` gives a lower bound attained separately per starting
  lot. These minima need not occur on the same path. No necessity is
  returned for an empty family.
* `page(q, start=0, limit=1, best=False)` rebuilds the graph once and
  directly replays 1–8 selected histories from scratch. Indices are
  zero-based, with best-only indexing available on complete results.
  `verify(q, witness)` follows individual decisions and checks payments
  without searching or consulting the graph. Trace records include
  occurrences, state identities, outstanding obligations and resource
  changes. `replay(q, report, expected_id=...)` requires an independently
  retained identity and exact recomputation for all four report types.
  Internal graph helpers only consume trusted in-process structures.
* `compare(q, options, horizon, settled=True)` first discovers the checkpoint
  family. Two or three distinct option labels ask for **one additional
  use** of each, separately and together in any order. The new total
  horizon is at least the original horizon. Compare up to eight checkpoint
  histories. Positive cells include an audited continuation. Missing options
  remain unknown when evidence is incomplete. `first_difference` is the
  earliest differing decision of the compared pair. On a complete panel,
  `lost_at` gives the first step whose prefix has no preserving checkpoint
  completion among those histories. This is the latest divergence from
  any preserving history. It says nothing about disabling an action under
  changed premises. Calling the operation on a truncated family cannot
  certify a negative across all prefixes.

## Why sharing is safe

Every node belongs to a single immutable question. The key is the full
canonical state bytes, absolute depth and stage. State includes counts,
incarnations, stack and cause identities, captured references, links,
shared decisions, spent total, event and resolution histories, terminal
status, life, each lot ID, remaining amount and spending permissions.
Every path remains represented by its own incoming decisions. Unobservable
differences in the history never remove a path. Score inputs are functions
of this state and depth. New objective clauses advance before lookup.

One conservative exception concerns storage order. When every permitted
payment consumes at most one unit, split enumeration uses eligible IDs
and capacities. Only one spend event can occur. No operation reads pool
position. Sort lots **for keying only** in that domain. Otherwise preserve
their order. Keep step-dependent award labels and all pending serials.
Reconstruct the original pool presentation from the selected path. No
renaming or state digest authorizes merging. A visible-board comparison,
a recurrence annotation or an aggregate balance is insufficient.

Each edge strictly increases depth. Terminal goals contribute one path,
dead ends zero. Sum children once per labeled edge, including repeated
destinations. Apply the same recurrence over depth totals and tied
optimal paths. Select an index by subtracting consecutive child counts.
Only visit the chosen suffix. Full replay regenerates the graph, cuts and
counts. A graph with edited counts or deleted siblings cannot validate
itself. `optimize=False` disables sharing and exclusion for small comparisons.

Before expansion, a lower bound takes the maximum of remaining stages,
missing non-window commitments and missing inserted commitments. An
edge can provide at most one of each. Cumulative obligations across
stages use maxima to avoid double charging. Only a strict deficit cuts
the branch. The historical fixed-kind exclusion remains restricted to
unmodified root questions in its original static domain. Delayed awards
disable it. Positive solutions beside refused or missing alternatives
remain FEASIBLE and incomplete. A global search stop without a witness is
INCOMPLETE. Only a complete bounded negative is INFEASIBLE. Other outcomes
preserve UNRESOLVED, UNSUPPORTED and REFUSED. Exact totals, best paths,
mandatory actions and minima are withheld on incomplete searches.
`found` is a capped observed lower bound. Gap and obstacle counters
describe search encounters, without multiplying them by path multiplicity.

Repeated boundaries compare successive observations of the same action
or resolution label. `same_boundary` compares the recorded state ignoring
stack audit serials and cause IDs with unchanged stage after the prefix.
Remaining horizon is reported separately. Mana, life and generation changes
and the next label explain productive, depleted or changed repetitions.
No such annotation permits pruning or proves infinite play.

## Bounds, evidence and continuity

V1 transition and quantity limits remain applicable. Each search uses
at most the root budget of 1,024 accepted graph edges and 32,768 work
ticks including lookup. Up to 1,025 nodes are possible. There is a
384 KiB graph construction allowance (272 units per node plus serialized
decision sizes and edge overhead), 16 MiB of stored canonical key material
and signed 63-bit positive count capacity. A limit stops certification.
The 64 KiB request and 512 KiB final report limits apply independently,
including additional JSON structure limits. An excessive encoding refuses.
Comparison runs at most 33 such searches. The 16-step horizon covers the
13-step chain with an additional three response opportunities while
bounding direct verification and recursion.

For n delayed-production sources, k selected including the unique enabler
give choose(n−1,k−1) times (k+1)!/2 placements. The award follows that
enabler and precedes the final cast. Five sources yield 685 histories.
Six give 1, 15, 120, 600, 1800 and 2520 at depths 3 through 8. V1 retains
144 and 136 respectively before its storage stop. The successor reaches
both totals within 304 and 816 evaluated edges. The six-source graph uses
368 nodes because it conservatively preserves actual cause and lot labels.
The independent test reconstructs every decision vector, compares against
a separate permutation oracle and exercises ranking and paging.

[Coverage](MECHANICAL_COVERAGE_V1.md) retains six independent dimensions.
No new ingestion, structured rule units, semantic approvals or execution
profiles. Keep 104 reference identities in 16 projections and the 24-unit
historical context within their original scope. Preserve the previous
22-question panel, its 15 gains and five newly complete families, seven
separate integration questions and two controls. Report computed families
and independent interaction evidence separately. No global denominator.
The full-corpus hold and all admission and execution restrictions remain.

For historical CLI reproduction use a detached checkout at
`c803ae8fc4901cd9e719a7dce8225a76edf39b49` and the original transition
request and report ID. The 401-file identity stays
`sha256:27dbedf09893321c8694fec60ce59a20220b0be63113338106cceb961827562e`.
The 407-file successor covers those files and six additional modules.
No historical interpretation or ledger is migrated.
