# Development Playbook

## Purpose

This playbook provides repeatable implementation patterns for common MTG Lab development tasks. It complements the system structure in `ARCHITECTURE.md`, accepted decisions in `DECISIONS.md`, governance in `AI_CONTRIBUTING.md`, session procedure in `CODEX_WORKFLOW.md`, and general rules in `ENGINEERING_STANDARDS.md` without replacing them.

Consult `docs/LESSONS_LEARNED.md` for the historical engineering context behind patterns that emerged from significant implementation and debugging experience.

Domain hypotheses, experiments, observations, and conclusions belong in the Research Log defined by `docs/RESEARCH_LOG_ARCHITECTURE.md`, not in engineering lessons or session-state documents.

Contributors must follow higher-priority architecture, decision, governance, and engineering documents when guidance conflicts. Stop and request explicit approval rather than improvising an architectural change.

## Core Implementation Principles

- Keep generic systems product-agnostic.
- Represent product behavior through structured data.
- Preserve evidence and provenance.
- Prefer deterministic behavior.
- Validate at system boundaries.
- Keep domain models explicit.
- Separate acquisition, parsing, normalization, validation, promotion, persistence, simulation, analytics, and presentation.
- Keep changes focused and reviewable.
- Add tests with every behavior change.
- Update repository state documents when implementation changes project status.

## Accelerated Engineering Strategy

Choose a coherent, independently reviewable capability that shortens the time to practical use. Within Owner authorization, choose the implementation and validation order that delivers the most verified functionality per cycle. Build reusable, composable primitives and use existing AI capabilities when they help. Keep contracts model-independent and independently check results. Delegate independent experiments, implementation or review to native agents when useful. Give each writer a separate checkout, cap total resource use and assign one engineer to integrate results and own the evidence. Existing governance, spending limits, acceptance criteria and Owner decisions still apply.

### Fresh regression and dependency precision V1

Run the two gates in order from the checkout root.

```sh
PYTHONPATH=src python tests/fresh_discovery_policy.py
PYTHONPATH=src:tests python tests/publication_validation_regression.py
```

The first command discovers the complete outer inventory. On a clean Linux checkout with capacity it distributes whole test modules across at most three local clones. Each worker rediscovers the inventory, compares the exact assignment and input fingerprint, uses private working, temporary and bytecode directories and executes the assigned cases in discovery order. Keep fixtures local to their module or test. Workers share the interpreter installation, system resources and external environment. They are trusted test processes, without a security sandbox. The supervisor reaps adopted Git processes. Read the single summary with its per-worker counts and times. Executed plus inherited skips equals discovery, with zero reuse. A failed worker, missing completion, duplicate identity, inconsistent skips or changed input fails the gate. Restart interrupted validation from clean inputs. No saved worker result authorizes completion.

For unsupported platforms, constrained resources or unresolved checkout inputs the runner selects full serial discovery before execution. It runs the original unittest suite and checks ordered outcomes against the discovered identities. The supervising process requires a fresh completion record, consistent counts and a successful exit. An interrupted run must start over. Use the following raw command for diagnostic comparisons only. It lacks the supervisor’s completion check.

```sh
PYTHONPATH=src python -m unittest discover -s tests -p "test_*.py" -v
```

The second gate runs [fresh expanded discovery V3](VALIDATION_CAPACITY_V3.md) on the actual uncommitted 654-Card writer expansion. One monotonic 7,200-second deadline covers the complete validation invocation, including preparation of private views and verification. Both gates use deterministic whole-module placement. It checks writer integrity, publication and independent Git readback. A helper or child process can distinguish catalog bytes even when all Python files match. Separate CI steps, environments, installed dependencies, filesystem views and generated inputs preclude transferring a success between these gates. Both execute freshly. Only the existing independently verified exact-tree merge contract can reuse prior hosted validation. Production admission and its deadline remain unchanged.

Reproduce the focused differential checks with `PYTHONPATH=src:tests python -m unittest test_fresh_discovery_policy test_market_fixture_isolation`. The synthetic HTTPS fixture supplies only its own trust root to fresh Python and native Git connections. Preserve the original transaction counts, 25 subjects, 30 cycles, adversarial checks and native predecessor replays. The test-only inverse in `tests/efficiency_preservation.py` recovers the reviewed workflow and fixtures without changing prior ledgers.

## Adding a New Module

1. Confirm its architectural layer, placement, owner, and single responsibility.
2. Define small public interfaces before internal implementation.
3. Direct dependencies toward stable lower layers and avoid circular imports.
4. Add configuration only when behavior genuinely varies; provide explicit defaults.
5. Define domain-specific errors that callers can handle without parsing messages.
6. Add focused unit tests and integration tests at module boundaries.
7. Update relevant technical documentation and `PROJECT_INVENTORY.md`.
8. Run the complete test suite and milestone-specific validation.

