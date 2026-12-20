# Whole-family decision questions in the private research profile

The land comparison uses `private_research.options` to ask which initial
productions preserve the ability to announce a utility activation or spend
elsewhere, and which can fund **both on one continuation**. Keeping an
option, taking an action, passing priority and resolving an effect answer
different questions. The family slice uses declared hypothetical actions.
A V1 pass pair cannot establish an opponent response opportunity.

## Run a safe question

From the checkout root with project dependencies installed:

```sh
export PYTHONPATH=src
python -m private_research.options gate 3 sail sink --prefer sail --index 0
python -m private_research.options delayed 10 e f --index 0
python -m unittest discover -s tests -p 'test_research_options.py' -v
```

The CLI accepts two project fixture selectors. The Python API accepts
structured [V1 family requests](MECHANICAL_FAMILIES_V1.md). Supply only
authorized declarations. Keep expected report IDs independently.

```python
from pathlib import Path
from card_rules_pilot.contract import read_json
from private_research import options

q = read_json(Path("tests/fixtures/mechanical_families_v1/gate.json"))
r = options.compare(q, ["sail", "sink"], 3, preferences=["sail"], index=0)
assert r["lost_at"] == {"sail": 1}
assert options.verify(q, ["sail", "sink"], 3, r["witness"]) == r["final_states"]
# On later review, use the original request and separately retained ID
# options.replay(q, saved_report, expected_id=retained_id)
for lot in q["root"]["pool"]:
    lot["uses"] = []
trial = options.add_lot(q, ["sail", "sink"], 3,
                        dict(id="third", kind="U", uses=[], amount=1))
assert trial["before"]["all_separately"] and trial["sufficient"]
```

Open spends North or South. Spending North removes Sail and leaves Sink.
With restrictions lifted one unit remains, sufficient for either use but
insufficient for both. Adding one unrestricted unit changes the joint
answer. This single-change comparison recomputes each population and
certifies only the observed negative-to-positive change. It cannot
establish that the intervention is necessary or minimal. Do not supply a
prefix pinned to an incompatible initial pool.

## Interpretation

- Supply two or three different action IDs. Each requires **another**
  occurrence following the checkpoint, including an eligible inserted
  producer. The absolute horizon runs from the start, up to 16. By default
  the witnessing suffix must reach an empty stack. `settled=False`
  permits outstanding obligations. The prefix keeps V1 first-hit,
  verified-prefix, staged-goal, protection and ranking semantics.
- `option_counts` counts checkpoint histories retaining each option.
  `all_separately` asks if some one checkpoint retains every option
  separately. `jointly` and `joint_count` require a common continuation in
  any order. A successful prefix contributes once per query, regardless
  of how many suffixes witness it. `:joint` is outside the action alphabet.
- `classes` groups histories by their answers, never by visible board state.
  Supply preferences explicitly as a subset of option IDs and/or `:joint`.
  A strict superset on these coordinates dominates. Equal projections tie.
  Each row identifies dominated classes by representative ordinal and
  counts all tied histories including itself. Other trade-offs remain
  incomparable. V1 prefix scores describe only the checkpoint question.
- `examples` gives the first zero-based V1 ordinal per positive answer.
  Supply `index` to reconstruct any checkpoint and its positive routes.
  `verify` validates the offered positive paths alone by replaying each
  transition and checking fresh uses. Only full replay verifies the
  distribution and negative or optimality claims. The implementation ID
  binds the V1 predecessor and the two additional package and query files.
- `irreversible` reports how many successful histories first lose each
  previously possible option at each absolute step. The earliest loss
  includes an example ordinal. `lost_at` gives the selected path's losses.
  An option absent throughout has no decision-induced loss. The reference
  set consists only of histories reaching the same declared checkpoint.
- Gaps and limits keep known positive examples. Unproved existence returns
  null. Missing coverage withholds option counts, losses, classes and
  dominance. A separately complete prefix can retain its own count and
  rank even when continuation discovery is interrupted.

## Why the comparison scales

A forward pass over the V1 decision graph adds incoming history counts
once per labeled edge. Keep the first ordinal by adding earlier siblings'
successful suffix counts. One actual state represents each exact hit.
The continuation search shares work across all hits and options within
one call. Its key adds the set of newly used options to full state and
absolute depth, using only V1's existing single-lot ordering proof. The
unchanged state carries generations, linked objects, payments, retained
lot permissions, pending causes, event observations, shared decisions and
remaining uses. Each original payment and event trace is reconstructible
from its own path. No cross-call cache participates. An action exhausted
under its monotone use limit cannot occur again. Continue when settling
a pending obligation could make an earlier additional use count.

A reverse pass propagates the union of individually proven **answers**
up the prefix graph. Joint success is itself a separate answer established
by an actual suffix. A loss occurs exactly when a parent's answer
disappears at a child. Weight that edge by paths to its parent times
successful paths from its child. A lost answer cannot reappear underneath
the child, so no history is charged twice for one option.

The prefix retains all V1 limits. One pooled continuation run replaces
up to 32 separate continuation runs in the eight-row display. Allocate
one root edge budget per requested action across this entire pool
(at most 3,072 total edges), with a single 32,768-tick limit, 16 MiB of
canonical keys and 384 KiB cumulative serialized decisions. No per-hit
reset. Preserve the 64 KiB request, 512 KiB result and V1 structural
bounds. On the delayed fixture a trial shared cap of 1,024 edges stopped
before all answers. The two-option budget finishes using 1,340 edges.
A one-edge root budget exercises incomplete discovery and retention of
the first positive joint witness.

## Independent comparisons

The delayed example places the unique triggering producer before its
award and interleaves any ordered subset of five peers. After casting,
there is time to resolve and use each remaining requested producer.
Choosing neither E nor F earlier leaves four available prefix producers,
giving 106 histories. Avoiding either one leaves five, giving 685 per
option. The test enumerates the placements without evaluating a graph
and checks every loss histogram. All 5,056 first-hit histories contribute,
including 3,792 with neither option left.

A focused local comparison used the same three cases in separate
predecessor and successor processes. Times include identity checks.
Memory is process high-water RSS through each case in KiB. Edge counts
cover continuations only. These single observations measure scope and
cost on one machine.

| Question | V1 compared | New compared | V1 / new edges | V1 / new seconds | V1 / new KiB |
|---|---:|---:|---:|---:|---:|
| Nine lots, one preserving payment | 8 | 9 | 0 / 1 | 0.123 / 0.066 | 39,556 / 39,524 |
| Delayed E and F | 8 | 5,056 | 863 / 1,340 | 1.198 / 1.354 | 40,324 / 41,400 |
| Gate | 2 | 2 | 6 / 2 | 0.114 / 0.060 | 41,136 / 43,064 |

The ninth payment is the sole positive Sail witness even with unrelated
uncertainty. Delayed uses 112 distinct hits, 612 continuation keys and
840 reused visits. Independent tests also enumerate distinct lot
assignments with competing restrictions. These are conditional computational
and interaction gains. They grant no additional source rights, semantic
admission or gameplay authority.
