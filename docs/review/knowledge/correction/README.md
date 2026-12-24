# PR 282 corrective review • PM V6

Use the [original ledger](../README.md) for the initial delivery. Its workflow
does not validate the correction. Verify the new head, merge, ordered parents,
workflow, per-suite outcomes, timing and publication identities in the updated
draft PR and its linked Actions job. A later Owner merge needs fresh main
validation. No merge, deployment or change in operational permissions here.

## Before and after

[The same probe](probe.py) ran [before](before.txt) and [after](after.txt).
Original Git head `fe692aff15574b5858b1e1329767cb618e37a6da`, tree
`011d07fb247c120d4542bfe23141eae9e02c08a1`. Revised computation froze at
`41a51430fbfa309ce0ad8e001d0a6996838f0eea`, tree
`8c78e0a5d7a0745e520970bf93185b7e9823b55f`.
The computational identity changed from
`sha256:bc8457d352c9ed815cf8ffdcfd45c43233089966ca3ba3b4290e8eab83f1fce8` to
`sha256:0f5621bcfcc3d746065cf5d4e65304ce07800d1fdc68df8a5514e9b7dc8749cc`.
The new installation-specific local study pin in the engineering environment
was `sha256:8ccb3bbc6a7d3022e7dcc0247a2fa2a7b5db4ebb625d1031f63fb855193dcda6`.
Never transfer authorizations between installations.

### PM-282-001

Sacrifice the tapped Myr to Yawgmoth, select Young Wolf with a positive
counter and one marked damage, pass twice and resolve. Both searches are
complete within seven edges. Previously the net counter value erased the
positive counter before the death check. Undying triggered and returned the
Wolf. Now the one positive and one negative counter still exist in the death
snapshot. Damage is lethal and cancellation shares the death batch. No
return trigger exists. Life paid and the card drawn remain committed.
With zero damage the Wolf survives cancellation and qualifies at a later
sacrifice. A later batch caused by loss of a toughness bonus also sees the
settled balance.

The transaction stores the opposing pairs by incarnation alongside the net.
Both stocks have independent limits. The permanent differential uses two
ordinary nonnegative counts, two return conditions, both insertion orders,
four values per count and six damage levels (384 cases). Witness substitution
and replay, survivor, cascade and bound controls are in
[test_knowledge_corrections](../../../../tests/test_knowledge_corrections.py).

### PM-282-002

Direct label edits used to propagate only to enclosing selectors. The new
comparison includes descendants of each direct edit, without spreading a
single leaf across siblings. The full index still traces cross-references.
The old numeric summary counted candidate families but projected only
retained anchors onto Cards. The new summary counts distinct named Cards
in each corresponding population. Reachable totals include generated
abilities, using the same closure as the discovery guard.

| Edited label | Fixed production blocked before → after | Candidate families | Direct Cards before → after | Reachable now |
|---|---|---:|---:|---:|
| 605 | no → yes | 14 | 80 → 80 | 81 |
| 605.1 | no → yes | 14 | 80 → 80 | 81 |
| 605.3 | no → yes | 9 | 72 → 72 | 73 |
| 405.6 | no → yes | 32 | 72 → 106 | 106 |
| 605.3b | yes → yes | 9 | 72 → 72 | 73 |
| 121.1 | no → no | 4 | 0 → 9 | 9 |

These results use the authored partial edition in the probe. Missing selectors
stay unresolved independently of changed selectors. The nine draw projections
are Mind Stone, Hedron Archive, Dreamstone Hedron, Elvish Visionary, Wall of
Omens, Baleful Strix, Midnight Reaper, Yawgmoth and Jayemdae Tome.

## Acceptance ledger

