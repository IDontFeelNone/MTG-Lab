# Private factual snapshot-to-candidate compatibility V1

This additive, explicitly versioned Card Intelligence pathway links an attached
private factual snapshot to separately authorized literal candidate evidence. The
native importer, identity mapper, admission, projection, query, snapshot, V1
interpretation, segmentation and rules implementations remain unchanged.
All public validation uses original project-authored fixtures. No real cohort or
Oracle evidence is authorized by implementing this capability.

## Ownership and trusted-host controls

`candidate_evidence_v2.load_candidate_evidence_inspector` selects an exact native
`CanonicalQueryEngine` and `FactualSnapshotAttachment`, independently retained
query/snapshot/manifest pins, the original factual limited-retention profile and
publication/report pins, and the separate candidate profile/report/publication pin.
The default expected authorization scope is production. Original isolated tests
explicitly select isolated-test; that does not authenticate a production operator.

The retained factual publication is required. Its native verifier checks the
original source-use profile, complete output integrity, provenance and notices.
Its bounded report supplies partition ordinals, keys, hashes and row census that
the standalone cohort does not contain. No original archive is read or reconstructed.
Missing, changed or unauthorized factual evidence refuses; no other publication
is substituted. Native publication verification can reestablish derivative fsync
durability, but neither reimports the source nor grants new rights.

The native Oracle evidence reader remains the only candidate artifact reader.
It requires its own explicit Oracle retention/inspection authorization before
source-bearing reads. A factual profile or canonical attachment cannot supply it.
Source-use evidence and grants remain trusted-host inputs, never source JSON flags.

## Candidate publication identity

Oracle evidence V1 supplies a native import report and pinned oracle-evidence.jsonl
inventory, rather than a factual durable-publication marker. This successor defines
`mtgjson-candidate-publication-binding-v1`: the deterministic commitment to the
independently retained native report ID, source-use profile ID and exact evidence
artifact bytes/rows/SHA-256. The pure `candidate_publication_id` function computes
that identity from the actual native import result; it is not an approval, evidence
reader, source-use grant, new importer or cleanup/durability receipt.

The host retains this commitment independently before inspecting subsequently
presented output. Inspection recomputes it only after native report/artifact
verification. Factual and candidate profile/report/publication IDs are distinct;
the bridge never requires unrelated IDs to match.

## Live canonical/provider linkage

Every inspection freshly calls native factual inspection and reads cohort.json
through the live attachment. It checks the exact selected current canonical Card,
Printing and parentage, complete closed crosswalk, unique mappings in both
directions, selected source-row membership and reviewed transformation supports.
Matching identifier strings do not bypass a mapping. Names never resolve identity.
No legacy card_reference/uuid fields are fabricated and no mapping database exists.

The mapped provider Card/Printing pair selects candidate records. Both publications
must independently verify and bind the same provider/release_id/version/date/source
artifact SHA-256. Each occurrence must match the reviewed canonical pair's exact
partition key/hash, row ordinal, source-record integrity and text-field pointer.
Pointer escaping uses the native provider convention. Canonical and provider
identities remain separately labelled; native candidate records/IDs are not relabelled.

Withholding remains global to the native selected provider pair. Selecting an
occurrence cannot evade conflicts. Missing, ambiguous, exceptional, unavailable or
unresolved face/text evidence cannot produce a mechanical proposal. Normal whole-
Card text is the only supported interpretation ownership boundary.

After the native streamed evidence read, the bridge rechecks live attachment,
approval scope, manifest/crosswalk, canonical parentage, query identity, factual
publication and candidate controls. Withdrawal or drift refuses. Saved approval,
attachment, crosswalk or inspection JSON never replaces live authority. Restart
uses native `reopen_factual_snapshot` with independent pins and a live boundary.
A closing live check follows final publication verification and also follows any
conditional reasoning, before returning a successor result. Withdrawal during
either phase cannot produce a successful report.

## Explicit successor consumer

`candidate_snapshot.load_candidate_snapshot_interpreter` owns only native intake,
bounded report orchestration and replay. It accepts trusted native controls, never
raw text, a saved inspection or an arbitrary reader/callback. Assessments use a
closed request with mode, card_id, printing_id, evidence_id and optional reasoning.
Modes are WHOLE_FIELD and SEGMENTED. Original V1 public APIs stay frozen and retain
their legacy intake; this successor does not monkeypatch or silently replace them.

WHOLE_FIELD uses the unchanged V1 full-match recognizer. Unsupported whole fields
expose no selected mechanical subjects; their original source is accounted for as
one unresolved whole-field region. SEGMENTED uses the unchanged conservative
field-start `P (LF P)* [LF U]` policy. Opaque U consumes all remaining text; later
supported-looking text never establishes a subject. The current grammar stays one
written tap-symbol cost and unconditional fixed addition of one to eight W/U/B/R/G/C
symbols with the existing punctuation/spacing rules. No new ability family is added.

