import { el, num, filas, insignia } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { red } from '../viz/red.js';
import { nota, titulo } from './acto2_comun.js';
export default capitulo({ id: 'acto2-flujo', acto: 2, titulo: 'Flujo y corte mínimo', pregunta: '¿Qué subexpresiones conviene compartir?',
  textos: [['Varias fórmulas usan las mismas piezas. Una pieza se paga una sola vez.'],
    ['Modelamos la elección como una red y calculamos un flujo máximo con Edmonds-Karp.'],
    ['El corte mínimo separa lo que se elige de lo que se descarta.', 'Flujo máximo = corte mínimo. La ganancia óptima es la suma de beneficios menos la capacidad del corte.'],
    ['Edmonds-Karp usa caminos aumentantes más cortos: O(V·E²).'],
    ['Con límites adicionales, como un máximo de piezas, el problema deja de ser un simple corte.']],
  labs: [['t2_flujo', 'Edmonds-Karp', d => [el('p', {}, insignia(d.garantia), ` Flujo máximo ${num(d.flujo_maximo)} con ${d.caminos} caminos.`), red(d),
    ...(d.seleccion?.formulas ? [nota(`Ganancia ${num(d.seleccion.ganancia)}; compartir ahorra ${num(d.seleccion.ahorro_por_compartir)}.`), titulo('Fórmulas'), filas(d.seleccion.formulas, ['formula', 'beneficio', 'elegida']), titulo('Subexpresiones'), filas(d.seleccion.subexpresiones, ['formula', 'costo', 'compartida', 'elegida'])] : [])]]],
  ejercicio: ['¿Cuál es el flujo máximo de la red por defecto?', 't2_flujo', d => d.flujo_maximo] });
