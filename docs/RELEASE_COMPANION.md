# Private release study for the Owner

Use this on the independently controlled **offline Linux host** described in
[Standing private study](KNOWLEDGE_INTAKE.md). Leave source files, controls,
logs and even the count reports there. Do not send them to a phone, chat,
hosted runner or AI service. This repository supplies no live authorization.

## Start here

For a new account, use the [installation wizard](RELEASE_SETUP.md) first.
It handles custody checks, permissions, processor identification, register
installation, content verification, recovery and a local stop. The command
chooser below remains available for already provisioned studies.

From the project root with Python 3.12, the project requirements and Linux
libseccomp installed, run

```sh
PYTHONPATH=src python -B -m release_intelligence.companion
```

Choose a number. Enter alone cancels. The program selects the most recent
date or pair from the current independently pinned register for that source.
There is no configuration file, download URL, upload, date entry, account
selector, approval switch or per-rule prompt.

| Choice | Direct arguments | What happens |
|---|---|---|
| 1 | `setup` | Start the isolated worker, check installed software identity and display that public identity for review. No private controls or source needed. |
| 2, 3 | `check cr`, `check scryfall` | Check current controls, worker startup, file custody and size. Leave the contents unread. |
| 4, 5 | `inspect cr`, `inspect scryfall` | Verify and process the latest complete eligible release. Return private structural or population counts. |
| 6, 7 | `compare cr`, `compare scryfall` | Study the two most recent registered releases in order. Return previous, current and impact counts. |
| 8 | `crosswalk scryfall` | Check whole Card, face and Printing identity candidates on the latest release. Return private counts only. |
| 9 | `recognize scryfall` | Require an eligible complete mixed observation study, screen every printing and run a neutral opening-cost probe. Return counts and whole-group sizing. |
| 10 | `impact cr` | Compare two eligible rule indices for review impact on all current conditional projections. |
| 11 | `reassess scryfall` | Recheck two complete registered inputs and compare mechanically eligible groups by stable ID. |

For one direct command, append the arguments in the table, for example

```sh
PYTHONPATH=src python -B -m release_intelligence.companion compare cr
```

**iPhone reference.** Run the following on a public software checkout to
generate a standalone guide. Only the guide contains public instructions.
Open it in a browser with local HTML support and tap a task to reveal the
command. No script, remote assets, host connection, status sync or passkey
is involved. It cannot operate a Linux machine, authenticate the Owner or
show private results. An offline Chromium touch check at 390 × 844 opened and closed all eleven
choices with no page requests or horizontal overflow. No physical iPhone
or private deployment was tested.

```sh
PYTHONPATH=src python -B -m release_intelligence.companion phone > release-guide.html
```

## What still needs the Owner

Count one direct invocation as one command. Using the menu adds one number
selection per command. The following counts apply **per source**.

* **Already provisioned host, first check and study** — three commands.
  Run `setup`, then `check` and then the desired study. A working processor
  and a successful metadata check alone establish no source rights.
