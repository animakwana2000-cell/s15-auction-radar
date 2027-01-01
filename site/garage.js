/* Your garage: which cars the visitor owns. Each Google account has its own garage, and so does a signed-out visitor.
   Saved in this browser. Pages read GARAGE.cars() and listen for the "raku-garage" event. */
{
  const key = () => 'raku-garage:' + (window.RAKU && RAKU.user ? RAKU.user.uid || RAKU.user.email : 'guest');
  const read = k => { try { const v = JSON.parse(localStorage.getItem(k)); return v && Array.isArray(v.cars) ? v : null; } catch { return null; } };
  const write = (k, cars) => { try { localStorage.setItem(k, JSON.stringify({ cars })); } catch {} };
  let list = [], dlg = null, picked = new Set(), first = false, loaded = false;
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const emit = () => document.dispatchEvent(new CustomEvent('raku-garage'));
  const G = window.GARAGE = {
    cars: () => (read(key()) || { cars: [] }).cars,
    set(cars) { write(key(), cars); emit(); },
    edit() { open(false); },
    // Home page calls this once its car list is in. Asks signed-out visitors once.
    start(cars) { list = cars; loaded = true; maybeAsk(); }
  };
  const maybeAsk = () => { if (loaded && window.RAKU && RAKU.ready && !RAKU.user && !read(key()) && !(dlg && dlg.open)) open(true); };

  document.addEventListener('raku-auth', () => {
    // First sign-in with this account here: bring along the cars picked while signed out
    if (RAKU.user && !read(key())) { const g = read('raku-garage:guest'); if (g && g.cars.length) write(key(), g.cars); }
    if (RAKU.user && dlg && dlg.open && first) { first = false; dlg.close(); }
    emit(); maybeAsk();
  });

  function rows(q) {
    const hit = list.filter(c => (c.name + ' ' + c.short + ' ' + c.engine + ' ' + c.maker).toLowerCase().includes(q));
    const makers = [...new Set(hit.map(c => c.maker))];
    return makers.map(m => `<fieldset><legend>${esc(m)}</legend>${hit.filter(c => c.maker === m).map(c =>
      `<label><input type="checkbox" value="${esc(c.slug)}"${picked.has(c.slug) ? ' checked' : ''}><span>${esc(c.name)}</span><small>${esc(c.years)}</small></label>`).join('')}</fieldset>`).join('')
      || '<p>No car matches. Try a chassis code like JZX100.</p>';
  }
  function open(isFirst) {
    first = isFirst; picked = new Set(G.cars());
    if (!dlg) {
      dlg = document.createElement('dialog'); dlg.className = 'gate garage'; dlg.setAttribute('aria-labelledby', 'gaT');
      document.body.appendChild(dlg);
      dlg.addEventListener('close', () => { if (first) { first = false; if (!read(key())) G.set([]); } });  // closing counts as no answer
      dlg.addEventListener('input', e => { if (e.target.id === 'gaQ') dlg.querySelector('.gl').innerHTML = rows(e.target.value.trim().toLowerCase()); });
      dlg.addEventListener('change', e => { if (e.target.type !== 'checkbox') return; picked[e.target.checked ? 'add' : 'delete'](e.target.value); label(); });
      dlg.addEventListener('click', e => {
        if (e.target.closest('#gaSave')) { first = false; G.set(list.map(c => c.slug).filter(s => picked.has(s))); dlg.close(); }
        else if (e.target.closest('#gaNo')) dlg.close();
      });
    }
    dlg.innerHTML = `<h3 id="gaT" tabindex="-1" autofocus style="outline:0">${first ? 'Which car do you own?' : 'Edit your garage'}</h3>
      <p>${first ? 'It goes at the top of the page. Pick more than one if you like.' : 'Checked cars stay at the top of the page.'}</p>
      <input id="gaQ" type="search" placeholder="Find a car" aria-label="Find a car">
      <div class="gl" tabindex="0" role="group" aria-label="Cars">${rows('')}</div>
      <div class="gb"><button id="gaNo">${first ? 'No answer' : 'Cancel'}</button><button id="gaSave"></button></div>`;
    label(); dlg.showModal();
  }
  function label() {
    const b = dlg.querySelector('#gaSave'), n = picked.size;
    b.disabled = first && !n; b.textContent = first ? (n > 1 ? `Add ${n} cars` : 'Add my car') : 'Save garage';
  }
}
