# PR 283 corrective review

Engineering disposition **PARTIAL**. The reviewed implementation remains
recoverable at `5f3a7e7a31da896ee04e34069b7c4eccdb39ec8c`, tree
`5d042794dd512b6476b80a44b01370cd2526a7be`. The original [review and
blind accounting](../README.md) apply to that version. The correction
builds on the same accepted main `ca8f54b910ae17f098d865977b7ead803bbc6a53`.
Architecture v13 remains ACTIVE APPROVED and Decision 017 remains Accepted.

## Independent replay

From a fresh Linux checkout with Python 3.12, project dependencies, Git
and libseccomp, fetch the draft head and retain its history. Run from the
root. Only project material is exercised. No operator setup is required.

```sh
export PYTHONPATH=.:src:tests PYTHONDONTWRITEBYTECODE=1
kit="$PWD/docs/review/release/correction"
git log -1 --format='%H %T %P'
git diff --exit-code e21ff96b HEAD -- src
git diff --name-status 5f3a7e7a HEAD
python -c 'from release_intelligence.population import LOADED; print(LOADED)'
python "$kit/probe.py" | diff - "$kit/after.txt"
python "$kit/scale.py" 5000
python "$kit/scale.py" 20000
python "$kit/feedback.py"
python -m release_intelligence retained
python -m release_intelligence feedback
python -m unittest -v test_release_binding test_release_revision test_release_corrections \
    test_release_extraction test_release_admission test_release_setup \
    test_release_fix_dependencies test_release_fix_blind test_release_fix_groups
python -c 'from test_release_fix_blind import score; print(score())'
old=$(mktemp -d)
git worktree add --detach "$old" 5f3a7e7a
(cd "$old" && python "$kit/probe.py") | diff - "$kit/before.txt"
(cd "$old" && python "$kit/feedback.py")
git worktree remove "$old"
```

Use a separate detached checkout of the exact commit for rollback. Never
roll back authority, quota or private inputs by checking out code. A new
processor requires a current binding. For recovery, fetch the exact head
named in the PR report, verify its tree, use `git fsck --full` and recheck
the inventory in [the preservation guard](../../../../tests/release_preservation.py).
It separately retains the prior hashes. The predecessor's implementation
was `sha256:b97ca19e094803fc88d4eef05ff5337c2fdac12ad8c9cad649914029336f10d0`.
The reviewed source freeze `e21ff96b16e8e6ba3d965f43ce2e506cffb54763` has
identity `sha256:93cc6ecbd8e7dc27e4bf0e6644912541d983b88f3fd4fad3a82badc7373ea5ed`.

## Findings

* **001 VERIFIED in engineering.** The old search selected a set of names
  before observing token status. A fresh [probe](probe.py) reproduced
  successful, complete, verified and replayable routes in all nine named
  copy cases for 111, 111.4 and 111.7. 704.5d already blocked them through
  the broad 704 dependency. Both generic sacrifice costs omitted 111.
  [Before](before.txt) and [after](after.txt) now show all twelve blocked.
  The four booleans are joint success, completeness, witness verification
  and replay. Ordinary copies still work. Review now covers each instance,
  cost, predicate, token multiplier, generated procedure, checkpoint and
  query. Search and verification share this selection boundary.
* **002 VERIFIED in engineering.** All four malformed lines previously
  granted opening actions. The basic subtype control already abstained.
  All five now abstain. Ordinary artifacts still activate. See the
  [characteristic and sibling contract](../../../RELEASE_EXTRACTION.md).
  Reversing a group cannot elect a favorable printing.
* **003 VERIFIED for engineering capacity.** 3,501 supplied subjects
  previously refused. 5,000 now yield 5,110 with retained projections.
  Provider revisions use an isolated population to avoid double counting.
  Each release undergoes fresh extraction. Within a pass bounded tables
  share identical shapes. Revisions selectively reuse unchanged compilation.
  Sorted blocks bound serialization. The complete working index remains
  linear. No board or search ceiling changed. Interrupted iterators leave
  the old population intact.
* **004 PARTIAL.** The [retained demonstration](../../../RELEASE_INTELLIGENCE.md)
  joins the six historical land groups and the pinned Sol Ring tap fragment,
  translates nine historical abilities plus one observed fragment and
  discovers the activation, expense and response without using names for
  behavior. Eight edges suffice for a one-unit additional expense. Seven
  did not suffice in the initial control because the response requires
  two further passes before resolution. A two-unit expense competes even
  at eight. This is cooperative conditional analysis with life deltas only
  in place of damage modifiers. No currently verified interpretation follows.
  The separate provider path connects the checked private reader, printing
  consensus, extraction, population, opportunity search, independent edge
  reconstruction and replay. Both sacrifice phrasings normalize upstream.
  The final two lines of the probe intentionally call the older intermediate
  language directly. Its boundary did not change.
* **005 PARTIAL.** The [guided installation](../../../RELEASE_SETUP.md)
  covers empty account preparation, current controls, isolated verification,
  no-clobber installation, revocation and recovery. Setup choices 12–14
  also run recognition, two-release reassessment and rules impact. Three
  selections from an empty supported account to first study, plus independent
  handoff. Routine study takes one, updated installation and study two,
  recovery one, local stop one plus confirmation. An OS, Python installation,
  Linux isolation, independent basis and trusted delivery are additional
  prerequisites. No clean-device or iPhone installation was demonstrated.
  Chromium mobile emulation exercised all eleven public reference choices
  offline without page requests. It cannot run the private workflow.

## Measurements and independent challenges

