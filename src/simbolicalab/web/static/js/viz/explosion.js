import { svg } from './grafica.js';
export function explosion(filas, alcance) {
  const max = Math.max(...filas.map(f => f.log10_formulas), 1), w = 540 / filas.length;
  const s = svg('svg', { viewBox: '0 0 600 280', role: 'img', 'aria-label': `Fórmulas por tamaño en escala logarítmica. En una hora se llega a tamaño ${alcance ?? 'no definido'}.` });
  s.append(svg('text', { x: 4, y: 14 }, 'fórmulas (escala log: 10ⁿ)'));
  filas.forEach((f, i) => {
    const h = 220 * Math.max(0, f.log10_formulas) / max, x = 40 + i * w;
    const r = svg('rect', { class: f.tamano <= alcance ? 'barra si' : 'barra', x, y: 250 - h, width: w * .75, height: h });
    r.append(svg('title', {}, `tamaño ${f.tamano}: 10^${f.log10_formulas.toFixed(1)} fórmulas`));
    s.append(r, svg('text', { x, y: 266 }, f.tamano));
    if (f.tamano === alcance) s.append(svg('line', { class: 'curva', 'stroke-dasharray': '5', x1: x + w * .88, x2: x + w * .88, y1: 30, y2: 250 }), svg('text', { x: Math.min(x, 420), y: 28 }, `1 hora: hasta tamaño ${alcance}`));
  });
  if (alcance > filas.at(-1).tamano) s.append(svg('line', { class: 'curva', 'stroke-dasharray': '5', x1: 585, x2: 585, y1: 30, y2: 250 }), svg('text', { x: 580, y: 28, 'text-anchor': 'end' }, `1 hora: hasta tamaño ${alcance} (fuera de la gráfica) →`));
  return s;
}
