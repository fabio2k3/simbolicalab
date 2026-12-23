import { el, num, filas, laboratorio, insignia } from '../ui.js';
import { grafica } from '../viz/grafica.js';
const p = t => el('p', {}, t);
function resultado(d) {
  const r = d.resultado;
  return [el('p', {}, insignia(d.garantia), ` Solver: ${d.solver}${d.heuristico ? ' (heurístico)' : ''}.`),
    el('p', { class: 'pregunta mono' }, r.formula ?? 'Sin fórmula'),
    p(`Error ${num(r.error)} (relativo ${num(d.error_relativo)}), tamaño ${num(r.tamano)}.${d.error_prueba != null ? ` Error fuera de muestra: ${num(d.error_prueba)}.` : ''}${d.ley ? ` Ley oculta: ${typeof d.ley === 'string' ? d.ley : d.conjunto.ley_oculta}.` : ''}`),
    grafica({ puntos: [...d.puntos, ...(d.puntos_prueba ?? [])], curva: d.curva ?? [], titulo: 'datos y fórmula' }),
    d.residuos ? grafica({ puntos: d.residuos, titulo: 'residuos', tallos: true }) : null].filter(Boolean);
}
export default { id: 'libre', acto: 4, titulo: 'Laboratorio libre', pregunta: '¿Encuentras tu propia ley?', endpoints: ['libre_resolver', 'datasets'],
  render(c) {
    c.append(p('Elige los datos (un preset, una ley construida o tu propio CSV con «personalizado»), un solver y un presupuesto.'), laboratorio('libre_resolver', resultado),
      el('details', {}, el('summary', {}, 'Explorar los conjuntos de datos'), laboratorio('datasets', d => d.conjuntos.map(s => el('div', {}, el('h4', {}, s.titulo ?? s.nombre), p(s.descripcion ?? ''),
        grafica({ puntos: s.puntos, curva: s.curva_ley ?? [], titulo: s.ley_oculta ?? 'datos' }), el('details', {}, el('summary', {}, 'Puntos'), filas(s.puntos)))))));
  } };
