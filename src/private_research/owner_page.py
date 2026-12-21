"""No server. Supply these response headers and HTML only from the pinned private host."""
from html import escape
import json
import secrets


def render(view):
    nonce = secrets.token_hex(24)
    headers = {
        'Content-Type': 'text/html; charset=utf-8',
        'Cache-Control': 'no-store',
        'Referrer-Policy': 'no-referrer',
        'X-Content-Type-Options': 'nosniff',
        'Content-Security-Policy': (
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; "
            f"script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'"),
    }
    # Use escaped JSON in a text element. Untrusted scope fields never enter script.
    payload = escape(json.dumps(view, sort_keys=True, indent=2))
    scope = escape(json.dumps(view['scope'], sort_keys=True, indent=2))
    page = f"""<!doctype html>
<html lang="en"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Private review · MTG Lab</title>
<style nonce="{nonce}">
body {{font: 17px system-ui; margin: 1rem auto; padding: 1rem; max-width: 40rem}}
pre {{white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem; background: #f3f5f8}}
button {{display:block; width:100%; margin: .7rem 0; min-height:48px; font:inherit}}
</style>
<h1>Review test batches</h1>
<p>Isolated exercise using original fixtures only.</p>
<p>{escape(view['origin'])} · Owner only</p>
<p>One approval covers the listed batches through the stated expiry and limits.
No Oracle, gameplay or export permission follows.</p>
<pre>{scope}</pre>
<p id="expiry"></p>
<button value="approve">Approve with passkey</button>
<button value="reject">Reject with passkey</button>
<button value="cancel">Cancel review</button>
<p role="status" id="result"></p>
<div id="payload" hidden>{payload}</div>
<script nonce="{nonce}">
'use strict';
const view = JSON.parse(document.getElementById('payload').textContent);
const result = document.getElementById('result');
const buttons = document.querySelectorAll('button');
const date = seconds => new Date(1000 * seconds).toISOString();
document.getElementById('expiry').textContent =
  'Grant expires ' + date(view.scope.expires) + '. Review expires ' + date(view.until) + '.';
const send = async (decision, response) => {{
  const answer = await fetch('/decision', {{
    method:'POST', cache:'no-store', credentials:'same-origin', redirect:'error',
    headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{review:view.review, decision, response}})
  }});
  if (!answer.ok) throw new Error();
}};
for (const button of buttons) button.onclick = async () => {{
  for (const b of buttons) b.disabled = true;
  const choice = button.value;
  if (location.origin !== view.origin || window.top !== window.self) {{
    result.textContent = 'Wrong origin or embedded review. No decision sent.';
    return;
  }}
  let credential = null;
  try {{
    if (choice !== 'cancel') {{
      const publicKey = PublicKeyCredential.parseRequestOptionsFromJSON(view.choices[choice]);
      credential = (await navigator.credentials.get({{publicKey}})).toJSON();
    }}
  }} catch {{
    result.textContent = 'Passkey unavailable or cancelled. Check review status.';
    try {{ await send('cancel', null); }} catch {{}}
    return;
  }}
  try {{
    await send(choice, credential);
    result.textContent = 'Review recorded. Decision was ' + choice + '.';
  }} catch {{
    result.textContent = 'Delivery uncertain. Check host status before starting another review.';
  }}
}};
</script></html>"""
    return headers, page
