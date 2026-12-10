# Private Market Watchlist Production Activation V1

This implementation candidate continues the exact PR #268 baseline
`fd16b516c5f10a7f595538d6116a5ef33487cda0` / tree
`3043f915163b26e0ae4d9ab03ad238ddfa9ba60f`. Architecture v13 remains ACTIVE
APPROVED and Decision 017 remains Accepted. Implementation and offline validation
do not authorize deployment, credentials, live requests, notifications or merge.

The original prototype `fc21b420b002ebad3e27a346642ccb912859c2ed`, diagnostic
checkpoint `dcb665a897bd2e337be57ac476654a909433c94d`, recovery bundles and
GraphQL evidence remain preserved. The GraphQL investigation is closed. The
separate-host/controller proposal is outside this implementation.

## Explicit thirty-day pilot amendment

`market-pilot-operating-proposal-v3` binds the exact subjects, source review and
quota evidence, release commit/tree/validation, private repository ID, branch,
issue ID, workflow ID/commit/blob, fields, limits, cadence, retention/recovery,
effective period, expiry and the disclosed revocation semantics. The purpose is
private market observation only; canonical-admission authority is not reused.

`PilotAuthority` verifies the signed GitHub invocation and exact authenticated
Owner review at every admission, including restarted/retried invocations. A
workflow identity alone is not approval. Both documented default OIDC subject
formats are matched exactly against owner/repository identities. Unknown/custom
formats, wrong issuer/audience, nonprivate context, stale tokens, substituted
policies and unvalidated releases refuse.

Complete bounded PR/review/event observations are compared with closing reads;
inconsistency, a full 100-row approval/event page, dismissal, negative review,
observed force-push/closure and wrong proposal bytes refuse admission. This is
not a claim of an atomic remote snapshot. Immutable evidence is verified at
admission; its internal context is bound to that invocation and exact policy.
The historical diagnostic verifier is retained, not silently converted to a
policy cache.

The authoritative current-run stop is the exact GitHub workflow's state, read
freshly immediately before every provider attempt and digest POST. Only `active`
is accepted. A stop read may restrict an admitted policy; it cannot grant one.
The single-use internal evidence binds invocation, policy, action, destination,
content hash, sequence and confirmed Git revision. Direct adapter calls cannot
bypass request reservations or the exact durable outbox.

The Owner accepts the interval between this successful check and its dependent
action. A disablement in that interval may allow only that already-checked action
to start. The next check blocks further dispatch. Observed failure/revocation
latches the invocation. Observed revocation is also persisted where Git is
available; transient unavailability requires a fresh invocation and stop check,
not automatic continuation of the failed invocation. No zero-window
or synchronous revocation acknowledgement is claimed.

**iPhone emergency stop:** open the private repository in Safari/GitHub, disable
the market workflow, then separately cancel any active run. Display the stop as
**PENDING until that run has ended**. Closing the policy PR or submitting a
negative review prevents subsequent admission; it is not an immediate current-run
stop. There is no automatic renewal. The amendment applies only to this bounded
30-day market pilot, not canonical admission or general standing authorization.

## Shared lifecycle and ownership

The existing watchlist kernel retains exact provider Printing identities,
Decimal comparisons, AND/OR thresholds, bounded overrides, previous-priced and
material baselines, missing/zero handling, minimization and mobile digests.
`run_verified` uses the same `WatchlistMonitor`, not another analytics engine.
The affected legacy MarketAnalytics/MarketQueryService paths are not used.

The added `market/watchlist_pilot.py` owns the versioned pilot policy, admission
context, action binding, conservative REST accounting and recovery wrapper.
Existing authority/platform/operation modules supply reusable verification,
bounded production HTTPS, Git checkpoints and orchestration. Existing service,
store and run modules have narrow successor integration. No plugin system,
controller, alternate host or general authentication service is added.

`pilot_proposal_package` generates exact proposal IDs, timestamps, file names and
readable review material. It produces data, never authority. Optional validated
configuration changes can select an approved subject subset, thresholds and
cadence within the policy's limits. Revisions and historical observations remain;
changes do not silently reset material baselines or expand source permission.

