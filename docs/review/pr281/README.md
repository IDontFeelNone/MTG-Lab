# PR 281 independent review kit

This directory travels with the draft. Use the **exact head** in the [PR](https://github.com/IDontFeelNone/MTG-Lab/pull/281) and its Actions tab for final gate results and current Git identities. No access to an earlier engineering workspace, production secret, protected source or private catalog is needed.

## Checkpoints

| Purpose | Commit | Tree |
|---|---|---|
| Canonical rollback | `864835389b1c07621098e57913e5e2b9485c787d` | `9533ecfc80f3501af5401fda5e6f3b0a222dd70a` |
| First integration | `4fd5338524ba0c1514dfe77f75ef10b2efd20d6e` | `783a217076a84abc08f22a0ea0fe2ee828b1a2e0` |
| Paid producer | `3800f4416dbb33a411696187c8303a5c2bfa1c4a` | `5f9c2e3d909e11c259ea8804dbc6247bde42bac7` |
| First reviewed draft | `6d6b74a2a4bd515d7714bf2735377c1faa3b535f` | `39e159543a3a117eef337e214bc38726c9589ef8` |
| PM correction freeze | `5dbc6d4a7ced5490cf6b7ec1544882e66eea1d39` | `2f35d5d6693815d95dfc52d7756c01b60f76da52` |
| Correction reference seal | `2273e336363170a1a7ea158d2bf6205b8c655be5` | `e93ff294e96ef96a5da26eff78d679d5f5d482ab` |

The corrected route adapter uses `historical-route-panel-v2` with file SHA-256 `f1cb651ef0fcfe43fe8b5f99d5f34e5c310abbbf610e825c29343fcbebf45262`. The local cohort implementation was `sha256:8a3e0ab67109bd930be2aa345abda9fa57ecd195603522fbea93f806dc063cf5`. This includes installed dependency versions. Recompute it locally. Never carry a grant across an environment change. The unchanged historical land adapter is `sha256:a6e52e9f9e45491972f859cf1dcfac378203645330879a9e92abd7aaca6b99c3`. V3 stays at `sha256:3576d023e26d878ffecb3b1a0c05aa408211f8754538eefb1da01e178c3ca765`. Preserve the exact first-draft ledger. The test-only addition check separately pins the three revised modules.

## Reproduce from a full clone

Use an isolated, clean Linux checkout and Python 3.12 with project requirements, native Git and libseccomp. Use owner-only short temporary paths outside Git. Start with a fresh scratch directory. Substitute the reviewed full SHA in the first command. Recovery uses the public Git history as the delivery mechanism. A bundle may have a different pack checksum while representing the same exact commits and trees.

```sh
set -eu
reviewed=REPLACE_WITH_REVIEWED_HEAD
base=864835389b1c07621098e57913e5e2b9485c787d
umask 077
scratch=$(mktemp -d /tmp/r281.XXXXXXXX)
git fetch origin refs/pull/281/head
test "$(git rev-parse FETCH_HEAD)" = "$reviewed"
git checkout --detach "$reviewed"
test -z "$(git status --porcelain)"
git diff --exit-code 5dbc6d4a7ced5490cf6b7ec1544882e66eea1d39 HEAD -- src tests requirements.txt
git bundle create "$scratch/research.bundle" HEAD "^$base"
git bundle verify "$scratch/research.bundle"
git init -q "$scratch/restore"
git -C "$scratch/restore" fetch -q "$PWD" "$base"
git -C "$scratch/restore" fetch -q "$scratch/research.bundle" HEAD
git -C "$scratch/restore" checkout -q --detach FETCH_HEAD
test "$(git -C "$scratch/restore" rev-parse HEAD)" = "$reviewed"
git -C "$scratch/restore" fsck --full --no-dangling
git log -1 --format='%H %T'
export PYTHONPATH=.:src:tests PYTHONDONTWRITEBYTECODE=1 TMPDIR="$scratch"
kit="$PWD/docs/review/pr281"
(cd "$kit" && sha256sum --check SEAL)
git worktree add --detach "$scratch/old" 6d6b74a2a4bd515d7714bf2735377c1faa3b535f
(cd "$scratch/old" && python "$kit/before.py")
python "$kit/replay.py"
python "$kit/challenge.py" panels uneven large
python -m unittest -v test_research_relevance test_research_continuation
```

Check every printed counter. An assertion or nonzero exit fails the challenge. `before.py` is a diagnostic, with its expected discrepancies described below. The old checkout can also be used to reproduce its original 4,633 identities. Restore the base in a separate detached checkout with its original dependency list for earlier replay. Never apply old snapshots to a new approval. Discarding an unmerged branch has no operational rollback step.

## Independent references and disagreements

- The initial independent agent sealed [the mathematical oracle](original/oracle.py) and [expected values](original/expected.json) before evaluating the first integration. The original [manifest](original/SHA256SUMS) hashes to `5099496ba7a0b3754b6d55e9d39d972b6b4d1eadb0857980d31b3c9dde336a78`. Only disposable canary labels were removed from the [public challenge description](original/challenge-public.md). Its original digest cannot be reconstructed from that redaction. Both computational files verify byte for byte. The reference produces 5,056 first hits, 685 each and 106 joint. Four ten-history controls matched under renaming and changed resources. At budgets 45, 46 and 47, the late joint witness respectively remains absent, survives partial coverage, then has complete coverage. A separate independent three-lot permutation oracle checks 384 histories over 128 families.
- The original review found paid variable production unavailable at the targeted endpoint. The corrected [Orchard](orchard/expected.md) panel has original input and expectation seal `ed02c9231d07179e3ec8c442ea1daf9dfe76cd210ae6a356d006dcadbd3a2644`. The second designer worked on the separate option layer. All 12 checks passed including 11 paired projections and a refusal. The adapter supplies default opponent life. The probe checks the independent life premise through the lower procedure. Its removed-target control tests eligibility only. Earlier harness errors included a self-restricted fixture, a missing child-process guard and syntax/import errors. These are distinct from the paid-production defect.
- On the reviewed draft the unknown palette yielded NEED_PALETTE despite 32 zero results. Eight one-group commits produced 16 entities. A second same-root grant refused. Fresh roots repeated the first eight of nine or first 200 of 201. The revised permanent tests use all 32 possible palettes with and without the C restriction. A generic unit accepts colored mana. Known target or window vetoes close the conjunction. Responses cannot make an empty funding set actionable. A missing relevant response still preserves the independently known pass. An unavailable upstream payment precludes an unknown amount. With payment possible that same amount remains unresolved.
- [Independent reference](reference.py), [intent](intent.md) and [sealed results](expected.json) were committed after the computational freeze and before the fresh evaluator. This correction used a separate standard-library derivation by the implementing engineer. It is independent of the evaluated algorithm, without a separate human or third-party attestation. First execution matched all 189 paths across 12 mixed panels plus 27 three-valued obstacle cases. The uneven cohort case progressed from 8/15 to 16/29 to 18/33 Cards/Printings over three signed grants and 18 children, excluding one conflicted group. Full recomputation, rollback, old-head rejection, missing and permuted links and wrong destination were challenged. See [the grant contract](../../RESEARCH_COHORTS.md) for activation, durability and capacity limits.

- The large case completed against native synthetic admission on the frozen code. Eight children wrote 200 Cards and 200 Printings in 196.267 seconds. After independent authorization the ninth reached 201 of each at 320.511 cumulative seconds including reopen and readback. Directory entries grew from 1,778 to 1,808. All pins differed. A read-only rollback recovered 25 Cards and 25 Printings without restoring quota, and a stale write failed. These times describe one local run through each readback, excluding final adverse controls. The two full synthetic challenges are separately runnable here to avoid adding several minutes to each regression suite. The small boundary and 201-group planning controls run in both gates.

## Acceptance ledger

| Requirement | Disposition | Evidence and limits |
|---|---|---|
| 1 Baseline and recovery | Verified | Pinned trees and recovery commands above. Architecture v13 and Accepted Decision 017 preserved. |
| 2 Integrated objectives | Verified within isolated scope | [Guide](../../PRIVATE_RESEARCH_V1.md) and versioned native paths. |
| 3 Independent challenges | Partial | Sealed algorithmic results above. No fresh human source or legal verification. |
| 4 Owner | Partial | Maintained verification and disposable tests, including invalid assertions. Actual iPhone and trusted production bootstrap blocked. |
| 5 Scalable admission | Verified on fixtures | Authenticated append across grant boundaries. Source, expiry, spend, interference and restart controls. Live admission blocked. |
| 6 Source authority | Partial | [Scoped decisions](../../RESEARCH_SCOPE.md). Provider terms and rights for protected material remain unresolved. No new acquisition. |
| 7 Rules procedures | Partial | Original structural fixtures, five bounded historical contributions. No new CR acceptance. |
| 8 Card evidence | Partial | Six groups and nine historical readings. No current Oracle verification. |
| 9 Owner question | Verified conditionally | [Land comparison](../../RESEARCH_LANDS.md). Payment, pass, response and resolution separately tested. |
| 10 Native procedure | Verified on authored premises | Atomic costs, later rechecks and replay. Real gameplay blocked. |
| 11 Additional interactions | Partial | City, Citadel, Tower and Coffers conditional challenges. Further subjects need approved evidence and independent interpretation. |
| 12 Whole-family | Verified in declared graph | Reproducible mathematical oracle, full comparisons, partial positives and replay. |
| 13 Privacy | Partial | Synthetic process and syscall controls. Real operator custody, external processors and remote deletion unverified. |
| 14 Population measurements | Verified on fixtures | See measured populations, limits and reversal controls. No population-wide claims. |
| 15 Validation | Check head-specific evidence | Require both fresh V3 gates for this exact revision. Refer to the draft and Actions for final results. |
| 16 Operating boundaries | Preserved | No operating release, credentials, pilot, source authority or gameplay changes. |
| 17 Delivery | Pending PM review | Single sanitized draft. No merge authority. |

The earlier fixture permissions failure and interrupted gate are historical failures. The [first reviewed successful validation](https://github.com/IDontFeelNone/MTG-Lab/actions/runs/50616008810) applies only to that earlier tree. PM-281-001 and PM-281-002 failed there. PM-281-003 concerned access to a workspace-only package. This kit requires no private paths. Its results cannot establish independent PM acceptance. Any Owner merge requires fresh verification of the actual canonical push.
