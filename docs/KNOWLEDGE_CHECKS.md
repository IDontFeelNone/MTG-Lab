# Second engineering check of projected mechanics

Run `PYTHONPATH=src:tests python -m unittest -v test_knowledge_rules` at the
checkout root. The 13 methods in [RulesPanel](../tests/test_knowledge_rules.py)
check 57 distinct entries in the [functional ledger](KNOWLEDGE_ENGINE.md).
These are bounded observations of conditional behavior. Each number links a
decision below to its ledger row. Numbers do not identify official rules.

A separate engineering agent derived these controls from the declared
contracts and named projections before executing this matrix. The agent had
previously inspected the code and part of the roster tests during review.
This is a second derivation, without blinding, independent source review or
fresh human semantic acceptance. The first run passed all 13 methods.
The expected values come from resource conservation, event timing and
enumerated choices. The engine supplies only observed transitions.
Each expansion also checks the entire input for mutation.

| ID | Method after `test_` | Intervention and expected observation |
|---|---|---|
| 01 | history_and_control | Tapping an already tapped Mox cannot generate another lot. |
| 03 | history_and_control | B's newly controlled Fyndhorn Elves cannot tap for mana. |
| 05 | history_and_control | B's newly controlled untapped Mox Emerald can produce mana. |
| 06 | history_and_control | Cunning Sparkmage can act on B's side despite new control. |
| 07 | history_and_control | Fires of Yavimaya restores that opportunity to A's Elves alone. |
| 08 | history_and_control | Inverting controller and owner leaves activation with the controller. |
| 09 | prices | Three white units fail the Displacer cost with no C. |
| 10 | prices | A C and two white units can pay it. |
| 12 | prices | Restricting C to a tap effect prevents blink at any stock. |
| 13 | prices | For each of 40 stocks, consume exactly n C and 3−n white for every affordable n in 1–3. Remaining stock equals initial stock minus three. |
| 14 | census | Cabal Coffers cannot launch with no seed mana despite controlling a Swamp. |
| 15 | census | One tapped Swamp counts. Opposing and graveyard Swamps contribute zero. |
| 16 | census | Both red seed units disappear. Exactly one black unit remains. |
| 18 | palette_and_payment | Arcane Signet lacks a provable choice under a missing palette. An empty palette definitively offers none. |
| 19 | palette_and_payment | An already tapped Signet discharges the missing-palette question. |
| 21 | palette_and_payment | Opposing Birds cannot be sacrificed to pay Yawgmoth's cost. |
| 22 | palette_and_payment | Yawgmoth cannot sacrifice himself. A controlled land cannot fill the other-creature slot. |
| 23 | palette_and_payment | Miren with two green units cannot execute its three-unit activation. The original pool, victim, tap status and stack remain intact. |
| 24 | palette_and_payment | At one life Mana Confluence reaches zero by payment and no further action is available. |
| 25 | tap_and_response | An activation of Citadel loses three immediately. City of Brass instead puts a one-point obligation on the stack. |
| 26 | tap_and_response | B's land cannot respond until A gives up priority. |
| 27 | tap_and_response | B's mana response clears A's previous pass and B retains priority. |
| 28 | tap_and_response | After two more passes City resolves first, Port remains pending and A regains priority. |
| 29 | tap_and_response | Port resolving on the tapped land emits no tap event and leaves B's green mana intact. |
| 30 | tap_and_response | An explicit end-of-step transition disposes of that mana. |
| 31 | blink | Icy Manipulator stays tapped and all four units used for tap and blink remain spent despite the original target's loss. |
| 32 | blink | The same Baleful Strix ID after two moves fails the old tap target. |
| 33 | blink | Strix returns tapped at generation two under B with new control history. |
| 34 | blink | Only B draws from that entry. |
| 35 | blink | A token Strix ceases before return, leaving no draw obligation. |
| 36 | observers | A sacrificed Falkenrath Noble still contributes its own drain trigger. |
| 37 | observers | A's activation sits below two A triggers and the B trigger resolves first. |
| 38 | observers | A has two independent placements for Noble and Bastion. |
| 39 | observers | Noble and Blood Artist each choose either player, giving 2 × 2 × 2 = 8 distinct placements. |
| 40 | copies | Parallel Lives and Anointed Procession multiply a single Hunted Witness output to four distinct tokens. |
| 41 | copies | Essence Warden observes four causes with 4! = 24 orderings. |
| 42 | treasure | A token sacrificed to Viscera Seer ceases and cannot be selected again. |
| 43 | treasure | The same death fails Midnight Reaper's nontoken requirement. |
| 44 | treasure | Until the Plunderer trigger resolves there is no mana-producing action. |
| 45 | treasure | Each of the five Treasure choices yields one unit and removes its own producer. |
| 46 | return | Butcher Ghoul returns with a positive counter, then has no second return. |
| 47 | return | Safehold Elite returns with a negative counter, then has no second return. |
| 48 | return | Four black units fund two Skeleton activations. Only one retrieves the object and the other becomes stale. |
| 49 | return | A lone Doomed Necromancer has no legal graveyard target before costs. |
| 50 | counters_and_draw | Omitting a Yawgmoth target draws one. Targeting the paid victim draws zero and still costs life. |
| 51 | counters_and_draw | A negative counter cancels Young Wolf's positive counter and its next sacrifice creates a return trigger. |
| 53 | palette_and_payment | Miren gains three for Birds with two positive counters and one marked damage. Damage does not subtract from toughness. |
| 54 | counters_and_draw | A three-unit draw with only two available obtains both, exhausts the library and ends evaluation. |
| 55 | tap_and_response | Port's external tap triggers City but cannot impose Citadel's activation loss. |
| 56 | blink | Artifact-creature Strix gives Icy Manipulator one target choice. |
| 57 | history_and_control | Missing priority yields no Mox activation and a priority gap. |
| 59 | damage | Staff of Nin kills a Gold Myr and creates a Reaper trigger. |
| 60 | damage | Direct damage to B instead ends at zero life with no Reaper draw. |
| 61 | counters_and_draw | Newly controlled Yawgmoth can pay a sacrifice cost without a tap. |
| 62 | damage | B's last point of life is lost during Reaper resolution. B still completes the draw before evaluation stops. |
| 63 | census | Wirewood Channeler sees four Elves, including two opponents. Circle of Dreams Druid sees two controlled creatures. |
| 64 | counter_stale | Blinking Bloodflow Connoisseur before its self-counter resolves leaves generation two with zero counters. |

This panel excludes ledger rows 02, 04, 11, 17, 20, 52 and 58. It uses only
the supported named projections, without adding abilities to exercise a
contract. Counts overlap the original ledger and must never be added to it.
