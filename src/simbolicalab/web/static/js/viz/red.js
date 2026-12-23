import { el, num } from '../ui.js';
import { svg } from './grafica.js';
/* Edmonds-Karp: el flujo del paso k se reconstruye sumando los cuellos de los caminos de la traza. */
export function red(d) {
  const nivel = new Map([[d.nodos.find(n => n.tipo === 'fuente')?.id ?? d.nodos[0].id, 0]]);
  for (const [u, l] of nivel) for (const a of d.aristas) if (a.de === u && !nivel.has(a.a)) nivel.set(a.a, l + 1);
  const fin = Math.max(...nivel.values()), cols = new Map();
  for (const n of d.nodos) { const l = n.tipo === 'sumidero' ? fin : nivel.get(n.id) ?? fin; (cols.get(l) ?? cols.set(l, []).get(l)).push(n); }
  const H = Math.max(...[...cols.values()].map(c => c.length)) * 56 + 20, pos = new Map();
  for (const [l, c] of cols) c.forEach((n, i) => pos.set(n.id, [50 + 600 * l / (fin || 1), (i + .5) * H / c.length]));
  const ev = d.traza.eventos, completa = !d.traza.truncada, total = ev.length + 1;
  let k = 0;
  const vista = el('div', { class: 'ancho' }), info = el('p', { role: 'status' });
  function pintar() {
    const flujo = d.aristas.map(() => 0);
    for (const e of ev.slice(0, k)) for (const x of e.arcos) flujo[x.arista] += (x.sentido === 'directo' ? 1 : -1) * e.cuello;
    const actual = ev[k - 1], camino = new Set(actual?.arcos.map(x => x.arista)), corte = k === ev.length && completa;
    const s = svg('svg', { viewBox: `0 0 700 ${H}`, style: 'min-width:600px', role: 'img', 'aria-label': `Red de flujo, paso ${k}` });
    d.aristas.forEach((a, i) => {
      const [x1, y1] = pos.get(a.de), [x2, y2] = pos.get(a.a), cortada = corte && a.en_el_corte;
      s.append(svg('line', { x1, y1, x2, y2, class: 'eje', style: cortada ? 'stroke:var(--mal);stroke-width:4;stroke-dasharray:8 4' : camino.has(i) ? 'stroke:var(--acento);stroke-width:4' : '' }),
        svg('text', { x: x1 + (x2 - x1) * .3, y: y1 + (y2 - y1) * .3 }, `${flujo[i]}/${num(a.capacidad)}${cortada ? ' ✂' : ''}`));
    });
    for (const n of d.nodos) { const [x, y] = pos.get(n.id); s.append(svg('circle', { class: 'punto', cx: x, cy: y, r: 9 }), svg('text', { x, y: y - 13, 'text-anchor': 'middle' }, n.etiqueta)); }
    vista.replaceChildren(s);
    info.textContent = k === 0 ? 'Red sin flujo.' : `Camino ${actual.numero}: cuello ${actual.cuello}, flujo total ${actual.flujo_total}.${corte ? ` Corte mínimo (líneas discontinuas con ✂): capacidad ${d.corte.capacidad}.` : ''}`;
  }
  const boton = (t, dk) => el('button', { type: 'button', onclick: () => { k = Math.max(0, Math.min(total - 1, k + dk)); pintar(); } }, t);
  pintar();
  return el('div', {}, boton('← Anterior', -1), boton('Siguiente camino →', 1), boton('Ver corte final', total), info, vista, completa ? '' : el('p', { class: 'aviso' }, 'Traza truncada: no se puede mostrar el flujo final.'));
}
