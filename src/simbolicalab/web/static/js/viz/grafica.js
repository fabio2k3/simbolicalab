const NS = 'http://www.w3.org/2000/svg';
export function svg(tag, at = {}, texto) { const n = document.createElementNS(NS, tag); for (const k in at) n.setAttribute(k, at[k]); if (texto != null) n.textContent = texto; return n; }
/* Puntos + curva; con tallos=true dibuja residuos desde cero. y null corta la línea. */
export function grafica({ puntos = [], curva = [], titulo, tallos = false }) {
  const todos = [...puntos, ...curva].filter(p => p.y != null), xs = todos.map(p => p.x), ys = todos.map(p => p.y);
  if (tallos) ys.push(0);
  const [a, b, c, d] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const X = x => 60 + 520 * (x - a) / (b - a || 1), Y = y => 250 - 230 * (y - c) / (d - c || 1);
  const s = svg('svg', { viewBox: '0 0 600 280', role: 'img', 'aria-label': `${titulo}: ${puntos.length} puntos; x de ${a.toPrecision(3)} a ${b.toPrecision(3)}, y de ${c.toPrecision(3)} a ${d.toPrecision(3)}` });
  s.append(svg('path', { class: 'eje', fill: 'none', d: 'M60 20V250H580' }), svg('text', { x: 62, y: 14 }, titulo),
    svg('text', { x: 4, y: 28 }, d.toPrecision(3)), svg('text', { x: 4, y: 250 }, c.toPrecision(3)), svg('text', { x: 60, y: 268 }, a.toPrecision(3)), svg('text', { x: 540, y: 268 }, b.toPrecision(3)));
  let trazo = '', abre = true;
  for (const p of curva) { if (p.y == null) { abre = true; continue; } trazo += `${abre ? 'M' : 'L'}${X(p.x)} ${Y(p.y)}`; abre = false; }
  if (trazo) s.append(svg('path', { class: 'curva', d: trazo }));
  if (tallos) s.append(svg('line', { class: 'eje', x1: 60, x2: 580, y1: Y(0), y2: Y(0) }));
  for (const p of puntos) if (p.y != null) {
    if (tallos) s.append(svg('line', { class: 'curva', x1: X(p.x), x2: X(p.x), y1: Y(0), y2: Y(p.y) }));
    s.append(svg('circle', { class: 'punto', cx: X(p.x), cy: Y(p.y), r: 4 }));
  }
  return s;
}
