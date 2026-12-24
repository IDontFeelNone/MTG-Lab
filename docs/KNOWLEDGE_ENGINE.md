# Conditional mechanical successors V1

This is a two-participant analytical model for bounded questions on supplied
projections. A successful path establishes feasibility under its inputs. There
is no grant of semantic acceptance, current Oracle verification, source rights,
private admission, legal gameplay or execution. An opponent's cooperation in
an existential witness is an assumption. No adversarial guarantee follows.

## Entry and action evidence

From a checkout with project requirements installed, use
`PYTHONPATH=src:tests python -m unittest -v test_knowledge_engine`.
For one exact edge, run the following at the same root.

```sh
PYTHONPATH=src python - <<'PY'
from research_knowledge import cards, engine
catalog = cards.descriptors()
q = dict(objects=[dict(id='mill', card="Ashnod's Altar"),
                  dict(id='traveler', card='Doomed Traveler'),
                  dict(id='listener', card='Zulaport Cutthroat')])
s = engine.initial(q, catalog)
edges, gaps = engine.edges(s, catalog)
assert not gaps
for a, child in edges:
    if a.get('sacrifice') == 'traveler':
        print(a['events'], child['pool'], [x['effect'] for x in child['stack']])
PY
```

The two orders each produce one two-unit colorless lot immediately and two
pending consequences. They give different next resolutions. The saved
activation history must retain both the paid victim and the ordering.

Use the discovery API for full questions and verified replay. The lower
[engine](../src/research_knowledge/engine.py) operates on internal values.
Start with [initial](../src/research_knowledge/state.py) and an unchanged
trusted descriptor map. Never import an intermediate state or treat alternate
fixture descriptors as Card evidence. The catalog supplies types, projected
abilities, optional toughness and haste. Missing siblings, faces, replacement
effects and timing exceptions outside the selected projection remain unknown.
Only use a panel for questions independent of these omissions.

- `objects` names unique supplied IDs and Card keys. A and B are reserved.
  Absent controller means A. Absent owner expressly stipulates owner equal
  to controller for this scenario. Supply each separately when they differ.
  Default zone is battlefield. A supplied graveyard object belongs to its
  owner. A fresh object defaults to zero counters and damage, untapped,
  activation enabled, target eligible and control duration satisfied.
  `enabled`, `eligible`, `tapped` and `ready` may be null for uncertainty.
  These declarations are scenario facts, not inferred source properties.
  Eligibility and enablement assumptions persist on the identity across zone
  changes. Restrict queries accordingly. Re-entry resets readiness and marks
  a new generation. Initial positions must already be settled. They emit no
  retrospective triggers.
- Initial `pool` lots carry id, kind, positive amount, optional player (A)
  and permitted operations in `uses` (all if empty). The acting player's
  pool funds an action from already released lots. A new mana lot retains
  source, source generation, ability index, kind, quantity and permissions.
  A nonzero `sink` enables a separate generic cost of 1–99 in A's window.
  It has no attached spell, stack entry or automatic rule consequence.
- `life`, `library`, `palette` are maps by player. Defaults are 20 life,
  40 library units and unknown commander colors. An explicit empty palette has
  no selectable color in this profile. `drawn` counts obtained units, and
  `scry` counts instructions only. Neither invents individual library
  identities or draw-trigger semantics. The model treats damage to players
  as equal life loss. No prevention, damage replacement, lifelink, combat,
  regeneration, indestructibility exception or special damage recipients.
- `priority` and `active` default to A. Null priority blocks exploration.
  A response restarts the consecutive-pass count and its actor retains
  priority. Two passes on a nonempty stack enable exactly one resolution.
  The active player regains priority. Empty-stack passes occur only for the
  explicit step-end query `expire=true`. An additional expiry edge empties
  both pools and ends the analysis. There is no turn simulation.
- `edges` returns (action, child) alternatives and separate gap codes. Every
  activation records object, generation, ability index, player and effect,
  with target and target generation, victim, color, hybrid mode, per-lot
  payment and exact requirement assignments when applicable. The
  [existing cost projections](../src/card_intelligence/procedures/costs.py)
  and [allocation enumerator](../src/card_intelligence/transitions/payment.py)
  handle ordinary, numeric and hybrid costs. Variable, snow and Phyrexian
  cost classes do not receive invented assignments.
- A [transaction](../src/research_knowledge/effects.py) copies its input,
  chooses the target before costs, commits one payment, applies the effect
  immediately only for the modeled mana class, then checks consequences.
  The offered atomic cost templates allow one tap or untap, life, mana
  and up to one sacrifice. Their supported order pays mana, life, tap or
  untap, then sacrifice. No intervening choice, resource production or
  resolution is allowed inside that template. The modeled events have
  step-local IDs for causal references. A single payment batch has no
  mechanically significant lot order.
