# Conditional release mechanics

The investigation starts from a settled, two-player position and an authored
descriptor map. These projections grant no current-source status, semantic
approval, admission or gameplay authority. Every line depends on its stated
premises, including excluded characteristics and abilities. A cooperative
response demonstrates a possibility. A finite sequence through a cycle says
nothing about infinite play.

Run both panels from the repository root.

```sh
PYTHONPATH=.:src:tests python -m unittest -v test_release_dynamics test_release_dynamics_questions
```

## Boundaries and reuse

[The schema](../src/release_intelligence/dynamics_schema.py) checks the extended
fields and sends common structure, quantity and cost checks through the
[existing state vocabulary](../src/research_knowledge/state.py). The structural
projection never supplies an effect or spending destination. Use
`validate(defs)` on the entire authored map. For a single request,
`initial(raw, defs)` validates only its reachable closure including generated
templates. `catalog(defs)` supplies built-in token definitions.
`token_name(ability)` gives the generated key, if any. The catalog must remain
unchanged during exploration.

[The frontier](../src/release_intelligence/dynamics.py) inherits native
enumeration limits, payment choices, target selection, control history,
cost commitment and immediate production. It extends each committed
activation before its first checkpoint. Additional sacrifice kinds are
restricted to nonmana costs. For those costs the selected permanent leaves
after mana, life and tap costs. Each choice runs on a distinct copy.
No pending consequence supplies payment. A graveyard return may pay with a
controlled battlefield object. The source never moves as part of that cost.

[Transactions](../src/research_knowledge/effects.py) retain trigger placement,
active-player order, legal target rechecks, generation checks, repeated lethal
batches and the PM-282-001 counter-stock correction. Graveyard recovery to hand
shares the native return-to-battlefield target predicate. A hand object is
inert here. All token departures cease. Artifact graveyard observations use
the whole pre-removal batch, including noncreatures. A move to hand or exile
produces no such observation.

- Life listeners bind the gain or loss magnitude to the causal event. A drain
  has two events. A paid loss can be observed by a permanent about to leave.
  A later loss from immediate production uses the surviving population.
- Draw listeners bind one ordinal per obtained unit. Depletion by mill changes
  the library count and the separate `milled` total. No library identity,
  graveyard card, hidden information or empty-draw outcome is inferred from mill.
- Extra life, doubled life gain, extra positive creature counters and doubled
  positive counters use the affected player's applicable modifiers. A
  replacement event records the original amount, ordered operators and final
  amount. For two additions and one doubling, three operator sequences are
  possible. Indistinguishable copies share one operator, so swapping identical
  sources creates no extra line. Distinct sequences are retained even if
  their quantities coincide. A supported resolution has at most one quantity
  with a replacement-order decision. No general replacement engine is implied.
- Counter modifiers also affect the positive entry counter on undying.
  A new permanent's own static replacement does not modify its entry here.
  The signed net and pending cancellation pairs continue to determine the
  separate pre-checkpoint stocks. Entry tapped supplies status without a tap.
- A Food spends two generic units, taps and sacrifices itself for a pending
  gain of three. A Clue spends two and sacrifices itself for a pending draw.
  A Treasure needs no seed mana and produces one chosen color immediately.
  For these projections, token-entry listeners model creation only in
  scenarios where other token-entry causes are absent.

Use `edges(s, defs)` only on a validated initial value or an internally
generated successor. It returns labelled choices and separate gap codes.
All [predecessor bounds](KNOWLEDGE_ENGINE.md) still apply. Only the
[release comparison](../src/release_intelligence/search.py) binds and checks
a witness against the revision. Unknown tap status, invalid quantities,
target uncertainty and cuts can withhold a complete answer while leaving
individual positive witnesses. The procedures make no allowance for damage
prevention, indestructibility, regeneration, unmodeled costs, hidden zones,
combat, full turns, layer conflicts or delayed effects outside the declared
panel. Exclude any conclusion requiring such behavior.

## Named interaction panel

[The executable questions](../tests/test_release_dynamics_questions.py)
define each initial position, horizon, conjunctive observations, any required
action subsequence and expected Boolean directly. The 120 questions involve
113 named subjects, including 84 additions. Each question uses at least one
addition. The panel constructs one population from the selected authored
observations plus the predecessor roster. No generated route or stored
answer supplies the expected result. Every question requires a complete
report and the presence or absence of a joint witness as appropriate.
Positive reports invoke the public comparison's separate route reconstruction.

