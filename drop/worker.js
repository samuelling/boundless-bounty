// Boundless Bounty drop box: a write-only upload page behind a passphrase and an authenticator code.
// Files go to a private R2 bucket. Nothing here can list or read back what was uploaded.
import qrcode from 'qrcode-generator';

const SESSION_SECS = 2 * 3600, TICKET_SECS = 15 * 60, MAX_BYTES = 95 * 1024 * 1024;
const MAX_FAILS = 5, LOCK_SECS = 15 * 60;
const enc = new TextEncoder();
const B32 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';

const b32encode = (bytes) => { let bits = 0, val = 0, out = ''; for (const b of bytes) { val = (val << 8) | b; bits += 8; while (bits >= 5) { out += B32[(val >>> (bits - 5)) & 31]; bits -= 5; } } if (bits) out += B32[(val << (5 - bits)) & 31]; return out; };
const b32decode = (str) => { let bits = 0, val = 0; const out = []; for (const c of str.replace(/=+$/, '').toUpperCase()) { const i = B32.indexOf(c); if (i < 0) continue; val = (val << 5) | i; bits += 5; if (bits >= 8) { out.push((val >>> (bits - 8)) & 255); bits -= 8; } } return new Uint8Array(out); };
const b64url = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
async function hmac(keyBytes, msgBytes, hash = 'SHA-256') {
  const k = await crypto.subtle.importKey('raw', keyBytes, { name: 'HMAC', hash }, false, ['sign']);
  return new Uint8Array(await crypto.subtle.sign('HMAC', k, msgBytes));
}
const sha256 = async (s) => new Uint8Array(await crypto.subtle.digest('SHA-256', enc.encode(s)));
async function sameSecret(a, b) {            // compare without leaking where they differ
  const [x, y] = await Promise.all([sha256('cmp|' + a), sha256('cmp|' + b)]);
  let d = 0; for (let i = 0; i < x.length; i++) d |= x[i] ^ y[i]; return d === 0;
}
async function totp(secretBytes, counter) {  // RFC 6238: SHA-1, 6 digits, 30 s steps
  const msg = new Uint8Array(8); new DataView(msg.buffer).setUint32(4, counter);
  const h = await hmac(secretBytes, msg, 'SHA-1'), o = h[19] & 15;
  const bin = ((h[o] & 127) << 24) | (h[o + 1] << 16) | (h[o + 2] << 8) | h[o + 3];
  return String(bin % 1000000).padStart(6, '0');
}
async function matchTotp(secretB32, code, after = -1) {   // which time step the code belongs to, or -1
  const now = Math.floor(Date.now() / 30000), s = b32decode(secretB32);
  for (const c of [now, now - 1, now + 1]) if (c > after && await sameSecret(await totp(s, c), code)) return c;
  return -1;
}

// small signed tokens in cookies
const signKey = (env) => sha256('bb-drop-session|' + env.PASSPHRASE);
async function mint(env, kind, secs) { const exp = Math.floor(Date.now() / 1000) + secs; return exp + '.' + b64url(await hmac(await signKey(env), enc.encode(kind + '|' + exp))); }
async function valid(env, kind, tok) {
  if (!tok) return false; const [exp, sig] = tok.split('.'); if (!exp || !sig || +exp < Date.now() / 1000) return false;
  return sameSecret(sig, b64url(await hmac(await signKey(env), enc.encode(kind + '|' + exp))));
}
const cookies = (req) => Object.fromEntries((req.headers.get('cookie') || '').split(/;\s*/).filter(Boolean).map((c) => { const i = c.indexOf('='); return [c.slice(0, i), c.slice(i + 1)]; }));
const setCookie = (name, val, secs) => `${name}=${val}; Path=/; Max-Age=${secs}; HttpOnly; Secure; SameSite=Strict`;