A typical module contains an explicit public entry point, focused domain or service code, domain-specific errors, and colocated test coverage under `tests/`. Do not create placeholder layers or duplicate an existing module's responsibility.

## Adding or Changing a Domain Model

- Define the model's purpose, owning layer, lifecycle, and authoritative source.
- Prefer typed, explicit fields over unstructured containers when the contract is known.
- Preserve immutability where it protects evidence or intermediate results.
- Define stable identifiers and ID-based relationships.
- Establish construction, structural, referential, and domain validation rules.
- Keep serialization explicit at JSON boundaries.
- Do not leak ORM, database-session, or transport details into domain logic.
- Add equality, serialization, validation, round-trip where applicable, and edge-case tests.
- Treat schema changes as intentional contract changes requiring documentation and review.

Immutable tuple-backed collections may serialize to JSON lists. Serialized output must not alias nested mutable dictionaries or lists held by frozen models. Optional fields must be included, omitted, or represented as `null` consistently with their schema.

## Adding or Changing a Database Model

- Confirm alignment with the raw, processed, canonical, and validated data lifecycle.
- Define primary keys, foreign keys, uniqueness and check constraints, and query-driven indexes.
- Keep SQLAlchemy persistence models separate from domain concerns where layer boundaries require it.
- Add or update migrations and make them reversible when feasible.
- Test fresh database creation and supported upgrade paths.
- Avoid product-specific columns in generic tables; represent product behavior through related data.
- Update schema and architecture documentation when persistence contracts change.

## Adding a Schema or Data Contract

- Version schemas explicitly.
- Define required and optional fields precisely.
- Define enums, formats, collection constraints, and numeric bounds.
- Reject unknown fields or invalid states where appropriate.
- Add representative valid fixtures and focused invalid fixtures.
- Validate documents produced by application code against the schema.
- Preserve backward compatibility unless a breaking change is explicitly approved.
- Document migration and compatibility expectations.

## Adding an Acquisition Source

- Register the source through the source registry.
- Define acquisition targets through structured data or manifests.
- Preserve acquired raw evidence exactly.
- Record source metadata, acquisition timestamps, content types, and cryptographic hashes.
- Keep network access separate from parsing.
- Support deterministic, fixture-based tests without live network dependencies.
- Never silently overwrite or mutate stored evidence.
- Document licensing, provenance, reliability, and known source limitations.

## Adding a Parser

- Convert raw evidence into parsed-record artifacts only.
- Do not normalize entities or perform canonical promotion.
- Preserve source locations and excerpts needed to audit extracted fields.
- Emit structured, actionable errors and warnings.
- Keep parsing deterministic and free of network access.
- Test malformed, partial, duplicate, empty, and unexpected input.
- Validate every produced parsed artifact against its versioned schema.

## Adding a Normalizer

- Convert parsed records into normalized candidates only.
- Never silently discard provenance.
- Record field-level source provenance and named transformation versions.
- Preserve confidence and candidate validation state.
- Leave canonical data unchanged.
- Test alternate source representations, missing fields, conflicts, and partial results.
- Validate every normalized-candidate artifact against its versioned schema.

## Adding Validation Rules

- Make validation explicit, composable, and independently testable.
- Separate structural, referential, domain, and statistical validation.
- Return actionable errors and warnings with relevant identifiers or paths.
- Do not silently correct data unless an approved, documented normalization rule owns that behavior.
- Add positive, negative, and boundary tests.
- Ensure validation runs before canonical promotion or analytical consumption.

## Adding Canonical Promotion

Canonical promotion is controlled and intentionally unavailable unless current repository state explicitly says otherwise. When approved and implemented, it requires:

- An explicit human or approved automated approval workflow.
- Complete provenance preservation.
- Documented conflict-resolution rules.
- Idempotent repeated operation.
- An auditable decision history.
- Rejection and rollback paths.
- Tests proving invalid or unreviewed candidates cannot bypass validation.

## Adding a Product Definition

- Represent product behavior in structured data.
- Reuse generic product, pack, slot, sheet, and probability abstractions.
- Never add product-name conditionals to generic engines.
- Define source metadata and validation evidence.
- Add product-specific fixtures for generic behavior.
- Update product inventory and relevant documentation.
- Validate the complete definition before simulation or analytics use.

## Adding a Pack Slot or Print Sheet

- Define the slot's purpose and selection behavior.
- Reference sheet or pool identifiers through data.
- Document rarity, treatment, finish, replacement, and dependency rules.
- Keep probabilities normalized and explicitly explain approved exceptions.
- Preserve evidence for inferred collation rules.
- Add deterministic tests and statistically justified validation where appropriate.
- Clearly distinguish confirmed source data from inferred models.

## Adding Simulation Behavior

- Accept or record a random seed.
- Keep random-number generation injectable or otherwise controlled.
- Avoid product-specific branches; interpret validated product data.
- Validate input product definitions before execution.
- Produce reproducible outputs for identical inputs and versions.
- Add deterministic unit tests.
- Add statistical tests only with justified sample sizes and tolerances.
- Record product, repository or data version, simulator version, seed, timestamp, and configuration needed for reproduction.

