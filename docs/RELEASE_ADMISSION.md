# Scryfall identity admission on authored fixtures

The [admission adapter](../src/release_intelligence/admission.py) publishes
typed Cards and Printings into a dedicated disposable catalog. It accepts
only an independently authorized project fixture and a live, matching
OwnerGate grant. The [companion](RELEASE_COMPANION.md) remains counts-only.
The MTGJSON importer, grant, snapshot profile and published data are unchanged.
No live Scryfall grant, acquisition, provider data, default catalog change,
Oracle interpretation, gameplay or export is authorized.

## Reproduce

On a stable Linux checkout with the project dependencies, run

```sh
PYTHONPATH=.:src:tests python -B -m unittest -v test_release_admission
```

The [test host](../tests/test_release_admission.py) uses fictional inputs,
a temporary signing key and the existing simulated authenticator. All three
stores are disposable and separate. No real credentials, network or installed
Owner account are needed. Editing inventoried files during the run invalidates
the processor identity.

## What each authority covers

1. A trusted test custodian establishes project authorship. The exact
   `fixture_profile` includes provider, date, full SHA-256, byte length,
   installed processor, validity, operations, fields and retention. The
   custodian signs `review_message(profile)` with its separate Ed25519 key.
   The custody directory contains the digest-named original and
   `permit.json` with `profile` and the hex `signature`. The host supplies
   the independently retained public key and `identity(profile)`. A changed,
   revoked, expired or mismatched profile stops use. The host must protect
   custody and revocation state against rollback.
2. `plan` requires live, owner-only TemporaryDirectory objects outside Git
   for custody and a fresh output root. It authenticates the permit before
   reading the payload and verifies its complete digest. Both passes use
   the same immutable bytes. A V2 study permit cannot grant derivative use.
   The test host is trusted for authorship and reads the fixture in process.
   This path has no live source selector or companion command.
3. The host submits the complete `schedule.scope` to the existing
   [OwnerGate](RESEARCH_OWNER.md). Its standing sequence envelope binds
   `scryfall-identity-isolated-v1`, the source, issuer, fields, processor,
   destination, empty initial state, expiry, census, exact ordered manifest
   pins and quotas. Each read and write recompiles that scope and verifies
   the active grant and independent head. A different authenticated display
   cannot change the executable cohort.

## Mapping and limits

The adapter applies the complete population census and
[identity crosswalk](../src/release_intelligence/companion_scryfall.py)
before packing. Later duplicate IDs, cross-kind collisions, inconsistent
siblings and normalized name or printing-slot conflicts can hold earlier
groups. Unlinked rows cannot become Cards. The complete ordered face list
travels with its Card. Each catalog ID uses `card.scryfall.` plus the
Oracle ID or `printing.scryfall.` plus the Printing ID. The [mapping](../src/release_intelligence/admission_snapshot.py)
preserves name, layout, ordered face names, parent, set code, collector
number and language. Game and normalized name have explicit transforms.
Every assertion references its field, supporting printing IDs, release and
input digest. Confidence 1 describes exact fixture correspondence.

The maximum fixture size is 8 MiB and the census limit is 50,000 rows.
The host selects 1–25 Printings per child. A larger group is held whole.
The sequence has at most eight children and one grant per destination.
For 201 single-Printing groups at size 25, planning selects 200 and reports
one deferred. This is a planning check. The native two-child readback
exercise publishes three Cards and four Printings. There is no continuation,
caller offset, replacement, cross-release merge or import into an existing
catalog. A fresh destination starts a separate catalog. The existing snapshot
inventory and size bounds also apply.

## Commit, verify and recover

Use `commit` with the exact next manifest ID and the independently retained
parent, initially None. Under the destination lock the adapter rebuilds all
prior generations' expected mappings, checks their inventory and reads the
typed records. The new child goes through the native review package,
promotion, typed projection and repository transaction. Before rename,
the host syncs and verifies staged bytes, assertion correspondence and
the native query. After rename it syncs the parent and verifies the chain
again. Each receipt binds the previous head, grant digest, scope, manifest
and file inventory. OwnerGate's durable compare-and-set selects the new
cumulative head and spends one child together.

Keep each returned head and the latest OwnerGate checkpoint independently.
After restarting the gate within the same temporary directory lifetimes,
use `reopen` with the original settings, grant and expected head. Use
`view` for the verified cumulative query. `rollback_to` selects an ancestor
for that read only. Expiry or revocation stops future operations. It cannot
recall a detached result already read.

If interrupted, establish the actual OwnerGate checkpoint and head first.
Never adopt an orphan or infer a trusted pin from its receipt. With an
unchanged pin, inspect the pending output and explicitly submit the same
child with `resume=True`. Recovery preserves the interrupted directory
and publishes afresh. A second unresolved interruption at that child,
a lost committed generation or an uncertain authority checkpoint requires
independent recovery. No automatic retry, deletion or quota refund occurs.
The laboratory assumes a trusted single-writer host and clock. It does
not establish live permission, operational key custody, persistence beyond
the temporary capabilities or production throughput.

The reviewed scope binds both custody and publication roots by absolute
location, filesystem device and inode. Replacing a revoked store with a
copy of an earlier permit at another location cannot resume the grant.
The host must still protect the original roots against unauthorized
rollback. A restored copy cannot authenticate its own history.
