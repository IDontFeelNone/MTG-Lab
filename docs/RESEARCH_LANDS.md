# Conditional land interactions

Run from the checkout root with Python 3.12 and the project dependencies.

```sh
export PYTHONPATH=src
python -m private_research.lands inventory
python -m private_research.lands compare
python -m private_research.lands compare --full
python -m private_research.lands family
python -m private_research.lands family --extra
python -m private_research.lands analyze --subject coffers-mana --population 4 --stock 2
python -m private_research.lands analyze --subject tower-mana --palette UB --choice U
```

## The decision

Assume an ordinary priority opportunity, two distinct untapped controlled
lands, an eligible opposing land, persistent unrestricted units, and no
other interference except the declared steps. The historical readings
support the questions. Every path below is conditional.

| Decision | One-unit consequences |
|---|---|
| Tap Snow-Covered Wastes (`plain`) | Retain C and an untapped Port (`dual`). Utility is still an option. |
| Tap Port for C | Retain C. Port has already used its tap. |
| Activate utility using the first lot | Consume C and tap Port. The target effect is pending. |
| Spend that unit elsewhere first | No lot remains for utility. A separate available source can restore the payment. |
| Change eligibility or priority | Refuse a known failed requirement. Unknowns stay unresolved. |
| Change the target | Bind the new identity. Replacing a committed target changes its incarnation. |
| Opponent taps for mana after the first pass | Opponent keeps that unit. On resolution the target is already tapped. |
| Invalidate the target before resolution | No new tap and no refund. |

The default family computes every first tap producing C, then compares
utility activation with an unrelated one-unit expense up to four total
edges. The sink is an explicitly separate declaration. This comparison
ends at commitment, with no modeled responses. Of two opening histories,
both permit spending elsewhere and one also permits utility separately.
None permits both on one path. Adding an independent third source gives
three openings and two joint successes. The response path uses independent
priority decisions in `procedure`. Targeting does not guarantee denial.

## Reconstruct a path

```python
from private_research import lands

args = dict(steps=['produce:plain', 'activate:plain', 'pass:A', 'respond:B',
                   'pass:B', 'pass:A', 'resolve', 'pass:A', 'pass:B', 'resolve'],
            target_subject='city-mana', response_choice='U')
report = lands.utility_path(**args)
pin = report['id']  # retain separately with the original inputs
print(report['witness']['state'])
lands.replay('utility_path', args, report, expected_id=pin)
```

Here City of Brass responds and produces U. Its separate tap trigger is
pending above utility. Under the declared one-for-one damage assumption
the opponent goes from 20 to 19 before utility resolves. An external tap
can also produce this pending obligation. Tarnished Citadel's color-choice
exposure instead belongs to the producing ability. An external tap or
its separate colorless activation incurs no such effect. These projections
assume no replacement, prevention or other intervention.

`analyze(subject, **context)` accepts a historical subject key. Optional
`stock` is prior unrestricted C. `priority` defaults to true and `tapped`
to false. For utility supply `eligible`. For an observed trigger condition
supply `event='tap'` or `'none'`. For Coffers supply a complete hypothetical
`state={'objects': [...]}` with IDs, zones, controllers and subtype lists.
The population evaluator counts qualifying Swamps under A's control
on the battlefield. Four produce four B conditional on two prior units,
a net increase of two units. Numeric delta ignores color utility.
For Tower supply `palette` as a list of commander colors. Missing context
differs from an empty palette. `choice` selects an offered color.
Unknown qualification never establishes zero. The quantity cap is
1,000,000 per kind. Only explicit, bounded structures are accepted.

`utility_path` accepts up to 32 procedure steps. `activate:plain` selects
the named funding lot and uses the paired utility source. Change
`funding='tower-mana', palette=['G'], choice='G'` to fund utility from
Tower. `family(funding='citadel-colorless')` changes the external producer
through data alone. This graph accepts fixed single-unit no-trigger
sources. Paid variable producers and unresolved response choices cannot
silently become available C. Use the paid variable-lot path in `utility_path`
for Coffers. The fixed-source family graph excludes it. A subject outside the historical collection
needs a separately established observation and reviewed ability mapping.
No nonland observation is authorized by these six land bindings.

## Evidence boundary

`lands_data` holds only project metadata and authored operation parameters.
The regression checks six exact Card, Printing, dossier and provider joins
and nine host-field candidates against the two pinned design metadata
files. The runtime checks the finite mapping and historical decision
reference under the source policy. The historical observation release is
`scryfall-mb2-30754638264-1`. The [decision](LAND_SEMANTIC_DECISION_RECORD.md)
records reported Owner acceptance and the reported PM recommendation.
No signature or decision time was established. The new mapping remains
pending review. No fresh decision body, mixed acquisition or Oracle read,
other Printing inference or public overlay admission occurs on this path.

The retained 24-unit context supplies bounded mana distinctions via
605.1a, 605.3a–c and 405.6c. Ordinary priority, target eligibility,
response, damage, pass and checkpoint premises do not establish complete
official procedures. The closure inventory keeps missing dependencies
visible. Reports grant no legal activation, real execution, canonical
admission or redistribution rights. Recompute from the original question
and independent pin. A changed report or substituted evidence must fail.

See the [integrated guide](PRIVATE_RESEARCH_V1.md) for complete-group discovery, paid variable production, replay and open authority gates.

## Route relevance

The `historical-route-panel-v2` adapter validates all supplied groups, sibling
bindings and field shapes first. A known closed priority window or ineligible
target defeats this entire route question. Otherwise the possible output
kinds of each historical pattern are compared with the requested funding
constraint before asking for a palette or paid population. Fixed colorless
production may qualify for C-only funding. Ordinary color choices and a
variable B quantity cannot. An unclassified pattern has no such exclusion
proof. A generic unit can still be paid from a colored lot.

Only a reachable funding mode needs response enumeration. The actor's
funding restriction never constrains the opponent's response. Missing
response evidence leaves the independently supported pass witness available.
Missing context on any relevant branch withholds exhaustive counts. The
absence of a palette differs from an explicitly empty palette. A single
producer analysis or a committed step trace asks a different question and
can require evidence that route filtering legitimately avoids. See the
[review record](review/pr281/README.md) for finite controls.