| Requirement | Disposition and independent check |
|---|---|
| Same-batch death, survivor, subsequent batches, mirrored persist | VERIFIED under the projected procedures in CounterCheckpoint. |
| Structural invalidation, sibling separation, distinct Card counts, generated dependencies | VERIFIED in DependencyClosure, including the aggregate-only isolated child. |
| Preservation of the original scope | VERIFIED by original PINS, separate corrected hashes, original and corrected replay. The [37 prior questions](comparison.txt) retain their conclusions. New identities require new reports. |
| Governance | VERIFIED [internal decision and integrity controls](../../../KNOWLEDGE_INTAKE.md#who-makes-the-decision). Access, whole-payload processing, retention, external transmission, semantics, admission and execution remain separate. |
| Conditional Card knowledge and interaction discovery | VERIFIED at the original bounded engineering scope. PARTIAL for complete Cards. No new qualified human semantic or current-source review. |
| Official source processing, live private admission, external transmission and real gameplay | BLOCKED outside these tests. No private inputs, new permissions, market changes or credential changes. Original limitations and earlier failures remain in the original ledger. |
| Independent challenge | See the sealed design and adjudication below. |
| Full V3 and release checks | Require the exact corrected head and tested tree in the PR evidence. Check both suites, skips and reasons, ordered identity and partition, writer, publication, readback and shared 7,200 s budget. The actual PR must be refused for operational release. A controlled main-push replay tests compatibility only. |

## Challenge record

An independent native designer used the public interface notes, contract and
original roster. The designer shared the model and filesystem but did not
read the corrective implementation, see its test outputs or run the panel
before the [challenge](../../../../tests/test_knowledge_correction_blind.py)
was committed at `0e9b38269e4e90e06240c09f60551124addc9653`.
[First corrected run](blind-first.txt) passed all 45 subcases without changes.
Four six-object orderings and 14 single-object controls test both kinds of
return, excess stocks, observers and later batches. Eighteen selector sets
and nine two-edition comparisons test ancestry and distinct populations.
[Retrospective original run](blind-original.txt) had 19 failed subcases
and nine errors due to absent new summary keys. The latter are interface
differences. This is independent engineering verification, without
qualified human review of official rules or current Card text.

[Initial development controls](development-first.txt) had two test defects.
A later sacrifice allowed three targeting choices. The settled positive
control now specifies the no-target route. The initial 405.6 count excluded
a producer already affected by its own stack dependency. Of 110 subjects,
only Fervor, Fires of Yavimaya, Parallel Lives and Anointed Procession lack
the implicated selectors. The independent roster calculation agrees on 106.
An exploratory low-budget search was incomplete. The before/after probe
uses the same sufficient budget on both heads and reports completeness.

## Reproduction and rollback

Use the tested PR head in a full clean Linux clone with the repository
dependencies, Python 3.12, Git and libseccomp. The [14 additions](additions.txt)
preserve 4,728 preceding identities in relative order, including all 4,639
from main. The ordered fingerprint for 4,742 is
`aa83b915da9354d78f6be608972f29bc8a3b779382a81815fef0d6c411766500`.
Inspect the exact workflow job for fresh execution results, not just discovery.
Keep sensitive inputs and grants outside these disposable checkouts.

```sh
set -eu
umask 077
kit="$PWD/docs/review/knowledge/correction"
base=7cc4e961b0cf61a277d557e99ea99faf4f3cd6c3
old=fe692aff15574b5858b1e1329767cb618e37a6da
head=$(git rev-parse HEAD)
scratch=$(mktemp -d /tmp/kc.XXXXXXXX)
export PYTHONPATH=.:src:tests PYTHONDONTWRITEBYTECODE=1 TMPDIR="$scratch"
git log -1 --format='%H %T'
git diff --exit-code 41a51430fbfa309ce0ad8e001d0a6996838f0eea HEAD -- src
git diff --exit-code 0e9b38269e4e90e06240c09f60551124addc9653 HEAD -- tests
git diff --name-status "$old" HEAD
(cd "$kit" && sha256sum -c SEAL && cd .. && sha256sum -c SEAL)
git worktree add --detach "$scratch/old" "$old"
(cd "$scratch/old" && python "$kit/probe.py" > "$scratch/before" && python -m unittest test_knowledge_continuity)
cmp "$kit/before.txt" "$scratch/before"
python "$kit/probe.py" > "$scratch/after"
cmp "$kit/after.txt" "$scratch/after"
python "$kit/../compare.py" > "$scratch/comparison"
cmp "$kit/comparison.txt" "$scratch/comparison"
python -m unittest -v test_knowledge_continuity test_knowledge_corrections test_knowledge_correction_blind
git bundle create "$scratch/implementation.bundle" HEAD "^$base"
git bundle verify "$scratch/implementation.bundle"
git init -q "$scratch/recovered"
git -C "$scratch/recovered" fetch -q "$PWD" "$base"
git -C "$scratch/recovered" fetch -q "$scratch/implementation.bundle" HEAD
git -C "$scratch/recovered" checkout -q --detach FETCH_HEAD
test "$(git -C "$scratch/recovered" rev-parse HEAD)" = "$head"
git -C "$scratch/recovered" fsck --full --no-dangling
```

For a clean rollback check out the accepted base in a separate detached
worktree. The reviewed original head is only a reproducer for the findings.
Keep historical evidence with the exact source that produced it. No private
state is included. Follow [V3](../../../VALIDATION_CAPACITY_V3.md) for the
two fresh gates. Require a separate canonical run after an Owner merge.
