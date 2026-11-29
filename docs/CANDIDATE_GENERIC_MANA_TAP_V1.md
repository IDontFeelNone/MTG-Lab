# Candidate generic-mana-plus-tap interpretation and ability boundaries V1

This additive Card Intelligence successor consumes fresh Candidate Evidence V2.
It does not acquire or reprocess source material, admit semantics, calculate
payment or resource efficiency, or execute gameplay. All implementation tests
use original project-authored source fixtures and native isolated-test admission.
Actual private factual admission remains HOLD; authentication remains deferred.

## Closed written family

The original tap-only recognizer remains unchanged. The successor additionally
accepts `"{" N "}, " existing-tap-only-passage`, where N is `[1-9][0-9]?`.
The quantity is an ASCII integer from 1 through 99, an implementation bound rather
than a Magic rule. The separator is exactly comma plus one ASCII space. Cost order
is generic first and tap second. The predecessor retains zero to eight ASCII
spaces on either side of the colon, exactly `Add `, one to eight adjacent W/U/B/R/G/C
tokens and one terminal period. No text is trimmed or rewritten.

The maximum supported passage is 55 ASCII bytes: a nine-byte `{99}, {T}` cost,
17 bytes for maximum colon spacing, four bytes for `Add `, 24 bytes for eight
output tokens, and one period. A longer complete source field can contain multiple
passages or unresolved text; its separate 8 KiB limit still applies.

Zero, leading zeros, signs, fractions, exponents, Unicode numeric lookalikes,
quantities above 99, reordered or repeated components, colored/colorless/hybrid/
Phyrexian/snow/X activation costs, sacrifice, life, discard, modifications,
conditional or variable production, choices, devotion, additional effects and
unsupported whitespace/punctuation remain unsupported. Refusal does not establish
that an ability is not a mana ability. Explicit colorless cost `{C}, {T}` has a
distinct diagnostic; `{C}` remains supported in the output position.

## Written components and provenance

`candidate_mana_costs.py` validates the exact prefix and invokes the existing
`candidate_mana._recognize` on the actual, unmodified tap/effect suffix. It does
not copy the fixed-output grammar. Suffix-relative UTF-8 spans are translated to
the complete original passage; the successor consumer then translates them to the
complete verified source field. Both transformations are retained explicitly.

The existing pending activated-ability proposal and effect vocabulary is reused.
The complete written cost retains its literal, span, policy and ordered component
references. Generic components retain the exact token, positive integer, separate
token/digit spans and bounded ASCII decimal-parsing derivation. Tap components
retain `{T}`, its span and the proposed written requirement. Both remain
`requires_review`. Tap-only readings do not invent a zero generic requirement.
Output retains the predecessor literal, symbol counts and counting derivations;
the total written token count also references the exact output span.

Generic quantity is a cost requirement, not a color or a requirement for colorless
mana. Casting `mana_cost` facts are never inputs to activation-cost recognition.
No executable cost, `known=True` cost promotion, available pool, payment plan,
nominal difference, net mana, efficiency or strategic-value finding is created.

## Conservative successor boundaries and accounting

`candidate_snapshot_v2.py` owns only the closed successor policy and orchestration.
It recognizes field-start `P (LF P)* [LF U]`, where P is either complete supported
family. Every boundary needs the complete preceding passage, one LF and a witnessed
tap-only or positive-generic-plus-tap header. Headers witness written boundaries,
not complete effects. A supported header with an unsupported effect starts an
opaque U consuming all remaining text. Interpretation never resumes beyond U.

The predecessor materializer runs on the COMPLETE ORIGINAL field for bounded byte
accounting, global quote/reminder/control/symbol/truncation checks and predecessor
cases. The successor adds only necessary region and identity assembly. Unsupported
headers, unknown continuations/separators, leading unsupported text, quotes/grants
and reminder contexts do not establish independent ability ownership. Hypotheses
cannot override an uncertain selected boundary.

Regions preserve every byte in order, with no gaps, overlap or silent normalization,
and must reconstruct the original UTF-8 field exactly. Full-field hash and identity,
selected passage, separator/header witnesses, component spans and transformation
references remain distinct. Local IDs bind the native inspection proof, original
field, position, policy and implementation. Identical passages at different
positions remain distinct pending subjects, not canonical or cross-release abilities.

Complete accounting is not complete segmentation or Card understanding. Coverage
reports established subjects, unresolved bytes/regions and pending semantic review.
The total ability count stays unknown when an opaque region exists. Cross-ability
effects and mechanical independence remain unknown even for complete written-family
segmentation. Surrounding effects require the existing exact hypothetical scope.

## Native intake, review and conditional reasoning

