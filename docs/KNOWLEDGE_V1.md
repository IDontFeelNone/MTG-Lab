# Real-Card Knowledge Expansion and Comprehensive Rules Integration V1

See the [release-bound successor](RELEASE_INTELLIGENCE.md) for new conditional research and operational limits.

Architecture v13 stays ACTIVE APPROVED and Decision 017 stays Accepted.
For single-owner noncommercial research, apply the following policy to new
operations. The old blanket Comprehensive Rules HOLD is historical. Older
permission matrices and release checks remain evidence of their own
decisions. Earlier V1 interfaces still reproduce those decisions. Use
[standing V2](KNOWLEDGE_INTAKE.md) for new complete-document studies.

## Decisions by operation

| Activity | Basis and current disposition |
|---|---|
| Consult an ordinary reference | Check actual access route, terms, relevant jurisdiction and material. No implicit bulk or retention permission. |
| Obtain an official download | Establish origin, release, permitted method and access conditions. The native processor never downloads or crawls. |
| Process an eligible complete local release | A live signed standing scope and an independently pinned, condition-matched release cover the entire document including dependencies. No per-rule approval. The V2 implementation checks the evidence before reading even one byte. |
| Retain original material | Requires a separate applicable basis and controlled custody. V2 uses a pre-existing private copy and transient memory, with only a fixed set of numeric aggregates as output. |
| Send to an AI, remote processor or hosted worker | Outside that scope. Never provide a private input, excerpt or private index here or in CI. |
| Implement a functional method | Independently authored algorithms and tests can proceed. Neither a complete rules file nor express publisher permission is a universal internal prerequisite. Do not copy expression. |
| Accept a meaning | Require independent evidence tied to release, whole subject, face, relevant siblings, context and current dependencies. A historical decision or an executable projection cannot upgrade itself. |
| Admit factual records | Requires separate provider and field scope, reviewed identity mappings, authenticated grants, destination, quota, pre-state, transaction and recovery controls. A successful study issues no grant. |
| Evaluate analytical questions | Use independently authored hypotheses and supported retained observations. Keep uncertainty, refusals and omitted mechanics visible. |
| Execute a game | No expansion of the fictional profiles or real execution authority. |
| Publish or commercialize | Only cleared project code, original controls and appropriate metadata here. No public source redistribution, commercial license, external service or private data export follows. |

### Basis still needed for specific external operations

On 2026-12-22 this engineering environment refused the HTTPS connections
to each of the following primary references at the proxy (CONNECT 403).
No current text, terms revision or latest official document was retrieved.
A network denial says nothing about an operator's legal rights. These links
identify the checks still needed. They are not citations to freshly verified
provisions.

