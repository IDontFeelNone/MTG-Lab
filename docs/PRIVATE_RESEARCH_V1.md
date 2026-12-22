# Private Rules Intelligence and Real-Card Interaction V1

For current work, start with [Real-Card Knowledge V1](KNOWLEDGE_V1.md).
Standing study V2 replaces the blanket internal CR restriction. This page
records PR 281 as implemented, including its original intake limits.

## Historical decision boundary

Architecture v13 remains ACTIVE APPROVED. Accepted Decision 017 separates public
code, policies and safe examples from operator-controlled evidence and canonical
snapshots. The scope here is single-owner, noncommercial research. A supported
private operation needs its own basis, controls, review and rollback. Public
redistribution, commercialization and multi-user readiness are separate questions.
An Owner grant never supplies source permission, correctness or execution authority.
No production approval, credential, service or operating change accompanies this code.

The [source gate](RESEARCH_SCOPE.md) selects exactly one permitted input path.
[Owner authentication](RESEARCH_OWNER.md) binds a displayed operation to independently
bootstrapped disposable credentials. [Cumulative review](RESEARCH_COHORTS.md) joins
whole fixture groups with immutable native promotion and reopens all ancestors.
A factual query supplies no ability semantics. The [historical land adapter](RESEARCH_LANDS.md)
requires the separate decision and sibling bindings. [Whole-family computation](RESEARCH_OPTIONS.md)
compares one-use and joint options. Real factual admission, current Oracle verification,
new official rules and real gameplay remain unavailable.

## Reproduce from the checkout root

Use Python 3.12 with requirements installed in the active environment, native Git,
Linux and libseccomp.so.2. Keep the working checkout clean. Use owner-only scratch
outside Git and disposable, project-authored examples only.

```sh
export PYTHONPATH=src:tests PYTHONDONTWRITEBYTECODE=1
python -m private_research.isolation
python -m private_research.scope
python -m test_research_cohorts
python -m private_research.lands compare
python -m private_research.lands family --extra
python -m private_research.routes
python -m private_research.options delayed 10 e f --index 0
python -m unittest discover -s tests -p 'test_research_*.py' -v
```

### Discover a response from complete Card groups

`routes.catalog()` reopens two pre-pinned minimized join files. It checks the
Card, Printing, face, release, observation, field, dossier, candidate and sibling
identities against the bounded mapping. Use the returned group records to select
subjects. A new roster can select a further supported group without code changes.
Neither arbitrary definitions nor summaries supply evidence. Adding an unreviewed
subject requires its own basis, complete interpretation review and versioned mapping.

```python
from private_research import routes
q = routes.sample()
catalog = routes.catalog()
for subject in ['city-mana', 'tower-mana']:
    q['controlled'].append(next(g for g in catalog.values() if subject in g['subjects']))
q['palette'] = ['U', 'G']
matrix = routes.discover(q)
print(matrix['status'], matrix['count'], matrix['gaps'])
# Retain q and the reviewed ID independently. On review, reconstruct one witness.
witness = routes.detail(q, matrix, matrix['id'], 0)
print(witness['witness']['state'])
```

This question has 13 distinct external payment choices and seven opposing responses
including passing. The 91 paths distinguish delayed and immediate exposure and
preserve opposing production. Each path assumes a distinct untapped instance per
selected group and side. One external producer, one targeted activation, zero or one
immediate response, then explicit passes exhaust this **declared** question. It does
not cover every sequence of legal game actions. Missing palettes or unsupported
producers retain positive routes and withhold complete counts. The group discovery
panel excludes independently costed producers. Supply their prior resources explicitly
to the procedure below.

### Follow a calculated quantity into a later payment

```python
from private_research import lands, procedure
population = [dict(id=str(i), zone='battlefield', controller='A',
                   subtypes=['Swamp']) for i in range(4)]
args = dict(funding='coffers-mana', population_state={'objects': population},
            pool=[dict(id='seed', kind='C', amount=2, uses=['fund'])],
            target_subject='citadel-color-choice',
            steps=['produce:plain', 'activate:plain', 'pass:A', 'pass:B', 'resolve'])
r = lands.utility_path(**args)
print(r['witness']['state']['pool'])
before_activation = procedure.replay(r['premises'], r['witness'],
                                       expected_id=r['witness']['id'], through=1)
lands.replay('utility_path', args, r, expected_id=r['id'])
```

