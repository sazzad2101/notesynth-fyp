"""
Small stand-alone web pages served by the API (not Streamlit), for things a Streamlit page
can't do well:

  /present/{code}     the join code across the WHOLE screen (browser Fullscreen API) for the
                      classroom projector, with a QR code that opens NoteSynth's join screen
  /passkey/register   add a passkey (WebAuthn needs to run as a top-level page)
  /passkey/login      sign in with a passkey, then hand the sign-in back to the interface
  /export/{token}     10 Nov: the emailed "download my data" link - a page with a Download button (opening the link
                      doesn't use a download; email security scanners open links to check them)
"""
import html
import io
import json

BASE_CSS = """
:root{--bg:#f7f7f5;--fg:#1f2328;--muted:#6b7280;--card:#fff;--line:#e5e7eb;--pri:#2f6690}
@media (prefers-color-scheme: dark){:root{--bg:#15171a;--fg:#e8e8e6;--muted:#9aa0a6;--card:#1d2024;--line:#2e3238;--pri:#6aa6d4}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:440px;margin:12vh auto;padding:28px;background:var(--card);border:1px solid var(--line);border-radius:14px}
h1{font-size:1.35rem;margin:0 0 6px}p{color:var(--muted);line-height:1.55}
button{background:var(--pri);color:#fff;border:0;border-radius:9px;padding:11px 18px;font-size:1rem;cursor:pointer;width:100%}
button:disabled{opacity:.6}input{width:100%;padding:10px;border:1px solid var(--line);border-radius:8px;
background:var(--bg);color:var(--fg);font-size:1rem;margin:4px 0 14px}
.msg{margin-top:14px;font-size:.95rem}.ok{color:#2e7d32}.err{color:#c62828}a{color:var(--pri)}
"""

B64_JS = """
const b64u = {
  toBuf: s => { s = s.replace(/-/g,'+').replace(/_/g,'/'); while (s.length % 4) s += '=';
                return Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer; },
  fromBuf: b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\\+/g,'-').replace(/\\//g,'_').replace(/=+$/,'')
};
async function post(path, body) {
  const r = await fetch(path, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || ('Error ' + r.status));
  return j;
}
function say(text, cls) { const m = document.getElementById('msg'); m.className = 'msg ' + cls; m.innerHTML = text; }
if (!window.PublicKeyCredential) { window.addEventListener('load', () =>
  say('This browser does not support passkeys. Try Safari, Chrome or Edge.', 'err')); }
"""


def present_page(code: str, class_name: str, ui_url: str) -> str:
    import segno
    join_url = f"{ui_url}/?join={code}"
    buf = io.BytesIO()
    segno.make(join_url, error="m").save(buf, kind="svg", scale=10, border=2, dark="#111", light="#fff", xmldecl=False, omitsize=True)
    qr = buf.getvalue().decode()
    c, n, u = html.escape(code), html.escape(class_name), html.escape(ui_url)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Join {c} · NoteSynth</title>