* [Publisher release entry](https://magic.wizards.com/en/rules),
  [terms](https://company.wizards.com/en/legal/terms) and
  [fan policy](https://company.wizards.com/en/legal/fancontentpolicy).
  The prior observation for 2026-09-25 is 977,752 bytes with SHA-256
  `8d860e451f20f38865b725b42d82feb714c725373dd8f3b32b8652b3eeb070ca`.
  That historical [artifact check](GAMEPLAY_RULES_SOURCE_VERSIONING.md)
  does not establish current distribution, the terms applicable to the
  particular recipient, or an offline processing license. Establish
  acquisition and applicability first. Check any automated collection
  term against the actual access method separately from any reproduction,
  derivative-use or license limits on an already obtained file.
* [Copyright Office game guidance](https://www.copyright.gov/register/tx-games.html)
  and [US Code Title 17 Chapter 1](https://www.copyright.gov/title17/92chap1.html).
  In a US analysis distinguish methods under §102(b) from protected expression
  and consider §§106 and 107 for any necessary copying. Private purpose alone
  cannot decide fair use. If unresolved, the narrow question is whether the
  applicable terms, license or other supported legal basis cover this
  recipient's transient full local parse, comparison and count retention,
  including preparation of the exact local copy. A supported determination
  or specific permission can resolve that operation. No general project
  certification is required.
* [Scryfall API](https://scryfall.com/docs/api),
  [bulk data](https://scryfall.com/docs/api/bulk-data) and
  [terms](https://scryfall.com/docs/terms). Before any acquisition, check
  endpoint, identification headers, pacing, retry and caching duties,
  allowed purpose, upstream rights and retention for the exact snapshot.
  A default-card bulk file is mixed content. A name or factual-field
  purpose alone does not cover incidental text, imagery links, other fields
  or offline copies. No repeated requests, website automation, live fetcher
  or new cache is enabled. Use the existing public canonical cost screen
  independently of a new source decision.

No current version-specific clause or qualified ruling was available here
to resolve those operations. Uncertainty is neither a finding of prohibition
nor evidence of permission. The [local host contract](KNOWLEDGE_INTAKE.md)
explains how one existing accountable review covers equivalent releases and
how to stop on material change, expiry, processor drift or revocation.

## Run the decision examples

From a checkout with project requirements installed on Python 3.12, run

```sh
export PYTHONPATH=src
python -m research_knowledge policy
python -m research_knowledge inventory
python -m research_knowledge port
python -m research_knowledge coffers --full
python -m research_knowledge tokens
python -m research_knowledge return
python -m research_knowledge screen
```

The full output includes the exact request and report. Keep the report ID
independently. Supply it to `--check` on the same question. Select another
completed first-hit prefix with `--index` and use that report's own ID.
The public CLI accepts named examples only. It has no reader for private inputs.
The Python API supports additional independently authored questions.

```python
from research_knowledge import discovery as d, examples

q = examples.sample("coffers")
q["prefer"] = ["tap", "reply"]
r = d.compare(q)
assert r["jointly"] and r["complete"]
assert d.verify(q, r["witness"]) == r["final"]
q["state"]["pool"][0]["amount"] = 1
assert d.compare(q)["jointly"] is False
```

- Wastes leaves a choice. Spend its single unit elsewhere or pay Port to
  target the opposing Forest. The opponent can use Forest before resolution.
  Tapping it afterward does not revoke that mana. The paid Coffers case
  starts with two production-only units and four tapped Swamps. Converting
  the two into four black units can fund Port and another three-unit
  expense. One of three opening histories permits all three objectives.
  These are existential continuations. The opponent need not cooperate.
- The cost survey removes the competing expense and checks each recorded
  normal-layout proposal independently. Two activation-only units fund
  just 11 zero-cost proposals. Three unrestricted black units left after
  Port fund 63 in total. Neither count implies castability. The 399 Card
  identities have 398 different normalized names. Both ambiguous records
  are excluded. 325 Cards have screened costs, 54 missing costs, eight
  excluded layouts, six unsupported costs and four missing contexts.
  Printing count is 928. The expanded disposable catalog gets a fresh census.
- An Altar can sacrifice a Traveler. The Cutthroat consequence and doubled
  creature creation then compete for priority and stack position. Two
  first-hit histories allow both outcomes in seven steps. In another study
  a Skeleton feeds an Altar, Plunderer supplies Treasure, and the black unit
  plus one colorless pay for the tapped return. One colorless remains. This
  is a finite witnessed repetition opportunity with a changed incarnation.
  It establishes no infinite combination.

## Interpreting results

[Descriptors](../src/research_knowledge/cards.py) cover 110 distinct named
subjects with 123 projected abilities or static effects. Nine prior readings
on six lands keep their historical anchors. The 104 other subjects are
independently authored functional hypotheses. None is a new verified Oracle
record, full semantic interpretation or canonical identity join. For instance,
Yawgmoth models the life and sacrifice option with a possible counter and
draw. Exclude proliferate and protection-sensitive cases. Omit Bastion's
initial entry, additional combat characteristics of generated tokens, other
faces, loyalty, unusual damage prevention, type-changing effects and any
material unmodeled sibling. Skullclamp needs attachment and toughness
dependencies. Chatterfang requires a distinct replacement and token model.
No unsupported subject is silently added through a matching name.

Use [transaction contracts](KNOWLEDGE_ENGINE.md), [independent behavioral
checks](KNOWLEDGE_CHECKS.md), [release parser](KNOWLEDGE_DOCUMENT.md)
and [review ledger](review/knowledge/README.md) together.
The state declares a settled position. Up to four named goals use ordered
subsequences of actions and conjunctive final-state measurements. Use
`settled=True` to require an empty stack. An optional checkpoint consumes
the first matching prefix. Goal events begin afterward. Remaining horizon,
complete state including provenance, stack, incarnations, serial numbers and
event progress form the suffix key. Preserve all incoming prefix edges and
count once per opening history per opportunity. An existential suffix may
stop when all labels including the joint one are proved. It does not count
every suffix or prove optimal strategy.

Up to 16 edges, 12,000 admitted expansions and 24 MiB of serialized edge
and successor payloads are permitted per search. There are independent
per-frontier limits. These bytes exclude Python overhead. On any relevant
gap or limit the result withholds counts, dominance, impossibility and
irreversibility while retaining witnessed paths. For missing palettes, no
selection is the lower bound and all colors the upper bound. Supplied goals
cannot observe the palette itself. Old paths inject into larger palettes.
When both complete extremes have equal first-hit totals and equal weighted
counts for every positive label including joint, the missing palette cannot
change the answers. This proof shares the original work and byte limits.
No witness uses an assumed choice from that proof.

Use `cards.invalidated(changed)` for review leads and pass the returned
family list in `invalidate`. The engine refuses dependent inputs, including
reachable Treasure production. Unrelated projections can continue. A new
release always needs fresh semantic review. The label map beyond the five
retained historical references is a proposed lookup map, not verified CR
evidence. The isolated processor only exports aggregate impact counts.
There is no automatic source-to-semantic approval pipeline.
