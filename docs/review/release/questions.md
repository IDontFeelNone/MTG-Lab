# Engineering review of the 120 named questions

A separate reviewing agent read every case in [source order](../../../tests/test_release_dynamics_questions.py).
The expected flags were visible. I used only the two authored premise sets
([additions](../../../src/release_intelligence/roster.py) and
[predecessors](../../../src/research_knowledge/cards.py)) and the public
[conditional procedure](../../RELEASE_DYNAMICS.md) and [V1 guidance](../../KNOWLEDGE_V1.md).
I did not run the engine, inspect its implementation or outputs, or access private inputs.

I checked the starting objects, controllers, costs, eligible targets, timing and joint
observations case by case. I counted one action per activation, including immediate
production, and three per stack item for two passes and resolution. A response by
the other player can also require a priority pass. I assumed A opens with priority
unless specified, starting life is 20 unless supplied, and graveyard cards belong
to their indicated players. Goal prefixes can leave work pending unless marked settled.

## Independent predictions

The middle column lists **all 30 bounded exclusions**. I found a feasible prefix
for each of the other 90 questions. The last column gives selected reasoning for
each group.

| Questions | Excluded | Checks against the observations |
|---|---|---|
| 1–8 | 4, 8 | One gain advances one listener even at four life. Two gains cost 14 actions with both payoffs. Adding one and doubling in opposite orders gives four or three. |
| 9–16 | 12, 14 | The opposing listener sees the Citadel's three. A local listener misses its own payment. Four resolutions after activation reach the loop prefix, but lethal loss stops the next gain. Doubling the gain leaves the loss alone. |
| 17–20 | 17 | A counter needs action seven. One damage can kill the Priest while the counter waits. The departed Faithmender supplies toughness five and no longer doubles it. |
| 21–28 | 23, 25 | Losses of one and three bind that many draws. Creature damage supplies no player loss. Lethal loss suppresses placement. Two successful draws supply two counter events, each independently increased. |
| 29–36 | 32, 34 | The nonactive player's listener resolves first. Losing two from two prevents recovery. Haruspex excludes itself. Familiar adds its own draw. Reaper's loss creates a separate Vilis draw. |
| 37–44 | 38, 41, 44 | Food contributes to artifact production and pays Ironworks. It misses both creature checks. Making and eating it costs four units including green. Creation and sacrifice each reach Bats. |
| 45–50 | 46, 50 | A nontoken death supplies the Clue and two units. Its sacrifice places the creature effect above the draw. Doubling leaves one Clue and two creatures. Treasure first supplies mana on action five with scry pending. |
| 51–56 | None | Treasure feeds both Bats events. Two creatures double to four. Three entrants cost three separate loss resolutions. One can fund another Altar activation. Cookie qualifies as both artifact and creature. |
| 57–64 | 60, 63 | The activated ability can choose its departing source. The later sacrifice trigger cannot. Devil observes either player's sacrifice and can observe itself, while Bloodbriar requires its controller's sacrifice. |
| 65–72 | 65, 67, 69, 71 | The opponent cannot provide a sacrifice payment. Yahenni needs an opposing death. Pet can pay for Hauler but cannot also pay Altar. Wurm's death supplies only the draw. |
| 73–78 | 74, 78 | Reclamation needs an owned graveyard target and costs two life. Either race consumes two activations and two resolutions. The slower operation loses its target or source. A loss draw can precede recovery. |
| 79–85 | None | Positive entry stock can double twice or become three or four by order. Persist stays negative. A departed token cannot return. Blink changes the target's generation before destruction. |
| 86–92 | 88 | The Forest response fits six actions including a pass. A destroyed Forest cannot act later. Gardener dies to one damage. Vandal returns and destroys Ring. The two bounce cases leave no death reward. |
| 93–97 | 94 | Untapping the Myr preserves control duration. Blink and a Clue consume five units. Treasure restores black. Returning Mulldrifter takes four resolutions including the two counter effects. |
| 98–106 | 101, 104, 106 | Repeated Tomb costs four life. Key nets five mana. Monolith and Ring reach four after paying four. Freshness blocks the Thrull's tap, while haste permits Tribe. Tapped Swamps still count. |
| 107–113 | 108, 112 | Four hybrid costs accept the mix. Two blue miss white. School can convert two colorless to white. Skull permits both uses. Canopy needs its tap for either choice. Cataract's response fits nine actions. |
| 114–120 | 118 | Mill caps at available stock. Drawing first leaves two for Supplier. Food entry and sacrifice reach different listeners. Lethal payment stops Treasure. Guide can target the paid Necromancer. Queza's gain leaves another draw pending. |

## Findings and limits

- In the initial version, 4 stopped at seven actions. Even two erroneous loss triggers
  would need ten. The revised horizon allows both. In 92, directly blinking the
  Traveler token met the original tests in four actions. The revised goal requires
  the Adept's bounce to resolve on that token.
- I rechecked the revised settlement requirements in 19, 72, 73, 91, 92 and 114.
  A pending consequence could previously hide an unwanted reward or loss. I have
  no remaining disagreement with the expected Booleans.
- I counted 113 distinct names, including 84 additions, with an addition in every
  question. The 120 cases include matched contrasts. For example, 6–7 and 82–83
  each ask about both orders of one interaction. They are separate outcomes of
  shared mechanisms. Question 49 establishes one color, and 13 and 120 establish
  finite prefixes only.
- This checks conditional reasoning. It does not establish implementation fidelity,
  runtime search completeness, official meanings, source currency or gameplay authority.
