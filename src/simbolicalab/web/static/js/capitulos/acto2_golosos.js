import { el, num, filas, pasos } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { ajuste, nota, titulo } from './acto2_comun.js';
function matroide(d) {
  const vistos = k => new Map(d.goloso.pasos.slice(0, k + 1).map(p => [p.elemento, p.aceptado]));
  return [nota(`${d.axiomas.cumple ? '✓ Cumple los axiomas de matroide.' : '✗ No es un matroide: ' + d.axiomas.mensaje} Goloso ${num(d.goloso.costo)}, óptimo ${num(d.optimo.costo)}: ${d.goloso_es_optimo ? 'el goloso acierta.' : 'el goloso falla.'}`),
    pasos(d.goloso.pasos, (p, k) => { const v = vistos(k); return el('div', {}, nota(`${p.aceptado ? '✓ Acepta' : '✗ Rechaza'} ${d.elementos[p.elemento].formula} (costo ${num(p.costo)})`),
      el('p', { class: 'chips mono' }, d.elementos.map(e => el('span', { class: (v.has(e.indice) ? v.get(e.indice) ? 'si' : 'no' : '') + (e.indice === p.elemento ? ' ahora' : '') }, e.formula)))); })];
}
export default capitulo({ id: 'acto2-golosos', acto: 2, titulo: 'Golosos y matroides', pregunta: '¿Cuándo basta elegir lo mejor de ahora?',
  textos: [['Elegir siempre la mejor opción inmediata es rápido. A veces es perfecto y a veces no.'],
    ['El goloso ordena los candidatos y acepta cada uno si conserva la independencia.'],
    ['En un matroide el goloso es óptimo. La independencia lineal de columnas forma uno.', 'Si el goloso difiriera de una base mejor, el axioma de intercambio daría un elemento que el goloso debió elegir antes.'],
    ['Ordenar cuesta O(n log n), más una prueba de independencia por elemento.'],
    ['Elegir términos para minimizar el error no tiene estructura de matroide: ahí el goloso no garantiza nada.']],
  labs: [['t2_matroides', 'Matroides', matroide],
    ['t2_goloso', 'Goloso de términos', d => [pasos(d.pasos, p => nota(`Elige ${p.termino} (costo ${p.costo}); error ${num(p.error)}.`)), nota(`Error goloso ${num(d.goloso.error)}, exacto ${num(d.exacto.error)} (${d.exacto.terminos.join(', ')}). Razón ${num(d.razon_error)}.`), titulo('Modelo goloso'), ajuste({ ...d.goloso, curva: d.curva, residuos: d.residuos }, d.puntos)]]],
  ejercicio: ['¿Cuál es el rango (tamaño de una base) del matroide lineal por defecto?', 't2_matroides', d => d.rango_lineal] });
