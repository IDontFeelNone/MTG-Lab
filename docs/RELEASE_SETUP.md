# Set up private release study

Use the menu on an **independently controlled offline Linux account**. The
[standing V2 prerequisites](KNOWLEDGE_INTAKE.md#scope-and-operator-prerequisites)
apply. This checkout has no active authorization. Keep all originals, decisions,
controls and results on the approved host. Never send them to chat or a phone.

## Owner walkthrough

From the project root on the prepared Linux machine, start the menu with

```sh
PYTHONPATH=src python -B -m release_intelligence.setup
```

Each run handles one choice. Enter cancels. Repeat the command for the next
step. The menu needs no file paths, dates, keys, signature maintenance, checksums
or JSON. There is no server.

1. **Prepare** with choice 1. This checks worker isolation, creates private
   folders and reports the public processor identity for independent review.
2. **Wait for the trusted channel.** It must establish the applicable basis,
   bind this installation, stage the authorized material and confirm delivery.
   No release can be read on the strength of a menu selection.
3. **Install or renew** with 2 for rules or 3 for cards. The host selects the
   newest registered date, checks the decision and verifies the whole original
   in isolation. It moves the original into position without making a copy.
4. **Study** with 4 for rules or 5 for cards. Read the local counts. This
   separately rechecks authority, identity and parsing. Installation alone
   establishes neither a successful parse nor semantic acceptance.

For an equivalent release, repeat steps 2 through 4. The trusted channel
can reuse the existing signed operation when applicable. New or expired
scope, a changed processor or changed material conditions need a current
binding. For a routine study of the same release just use step 4. The
[companion](RELEASE_COMPANION.md) provides comparisons and further analyses.

| Need | Menu choices for rules / cards | Direct arguments for rules |
|---|---|---|
| Prepare either source | 1 | `prepare` |
| Install a release or a renewed decision | 2 / 3 | `install cr` |
| Study | 4 / 5 | `inspect cr` |
| Retry after interruption | 6 / 7 | `recover cr` |
| Stop local use | 8 / 9 then type `STOP` | `revoke cr` |
| Test Card actions | – / 12 | `recognize scryfall` |
| Reassess Card observations | – / 13 | `reassess scryfall` |
| Compare rules dependencies | 14 / – | `impact cr` |
| Check metadata without reading the original | 10 / 11 | `check cr` |

Append direct arguments to the command above. Replace `cr` with `scryfall`
for cards. Direct revocation takes effect without a prompt.

**Stop local use** immediately when authority or conditions are in doubt.
Notify the independent channel to revoke or reassess the underlying decision.
The local stop withdraws this account's checkpoint. It cannot revoke another
host, retract already delivered results or erase an original. A busy or failed
stop needs immediate intervention by the custodian. Never assume a failed stop
succeeded. A new independent checkpoint is required to resume.

**Recover** after an interrupted installation. It repeats full verification
against the current independent checkpoint. An old register cannot repair
a missing or changed checkpoint. If the check fails, leave the files alone.
Have the custodian reconcile the exact approved delivery, missing evidence,
unsafe permissions or conflicting originals and then repeat Recover. A
successful return is 0. Refusal returns 2 and withholds results.

## Handoff for the independent host operator

Use Python 3.12, project dependencies, libseccomp and a local Linux filesystem
supporting directory locks, directory fsync and `renameat2(RENAME_NOREPLACE)`.
The account database, offline host, clock, software, private storage and
independent checkpoint custody are trusted. Prepare creates the directories
with mode 0700 outside Git, under the system account home. It refuses unsafe
existing locations. Serialize all updates and studies. The setup writer takes an
exclusive advisory lock on that home. Coordinate other writers independently.

Provide the existing [V2 operation record](KNOWLEDGE_INTAKE.md#operation-record)
through the accountable channel. Its delivery process must provide owner-only
regular files (0400 or 0600, no links), flush the files and directories, and
retain issuer and current checkpoint separately from recoverable data. Use
`cr` or `scryfall` for SOURCE.

| Location under account home | Independent delivery |
|---|---|
| `.mtglab-checkpoints/SOURCE-issuer` | Existing trusted 32-byte verification key. No enrollment through setup. |
| `.mtglab-checkpoints/SOURCE` | Current independently reviewed exact register pin. Advance before installation. The old register then fails closed. |
| `.mtglab-inbox/SOURCE` | Signed V2 operation and release register in the exact reviewed bytes. Keep this folder and `.mtglab-approvals` on the same filesystem. |
| `.mtglab-inputs/SOURCE.pending` | The single eligible local original for the latest row. Omit when that exact original is already at its digest location. |

The operator must establish the original's identity, byte count, provenance,
lawful route, retention, permission for the move and full processing basis
before delivery. This includes incidental fields and local aggregates.
Setup cannot acquire data, create the first digest, sign a decision, grant
rights or replace issuer trust. It never derives a checkpoint from a register.
The channel can be Owner-controlled if independently authenticated. Its setup
and operation remain external work. No deployed channel is supplied here.

The installer reads the inbox register through the same V2 verifier and live
trust directory as ordinary study. It checks authorization before opening the
original, inside the isolated worker and again before publication. It refuses
a bad latest release without falling back. Each rename is atomic. The two
renames together are recoverable in order.

* Before the first rename both pending files remain available. A failure of
  the integrity check leaves the original in place.
* After the first rename the verified original is in its digest location.
  The pending register can still be installed. An existing destination is
  never overwritten.
* After the second rename the exact register is in `.mtglab-approvals/SOURCE`.
  Recover rechecks it in place. Interrupted directory sync or a lost delivery
  may require independent reconciliation. No automatic rollback occurs.

The emergency stop atomically moves the current checkpoint to
`.mtglab-checkpoints/SOURCE-stopped`. This holds only the latest withdrawal.
No command consumes this file to restore access. Keep trusted revocation
history independently. V2 observes a changed checkpoint at its next authority
check. It cannot detect wholesale rollback of the independent trust store or
compromise of the trusted account.

## Measured steps and limits

Run the authored fixture walkthrough on a stable checkout with

```sh
PYTHONPATH=.:src:tests python -B -m unittest -v test_release_setup
```

The tests call the actual menu or direct dispatcher. They count one invocation
per call and one console response per input. Command typing, elapsed human
time and independent work are excluded.

| Exercised path | Invocations | Console responses | Independent prerequisite |
|---|---:|---:|---|
| Empty account through first rules study | 3 | 3 | Initial determination and authenticated delivery between Prepare and Install |
| Equivalent rules release through study, direct | 2 | 0 | Updated inventory, checkpoint and original under unchanged signed scope |
| Routine study, direct | 1 | 0 | Still-current grant and original |
| Local emergency stop, menu | 1 | 2 | Notify the trusted channel separately |
| Interrupted card installation through recovery, after failure | 1 | 1 | Intact pinned delivery |
| Recovery after publication, direct | 1 | 0 | Current independently renewed scope |

The isolated workers, filesystem operations and Linux controls were exercised
on disposable storage. The account lookup, decisions, signatures, originals,
delivery channel and injected interruptions are test fixtures. No physical
iPhone, real account onboarding, live provider input, deployed issuer,
physical power loss or user timing was tested. The menu operates locally
on Linux. The phone reference remains a public guide only.