// state kept beside the uploads, under _auth/
const getJson = async (env, key) => { const o = await env.BUCKET.get(key); return o ? o.json() : null; };
const putJson = (env, key, v) => env.BUCKET.put(key, JSON.stringify(v));
async function locked(env) { const f = await getJson(env, '_auth/fails.json'); return f && f.until > Date.now() ? Math.ceil((f.until - Date.now()) / 60000) : 0; }
async function fail(env) { const f = (await getJson(env, '_auth/fails.json')) || { n: 0, until: 0 }; f.n++; if (f.n >= MAX_FAILS) { f.until = Date.now() + LOCK_SECS * 1000; f.n = 0; } await putJson(env, '_auth/fails.json', f); }
const clearFails = (env) => env.BUCKET.delete('_auth/fails.json');

const HEAD = {
  'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff', 'referrer-policy': 'no-referrer',
  'x-robots-tag': 'noindex, nofollow', 'x-frame-options': 'DENY', 'strict-transport-security': 'max-age=31536000',
  'content-security-policy': "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
};
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const page = (body, status = 200, extra = {}) => new Response(`<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex"><title>Boundless Bounty · drop box</title><style>
  body{margin:0;min-height:100vh;display:grid;place-items:center;background:#15171b;color:#f3f1ec;font:17px/1.5 "Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif}
  main{width:min(560px,calc(100vw - 40px));padding:28px 0 60px} h1{font-weight:normal;font-size:24px;letter-spacing:.04em;margin:0 0 4px} p{margin:10px 0;color:rgba(243,241,236,.8)}
  label{display:block;margin:16px 0 6px;font-size:15px;color:rgba(243,241,236,.7)} input[type=password],input[type=text],textarea{width:100%;box-sizing:border-box;font:inherit;color:#15171b;background:#f3f1ec;border:0;border-radius:8px;padding:11px 12px}
  textarea{min-height:150px;font-family:ui-monospace,Menlo,monospace;font-size:14px} button{font:inherit;margin-top:18px;padding:10px 22px;border-radius:999px;border:0;background:#f3f1ec;color:#15171b;cursor:pointer}
  button.quiet{background:transparent;color:rgba(243,241,236,.7);border:1px solid rgba(243,241,236,.3)} .err{color:#ffb4a8} code{background:rgba(243,241,236,.12);padding:2px 6px;border-radius:5px;font-size:15px;word-break:break-all}
  #zone{margin-top:18px;border:2px dashed rgba(243,241,236,.35);border-radius:14px;padding:44px 20px;text-align:center;cursor:pointer;transition:background .2s} #zone.over{background:rgba(243,241,236,.1)}
  ul{list-style:none;padding:0;margin:16px 0} li{display:flex;gap:10px;align-items:baseline;padding:5px 0;border-bottom:1px solid rgba(243,241,236,.1);font-size:15px} li span:first-child{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap} .ok{color:#a8e6b0}.bad{color:#ffb4a8}.qr{background:#fff;padding:12px;border-radius:10px;display:inline-block;margin:8px 0} .qr svg{display:block}
  </style></head><body><main>${body}</main></body></html>`, { status, headers: { ...HEAD, ...extra } });

const signIn = (msg = '') => page(`<h1>Boundless Bounty</h1><p>A private drop box. Sign in to send files.</p>${msg ? `<p class="err">${esc(msg)}</p>` : ''}
  <form method="post" action="/login" autocomplete="off"><label for="p">Passphrase</label><input id="p" name="pass" type="password" required autofocus>
  <label for="c">6-digit code from your authenticator app <span style="opacity:.6">(leave empty the first time)</span></label><input id="c" name="code" type="text" inputmode="numeric" pattern="[0-9 ]*" maxlength="7" autocomplete="one-time-code">
  <button>Sign in</button></form>`, msg ? 401 : 200);

function enrollPage(secret, msg = '') {
  const uri = `otpauth://totp/${encodeURIComponent('Boundless Bounty:drop box')}?secret=${secret}&issuer=${encodeURIComponent('Boundless Bounty')}`;
  const qr = qrcode(0, 'M'); qr.addData(uri); qr.make();
  return page(`<h1>One-time setup</h1><p>This drop box asks for a second code each time, from an authenticator app (the Passwords app on an iPhone works, as do 1Password, Google Authenticator and others).</p>
  <p><b>1.</b> Scan this with your phone's camera, or <a style="color:#b9c6ff" href="${esc(uri)}">tap here</a> if you're on the phone itself.</p><div class="qr">${qr.createSvgTag({ cellSize: 5, margin: 0 })}</div>
  <p>Can't scan? Add it by hand with this key: <code>${secret.replace(/(.{4})/g, '$1 ').trim()}</code></p>
  <p><b>2.</b> Type the 6-digit code the app now shows.</p>${msg ? `<p class="err">${esc(msg)}</p>` : ''}
  <form method="post" action="/enroll" autocomplete="off"><input name="code" type="text" inputmode="numeric" pattern="[0-9 ]*" maxlength="7" required autofocus autocomplete="one-time-code"><button>Finish setup</button></form>`, msg ? 401 : 200);
}

