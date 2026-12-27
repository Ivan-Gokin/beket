// What the reader chose in the guide. It stays in this browser, or in the address if they copy a link. Nothing is sent anywhere.
(() => {
  const KEY = 'profile', clean = (x) => (Array.isArray(x) ? x : String(x || '').split(',')).filter((k) => /^[a-z_]{2,20}$/.test(k));
  const asked = new URLSearchParams(location.search);
  let chosen = { org: [], use: [] };
  try { chosen = JSON.parse(localStorage.getItem(KEY)) || chosen; } catch { /* no storage: the choice lasts until the page is closed */ }
  if (asked.has('org') || asked.has('use')) chosen = { org: asked.get('org'), use: asked.get('use') };
  chosen = { org: clean(chosen.org), use: clean(chosen.use) };
  const keep = () => { try { localStorage.setItem(KEY, JSON.stringify(chosen)); } catch { /* the same */ } };
  if (asked.has('org') || asked.has('use')) keep();

  // The page may be older than today, so "this week" is worked out here.
  document.querySelectorAll('.tag[data-day]').forEach((t) => { t.hidden = (Date.now() - Date.parse(t.dataset.day)) / 864e5 > +(t.dataset.days || 7) + 1; });
  const guide = document.getElementById('guide'), words = (e, k) => (e.dataset[k] || '').split(' ').filter(Boolean);
  const meets = (list, mine) => list.some((x) => mine.includes(x));
  // 3: the report names your type, or a product you run. 2: it is about a group that goes after your type. 1: about a group that attacks anyone.
  const weight = (e) => meets(words(e, 'own'), chosen.org) || meets(words(e, 'use'), chosen.use) ? 3 : meets(words(e, 'via'), chosen.org) ? 2 : words(e, 'via').includes('any') && chosen.org.length ? 1 : 0;
  const reason = (e) => meets(words(e, 'own'), chosen.org) ? 'ownWords' : meets(words(e, 'use'), chosen.use) ? 'useWords' : meets(words(e, 'via'), chosen.org) ? 'viaWords' : '';
  const badge = (row, text) => {
    const e = row.querySelector('th') || row;        // in a table the mark stands in the first cell
    let b = e.querySelector(':scope > .why');
    if (!text) { if (b) b.remove(); return; }
    if (!b) { b = document.createElement('span'); b.className = 'why'; e.prepend(b); }
    b.textContent = text;
  };
  const first = new Map();        // the order the page came in
  const sort = (box, value) => {
    if (!first.has(box)) first.set(box, [...box.children]);
    const was = first.get(box);
    box.append(...[...was].sort((a, b) => value(b) - value(a) || was.indexOf(a) - was.indexOf(b)));
  };
  const label = document.querySelector('[data-own-words]'), any = chosen.org.length + chosen.use.length > 0;
  const lists = () => document.querySelectorAll('ul[data-rank]').forEach((box) => {
    sort(box, weight);
    [...box.children].forEach((e) => badge(e, label && reason(e) ? label.dataset[reason(e)] : ''));
    // Reports for you: the rest of the news would only be in the way, and the archive has it.
    const all = [...box.children], mine = 'mine' in box.dataset ? all.filter((e) => weight(e) > 0) : [];
    all.forEach((e) => { e.hidden = mine.length > 0 && !mine.includes(e); });
    limit(box, mine.length ? mine : all);
  });
  // Long lists start short. The button after the list shows the rest.
  const limit = (box, wanted) => {
    const most = +box.dataset.most || Infinity, after = (box.closest('table') || box).nextElementSibling, button = after && after.querySelector('.more');
    if (!button) return;
    const draw = () => {
      const open = box.dataset.open === 'yes';
      wanted.forEach((e, n) => { e.hidden = !open && n >= most; });
      button.hidden = open || wanted.length <= most;
      button.textContent = button.dataset.form.replace('{n}', wanted.length - most);
    };
    button.onclick = () => { box.dataset.open = 'yes'; draw(); };
    draw();
  };
  const few = (names) => names.slice(0, 3).join(', ') + (names.length > 3 ? ` +${names.length - 3}` : '');

  if (!guide) {
    lists();
    if (!any) return;
    document.querySelectorAll('.mine').forEach((e) => { e.hidden = false; });
    const org = document.getElementById('org');        // the landscape takes one type
    if (org && chosen.org.length === 1 && [...org.options].some((o) => o.value === chosen.org[0])) org.value = chosen.org[0];
    return;
  }

  // ---------- the guide ----------
  guide.classList.add('live');
  const boxes = [...guide.querySelectorAll('input[type=checkbox]')], cards = (kind) => [...guide.querySelectorAll(`[data-rank=${kind}] > *`)];
  boxes.forEach((b) => { b.checked = chosen[b.name].includes(b.value); });
  const fits = (e) => weight(e) > 0 || !chosen.org.length;
  const show = () => {
    const groups = cards('groups'), named = groups.filter((e) => weight(e) === 2), anyone = groups.filter((e) => weight(e) === 1);
    guide.querySelectorAll('[data-rank=groups]').forEach((box) => sort(box, weight));
    groups.forEach((e) => { e.hidden = !fits(e); badge(e, chosen.org.length ? guide.dataset[weight(e) === 2 ? 'viaWords' : 'nobodyWords'] || '' : ''); });
    const sum = document.getElementById('sum2'), fill = (t) => t.replace('{named}', named.length).replace('{any}', anyone.length);
    sum.textContent = !chosen.org.length ? sum.dataset.any : fill(named.length ? sum.dataset.named : sum.dataset.none);
    const mine = groups.filter(fits), users = (way) => mine.filter((e) => words(e, 'ways').includes(way)).map((e) => e.dataset.name);
    const count = (e) => users(e.dataset.way).length + (meets(words(e, 'use'), chosen.use) ? 100 : 0);
    guide.querySelectorAll('[data-rank=ways]').forEach((box) => sort(box, count));
    cards('ways').forEach((e) => {
      const who = users(e.dataset.way), p = e.querySelector('.who');
      e.hidden = !who.length;
      p.textContent = p.dataset.form.replace('{names}', few(who));
      badge(e, meets(words(e, 'use'), chosen.use) ? guide.dataset.useWords : '');
    });
    guide.querySelectorAll('#toolset > li').forEach((e) => {
      const who = e.dataset.groups.split('|').filter((n) => mine.some((g) => g.dataset.name === n)), p = e.querySelector('.who');
      e.hidden = !who.length;
      p.textContent = p.dataset.form.replace('{names}', few(who));
    });
    guide.querySelectorAll('[data-rank=groups],[data-rank=ways]').forEach((box) => limit(box, [...box.children].filter((e) => box.dataset.rank === 'groups' ? fits(e) : users(e.dataset.way).length)));
    const uses = guide.querySelector('#s1 details');
    if (uses && chosen.use.length) uses.open = true;
    lists();
    document.dispatchEvent(new CustomEvent('groups', { detail: mine.map((e) => e.dataset.name) }));
  };
  boxes.forEach((b) => b.addEventListener('change', () => { chosen[b.name] = boxes.filter((x) => x.name === b.name && x.checked).map((x) => x.value); keep(); show(); }));
  const go = (move) => {
    const n = +(/^#s([1-4])$/.exec(location.hash) || [0, asked.has('org') || asked.has('use') ? 2 : 1])[1];
    guide.querySelectorAll('.step').forEach((s) => { s.hidden = s.id !== `s${n}`; });
    guide.querySelectorAll('.steps a').forEach((a) => { a.toggleAttribute('aria-current', +a.dataset.step === n); a.classList.toggle('past', +a.dataset.step < n); });
    if (move) { const h = guide.querySelector(`#s${n} h2`); h.tabIndex = -1; h.focus({ preventScroll: true }); guide.scrollIntoView(); }
  };
  addEventListener('hashchange', () => go(true));
  const copy = document.getElementById('copy');
  copy.hidden = false;
  copy.addEventListener('click', async () => {
    const link = new URL(location.pathname, location.href);
    if (chosen.org.length) link.searchParams.set('org', chosen.org.join(','));
    if (chosen.use.length) link.searchParams.set('use', chosen.use.join(','));
    const text = link.href.replace(/%2C/g, ',');
    try { await navigator.clipboard.writeText(text); copy.textContent = copy.dataset.done; } catch { prompt('', text); }
  });
  show();
  go(false);
})();
