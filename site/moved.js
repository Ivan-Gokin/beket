// A page that became a part of the book: go there, and keep the part of the address after #.
(() => {
  const own = document.currentScript.dataset, part = location.hash.slice(1), parts = JSON.parse(own.parts);
  location.replace(Object.hasOwn(parts, part) ? parts[part] : own.to);
})();
