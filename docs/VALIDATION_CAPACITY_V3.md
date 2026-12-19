# Regression validation performance and capacity recovery V1

## Operating contract

From a clean checkout with the project dependencies installed, run in order on Linux with Python 3.12, native Git and short private temporary paths.

```sh
PYTHONPATH=src python tests/fresh_discovery_policy.py
PYTHONPATH=src:tests python tests/publication_validation_regression.py
```

Use the workflow commands as written. No job input selects tests, concurrency, a prior result, a validation version or a longer deadline. Preserve complete logs, tree, head and environment for each attempt separately. Both suites discover independently. For each, reconcile the ordered discovery fingerprint, worker assignments, per-ID outcomes, explicit skip reasons and totals. Reject unexplained skip drift even if counts match. On interruption, identify completed gates against the identical tree, preserve diagnostics and restart the failed gate from clean inputs. Never splice together worker successes.

## Placement and execution

The ordinary and expanded catalogs have different cost profiles. The versioned integer estimates in `tests/fresh_discovery_policy.py` come from earlier timed runs. For example, expanded inputs take the early rejection path in two expensive CLI and reasoning suites. Estimates affect placement only. Assign the expanded current-catalog module to the original root, then place modules in descending estimated cost on the least loaded worker. Ties use module name and worker index. Unknown costs use the bounded test count. Execute in original discovery order inside each partition, retaining module and class fixture boundaries. Noncontiguous modules and custom suites require native serial fixtures. Keep cross-test state inside the appropriate fixture. Arbitrary process-wide inter-module dependencies are incompatible with partitioning.

At most three workers share a Linux host. Capacity accounts for affinity, visible CPU quotas, a 3 GiB available memory allowance per worker, free storage and PID headroom. Constrained preflight selects one worker. Expanded execution requires a working subreaper. Missing or repeated identities, import failure, incomplete setup, failed teardown, changed inputs, missing receipt, crash, late output or an expired deadline prevent acceptance. Never retry an unsuccessful parallel attempt as serial. Unexpected outcome forms, including expected failures outside the current inventory, require review. The private roots isolate trusted tests and ordinary subprocesses. They provide no security boundary against hostile code with the same OS permissions.

## Publication and evidence

The isolated V3 persistence subclass retains the V2 live test capability, scope and publisher checks. It changes only the required regression helper. The actual pending writer entry point and inventory govern which produced bytes are eligible. Worker zero executes against the original dirty tree. The other roots reconstruct the original branch, index, base and local bare remote independently, then copy the entire pending view. The path of each private origin differs. Track file contents and modes, directories, ignored and untracked material, Git state, symlink and hardlink rejection, and same-root mutation stamps. Check the 654-card state and the sole tracked writer delta. A card count alone never proves correspondence. Compare installed source against the expansion. Give each worker a private copy of V2's installed source and its tracked package-relative support files, separate from its expanded working tree. Bind these bytes and modes before and after execution. Native snapshot controls deliberately modify and restore their loaded code. These temporary changes must stay inside that worker's installation. The publisher installation and actual expanded views retain same-root change detection throughout. Use fresh interpreters with private cache paths, a bounded environment and separate scratch directories. External source selectors require separate review.

Each worker independently discovers and recomputes its assignment. A live anonymous descriptor carries an invocation-specific receipt covering policy, interpreter and dependency versions, catalog, ordered IDs and partition, counts, skips and verbose transcript digest. The controller checks it at exit and after draining descendants. Only a positive, matching completion and exit zero on every assigned worker permit aggregation. The parent requires a separate live receipt and checks the transcript and input correspondence again. The unchanged publisher rechecks eligible bytes before committing and after staging, verifies remote state and publishes to the disposable local remote. The integration test reads that remote independently. The simulated platform transport grants no hosted publication authority.

The expanded log uses a single bounded zlib stream with numbered base64 chunks, metadata and a SHA-256 receipt. To recover both catalogs from a complete downloaded GitHub job log, run from the tested revision.

```sh
PYTHONPATH=src:tests python - job.log <<'PY'
import sys, re, pathlib
import fresh_discovery_policy as outer
import release_validation as public
from production_evidence.admission_validation_v3 import implementation_identity
raw = pathlib.Path(sys.argv[1]).read_bytes()
checkout, observed = public.log_evidence(raw.decode())
public._validation_policy(observed, implementation_identity(), public.V3_POLICY)
plain = re.sub(rb'^\\d{4}-\\S+Z ', b'', raw, flags=re.M)
pathlib.Path('outer.txt').write_bytes(outer.expand_log(plain))
pathlib.Path('expanded.txt').write_bytes(public.v3_decode(plain))
print(checkout, observed['writer']['nested_discovery'])
PY
```

Write diagnostic output outside a validation checkout before running another gate. Offline decoding requires separate trusted GitHub provenance checks for release use. The release parser verifies the expanded transcript and worker bindings. Preserve the separate offline outer reconstruction and inventory comparison. The public market verifier derives the new policy identity from Git blobs at the verified checkout. It requires V3 and the exact validation revision. Previously released V2 code retains its own verifier. High-risk changes here require fresh full validation both on the PR and on a subsequent main push. No change to private pins, budgets, release activation or paid capacity follows from this public succession.

## Capacity review and recovery

The expanded suite interval spans earliest worker test start through latest suite finish. The controlling monotonic elapsed time includes startup, discovery, replication, worker scheduling, checks, draining and shutdown. Subtract that whole time from 7,200 seconds. Track outer time, preparation, integration, job wall, both worker sets and raw log bytes independently. For every worker, pair module_ms in assignment order with first-seen modules after verifying the ordered module-name fingerprint. Timings include fixture boundaries. CPU includes children, peak KiB is the larger reported process high-water mark, and disk, task and memory samples are instantaneous observations. Do not sum process high-water marks as if concurrent.

Revisit placement using multiple comparable runs and fresh differential evidence. Check measured margin against the 900-second floor and 1,800-second preference. Model 25% slower execution and inventory growth before the next milestone. Escalate insufficient stressed capacity, projected margin below 600 seconds or a comparable run below 900 seconds. Preserve the 1 MiB operational transport ceiling, the original 3,600-second production deadline and the full regression inventory.

For independent reproduction use the exact reviewed commit in a clean checkout. The test-only inverse ledger binds reviewed predecessor files to finite successor edits. Run `PYTHONPATH=src:tests python -m unittest test_validation_v3_preservation test_admission_validation_budget_v2` and `PYTHONPATH=src:tests python -c 'import capacity_preservation as p; print(p.native())'`. The native V2 baseline is commit `3fe37e75124319feafd9f02e484b030c1427d346`. Roll back as one reviewed change including scheduler, isolated validation, release parser, public verifier and corresponding test fixtures. Revalidate both catalog states, publication, readback and release compatibility before use. Never mix a V3 receipt with a V2 implementation. Leave existing operational releases untouched.
