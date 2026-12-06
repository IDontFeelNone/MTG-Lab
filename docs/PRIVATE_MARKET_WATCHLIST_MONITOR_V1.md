# Private Market Watchlist Monitor V1

Implementation milestone only. Architecture v13 remains ACTIVE APPROVED and
Decision 017 remains Accepted. No live acquisition, operations repository,
deployment, recurring execution, real issue comment, email or spending is enabled.
Synthetic success establishes software behavior, not demonstrated operations.

## Ownership and contracts

Four additive modules preserve every existing production file:

| Module | Responsibility |
|---|---|
| `market/watchlist.py` | Closed provider subjects, configuration revisions, immutable observations, Decimal comparisons |
| `market/watchlist_service.py` | Exact-ID request specification, bounded response minimization, retries and isolated policy capabilities |
| `market/watchlist_store.py` | Immutable records, atomic versioned heads, serialized runs, synthetic recovery export/restore |
| `market/watchlist_run.py` | Shared lifecycle, mobile digest, durable outbox, offline GitHub publication/readback and reconciliation |

Existing `market.models.normalize_timestamp`, `market.intelligence._decimal` and
the bounded canonical JSON contract are reused. Existing MarketObservation and
MarketQueryService remain unchanged: their canonical entity identifiers cannot
safely contain unmapped provider identities. The tagged successor deliberately
does not insert its observations into those repositories. Existing exact-dimension
and immutable history conventions are retained. The new comparison adds two
baselines, threshold modes and zero-baseline handling absent from the predecessor.
Existing reviewed external mappings remain the sole optional canonical linkage
owner; this monitor neither creates mappings nor admits canonical facts. A Printing
which already has a reviewed mapping is still monitored using its original provider
subject. The source restriction on the old MB2 adapter is unchanged.

Subject identity binds `PROVIDER_PRINTING`, `scryfall`, exact lower-case canonical
UUID, finish and language. Comparison additionally binds USD, Scryfall daily
reference price type and exact `usd`, `usd_foil` or `usd_etched` field. Names and
Oracle IDs cannot replace a Printing UUID. A UUID alone cannot prove an Oracle
relationship; returned record identity, language and finish are independently
checked. No caller-supplied canonical link is accepted. Future separately reviewed
linkage must be additive, preserving original observation identities and provenance.

Configuration contains 10–25 distinct subjects, interval 1–7 days (default daily),
global absolute USD/percentage thresholds and AND/OR mode, plus at most one override
per configured subject. Defaults are USD 1, 10%, AND. Revisions bind their exact
parent and automatic creation time. Changed thresholds affect subsequent decisions;
they never reset historical baselines. Removal preserves prior records. New subjects
must already be within the applicable policy.
Acquisition cadence uses elapsed UTC calendar days since the last monitoring run,
not a global week boundary. A not-due invocation can recover pending delivery but
performs no new acquisition; configuration revisions do not reset this clock.
The fixed logical configuration ID is scoped to the single private operating
destination; the sealed record ID is the exact revision identity. Digests and run
receipts also bind the finite selected implementation identity (four new modules,
market initialization/models/Decimal helper and bounded JSON contract).
The issue-form proposal asks for UUID,
finish, language and preferences; users do not enter hashes or timestamps. Form text
is a proposal, not an approved revision or authentication evidence.

## Source use and containment

The reviewed source evidence was captured **December 4, 2026**; this is not a policy
effective date. The implementation pins its review identity to these supplied PDF
SHA-256 identities (the PDFs themselves are not redistributed):

