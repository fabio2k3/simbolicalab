import { el, num, tabla, laboratorio } from '../ui.js';
import { llamar } from '../api.js';
import { grafica } from '../viz/grafica.js';
import { explosion } from '../viz/explosion.js';
import { pareto } from '../viz/pareto.js';

const seccion = (t, ...c) => [el('h2', {}, t), ...c];
const p = t => el('p', {}, t);
const formal = (...c) => el('details', {}, el('summary', {}, 'Capa formal'), c);

function oraculo(d) {
  const r = d.resultado;
  return [el('p', { class: 'pregunta mono' }, r.formula ?? 'Sin fórmula'), p(`Error ${num(r.error)} con tamaño ${num(r.tamano)}. Ley oculta: ${d.conjunto.ley_oculta}. La media como referencia tiene error ${num(d.referencia_media.error)}.`),
    grafica({ puntos: d.puntos, curva: r.curva, titulo: 'datos y mejor fórmula' }),
    grafica({ puntos: r.residuos, titulo: 'residuos (observado − predicho)', tallos: true }),
    formal(p(`Costo teórico ${num(d.espacio.costo_teorico)}, real ${num(d.espacio.costo_real)}. ${d.espacio.coincide == null ? 'No se compara porque se agotó el presupuesto.' : d.espacio.coincide ? 'Coinciden.' : 'No coinciden.'}`),
      tabla(['mejora', 'tamaño', 'error'], d.mejoras.eventos.map(e => [e.formula, e.tamano, num(e.error)])))];
}
function espacio(d, j) {
  const hora = Math.min(j.parametros.ops_por_segundo * 3600, 9e15);
  const a = d.alcanzable.find(x => Number(x.operaciones) === Math.round(hora))?.mayor_tamano;
  return [explosion(d.filas, a), p(a == null ? 'No hay dato del alcance en 1 hora.' : `Suponiendo ${num(j.parametros.ops_por_segundo)} operaciones por segundo, en 1 hora alcanzas el tamaño ${a}.`),
    formal(tabla(['tamaño', 'fórmulas', 'acumuladas', 'operaciones', 'segundos'], d.filas.map(f => [f.tamano, num(f.formulas), num(f.acumuladas), num(f.costo_operaciones), num(f.segundos_estimados)])))];
}
function frente(d) {
  const vista = el('div');
  const ver = f => vista.replaceChildren(el('p', { class: 'mono' }, `${f.formula}  (error ${num(f.error)})`), grafica({ puntos: d.puntos, curva: f.curva, titulo: 'curva elegida' }));
  if (d.frente.length) ver(d.frente.at(-1));
  return [p('Toca un punto grande para ver su curva.'), pareto(d.nube, d.frente, ver), vista];
}

function reto() {
  const entrada = el('input', { type: 'number', 'aria-label': 'Tu predicción' }), res = el('p', { role: 'status' });
  const comprobar = el('button', { type: 'button', onclick: async () => {
    if (!entrada.value) return res.textContent = 'Escribe un número primero.';
    res.textContent = 'Comprobando…';
    const j = await llamar('t1_espacio', { max_tam: 3 });
    if (!j.ok) return res.textContent = j.error.mensaje;
    const v = j.datos.filas.at(-1).acumuladas, bien = BigInt(entrada.value) === BigInt(v);
    res.textContent = bien ? `Correcto: son ${num(v)}.` : `Son ${num(v)}. Cuenta las hojas, luego el unario y los binarios.`;
    if (bien) res.dispatchEvent(new CustomEvent('logro', { bubbles: true }));
  } }, 'Comprobar');
  return [p('Con la variable x, las constantes 1 y 2, sqrt y las cuatro operaciones, ¿cuántas fórmulas hay de tamaño 3 o menos? El tamaño es el número de nodos.'), entrada, ' ', comprobar, res];
}

export default {
  id: 'acto1-oraculo', acto: 1, titulo: 'El oráculo y la explosión', pregunta: '¿Cuántas fórmulas puedes probar antes de rendirte?', endpoints: ['t1_oraculo', 't1_espacio', 't1_pareto'],
  render(c) {
    c.append(...[
      ...seccion('Problema', p('Tienes distancias y periodos de planetas. Buscas una fórmula que los explique, sin saber su forma.'),
        formal(p('Dados puntos (xᵢ, yᵢ), una gramática G y un tamaño s, hallar f en G con |f| ≤ s que minimice el error.'))),
      ...seccion('Algoritmo', p('El oráculo prueba todas las fórmulas, de menor a mayor tamaño, y guarda la mejor. Es lento, pero sirve de referencia para juzgar a los demás.')),
      ...seccion('Correctitud', p('Después de cada candidata, la fórmula guardada es la de menor error entre las ya vistas.'),
        formal(p('Invariante: tras k candidatas, mejor = argmin del error sobre las k primeras. Vale para k = 1; cada paso reemplaza solo si mejora. Al terminar se han visto todas las de tamaño ≤ s.'))),
      ...seccion('Costo', p('Contamos operaciones, no segundos. Cada fórmula se evalúa en todos los puntos.'),
        formal(p('Con t hojas, u unarios y b binarios: N(1) = t; N(s) = u·N(s−1) + b·Σ N(i)·N(s−1−i). El crecimiento es exponencial en s.'), laboratorio('t1_espacio', espacio, v => {
          const h = Math.min(v.ops_por_segundo * 3600, 9e15);
          return { ...v, presupuestos: [...v.presupuestos.slice(0, 7), Math.round(h)] };
        }))),
      ...seccion('¿Se puede mejorar?', p('A veces no hace falta una sola ganadora: el frente de Pareto muestra cuánto error compra cada nodo extra. Más adelante evitarás repetir trabajo con programación dinámica.'), laboratorio('t1_pareto', frente)),
      ...seccion('Laboratorio', p('Ejecuta el oráculo. Prueba un preset y sube el tamaño máximo.'), laboratorio('t1_oraculo', oraculo)),
      ...seccion('Ejercicios', ...reto())
    ]);
  }
};
