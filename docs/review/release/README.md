> **Historical review.** This ledger describes the original PR head
> `5f3a7e7a`. Use the [corrective review](correction/README.md) for the
> current head, evidence and reproduction instructions.

# Independent review and acceptance ledger

**Partial delivery.** Engineering evidence is positive for conditional reasoning.
The three live source, semantic and admission objectives remain blocked.
See the [quick start](../../RELEASE_INTELLIGENCE.md). Architecture v13 remains
ACTIVE APPROVED. Decision 017 remains Accepted. PR 282 and its corrected
historical findings remain closed.

## Recover and replay

Use Linux, Git, Python 3.12, the project requirements and libseccomp. Use a
clean detached checkout of the PR head. The PR body and GitHub job are the
locations for final head, tested merge and execution receipts. No operator
files, grants or private inputs are required.

```sh
export PYTHONPATH=.:src:tests
git log --format='%H %T %s' ca8f54b910ae17f098d865977b7ead803bbc6a53..HEAD
git diff --exit-code 3924db71 HEAD -- src
git diff --name-status ca8f54b910ae17f098d865977b7ead803bbc6a53 HEAD
python -B docs/review/release/measure.py
python -B -m unittest -v $(git diff --name-only ca8f54b910ae17f098d865977b7ead803bbc6a53 HEAD -- 'tests/test_release_*.py' | sed 's@tests/@@;s/\.py$//') test_knowledge_continuity test_knowledge_corrections test_knowledge_correction_blind
```

Compare [measurements](measurement.json) excluding timing and allocation
variability. The pair reference uses the same cost-vector compiler and a
separate direct simultaneous capacity inequality instead of the flow solver.
The entire 5,778-key answer map agrees. Each example includes exact payments
or a bounded negative. Inputs are existing public project-authored facts
with stable Card joins. No Oracle file or source acquisition is opened.

| Checkpoint | Git commit |
|---|---|
| Accepted base and independent rollback | `ca8f54b910ae17f098d865977b7ead803bbc6a53` |
| Reserved names | `c901163fe5468a56ab652f34cbce6a2948e375ee` |
| First authored classification seal | `3bac5aa149bf4c42e3651aac135ca114abcc5737` |
| First computational freeze | `051ba34516985b71ede13fb5e25ebd307dc9a3a5` |
| First review counterexamples | `462ad67fbd37d7ca6f9a612d15df01d226d93454` |
| Corrected computational freeze | `3924db71ae21d043f5e1cd50d027777a4e423561` |
| Separate conditional path seal | `7ea0d926af93fc38009172517071c8259ec5b041` |
| Fresh post-correction controls | `45c946f9c0f2c3abeb7912631b3be92a360609b2` |

The analytical identity moved from
`sha256:3817f5565faf240136819ea10f1ccaddc7d6f60ad440a64b200968f06a14f653`
to `sha256:b97ca19e094803fc88d4eef05ff5337c2fdac12ad8c9cad649914029336f10d0`.
It binds the new package to the unchanged predecessor. The private processor
separately binds the installed source, schemas and packages. Never reuse a
different processor's approval. The V3 policy and the production publisher
are unchanged. To roll back, use a separate clean checkout of the accepted
base, tree `82c805d0836051d1980a03597a995de8076a182b`. Keep all independent
checkpoints current. Never restore an expired authorization from a backup.
For public recovery, fetch the PR head ref and base with history, create
a Git bundle from the PR head excluding the base and verify it against a
repository containing the base. No migration, operational pin or private
rollback is involved.

## Disagreements and accounting

- [First classification output](blind-initial.txt) recorded one false positive
  against the sealed adverse labels. The supplied alternative used supported
  words for a distinct sacrifice. The independent artifact test established
  that another controlled creature suffices and that an opponent's target
  cannot pay. The corrected adverse expectation does not affect the 25
  original subject answers. No grammar change was made for this disagreement.
- [Initial review failures](adverse-first.txt) show missing token selectors,
  repeated slots within a group and inconsistent Unicode keys. Review also
  found unclosed type lines. The corrected implementation covers these cases.
  [Fresh controls](../../../tests/test_release_second.py) independently
  challenge Unicode digits, cross-group conflicts, closure through generated
  objects, direct tokens and misunderstood suffixes.
- [Development assertions](revision-test.txt) initially expected separate
  feasibility even when two of the requested totals were impossible. The test
  now checks both the four-goal and two-goal questions. A [worker refusal](source-test.txt)
  during parallel editing did not recur on stable sources. The isolated
  worker suppresses diagnostics by design. Its precise cause is unconfirmed.
  A separate concurrent edit tripped the expected processor-change control.
- [Interaction review](questions.md) records the depth and shortcut problems
  and the corrections. All 120 questions have at least one additional
  subject. The independent reviewer saw the expected flags and checked each
  derivation without seeing the solver. The [separate final panel](../../../tests/test_release_final.py)
  was authored against the first public interface without executing it, sealed
  and executed on the corrected software. It includes finite payments, target
  eligibility, recurrence, exhaustion and trigger-funded follow-ups.
- [Behavioral checks](../../RELEASE_DYNAMICS.md) index 167 assertions.
  For a conservative union with the [64 prior checks](../../KNOWLEDGE_ENGINE.md)
  set aside D004–007, 032–033, 037–039, 050, 056, 060, 070–072, 080,
  084, 088, 096–098, 106–107, 109–110, 115, 119, 127, 145–147.
  These exercise existing principles or close variants. This leaves 136
  additions and **200 indexed functional checks** including the 64 earlier
  ones. This is an engineering ledger, not 200 independent official rules.
  The 167 were authored by the implementing agent. Independent controls
  cover a subset. Human semantic review remains outstanding.