## Adding Analytics

- Operate only on validated inputs.
- Separate raw facts from derived metrics.
- Document formulas, assumptions, units, and rounding.
- Make time windows and price or observation sources explicit.
- Preserve reproducibility through versioned inputs and configuration.
- Test known examples and boundary cases.
- Never present inferred values as confirmed facts.

## Adding Market or Price Data

- Record source, timestamp, currency, condition, finish, and marketplace context.
- Preserve historical observations rather than overwriting them.
- Normalize only through explicit, versioned rules.
- Keep vendor-specific acquisition logic outside generic analytics.
- Document stale-data handling and freshness expectations.
- Test missing, conflicting, duplicate, and outlier observations.

## Adding an API Endpoint

- Keep transport logic thin.
- Call application or domain services rather than embedding business rules.
- Validate inputs and serialize outputs explicitly.
- Use stable, documented error contracts.
- Do not expose internal persistence representations.
- Add request, response, authorization where applicable, and failure-path tests.
- Update API documentation and examples.

## Adding an AI Capability

- Retrieve or operate on grounded, validated repository data.
- Distinguish facts, calculations, assumptions, and inference in output.
- Never use conversational memory as canonical data.
- Preserve citations or provenance references where applicable.
- Keep deterministic calculations and analytics outside the language model.
- Add evaluation cases for correctness, grounding, and unsupported claims.

## Testing Patterns

- **Unit tests:** Isolate domain rules, transformations, errors, and boundary behavior.
- **Schema validation tests:** Exercise valid output plus invalid types, states, bounds, and references.
- **Integration tests:** Verify contracts between repository layers and external boundaries.
- **Migration tests:** Verify fresh creation, upgrades, data preservation, and feasible rollback.
- **Deterministic simulation tests:** Assert identical seeded inputs produce identical results.
- **Statistical validation tests:** Use justified samples, tolerances, and failure thresholds.
- **Regression tests:** Reproduce a reported defect and prevent recurrence.
- **Fixture-based acquisition and parsing tests:** Preserve representative bytes and avoid live network dependence.

Every bug fix should include a regression test when practical. Tests must prove behavior rather than merely execute code.

## Documentation Update Matrix

| Change Type | Documents to Review |
| --- | --- |
| Architecture change | `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `PROJECT_INVENTORY.md` |
| New milestone | `docs/ROADMAP.md`, `docs/SESSION_STATE.md`, `docs/NEXT_TASK.md`, `docs/HANDOFF.md` |
| New module | `PROJECT_INVENTORY.md`, `README.md`, relevant technical documentation |
| Schema change | Schema documentation, `docs/DECISIONS.md` if architectural, `CHANGELOG.md` |
| Completed task | `docs/SESSION_STATE.md`, `docs/HANDOFF.md`, `PROJECT_INVENTORY.md`, `CHANGELOG.md` |
| Workflow change | `docs/AI_CONTRIBUTING.md`, `docs/CODEX_WORKFLOW.md`, `docs/DEVELOPMENT_PLAYBOOK.md` |

## Pull Request Checklist

- [ ] Scope matches the approved task.
- [ ] Architecture and accepted decisions were followed.
- [ ] No unrelated files changed.
- [ ] Tests were added or updated for behavior changes.
- [ ] The complete test suite passes.
- [ ] Schemas and fixtures validate.
- [ ] Documentation is current.
- [ ] `docs/SESSION_STATE.md` is current.
- [ ] `docs/HANDOFF.md` is refreshed.
- [ ] `docs/NEXT_TASK.md` still reflects the approved next objective or was updated with approval.
- [ ] The PR description explains motivation, changes, testing, and risks.

## Anti-Patterns

- Product-specific conditionals in generic engines.
- Parsing and network acquisition in the same component.
- Promoting unvalidated candidates.
- Losing or weakening provenance.
- Silent schema changes.
- Hidden nondeterminism.
- Mutable shared serialization output.
- Business logic inside API handlers.
- Using chat history as project state.
- Large unrelated rewrites.
- Skipping documentation because a change appears small.

## Definition of Done

A task is complete only when:

- The implementation satisfies its acceptance criteria.
- All required tests and validation pass.
- Documentation is updated.
- Repository state documents are current.
- The focused change is committed.
- The PR is ready for review.
- The contributor stops and waits for approval.

## Standard milestone development workflow

1. Codex implements approved milestones.
2. Codex runs validation and opens a pull request.
3. The Project Architect (ChatGPT) reviews the implementation.
4. If the Project Architect recommends merge, the Project Owner waits for GitHub Actions
   to pass and merges the pull request.
5. No additional approval message is expected after merge.
6. A merge following a Project Architect recommendation constitutes acceptance of the
   milestone.

A merge recommendation must not be made before GitHub Actions are green.
