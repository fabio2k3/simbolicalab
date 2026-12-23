export function operaciones(costo) {
  const d = document.createElement('div');
  if (!costo) { d.textContent = 'Este experimento no cuenta operaciones.'; return d; }
  const total = Number(costo.operaciones), f = n => Math.round(n).toLocaleString('es');
  d.innerHTML = '<div class="total"></div>operaciones contadas<div class="ops"></div>';
  for (const [k, v] of Object.entries(costo.por_categoria)) {
    const a = document.createElement('span'), b = document.createElement('i'), c = document.createElement('span');
    a.textContent = k; b.style.width = `${total ? 100 * v / total : 0}%`; c.textContent = f(v); d.lastChild.append(a, b, c);
  }
  const n = d.firstChild, t0 = performance.now(), quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
  (function paso(t) { const q = quieto ? 1 : Math.min(1, Math.max(0, t - t0) / 600); n.textContent = f(total * q); if (q < 1) requestAnimationFrame(paso); })(t0);
  return d;
}