const uploadPage = () => page(`<h1>Boundless Bounty</h1><p>Drop your files here: the days of writing, in whatever form they're in. Text files, Word or Pages documents, PDFs, photos, a zip of everything. They go somewhere private; nothing here can show them to anyone else.</p>
  <div id="zone" tabindex="0">Drag files here, or tap to choose them</div><input id="pick" type="file" multiple hidden><ul id="list"></ul>
  <label for="t">Or paste text straight in</label><textarea id="t" placeholder="Paste here…"></textarea><button id="send">Send this text</button>
  <p id="done" style="display:none" class="ok">Everything with a check mark has arrived safely. You can close this page whenever you like.</p>
  <form method="post" action="/logout"><button class="quiet">Sign out</button></form>
  <script>
  const zone=document.getElementById('zone'),pick=document.getElementById('pick'),list=document.getElementById('list');
  const row=(name)=>{const li=document.createElement('li'),a=document.createElement('span'),b=document.createElement('span');a.textContent=name;b.textContent='…';li.append(a,b);list.append(li);return b};
  function send(body,url,name,type){const s=row(name);return new Promise((res)=>{const x=new XMLHttpRequest();x.open('PUT',url);if(type)x.setRequestHeader('content-type',type);
    x.upload.onprogress=(e)=>{if(e.lengthComputable)s.textContent=Math.round(100*e.loaded/e.total)+'%'};
    x.onload=()=>{if(x.status===200){s.textContent='✓ received';s.className='ok';document.getElementById('done').style.display='block'}else{s.textContent=x.status===401?'signed out: reload and sign in again':x.status===413?'too big (95 MB limit per file)':'failed, try again';s.className='bad'}res()};
    x.onerror=()=>{s.textContent='failed, try again';s.className='bad';res()};x.send(body)})}
  async function files(fs){for(const f of fs)await send(f,'/up?name='+encodeURIComponent(f.name),f.name,f.type||'application/octet-stream')}
  zone.onclick=()=>pick.click();zone.onkeydown=(e)=>{if(e.key==='Enter'||e.key===' ')pick.click()};pick.onchange=()=>{files([...pick.files]);pick.value=''};
  ['dragenter','dragover'].forEach((n)=>addEventListener(n,(e)=>{e.preventDefault();zone.classList.add('over')}));['dragleave','drop'].forEach((n)=>addEventListener(n,(e)=>{e.preventDefault();zone.classList.remove('over')}));
  addEventListener('drop',(e)=>{if(e.dataTransfer&&e.dataTransfer.files.length)files([...e.dataTransfer.files])});
  document.getElementById('send').onclick=async()=>{const t=document.getElementById('t');if(!t.value.trim())return;await send(t.value,'/up?name=pasted.txt','pasted text ('+t.value.length+' characters)','text/plain; charset=utf-8');t.value=''};
  </script>`);

