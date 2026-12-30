// Filters. Without this script every page still shows its whole table.
(() => {
  document.documentElement.classList.remove('nojs');
  let folded = [];          // paper can't be unfolded, so everything is open while the page is printed
  addEventListener('beforeprint', () => { folded = [...document.querySelectorAll('details:not([open])')]; folded.forEach((d) => { d.open = true; }); });
  addEventListener('afterprint', () => { folded.forEach((d) => { d.open = false; }); });
  // The front page changes with every issue, so an old link to a place on it goes to the archive, which leads to the right issue.
  const lost = () => {
    const at = decodeURIComponent(location.hash.slice(1));
    if (at && document.querySelector('.desk') && document.querySelector('a[href="archive.html"]') && !document.getElementById(at)) location.replace('archive.html' + (/^(cve-|(?!gir-|h\d|d?\d))/.test(at) ? '?find=' + encodeURIComponent(at) : ''));
  };
  lost();
  addEventListener('hashchange', lost);
  const $ = (id) => document.getElementById(id), rows = [...document.querySelectorAll('#list tbody tr')], box = $('find');
  if (!rows.length || !box) return;
  const tight = (x) => x.replace(/[\s-]+/g, '');
  const matches = (text, q) => {
    if (q.length > 4 && tight(text).includes(tight(q))) return true;
    const words = q.split(/\s+/), named = words.filter((w) => !/^(rat|group|stealer|beacon|malware|backdoor|loader)$/.test(w));
    return (named.length ? named : words).every((w) => {
      if (!/^[\p{Script=Cyrillic}'’]+$/u.test(w)) return text.includes(w);
      const stem = w.length > 5 ? w.slice(0, -2) : w.length > 4 ? w.slice(0, -1) : w;      // Slavic endings change
      return text.split(/[^\p{Script=Cyrillic}'’a-z0-9]+/u).some((x) => x.startsWith(stem));
    });
  };
  const org = $('org'), by = $('by'), when = [...document.querySelectorAll('.when button')], count = $('count');
  const texts = new Map(rows.map((r) => [r, (r.textContent + ' ' + (r.dataset.also || '')).toLowerCase()])), order = [...rows];
  let days = 99999;
  const asked = new URLSearchParams(location.search), way = asked.get('way'), wanted = asked.get('find');
  if (by && way && [...by.options].some((o) => o.value === way)) by.value = way;
  if (wanted) box.value = wanted;
  // The page may be older than today, so what counts as this week is worked out here.
  const age = (d) => d ? Math.floor((Date.now() - Date.parse(d)) / 864e5) : 99999;
  rows.forEach((r) => { r.dataset.age = age(r.dataset.seen); r.querySelectorAll('.tag').forEach((t) => { t.hidden = age(t.dataset.day) > 7; }); });
  const show = (id, on) => { const e = $(id); if (e) e.hidden = !on; };
  const apply = () => {
    const q = box.value.trim().toLowerCase(), o = org ? org.value : 'all', b = by ? by.value : 'all';
    const hits = (r) => (r.dataset.hits || '').split(' '), found = rows.filter((r) => !q || matches(texts.get(r), q));
    const mine = found.filter((r) => b === 'all' || (r.dataset.family || '').split(' ').includes(b)), fits = (r) => o === 'all' || hits(r).includes(o) || hits(r).includes('any');
    const own = (r) => o !== 'all' && o !== 'any' && hits(r).includes(o), inTime = mine.filter((r) => +(r.dataset.age || 0) <= days), kept = inTime.filter(fits);
    rows.forEach((r) => { r.hidden = !kept.includes(r); const n = r.querySelector('.own'); if (n) n.hidden = !own(r); });
    const body = rows[0].parentNode;
    [...order.filter(own), ...order.filter((r) => !own(r))].forEach((r) => body.append(r));      // those that name your type first
    if (count) count.textContent = count.dataset.form.replace('{n}', kept.length).replace('{all}', rows.length);
    when.forEach((w) => { w.querySelector('span').textContent = mine.filter((r) => fits(r) && +r.dataset.age <= +w.dataset.days).length; });
    const away = inTime.filter((r) => !fits(r)), name = (r) => r.dataset.name;
    show('typical', o === 'any'); show('chosen', o !== 'all' && o !== 'any' && kept.some(own)); show('away', o !== 'all' && away.length > 0);
    if ($('away')) { $('away-n').textContent = away.length; $('away-names').textContent = away.map(name).join(', '); }
    const none = kept.length === 0;
    show('quiet', none && !q); show('missed', none && !!q && found.length > 0); show('none', none && !!q && found.length === 0);
    if ($('missed-names')) $('missed-names').textContent = found.slice(0, 6).map(name).join(', ');
  };
  box.addEventListener('input', apply);
  [org, by].forEach((s) => s && s.addEventListener('change', apply));
  when.forEach((w) => w.addEventListener('click', () => { days = +w.dataset.days; when.forEach((x) => x.setAttribute('aria-pressed', x === w)); apply(); }));
  const grab = $('grab');       // the rows on screen as a table; it is made here, in the browser
  if (grab) grab.addEventListener('click', () => {
    const cell = (x) => `"${String(x || '').replace(/^([=+@-])/, "'$1").replace(/"/g, '""')}"`;
    const lines = [['title', 'level', 'author', 'license', 'url'], ...rows.filter((r) => !r.hidden).map((r) => [r.dataset.title, r.dataset.level, r.dataset.author, 'DRL-1.1', r.dataset.url])];
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['\ufeff' + lines.map((l) => l.map(cell).join(',')).join('\n')], { type: 'text/csv' }));
    a.download = 'sigma-rules.csv';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  document.querySelectorAll('.reset').forEach((r) => r.addEventListener('click', () => { if (org) org.value = 'all'; if (by) by.value = 'all'; if (when[0]) when[0].click(); else apply(); }));
  apply();
})();
