import { el, num, filas } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { lineas } from '../viz/lineas.js';
import { cinta } from '../viz/cinta.js';
const cota = (n, c) => el('p', {}, `${n}: c = ${num(c.c)}, n0 = ${c.n0}. ${c.se_cumple ? 'Se cumple hasta ' + num(c.hasta) : 'Falla; primer contraejemplo: ' + JSON.stringify(c.primer_contraejemplo)}.`);
export default capitulo({ id: 'acto1-modelos', acto: 1, titulo: 'Modelos y asintótica', pregunta: '¿Depende el costo de la máquina?',
  textos: [['Una máquina de Turing camina celda a celda; el modelo RAM salta a cualquier posición.'],
    ['Simulamos una máquina paso a paso y comparamos sus pasos con las comparaciones en RAM.'],
    ['La máquina de palíndromos borra los extremos iguales hasta vaciar la cinta o hallar una diferencia.', 'Invariante: la palabra es palíndromo si y solo si lo es la parte no borrada.'],
    ['En una cinta, reconocer palíndromos es cuadrático; en RAM, lineal. Ambos son polinomiales.', 'f ∈ O(g) si existen c > 0 y n0 tales que f(n) ≤ c·g(n) para todo n ≥ n0.'],
    ['Probar valores hasta un límite puede refutar una constante, pero no demuestra la cota para todo n.']],
  labs: [['t1_turing', 'Máquina de Turing', d => [cinta(d), el('details', {}, el('summary', {}, 'Tabla de transiciones'), filas(d.transiciones))]],
    ['t1_ram_vs_turing', 'RAM y Turing', d => [lineas([['pasos Turing', d.filas.map(f => ({ x: f.n, y: f.pasos_turing }))], ['comparaciones RAM', d.filas.map(f => ({ x: f.n, y: f.comparaciones_ram }))]], 'costo según n'), filas(d.filas), filas(d.incrementos)]],
    ['t1_asintotica', 'Cotas asintóticas', d => [lineas([['f(n)', d.serie.map(p => ({ x: p.n, y: p.f }))], ['c superior·g', d.serie.map(p => ({ x: p.n, y: p.c_sup_g }))], ['c inferior·g', d.serie.map(p => ({ x: p.n, y: p.c_inf_g }))]], 'f frente a c·g',
      [[d.cota_superior.n0, 'n0'], [d.cota_superior.primer_contraejemplo, 'contraejemplo'].filter(v => v != null)].filter(m => typeof m[0] === 'number')), cota('Cota superior', d.cota_superior), cota('Cota inferior', d.cota_inferior), filas(d.razones)]]],
  ejercicio: ['¿En cuántos pasos decide la máquina por defecto la entrada 0110?', 't1_turing', d => d.resultado.pasos] });