| Questions in source order | Main distinction | Witnesses | Bounded exclusions |
|---|---|---:|---:|
| 1–20 | Life event size, response timing and modifiers | 15 | 5 |
| 21–36 | Paid loss, draw ordinals and competing listeners | 12 | 4 |
| 37–56 | Token subtype, generated options and sacrifice | 15 | 5 |
| 57–72 | Opposing control, targets and conversion competition | 10 | 6 |
| 73–97 | Recursion, incarnation, destruction, bounce and untap | 21 | 4 |
| 98–113 | Activation, funding, color and utility | 11 | 5 |
| 114–120 | Depletion and combined follow-up effects | 6 | 1 |
| Total | | 90 | 30 |

For example, a death can fund the eventual sacrifice of a Clue. The Clue
trigger first needs two passes and a resolution. Activating it spends the
two released units. Its sacrifice creates a new obligation above the draw.
With Ulvenwald Mysteries and Parallel Lives the original death produces two
Clues, one remains, and the intervening token effect supplies two creatures.
After eleven actions the player has drawn once and controls three tokens.
A token creature's death instead fails the nontoken test. The negative
question requires that creature to have ceased, excluding the starting token
from the answer.

## Mechanical control ledger

The following identifiers index [hand-derived unit controls](../tests/test_release_dynamics.py).
Method names omit `test_`. Each numbered observation concerns a computational
dependency, consequence or exclusion. The IDs are local engineering labels.
They do not enumerate official rules or independently accepted meanings.
The same implementing agent authored these expectations. There is no blinded
validation claim. The 167 observations include continuity controls for the
previous engine. The count should never be summed with that engine's ledger
or with the named interaction panel. Parameter permutations and repeated
runs do not increase it.

### Life changes

| Method | Observations |
|---|---|
| life_ownership_and_batches | D001 Pending drain leaves both balances intact. D002 Self-drain nets zero with two causes. D003 Opposing drain transfers three. D004 The acting player's own and opposing events use distinct filters. D005 The second controller sees the reciprocal filters. D006 Two listeners per controller give four placements. D007 Switching the active player reverses controller blocks. D008 Both causes preserve magnitude three. |
| life_windows | D009 A leaving source observes its own payment. D010 It misses later production loss. D011 A surviving peer sees both losses separately. D012 The two losses total four before priority. D013 Mana is available while obligations wait. D014 A departed source's first trigger still gains one. D015 The surviving listener can impose the later three-point loss first. D016 Zero life closes priority and suppresses placement. |
| life_replacement_orders | D017 A controlled addition increments one gain. D018 A controlled multiplier doubles it. D019 An opposing addition has no effect. D020 Multiple additions accumulate. D021 Multiple multipliers compound. D022 Every distinct mixed order occurs once. D023 The listener captures the modified amount. D024 Its later loss uses that amount without applying gain modifiers again. |
| replacement_races | D025 Destroying the modifier before resolution leaves the base amount. D026 A modifier still present at resolution applies. D027 Its later removal preserves the recorded amount. D028 Removing the listener preserves its pending consequence. D029 One overflowing order yields a quantity gap. D030 The other order still reaches the exact maximum. D031 Its evidence identifies doubling before addition. |

### Cards drawn or milled

| Method | Observations |
|---|---|
| draws | D032 Two units credit the drawing player only. D033 Exact exhaustion is safe. D034 The drawing controller sees own draws. D035 The opponent sees opposing draws. D036 Ordinals distinguish cards within a single cause. D037 Each controller can order its pair independently. D038 The four labelled choices stay distinct. D039 The nonactive player's scry can resolve first. |
| mill | D040 Opposing mill is capped by the opposing library. D041 The acting player's library is untouched. D042 Mill supplies no draw credit. D043 Neither draw observer triggers. D044 Further milling an empty library adds zero. D045 Default mill addresses self. D046 Emptying by mill leaves priority open. D047 A subsequent draw terminates without a draw trigger. |
| draw_races | D048 A response can reduce an already pending draw. D049 Draw and mill totals conserve the two available units. D050 Terminal shortfall suppresses placement. D051 A paid Clue draw can create another draw. D052 The chain continues through the final obtained unit. D053 Nine pending triggers produce a gap. D054 Six draws with one listener preserve 256 orderings before the edge cut. |

### Token resources, sacrifice and entry

