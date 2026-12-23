import { el, num } from '../ui.js';
import { grafica } from '../viz/grafica.js';
export const nota = t => el('p', {}, t);
export const titulo = t => el('h4', {}, t);
export function ajuste(m, puntos) {
  return el('div', {}, el('p', { class: 'mono' }, `${m.formula} · error ${num(m.error)}`), grafica({ puntos, curva: m.curva, titulo: 'datos y ajuste' }),
    ...(m.residuos ? [grafica({ puntos: m.residuos, titulo: 'residuos', tallos: true })] : []));
}