export default {
  async fetch(req, env) {
    const url = new URL(req.url), ck = cookies(req);
    if (!env.PASSPHRASE || env.PASSPHRASE.length < 12) return page('<h1>Not set up yet</h1><p>This drop box has no passphrase configured.</p>', 503);
    const sameOrigin = () => { const o = req.headers.get('origin'); return !o || o === url.origin; };
    const authed = await valid(env, 's', ck.bb_s);

    if (req.method === 'GET' && url.pathname === '/') return authed ? uploadPage() : signIn();

    if (req.method === 'POST' && url.pathname === '/login') {
      if (!sameOrigin()) return page('<p>Bad request.</p>', 403);
      const mins = await locked(env); if (mins) return signIn(`Too many wrong tries. Wait ${mins} minute${mins > 1 ? 's' : ''} and try again.`);
      const form = await req.formData(), pass = String(form.get('pass') || ''), code = String(form.get('code') || '').replace(/\D/g, '');
      if (!(await sameSecret(pass, env.PASSPHRASE))) { await fail(env); return signIn('That didn’t match. Check the passphrase and the code.'); }
      const en = await getJson(env, '_auth/totp.json');
      if (!en) {                                    // first sign-in: set up the authenticator
        let pend = await getJson(env, '_auth/pending.json');
        if (!pend) { pend = { secret: b32encode(crypto.getRandomValues(new Uint8Array(20))), created: Date.now() }; await putJson(env, '_auth/pending.json', pend); }
        const r = enrollPage(pend.secret); r.headers.append('set-cookie', setCookie('bb_e', await mint(env, 'e', TICKET_SECS), TICKET_SECS)); return r;
      }
      const step = code.length === 6 ? await matchTotp(en.secret, code, en.last) : -1;
      if (step < 0) { await fail(env); return signIn('That didn’t match. Check the passphrase and the code.'); }
      await putJson(env, '_auth/totp.json', { ...en, last: step }); await clearFails(env);
      return new Response(null, { status: 303, headers: { location: '/', 'set-cookie': setCookie('bb_s', await mint(env, 's', SESSION_SECS), SESSION_SECS), 'cache-control': 'no-store' } });
    }

    if (req.method === 'POST' && url.pathname === '/enroll') {
      if (!sameOrigin() || !(await valid(env, 'e', ck.bb_e))) return signIn('That setup page expired. Sign in again to restart it.');
      const mins = await locked(env); if (mins) return signIn(`Too many wrong tries. Wait ${mins} minute${mins > 1 ? 's' : ''} and try again.`);
      const pend = await getJson(env, '_auth/pending.json');
      if (!pend || await getJson(env, '_auth/totp.json')) return signIn('Setup is already done. Sign in with your passphrase and code.');
      const code = String((await req.formData()).get('code') || '').replace(/\D/g, ''), step = code.length === 6 ? await matchTotp(pend.secret, code) : -1;
      if (step < 0) { await fail(env); return enrollPage(pend.secret, 'That code didn’t match. Wait for the next one and try again.'); }
      await putJson(env, '_auth/totp.json', { secret: pend.secret, last: step, enrolled: new Date().toISOString() }); await env.BUCKET.delete('_auth/pending.json'); await clearFails(env);
      const h = new Headers({ location: '/', 'cache-control': 'no-store' });
      h.append('set-cookie', setCookie('bb_s', await mint(env, 's', SESSION_SECS), SESSION_SECS)); h.append('set-cookie', setCookie('bb_e', '', 0));
      return new Response(null, { status: 303, headers: h });
    }

    if (req.method === 'PUT' && url.pathname === '/up') {
      if (!authed || !sameOrigin()) return new Response('signed out', { status: 401 });
      const len = +req.headers.get('content-length'); if (!len) return new Response('empty', { status: 400 }); if (len > MAX_BYTES) return new Response('too big', { status: 413 });
      const raw = (url.searchParams.get('name') || 'file').normalize('NFC');
      const safe = raw.replace(/[\\/\u0000-\u001f]/g, '_').replace(/^\.+/, '_').slice(-140) || 'file';
      const now = new Date(), key = `uploads/${now.toISOString().slice(0, 10)}/${now.getTime()}-${b32encode(crypto.getRandomValues(new Uint8Array(3)))}-${safe}`;
      await env.BUCKET.put(key, req.body, { httpMetadata: { contentType: req.headers.get('content-type') || 'application/octet-stream' }, customMetadata: { original: raw.slice(0, 300), received: now.toISOString() } });
      return new Response('ok', { status: 200, headers: { 'cache-control': 'no-store' } });
    }

    if (req.method === 'POST' && url.pathname === '/logout') return new Response(null, { status: 303, headers: { location: '/', 'set-cookie': setCookie('bb_s', '', 0) } });
    return page('<h1>Not here</h1><p><a style="color:#b9c6ff" href="/">Back to the drop box</a></p>', 404);
  },
};