<style>
html,body{{margin:0;height:100%;background:#0f1215;color:#f4f4f2;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}}
.stage{{height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3vh;text-align:center;padding:2vh 4vw}}
.cls{{font-size:clamp(18px,3.4vw,44px);color:#b8c4ce}}
.code{{font-family:"IBM Plex Mono",ui-monospace,Menlo,Consolas,monospace;font-weight:600;letter-spacing:.06em;
font-size:min(17vw,30vh);line-height:1}}
.row{{display:flex;align-items:center;gap:4vw;flex-wrap:wrap;justify-content:center}}
.qr svg{{display:block;width:min(24vh,30vw);height:min(24vh,30vw);border-radius:10px;background:#fff}}
.how{{font-size:clamp(14px,1.8vw,24px);color:#b8c4ce;text-align:left;line-height:1.6;max-width:36ch}}
.how b{{color:#f4f4f2}}
#fs{{position:fixed;top:16px;right:16px;background:#2f6690;color:#fff;border:0;border-radius:9px;padding:10px 16px;
font-size:15px;cursor:pointer}}
:fullscreen #fs{{display:none}}
</style></head><body>
<button id="fs" title="Full screen (F)">⛶ Full screen</button>
<div class="stage">
  <div class="cls">{n}</div>
  <div class="code">{c}</div>
  <div class="row">
    <div class="qr" aria-label="QR code to join">{qr}</div>
    <div class="how">Scan the QR code, or open <b>{u}</b> and choose <b>Join a class</b>, then enter the code.</div>
  </div>
</div>
<script>
const toggle = () => document.fullscreenElement ? document.exitFullscreen()
                                                 : document.documentElement.requestFullscreen().catch(()=>{{}});
document.getElementById('fs').onclick = toggle;
document.addEventListener('keydown', e => {{ if (e.key === 'f' || e.key === 'F') toggle(); }});
</script></body></html>"""


# ------------------------------------------------------------------ passkey pages in NoteSynth's look (17 Nov)
# The same liquid glass as the sign-in screen: the default "Mist" background, Cormorant Garamond, a glass card,
# graphite pill buttons and NoteSynth's own fingerprint / key icon in a glass tile (ui/icons.py). Light only, like
# the home page and sign-in page. Sample: Claude outputs/passkey-signin-sample.html (approved 17 Nov).
GLASS_CSS = """
:root{--fg:#1f2328;--muted:#5b6068;--glass:rgba(255,255,255,.36);--glass2:rgba(255,255,255,.62);--edge:rgba(255,255,255,.78);
--shine:inset 0 1px 1px rgba(255,255,255,.95),inset 0 -1px 1px rgba(255,255,255,.35),inset 0 0 20px rgba(255,255,255,.16);
--drop:0 10px 30px rgba(20,30,50,.10);--blur:blur(16px) saturate(175%) brightness(1.04);color-scheme:light}
*{box-sizing:border-box}
html{min-height:100%;background:radial-gradient(58vmax 58vmax at -5% -10%,rgba(201,216,234,.95),rgba(201,216,234,0) 62%),
radial-gradient(58vmax 58vmax at 105% 110%,rgba(234,220,203,.95),rgba(234,220,203,0) 62%),
linear-gradient(135deg,#eef1f6,#e7eef2 45%,#f1ede7) fixed;background-color:#edf0f3}
body{margin:0;color:var(--fg);font-family:"Cormorant Garamond",Garamond,Georgia,serif;font-variant-numeric:lining-nums;
padding:clamp(18px,6vh,64px) 16px 32px}
.col{max-width:440px;margin:0 auto}
.pill{display:inline-flex;align-items:center;gap:.4em;font:inherit;font-size:1.02rem;font-weight:500;color:var(--fg);
text-decoration:none;background:linear-gradient(180deg,rgba(255,255,255,.9),rgba(255,255,255,.55));border:1px solid var(--edge);
border-radius:999px;padding:7px 15px;box-shadow:inset 0 1px 0 #fff,0 3px 9px rgba(20,30,50,.09)}
.brand{font-size:2rem;font-weight:600;line-height:1.1;margin:22px 0 2px;letter-spacing:.01em}
.tag{color:var(--muted);font-weight:600;font-size:1rem;margin:0 0 20px}
.card{background:var(--glass);-webkit-backdrop-filter:var(--blur);backdrop-filter:var(--blur);border:1px solid var(--edge);
border-radius:22px;box-shadow:var(--shine),var(--drop);padding:24px 22px 20px}
.tile{width:58px;height:58px;border-radius:17px;display:grid;place-items:center;position:relative;
background:linear-gradient(160deg,rgba(255,255,255,.9),rgba(255,255,255,.4));border:1px solid rgba(255,255,255,.95);
box-shadow:inset 0 1.5px 1px rgba(255,255,255,.9),0 4px 12px rgba(40,30,80,.16)}
.tile svg{width:34px;height:34px}
.tile.wait::after{content:"";position:absolute;inset:-7px;border-radius:22px;border:2px solid hsl(272 55% 56% / .55);
animation:ring 2.4s ease-out infinite}
@keyframes ring{0%{transform:scale(.92);opacity:1}60%,100%{transform:scale(1.18);opacity:0}}
h1{font-size:1.75rem;font-weight:600;line-height:1.15;margin:16px 0 6px}
p{font-size:1.1rem;line-height:1.5;color:var(--muted);margin:0 0 18px;font-weight:500}
.go{width:100%;display:flex;align-items:center;justify-content:center;gap:.5em;font:inherit;font-size:1.15rem;font-weight:600;
color:#fff;background:linear-gradient(180deg,#45464a,#202124);border:1px solid transparent;border-radius:999px;padding:11px 18px;
box-shadow:inset 0 1px 0 rgba(255,255,255,.3),0 6px 16px rgba(32,33,36,.26);cursor:pointer;position:relative;overflow:hidden;
transition:transform .18s cubic-bezier(.3,1.5,.5,1)}
.go:hover:not(:disabled){transform:translateY(-1px)}.go:active:not(:disabled){transform:scale(.97)}
.go svg{width:1.15em;height:1.15em}
.go:disabled{opacity:.78;cursor:default}
.go.sweep::after{content:"";position:absolute;inset:0;transform:translateX(-100%);
background:linear-gradient(100deg,transparent 30%,rgba(255,255,255,.32) 50%,transparent 70%);animation:sweep 3.6s ease-in-out infinite}
@keyframes sweep{0%{transform:translateX(-100%)}45%,100%{transform:translateX(100%)}}
.msg{margin:14px 0 0;font-size:1.05rem;line-height:1.45;font-weight:500;border-radius:14px;padding:10px 13px;
background:var(--glass2);border:1px solid var(--edge);box-shadow:var(--shine)}
.msg:empty{display:none}
.msg.err{color:#b42318;background:rgba(255,232,229,.75)}.msg.ok{color:#1f7a4d}
.alt{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-top:18px;padding-top:14px;
border-top:1px solid rgba(127,127,127,.18);font-size:1.02rem;color:var(--muted);font-weight:500}
a{color:var(--fg)}.alt a{font-weight:600;text-underline-offset:3px}
.foot{display:flex;gap:.45em;align-items:flex-start;margin:16px 4px 0;font-size:.98rem;color:var(--muted);font-weight:500;line-height:1.4}
.foot svg{flex:none;width:1.05em;height:1.05em;margin-top:.15em}
label{font-size:1.02rem;font-weight:600}
input{width:100%;font:inherit;font-size:1.08rem;color:var(--fg);background:var(--glass2);border:1px solid var(--edge);border-radius:12px;
padding:9px 12px;margin:4px 0 16px;box-shadow:var(--shine)}
:focus-visible{outline:2px solid #202124;outline-offset:2px}
@media (max-width:480px){.brand{font-size:1.75rem;margin-top:16px}.card{padding:20px 18px 18px}}
@media (prefers-reduced-motion:reduce){.tile.wait::after,.go.sweep::after{animation:none}}
"""

_GLASS_SVG = """<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<linearGradient id="gl" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="hsl(272 55% 58%)"/><stop offset="1" stop-color="hsl(272 55% 36%)"/></linearGradient>
<linearGradient id="gk" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="hsl(150 55% 46%)"/><stop offset="1" stop-color="hsl(150 60% 30%)"/></linearGradient>
<symbol id="finger" viewBox="0 0 24 24"><path fill="none" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" d="M4.6 9.4a8 8 0 0 1 14.8 0M7.2 18a14 14 0 0 1-1.1-5.4 5.9 5.9 0 0 1 11.8 0v.6M12 12.4v1.4c0 2.9.9 5.3 2.3 7.2M9 13c0 2.7.6 5.3 1.9 7.7M17.7 16.4c-.2 1.5-.6 2.9-1.2 4.1"/></symbol>
<symbol id="key" viewBox="0 0 24 24"><g fill="none" stroke-width="1.7" stroke-linecap="round"><circle cx="8" cy="15.5" r="4.2"/><path d="M11.2 12.6 20 3.8M16.6 7.2l2.6 2.6M14.4 9.4l2 2"/></g></symbol>
<symbol id="check" viewBox="0 0 24 24"><path fill="none" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" d="m5.5 12.5 4.2 4.2 8.8-9.4"/></symbol>
<symbol id="lock" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><rect x="5" y="10.4" width="14" height="10" rx="2.2"/><path d="M8.2 10.4V7.6a3.8 3.8 0 0 1 7.6 0v2.8"/></g></symbol>
</defs></svg>"""

GLASS_JS = """
function busy(on, label) {
  const b = document.getElementById('go'), t = document.getElementById('tile');
  b.disabled = on; b.classList.toggle('sweep', on); t.classList.toggle('wait', on);
  document.getElementById('golabel').textContent = label;
}
function done(title, text, label) {
  const t = document.getElementById('tile'); t.classList.remove('wait');
  t.innerHTML = '<svg stroke="url(#gk)"><use href="#check"/></svg>';
  document.getElementById('title').textContent = title;
  document.getElementById('lead').textContent = text;
  if (label) { busy(true, label); document.getElementById('tile').classList.remove('wait'); }
}
"""


def _glass_page(title: str, back_href: str, back_label: str, card: str, foot: str, script: str) -> str:
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>{html.escape(title)} · NoteSynth</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&display=swap" rel="stylesheet">
<style>{GLASS_CSS}</style></head><body>{_GLASS_SVG}<main class="col">
<a class="pill" href="{html.escape(back_href, quote=True)}">← {html.escape(back_label)}</a>
<div class="brand">NoteSynth</div>
<div class="tag">One complete set of class notes, built from everyone's</div>
<div class="card">{card}</div>
<div class="foot"><svg aria-hidden="true"><use href="#lock"/></svg><span>{foot}</span></div>
</main><script>{B64_JS}{GLASS_JS}{script}</script></body></html>"""


def passkey_register_page(code: str, ui_url: str) -> str:
    js_code = json.dumps(code).replace("</", "<\\/")
    card = """<div class="tile" id="tile"><svg stroke="url(#gl)" aria-hidden="true"><use href="#key"/></svg></div>
<h1 id="title">Add a passkey</h1>
<p id="lead">Next time, sign in with Touch ID, your phone or a security key instead of your password.</p>
<label for="name">Name for this passkey</label>
<input id="name" value="This Mac" maxlength="100">
<button class="go" id="go"><svg stroke="currentColor" aria-hidden="true"><use href="#finger"/></svg><span id="golabel">Create passkey</span></button>
<div id="msg" class="msg" role="status" aria-live="polite"></div>"""
    script = f"""
const CODE = {js_code};
document.getElementById('go').onclick = async () => {{
  busy(true, 'Waiting for your device…'); say('Follow the prompt from your browser.', '');
  try {{
    const o = await post('/passkey/register/options', {{code: CODE}});
    const pk = o.options;
    pk.challenge = b64u.toBuf(pk.challenge);
    pk.user.id = b64u.toBuf(pk.user.id);
    (pk.excludeCredentials || []).forEach(c => c.id = b64u.toBuf(c.id));
    const cred = await navigator.credentials.create({{publicKey: pk}});
    const r = cred.response;
    const credential = {{id: cred.id, rawId: b64u.fromBuf(cred.rawId), type: cred.type,
      authenticatorAttachment: cred.authenticatorAttachment || undefined,
      clientExtensionResults: cred.getClientExtensionResults ? cred.getClientExtensionResults() : {{}},
      response: {{clientDataJSON: b64u.fromBuf(r.clientDataJSON), attestationObject: b64u.fromBuf(r.attestationObject),
                 transports: r.getTransports ? r.getTransports() : []}}}};
    await post('/passkey/register/verify', {{code: CODE, challenge_id: o.challenge_id, credential,
                                            name: document.getElementById('name').value}});
    busy(false, 'Create passkey');
    done('Passkey added', 'You can close this tab and go back to NoteSynth.');
    document.getElementById('go').style.display = 'none';
    document.getElementById('name').disabled = true;
    say('Next time, choose "Sign in with a passkey" on the sign-in page.', 'ok');
  }} catch (e) {{
    busy(false, 'Try again');
    say(e.name === 'NotAllowedError' ? 'Cancelled or timed out. Press <b>Try again</b>.' : e.message, 'err');
  }}
}};"""
    return _glass_page("Add a passkey", ui_url, "Back to NoteSynth", card,
                       "Only a public key is stored on NoteSynth, nothing secret.", script)


def passkey_login_page(ui_url: str) -> str:
    signin = f"{ui_url.rstrip('/')}/?signin=1"
    card = f"""<div class="tile" id="tile"><svg stroke="url(#gl)" aria-hidden="true"><use href="#finger"/></svg></div>
<h1 id="title">Sign in with a passkey</h1>
<p id="lead">Use Touch ID, Face ID, Windows Hello, your phone or a security key: wherever you saved your NoteSynth passkey.</p>
<button class="go" id="go"><svg stroke="currentColor" aria-hidden="true"><use href="#finger"/></svg><span id="golabel">Use my passkey</span></button>
<div id="msg" class="msg" role="status" aria-live="polite"></div>
<div class="alt" id="alt"><span>No passkey on this device?</span><a href="{html.escape(signin, quote=True)}">Sign in with password</a></div>"""
    script = """
async function run() {
  busy(true, 'Waiting for your device…');
  say('Follow the prompt from your browser. Passkey on another phone? Scan the QR code it shows.', '');
  try {
    const o = await post('/passkey/login/options', {});
    const pk = o.options;
    pk.challenge = b64u.toBuf(pk.challenge);
    (pk.allowCredentials || []).forEach(c => c.id = b64u.toBuf(c.id));
    const cred = await navigator.credentials.get({publicKey: pk});
    const r = cred.response;
    const credential = {id: cred.id, rawId: b64u.fromBuf(cred.rawId), type: cred.type,
      authenticatorAttachment: cred.authenticatorAttachment || undefined,
      clientExtensionResults: cred.getClientExtensionResults ? cred.getClientExtensionResults() : {},
      response: {clientDataJSON: b64u.fromBuf(r.clientDataJSON), authenticatorData: b64u.fromBuf(r.authenticatorData),
                 signature: b64u.fromBuf(r.signature), userHandle: r.userHandle ? b64u.fromBuf(r.userHandle) : null}};
    const res = await post('/passkey/login/verify', {challenge_id: o.challenge_id, credential, tz: (Intl.DateTimeFormat().resolvedOptions().timeZone || '')});
    say('', '');
    done("You're signed in", 'Welcome back. Taking you to your classes.', 'Opening NoteSynth…');
    document.getElementById('alt').style.display = 'none';
    setTimeout(() => { location.href = res.redirect; }, 700);
  } catch (e) {
    busy(false, 'Try again');
    say(e.name === 'NotAllowedError' ? 'Cancelled or timed out. Press <b>Try again</b>, or sign in with your password.'
                                     : e.message, 'err');
  }
}
document.getElementById('go').onclick = run;"""
    return _glass_page("Sign in with a passkey", signin, "Back to sign in", card,
                       "Your passkey never leaves your device. NoteSynth only keeps its public key.", script)


def live_screen_page(token: str) -> str:
    """Live questions on the projector: the questions with their 'me too' counts, refreshed every 3 s.
    Nothing about who asked. Opens from the lecturer's Live questions page."""
    t = json.dumps(token).replace("</", "<\\/")      # (5 Nov) a crafted address can't close the script
    return """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Live questions · NoteSynth</title>
<style>
html,body{margin:0;min-height:100%;background:#0f1215;color:#f4f4f2;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.top{display:flex;align-items:baseline;gap:18px;padding:3vh 4vw 1vh}
.cls{font-size:clamp(18px,2.6vw,34px);color:#b8c4ce}.live{font-size:clamp(14px,1.6vw,20px);color:#ff6b6b;font-weight:600}
.live:before{content:"";display:inline-block;width:.6em;height:.6em;border-radius:50%;background:#ff6b6b;margin-right:.45em;
  animation:p 1.6s infinite}@keyframes p{50%{opacity:.35}}
ol{list-style:none;margin:0;padding:1vh 4vw 6vh}
li{display:flex;gap:2.2vw;align-items:flex-start;padding:2.1vh 0;border-bottom:1px solid #262b31;
  font-size:clamp(20px,2.6vw,40px);line-height:1.35}
.n{flex:none;min-width:3.2em;text-align:center;font-weight:700;color:#0f1215;background:#e8ebee;border-radius:12px;
  padding:.15em .3em;font-size:.8em}
.n small{display:block;font-size:.45em;font-weight:600;letter-spacing:.04em;color:#4a515c}
.hid{color:#7f8792;font-style:italic}
li.done{opacity:.55}.ans{font-style:normal;font-size:.55em;color:#5fd3a6;vertical-align:middle}
#pulse{margin:0 4vw 1vh;padding:1.6vh 1.6vw;background:#1b2026;border-radius:12px;font-size:clamp(16px,1.8vw,26px)}
#pulse .bar{height:14px;border-radius:7px;background:#eb6834;overflow:hidden;margin:1vh 0}#pulse .bar i{display:block;height:100%;background:#3987e5}
.empty{padding:10vh 4vw;color:#8e96a0;font-size:clamp(18px,2.4vw,32px)}
#fs{position:fixed;top:16px;right:16px;background:#2f6690;color:#fff;border:0;border-radius:9px;padding:10px 16px;
  font-size:15px;cursor:pointer}:fullscreen #fs{display:none}
@media (prefers-reduced-motion:reduce){.live:before{animation:none}}
</style></head><body>
<button id="fs" title="Full screen (F)">&#x26F6; Full screen</button>
<div class="top"><div class="cls" id="cls">Live questions</div><div class="live" id="live">Live</div></div>
<div id="pulse" style="display:none"></div><ol id="list"></ol><div class="empty" id="empty">Questions will appear here. Students: open NoteSynth &rarr; Live questions.</div>
<script>
const TOKEN = """ + t + """;
const esc = s => s.replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
async function load() {
  try {
    const r = await fetch('/live-screen/' + encodeURIComponent(TOKEN) + '/data');
    if (!r.ok) throw 0;
    const d = await r.json();
    document.getElementById('cls').textContent = d.code + ' · ' + d.name;
    document.getElementById('live').style.display = d.live ? '' : 'none';
    const qs = d.questions || [];
    document.getElementById('empty').textContent = d.live
      ? 'Questions will appear here. Students: open NoteSynth → Live questions.'
      : 'This live session has ended. Its questions have been deleted.';
    document.getElementById('empty').style.display = qs.length ? 'none' : '';
    document.getElementById('list').innerHTML = qs.map(q =>
      '<li' + (q.answered ? ' class="done"' : '') + '><span class="n">' + q.votes + '<small>ME TOO</small></span>' + (q.flagged
        ? '<span class="hid">Hidden &middot; may contain inappropriate words</span>'
        : '<span>' + esc(q.text) + (q.answered ? ' <em class="ans">&#10003; answered</em>' : '') + '</span>') + '</li>').join('');
    const p = d.pulse, pe = document.getElementById('pulse');
    if (p) { const t = p.got + p.lost, g = t ? Math.round(100 * p.got / t) : 0;
      pe.style.display = ''; pe.innerHTML = '<b>' + esc(p.prompt) + '</b><div class="bar"><i style="width:' + g +
        '%"></i></div><span>' + p.got + ' got it &middot; ' + p.lost + ' lost</span>'; }
    else pe.style.display = 'none';
  } catch (e) {}
}
load(); setInterval(load, 3000);
const toggle = () => document.fullscreenElement ? document.exitFullscreen()
                                                 : document.documentElement.requestFullscreen().catch(()=>{});
document.getElementById('fs').onclick = toggle;
document.addEventListener('keydown', e => { if (e.key === 'f' || e.key === 'F') toggle(); });
</script></body></html>"""


def export_page(info: dict | None, error: str, ui_url: str) -> str:
    """The page behind the emailed data-download link."""
    if not info or not info.get("ok"):
        msg = error or ("This link has been used 3 times or is more than 7 days old." if info else "")
        body = (f"<h1>This download link doesn't work any more</h1><p>{html.escape(msg)}</p>"
                f"<p>You can ask for a new copy of your data in NoteSynth: Profile &amp; security &rarr; Download my "
                f"data.</p><p><a href=\"{html.escape(ui_url, quote=True)}\">Open NoteSynth</a></p>")
    else:
        left = info["downloads_left"]
        body = (f"<h1>Your NoteSynth data</h1><p>A ZIP file ({html.escape(info['size'])}) with your notes, photos, "
                f"files, personal notes, chats, questions, your classes' notes and your account details. Open "
                f"<b>Open me.html</b> inside it to read everything in your browser.</p>"
                f"<p>{left} download{'s' if left != 1 else ''} left on this link.</p>"
                f"<form method=\"post\"><button type=\"submit\">Download my data</button></form>"
                f"<p class=\"msg\">Keep this link to yourself - anyone with it can download your data.</p>")
    return (f"<!doctype html><html><head><meta charset=\"utf-8\"><meta name=\"viewport\" "
            f"content=\"width=device-width,initial-scale=1\"><meta name=\"robots\" content=\"noindex\">"
            f"<meta name=\"referrer\" content=\"no-referrer\"><title>Your NoteSynth data</title>"
            f"<style>{BASE_CSS}</style></head><body><div class=\"wrap\">{body}</div></body></html>")
