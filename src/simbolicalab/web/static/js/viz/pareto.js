import { svg } from './grafica.js';
export function pareto(nube, frente, elegir) {
  const L = e => Math.log10(Math.max(e, 1e-12)), es = [...nube, ...frente].filter(p => p.error != null);
  const lo = Math.min(...es.map(p => L(p.error))), hi = Math.max(...es.map(p => L(p.error))), t = Math.max(...es.map(p => p.tamano), 2);
  const X = v => 50 + 520 * (v - 1) / (t - 1), Y = e => 250 - 225 * (L(e) - lo) / (hi - lo || 1);
  const s = svg('svg', { viewBox: '0 0 600 280', role: 'group', 'aria-label': 'Error (escala logarítmica) frente a tamaño. Los puntos grandes forman el frente.' });
  s.append(svg('text', { x: 4, y: 14 }, 'error (log) / tamaño'));
  for (let i = 1; i <= t; i++) s.append(svg('text', { x: X(i), y: 272 }, i));
  for (const p of nube) if (p.error != null) s.append(svg('circle', { class: 'barra', cx: X(p.tamano), cy: Y(p.error), r: 3 }));
  for (const p of frente) if (p.error != null) {
    const c = svg('circle', { class: 'punto', cx: X(p.tamano), cy: Y(p.error), r: 8, tabindex: 0, role: 'button', 'aria-label': `${p.formula}, error ${p.error}` });
    c.append(svg('title', {}, `${p.formula} · error ${p.error.toPrecision(4)}`));
    c.onclick = () => elegir(p); c.onkeydown = e => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), elegir(p)); s.append(c);
  }
  return s;
}
