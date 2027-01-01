/* RAKU accounts: Google sign-in through Firebase, the sign-in popup, and the button in the top bar.
   Other scripts read window.RAKU.user and listen for the "raku-auth" event. */
import { FIREBASE } from './auth-config.js?v=2';

const SDK = 'https://www.gstatic.com/firebasejs/11.0.2/';
const PREVIEW = !FIREBASE && /^(localhost|127\.0\.0\.1)$/.test(location.hostname);
const RAKU = window.RAKU = { user: null, ready: false, signIn, signOut, gate };
let fb = null;

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const emit = () => { RAKU.ready = true; paintButton(); document.dispatchEvent(new CustomEvent('raku-auth', {detail: RAKU.user})); };

/* ---------- top-bar button ---------- */
const slot = document.createElement('span');
slot.className = 'acct';
document.querySelector('.tclock')?.appendChild(slot);
function paintButton() {
  const u = RAKU.user;
  slot.innerHTML = u
    ? `<button class="who" id="acctBtn" aria-haspopup="true" aria-expanded="false" title="${esc(u.email || '')}">${u.photo ? `<img src="${esc(u.photo)}" alt="" referrerpolicy="no-referrer">` : `<i>${esc((u.name || u.email || '?')[0].toUpperCase())}</i>`}<span>${esc((u.name || u.email || '').split(' ')[0])}</span></button>
       <div class="acctmenu" id="acctMenu" hidden><div class="am-who">${esc(u.name || '')}<small>${esc(u.email || '')}</small></div><button id="acctOut">Sign out</button></div>`
    : `<button class="signin" id="acctBtn">Sign in</button>`;
}
document.addEventListener('click', e => {
  const b = e.target.closest('#acctBtn, #acctOut');
  const menu = document.getElementById('acctMenu');
  if (!b) { if (menu && !e.target.closest('#acctMenu')) { menu.hidden = true; document.getElementById('acctBtn')?.setAttribute('aria-expanded', 'false'); } return; }
  if (b.id === 'acctOut') { signOut(); return; }
  if (!RAKU.user) { gate(); return; }
  menu.hidden = !menu.hidden; b.setAttribute('aria-expanded', String(!menu.hidden));
});

/* ---------- sign-in popup ---------- */
const dlg = document.createElement('dialog');
dlg.className = 'gate';
document.body.appendChild(dlg);
function gate(reason) {
  const count = window.RAKU_TOTAL ? window.RAKU_TOTAL.toLocaleString() : 'every';
  const ready = !!FIREBASE || PREVIEW;
  dlg.innerHTML = `<form method="dialog" class="gx"><button class="x" value="no" aria-label="Close">✕</button></form>
    <div class="glogo" aria-hidden="true">落</div>
    <h3>${esc(reason || 'Create a free account to keep going')}</h3>
    <p>Members see all ${esc(count)} live lots, every filter and sort, and the Yahoo JP, Buyee and ZenMarket links on each listing.</p>
    <button class="gbtn" id="gGo" ${ready ? '' : 'disabled'}>
      <svg viewBox="0 0 48 48" width="18" height="18" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.9 1.2 8 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/><path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.9 1.2 8 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/><path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-7.9l-6.5 5C9.5 39.6 16.2 44 24 44z"/><path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/></svg>
      ${ready ? (PREVIEW ? 'Continue with Google (preview test)' : 'Continue with Google') : 'Sign-in is being set up'}</button>
    <p class="fine">Free. Your Google name and email are used only to sign you in.</p>
    <p class="gerr" id="gErr" role="alert"></p>`;
  dlg.querySelector('#gGo').onclick = async () => {
    try { await signIn(); dlg.close(); }
    catch (err) { dlg.querySelector('#gErr').textContent = err?.code === 'auth/popup-closed-by-user' ? 'Sign-in window closed. Try again.' : 'Sign-in failed: ' + (err?.message || err); }
  };
  if (!dlg.open) dlg.showModal();
}
dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });  // click outside closes

/* ---------- sign-in plumbing ---------- */
const PKEY = 'raku_preview_user';
async function signIn() {
  if (PREVIEW) { RAKU.user = {name: 'Preview Tester', email: 'preview@localhost', photo: ''}; localStorage.setItem(PKEY, JSON.stringify(RAKU.user)); emit(); return; }
  if (!fb) throw new Error('sign-in is not connected yet');
  await fb.signInWithPopup(fb.auth, new fb.GoogleAuthProvider());
}
async function signOut() {
  if (PREVIEW) { localStorage.removeItem(PKEY); RAKU.user = null; emit(); return; }
  if (fb) await fb.signOut(fb.auth);
}

if (PREVIEW) {
  try { RAKU.user = JSON.parse(localStorage.getItem(PKEY)); } catch { RAKU.user = null; }
  emit();
} else if (FIREBASE) {
  try {
    const [{ initializeApp }, a] = await Promise.all([import(SDK + 'firebase-app.js'), import(SDK + 'firebase-auth.js')]);
    const auth = a.getAuth(initializeApp(FIREBASE));
    fb = { auth, signInWithPopup: a.signInWithPopup, signOut: a.signOut, GoogleAuthProvider: a.GoogleAuthProvider };
    a.onAuthStateChanged(auth, u => {
      RAKU.user = u ? { uid: u.uid, name: u.displayName, email: u.email, photo: u.photoURL } : null;
      emit();
    });
  } catch (err) { console.warn('RAKU sign-in failed to load', err); emit(); }
} else emit();
