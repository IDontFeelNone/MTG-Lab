# Private research source decisions

**Current policy • standing study V2.** The Owner superseded the project-wide
Comprehensive Rules HOLD. Use the [operation matrix](KNOWLEDGE_V1.md) and
[signed local study](KNOWLEDGE_INTAKE.md) for complete releases. This decision
supersedes earlier conflicting internal instructions, including old status,
handoff, source-versioning and coverage statements. Independently authored
functional implementations may proceed without access to a complete document.
Unresolved operations remain unavailable individually. No past refusal, provider
condition, semantic decision or execution boundary has been rewritten.

## Historical rule structure V1

The frozen adapter still returns `CR_SOURCE_HOLD` for its historical selector. Architecture v13 and
Accepted Decision 017 govern. This research path accepts two embedded versions of an original
game, the existing historical land observation references and
isolated authored factual derivatives. These inputs have separate purposes.
Only the code, policies, original examples and safe metadata belong in public Git.

## Reproduce the structural comparison

```sh
PYTHONPATH=src python -m private_research.scope
PYTHONPATH=src:tests python -m unittest -v test_research_scope
```

The CLI reads pinned project metadata and computes both editions of a
fictional game called Relay. The [adapter](../src/private_research/scope.py)
accepts exact selectors. There is no source path, raw body, processor plugin
or approval file argument. The check precedes fixture selection, checksum and
[parsing](../src/private_research/scope_structure.py). Every check binds an
operation, release, method, material, purpose, environment, evidence, local
processor, retention and one-call lifetime. Recompute under the current code
on each use. A superseded check or edited receipt supplies no authority.

```python
from private_research import scope
from evidence.contracts import deterministic_json

deps = {"signal": ["812.2"], "other": ["811.1"]}
r = scope.compare("relay-1", "relay-2", dependencies=deps)
print(r["subjects"])
# Keep the request and expected ID independently of the saved bytes.
saved = deterministic_json(r).encode()
assert r == scope.replay(saved, expected_id=r["report_id"], old="relay-1",
                         new="relay-2", dependencies=deps)
```

The releases each contain eight numbered units in one chapter and two
sections. Seven are in scope. Five have closed structural links. Of the other
two, one depends on excluded 812.4, one on absent 823.9. Changing a
continuation of 811.1a affects 812.1 by reference, 812.1a by parentage and
812.2 transitively. That change reaches the signal subject above. The other
subject has no changed dependency. All release bindings require refresh.
A closed reference cycle only establishes that the linked records exist.

The fixture grammar accepts a version header, numbered headings, decimal
units, optional lettered subunits, two-space continuations and explicit
singular cross-references. It rejects duplicates, orphan hierarchy, malformed
references, ambiguous numbering, out-of-order units and unknown exclusions.
It requires printable ASCII, LF endings and at most 64 KiB, 256 characters
per line, 256 nodes, eight distinct references per node and 32 subjects each
with at most 16 dependencies. The structural output includes IDs, hierarchy,
link status and counts. Unit text, extracts, offsets, local body fingerprints
and excluded records stay out. The test compares propagation with independent
forward walks through all 64 three-node single-edge graphs over four possible
targets. These measurements concern Relay only. Application to an actual
Comprehensive Rules edition requires separate authority and format validation.

## Operation boundaries

A person may have a legitimate basis for one operation without having one for
another. The current workflow checks the intended input *before* inspecting
it. It never discovers a release by hashing an unapproved file. No private
operation here requires public redistribution, commercial use or a multi-user
deployment.

| Operation | Current implementation | Required before expansion |
|---|---|---|
| Authored computation | Run independent procedures on declared assumptions. | Check any added evidence and separately review semantics. |
| Individual historical observation | `require("history", "land-v1", "observe")` binds the earlier bounded decision and two project-authored join references. | Independently verify the precise subject, siblings, release and applicable context before a stronger claim. |
| Acquisition | No new input acquisition. | Establish endpoint, method, provider conditions, purpose, release and separate authority. |
| Complete-input reading, including checksum | Pinned Relay fixtures only in this adapter. | Establish the basis covering the entire artifact and each processor before reading any bytes. |
| Local transient parsing | Parse those same authored bytes under distinct checks. | Review exact input, working copies, processor environment and disposal. |
| Mixed content | Excluded from the new grant and land paths. | Establish coverage of included and incidentally processed material even when output fields are filtered. |
| Factual derivative | `require_facts` verifies the independent profile pin and supported authored limited-retention profile before revalidating the assessment. | Independently review original provenance, notices, field scope, retained controls, lifetime, backups and processors. |
| Oracle inspection | No live Oracle or provider evidence read. | Establish inspection rights for the actual reader footprint and the applicable official version. |
| Oracle retention | No new protected retention. | Determine storage, notices, access, lifetime and deletion obligations separately. |
| Protected rules processing | The historical report records verification of the September 25, 2026 edition as of October 16, 2026. Full processing stays held. | Establish exact inspection and processing basis and approve the specific run. |
| Protected rules retention | No new body or derived index. | Evaluate raw copies and derived metadata independently, including reconstruction risk. |
| AI, other external processors and export | No new source transfer. Non-native processor requests fail. | Verify recipient, actual payload, handling, persistence, training and onward use. |
| Public redistribution or service use | Out of scope for protected material. | Evaluate each intended channel, audience, terms and notices independently. |

