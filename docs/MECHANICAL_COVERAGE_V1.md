# Mechanical coverage at the PR 275 baseline

**The whole-rulebook denominator is unavailable.** The baseline is
`981bd44b3f84e8d4bc27c6891e0c92dff45cede4`. The CR source hold remains in
force. The 104 retained reference identities across 16 projections measure
representation within an existing selection. No full inventory, completion
percentage, new source units or authority to execute real Magic follows.

## Reproduce the evidence

Run both commands from the repository root. The first reads fixed, SHA-256
pinned public metadata and project-authored fictional evidence. The second
independently exercises the existing consumers and checks their results.
A successful metadata read alone cannot certify the current runtime.

```sh
PYTHONPATH=src python -m card_intelligence.procedures coverage
PYTHONPATH=src:tests python -m unittest -v test_mechanical_coverage
```

The [report implementation](../src/card_intelligence/procedures/coverage.py)
has no operator input, clock, provider access, source search or raw file
fallback. Missing or changed inputs fail the report. Its fixed baseline
predates subsequent capabilities. Compare later evaluations against it in
separate receipts. The [reproduction tests](../tests/test_mechanical_coverage.py)
bind the semantic context and both evaluator identities, and replay each
selected session through the existing kernel.

## Six different questions

| Question and unit | Denominator | Result and limits |
| --- | ---: | --- |
| Can the selected release be ingested in full under the present authority? | 1 release | 1 blocked. Historical local verification succeeded for that release. There is no fresh verification or full-source ingestion here. |
| Is each previously recorded reference present in an anchored structured record? | 104 references | 104 fully supported for that lookup. All 16 projection IDs are distinct. |
| Which references have bounded semantic use in the historical land interpretation context? | Same 104 references | 24 partial, 80 unverified by this consumer. No general semantic closure established. |
| Does each original state-mana definition deliver gross quantities across its entire sealed panel? | 3 definitions | 1 full, 1 partial, 1 unsupported. A safe refusal is still a gap for a quantity request. |
| Can the native session replay the primary recorded history under each authorized fictional profile? | 5 profiles | 5 full for this task. Individual action refusals remain visible. Real execution stays blocked. |
| Can the qualification evaluator reproduce independently calculated joint outcomes? | 9 hypotheses | 5 full within the joint contract, 4 unsupported at this baseline. Alternative and unresolved results are checked explicitly. |

Each member receives one status **per question**. Full means that exact task
succeeds under every declared case. Partial means a bounded contribution
exists and requirements remain open. Unsupported identifies a known
capability gap. Unverified means the selected evidence does not test that
claim. Blocked means missing evidence or authority prevents the operation.
These samples overlap. Never sum rows, count reruns or aggregate into a score.
For example, the same absent median primitive affects two different questions.

### Representation and semantic scope

The [retained composite](../reference-reviews/gameplay-rules-mana-classification-source-context/composite-coverage.json)
supplies the ordered independent expectation for the earlier 100 units and
the four-unit successor. Compare every projection's source hash, length,
effective date and verification result. Match the anchor reference and byte
bounds, then compare ordered members per projection ID and across the union.
The group sizes in historical order are
`20 + 12 + 7 + 12 + 12 + 5 + 13 + 3 + 1 + 3 + 1 + 1 + 1 + 2 + 7 + 4 = 104`.
The report includes all paths, IDs and members. The checks reject duplicates.
These are historical metadata checks. No source spans are reproduced.

The report also isolates the exact field `direct_dependency_references`
present on 68 units. It has 41 distinct targets, 21 lacking an identical
retained reference. This is a lexical comparison only. Other contracts
record relationships differently. Missing fields supply no evidence of
independence. Section and range reviews still control their specific claims.

