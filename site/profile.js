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
    if ('only' in box.dataset) { wanted.forEach((e, n) => { e.hidden = n >= most; }); return; }        // the archive has the rest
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
  const age = (e) => (Date.now() - Date.parse(e.dataset.seen)) / 864e5, quiet = (e) => age(e) > +guide.dataset.quietDays;        // long silent groups stay in the full landscape
  const fits = (e) => !quiet(e) && (weight(e) > 0 || !chosen.org.length);
  const show = () => {
    const groups = cards('groups'), named = groups.filter((e) => fits(e) && weight(e) === 2), anyone = groups.filter((e) => fits(e) && weight(e) === 1);
    guide.querySelectorAll('[data-rank=groups]').forEach((box) => sort(box, (e) => (quiet(e) ? 0 : 10) + weight(e) * 2 + (age(e) <= 183 ? 1 : 0)));
    groups.forEach((e) => { e.hidden = !fits(e); badge(e, chosen.org.length ? guide.dataset[weight(e) === 2 ? 'viaWords' : 'nobodyWords'] || '' : ''); });
    const hidden = groups.filter((e) => !fits(e)).length, sum = document.getElementById('sum2'), fill = (t) => t.replace('{named}', named.length).replace('{any}', anyone.length);
    sum.textContent = (!chosen.org.length ? sum.dataset.any : fill(named.length ? sum.dataset.named : sum.dataset.none)) + (hidden ? ` ${sum.dataset.hidden.replace('{n}', hidden)}` : '');
    const mine = groups.filter(fits), users = (way) => mine.filter((e) => words(e, 'ways').includes(way)).map((e) => e.dataset.name);
    const count = (e) => users(e.dataset.way).length + (meets(words(e, 'use'), chosen.use) ? 100 : 0);
    guide.querySelectorAll('[data-rank=ways]').forEach((box) => sort(box, count));
    cards('ways').forEach((e) => {
      const who = users(e.dataset.way), p = e.querySelector('.who');
      e.hidden = !who.length;
      p.textContent = p.dataset.form.replace('{names}', few(who));
      badge(e, meets(words(e, 'use'), chosen.use) ? guide.dataset.useWords : '');
    });
    plan(mine, named, groups.filter((e) => !quiet(e)));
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
  // The plan: the basics never change. After them come up to two steps, one for the reader's field and one for what they run, each with its reason.
  const plan = (mine, named, everyone) => {
    const basics = document.getElementById('plan'); if (!basics) return;
    const box = document.getElementById('plan-you'), rest = document.getElementById('plan-rest'), list = box.querySelector('ol'), names = JSON.parse(box.dataset.names);
    if (!first.has(rest)) first.set(rest, [...rest.children]);
    const does = (e) => (g) => meets(words(g, 'ways'), words(e, 'ways')), share = (e, groups) => groups.length ? groups.filter(does(e)).length / groups.length : 0;
    [...basics.children].forEach((e) => { const n = mine.filter(does(e)).length; e.querySelector('.touch').textContent = e.dataset.counts === 'yes' && n ? basics.dataset.touches.replace('{n}', n).replace('{all}', mine.length) : ''; });
    const steps = first.get(rest), lift = (e) => share(e, named) - share(e, everyone);
    const field = steps.filter((e) => e.dataset.counts === 'yes' && lift(e) > 0).sort((a, b) => lift(b) - lift(a)), run = steps.filter((e) => meets(words(e, 'use'), chosen.use));
    const picked = [...new Set([...field.slice(0, 1), ...run, ...field.slice(1)])].slice(0, 2);
    rest.append(...steps.filter((e) => !picked.includes(e)));
    list.append(...picked);
    steps.forEach((e) => {
      const who = named.filter(does(e)), ways = words(e, 'ways').filter((w) => who.some((g) => words(g, 'ways').includes(w))), what = words(e, 'use').filter((u) => chosen.use.includes(u));
      const why = [field.includes(e) ? box.dataset.field.replace('{names}', few(who.map((g) => g.dataset.name))).replace('{ways}', ways.map((w) => names.ways[w]).join(', ')) : '', what.length ? box.dataset.run.replace('{what}', what.map((u) => names.use[u]).join(', ')) : ''];
      e.querySelector('.touch').textContent = picked.includes(e) ? why.filter(Boolean).join('. ') : '';
    });
    box.hidden = false;
    document.getElementById('plan-none').hidden = picked.length > 0;
    const copy = document.getElementById('plan-copy'), part = (e, n) => [`${n + 1}. ${e.querySelector('h3').textContent}`, e.querySelector('.how-to').textContent, e.querySelector('.see').textContent, ...[...e.querySelectorAll('a')].map((a) => a.href)].join('\n');
    copy.hidden = false;
    copy.onclick = async () => {
      const text = [document.querySelector('#s3 .part').textContent, ...[...basics.children, ...picked].map(part), location.href.split('#')[0]].join('\n\n');
      try { await navigator.clipboard.writeText(text); copy.textContent = copy.dataset.done; } catch { prompt('', text); }
    };
  };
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
