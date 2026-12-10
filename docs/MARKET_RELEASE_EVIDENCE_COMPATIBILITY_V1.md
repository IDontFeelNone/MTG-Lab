# Market release evidence compatibility V1

This Owner-authorized correction starts from merged PR #269, commit
`c2aec5b3f48b2bf355019ffc09353e64b81706fb`, tree
`5581ec271a94d3a23b7e617bb8af962a092216d4`. Architecture v13 remains ACTIVE
APPROVED and Decision 017 Accepted. No operational authority is added.

## Shared evidence verification

`src/release_validation.py` owns the existing CI eligibility, original-job log
parser and exact-tree PR verification. `scripts/ci_merge_tree.py` remains the CI
entry point and calls that shared implementation. Market proposal creation and
monitor admission use its `release_evidence` entry point after preserving exact
release commit/tree, clean checkout and installed implementation-byte checks.

A release must have a successful completed main push of the exact release, from
Python validation in the public repository. Its exact run ID, latest attempt and
single successful test job are bound. The job log must identify the actual release
checkout and one compatible exact commit/tree validation-scope record.

For full validation, both required steps must have completed successfully. The
actual outer summary, successful publication integration and nested diagnostics
must agree, with 654 Cards and matching disposable publication/readback heads.

For reuse, both steps must be skipped, the release must be a two-parent main merge,
and its actual Git diff must satisfy the unchanged CI applicability rules. The
shared verifier independently finds the unique eligible merged PR and newest
successful original PR run, binds its exact attempt and job, verifies required
steps and complete native receipt, and reads the actual tested commit/tree and
parents. Original validation must finish before merge, and the release job must
start after merge. The recomputed evidence must equal the claimed CI evidence.
Closing run reads reject changed attempts or outcomes. No skipped step, success
badge, arbitrary receipt, cached result or reuse text grants release admission.

The nested receipt must match the immutable release's publication-helper identity,
its isolated validation policy and unchanged 7,200-second deadline. Missing,
malformed, unavailable, substituted, stale or incompatible evidence refuses.
No case-specific release, run or tree allowlist is introduced. PR #269's normalized
public facts and accepted job-log excerpt are an offline regression fixture only.

## Bounded transport and accounting

Release verification has at most 14 network requests: ten API reads for reuse
plus up to two storage redirects for each of two job logs. Direct full validation
uses four API reads before redirects. Existing pilot ceilings, request-block
reservations, pacing, restrictions, expiry, Owner approval and action-stop checks
remain in force. Every pilot API read and log redirect is charged through its
RequestLedger. JSON and each log response retain the 1 MiB transport ceiling.

Only exact public job-log endpoints may use CI's HTTPS storage redirect policy.
Credentials are stripped before following redirects; redirects are bounded to two
per log. Restriction headers and 401/403/429 responses retain conservative cooldown
and fail-closed behavior, including the initial redirect response.

The proposal job checks at least 32 remaining primary requests before mutations:
18 existing non-release requests plus the 14-request release maximum. Without
redirects the controlled direct path uses 22 requests and reuse uses 28. This is
not a quota reservation or account-capacity guarantee. No permission or credential
scope changes are required.

## Preservation and review boundary

The explicit V5 implementation inventory has 13 files, including the shared
verifier. Earlier V4, reviewed 0e9 and standalone watchlist sources, inputs and
identities remain independently reconstructible through finite test-only inverse
edits. Historical ledgers and all six protected production inventories retain their
original bytes. Old recovery inputs are not relabeled with the new implementation.

Validation evidence for this correction belongs to its exact final head/tree;
accepted baseline results are reused only as baseline evidence. Preserve all
assertions, native predecessor replay, full local and hosted outer/nested suites,
and disposable 654-Card publication/readback. The nested deadline remains 7,200
seconds. Delivery stops at one draft PR for independent PM review.

Merge, private repository setup, workflow activation, live acquisition, deployment
and spending remain unauthorized. Inactive templates and existing ChatGPT
monitoring tasks stay unchanged.