| Existing evidence and reusable consumer | What remains open |
| --- | --- |
| [Mana family and context](MANA_CLASSIFICATION_SOURCE_CONTEXT_REASSESSMENT.md) and [stack exception](GAMEPLAY_RULES_BOUNDED_MANA_STACK_EXCEPTION_PROJECTION.md) | Broad 605 has a complete 13-member source family without a synthetic 605 unit. Broad 606 remains partial. 605.4 still needs 603. Trigger procedures, general priority and replacement application remain open. |
| [Casting and activation](GAMEPLAY_RULES_CASTING_PERMISSION_FAMILY.md) | The 601.2 stages, 602.2b import of b–i and 601.2i range a–h overlap. No extra units accrue. Recovery (733), reveal (701.20a), 611.2f, 610.5, effective permissions, targets, choices, cost determination and actual payment remain unresolved for adjudication. |
| [Land context](../src/card_rules_pilot/land_context.py) and [owner decision](LAND_SEMANTIC_DECISION_RECORD.md) | The reader revalidates the six enclosing packages and a single 24-unit context. Its 17, 21 and 24 member stages overlap. Nine accepted historical subject readings have their own identities and limitations. They confer no arbitrary Card interpretation, fresh Oracle evidence or executable semantics. |
| [Declared timing](REAL_CARD_RULES_REASONING_V1.md), [window assessment](REAL_MANA_WINDOW_APPLICABILITY_V1.md) and [static assignment composition](RULES_REASONING_COMPOSITION_V1.md) | The seven-unit and four-unit views overlap within those 24. Timing, unresolved activation and distinct-resource matching can answer conditional questions. Effective characteristics, a compatible legal action, actual mana generation and spending remain separate. |

### Computational and interaction evidence

The [state-mana panel](../tests/fixtures/state_mana_v1/held_out.json)
contains 11 cases grouped by the three original definitions. The tests
recompute quantities and inspect refusal codes. `routes` returns every
expected amount. `borrowed` has successful cases plus missing cost, hybrid
symbol and unexpected-field gaps. `alien` requires an unsupported nested
operation. A new vocabulary cannot retroactively upgrade these requests.

The [qualification panel](../tests/fixtures/mana_qualification_v1/held_out.json)
sealed hand-derived expectations in `a8107d78cc17e5009c52adeb53b1d9e1f13475c9`
after the original evaluator freeze. The report distinguishes that freeze from
the [corrected implementation](MANA_QUALIFICATION_V1.md) exercised here.
Reusing known expectations is regression evidence. No fresh blindness or
external human attestation is claimed. Across 33 case variants the five
hypotheses combine selected-color overlaps, variable values and thresholds,
exclusions and caps, object predicates and paired symbols, or conditional
simultaneous totals. The checks compare complete alternative sets, bindings,
ordered amounts, totals and resolution status. Unresolved alternatives
supply no numeric answer. Population union, median, peer comparison and
positional weighting each remain unsupported, even though each refuses
correctly. Different implementations may test those same four gaps separately.

The [profile registry](../src/gameplay_rules/models.py) supplies the five
fictional identities. Each primary `history.json` binds the starting state,
rules, semantics, actions, verdicts and resulting state. Native
[session replay](../src/gameplay_rules/session.py) recomputes the full session
and transitions. The [base session](EXECUTABLE_GAMEPLAY_SESSION_V0.md),
[turn lifecycle](GAMEPLAY_TURN_LIFECYCLE_V1.md),
[turn structure](GAMEPLAY_TURN_STRUCTURE_V2.md),
[draw failure](FICTIONAL_DRAW_FAILURE_V1.md) and
[stack abilities](FICTIONAL_STACK_ABILITIES_V1.md) each contribute once.
The same profile's secondary stack history cannot add a sixth profile.
For example, the base history includes illegal attempts and unsupported
attacker declaration. Correct replay grants no combat support.

## Source-use assessment under the hold

[Architecture v13](ARCHITECTURE.md) remains ACTIVE APPROVED and
[Decision 017](DECISIONS.md) remains ACCEPTED. Public Git governs code,
policies and safe fixtures. Operator snapshots, source permissions, semantic
review, admission and execution have separate gates under
[governance](GOVERNANCE.md). Private storage and the repository
[software license](../LICENSE) do not establish upstream rights.

**External evidence.** The [release observation](GAMEPLAY_RULES_RELEASE_DISCOVERY_CLOSURE.md)
records first-party designation observed outside this runtime, as of
2026-10-16. The Owner reported direct supply of the September 25, 2026
Comprehensive Rules TXT. The [local verification receipt](../reference-reviews/gameplay-rules-artifact-verification/artifact-verification-result.json)
binds exactly 977752 bytes, SHA-256
`8d860e451f20f38865b725b42d82feb714c725373dd8f3b32b8652b3eeb070ca`.
This supports identity and historical correspondence only. There is no
new origin check, currentness claim, authenticated grant or legal finding.

