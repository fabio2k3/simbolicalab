import { svg } from './grafica.js';
/* Tasa de éxito (punto) con su intervalo de Wilson (barra). */
export function wilson(curva) {
  const s = svg('svg', { viewBox: '0 0 600 260', role: 'img', 'aria-label': 'Tasa de éxito: ' + curva.map(c => `${c.presupuesto}: ${c.tasa.toFixed(2)}`).join(', ') });
  const Y = v => 220 - 190 * v;
  s.append(svg('text', { x: 4, y: 14 }, 'tasa de éxito e intervalo de Wilson'), svg('text', { x: 4, y: Y(1) + 4 }, '1'), svg('text', { x: 4, y: Y(0) + 4 }, '0'), svg('path', { class: 'eje', d: 'M25 30V220H590' }));
  curva.forEach((c, i) => { const x = 40 + (i + .5) * 540 / curva.length, [a, b] = c.intervalo_wilson;
    s.append(svg('path', { class: 'curva', d: `M${x} ${Y(a)}V${Y(b)}M${x - 8} ${Y(a)}h16M${x - 8} ${Y(b)}h16` }), svg('circle', { class: 'punto', cx: x, cy: Y(c.tasa), r: 6 }), svg('text', { x, y: 242, 'text-anchor': 'middle' }, c.presupuesto)); });
  return s;
}
