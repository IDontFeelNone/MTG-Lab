# Standing private study and local population analysis

Architecture v13 and Accepted Decision 017 remain in force. For new work use
[operation-specific V2](../src/research_knowledge/policy.py). The one-call V1
fixture controls and their historical results remain reproducible. They do
not govern new V2 study. Independently authored computations do not consume a
source grant. A missing document basis, unavailable issuer or missing private
admission credential cannot disable those computations.

## Scope and operator prerequisites

A single standing decision covers the entire eligible release, all
sections, appendices and references within the approved operation. There is
no per-rule request. An equivalent release needs evidence of identity,
provenance and unchanged material conditions. Retain the signed scope as
long as it remains applicable. A changed condition requires reassessment
before reading that release. New semantic evidence must be checked even on
equivalent releases. Reuse of legal scope never establishes semantic reuse.

Use only an eligible, independently controlled offline Linux host. Its
local account, clock, offline account lookup, trust store, native installation,
Python environment and custody of backups and swap are trusted inputs. An
Owner directive alone cannot establish a source basis. A workstation, hosted
runner or AI session does not become eligible by launching this program.
**No live profile is provided.** No private document, secret, access token,
credential or source evidence belongs in the checkout or CI.

Before installing any input, establish the exact origin and method, terms
and applicability, full-payload access, transient processing including
incidental fields, retention of the original under independent private
custody, temporary memory, permitted aggregate statistics, processors,
lifetime and revocation. Determine separately whether any other activity
is permitted. This implementation handles neither online collection nor
creation of a retained source archive. It cannot inspect an unapproved
artifact even to calculate its first checksum. Obtain the independently
established identity and recorded byte count through an authorized path.

- `cr` means one eligible complete official TXT in UTF-8. The 8 MiB cap
  accommodates the historically reported size with substantial headroom.
  See [the parser contract](KNOWLEDGE_DOCUMENT.md).
- `scryfall` means one complete eligible default-cards JSON array in UTF-8,
  after legitimate local preparation. The scope must cover the whole mixed
  record and any necessary prior transfer, decompression or caching.
  This processor accepts no URL, archive, transfer key or website selector.
  It never calls the market adapter or uses its secrets or authority.

## Operation record

An already trusted accountable review channel must authenticate the decision
using an independently pinned Ed25519 verification key. The program cannot
enroll or change credentials. The key identifies the review channel. The
underlying determination and Owner role must be established independently.
A signature does not decide law. The exact basis could be an applicable
license, supported qualified determination, or specific permission. An
express publisher permission is not required independently of those alternatives.

The normal interface accepts a source selector and one or two release dates.
It does not accept paths, environment-specified trust keys or approval flags.
It obtains the account home from the system account database. Store the
following separately under that home, outside Git. Require operator-owned
0700 directories, 0400 or 0600 files, no aliases and private custody.

| Host-controlled file | Binding |
|---|---|
| `.mtglab-checkpoints/SOURCE-issuer` | Existing independent verification key, 32 raw bytes. |
| `.mtglab-checkpoints/SOURCE` | Lowercase SHA-256 hex of the current independently reviewed register bytes. |
| `.mtglab-approvals/SOURCE` | UTF-8 JSON register below, at most 65,536 bytes. |
| `.mtglab-inputs/DIGEST` | Eligible release named by its established lowercase SHA-256 hex digest. |

Here SOURCE is `cr` or `scryfall`. Keep independent checkpoints and issuer
trust outside any rollbackable data restore. Do not calculate a replacement
checkpoint from a suspect register. Changing the approved processor requires
an authenticated binding to the new installation. Removing trust or updating
the checkpoint to a revoked record disables subsequent use. Recheck the live
basis and the checkpoint before each input and before releasing results.
Serialize updates and revoke immediately on a material change. A running
operation checks at file and output boundaries, not after each instruction.
A compromised host, concealed terms changes or rollback of all independent
trust anchors cannot be detected here.

The following is the schema of the private register. Use the existing
review channel and never copy a test key. Every digest other than
`processor` is lowercase 64-character SHA-256 hex.

| Field | Exact value or derivation |
|---|---|
| `scope` | All [PROFILE constants](../src/research_knowledge/policy.py) plus the fields below, no extras. |
| `scope.source`, `scope.material` | Source selector and its `policy.MATERIALS[source]`. |
| `scope.processor` | `sha256:`-prefixed identity returned by the processor command. Includes the PR 281 implementation closure, schemas and installed package versions. |
| `scope.basis` | `qualified-determination`, `applicable-license` or `specific-permission`. |
| `scope.evidence`, `scope.conditions`, `scope.owner_scope` | Independent determination, applicable material conditions and Owner scope evidence digests respectively. Record identity of the authorized host and processors in that evidence. |
| `scope.valid_from`, `scope.expires` | UTC Unix seconds, inclusive lower bound and exclusive upper bound. |
| `signature` | 128 lowercase hex characters for the signature on `policy.review_message(scope)`, a domain-separated canonical JSON encoding. |
| `revoked` | Boolean, must be false. |
| `releases` | Mapping of up to 128 distinct ISO dates to rows, one release per date per source. |
| Row fields | `sha256`, `bytes` (positive integer), `provenance` (independent origin and version evidence digest), `conditions` (fresh material check matching the signed conditions), `scope` (SHA-256 of `evidence.contracts.deterministic_json(scope)` in UTF-8), `revoked` (false). |

