# Isolated standing factual sequence V1

[Private factual admission](PRIVATE_FACTUAL_ADMISSION_V1.md) still produces one
immutable, bounded snapshot per child. This additive consumer gives a single
owner one authenticated review for an exact sequence of disjoint additions
from one release. Only original project-authored, limited-retention fixtures
and live disposable directory capabilities are accepted. Real admission,
Oracle, semantic and execution authority, external export and global catalog
activation remain blocked. No production credentials or private records are
needed for this Linux demonstration.

```sh
PYTHONPATH=src:tests python -m test_research_cohorts
PYTHONPATH=src:tests python -m unittest -v test_research_cohorts
```

Use an owner-only umask (077) before any import or assessment. The dedicated
fixture runner sets this before creating files and each test restores its
original mask. A nonprivate derivative is refused.

The runner constructs an original source, imports it, assesses its factual
derivative, authenticates once after simulated enrollment, publishes two
native generations, reopens the authority and independently queries each
cumulative view. It prints aggregate measurements only.

## Host contract

1. Call `private_research.cohorts.plan` with a live native assessment, its
   independently retained assessment ID, dedicated live TemporaryDirectory,
   integer expiry and batch size from 1 through 25 Printings. Prepare only
   after independently establishing source authority. The isolated host
   constructs the fixture and profile. Neither is client-selectable.
2. Review the entire returned `schedule.scope` through OwnerGate. The
   compiled sequence binds the exact release, source pin, native policy,
   factual paths and transforms, capabilities, base query, child manifest
   IDs, destination, quotas, implementation, expiry and stop conditions.
   The scope exposes eligibility totals, hold reasons and deferrals.
   The private assessment's eligibility files retain per-subject details.
3. Call `commit(schedule, gate, grant_id, expected_parent=pin,
   expected_manifest_id=manifest_id)`. The first pin is None. Retain
   every returned pin and the host checkpoint independently of the
   operator filesystem. Every child comes from the original reviewed
   schedule in order. Replays and out-of-order submissions refuse.
4. Use `view(schedule, gate, grant_id, expected_head=pin)` to recompute
   a detached factual projection. Use `.entity(id)`, `.printings(card_id)`
   and `.snapshot` for typed results and content identity. The optional
   `rollback_to` argument accepts an independently retained ancestor pin
   and changes only this read. Never roll back quota or host authority.
   A view confers no future read, write or admission capability.

The source census is capped at 50,000 rows for this path. Whole-release
native conflict and dependency checks run before packing. The successor
also quarantines cross-kind collisions and any update to a selected base
entity. A conflict holds the whole group including dependent Printings.
A grant covers at most eight children, hence at most 200 Printings, with
the stricter V1 limits per child. Group-preserving splits for the 2 MiB
manifest limit happen before approval. An individually oversized manifest
stops planning. The scheduler never retries a failed commit automatically.
Deferred groups require independent review of the next scope. Extending
an existing grant, writing across releases and replacing overlapping
facts are unsupported.

Each V1 manifest retains its exact initial canonical base. Its additional
cumulative pre-state is the independently checked parent pin, binding
all prior snapshots. The reader validates the selected base, native
admission chains, every content pin and uniqueness before returning
the union of Card and Printing entities. The implementation fingerprint
includes public Python source, schemas, requirements and relevant installed
package versions. Changes require renewed preparation and review.

## Durability, trust and recovery

Use one trusted Linux host, private local storage and a separate trusted
authorization store. The process and custody of its independent checkpoint
are trusted. Restoring or compromising both trust roots together is outside
this guarantee. Only the host may install capabilities or advance pins.
The application accepts no serialized approval.

An exclusive directory lock guards the operator transaction. The native
publisher rechecks live authority during staging. Durable publication of
a snapshot alone cannot extend the cumulative view. The final grant
compare-and-set consumes the child and selects the independently verified,
synced cumulative index together. If completion is uncertain, recover the
owner checkpoint independently and inspect its pin before any further
operation. Do not guess the pin from disk. Missing committed generations
require exact recovery from separately retained private copies.