The [5,000](5000.json) and [20,000](20000.json) runs use authored groups,
one additional Printing, controlled disagreement, removal, correction, new
identity and family withdrawal. Both recompiled two changed or new premises
and zero on restoration. Reversed fresh rebuilds matched exactly and
independently verified the payment witness. Times include fixture encoding,
identity reconciliation and assessment. Peak RSS includes the fixture,
several populations and replay. Selective compilation saves work, but
fresh checks can make a revision slower than a clean rebuild. These are
capacity measurements, not an actual provider census.

The [feedback panel](feedback.py) compares [original](feedback-before.json)
and [corrected](feedback-after.json) behavior on 17 authored groups.
Previously two valid and two invalid shapes passed. Eleven additional
valid shapes now work, covering three conversions and two each of recursion,
death, creation and life. Both invalid classifications are gone. Two
material scope gaps and two malformed types remain withheld. A sacrifice
now supplies two mana while the death draws a card and the victim returns.
Removing either the victim or the observer blocks the joint objective.
Withholding and restoring the conversion family regains the predicted
one subject without an edit to the observations. These are engineering
controls, zero additional current-source Cards. The existing 182 revisions,
178 removed tap opportunities and two enabled joint objectives remain
separate. The original blind panel and all its exclusions remain intact.

The independent post-freeze dependency seal is `3aef2109`. All four tests
passed on first execution, including the ten versus eleven edge Clue
boundary. The [single row holdout](blind-first.json) sealed at `1ee71574`
has 14 TP, 14 TN, 0 FP and 0 FN. All 14 withheld cases remain counted
(4 partial and 10 unsupported). Emission precision and recall for that
bounded task are 100%, coverage 50%. No parameter, operation or identity
disagreements in 28 cases and 56 separate ablations. Seven of the 14
display labels were absent from the conditional roster. Observations are
authored variants, so this is not blind accuracy on current provider text.

Pre-freeze review found and corrected loss-ending draw recommendations,
silent release of prior withdrawals, incomplete static counter/life and
untap review leads and a stale-copy custody substitution. The two-release
test initially exposed an incorrect dispatch to the inventory-only path.
Its original expected movement counts passed after the routing repair.
Concurrent source edits triggered the intended restart refusal during
development. An incomplete scratch checkout omitted requirements.txt and
failed the installation guard. Only stable complete inputs were accepted.

## Objectives and remaining dependencies

| Requirement | Disposition | Measurement or remaining dependency |
|---|---|---|
| Standing research and official release | BLOCKED for live input | 0/1. V2 standing operation preserved, no per-rule gate. Proxy refused official rules and Scryfall bulk and terms headers on 2026-12-25. This establishes an access limitation only. |
| Conditionals and families | VERIFIED | 678 named, 991 projected operations, 56 multi-subject families of 91. Targets 500 and 50. No inflation for aliases or new test names. |
| Functional and interaction ledger | VERIFIED within original scope | 200 indexed checks and 157 named questions against 200 and 150. Engineering review does not establish independent human acceptance of each rule. |
| Current semantic acceptance | BLOCKED | 0/100 new Cards and zero new abilities. Applicable release, whole subject and independent current meaning remain outstanding. |
| Actual applicability | PARTIAL | 399 public Card identities and 928 Printings, 325 price vectors. Gap 4,601 to 5,000. No actual provider corpus counted. |
| Private admission | PARTIAL engineering, BLOCKED live | [Provider transaction](../../../RELEASE_ADMISSION.md) exercised two children, three authored Cards and four Printings. 201-group planning selected 200, deferred one. No live grant or publication. |
| Automatic recognition and reassessment | VERIFIED in tested domain | Bounded whole-group extraction and incremental equivalence. Unsupported inputs abstain. |
| Owner operation | PARTIAL | Linux menu exercised with disposable credentials and storage. Physical installation and independent issuer delivery remain outstanding. |
| Validation and recovery | Head-specific | See the draft PR report and linked Actions job for final checkout, exact inventory, skips, runtime and matching publication and readback. |

The six axes remain separate. **Availability** includes nine retained
observations. **Structure** retains 104 references across 16 historical
projections. **Semantics** includes six historical land groups with limited
accepted readings. **Computation** includes the counts above and new
conditional extraction. **Execution** remains analytical with no gameplay
activation. **Independent review** adds the panels above without adding
test permutations to the original interaction denominator. No official
complete structural denominator or global percentage is known.

The current study profile specifically requires the private offline host.
This is an implementation and assurance choice, not a general legal
requirement. Independent review must establish the exact acquisition,
retention, transient whole-input study and aggregate-output basis.
Authentication, independent checkpoints and confidentiality still matter.
An eligible host and source basis do not by themselves supply an adapter
for real Scryfall grants. The existing OwnerGate accepts only project
fixtures. Live durable Scryfall grants, cross-grant continuation for this
provider and a physical mobile client remain unimplemented. No change to
MTGJSON, production authority, market operations or spending.

### Independent whole-group challenge

Seal `2fbdf240` contains 48 rows across 16 previously unused labels. The
eight negative groups use disagreements in otherwise valid structures,
including secondary-field contradictions. The other eight agree. All
sixteen decisions and resulting descriptors were stable in both input
directions and after rotating the labels across group boundaries. First
run 8 TP, 8 TN, 0 FP, 0 FN and eight withheld groups, precision and recall
100%, coverage 50%. The 64 decisions across permutations count as just
16 independent groups. This denominator is separate from single-row
extraction, the original controlled-language panel and source verification.
