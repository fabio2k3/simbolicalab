import { el, num, filas, barras } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { arbol } from '../viz/arbol.js';
const decision = n => n.pregunta ? { texto: n.pregunta.join(':'), hijos: [decision(n.si), decision(n.no)] } : { texto: n.salida.join('') };
export default capitulo({ id: 'acto1-cotas', acto: 1, titulo: 'Cotas inferiores', pregunta: '¿Cuánto es inevitable mirar?',
  textos: [['A veces ningún ingenio basta: hay un mínimo de trabajo que todo algoritmo debe hacer.'],
    ['Usamos árboles de decisión, adversarios y preguntas de sí o no.'],
    ['Cada ejecución sigue un camino del árbol, y respuestas distintas necesitan hojas distintas.', 'Un árbol binario de altura h tiene a lo sumo 2^h hojas, así que h ≥ ⌈log₂ hojas⌉.'],
    ['Ordenar por comparaciones exige ⌈log₂ n!⌉ comparaciones, es decir Ω(n log n).'],
    ['Solo si se cambia el modelo: contar claves pequeñas esquiva la cota porque no compara.']],
  labs: [['t1_cotas_orden', 'Ordenar', d => { const a = d.arbol_de_decision; return [el('p', {}, `Árbol de ${a.algoritmo}, n = ${a.n}: altura ${a.altura}, ${a.hojas} hojas, cota ${a.cota}. Izquierda: sí; derecha: no.`), arbol(decision(a.arbol), 'árbol de decisión'), filas(d.peor_caso_exacto), filas(d.cota_tabla ?? d.tabla_cota)]; }],
    ['t1_adversario', 'Adversario', d => [el('p', {}, `n = ${d.n}. Cota: ${d.cota_consultas} consultas.`), filas(d.filas, ['algoritmo', 'consultas', 'respuesta', 'correcto_contra_adversario', 'instancia_que_lo_engana'])]],
    ['t1_omision', 'Omitir candidatas', d => [el('p', {}, `Óptima: ${d.formula_optima}, entre ${num(d.n_candidatas)} candidatas.`), filas(d.filas)]],
    ['t1_conteo', 'Sin comparar', d => [filas(d.filas), barras(d.filas.flatMap(f => [[`conteo n=${f.n}`, f.operaciones_conteo], [`mergesort n=${f.n}`, f.comparaciones_mergesort]]))]],
    ['t1_identificacion', 'Identificar la ley', d => [el('p', {}, `${d.n_clases_distinguibles} clases: cota ${d.cota_consultas}, peor caso ${d.peor_caso}, media ${num(d.medio)}.`), el('p', { class: 'mono' }, `Camino hasta ${d.ley.formula}:`), filas(d.ley.camino, ['x', 'umbral', 'respuesta'])]]],
  ejercicio: ['¿Cuántas preguntas de sí o no hacen falta, como mínimo, para distinguir las clases de fórmulas por defecto?', 't1_identificacion', d => d.cota_consultas] });