- Stack top is last. Trigger records preserve observed cause, source,
  generation and player. Simultaneous deaths see the same pre-removal
  watchers. Triggers waiting at a placement point are ordered by active
  player then nonactive player, with all permutations within each player's
  group and all supported target choices. No sorting of identifiers decides
  resolution order. Ordinary triggers cannot retroactively pay a cost.
  A failed single-target resolution still consumes the entry. A stale
  returning object cannot receive a second benefit. Plus and minus counters
  contribute their net to toughness. For each incarnation, retain both
  stocks until the checkpoint. A death in the same batch as cancellation
  observes both pre-batch stocks. An opposing pair blocks both undying
  and persist here. A survivor carries only the net into a later batch,
  even if loss of a static bonus causes another death immediately. Match
  death and cancellation events by batch within the edge. Token copies and
  generated treasures remain distinct. Token doubling is limited to
  commuting multiplicative replacements. The continuous modifiers supported
  here grant haste or a fixed toughness bonus to controlled peers. No general
  layer system is assumed.
- A state-based checkpoint repeats simultaneous creature removal while a
  death changes a relevant static bonus. Nonpositive life or an unsatisfied
  draw request stops evaluation at a terminal condition. No winner or
  recovery procedure is inferred. A bounded repeat count is never a proof
  of sustainable repetition.

The initial declaration uses the predecessor's 64 KiB JSON limit. The
analytical frontier permits 32 object identities including ceased tokens,
24 starting lots, 40 live lots, 1,000,000 units per kind per player,
16 stack entries and eight waiting triggers per transaction. At most eight
ability descriptors per subject and 64 referenced descriptors per position
are accepted. The engine cuts one successor enumeration at 256 returned
edges or 16,384 charged splits, variant and ordering steps. Returned
positives survive cuts. The discovery graph independently bounds total work,
depth and storage. A limit, relevant missing context or unsupported payment
never proves a negative. Gaps are conservative for a general frontier even
when a more specific question might admit an additional exclusion proof.

## Independent behavioral ledger

The following 64 numbered dependencies are checks of original functional
procedures, not official rule citations or new semantic admissions. Several
build on earlier single-player or mana primitives. Each expectation below
is derived separately from the successor implementation and exercised in
[Mechanics](../tests/test_knowledge_engine.py). Method suffixes omit
`test_`. These probes establish conditional behavior and exclusions. They
are engineering checks by the implementing team, without independent human
verification of Card text.