The policy pointer belongs to `operations/market-policy.json` on the private
record branch, so assigning the newly created proposal PR number cannot change
the trusted main/workflow commit. It contains only `policy_pr`; selecting a PR
does not approve it. Keep the trusted main commit fixed through the pilot.
Routine settings belong to `operations/settings-request.json` on the private
record branch, not the trusted workflow's main/code branch. Editing main would
change its signed commit identity and require fresh policy approval. The human
settings schema uses `printing_id`, finish/language and threshold values;
`parse_settings` constructs subject hashes automatically. Overrides are bounded
human-readable rows. Omitted fields use approved policy defaults. Safari file
editing is a fallback to the inert proposal form; actual mobile usability remains
a deployment test. Do not run unreviewed executable code from issue input.

## Durable boundaries and uncertainty

1. A confirmed private Git request reservation and budget debit precede provider
   acquisition. A lost reservation remains spent. Each retry is a new attempt.
2. Verified minimized observations and the pending outbox are confirmed in private
   Git before notification. Each delivery intent is also retained before POST.
3. An independent exact comment-ID readback establishes a receipt. The receipt is
   retained and published before material-baseline advancement referencing it.

All standalone storage identity, expected-parent, private-destination and immutable
record checks remain. Uncertain Git publication is independently reconciled
before dependent effects; no force-push is used. Ambiguous digest sends are
reconciled by stable marker and exact independent readback. Absence or unavailable
evidence does not justify a blind resend. Historical confirmed receipts are
historical evidence, not a promise that external comments remain available forever.
Pending delivery work is bounded to two entries per invocation; deferred work stays
durable. One restart can therefore examine at most four entries. Every actual POST
requires another fresh stop check. Issue readback never establishes email arrival.

## Quotas and resource ceilings

Keep 10–25 subjects, USD, 1–7-day cadence, three eligible attempts/subject,
75 attempts/day, at most one provider request/second, serialized runs and a
600-second operating bound. The lower verified provider quota applies; current
official exact-ID quota evidence remains a deployment prerequisite.

The Owner-approved bootstrap exception permits exactly one read-only GET to the
fixed repository metadata endpoint per authenticated workflow attempt, without
retry, before any durable accounting write. Current exact repository/Owner IDs,
private visibility and available primary-quota evidence must be established
before the first push. A lost/unavailable response, identity/visibility drift or
unavailable quota evidence produces zero pushes, provider requests and digest
posts. A successful bootstrap is charged in the first confirmed block.
An abandoned bootstrap may have no durable charge after runner loss. Therefore
the 925-request rolling-hour ceiling applies to ledger-managed traffic; it is
**not** a hard aggregate ceiling including abandoned bootstraps, and it does not
guarantee unused quota for other repository activity. No automatic retry or new
authority is derived from this exception. The installed trusted workflow invokes
the entry point once per attempt; a workflow rerun requires fresh authentication.

REST accounting reserves blocks of at most 16 slots in private Git before their
ledger-managed requests. Lost or unused slots are not refunded. Metadata,
approval, failed/uncertain calls, lookup pages, independent readback and restart
are charged. All three market checkpoints retain their standalone fresh private
destination and expected-revision checks. No GraphQL polling is used. Git protocol work
is separate and bounded by deadlines and conflict checks, not misreported as REST.
GitHub REST reads are paced at four/second and REST mutations at least one second apart;
these do not change Scryfall's one-request/second ceiling. The controlled proof
uses 300-second identity assertions, matching the reviewed documentation's
example without treating it as a guaranteed platform lifetime. Token expiry is
still enforced; slower live runs stop rather than extending identity authority.
The first confirmed accounting block also anchors the signed GitHub run ID's
600-second deadline. Retrying that run cannot restart its clock. A distinct
workflow invocation needs fresh admission and retains all request charges.

Before approval, a verified signed private-workflow context permits only bounded
sanitized budget audit writes: repository ID, invocation digest, timestamp, slots
and stop/defer markers. This technical preflight scope must be included in the
separately approved deployed workflow. It cannot retain market facts, publish a
digest, grant source permission or substitute for authenticated Owner approval.
The first accounting write requires current private metadata; subsequent audit
writes retain fixed Git destination and expected revision. All actual
market persistence still goes through fresh standalone destination verification.

