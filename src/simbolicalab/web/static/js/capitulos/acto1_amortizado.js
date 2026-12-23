import { el, num, filas, barras } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { lineas } from '../viz/lineas.js';
import { arbol } from '../viz/arbol.js';
const dos = (s, t) => lineas([['real', s.map((p, i) => ({ x: p.i ?? i + 1, y: p.real }))], ['amortizado', s.map((p, i) => ({ x: p.i ?? i + 1, y: p.amortizado }))]], t);
function splay(a, nombre) {
  const M = new Map(a.nodos.map(n => [n.clave, n])), hacer = k => k == null ? null : { texto: k, hijos: [hacer(M.get(k).izq), hacer(M.get(k).der)] };
  return arbol(hacer(a.raiz), nombre);
}
export default capitulo({ id: 'acto1-amortizado', acto: 1, titulo: 'Análisis amortizado', pregunta: '¿Importa una operación cara aislada?',
  textos: [['Duplicar un arreglo es caro, pero ocurre pocas veces. Lo justo es repartir su costo.'],
    ['Contador binario, arreglo dinámico, árbol splay y Union-Find: las herramientas que aceleran al enumerador.'],
    ['El potencial actúa como ahorro: las operaciones baratas pagan por adelantado las caras.', 'Amortizado ĉᵢ = cᵢ + Φᵢ − Φᵢ₋₁. Si Φₙ ≥ Φ₀, la suma amortizada acota la suma real.'],
    ['k incrementos cambian menos de 2k bits. Con duplicación, cada inserción cuesta O(1) amortizado.'],
    ['Union por rango y compresión de caminos dejan cada operación de Union-Find casi constante.']],
  labs: [['t1_contador_binario', 'Contador', d => [dos(d.serie, 'costo por incremento'), el('p', { class: 'mono' }, `Total real ${num(d.total_real)}, amortizado ${num(d.total_amortizado)}. El contador termina en ${d.k.toString(2)} (bits calculados en el navegador).`)]],
    ['t1_arreglo_dinamico', 'Arreglo dinámico', d => d.configuraciones.map(c => el('div', {}, el('h4', {}, `Reducción: ${c.reduccion}`), dos(c.serie, 'costo por operación'), filas([c], ['operaciones', 'total_real', 'promedio_real', 'max_real', 'capacidad_final'])))],
    ['t1_splay', 'Splay', d => d.heuristicas.map(h => el('div', {}, el('h4', {}, `${h.heuristica}: costo total ${num(h.total_costo)}`), el('p', {}, 'Árbol inicial'), splay(h.arbol_inicial, 'inicial'), el('p', {}, 'Árbol final'), splay(h.arbol_final, 'final')))],
    ['t1_union_find', 'Union-Find', d => [el('h4', {}, 'Pasos totales'), barras(d.configuraciones.map(c => [c.nombre, c.pasos_totales])), el('h4', {}, 'Altura máxima'), barras(d.configuraciones.map(c => [c.nombre, c.altura_maxima])), filas(d.configuraciones, ['nombre', 'max_pasos_operacion', 'propiedades_ok', 'propiedad_violada'])]],
    ['t1_simetrias', 'Simetrías', d => [el('p', {}, `${num(d.total)} fórmulas, ${num(d.clases)} clases: reducción ×${num(d.reduccion)}.`), filas(d.por_tamano), el('p', { class: 'mono' }, d.ejemplos.map(e => e.join(' ≡ ')).join(' · '))]]],
  ejercicio: ['¿Cuántos bits se cambian en total al contar 64 veces desde cero?', 't1_contador_binario', d => d.total_real] });