| Official document / URL | Supporting pages | SHA-256 |
|---|---|---|
| [REST API](https://scryfall.com/docs/api) | 2: HTTPS/TLS 1.2+, UTF-8, accurate application User-Agent, Accept, endpoint limits; 3: additional Magic software/research with added value and restrictions | `54bdf014cfcd4cd4d213efd9399d2392e197fb844eb3e2c2d603839c2c27162d` |
| [Terms](https://scryfall.com/docs/terms) | 1–2: revisions; 2: sales/advertising/trading restrictions; 3–4: burden and submitted content; 4,6: revocation/as available; 6: informational, non-guaranteed prices | `d4152798ebc9b3c2e74891ad8177456b7fccdb94fbb078895e46f2d143e11899` |
| [Card Objects](https://scryfall.com/docs/api/cards) | 3–4: Printing identity/language; 6: finishes; 7: daily price fields | `5cd5801076fc60587a183de5ba57130ba9cb3334b4623e026c26c93a77c137c5` |
| [GET /cards/:id](https://scryfall.com/docs/api/cards/id) | 2: exact UUID, GET, JSON | `e5ff5594d309cfd57a6ea62befc72a67397c68ead01f34ce588dc3863155a49e` |

Disposition remains PROCEED WITH CONDITIONS for implementation consideration.
Private market projections, analytical digests and bounded recovery exports are
reasonable applications of the documented added-value purpose, not explicit
platform-specific grants or blanket downstream permission. Attribution is neutral;
no endorsement, paywall, simple API proxy, trading through Scryfall, unrelated game,
external AI export, training or public redistribution is authorized. Historical
MB2 authorization does not authorize this recurring broader operation.

The previously reviewed official rate-limit FAQ requires staying below its global
ceiling and respecting blocks. The application imposes at most one request/second,
three attempts/subject, 75 attempts/day, 25 subjects and 600 seconds/run. These are
application ceilings, not verified endpoint allowances. Future operation must use
the lower applicable verified provider allowance. HTTP 429 stops/defer the run;
401/403 stops/defer rather than evasion. Only eligible transient 408/5xx failures
retry; no name search, scraping, bulk download or fallback provider exists.
The isolated policy is suspended for further acquisition after a 429 or permission
restriction, including across restart or configuration changes; a new independently
issued reviewed policy is required. Restart cannot erase a provider restriction.

The exact request is `GET https://api.scryfall.com/cards/{id}` with application-
specific User-Agent and JSON Accept, TLS minimum 1.2, bounded UTF-8 JSON. The original
mixed response exists only transiently. Only verified ID/dimensions, bounded display
labels, selected price and provenance survive. Oracle/printed rules text, artwork,
images and unrelated characteristics never enter persistent records, logs, digests
or recovery exports. Synthetic excluded-field sentinels test this boundary. The
source digest is an integrity assertion, not retention of the underlying response.

Provider update time is **unknown**. Retrieval time records a newly collected
assertion; released_at and image dates are never substituted. Missing, null,
malformed, unsupported finish, identity mismatch, language mismatch and retrieval
failure are separate states. Missing prices are not zero. Prices are informational
daily reference assertions, not executable offers, sales, conditions or stock claims.

## Authority boundary

No production market-policy issuer exists in the baseline. This milestone does not
invent one or reuse canonical admission to authorize market activity. The production
entry point always returns `LIVE_DISABLED_REQUIRES_SEPARATE_OPERATING_AUTHORITY`.
There is no environment variable, approval string, issue comment, configuration
flag, network transport or runtime registration that enables live acquisition.

The complete software vertical runs through an actual native TemporaryDirectory
lifetime capability and closed synthetic transports. Serialized policies are not
permits. Isolation, source review, subject envelope, storage, recipient, expiry and
revocation are checked before requests, after responses and before persistence or
delivery. Test authority is explicitly nonproduction. A future separately approved
activation must integrate an appropriate reviewed issuer and transport; this code
cannot be activated simply by copying templates or setting a secret. Any owning
authority change beyond that reviewed scope requires separate authorization.

The future operating policy must bind provider/method, current source review,
subjects, fields, transient handling, quota/retries/cadence, private destination,
recipient, retention/recovery, effective period, expiry and revocation. Configuration
cannot expand these permissions. No standing canonical-admission policy is added.

## Comparisons and delivery

Every authorized observation is retained, including nonmaterial and missing-price
results. Decimal calculations compare compatible dimensions with timestamp order,
previous successful priced observation and last confirmed materially reported
baseline. Both references, dates and elapsed gaps are bound. Initial priced results
establish baselines only after confirmed publication/readback. Cumulative small
movements remain detectable. Missing observations never erase priced baselines.
Percentage change from zero is undefined: absolute movement may satisfy OR, while
an unavailable percentage cannot satisfy AND. Direction and magnitude are separate.

Lifecycle: acquire → verify → retain → compare → queue → deliver → recover.
The same orchestration handles all market subjects; later domains may reuse outbox,
receipts and recovery concepts but need their own source/identity/change contracts.
No universal monitoring framework or second analytical engine is introduced.

Each request attempt is durably counted before acquisition. Immutable records are
installed using an fsynced temporary file and exclusive link. Atomic fsynced heads
publish references only after records exist. An exclusive nonblocking file lock
rejects overlaps. Interrupted runs resume committed results; same-day observations
can be reused across revisions without repeated acquisitions. Failed/incomplete
attempts are never represented as successful completion.

A deterministic digest binds revision, policy, window, observations, both comparisons,
decisions and health. Verified observations and pending outbox intent precede external
delivery. A stable marker identifies each digest. Independent comment readback must
match exact content before the receipt and material baseline advance. An uncertain
post is reconciled before any retry; absent or mismatched readback remains
DELIVERY_UNCERTAIN, never a blind resend. Confirming an older digest cannot rewind
a newer material baseline. Receipts are rechecked against the isolated remote.
Git state and issue comments are separate transactions; exactly-once external
delivery is not promised. Issue readback does not establish actual email arrival.

The daily digest includes exact dimensions, comparison dates and prices, material
decisions, missing data, failures, coverage, timestamps, attribution and source links.
Labels are neutralized against mentions/HTML/Markdown. Health distinguishes partial,
failed, missing, stale collection (>1.5 configured intervals), late/missed window
(interval +2 hours), interrupted recovery, delivery failure/uncertainty and unknown
provider update time. Revoked/expired authority refuses operations instead of writing
without permission. No GitHub-wide outage can guarantee immediate health alerts.

## Bounds and recovery

| Resource | Ceiling |
|---|---:|
| Subjects / overrides | 25 / 25 |
| Configuration / input form | 16 KiB / 8 KiB |
| Mixed response | 64 KiB |
| Individual immutable record | 128 KiB |
| Digest text | 16 KiB effective bounded-string ceiling; no truncation |
| Operational head / recovery envelope | 1 MiB each |
| Observation references / revisions / run windows / outbox entries | 2048 / 128 / 64 / 128 |
| Record files / remote comments scanned | 4096 / 128 |
| Delivery attempts | 3 definite attempts; uncertain outcomes reconcile only |

Byte, count and JSON depth/node limits apply independently; overflow refuses. These
are bounded pilot storage limits, not an indefinite retention promise. A separately
reviewed retention/rotation policy is needed before approaching them. Records are
not silently truncated, overwritten or pruned. No production-scale throughput claim.

Recovery export selects only referenced implementation-bound synthetic market
records, revisions, receipts, outbox and heads. Restore requires the same isolated
policy and exact implementation identity, verifies each record and rechecks remote
delivery. It excludes credentials and all historical factual/Oracle assets. Private
Git persists beyond an ephemeral runner but is not an independent backup. Actual
Owner recovery destination, retention and export scope remain separately gated.
No private-data backup was created by this milestone.

## Deployment prerequisites and acceptance

Inactive templates live under `operations/private-market-watchlist/`, outside active
workflows. The example schedule is 07:17 UTC daily, best effort, serialized with no
cancel-in-progress. No standing process or continuous Codex runtime is assumed.
The proposed private MTG-Lab-Operations repository would retain configuration,
observations, heads and receipts in private versioned Git. Use ephemeral least-
privilege GitHub credentials, verify free account quotas and spend zero additional
money unless explicitly approved. No PAT enrollment or repository creation here.

Before activation: current endpoint-specific quota and terms/revocation review;
approved recurring policy and transient handling; retention/recovery approval;
reviewed production issuer/transport integration; private repository creation;
quota verification; Owner watchlist; actual Safari/GitHub-app configuration test;
live acquisition approval; approved notification destination; actual GitHub-native
email delivery verification; seven consecutive scheduled daily cycles; real restart
and retry recovery. No actual price movement is required; synthetic threshold cases
remain separate from real observations. Existing ChatGPT monitoring tasks stay active
until replacement coverage and delivery are reliably demonstrated.

Implementation completion requires the original offline native vertical, focused
and adversarial tests, all six predecessor identities, predecessor replay, full local
outer/nested discovery, actual disposable 654-Card writer/readback and hosted CI.
Deployment readiness and demonstrated recurring reliability remain separate outcomes.
No forecast, purchase, investment, competitive adoption or strategic claim is made.

The six historical inventories (12/8/9/350/352/354) retain their original bytes and
identities, including color-choice implementation
`sha256:8460d369bce2fd308b5f1c186daf3b38511e240f9950900d0185b73416db7703`.
Finite pinned test/document successors reconstruct predecessor bytes; old ledgers
are not rebaselined. Prepared real factual admission evidence is unchanged. Its
future executability still requires live input/pre-state/authenticated authority
verification; actual admission remains HOLD. Authentication remains deferred.

## Bounded disposable validation budget V2

The runtime-budget continuation adds `production_evidence/admission_validation_v2.py`.
`IsolatedRegressionPersistenceV2` inherits the native publication, inventory, live
boundary, local bare-remote and independent readback checks. Its only validation
change is a fixed 7,200-second discovery allowance. A native isolated-test boundary
and isolated decision are mandatory; production admission is refused by this
successor. It has no caller timeout, environment override or scheduling switch.
The original `automatic_updates.py` and its 3,600-second production/publication
helper remain byte-identical. Only the explicit disposable publication regression
selects V2. No network/Git deadline or workflow requirement changes.

The copied discovery helper is deliberately small: tests compare its complete AST
with the predecessor helper, while separately checking the different fixed module
constants. This preserves all six predecessor inventories and avoids changing
historical interpretation identities for a test-budget adjustment. The new policy
is `isolated-admission-validation-budget-v2`; its implementation identity commits
to both the predecessor publisher and the additive budget module. It grants no
admission authority. The complete suite still runs, and timeout, failure, zero
count or missing final success still block publication. Partial timeout output is
not a completed validation result. Improving timeout-log retention is deferred;
the existing helper buffers output and writes its diagnostic log after completion.

Reproduce the original runtime without rewriting its identities:

```sh
git worktree add --detach ../mtg-lab-watchlist-predecessor cf25c7180de90dfe1930b76b9a3587a82a65314c
cd ../mtg-lab-watchlist-predecessor
PYTHONPATH=src:tests PYTHONDONTWRITEBYTECODE=1 python -m unittest \
  test_market_watchlist_preservation.WatchlistPreservation.test_all_six_bindings_exact_native_identities_and_bytes \
  test_candidate_mana_choices_preservation.ChoicePreservationTests.test_original_golden_mana_and_segmentation_replay_interfaces \
  test_private_factual_candidate.PrivateFactualCandidateAdversarialTests.test_replay_freshly_revalidates_live_source_and_authority \
  test_candidate_snapshot_v2.NativeGenericSnapshotTests.test_fresh_replay_and_original_archive_independence \
  test_candidate_snapshot_v3.NativeChoiceSnapshotTests.test_fresh_replay_restart_and_original_source_not_needed -v
```

The original tree is `dd5d4b39b2418b160492049f205783424b520843`.
The recorded environment and actual pre-edit replay result are retained in
`tests/fixtures/validation_budget_v2/predecessor-runtime.json`. These are original
synthetic fixtures and live isolated capabilities, not serialized production
approvals. Reproduction needs the exact Git runtime, its tracked fixtures and
review packages, Python and the recorded dependency versions; possessing a commit
alone is insufficient. The same original interfaces remain usable in the new tree
because all selected predecessor production bytes remain unchanged. No historical
ledger, manifest or report is rebaselined.

The existing `python-validation.yml` continues full outer discovery followed by
real disposable writer expansion, full nested discovery, publication and readback.
It has no shorter explicit job/step timeout for these gates. GitHub's documented
hosted-job limit is six hours ([Actions limits](https://docs.github.com/en/actions/reference/limits),
reviewed 2026-12-05). The prior 4,598.512-second outer run plus the 7,200-second
nested maximum totals 11,798.512 seconds before setup/publication overhead; this
is compatible with that ceiling, not a guarantee about future runtimes. The prior
outer pass does not validate this changed tree. New complete local and hosted
validation remain required. A larger allowance is not a performance improvement.

Future candidate **Evidence Verification Performance and Dependency Precision**
retains the measured repeated source-record validation concern. It requires separate
authorization, fresh verification and a reviewed historical runtime strategy;
`repository/cards.py` and production verification are not optimized here.
F-005–F-008 remain with the separately proposed Market Intelligence Integrity V1.
This monitor rejects incompatible dimensions, preserves actual reference dates and
avoids the affected legacy analytics paths. F-007 remains explicit: retrieval time
does not establish knowledge availability or look-ahead-safe backtests. The
malformed-Unicode recognizer robustness finding remains independently open.

## Targeted storage-integrity review

The PR #268 reviewed checkpoint is `348e86cb2a65d980f72db4b6b25ce88f219d904c`,
tree `974edfb9356619a8850d29aae011f6cd6d38defd`. Native original synthetic
reproductions confirmed valid-record filename substitution and publication of
an invalid recovery head before restore refused. Reads now require the requested
ID (which selects the filename) to equal the verified internal record ID.
Restore shares the unchanged operational-state validation expressions with
`state()` and validates installed references **before** atomic head publication.
The final post-publication read remains. Failed semantic validation can leave
verified unreferenced immutable records, but no active head; a valid restore can
retry using those records. Existing populated-store refusal and atomic writes
are unchanged.

This correction changes the source-bound watchlist implementation identity;
the reviewed identity was
`sha256:9817d64ef14fdc84260741ec38a1eebf146a1299c4ab2b7d9598d18cd1a728de`.
The corrected identity is
`sha256:69af179db28ed7591595097bd552e360bbf451310d4839ccda6c285fe4384030`.
Recovery envelopes remain bound to their exact implementation: old envelopes
are not silently relabeled or accepted by the revised runtime. Reproduce old
reports/exports using the exact reviewed Git runtime, its original fixtures and
recorded Python/dependency environment. No cross-release migration is implied.
The new finite test-only successor ledger records both source identities and
exact reversible deltas; every historical ledger and all six predecessor
production bindings remain unchanged. It grants no runtime verification or
source-use exception. The accepted fixed 7,200-second isolated validation
policy, all existing tests/assertions and publication/readback gates remain.