API restrictions stop the current path without repeated requests. HTTP 401/403/429
or exhausted primary headers stop the invocation. Where private verification succeeds,
the ledger persists a conservative cooldown of at least an hour
and respect longer provided reset/Retry-After values. A later invocation requires
fresh admission. External shared usage/secondary limits can still force deferral;
925 is the ledger-managed client ceiling, not a reserved provider entitlement. Untrusted/missing
evidence never creates quota. Reservations are checked against committed bytes
and cannot be erased through a coherently rehashed local ledger.

Retain existing 128 KiB market-record, 1 MiB head, 4,096-record, JSON depth/node,
outbox, request/response and recovery bounds. Pilot accounting independently
allows at most 2,048 blocks, 128 stop/defer markers and 128 KiB. Overflow refuses,
without truncation, pruning or automatic renewal. Complete cohort measurements
and actual paced-call evidence belong in the delivery report.

## Recovery and exact predecessor reproduction

V1's historical recovery codec and 1 MiB ceiling remain; the existing V2 8 MiB
market container remains explicit. `watchlist-pilot-recovery-v3` wraps that market
container with accounting and the recorded Git revision, under a total 8 MiB
ceiling. All inner limits remain independent. Restore requires an independently
retained expected identity and current policy/implementation/destination bindings.
It merges accounting conservatively, preserving multiplicity and newer charges;
it cannot reset current quota or erase stop controls. Validate control evidence
before installation and validate market semantics before publishing the active
head. Invalid recovery may leave harmless unreferenced immutable records or
conservative charges, not an invalid active head.

Never silently relabel old recovery envelopes or grant authority from an archive.
Actual recovery export/restore remains separately authorized. Private Git is not
independent backup; the Owner's Files/iCloud destination, retention and independent
restore demonstration remain deployment decisions. Packages exclude credentials,
restricted factual assets, original source archives and Oracle evidence.

The successor implementation inventory explicitly binds 12 production files under
`watchlist-pilot-bootstrap-proposal-implementation-v4`. The accepted watchlist predecessor remains
`sha256:69af179db28ed7591595097bd552e360bbf451310d4839ccda6c285fe4384030`
through its exact `fd16b516...` runtime. Native reproduction checks verify the
eight original binding files before running the predecessor interfaces in a
fresh process; the exact Git checkout also remains the practical full runtime.
Preserve Python 3.12, dependency versions, requirements and original test fixtures.
Do not pretend that a Git SHA alone proves replay.

All six historical 12/8/9/350/352/354 inventories and original preservation ledgers
remain unchanged. Test-only finite inverse adapters account for this successor;
no production hash allowlist or verification monkeypatch is introduced. Retain
the original prototype, diagnostic and evidence bundles alongside final commits.

## Inactive deployment and acceptance

The template has a hard false job condition and no installed schedule. It uses a
literal future validated public release SHA, a dedicated private record branch,
least-privilege ephemeral credentials and the signed-context entry point. A policy
pointer or settings file cannot grant authority. Approve action pins, account
quota, zero-spending containment and trusted workflow configuration before install.

Focused proof precedes full regression: authenticated approval and substitution,
stop timing/expiry/drift, all three checkpoint interruptions, uncertain pushes and
posts, pagination, restart-safe quota, actual paced 25-subject/75-attempt execution,
and complete native 30-cycle recovery. Preserve every existing assertion/case.
Then require native predecessor replay, full outer/nested discovery, the unchanged
7,200-second isolated successor, actual disposable 654-Card writer/publication and
independent readback, followed by one draft PR and hosted CI. The original
publisher's production deadline remains unchanged.

Deployment separately requires current source/quota evidence, approved exact policy
and subjects, private repository/branch/issue setup, actual iPhone use, live
acquisition approval, issue readback, Owner-confirmed email, seven scheduled daily
cycles and independent recovery. Zero incremental spending is the target; account
entitlement is not assumed. Keep existing ChatGPT monitoring tasks until replacement
coverage/delivery is demonstrated and the Owner approves retirement.

