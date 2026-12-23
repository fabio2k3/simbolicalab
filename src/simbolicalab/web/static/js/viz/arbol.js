import { svg } from './grafica.js';
/* raiz: {texto, hijos:[...]}. Disposición en orden: las hojas ocupan columnas sucesivas. */
export function arbol(raiz, titulo) {
  let col = 0, alto = 0;
  const colocar = (n, p) => { const h = (n.hijos || []).map(c => c && colocar(c, p + 1)); alto = Math.max(alto, p);
    const v = h.filter(Boolean); n.x = v.length === 2 ? (v[0].x + v[1].x) / 2 : v.length === 1 ? v[0].x + (h[0] ? .5 : -.5) : col++; n.p = p; return n; };
  colocar(raiz, 0);
  const W = Math.max(col * 34, 300), H = alto * 44 + 40, s = svg('svg', { viewBox: `0 0 ${W} ${H}`, style: `min-width:${Math.min(W, 1400)}px`, role: 'img', 'aria-label': `${titulo}: altura ${alto}, ${col} hojas` });
  const X = n => (n.x + .5) * W / Math.max(col, 1), Y = n => n.p * 44 + 20;
  const dibujar = n => { for (const h of n.hijos || []) if (h) { s.append(svg('line', { class: 'eje', x1: X(n), y1: Y(n), x2: X(h), y2: Y(h) })); dibujar(h); }
    s.append(svg('circle', { class: 'barra', cx: X(n), cy: Y(n), r: 13 }), svg('text', { x: X(n), y: Y(n) + 4, 'text-anchor': 'middle' }, n.texto)); };
  dibujar(raiz);
  const caja = document.createElement('div'); caja.className = 'ancho'; caja.append(s); return caja;
}
