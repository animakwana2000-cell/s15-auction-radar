/* Shared frame bits: the site name, the Tokyo clock, and ⌘K / Ctrl+K to search. */
{
  // The site name lives here only. Try another with ?name=Lot%20Zero (preview only, not saved).
  const NAME = new URLSearchParams(location.search).get('name') || 'RAKU';
  document.querySelectorAll('[data-name]').forEach(e => e.textContent = NAME);
  document.querySelectorAll('[data-host]').forEach(e => e.textContent = NAME.toLowerCase().replace(/\s+/g, '') + '.jp');
  if (document.body.dataset.page === 'home') document.title = NAME;
  window.SITE_NAME = NAME;
  const t = document.getElementById('tokyo'), l = document.getElementById('local');
  const fmt = new Intl.DateTimeFormat('en-US', {timeZone: 'Asia/Tokyo', hour: 'numeric', minute: '2-digit'});
  const lfmt = new Intl.DateTimeFormat('en-US', {hour: 'numeric', minute: '2-digit'});
  const tick = () => {
    const now = new Date();
    if (t) t.textContent = 'TOKYO ' + fmt.format(now).toUpperCase();
    if (l) l.textContent = 'LOCAL ' + lfmt.format(now).toUpperCase();
  };
  tick(); setInterval(tick, 15000);
  // Exchange rate: written by every hourly update into cars.json. Re-read each hour while the page is open.
  const fxEl = document.getElementById('fxr');
  const loadFx = () => fetch('cars.json', {cache: 'no-store'}).then(r => r.json()).then(d => {
    const fx = d.fx; if (!fx || !fx.usd || !fxEl) return;
    fxEl.textContent = '¥10,000 = $' + (fx.usd * 10000).toFixed(2);
    const at = fx.at ? new Date(fx.at) : null;
    fxEl.title = 'Yen to dollar, refreshed every hour' + (at && !isNaN(at) ? ' · rate as of ' + lfmt.format(at) + ' your time' : '') + (fx.src ? ' · ' + fx.src : '');
  }).catch(() => {});
  loadFx(); setInterval(loadFx, 3600000);
  document.addEventListener('keydown', e => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
      const q = document.getElementById('q');
      if (q) { e.preventDefault(); q.focus(); q.select(); }
    }
  });
}
