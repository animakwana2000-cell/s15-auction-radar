/* Shipping and tariff estimator, Japan to the US. Fills <section id="ship">.
   Every price and rate lives in RATES, PORTS and PARTS below. Checked January 1, 2027.
   - Duty: Japan-built auto parts 15% total; cars built 25+ calendar years before entry 12.5%; newer cars 15%.
     (airliftusa.com/tariff-updates/japan, cargotransinc.com/blog/japan-tariffs, wcshipping.com duty guide)
   - Customs fees, Oct 2026 to Sep 2027: 0.3464% of value, min $34.58, max $670.86; $2.77 at $2,500 or less; harbor fee 0.125%.
   - Car carrier: West Coast Shipping, Yokohama to port, Nov 8 2026. 
   - Mail: Japan Post zone 4, EMS and surface parcels, with its US size limits (EMS 1.5 m and 2.75 m length plus girth;
     surface 1.05 m and 2 m; both 30 kg). Mail over $2,500 needs a formal customs entry, so it is left out.
   - Courier: 10,000 yen plus 480 per volume kg (L x W x H / 5000) or 1,000 per real kg, whichever is more. Checked against
     Buyee's North America samples (bumper 90,278 yen, muffler 41,630, tire 20,247, bicycle 122,485) and OPUS JDM's FedEx
     bills (4 wheels $450 and $652, coilovers $221).
   - Container ship, same formula for every port: $75 handling + $250 x (container price to that port / container price
     Yokohama to Los Angeles), per item. $250 + $75 is JDM Part Finder's published Los Angeles rate. Container prices are
     Warp's 40 ft lanes from Tokyo, Yokohama, Osaka and Kobe, Dec 31 2026 (wearewarp.com/shipping-from-japan-to-the-us).
     Seattle uses the Los Angeles price: Warp's only Seattle price was for a much faster sailing, and Gateway Lines
     (Dec 7 2026) lists the same container price for Seattle, Oakland and Long Beach. */
{
const RATES = {
  checked: 'January 1, 2027', part: .15, oldCar: .125, newCar: .15,
  mpf: .003464, mpfMin: 34.58, mpfMax: 670.86, mpfSmall: 2.77, hmf: .00125,
  carPaper: 400,                          // customs broker, import filing and bond

  airBase: 10000, airVol: 480, airKg: 1000, // yen, courier
  handling: 75, share: 250, base: 5953     // container ship, per item: see above
};
const EMS = [[.5,3900],[.6,4180],[.7,4460],[.8,4740],[.9,5020],[1,5300],[1.25,5990],[1.5,6600],[1.75,7290],[2,7900],[2.5,9100],[3,10300],[3.5,11500],[4,12700],[4.5,13900],[5,15100],[5.5,16300],[6,17500]];
const seaMail = kg => { const k = Math.max(1, Math.ceil(kg)); return k <= 10 ? 1900 + 700 * k : 8900 + 600 * (k - 10); };
const ems = kg => { for (const [k, y] of EMS) if (kg <= k) return y; return 17500 + (Math.ceil(kg) - 6) * 2400; };

// [id, name, price per car, days at sea, whose price it borrows if the shipper lists none]
const LA = [6063, 5953, 6080, 6135], NY = [7712, 7712, 7712, 7712], MIA = [7749, 7638, 7804, 7809], BAL = [7548, 7537, 7548, 7548], HOU = [7525, 7525, 7525, 7525];
const PORTS = {
  car: {
    from: [['Used most for car exports', ['Yokohama', 'Nagoya', 'Sakai-Senboku (Osaka)', 'Kawasaki', 'Kobe']],
      ['Also load cars', ['Osaka', 'Kisarazu', 'Hitachinaka', 'Yokkaichi', 'Hakata (Fukuoka)', 'Moji (Kitakyushu)', 'Hibikinada (Kitakyushu)', 'Shimonoseki', 'Nakanoseki (Hofu)', 'Fushiki-Toyama']]],
    to: [['Published price from Japan', [['Long Beach, CA', 2850, 17], ['Tacoma, WA', 2850, 17], ['Freeport, TX', 3575, 31], ['Jacksonville, FL', 3050, 41], ['Baltimore, MD', 3050, 45]]],
      ['Listed for sailings from Japan', [['Los Angeles, CA', 2850, 17, 'Long Beach'], ['San Diego, CA', 2850, 17, 'Long Beach'], ['Portland, OR', 2850, 17, 'Tacoma'], ['Everett, WA', 2850, 17, 'Tacoma'], ['Newark, NJ (New York)', 3050, 45, 'Baltimore'], ['Honolulu, HI', 2850, 0, 'Long Beach']]],
      ['Handle cars, ask about Japan sailings', [['Port Hueneme, CA', 2850, 17, 'Long Beach'], ['Benicia, CA', 2850, 17, 'Long Beach'], ['San Francisco, CA', 2850, 17, 'Long Beach'], ['Vancouver, WA', 2850, 17, 'Tacoma'], ['Galveston, TX', 3575, 31, 'Freeport'], ['Tampa, FL', 3050, 41, 'Jacksonville'], ['Brunswick, GA', 3050, 41, 'Jacksonville'], ['Charleston, SC', 3050, 41, 'Jacksonville'], ['Philadelphia, PA', 3050, 45, 'Baltimore'], ['Davisville, RI', 3050, 45, 'Baltimore']]]]
  },
  part: {
    from: [['Container ports', ['Tokyo', 'Yokohama', 'Nagoya', 'Osaka', 'Kobe', 'Hakata (Fukuoka)', 'Shimizu', 'Moji (Kitakyushu)']]],
    // [name, 40 ft container price from [Tokyo, Yokohama, Osaka, Kobe], days at sea, whose price it borrows]
    to: [['West Coast', [['Los Angeles, CA', LA, 21], ['Long Beach, CA', LA, 21], ['Oakland, CA', [5689, 5579, 5706, 5761], 21], ['Seattle, WA', LA, 21, 'Los Angeles'], ['Tacoma, WA', LA, 21, 'Los Angeles']]],
      ['East Coast', [['Jacksonville, FL', [7673, 7588, 7673, 7673], 35], ['Miami, FL', MIA, 35], ['Port Everglades, FL', MIA, 35, 'Miami'], ['Savannah, GA', [7323, 7323, 7323, 7323], 35], ['Charleston, SC', [7210, 7210, 7210, 7210], 35], ['Norfolk, VA', BAL, 35, 'Baltimore'], ['Baltimore, MD', BAL, 35], ['Philadelphia, PA', NY, 35, 'New York'], ['New York / New Jersey', NY, 35], ['Boston, MA', NY, 35, 'New York']]],
      ['Gulf and Hawaii', [['Houston, TX', HOU, 35], ['New Orleans, LA', HOU, 35, 'Houston'], ['Mobile, AL', HOU, 35, 'Houston'], ['Tampa, FL', MIA, 35, 'Miami'], ['Honolulu, HI', LA, 0, 'Los Angeles']]]]
  }
};
// name: [length, width, height in cm packed, kg, boxes]. Bumper, exhaust and tire sizes are Buyee's; the rest are typical boxes.
const PARTS = {
  'Body and aero': { 'Front or rear bumper': [174,75,64,15], 'Side skirts (pair)': [190,35,25,10], 'Hood': [150,130,25,25], 'Fenders (pair)': [110,70,45,12], 'Wing / spoiler': [160,45,40,10], 'Full aero kit': [190,90,90,45], 'Headlights or taillights (pair)': [80,50,40,8], 'Mirrors': [40,30,25,3] },
  'Engine': { 'Complete engine': [110,80,100,250], 'Turbo': [40,35,35,12], 'Exhaust': [230,35,35,20], 'Manifold': [60,40,30,8], 'Intercooler': [90,40,30,12], 'Radiator': [85,60,20,8], 'ECU / electronics': [30,25,10,2] },
  'Chassis and drivetrain': { 'Wheels (set of 4)': [50,50,30,12,4], 'Tires (set of 4)': [71,22,68,10,4], 'Coilovers': [65,40,25,25], 'Gearbox': [100,55,55,50], 'Differential / LSD': [50,45,45,40], 'Driveshafts (pair)': [95,25,25,18], 'Control arms': [60,40,20,10], 'Brake calipers (set)': [50,40,30,25], 'Clutch / flywheel': [45,45,20,15] },
  'Interior': { 'Seat': [110,60,75,20], 'Gauges / meters': [45,25,25,3], 'Steering wheel': [40,40,15,3], 'Trim / small parts': [50,30,20,3] }
};

// Every way to send a part, cheapest first: { k: air | mail | port, label, sub, cost, broker, note }
function ways(size, price, to, fx, from = 'Yokohama') {
  const [l, w, h, kg, n = 1] = size, d = [l, w, h].sort((a, b) => b - a), girth = d[0] + 2 * (d[1] + d[2]);
  const out = [], small = price <= 2500, m3 = l * w * h * n / 1e6;
  if (small && kg <= 30 && d[0] <= 105 && girth <= 200) out.push({ k: 'mail', label: 'Sea mail to your door', sub: 'Usually 2 to 3 months', cost: seaMail(kg) * n * fx, note: 'Not every buying service offers Japan Post to the US. Buyee didn’t as of November 2026.' });
  if (small && kg <= 30 && d[0] <= 150 && girth <= 275) out.push({ k: 'air', label: 'Express mail to your door', sub: 'Usually 1 to 2 weeks', cost: ems(kg) * n * fx, note: 'Not every buying service offers Japan Post to the US. Buyee didn’t as of November 2026.' });
  if (kg <= 70) out.push({ k: 'air', label: 'Courier to your door', sub: 'Usually 1 to 2 weeks', cost: (RATES.airBase + Math.max(RATES.airVol * l * w * h / 5000, RATES.airKg * kg)) * n * fx });
  const lane = to[1][Math.max(0, ['Tokyo', 'Yokohama', 'Osaka', 'Kobe'].indexOf(from))];
  out.push({ k: 'port', label: `Container ship to ${to[0]}`, sub: `${to[2] ? `About ${to[2]} days at sea, plus` : 'Allow'} 1 to 3 weeks to load and unload`,
    cost: (RATES.handling + RATES.share * lane / RATES.base) * Math.max(1, Math.ceil(m3)),
    note: (to[0] === 'Los Angeles, CA' ? 'One parts importer publishes this rate to its Los Angeles warehouse and adds a 10% service fee.' : 'Assumes your part shares a container with other buyers’ parts. Only Los Angeles has a published rate for that; this adjusts it by the container price to your port. A small load booked on its own can run $800 to $950.') + (kg > 100 ? ' Ask first for anything this heavy.' : '') });
  return out.sort((a, b) => a.cost - b.cost);
}

const calc = window.RAKU_SHIP = { RATES, PORTS, PARTS, ems, seaMail, ways,
  run({ car, price, year, size, mode = 'auto', from, to, fx, now = new Date().getFullYear() }) {
    const lines = [], out = { lines, warn: [], others: [] };
    let way;
    if (car) way = { k: 'port', label: `Car carrier to ${to[0]}`, sub: to[2] ? `About ${to[2]} days at sea` : 'Ask for a sailing time', cost: to[1], broker: RATES.carPaper };
    else {
      const all = ways(size, price, to, fx, from);
      way = all.find(x => mode === 'auto' || x.k === mode);
      if (!way) { way = all[0]; out.warn.push(mode === 'mail' ? 'This is too big, heavy or valuable for sea mail, so this is the next cheapest way.' : 'This is too heavy to fly at these rates, so this is the next cheapest way.'); }
      const seen = new Set([way.k]);
      out.others = all.filter(x => !seen.has(x.k) && seen.add(x.k));
    }
    const sea = way.k === 'port';
    const rate = !car ? RATES.part : now - year >= 25 ? RATES.oldCar : RATES.newCar;
    lines.push([car ? 'Car price' : 'Part price', price, ''], [way.label, way.cost, way.sub], [`Tariff, ${+(rate * 100).toFixed(1)}%`, price * rate, car ? (rate === RATES.oldCar ? 'Japan-built, 25 years or older' : 'Japan-built, under 25 years') : 'Japan-made car parts']);
    if (sea) {
      const mpf = price > 2500 ? Math.min(RATES.mpfMax, Math.max(RATES.mpfMin, price * RATES.mpf)) : RATES.mpfSmall;
      lines.push(['Customs and harbor fees', mpf + price * RATES.hmf, '']);
      if (way.broker) lines.push(['Customs broker and filing', way.broker, 'Typical charge']);
    }
    if (way.note) out.warn.push(way.note);
    if (car && now - year < 25) out.warn.push('Cars under 25 years old usually can’t be made road legal in the US.');
    else if (car && now - year === 25) out.warn.push('Turning 25 this year: check the build month. The car must be a full 25 years old when it arrives.');
    if (sea && to[3]) out.warn.push(`No published price for ${to[0]}, so this uses the ${to[3]} price.`);
    return Object.assign(out, { sea, total: lines.reduce((a, x) => a + x[1], 0) });
  } };

const root = document.getElementById('ship');
if (root) {
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const usd = n => '$' + Math.round(n).toLocaleString('en-US');
  const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
  const near = /Los_Angeles|Vancouver|Phoenix|Tijuana/.test(tz) ? 'Long Beach, CA' : 'Jacksonville, FL';
  let kept = {}; try { kept = JSON.parse(localStorage.getItem('raku-ship')) || {}; } catch {}
  const st = { from: kept.from || 'Yokohama', car: kept.car || kept.to || near, part: kept.part || near };
  const prices = { car: 15000, part: 300 };
  let fx = .00615, was = null;
  const css = document.createElement('style');
  css.textContent = `#ship{margin-top:56px;padding-top:30px;border-top:1px solid var(--line);scroll-margin-top:60px}
#ship h2{font-size:24px;font-weight:500;letter-spacing:-.01em;margin:0 0 6px}#ship>p{color:var(--mute);margin:0 0 20px;max-width:60ch}
.sh{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px;align-items:start}
.shf{display:grid;grid-template-columns:1fr 1fr;gap:14px}.shf label{display:block;font-size:13px;color:var(--mute)}.shf .w{grid-column:1/-1}
.shf input,.shf select{display:block;width:100%;margin-top:5px;height:44px;border:1px solid var(--line);border-radius:10px;background:#fff;padding:0 12px;font-size:16px;color:var(--ink)}
.shf details{grid-column:1/-1;font-size:13px;color:var(--mute)}.shf summary{cursor:pointer;padding:4px 0}.shd{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:8px}
.shn{grid-column:1/-1;margin:0;font-size:13px;color:var(--mute)}#ship [hidden]{display:none}
.shr{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px}
.shr dl{margin:0}.shr dl div{display:flex;justify-content:space-between;gap:16px;padding:9px 0;border-bottom:1px solid var(--line);font-size:15px}.shr dt{min-width:0;flex:1}.shr dd{margin:0;flex:none;font-variant-numeric:tabular-nums}.shr small{display:block;color:var(--mute);font-size:12.5px}
.sht{display:flex;justify-content:space-between;align-items:baseline;gap:16px;padding-top:14px;font-weight:500}.sht b{font-size:28px;font-weight:600;font-variant-numeric:tabular-nums}
.shw{margin:10px 0 0;font-size:13.5px;line-height:1.5}.shx{margin:12px 0 0;font-size:12.5px;line-height:1.5;color:var(--mute)}.shx a{color:inherit}
#grid~#ship{scroll-margin-top:140px}@media(max-width:860px){#grid~#ship{scroll-margin-top:240px}}
@media(max-width:1000px){.sh{grid-template-columns:minmax(0,1fr)}}@media(max-width:420px){.shd{grid-template-columns:1fr 1fr}}`;
  document.head.appendChild(css);
  const first = root.dataset.type || 'car';
  root.innerHTML = `<h2>Shipping and tariff estimator</h2><p>Pick what you’re importing from Japan. Size and weight fill in for you.</p>
<div class="sh"><form class="shf" autocomplete="off">
<label class="w">What are you importing?<select id="shType"><option value="car">Whole car</option>${Object.entries(PARTS).map(([g, o]) => `<optgroup label="${g}">${Object.keys(o).map(k => `<option>${esc(k)}</option>`).join('')}</optgroup>`).join('')}<option value="other">Something else</option></select></label>
<label>Price in Japan ($)<input id="shPrice" type="number" min="0" step="any" inputmode="decimal"></label>
<label id="shYearL">Year built<input id="shYear" type="number" min="1950" max="2035" inputmode="numeric" value="2000"></label>
<label id="shModeL">Ship by<select id="shMode"><option value="auto">Cheapest</option><option value="air">Air</option><option value="mail">Sea mail</option><option value="port">Container ship</option></select></label>
<label data-sea>Leaves from<select id="shFrom"></select></label><label data-sea>Arrives at<select id="shTo"></select></label>
<p class="shn" id="shAir">Comes to your door, so there’s no port to pick. Choose “Container ship” to see ports.</p>
<details id="shDet"><summary>Size and weight</summary><div class="shd">${[['L', 'Length (cm)'], ['W', 'Width (cm)'], ['H', 'Height (cm)'], ['K', 'Weight (kg)']].map(([k, t]) => `<label>${t}<input id="sh${k}" type="number" min="1" step="any" inputmode="decimal"></label>`).join('')}</div><p class="shn" id="shBox"></p></details>
</form><div class="shr"><dl id="shLines"></dl><div class="sht"><span>Estimated total</span><b id="shTotal" aria-live="polite"></b></div><p class="shw" id="shOther"></p><div id="shWarn"></div>
<p class="shx" id="shNot"></p>
<p class="shx">Rough estimate, not a quote. Rates checked ${RATES.checked}; tariffs can change before your order arrives. Sources: <a href="https://airliftusa.com/tariff-updates/japan" rel="noopener">tariffs</a>, <a href="https://www.wcshipping.com/blog/japan-to-usa-car-shipping-ports-timelines-container-vs-roro" rel="noopener">car shipping</a>, <a href="https://www.wearewarp.com/shipping-from-japan-to-the-us" rel="noopener">container prices by port</a>, <a href="https://jdm-part-finder-one.vercel.app/terms" rel="noopener">parts container rate</a>, <a href="https://www.post.japanpost.jp/send/oversea/charge/list-ems/zone4_en.html" rel="noopener">express mail</a>, <a href="https://www.post.japanpost.jp/send/oversea/charge/list-parcel/zone4_en.html" rel="noopener">sea mail</a>, <a href="https://buyee.jp/helpcenter/guide/large-package?lang=en" rel="noopener">large parts</a>, <a href="https://opusjdm.com/" rel="noopener">real FedEx bills</a>.</p></div></div>`;
  const $ = id => document.getElementById(id), val = id => Math.max(0, parseFloat($(id).value) || 0);
  const find = t => Object.values(PARTS).map(o => o[t]).find(Boolean);
  const isCar = () => $('shType').value === 'car';
  const flat = a => a.flatMap(g => g[1]);
  let boxes = 1;
  function pick() {
    const car = isCar(), t = $('shType').value, kind = car ? 'car' : 'part', P = PORTS[kind];
    if (kind !== was) {
      if (was) prices[was] = val('shPrice');
      $('shPrice').value = prices[kind]; was = kind;
      const names = flat(P.to).map(x => x[0]), has = x => names.includes(x);
      $('shFrom').innerHTML = P.from.map(([g, o]) => `<optgroup label="${g}">${o.map(x => `<option>${esc(x)}</option>`).join('')}</optgroup>`).join('');
      $('shTo').innerHTML = P.to.map(([g, o]) => `<optgroup label="${g}">${o.map(x => `<option>${esc(x[0])}</option>`).join('')}</optgroup>`).join('');
      $('shFrom').value = flat(P.from).includes(st.from) ? st.from : 'Yokohama';
      $('shTo').value = has(st[kind]) ? st[kind] : names[0];
    }
    $('shYearL').hidden = !car; $('shModeL').hidden = car; $('shDet').hidden = car;
    if (!car) {
      const s = find(t) || [60, 40, 30, 10]; boxes = s[4] || 1;
      ['L', 'W', 'H', 'K'].forEach((k, i) => $('sh' + k).value = s[i]);
      $('shBox').textContent = boxes > 1 ? `Per box, ${boxes} boxes.` : ''; $('shDet').open = t === 'other';
    }
    draw();
  }
  function draw() {
    const car = isCar(), P = PORTS[car ? 'car' : 'part'];
    const r = calc.run({ car, price: val('shPrice'), year: val('shYear'), size: ['L', 'W', 'H', 'K'].map(k => val('sh' + k)).concat(boxes), mode: $('shMode').value, from: $('shFrom').value, to: flat(P.to).find(x => x[0] === $('shTo').value), fx });
    root.querySelectorAll('[data-sea]').forEach(e => e.hidden = !r.sea); $('shAir').hidden = r.sea;
    $('shLines').innerHTML = r.lines.map(([a, n, s]) => `<div><dt>${esc(a)}${s ? `<small>${esc(s)}</small>` : ''}</dt><dd>${usd(n)}</dd></div>`).join('');
    $('shTotal').textContent = usd(r.total);
    $('shOther').hidden = !r.others.length;
    $('shOther').textContent = 'Other ways: ' + r.others.map(x => `${x.label.replace(' to your door', '').toLowerCase().replace(/ to .*/, '') + (x.k === 'port' ? ' to ' + x.label.split(' to ')[1] : '')} ${usd(x.cost)}`).join(', ') + '.';
    if (r.sea && $('shFrom').value !== 'Yokohama' && car) r.warn.push(`Published prices are from Yokohama. Leaving from ${$('shFrom').value} may cost a little more or less.`);
    $('shWarn').innerHTML = r.warn.map(w => `<p class="shw">${esc(w)}</p>`).join('');
    $('shNot').textContent = 'Not included: ' + (car ? 'pickup and export paperwork in Japan, US port fees, insurance, and getting the car home from the port.' : r.sea ? 'buying-service fees, shipping inside Japan, insurance, and getting it home from the port.' : 'buying-service fees, shipping inside Japan, and insurance.');
  }
  $('shType').value = first;
  $('shType').onchange = pick;
  root.querySelector('form').addEventListener('submit', e => e.preventDefault());
  root.querySelector('form').addEventListener('input', e => {
    if (e.target.id === 'shType') return;
    if (e.target.id === 'shFrom' || e.target.id === 'shTo') { st.from = $('shFrom').value; st[isCar() ? 'car' : 'part'] = $('shTo').value; try { localStorage.setItem('raku-ship', JSON.stringify(st)); } catch {} }
    draw();
  });
  pick();
  fetch('cars.json').then(r => r.json()).then(d => { if (d.fx && d.fx.usd) { fx = d.fx.usd; draw(); } }).catch(() => {});
  if (location.hash === '#ship') setTimeout(() => root.scrollIntoView(), 1200);
}
}
