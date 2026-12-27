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
    const silent = groups.filter((e) => !words(e, 'via').length).length;        // left out here, so say so
    const sum = document.getElementById('sum2'), fill = (t) => t.replace('{named}', named.length).replace('{any}', anyone.length);
    sum.textContent = !chosen.org.length ? sum.dataset.any : fill(named.length ? sum.dataset.named : sum.dataset.none) + (silent ? ` ${sum.dataset.silent.replace('{n}', silent)}` : '');
    const mine = groups.filter(fits), users = (way) => mine.filter((e) => words(e, 'ways').includes(way)).map((e) => e.dataset.name);
    const count = (e) => users(e.dataset.way).length + (meets(words(e, 'use'), chosen.use) ? 100 : 0);
    guide.querySelectorAll('[data-rank=ways]').forEach((box) => sort(box, count));
    cards('ways').forEach((e) => {
      const who = users(e.dataset.way), p = e.querySelector('.who');
      e.hidden = !who.length;
      p.textContent = p.dataset.form.replace('{names}', few(who));
      badge(e, meets(words(e, 'use'), chosen.use) ? guide.dataset.useWords : '');
    });
    plan(mine);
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
  // The plan: each time the step that touches most of what is still untouched, so that five steps don't repeat each other.
  const plan = (mine) => {
    const box = document.getElementById('plan'); if (!box) return;
    const steps = [...box.children], left = new Set(), all = [];
    if (!first.has(box)) first.set(box, steps);
    mine.forEach((g) => words(g, 'ways').forEach((w) => { left.add(`${g.dataset.name}|${w}`); all.push([g.dataset.name, w]); }));
    const total = left.size, rest = first.get(box).filter((e) => e.dataset.counts === 'yes'), others = first.get(box).filter((e) => e.dataset.counts !== 'yes'), order = [], touches = (e) => [...left].filter((x) => words(e, 'ways').includes(x.split('|')[1]));
    const who = (e) => [...new Set(all.filter((x) => words(e, 'ways').includes(x[1])).map((x) => x[0]))];
    while (rest.length) {
      const score = (e) => touches(e).length + (e.dataset.cost === 'time' ? 0.5 : 0);
      rest.sort((a, b) => score(b) - score(a) || who(b).length - who(a).length);
      const best = rest.shift();
      touches(best).forEach((x) => left.delete(x));
      order.push([best, total - left.size]);
    }
    // Training and clean-up matter, but they touch nothing by themselves. One of them always closes the first five.
    const always = others.filter((e) => 'always' in e.dataset && who(e).length), four = order.filter(([e]) => who(e).length).slice(0, 5 - always.length);
    const reached = four.length ? four[four.length - 1][1] : 0, tail = order.filter((x) => !four.includes(x));
    order.length = 0;
    order.push(...four, ...always.map((e) => [e, reached]), ...tail, ...others.filter((e) => !always.includes(e)).map((e) => [e, reached]));
    const useful = order.filter(([e]) => who(e).length), five = useful.slice(0, 5), open = box.dataset.open === 'yes';
    box.append(...order.map(([e]) => e));
    order.forEach(([e]) => { const n = five.findIndex(([x]) => x === e), t = e.querySelector('.touch'); e.hidden = !who(e).length || n < 0 && !open; t.textContent = t.dataset.form.replace('{n}', who(e).length).replace('{all}', mine.length); });
    const sum = document.getElementById('plan-sum'), more = document.getElementById('plan-more'), copy = document.getElementById('plan-copy');
    sum.hidden = !five.length;
    sum.textContent = five.length ? sum.dataset.form.replace('{steps}', four.length).replace('{n}', reached).replace('{all}', total) : '';
    more.hidden = open || useful.length <= 5; more.textContent = more.dataset.form.replace('{n}', useful.length - 5);
    more.onclick = () => { box.dataset.open = 'yes'; plan(mine); };
    copy.hidden = !five.length;
    copy.onclick = async () => {
      const text = [document.querySelector('#s3 .part').textContent, ...five.map(([e], n) => [`${n + 1}. ${e.querySelector('h3').textContent}`, e.querySelector('.how-to').textContent, e.querySelector('.see').textContent, ...[...e.querySelectorAll('a')].map((a) => a.href)].join('\n')), location.href.split('#')[0]].join('\n\n');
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
