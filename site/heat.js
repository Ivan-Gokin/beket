// The heat map of techniques. It colours the cells for the groups that are chosen, and shows the reports behind a cell.
(() => {
  const root = document.getElementById('heat'), raw = document.getElementById('evidence');
  if (!root || !raw) return;
  const data = JSON.parse(raw.textContent), pick = document.getElementById('who'), cells = [...root.querySelectorAll('.cell')], panel = document.getElementById('proof');
  let some = data.groups.map((_, n) => n), open = '';
  const day = (d) => document.documentElement.lang === 'uk' ? d.split('-').reverse().join('.') : d;
  const now = () => pick.value === 'all' ? some : [+pick.value];
  const found = (t) => { const g = now(); return data.rows.filter((r) => r[1] === t && g.includes(r[0])); };
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; };
  const show = () => {
    cells.forEach((c) => c.setAttribute('aria-expanded', c.dataset.t === open));
    panel.replaceChildren();
    const cell = cells.find((c) => c.dataset.t === open), rows = open ? found(open) : [];
    panel.hidden = !rows.length;
    if (!rows.length) return;
    panel.append(el('h3', `${cell.dataset.name} (${open})`));
    const list = el('ul', '', 'lines');
    rows.sort((a, b) => b[2].localeCompare(a[2])).forEach((r) => {
      const li = el('li'), a = el('a', r[4] || r[3].split('/')[2]);
      if (/^https?:\/\//.test(r[3])) a.href = r[3];
      li.append(el('b', data.groups[r[0]]), `, ${day(r[2])}: `, a, el('span', r[6] ? `: ${r[5]} ${panel.dataset[r[6]]}` : r[5] ? ` “${r[5]}”` : ` ${panel.dataset.stated}`, 's in'));
      list.append(li);
    });
    panel.append(list);
    if (cell.dataset.hunt) { const p = el('p', '', 's'), a = el('a', panel.dataset.hunt); a.href = `https://attack.mitre.org/detectionstrategies/${cell.dataset.hunt}/`; p.append(a); panel.append(p); }
    cell.closest('.row').after(panel);
  };
  const draw = () => {
    const one = pick.value !== 'all', count = new Map();
    cells.forEach((c) => { const rows = found(c.dataset.t); count.set(c, one ? new Set(rows.map((r) => r[3])).size : new Set(rows.map((r) => r[0])).size); });
    const top = Math.max(1, ...count.values());
    cells.forEach((c) => {
      const n = count.get(c);
      c.hidden = !n;
      c.dataset.level = n ? Math.max(1, Math.ceil(4 * n / Math.max(top, 4))) : 0;
      c.querySelector('i').textContent = n;
    });
    root.querySelectorAll('.row').forEach((r) => {
      const box = r.querySelector('.cells');
      box.append(...[...box.children].sort((a, b) => count.get(b) - count.get(a) || a.dataset.t.localeCompare(b.dataset.t)));
      r.hidden = ![...box.children].some((c) => !c.hidden);
    });
    document.getElementById('heat-form').textContent = one ? root.dataset.one : root.dataset.many;
    document.getElementById('heat-empty').hidden = [...count.values()].some(Boolean);
    show();
  };
  cells.forEach((c) => c.addEventListener('click', () => { open = open === c.dataset.t ? '' : c.dataset.t; show(); }));
  pick.addEventListener('change', () => { open = ''; draw(); });
  // From the guide: only the groups that attack the reader.
  document.addEventListener('groups', (e) => {
    some = data.groups.map((g, n) => e.detail.includes(g) ? n : -1).filter((n) => n >= 0);
    [...pick.options].forEach((o) => { o.hidden = o.value !== 'all' && !some.includes(+o.value); });
    if (pick.value !== 'all' && !some.includes(+pick.value)) pick.value = 'all';
    draw();
  });
  const save = (name, text, type) => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); };
  document.getElementById('layer').addEventListener('click', () => {
    const top = Math.max(1, ...cells.map((c) => +c.querySelector('i').textContent || 0)), names = now().map((n) => data.groups[n]);
    const techniques = cells.filter((c) => !c.hidden).map((c) => ({ techniqueID: c.dataset.t, score: +c.querySelector('i').textContent, comment: [...new Set(found(c.dataset.t).map((r) => `${data.groups[r[0]]}: ${r[3]}`))].join('\n'), enabled: true }));
    save('attack-layer.json', JSON.stringify({ name: names.length > 3 ? `${names.length} groups` : names.join(', '), versions: { attack: data.version.split('.')[0], navigator: '5.1.0', layer: '4.5' }, domain: 'enterprise-attack',
      description: root.dataset.about, techniques, gradient: { colors: ['#fff1e6', '#ff8a3d', '#a93c0b'], minValue: 0, maxValue: top } }, null, 1), 'application/json');
  });
  const asked = new URLSearchParams(location.search).get('who');
  const at = data.groups.indexOf(asked);
  if (at >= 0) pick.value = String(at);
  root.classList.add('live');
  draw();
})();
