import { el, filas, laboratorio } from '../ui.js';
import { calor } from '../viz/calor.js';
import { lineas } from '../viz/lineas.js';
function resultado(d) {
  const c = d.curvas;
  return [calor(d), el('h4', {}, 'Resumen por solver'), filas(Object.entries(d.resumen_por_solver).map(([solver, r]) => ({ solver, ...r }))),
    el('details', {}, el('summary', {}, 'Fórmulas encontradas'), filas(d.filas, ['benchmark', 'solver', 'formula', 'tamano'])),
    c ? lineas([['ley', c.ley], ...Object.entries(c.por_solver)], `curvas en ${c.benchmark}`, [[c.limite_ajuste, 'límite de ajuste']]) : null].filter(Boolean);
}
export default { id: 'capstone', acto: 5, titulo: 'Capstone', pregunta: '¿Qué solver gana y cuándo?', endpoints: ['capstone_comparar'],
  render(c) {
    c.append(el('p', {}, 'Todos los solvers frente a los mismos problemas. Un ganador en estos datos no es un ganador en general. Elige «curvas_de» para comparar las curvas de un benchmark.'), laboratorio('capstone_comparar', resultado));
  } };