Existing kernels own mechanical vocabulary, review criteria, UTF-8 spans, local
subject identities, byte accounting, coverage, unresolved context and conditional
reasoning. The successor passes its verified identity-link proof and implementation
identity into those kernels. This creates intentionally new local subject/report
IDs, not historical V1 identities or persistent canonical/executable ability IDs.

Selected-passage and full-field evidence remain distinct. Whole-field refusal is
an accounting view of the entire literal field, not recognition of a substring.
Complete byte accounting never establishes complete Card understanding. Proposals
and boundaries require independent review; cross-ability effects remain unknown.

Optional reasoning selects one exact computed subject and uses the unchanged
native same-ability reasoner. Interpretation hypotheses, game-state assumptions and
the exact surrounding-context hypothesis remain separate. Sibling traits cannot
be borrowed, and hypotheses cannot invent missing/uncertain boundaries. Native
conclusions remain conditional; legal activation and actual output remain unknown.
No activation, payment, mana production or gameplay transition occurs.

## Dependency inventory and historical preservation

The finite reviewed source inventory lives in candidate_evidence_v2.py and is
available through `dependency_inventory`. It includes both new files, all twelve
admission binding files, the nine predecessor segmentation/mana files, and the
conservative local import closure of their native owners (including admission
authority, attachment, canonical validation, evidence and rules verification).
Packaged validation schemas are additionally pinned. The inventory is explicit;
runtime performs no import discovery, filesystem glob or unbounded search. Package
verification permits at most 384 selected files, 512 KiB per read and 8 MiB total;
the current inventory has 350 source/schema files. It refuses changes or overflow.
Dormant historical readers can be hashed as source without initializing or reading
their source datasets. Installed Python/library integrity remains part of the
trusted compatible runtime, as in the native contracts. Retained rules data/context
continues to be independently verified by its native context and evidence IDs.

The explicitly reused internal interfaces are candidate_mana._request/_recognize/
_criteria, candidate_abilities._request/_materialize/_reason, native bounded factual
control reading, and load_rules_reasoner/assess. Their exact code dependencies are
bound; they are not an unversioned plugin API. Any dependency change refuses a live
loaded consumer and changes the new implementation identity after reviewed reload.
Reports bind the implementation digest, while the full inventory remains independently
inspectable without copying every source path/hash into each report.

The existing twelve/eight/nine binding files remain byte-identical. No historical
manifest, report ID, V1 implementation identity or preservation ledger is rewritten.
Finite pinned successor adapters handle only named test/documentation additions.
Historical source preservation is distinct from live authenticated verification;
no old-hash allowlist bypass is introduced. Future changes to any real manifest's
bound inputs require live verification and, where changed, deterministic preparation
and applicable fresh approval. The prepared real cohort is neither read nor rerun.

## Replay and bounds

The evidence report is mechanical-candidate-inspection-v2; the consumer report is
candidate-snapshot-interpretation-v1. Independently retain their inspection/report
IDs. Native `replay` freshly rechecks authority, attachment, canonical/provider
relationships, both publications and exact occurrence, then recomputes recognition,
segmentation, IDs, spans, review, coverage and any native conditional reasoning.
Complete exact comparison follows. Rehashed unsupported substitutions do not become
supported reports. Coverage replay performs the same work for only its explicit
request population; it is not Oracle-corpus or unique-Card coverage.

The old limits remain: 8 KiB field/request, 64 KiB interpretation and inspection
reports, 16 supported subjects, one unresolved remainder, one reasoning request,
and at most 16 distinct coverage requests in 128 KiB. Native candidate selection
keeps its 128-occurrence/256 KiB-line and 512 MiB-output bounds; factual/candidate
controls stay bounded at 4 MiB. Crosswalks are bounded to the admitted 25-Printing
cohort (at most 50 mappings); snapshot limits remain 256 files, 2 MiB per file and
16 MiB total. All count and byte limits apply independently; overflow refuses
rather than truncates. No workspace, importer/worker, replay or output limit is raised.

## Authority, limitations and future work

This pathway grants no source-use permission, production authentication, canonical
admission, semantic acceptance, current Oracle verification, format legality,
actual activation legality, actual mana output, executable real-card characteristics
or external AI export. The original factual snapshot capabilities stay factual-only.
Original synthetic success demonstrates architectural compatibility, not actual
Magic-card understanding. Real private admission remains HOLD, authentication is
deferred, and the real historical archive/publication/custody/cohort remain untouched.

The Owner's iPhone-first authorization, automatic evidence construction, bounded
standing policies, proactive research, escalation and population-scale requirements
remain preserved. Standing-policy runtime and another authentication investigation
are outside this milestone. Architecture v13 and Accepted Decision 017 are unchanged.

After successful delivery, merge verification and separate Owner approval, a useful
next mechanical direction is a bounded written generic-mana-plus-tap cost family
with fixed output, explicit cost evidence and unknown payment legality. This is a
recommendation only; no extra costs, choices, variable/devotion output, Nykthos-
specific logic or follow-on implementation is included here.
