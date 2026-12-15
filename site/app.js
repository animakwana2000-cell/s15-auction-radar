/* RAKU as an installable app: registers the app worker and adds a "Get the app" button
   with install steps for iPhone/iPad, Mac and other browsers. Hidden when already running as the app. */
{
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});

  const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  if (standalone) document.documentElement.classList.add('as-app');

  let deferred = null;  // Chrome / Edge one-click install
  addEventListener('beforeinstallprompt', e => { e.preventDefault(); deferred = e; });
  addEventListener('appinstalled', () => { deferred = null; document.getElementById('getApp')?.remove(); });

  const ua = navigator.userAgent;
  const iOS = /iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
  const mac = /Macintosh/.test(ua) && !iOS;
  const safari = /Safari/.test(ua) && !/Chrome|CriOS|FxiOS|EdgiOS|Edg\//.test(ua);

  const steps = () => {
    if (iOS && !safari) return ['Open this page in <b>Safari</b> (Home Screen apps install from Safari).', 'Tap <b>Share</b>, then <b>Add to Home Screen</b>.', 'Tap <b>Add</b>. RAKU appears with the 落 icon.'];
    if (iOS) return ['Tap the <b>Share</b> button (the square with the arrow).', 'Scroll down and tap <b>Add to Home Screen</b>.', 'Tap <b>Add</b>. RAKU appears with the 落 icon.'];
    if (mac && safari) return ['In the menu bar, choose <b>File → Add to Dock</b>.', 'Click <b>Add</b>. RAKU opens in its own window from the Dock and Launchpad.'];
    return ['Click the <b>install icon</b> at the right end of the address bar,', 'or open the browser menu and choose <b>Install RAKU</b> (Chrome: Cast, save and share → Install page as app).'];
  };

  const slot = document.querySelector('.tclock');
  if (slot && !standalone) {
    const b = document.createElement('button');
    b.id = 'getApp'; b.className = 'getapp'; b.textContent = 'Get the app';
    slot.insertBefore(b, slot.querySelector('.acct'));
    const dlg = document.createElement('dialog');
    dlg.className = 'gate';
    document.body.appendChild(dlg);
    b.onclick = async () => {
      if (deferred) { deferred.prompt(); await deferred.userChoice; deferred = null; return; }
      dlg.innerHTML = `<form method="dialog" class="gx"><button class="x" aria-label="Close">✕</button></form>
        <img class="appicon" src="icons/icon-192.png" alt="" width="64" height="64">
        <h3>Get RAKU on your ${iOS ? (/iPad/.test(ua) || navigator.maxTouchPoints > 1 && /Macintosh/.test(ua) ? 'iPad' : 'iPhone') : mac ? 'Mac' : 'device'}</h3>
        <p>Free. Opens full screen from your ${iOS ? 'Home Screen' : 'Dock'}, stays signed in, and shows the hourly updates.</p>
        <ol class="isteps">${steps().map(s => `<li>${s}</li>`).join('')}</ol>`;
      dlg.showModal();
    };
    dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });
  }
}