Retain F-005–F-008, knowledge-time analysis, state-dependent mechanical intelligence,
verification performance, Unicode robustness and other intelligence domains as
deferred work. Retrieval time is not historical knowledge availability or backtest
safety. Prepared real admission remains HOLD; no factual reassessment is rerun.

## Inactive bot-authored proposal path and reviewed runtime preservation

Install `proposal-workflow.yml.template` only under separate deployment approval,
as `.github/workflows/private-market-proposal.yml`. Its job is hard-disabled and
has no schedule. It checks out an exact validated public release and calls
`market.watchlist_operation propose`. Owner input supplies UUID/finish/language
rows, thresholds and cadence through data-only environment inputs. The deployed
`operations/proposal-settings.json` supplies separately verified repository,
digest issue, release-validation, source-quota and retention/recovery settings;
its template intentionally fails closed until configured. Internal policy hashes,
current times, PR numbers and immutable commit metadata are generated, not typed
by the Owner. The generator verifies current private destination, platform run
and Owner actor/triggering actor, trusted main/workflow and validated release.

The adapter creates exactly two blobs (policy JSON and readable summary), one
Git tree and one commit whose sole parent is the trusted control commit. It
independently reads the commit and both blobs, creates a deterministic proposal
branch without overwrite, creates a `github-actions[bot]` PR, then reads the PR
back. It never submits a review, issues a permit, dispatches an acquisition or
activates monitoring. Ambiguous mutations stop for reconciliation; do not blindly
rerun a partially successful creation. PR creation is not approval.

Minimum proposal-job permissions are `contents: write`, `pull-requests: write`,
`actions: read` and `issues: read`; it requires no `id-token: write`. Repository
(and any enclosing organization) settings must permit Actions to create PRs.
The successful creation path is bounded to 32 network requests including release evidence reads and
bounded log redirects (at most six mutations), separate from the scheduled monitor, without automatic retry. Current
primary quota is checked before mutations. Shared repository usage can still
force deferral; it is not an account-entitlement or headroom guarantee.
No bot approval is authorized, even where the GitHub setting mentions both PR
creation and approval. Monitor permissions remain separate. Eventual setup must
also verify branch protections, allowed actions and account quotas. No broad PAT
or additional spending is authorized.

On iPhone, open Actions in Safari (or the GitHub app where supported), submit the
proposal inputs, follow the emitted private PR link and review the exact policy
and destinations before separately submitting the authenticated Owner review.
Leave that policy PR open and unmerged; changing the trusted main revision
requires a new exact policy and approval.
The existing private policy pointer selects the proposal PR but cannot grant
approval. Actual setup, accepted pointer/configuration controls, iPhone usability,
notification subscription/delivery and seven daily cycles remain deployment gates.

The reviewed `0e9f67ba5c0252da561ccfae0bfc2d3341aa0b6d` runtime remains
`sha256:05fa4f85686e0af06d9ac5b3f020b663a078b8d7aa6555439b9af9fae5e1d02b`.
Its recovery bundle, complete evidence and exact candidate ledger are preserved;
`reviewed_0e9_runtime.json` independently pins the original production sources and
native test inputs. The finite test-only inverse reconstructs those bytes and
executes original interfaces in a fresh process. The new V4 implementation and V3
proposal/policy identities are explicit successors, not a relabeling of old reports
or recovery envelopes. Historical V1/V2/V3 recovery inputs are never silently
migrated to a different implementation or policy. All six older bindings remain
unchanged; the original publisher deadline and isolated 7,200-second gate remain.

## Release evidence compatibility successor

The explicit V5, 13-file implementation reuses the shared CI verifier for direct
full hosted releases and independently verified eligible exact-tree reuse. The
proposal preflight checks 32 remaining primary requests; pilot accounting also
charges bounded log redirects. Prior V4 and reviewed 0e9 sources remain exact
predecessors; no recovery input is silently relabeled. See
[the correction](MARKET_RELEASE_EVIDENCE_COMPATIBILITY_V1.md). This adds no
operational authority and leaves both templates inactive.