| ID | Computation that must change | Check |
|---|---|---|
| 01 | Tap cost requires untapped object | control_duration_matrix |
| 02 | Untap cost requires tapped object | control_duration_matrix |
| 03 | A creature tap-symbol cost requires applicable control history | control_duration_matrix |
| 04 | The same restriction applies to creature untap-symbol costs | control_duration_matrix |
| 05 | A noncreature ignores the creature history gate | control_duration_matrix |
| 06 | Intrinsic haste bypasses that gate | control_duration_matrix |
| 07 | A continuous haste grant reaches controlled creatures only | control_duration_matrix |
| 08 | Controller rather than owner supplies an activation | control_duration_matrix |
| 09 | Explicit C requires a matching slot | independent_payment_matrix |
| 10 | Generic demand can use a remaining slot of any kind | independent_payment_matrix |
| 11 | Hybrid branches demand one selected alternative | independent_payment_matrix |
| 12 | Restricted lots exclude ineligible action destinations | independent_payment_matrix |
| 13 | A lot can split across exact and generic costs only within its capacity | independent_payment_matrix |
| 14 | Paid production cannot fund itself | provenance_and_paid_production |
| 15 | Battlefield population excludes opposition and graveyard for controlled Swamp counting | provenance_and_paid_production |
| 16 | Previously paid lots cease to be spendable | provenance_and_paid_production |
| 17 | New lots retain spending restrictions | provenance_and_paid_production |
| 18 | Missing palette affects eligible color alternatives, unlike an explicit empty set | palette_known_relevant_and_unreachable |
| 19 | A failed tap or payment prerequisite can discharge an irrelevant missing choice | palette_known_relevant_and_unreachable |
| 20 | Insufficient life blocks the composite cost | payment_denial_is_atomic |
| 21 | A sacrifice can only select a controlled permanent | payment_denial_is_atomic |
| 22 | Another-creature sacrifice excludes the source | payment_denial_is_atomic |
| 23 | Failed payment leaves resources, tap status, victims and event queues intact | payment_denial_is_atomic |
| 24 | Paying exactly the life balance is possible before the terminal checkpoint | life_payment_and_terminal_checks |
| 25 | Same-ability loss occurs immediately while a separate tap trigger waits | life_payment_and_terminal_checks |
| 26 | Priority gates another player's activation | window_pass_response_and_expiry |
| 27 | A response cancels a previously started pass sequence | window_pass_response_and_expiry |
| 28 | Two passes permit one top resolution and restore active priority | window_pass_response_and_expiry |
| 29 | A target already tapped produces no extra tap and keeps its mana | window_pass_response_and_expiry |
| 30 | Step expiration removes outstanding lots | window_pass_response_and_expiry |
| 31 | Losing a target after commitment does not refund payment | response_target_lost_costs_committed |
| 32 | A returned object with the same ID no longer satisfies an older target | blink_discontinuity_and_entry |
| 33 | The blink template returns a nontoken tapped under its owner with fresh history | blink_discontinuity_and_entry |
| 34 | An entry consequence is controlled by the returning object's controller | blink_discontinuity_and_entry |
| 35 | A token cannot return after exile | blink_discontinuity_and_entry |
| 36 | A departing listener can observe its own death | trigger_order_and_lki |
| 37 | Active player's pending triggers are placed below the nonactive player's | trigger_order_and_lki |
| 38 | The same player's simultaneous triggers admit independent resolution order | trigger_order_and_lki |
| 39 | A targeted drain trigger allows either player as target | trigger_order_and_lki |
| 40 | A supported replacement doubles token quantity before entry | token_replacement_and_follow_up |
| 41 | Each entering creature can cause a separate life-gain obligation | token_replacement_and_follow_up |
| 42 | A token can be sacrificed once and ceases after departure | token_replacement_and_follow_up |
| 43 | A nontoken-only death filter excludes a token death | treasure_and_non_token_filter |
| 44 | An unresolved treasure trigger supplies no current resource | treasure_and_non_token_filter |
| 45 | A resolved treasure can convert once into one chosen color | treasure_and_non_token_filter |
| 46 | Undying-like return requires no positive counter and returns with one | counter_eligibility_and_repeat_exit |
| 47 | Persist-like return requires no negative counter and returns with one | counter_eligibility_and_repeat_exit |
| 48 | A second return activation cannot retrieve the old incarnation | skeleton_stale_return |
| 49 | A graveyard target is selected before a source sacrifices itself | doomed_revival_and_first_entry |
| 50 | An omitted optional target allows draw while a selected invalid target stops the entire effect | yawgmoth_counter_draw_and_failed_target |
| 51 | A survivor of cancellation regains eligibility for a later death | yawgmoth_counter_draw_and_failed_target, test_simultaneous_loss_vs_later_death |
| 52 | Loss of a continuous peer bonus can expose a second batch of lethal creatures | checkpoint_chain_and_last_known_amount |
| 53 | A sacrificing effect can use toughness immediately before the payment | checkpoint_chain_and_last_known_amount |
| 54 | A draw shortfall consumes the available cards and ends evaluation | partial_draw_and_end |
| 55 | An external tap fires a tap listener but not another source's same-ability loss | external_tap_vs_activated_loss |
| 56 | A mixed-type target qualifies once under a type union | type_unions_and_no_priority |
| 57 | Unknown priority prevents an affirmative activation decision | type_unions_and_no_priority |
| 58 | Departing simultaneous watchers observe each other's deaths | damage_state_and_simultaneous_departures |
| 59 | Lethal marked damage causes removal and a separate death obligation | damage_state_and_simultaneous_departures |
| 60 | Damage to a player reduces life without a permanent death event | damage_state_and_simultaneous_departures |
| 61 | Lack of prior control does not block a non-tap sacrifice cost | death_draw_order_and_sacrifice_does_not_require_ready |
| 62 | Draw after life loss finishes before a terminal check | death_draw_order_and_sacrifice_does_not_require_ready |
| 63 | An all-player Elf predicate counts opposing Elves, unlike a controlled creature predicate | control_and_all_player_population_predicates |
| 64 | A pending self-counter cannot follow the source into a new generation | incarnation_does_not_transfer_counter |

Further controls cover cancellation of opposing counters, last-known toughness,
lethal damage, repeated state checks, simultaneous watcher disappearance,
partial draws, non-tap costs on newly controlled creatures, source incarnation
changes, unknown target isolation and quantity overflow. The activation
truth table exercises 64 configurations. A separate two-slot reference uses
permutations of three individual units to enumerate 432 eligibility and
color configurations, each checked under both pool orders. Counts refer
to the enumeration domain and do not inflate the 64 dependency rows.
