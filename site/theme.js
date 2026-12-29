// Light or dark, as the reader chose. Without a choice the system decides. It runs before the page is painted, so the other theme never flashes.
(() => {
  const KEY = 'site-theme', root = document.documentElement, dark = matchMedia('(prefers-color-scheme: dark)');
  try { const kept = localStorage.getItem(KEY); if (kept === 'light' || kept === 'dark') root.dataset.theme = kept; } catch { /* no storage: the choice lasts until the page is closed */ }
  const show = () => {
    const box = document.getElementById('theme'), now = root.dataset.theme || (dark.matches ? 'dark' : 'light');
    if (!box) return;
    box.hidden = false;
    box.dataset.current = now;
    box.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.set === now)));
  };
  document.addEventListener('DOMContentLoaded', () => {
    show();
    document.getElementById('theme')?.addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      root.dataset.theme = b.dataset.set;
      try { localStorage.setItem(KEY, b.dataset.set); } catch { /* the same */ }
      show();
    });
  });
  dark.addEventListener('change', show);
  addEventListener('storage', (e) => { if (e.key === KEY && e.newValue) { root.dataset.theme = e.newValue; show(); } });
})();
