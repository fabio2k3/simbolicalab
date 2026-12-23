import { el, num, filas, barras } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { lineas } from '../viz/lineas.js';
import { ajuste } from './acto2_comun.js';
const p = t => el('p', {}, t);
export default capitulo({ id: 'acto3-exactos', acto: 3, titulo: 'Algoritmos exactos', pregunta: '¿Se puede ser exacto sin probarlo todo?',
  textos: [['Si una rama no puede mejorar lo que ya tienes, no hace falta explorarla.'],
    ['Ramificación y poda, partir en mitades y programación dinámica pseudopolinomial.'],
    ['La poda es segura solo si la cota inferior es válida.', 'Si cota(rama) ≥ mejor, ninguna hoja de la rama mejora y puede descartarse.'],
    ['Siguen siendo exponenciales en el peor caso.', 'Partir en mitades cuesta del orden de 2^(n/2) en lugar de 2^n.'],
    ['Depende del parámetro: números pequeños favorecen la tabla; pocos elementos, las mitades.']],
  labs: [['t3_bb', 'Ramificación y poda', d => [p(`${d.bb.optimo_probado ? '✓ Óptimo probado' : '⚠ Óptimo no probado'}. ${num(d.combinaciones)} combinaciones.`), barras([['combinaciones', d.combinaciones], ['nodos', d.bb.nodos], ['hojas', d.bb.hojas], ['podados', d.bb.podados]]), p('El backend entrega solo los totales, no el árbol de búsqueda.'), barras([['operaciones con poda', d.bb.operaciones], ['fuerza bruta', d.fuerza_bruta.operaciones]]), ajuste({ formula: d.formula, error: d.bb.error, curva: d.curva, residuos: d.residuos }, d.puntos)]],
    ['t3_mitm', 'Mitades', d => [p(`Objetivo ${num(d.objetivo)}. Esquema de la partición:`), ...[d.numeros.slice(0, d.n >> 1), d.numeros.slice(d.n >> 1)].map((m, i) => el('p', { class: 'chips mono' }, `Mitad ${i + 1}: `, m.map(v => el('span', {}, num(v))))), barras(d.filas.map(f => [f.metodo, f.operaciones])), filas(d.filas, ['metodo', 'respuesta', 'operaciones'])]],
    ['t3_pseudopolinomial', 'Pseudopolinomial', d => [lineas([['operaciones', d.filas.map(f => ({ x: f.bits, y: f.operaciones }))]], 'operaciones según bits'), filas(d.filas)]]],
  ejercicio: ['¿Cuántas combinaciones de términos tiene la instancia por defecto de ramificación y poda?', 't3_bb', d => d.combinaciones] });