## Requirement-by-requirement disposition

| Directive | Status | Evidence and boundary |
|---|---|---|
| 1 Baseline | VERIFIED | Accepted base, frozen predecessor digest and all 13 successor source files in the test-only pin ledger. |
| 2 Substantive expansion | PARTIAL | 678 named projections, 991 effects or abilities, 91 classification families and 56 shared. All are conditional. |
| 3 Actual operation | PARTIAL | Nine pinned project observations joined. Eight have recognized fragments. The ninth lacks a supported quantity. 399 Card IDs and 928 Printings in the base public query. |
| 4 Owner operation | PARTIAL | [Offline companion](../../RELEASE_COMPANION.md), ten-choice Chromium touch probe, existing custody prerequisites. No physical iPhone or turnkey trusted device. |
| 5 Owner dependency | BLOCKED | Confirm an eligible private host, live signed scope and independent checkpoint outside this workspace. No secrets or source uploads. |
| 6 Official CR | BLOCKED | 0/1 complete official releases. Authored TXT tests and counts-only projection impact on the existing parser. No official denominator. |
| 7 Source use | PARTIAL | Standing V2 retained. No new complete-source operation established. Network limitations below. |
| 8 Source interpretations | BLOCKED | 0/100 new currently verified identities, 0 current abilities. Nine older observations and six historical subjects confer no current acceptance. |
| 9 Recognition | VERIFIED | Anchored observed cost, event, target and effect grammar. Private reducer limited to a smaller exact tap grammar. Unknown sibling withholds the descriptor. |
| 10 Reassessment | VERIFIED | All 678 conditional subjects reassessed. 182 changed records compiled. Same digest as full rebuild. Prior answers stale. |
| 11 Blind evaluation | PARTIAL | 23 new subjects, 13 supported, 10 abstentions. Two historical positives. Zero subject FP/FN or parameter error. Fresh coverage 56.52%, emission precision and recall 100% against authored expectations. Family counts in measurement. Analogues present in development. No blinded source certification. |
| 12 Admission | BLOCKED | Zero live admissions. New Scryfall identity, face, slot, conflict and whole-group preview. No writable provider-specific grant, custody or verified live importer. No substitution of MTGJSON. |
| 13 Mechanics | VERIFIED | 110 to 678 conditional subjects against target 500, shared families 23 to 56 against 50. Functional ledger above. Existing payment, priority, death and replay reused. |
| 14 Interactions | VERIFIED | 37 accepted and 120 distinct additional named questions, 157 against 150. Positive and negative pairs included, no parameter grid counted. 90 new positive witnesses. |
| 15 Feedback | VERIFIED | Predicted 178 immediate tap losses, measured 178. 182 stronger subjects, two newly attainable joint goals. Remaining gaps ranked by affected subject. |
| 16 Population | PARTIAL | 399 identity-linked records assessed against 5,000, shortfall 4,601. Of those 325 have eligible price vectors. 678 conditional names are a separate denominator with 34 overlapping normalized names. |
| 17 Coverage | PARTIAL | Six axes below. Official structural and verified semantic denominators unavailable. |
| 18 Quality | PARTIAL | Differential, independent and adverse accounts above. No qualified source adjudication. |
| 19 Strategy | VERIFIED | Separate recognition, dynamics, companion, independent challenge and audit responsibilities. No paid services or new infrastructure. |
| 20 Regression | PARTIAL at commit | 100 focused cases passed in 94.394 s. Final local and hosted counts and actual publication receipts belong to the head-specific PR report. |
| 21–22 Scope | VERIFIED | No new credentials, admission, deployment, market actions, source transfer or merge. |
| 23–24 Delivery | PARTIAL | Public recovery and reproduction here and on the PR. External prerequisites remain open. |

## Sources and six dimensions

On 2026-12-24 UTC the engineering HTTP proxy refused the CONNECT request
for [official rules](https://magic.wizards.com/en/rules),
[terms](https://company.wizards.com/en/legal/terms),
[fan policy](https://company.wizards.com/en/legal/fancontentpolicy),
[Scryfall API](https://scryfall.com/docs/api), [bulk](https://scryfall.com/docs/api/bulk-data),
[provider terms](https://scryfall.com/docs/terms) and the Copyright Office
[game guidance](https://www.copyright.gov/register/tx-games.html) and
[statute](https://www.copyright.gov/title17/92chap1.html).
This cannot establish a legal prohibition. The reachable [MTGJSON license](https://mtgjson.com/license/)
does not settle upstream expression or a Scryfall operation. Determine whether
the applicable terms for the actual method cover receipt of the complete
official TXT or provider JSON, private retention, transient native processing
and local aggregate output. Use an applicable basis under standing V2.
No further per-unit decision follows from that complete scope. A new
processor installation must be bound before use.

1. Source availability includes existing public facts. No new live release.
2. Structure retains 104 units across 16 historical projections. No official complete count.
3. Meaning retains six historically anchored lands. All new hypotheses are conditional.
4. Computation includes 991 projected abilities or effects, 200 ledger checks and shared payment analysis.
5. Execution adds bounded analytical successors. No gameplay activation.
6. Independent interaction review covers the 120 new questions and 37 prior questions, at the named-question level only.

Recommended next priority is independent release and subject verification
on an eligible operator host. Resolve applicability and authentication before
attempting a live write. Keep official meaning, provider claims and
independently tested analytical behavior separate.
