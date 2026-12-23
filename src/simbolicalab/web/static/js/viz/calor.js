import { el, num, insignia } from '../ui.js';
const METRICAS = { error_relativo: 'Error dentro de muestra', error_prueba_relativo: 'Error fuera de muestra', operaciones: 'Operaciones' };
export function calor(d) {
  const sel = (nombre, ops) => el('label', {}, nombre + ' ', el('select', { onchange: () => pintar() }, ops.map(([v, t]) => el('option', { value: v }, t))), ' ');
  const m = sel('Métrica', Object.entries(METRICAS)), f = sel('Solvers', [['todos', 'Todos'], ['exactos', 'Sin heurísticos'], ['heur', 'Heurísticos']]),
    o = sel('Orden', [['original', 'Original'], ['operaciones_totales', 'Menos operaciones'], ['error_relativo_mediano', 'Menor error mediano']]), vista = el('div', { class: 'ancho' });
  const valor = l => l.querySelector('select').value;
  function pintar() {
    const metrica = valor(m), filtro = valor(f), orden = valor(o), B = d.matriz.benchmarks;
    let S = d.solvers.filter(s => filtro === 'todos' || s.heuristico === (filtro === 'heur'));
    if (orden !== 'original') S = [...S].sort((a, b) => (d.resumen_por_solver[a.id][orden] ?? Infinity) - (d.resumen_por_solver[b.id][orden] ?? Infinity));
    const celdas = new Map(d.filas.map(x => [x.benchmark + '|' + x.solver, x]));
    const ganadores = metrica === 'error_relativo' ? d.ganadores.en_muestra : metrica === 'error_prueba_relativo' ? d.ganadores.fuera_de_muestra : {};
    /* Intensidad por columna en escala logarítmica: más intenso = mejor (menor). */
    const rango = new Map(B.map(b => { const v = d.filas.filter(x => x.benchmark === b && x[metrica] != null).map(x => Math.log10(Number(x[metrica]) + 1e-15)); return [b, [Math.min(...v), Math.max(...v)]]; }));
    vista.replaceChildren(el('table', { class: 'calor' }, el('caption', {}, `${METRICAS[metrica]}. Más intenso es menor. ★ marca al ganador que indica el backend.`),
      el('tr', {}, el('th', {}, 'solver'), el('th', {}, 'garantía'), B.map(b => el('th', { scope: 'col' }, b.replaceAll('_', ' ')))),
      S.map(s => el('tr', {}, el('th', { scope: 'row' }, s.id), el('td', {}, insignia(s.garantia)), B.map(b => {
        const x = celdas.get(b + '|' + s.id), v = x?.[metrica], [a, z] = rango.get(b), gana = ganadores[b] === s.id;
        const q = v == null ? 0 : z > a ? (z - Math.log10(Number(v) + 1e-15)) / (z - a) : 1;
        return el('td', { style: `--q:${q}`, title: x?.formula ?? 'sin dato', ...(gana ? { class: 'gana' } : {}) }, (gana ? '★ ' : '') + (v == null ? '—' : metrica !== 'operaciones' && v !== 0 && Math.abs(v) < .001 ? v.toExponential(1) : num(v)) + (x?.agotado ? ' (parcial)' : ''));
      })))));
  }
  pintar();
  return el('div', {}, m, f, o, vista);
}
