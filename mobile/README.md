# MTG Lab on iPhone

This branch is stacked on the PM-283-006 draft correction. It is for
independent engineering review under Architecture v13 and Accepted Decision
017. No hosting, admission, credential enrollment or market changes occur.

## On a phone

The initial build needs a dedicated trusted HTTPS origin. No user-operated
server, terminal, signing key, setup manifest or service account is required
after that origin is provided. A GitHub source-code page cannot install it.
Do not create a library on a shared, untrusted or preview-script-injected origin.

1. Open the trusted link in Safari. Choose Share → Add to Home Screen, then
   open the installed icon. Wait for **Offline ready**.
2. Choose a private passphrase of at least 12 characters and repeat it.
   Tap **Create my library**. Keep the phrase somewhere private.
3. Try **Two sacrifices** from the desk. Choose **Discover routes**, open
   a step to inspect the payment, and save the investigation. Change a
   creature into a token and repeat. Compare its return opportunity.
4. Under **Library**, export an encrypted backup to On My iPhone. Keep the
   phrase separately. Off-device backups require the owner's discretion.
   Restore into an empty library by selecting the backup before entering
   its phrase. Never erase the only copy to test recovery.

Routine use is open, unlock, choose a question and search. **Update
knowledge** accepts independently authored observations. Include all
relevant abilities, one per line, and a unique label. Use the printed cost
comparison only for funding, never casting legality. **Find sacrifice
engines** screens for role matches and evaluates four candidates at a time.
The app does not search while suspended. After an interrupted search,
**Resume** starts the same question again. Interrupted updates retain the
last committed library. Reopen to re-enter uncommitted edits.

For a physical check install from Safari, switch to airplane mode, close
and reopen the Home Screen app. Run a new comparison, save it, lock the
phone, reopen and replay it. Try the example files from Files. Export
**Library → Check installation → Export device check**. Report whether
installation, offline start, search, Files selection and replay worked.
Never share the library, Files contents, backup, passwords or screenshots
of private work. An exported device check is diagnostic, not authentication.

## Developer reproduction

Use a clean checkout, Python 3.12 and project dependencies, Node 22
and the exact interpreter and browser dependencies from the compatibility
workflow. Build to a new temporary directory outside the checkout.

```sh
npm install --prefix "$RUNNER_TEMP/lab" --ignore-scripts --no-fund --no-audit pyodide@0.27.7 playwright@1.56.1
export NODE_PATH="$RUNNER_TEMP/lab/node_modules"
python mobile/build.py "$NODE_PATH/pyodide" "$RUNNER_TEMP/site"
"$RUNNER_TEMP/lab/node_modules/.bin/playwright" install --with-deps webkit chromium
node mobile/browser.cjs "$RUNNER_TEMP/site"
```

The build downloads interpreter packages with matching lockfile hashes.
Use the trusted build environment and check interpreter and dependency
licenses before distribution. Test servers use disposable loopback only.
An eventual approved test host must serve the static directory unmodified
with correct JS, WebAssembly and manifest media types, no redirects, cookies,
analytics, client-side injection or shared applications. Use HTTPS, deny
framing and allow worker WebAssembly on this dedicated origin. Do not serve
the Git checkout. No host is configured or activated here.

## Boundaries and limits

* The existing Python interpreter modules run in a dedicated WebAssembly
  worker, including their file inventory checks. Browser-inapplicable Unix
  modules have no operations. No provider publication API is exposed. Cost
  observations come from the tracked public canonical snapshot at build
  time. The browser uses only the reduced price table and pinned project
  observations. They establish neither current verification nor legality.
* A study is a conditional, finite cooperative search. Player choices can
  help reach a goal. Costs, priority, resolution and rechecks remain
  native. Review the omissions and required dependencies for each outcome.
  The Clue extension models the token result of investigating only. It
  cannot answer questions about listeners that specifically watch investigating.
* A source basis, issuer and authentication are not needed to run original
  hypotheses. The only mobile file study grants here cover exact project
  examples. Do not select protected, official or private files. The current
  private host policy remains independent. No complete official release,
  mixed provider snapshot, live grant or device custody is inferred.
* IndexedDB stores an authenticated encrypted snapshot. Passphrase-derived
  keys remain in memory during use. Lock, hiding or expiry drops references
  and terminates the worker. No promise of memory erasure, device-level
  isolation or protection from a compromised OS, malicious origin upgrade
  or passphrase guessing. A stale tab cannot overwrite a newer snapshot.
  A single device cannot independently detect a complete rollback to an
  old valid backup. The vault cannot authorize admission.
* Browser storage can be evicted. Recovery requires both the backup and
  phrase. No silent database reset, upload or sync. Schema 1 refuses
  unknown versions. A changed model requires a fresh calculation. Remove an
  observation to withdraw it and regenerate the assessment. Deleting a local
  vault cannot revoke copies of an exported backup. A service worker installs
  new assets together after checking their bytes and activates on client exit.