No keys or actual grants are provisioned by this milestone. Equivalent
releases can update the independent inventory and checkpoint under the same
reviewed signature. A caller-provided document cannot approve itself.

## Local entry points

Use the project dependencies, Python 3.12 and Linux libseccomp. The processor
identity command reads only installed public software. The examples use
placeholder selectors, without any claim that a named release is authorized.

```sh
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
python -m research_knowledge.local processor
python -m research_knowledge.local cr "$RELEASE_DATE"
python -m research_knowledge.local cr "$EARLIER" "$LATER"
python -m research_knowledge.local scryfall "$EARLIER" "$LATER"
```

The API is `research_knowledge.local.inspect_release(source, release, previous=None)`
with keyword-only `previous`. A refusal returns no study results. The CLI
exits 2 with a bounded diagnostic. Repeat with the same retained selectors,
operation pin and installed processor for independent replay. The isolated
interpreter receives no provider credentials, approval flags or source payload
via arguments. It reuses PR 281 containment before the first source open.
Network and child creation are denied, regular file growth and core dumps
disabled, CPU bounded to 90 seconds, address space to 2 GiB and process wall
time to 120 seconds. Private original files remain unchanged. The parent
accepts only bounded aggregate integers and booleans from a fixed vocabulary.
No original terms, per-unit hashes, names, raw IDs, excerpts or input paths
are emitted. The counts remain local unless independent export authority exists.

A two-release rule comparison traverses the [declared candidate rule
dependencies](../src/research_knowledge/cards.py) and counts affected
families and distinct candidate Card projections. It separately counts
unresolved dependencies and their fan-out. An affected subject can also
have unresolved references. No names or statements are returned.
Unchanged structure does not establish current semantic interpretation.

## Scryfall population semantics and bounds

The bulk adapter checks the stream before parsing, verifies it again during
parsing and checks the original descriptor's file identity. Each release is
capped at 2 GiB, 500,000 Printing rows, 150,000 Card groups and 2 MiB per row.
These are input ceilings, not guarantees of completion within resource limits.
Malformed or ambiguous arrays, duplicated JSON keys and untrustworthy primary
identifiers refuse the operation. An absent Card link leaves an excluded
Printing. Duplicate Printing IDs, colliding set/collector/language positions,
cross-kind identity collisions and inconsistent Card, layout or ordered face
observations quarantine affected groups. Ordered split faces require explicit
complete names. No identity is inferred from a matching name alone.

The transient adapter groups by supplied Oracle ID and counts a registry
name match once per supported group. Multiple Printings do not increase the
candidate Card count. The report's eligible Printings are structurally
eligible for **analysis only**. Family suggestions use the reviewed code's
[family map](../src/research_knowledge/cards.py). A suggestion has zero
semantic or execution authority. Compare old and new by stable IDs and
in-memory row fingerprints. Any field change, including incidental drift,
can invalidate a whole group. Changes to order alone are irrelevant.
Reparenting invalidates both groups. The comparison recomputes both
inventories, counts reusable observations, and never transfers authority.
The low-level stream API is for already scoped memory and authored tests.
Never open an unapproved file to pass to it.

The PR 281 cumulative admission path remains independent. It requires
the native approved factual assessment, identity mapping, owner-bound
release and destination, valid authenticated grant, available quotas
and a current independently retained predecessor pin. Its isolated V1
profile accepts authored MTGJSON fixtures. A Scryfall inventory is not such
an assessment. A reviewed provider-specific factual derivative and identity
crosswalk, an eligible operator destination and the authenticated host
boundary would be required for live promotion. No fallback to fixture
authentication or unverified canonical writes exists.

## Reproduction and measured limits

```sh
export PYTHONPATH=src:tests PYTHONDONTWRITEBYTECODE=1
python -m unittest -v test_knowledge_policy test_knowledge_population
python -m test_knowledge_population
```

The last command is a separate scale probe using authored synthetic
records. It exercises the actual contained processor. An isolated development
run compared two snapshots of 250,000 rows each across 50,000 groups per
snapshot, totaling 372,166,732 bytes. Exactly 1,000 groups changed and
49,000 were unchanged. It took 13.569 seconds excluding fixture generation,
13.423 seconds of worker CPU and 415,944 KiB peak worker RSS. These are
local observations on deliberately simple records. No real Scryfall
file, actual official rulebook, production credential or live admission
was used. Scaling depends on row complexity, memory and the full mixed
payload basis.

## Who makes the decision

The standing authorization is an internal Owner decision for the defined
operation. A supported source basis is a separate question about the actual
release, acquisition route, processing environment, use and retention.
Unresolved applicability leaves that operation pending. It establishes
neither permission nor a general prohibition on implementing mechanics.

The signed register, issuer pin, checkpoint and trusted local account are
MTG Lab integrity and custody controls. They are not publisher requirements
or a demand for a separate third-party legal certificate. An existing trusted
Owner-controlled channel can record the decision if it meets those controls.
Whoever records it must still have the relevant supporting evidence. A local
signature by itself cannot supply external rights or independent semantic
verification. A processor change requires a valid binding to the new
installation. It does not by itself change the external legal basis. No
individual rule approvals, cloud transmission, private admission or game
execution follow from the register.
