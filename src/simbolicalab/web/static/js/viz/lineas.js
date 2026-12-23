import { svg } from './grafica.js';
/* series: [[nombre, [{x,y}]]]. Cada serie se distingue por color y trazo. */
export function lineas(series, titulo, marcas = []) {
  const P = series.flatMap(s => s[1]).filter(p => p.y != null), xs = P.map(p => p.x), ys = P.map(p => p.y);
  const a = Math.min(...xs), b = Math.max(...xs), d = Math.max(...ys, 1), c = Math.min(...ys, 0);
  const X = x => 60 + 520 * (x - a) / (b - a || 1), Y = y => 230 - 200 * (y - c) / (d - c);
  const s = svg('svg', { viewBox: `0 0 600 ${255 + 18 * Math.ceil(series.length / 3)}`, role: 'img', 'aria-label': `${titulo}. Series: ${series.map(q => `${q[0]}, último valor ${q[1].at(-1)?.y}`).join('; ')}.` });
  s.append(svg('text', { x: 4, y: 14 }, titulo), svg('path', { class: 'eje', fill: 'none', d: 'M60 20V230H580' }), svg('text', { x: 4, y: 32 }, d.toPrecision(3)), svg('text', { x: 4, y: 230 }, c.toPrecision(3)), svg('text', { x: 60, y: 248 }, a), svg('text', { x: 580, y: 248, 'text-anchor': 'end' }, b));
  series.forEach(([nombre, datos], i) => {
    const estilo = { class: 'curva', style: `stroke:${['var(--acento)', 'var(--cian)', 'var(--texto)', 'var(--suave)', 'var(--mal)'][i % 5]}`, 'stroke-dasharray': ['0', '7 4', '2 3', '10 3 2 3', '14 4'][i % 5] };
    let t = '', abre = true;
    for (const p of datos) { if (p.y == null) { abre = true; continue; } t += `${abre ? 'M' : 'L'}${X(p.x)} ${Y(p.y)}`; abre = false; }
    const x = 60 + (i % 3) * 180, y = 265 + Math.floor(i / 3) * 18;
    s.append(svg('path', { ...estilo, d: t || 'M0 0' }), svg('line', { ...estilo, x1: x, x2: x + 28, y1: y, y2: y }), svg('text', { x: x + 34, y: y + 4 }, nombre));
  });
  for (const [x, nombre] of marcas) if (x >= a && x <= b) s.append(svg('line', { class: 'eje', x1: X(x), x2: X(x), y1: 30, y2: 230 }), svg('text', { x: X(x) + 3, y: 40 }, nombre));
  return s;
}