Two C are deducted before four B become available. Paying one of those units
leaves three B, even when a later target recheck fails. Set `uses=['spend']`
to restrict the produced lot. Each initial lot may restrict uses to `fund`,
`activate` or `spend`. No list entries means unrestricted. With multiple
eligible assignments, specify `allocation` mapping prior lot IDs to positive
amounts. A missing necessary choice stays unresolved. The population projection
is an explicit static premise for this production and excludes later board updates.
Use a distinct ID for each object. No effective characteristics are inferred.

The profile admits up to eight sources, 24 initial lots, one target and 32 steps.
Native payment reconstruction, lot permissions, the inclusive million-unit limit
per kind and transition staging apply. Failed steps emit no committed events.
Only the prefix remains. Roll back a computation by replaying a verified report
through the desired step. No game or snapshot is rolled back by this operation.

### Procedure assumptions

The retained context independently verifies 24 records under its original identity.
605.1a contributes bounded classification criteria, 605.3a an opportunity category,
605.3b immediate handling, 605.3c the same-ability restriction and 405.6c conditional
priority return. The existing applicability evaluator recomputes these distinctions.
The immediate step is atomic. No repeat may be inserted inside it.

The following additional operations have project-authored **conditional** semantics.
A starts with stipulated priority. A targeted activation locks an eligible incarnation,
spends an identified lot and taps its source. A and B must independently pass.
A response resets the pass sequence and B retains priority after immediate production.
The top pending consequence resolves first. A resumes after each ordinary resolution
by declaration. An externally stipulated invalidation or zone round trip breaks the
target link. Neither refunds paid costs. Only a new tap creates a tap obligation.
A same-activation exposure is immediate. Damage is assumed to cause equal life loss
without prevention. At nonpositive life further actions stop for checkpoint review.
This is no general priority, trigger, state-based action, response or replacement engine.
GameplayRulesEngine's fictional checks remain intact.

### Six independent measures

| Dimension | Bounded change |
|---|---|
| Source availability | No new actual CR or Oracle input. Complete-source HOLD retained. |
| Structured representation | 104 historical units across 16 projections, 24 selected land units. Fictional Relay evaluates separate versions, exclusions and invalidation. |
| Interpretation | Nine previously accepted bounded readings across six Cards. Zero newly approved semantics. |
| Computation | Typed production, exact deductions, target binding, response and pass handling, resolution, trigger separation, terminal checkpoint and whole-family comparison. |
| Integrated execution | Disposable native calculations on supplied hypotheses. Existing fictional profiles unchanged. Zero new real gameplay profiles. |
| Independent interaction verification | Enumerated decision families and historical conditional combinations. Current-source and device verification remain independent open gates. |

No whole-rulebook denominator is available. The historical factual preflight stays
unchanged at 5,460 groups and 9,531 Printings, 5,090 and 8,358 eligible,
370 and 1,173 quarantined, two Cards, three Printings and 46 assertions prepared
but unadmitted. Those are historical figures only.

## Process and recovery limits

The isolated Relay command launches a fresh interpreter with an explicit environment,
closed descriptors and private scratch. The integration probe gives the original
fixture reconciler its required multiprocessing child with inherited kernel network
denial. It then denies new process execution before assessment, verification and
commit. Tests exercise actual socket and process denial, SQLite paths, canary fields,
pending publication failure, restart, owner permissions and cleanup. Host code,
interpreter, standard packages, OS and controlled storage are trusted. Ordinary Python
library calls cannot sandbox their caller. Production backup custody, deletion from
external infrastructure, real-device and external processor behavior are unverified.
No such processor is authorized. Keep all real material outside this environment.

The [V3 gates](VALIDATION_CAPACITY_V3.md) and deadlines remain unchanged.
Only requirements.txt changes in V3's dependency inventory, adding WebAuthn 2.8.0.
The resulting V3 identity is
`sha256:3576d023e26d878ffecb3b1a0c05aa408211f8754538eefb1da01e178c3ca765`.
The exact test-only inverse recovers the prior policy and runtime. Reproduce the
original in a detached checkout at `864835389b1c07621098e57913e5e2b9485c787d`.
Rollback the integrated change together, with both validation gates. Never combine
changed dependencies with an older validation receipt. Require fresh full main-push
evidence after any authorized merge. No private deployment is part of rollback.
