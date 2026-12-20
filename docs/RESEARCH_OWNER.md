# Single-owner review for isolated factual sequences

This Linux host adapter accepts the existing private-research schedule's exact standing scope for original project fixtures. The trusted host and its clock remain independent of the browser and the rollbackable catalog. It does not open a listener, create accounts, provision a production key, inspect private data, approve sources or change a running service.

## Reproduce privately with disposable credentials

Use the project requirements and a short owner-only temporary directory outside Git.

```sh
PYTHONPATH=src:tests python -B -m unittest -v test_research_owner test_research_cohorts
```

The authenticator fixture builds synthetic registration data and signs assertions with an ephemeral P-256 key. A second disposable Ed25519 key simulates the independently authenticated bootstrap owner. These tests exercise the actual maintained WebAuthn library, including signature, RP hash, origin, challenge, user presence, user verification and counter checks. Zero counters are supported for synchronized passkeys. The browser probe in the review evidence uses a virtual authenticator, intercepted test origin and touch viewport. No physical iPhone, real owner, private server, recovery custody or hardware attestation has been verified.

## Trusted host boundary

1. Provision an independent private Linux directory (0700), a dedicated private HTTPS origin with an exact DNS host as RP, a random 32-byte user handle and the independently authenticated owner's enrollment verification key. All are trusted host inputs. Use no market identity. The deployment, origin and actual bootstrap ceremony remain on hold.
2. On a fresh empty store, `OwnerGate.registration()` prepares resident ES256 registration. Require prior independent owner authentication. The separate bootstrap signer must verify the proposed credential, owner handle, physical enrollment context, trusted host settings and fresh creation challenge before signing `enrollment_message(response)`. The message binds the exact response and a host digest over the protocol version, absolute store, origin, handle and enrollment verification key. `enroll` checks both the signature and the WebAuthn ceremony. Unattested registrations do not establish device provenance.
3. For one exact schedule call `issue(schedule.scope)`. `page()` renders the host's copy of that same scope. A new review supersedes a pending one. Each decision has a distinct challenge derived from a fresh 256-bit nonce, host, displayed scope, action and lifetime. The page shows the exact canonical fields, batches, quotas and expiration. Choose **Approve with passkey**, **Reject with passkey** or **Cancel review**. Approval and rejection require user verification. Cancellation only abandons a challenge. Restart invalidates pending challenges.
4. For any future independently approved host integration, serve the supplied headers and page over a dedicated authenticated private origin with no third-party processors. Use a current browser with WebAuthn JSON conversion. Only accept same-origin JSON POST to `/decision` within 64 KiB. Verify transport, session, method, fetch context and content type before dispatch. Pass the actual Origin header and raw bytes to `submit`. Acknowledge only after success and independent durable checkpoint retention. Never return grant handles, credentials or audit entries to the browser. On uncertainty reconcile host state before starting another review. Do not log requests, browser payloads, stack traces or authentication material.
5. Only the injected host gate can return a live scope match. The cohort adapter independently reconstructs the schedule, rechecks sources, pre-state, destination, implementation, underlying native approval and exact manifest, then advances the separate host pin by exclusive compare-and-set. Approval cannot authorize a different operation or replace those checks. Revocation denies subsequent use. Existing cumulative consumption continues to reserve its destination even after expiry, revocation or catalog rollback.

## Durability and recovery

The host stores one 0600 file with the public credential, counter, host binding, decision and scope digests, expiry, grant status and cumulative pins. The raw assertion, full scope, private key and source data are absent. Host mutation uses a directory lock, file and directory fsync and atomic replacement. A stale writer, torn update, clock reversal within a session, unexpected file or substituted checkpoint stops use.

The trusted single writer must retain `gate.checkpoint` separately after each durable change. On restart supply that independently retained latest checkpoint plus the original host inputs. Never compute a replacement checkpoint from candidate recovery files. If retention failed, stop and recover from independent trusted evidence. Restoring both host state and its independent anchor together would defeat rollback detection. Protection against a compromised trusted host, malicious clock or loss of independent custody is outside this profile. Use `revoke` to stop a grant or `disable` for credential loss. No silent key replacement, reset or fallback is available.

Limits are a single pending review, 180 seconds per challenge, 32 days maximum approval lifetime, 32 KiB displayed scope, eight child commitments per grant, 64 recorded decisions and a 256 KiB authority file. Exhaustion requires separate review. No automatic rotation or renewal occurs.

The [continuation protocol](RESEARCH_COHORTS.md) permits a later, separately
signed decision over the verified final pin of a full grant at the same
destination. Each prior consumption remains reserved. The owner store checks
that every spent grant on that destination belongs to one live, nonforking
chain. Missing ancestors, expired authority and competing commits fail closed.
No previous quota is restored.