| Method | Observations |
|---|---|
| token_conversion | D055 Generated subtype and control determine available conversion. D056 Treasure offers five immediately sourced colors. D057 Food and Clue each consume two units. D058 Food pays a tap. D059 Clue pays no tap. D060 A ceased producer cannot be reused. D061 Food grants three life. D062 Clue instead credits one draw. D063 One unit blocks both and tapped status blocks only Food. |
| sacrifice_selectors | D064 Food includes a nontoken subtype. D065 Land accepts an artifact land. D066 Treasure excludes Clue. D067 Clue excludes Treasure. D068 The token selector ignores nontoken artifacts. D069 Permanent includes the source itself. D070 Opposing and graveyard objects cannot pay. D071 Mana, life and tap commit before the selected departure. D072 An unfunded payment creates no option. |
| sacrifice_observers | D073 An artifact sacrifice reaches its observer. D074 Food also reaches the subtype observer. D075 A token also reaches the token observer. D076 Noncreature Food emits no creature death. D077 The graveyard observer refers to the move. D078 Sacrifice observers refer to the earlier cost. D079 Only the opposing unrestricted observer joins. D080 Four own triggers have 24 orders above the original activation. D081 A nontoken Food omits the token listener. D082 A leaving artifact observes itself at its old generation. |
| creature_death_filters | D083 Destroying an own token creature reaches the token-death filter. D084 A nontoken instead reaches the nontoken filter. D085 Either can reach an independent artifact-death listener. D086 The opposing-death filter ignores token status. D087 Destruction omits sacrifice effects. D088 A surviving card goes to its owner. D089 Sacrificing a creature token generates both cost and death obligations. |
| entry_filters | D090 Food is an artifact entry. D091 Ordinary creature tokens miss the artifact test. D092 A declared artifact land meets both type tests. D093 Token entry is independent of either type. D094 Opposing observers miss owned entries. D095 A single entry can supply a common cause for different effects. D096 A tapped template preserves status. D097 Doubled Food produces two distinct causes in one batch. D098 The resulting four obligations admit 24 orders. |

### Movement and targets

| Method | Observations |
|---|---|
| hand_movements | D099 Bounce restores owner control in hand. D100 It advances the generation. D101 It clears counters and damage. D102 It resets tap and readiness. D103 Neither sacrifice nor graveyard watchers fire. D104 A hand object has no activation. D105 A bounced token ceases. D106 Uncertain eligibility contributes a gap. D107 Another known target is retained. |
| destroy_races | D108 A target returned to hand invalidates destruction. D109 Failed destruction has no graveyard consequence. D110 It keeps mana spent. D111 It keeps the tap committed. D112 It omits secondary loss. D113 Successful destruction moves to graveyard and applies loss. D114 Only success starts the artifact-departure trigger. D115 A bounce-only lot cannot pay for destruction. |
| regrow | D116 Select only an own creature in the graveyard. D117 Keep the hand-recovery operation on the stack. D118 Success moves to hand. D119 Competing revival invalidates the old reference. D120 The revived object stays in play. D121 A sacrifice observer can target the just-paid card at its new generation. D122 The triggered operation preserves its recovery identity. D123 The card can return to hand before its paid draw. |
| untap_all | D124 Each changed creature produces an untap event. D125 Already untapped creatures produce none. D126 Opponents and noncreatures remain tapped. D127 Untapping does not restore control duration. D128 The two observers can resolve in either order. D129 An untap cost can independently create an obligation. D130 A cost trigger gains life after production. D131 Unknown status leaves the group action unresolved. |

### Counters and recurrence

| Method | Observations |
|---|---|
| positive_counter_replacements | D132 Two positive counters become five or six according to order. D133 One placement event creates one listener regardless of size. D134 Its cause refers to the counter event. D135 A noncreature receives doubling without the creature increment. D136 Opposing targets miss the acting player's modifiers. D137 The target's controller receives the self-trigger benefit. D138 Cancellation follows modified placement. D139 Cancellation preserves the positive-placement observation. D140 Negative persist counters receive no increment. |
| return_and_pm282 | D141 Undying entry can receive three or four positive counters. D142 A counter trigger belongs to the new generation. D143 That trigger can draw. D144 The new positive stock prevents a further undying return. D145 Same-checkpoint cancellation and death preserve both original stocks. D146 No return trigger is created for that death. D147 A survivor carries the net and qualifies at a later sacrifice. |
| return_cost | D148 A graveyard return cannot consume opposing Food. D149 A live source cannot activate this return. D150 Treasure cannot substitute. D151 Tapped Food pays while the source waits. D152 Its cost listener sits above the return. D153 Entry drain occurs after retrieval. D154 Competing activations pay twice but the stale return gives no second drain. |
| clue_cost | D155 A Clue subtype cost accepts token and nontoken Clues. D156 Food is excluded. D157 Only a token also activates the token listener. D158 The draw waits below cost consequences. |
| entry_tapped | D159 A settled position remains as supplied. D160 Reentry applies the tapped condition. D161 There is no tap event. D162 The land-entry listener still observes reentry. D163 A tap-required output is unavailable. |
| simultaneous_artifact_departures | D164 Losing a peer bonus can expose two simultaneous artifact deaths. D165 Both departures share a batch. D166 Each leaving artifact observes itself and its peer. D167 All 24 orders survive, with both sources already in graveyards. |

Additional unnumbered tests compare the first expansion on all 110 inherited
subjects, validate malformed descriptors, check loss before a multi-card draw
and exercise a generated listener targeting a graveyard card at entry.
