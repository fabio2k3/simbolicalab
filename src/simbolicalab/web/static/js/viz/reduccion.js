import { svg } from './grafica.js';
export function diagrama() {
  const s = svg('svg', { viewBox: '0 0 600 110', role: 'img', 'aria-label': 'Reducción en tiempo polinomial de suma de subconjuntos sin límite a la decisión de regresión simbólica' });
  [[10, 'Suma de subconjuntos', 'NP-completo'], [390, 'Regresión simbólica', 'NP-difícil']].forEach(([x, a, b]) =>
    s.append(svg('rect', { x, y: 20, width: 200, height: 70, rx: 10, fill: 'none', class: 'curva' }), svg('text', { x: x + 100, y: 50, 'text-anchor': 'middle' }, a), svg('text', { x: x + 100, y: 72, 'text-anchor': 'middle' }, b)));
  s.append(svg('path', { class: 'curva', d: 'M215 55H380M368 47L382 55L368 63' }), svg('text', { x: 298, y: 45, 'text-anchor': 'middle' }, 'reducción polinomial'));
  return s;
}