* **First use without controls** — the same three commands plus independent
  setup work. After `setup`, resolve the following three prerequisites
  before `check`. These are decision and custody tasks, each potentially
  involving multiple actions. Their duration and click count are unknown.
  1. Establish the supported basis for the exact release, access route,
     original retention, entire mixed input, transient processing and local
     counts. Confirm the trusted offline host, account, clock and independent
     custody. For Scryfall this must include incidental fields.
  2. Use the existing accountable channel to bind the source, operation,
     installed processor and validity period. Maintain the independent issuer
     key and reviewed register checkpoint. Follow the
     [exact V2 file and register contract](KNOWLEDGE_INTAKE.md#operation-record).
     Never install test keys or construct replacement trust from a local file.
  3. Establish identity, byte length, provenance and unchanged conditions
     through an authorized route. Register the release and independently
     update its checkpoint. Keep the legitimate copy at the digest-named
     private location. The companion cannot make a first copy or calculate
     an initial digest to establish eligibility.
* **Routine study of a provisioned release** — one direct command. Each
  study performs its own preflight. A separate `check` is optional.
* **A new equivalent release** — repeat the third custody task above and run
  one study command. The signed operation may remain applicable. Changes to
  material conditions require reassessment. An installation change requires
  a current processor binding even if the underlying source basis survives.

## Read the result

`check` verifies controls and metadata. A same-length substitution can pass
this step. Content studies verify the complete digest inside the isolated
processor. Revoked or unusable recent releases stop the operation. There
is no fallback to earlier inputs. For a deliberate replay of specific dates,
use the [existing local commands](KNOWLEDGE_INTAKE.md#local-entry-points).
The companion returns zero on success or cancellation and 2 on refusal.
On a refusal, follow the bounded diagnostic and resolve the issue through
the trusted host. Never synchronize a mismatched pin from suspect data.

`inspect` and `compare` call the existing
[local processor](../src/research_knowledge/local.py). A changed dependency
or a family name match is a review lead. No automatic semantic acceptance,
execution or canonical admission follows. The companion verifies the same
processor and pinned register again before returning. Serialize host updates
and keep the controls outside Git. The established host trust assumptions,
size, CPU, memory and time limits remain in force.

### Scryfall identity crosswalk

`crosswalk` runs in a fresh isolated interpreter. It reuses the full PR 282
population checks, revalidates authority and verifies another complete pass
against the same identity. The worker transiently maps these fields.

| Source observation | Local candidate |
|---|---|
| `oracle_id`, whole name and layout | One `scryfall.oracle.` key per consistent Card group |
| Ordered face names | Parent key and zero-based position, with one position for a normal Card |
| Printing `id`, `set`, `collector_number`, `lang` | One `scryfall.printing.` key with its parent and complete printing slot |

Supported shapes are normal and exactly two ordered faces for split,
transform, modal double-faced, adventure and flip layouts. Unsupported shapes,
nil IDs, explicit face IDs, malformed slots and ambiguous normalized names or
slots quarantine
the entire affected group. The underlying processor rejects malformed primary
IDs. Missing Card links count separately as unlinked rows. All Printings in
the input participate in conflict detection. A name alone cannot link records.
These stricter checks may reduce the counts compared with `inspect`.

The candidates disappear with the worker. Only numeric totals leave it.
`supported_groups` plus `quarantined_groups` counts identified Cards.
`eligible_printings` plus `excluded_rows` counts all records. Unlinked rows
are included in exclusions. `admitted` and `semantic_acceptances` stay zero.
No stored derivative, catalog reconciliation, destination or authorization
for a write exists here. An MTGJSON license, grant, fixture profile or market
adapter cannot authorize Scryfall processing. This mapping cannot enter the
MTGJSON admission path. Any future live promotion needs its own provider
basis, reviewed fields and identity reconciliation, authenticated destination,
quota, transaction, independent checkpoint and recovery controls.

## Reproduce with authored fixtures only

Run on a stable checkout. Editing any inventoried source while the suite is
running can trigger `PROCESSOR_CHANGED`.

```sh
PYTHONPATH=.:src:tests python -B -m unittest -v test_release_companion
```

The tests exercise actual isolated workers with fictional inputs and
disposable test authority. No live grant, official rules file, provider
snapshot, online acquisition, real credential or canonical write is tested.

## Eligibility of the extended operations

Bind the actual new processor and operation before use. The scope and basis
must include the complete input, transient interpretation and the particular
local aggregates. An old processor approval cannot run these reducers.
No eligible profile or official payload ships here.

The recognition probe reads the same checked bytes again in isolation.
It requires normalized identity correspondence, a normal single face,
supported type data, agreement across Printings and complete line matches
under the [extraction contract](RELEASE_EXTRACTION.md). Even one unknown
sibling withholds that group. The probe asks whether a ready permanent has
an opening activation with no mana and no other objects. This distinguishes
having a candidate binding from being able to pay. Each distinct shape is
exercised once in memory. No result upgrades a source or an interpretation.
The narrow ASCII subtype grammar and individual resource ceilings can
exclude legitimate inputs. A failed worker emits no partial success.

The funding probe considers the largest fixed unrestricted tap and the
cheapest ordinary generic draw on separate, single-ability objects. It
checks a five-edge route, whether the tap can be preserved and whether
the draw is enabled compared with removing the source. It excludes draws
larger than the declared 40-card library, life expenditure and untap costs.
Only numeric trial, success and conflict counts leave the worker. Zero
trials make no population-wide impossibility claim.

The reassessment worker reauthenticates both releases, reconciles the full
printing groups and recomputes the changed projection set in memory. Gains
and losses include added and removed identities. Strengthened and weakened
are the subsets previously or subsequently withheld at extraction. These
figures exclude identity quarantine. The census comparison in choice 7
separately tracks moved Printings. Recompilation counts changed or new
eligible premises. Every release is freshly read and observations are
checked again even when mechanical compilation can be shared.

The dry group projection keeps factual identities separate from the ability
probe. It sizes whole groups at 25 Printings and previews the first eight
batches without issuing an approval. `deferred_groups` means remaining
within-size groups. A separate [disposable transaction](RELEASE_ADMISSION.md) exercises the
provider-specific mapping. No live Scryfall admission contract is installed.
The PR 281 authenticated continuation accepts only its original source
and test boundary. Reusing that profile here would violate its scope.

The rule impact probe follows release index dependencies and review leads
including generated objects. Its category counts can overlap. The review
count is their union. These numbers are local review priorities and cannot
authorize a calculation. Pass the affected or missing selectors as
`changes` to a conditional Population when developing authored examples.
Never export a restricted index to a research client.

## Reassessment accounting

The current summary counts executable parents. Gained and lost are differences
in that set. Strengthened and weakened count movements across the withholding
boundary for a continuing identity. Revised counts changed executable descriptors
on the intersection. Compiled measures premise work even for blocked records.

The accompanying accounting object reports supplied identities after crosswalk
quarantine, stored premises, blocked stored premises, unsupported observations
and conflicts. Added and removed compare all supplied identities. Restored is
the subset of gains with unchanged stored premises. New records, changed
records and clean rebuild work reconcile independently to compiled. Only
bounded aggregate integers leave the worker. See the
[regression panel](review/release/correction/movement.md).