The [historical source record](GAMEPLAY_RULES_SOURCE_VERSIONING.md) and
[six-dimensional report](MECHANICAL_COVERAGE_V1.md) retain their original
identities. `rules_basis()` reconciles the actual pinned status of all eight
historical operations. Every `NOT_ESTABLISHED` means evidence remains
unresolved for that operation. It creates neither permission nor a universal
legal prohibition. There are still 104 distinct historical references across
16 projections, 24 in the land context, zero added official units here and no
global denominator.

The source gate is an internal project restriction. A genuinely applicable
external restriction must be respected. Applicability must be established for
the specific actor, source, method and use. Public availability and an Owner
decision alone cannot establish rights. A supported basis could include
independent authorship, a factual determination, an applicable license, a
qualified case-specific statutory assessment or specific permission.
Provider terms, upstream contributions and recipient obligations require
separate analysis. No fresh legal determination or interpretation acceptance
is made by this adapter.

## Why the historical readers are outside the new land path

* `providers.mtgjson.private_policy.PrivateResearchProfile` checks explicit
  bases. `private_import.import_private_release` checks support even before
  provenance controls, then uses complete-input reconciliation. Field projection
  occurs after mixed processing. The derivative check here cannot run that import.
* `providers.mtgjson.oracle_evidence.read_candidate_evidence` requires separate
  inspection support and scans the entire evidence stream to check its pin.
  `card_intelligence.candidate_evidence_v2` verifies the factual publication,
  attachment, crosswalk, candidate release and occurrence. It delegates to that
  reader. `candidate_snapshot_v3` then invokes inspection before interpreting
  the field. Selecting one occurrence leaves that stream-wide read intact.
* `card_rules_pilot.land_cards.read_cards` can instantiate the attached
  `MechanicalCardIntelligence` and inspect the complete dossier collection.
  `card_intelligence.mechanics._load_source` reads manifest files and parses
  the whole source projection. `_source_fingerprint` rereads dependencies.
  A single ability question cannot authorize those operations. The new land
  binding uses minimized authored observations and retained IDs directly.

Historical interfaces retain their existing contracts. The checks in this
path do not sandbox arbitrary Python callers or upgrade legacy permissions.

**Shortest human review path.** First establish permission for the precise
consultation and recorded output. A qualified independent reviewer can then
consult official Gatherer for the exact face and sibling abilities, compare
the effective rule edition and relevant dependencies, and separately record
the observation date, version, stable references, functional observations in
their own words, discrepancies and remaining gaps. Retain only approved
metadata in controlled storage. Keep conclusions pending until independent
review and authorized disposition. No such human review is represented here.

## First-party policy checks for this review

On 2026-12-20 UTC the [MTGJSON license](https://mtgjson.com/license/) page
described an MIT-style grant for the software and associated documentation
with a notice condition. That does not establish the rights chain for every
third-party field in a particular release. No material change to this
bounded conclusion was identified. No provider endpoint was queried for data.

The workspace proxy denied the [Wizards terms](https://company.wizards.com/en/legal/terms),
[Fan Content Policy](https://company.wizards.com/en/legal/fancontentpolicy),
[games guidance](https://www.copyright.gov/register/tx-games.html),
[Title 17 chapter 1](https://www.copyright.gov/title17/92chap1.html) and
[fair-use guidance](https://www.copyright.gov/fair-use/). Current wording,
changes and applicability remain unverified. A proxy denial is a technical
limit. It supplies no legal conclusion. Obtain an independent dated check of
the relevant terms, actor and intended operations before relying on them.
No upstream condition is automatically attributed to a downstream recipient.
A future Scryfall, Gatherer or other provider operation requires its own
applicable policy check. No new live provider operation was used here.