`load_candidate_snapshot_interpreter_v2` accepts the unchanged native Candidate
Evidence V2 host controls, including independent snapshot/query/manifest, factual
publication/profile/report and separate candidate publication/profile/report pins.
The default scope is production; isolated-test must be explicitly selected and
requires the existing actual temporary-directory-bound native test authority.

Every assessment freshly invokes the existing inspector. Canonical/provider IDs,
reviewed crosswalk, both parent relationships, retained factual publication,
permissions, exact artifact/partition/row/record, occurrence and face/text ownership
retain their native checks. No raw text, serialized inspection, source wrapper or
caller-authored mapping substitutes for that intake. The inspector's closing live
revalidation also runs after optional reasoning. No new identity bridge exists.

Requests reuse the predecessor closed WHOLE_FIELD/SEGMENTED modes and hypothesis
vocabulary. Whole-field mode never exposes proposals from a supported substring of
an unsupported complete field. Review criteria reuse `candidate_mana._criteria`,
with separate selected-passage and original-field evidence references. Conditional
reasoning reuses `candidate_abilities._reason` and the native reasoner, with the
exact selected successor segment ID. Sibling characteristics cannot be borrowed.

The native reasoner has no numeric-cost/payment input; generic quantity stays in
the pending mechanical proposal. Payment opportunities and classification remain
conditional. Actual payable cost, modifiers, resources, tap eligibility, controller,
zone, restrictions, replacements, activation legality and actual output remain
unknown. Future written output never supplies present resources for its own cost.
The fictional payment planner and static resource assigner are not invoked.

## Versioning, dependency inventory and replay

New policies are `single-written-positive-generic-tap-fixed-mana-v1` and
`field-start-tap-or-positive-generic-tap-lf-opaque-stop-v2`. The consumer/report is
`candidate-snapshot-interpretation-v2`; aggregate reporting uses
`candidate-snapshot-coverage-v2`. No historical report ID is reused.

`dependency_inventory` verifies the existing 350-file compatibility inventory plus
the two new production modules: 352 actual selected files, at most 384 files,
512 KiB per bounded read and 8 MiB total. The new implementation domain is
`candidate-generic-mana-tap-implementation-v1`. Relevant existing source/schema
owners, evidence/authority, review and native reasoning remain bound. Installed
Python/library integrity remains a compatible trusted-runtime prerequisite.
The selected inventory is inspectable; no runtime source search or hash allowlist
exists. Source hashing does not initialize dormant historical readers.

Pinned internal helpers include the predecessor request parser, independent-pin
replay and bounded coverage orchestration; original tap pattern/recognizer/span/
criteria; original header/materializer/reasoning; native evidence inspection and
closing revalidation; and native rules context loading/assessment. These are
explicit version-bound helpers, not a new interpretation plugin framework.

Replay reuses predecessor exact-comparison orchestration while dispatching fresh
successor assessment. It revalidates native authority/evidence, recomputes field
accounting, boundaries, subjects, written components, spans, criteria, coverage,
unknowns and any requested native reasoning. Expected report IDs must be retained
independently. Stored checksums and coherently rehashed unsupported reports cannot
replace recomputation. A reproducible proposal is not accepted semantics.

All twelve admission, eight mana, nine segmentation and 350 compatibility binding
files remain byte-identical. Historical public APIs, policies, IDs and actual replay
are preserved. Only finite pinned test/documentation adapters account for named
additions and edits; historical ledgers are not rebaselined. The real prepared
cohort and private evidence are neither read nor rerun. The twelve-file admission
binding is unchanged, but future admission still requires live verification of all
bound inputs/pre-state and independently authenticated production authority.

## Bounds, authority and future work

Limits remain 8 KiB field/request, 64 KiB individual report, 16 subjects, one opaque
remainder, 33 regions and one reasoning request. Aggregate coverage permits at most
16 distinct requests within 128 KiB. Count and byte bounds are independent: a
16-subject report is not guaranteed to fit 64 KiB. Overflow refuses without truncation.
Importer, candidate-reader, eligibility workspace and private snapshot limits are
unchanged. Performance claims describe only actual measured original fixtures.

No source-use, production authentication, canonical/semantic admission, current
Oracle verification, legality, payment, execution or external-export authority is
granted. No actual private records or historical archive are accessed. Architecture
v13 and Accepted Decision 017 remain unchanged. iPhone-first authorization,
automatic approval evidence, bounded standing policies, proactive intelligence,
escalation and population-scale knowledge requirements remain established; their
authentication/standing-policy implementation is deferred.

Dependency precision, repeated hashes/publication verification, population-scale
throughput and reusable versioned family interfaces remain future considerations,
not an optimization or framework migration here. A possible next mechanical
direction, after review/merge and separate approval, is one fixed colored activation
cost plus tap and fixed output. Choices, variable output, devotion, payment and
strategic valuation remain separately scoped future work. No follow-on is implemented.