On a verified unchanged pin with interrupted V1 output, inspect before
explicitly submitting the same pending child with `resume=True`. This
preserves the uncommitted output privately and freshly promotes the child.
A second interruption at the same recovery location requires offline
review. Reconstructing an assessment and host under the original live
isolated root is tested. Production host recovery and persistence beyond
the isolated capability lifetime remain unverified.

## Bounded comparison

In one local trial on 14 original Card groups and 28 Printings, V1 refused
one combined manifest. Two separately reviewed cohorts each exposed 7 Cards
and 14 Printings in their individual views. The successor used one standing
approval and exposed 7/14 then 14/28. V1 took 6.44 seconds and 36,596 KiB
peak process RSS. A successor run took 12.66 seconds and 54,568 KiB, including
simulated credential verification, host reopen and full cumulative readback
after each child. The two successor commits took 1.53 and 1.97 seconds.
Retained operator files totaled 3,123,826 bytes for V1 and 3,126,649 bytes
including the separate authority for the successor. Measurements exclude
common input storage and external pin custody. Repeated native verification
and cumulative reads dominate the incremental cost. These figures establish
a reduction in decision count and a larger verified view on synthetic data.
They do not estimate throughput or authority for a real release.

## Continuing after a full grant

Use the same isolated destination, independently retained owner checkpoint,
unchanged assessment, release, batch size and implementation. Keep the original
approval handles, absolute expiries and each final pin under trusted host
custody. In chronological order supply one triple per **completed** grant.
Only a new authenticated approval can spend a new child.

```python
# All eight authorized children are committed. The prior scope has deferrals.
links = previous_links + ((previous_grant, previous_head, previous_expiry),)
following = cohorts.plan(assessment, destination,
    expected_assessment_id=assessment_id, expires=next_expiry,
    batch_size=batch_size, predecessors=links, gate=gate)
# Use the existing independent owner review of following.scope.
head = cohorts.commit(following, gate, next_grant,
    expected_parent=previous_head,
    expected_manifest_id=following.scope['children'][0]['manifest_id'])
current = cohorts.view(following, gate, next_grant, expected_head=head)
earlier = cohorts.view(following, gate, next_grant, expected_head=head,
                       rollback_to=previous_head)
```

Reconstruct from pinned inputs on restart. The host recompiles the complete
prefix in deterministic whole-group order, checks every prior scope against
its authenticated decision, verifies child and snapshot identities, and
rechecks the predecessor chain before durable advancement. The new scope
displays the exact starting pin, history digest, grant and generation counts,
historical read boundary and new manifests. The first commit consumes the
parent exactly once. Competing approvals at the same boundary cannot fork
the committed sequence. Rollback selects a historical read within the current
authorization. It never changes the owner's durable high-water record.

Earlier grants must remain unexpired and unrevoked. A later expiry cannot
extend ancestral rights. A stale owner checkpoint, expired ancestor, revoked
credential, unresolved partial child or lost live root requires recovery or
independent review. A fresh destination represents a separate catalog and
starts from the beginning. No untrusted offset or caller-specified exclusion
list is accepted. Use the existing interruption procedure under the same
grant before attempting continuation. Never use an old implementation's
operator data as input to a revised grant.

### Limits

The limit is the first binding constraint. A 64-decision store permits at
most 512 children and 12,800 Printings by quota arithmetic alone. Rejections
and competing approvals consume decision slots. The actual private inventory
ceiling binds earlier. Each child requires room for 512 entries before
writing against the 16,384-entry root limit, including directory entries.
All per-child byte and snapshot limits and the 50,000-row census remain in
force. Receipts and immutable snapshots are retained. Never delete prior
evidence to reclaim capacity.

For the clean single-Printing fixture, a full 25-group child adds 222
entries including its snapshot directory and cumulative index. Two entries
are shared at the root. At 71 children, 15,764 entries leave enough reserve
for one more. At 72 children, 15,986 entries stop a 73rd child. This models
1,800 Printings at that packing. Other packings, larger records, collisions,
interrupted generations, expiry and storage conditions change the bound.
See [the review record](review/pr281/README.md) for observed scale.