**Unresolved upstream questions.** All eight underlying artifact operations
remain `NOT_ESTABLISHED` in the [operation matrix](../reference-reviews/gameplay-rules-source-versioning/permission-matrix.json).
The [readiness record](../reference-reviews/gameplay-rules-artifact-verification/readiness.json)
keeps `source_policy_clearance=not_granted`. Lack of a grant in this evidence
does not establish an external prohibition. No independent license exemption,
terms interpretation or legal conclusion is assumed. Any new use needs a
reviewed applicable legal basis or specific permission, scope, evidence and
conditions for that operation. The project can decide its own narrower limits.

**Internal disposition and technical controls.** The present hold excludes
new source acquisition or processing. Retained local records and original
hypotheses are sufficient here. The following separates further Owner
decisions from independent clearance. Private derivatives and new authored
interpretations receive separate analysis even though they have no dedicated
grant field in the historical matrix.

| Operation and present disposition | Owner decision within project control | Independent clearance still needed | Engineering available now |
| --- | --- | --- | --- |
| Discovery or refresh of source metadata. No new fetch | Select release, provider and retrieval scope | Applicable access and metadata-use basis at that endpoint | Reconcile existing receipt IDs and record missing evidence |
| Transient structural processing, including enumeration. Hold | Authorize an exact local input, environment, purpose and disposal plan | Basis covering inspection and processing for that purpose, including any external processor | Design structural contracts and test original fictional inputs |
| Private derived inventory, anchors or indexed metadata. Hold for new derivatives | Define output fields, access, lifetime and deletion | Review extraction, retention and reconstruction risk for those fields | Compare existing IDs, historical counts and links offline |
| Public metadata. Existing project-authored controls only | Review public field allowlist and publication scope | Check any provider material, notices and exposure of reconstructible content before expansion | Publishable original control code and existing references only. The matrix's project-authored `NOT_APPLICABLE` is narrowly scoped |
| Authored semantics. Existing bounded decisions unchanged | Commission original hypotheses and separately approve exact interpretations after review | Clear source-dependent analysis and derivative use where applicable. Resolve evidence gaps before admission | Compose existing descriptors under declared premises and test original fiction |
| Raw private retention. Hold | Specify store, access, backup, expiry and audit | Authority for persistent copies in those environments | Keep body, caches, extracts and source logs outside this workflow |
| Source redistribution. Hold | Define content, recipients and distribution channel | Specific redistribution basis, attribution and downstream conditions | Share only safe project-authored methods and synthetic fixtures within authorized scope |
| AI or model export. Hold | Identify payload, recipient, processing purpose and retention limits | Source export and processor terms, including storage, training and onward use | Test local deterministic functions without exporting protected material |
| Free service. Hold | Approve audience, outputs and operating model | Authority for service processing and display under the actual conditions | Offline demonstrations on original inputs |
| Commercial service. Hold | Define commercial product, recipients and monetization | Separate commercial-use and display basis, obligations and any provider agreements | Offline cost and correctness tests on original inputs |

**Minimum next decision for a global denominator.** Identify a reviewed
basis for transient structural processing of that exact release and the
minimum intended output. Decide separately whether even a private derived
inventory or a public aggregate may persist. The Owner can then authorize
the bounded operation, data path, retention limits and review criteria.
Only after those decisions would a source-dependent run need the exact
attached artifact, provenance and fresh byte verification. Unit boundaries,
continuations, exclusions and duplicate checks would need independent
validation before publishing any denominator. Raw retention, dissemination,
model export, service rights, new semantic approvals and gameplay activation
are separate decisions. None is required for the baseline above.

## Successor comparison

The CLI returns the baseline under `baseline` and exercises a separate
`computational_panel` with the same nine hypothesis IDs. The original
five definitions still match their 33 alternative-outcome cases. The
four preserved refusal cases now have hypothetical numerical answers
after explicit opt-in to the successor grammar. The independent
`test_frozen_questions` check expects union 3, lower median 5, peer
group 1 and position sum 21. This brings the bounded computational
comparison to nine answerable definitions. These are known regression
questions. Keep the new blind procedure cases separate.

Run `PYTHONPATH=src:tests python -m unittest -v test_mechanical_population test_mechanical_procedure test_mechanical_fictional`
to verify the answers, control transfer, timing, cost and assignment
interactions, and compare a declared procedure to native fictional
transitions. No new source, semantic unit or execution profile is claimed.
