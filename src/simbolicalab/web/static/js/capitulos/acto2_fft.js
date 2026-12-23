import { el, num, filas, barras } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { lineas } from '../viz/lineas.js';
import { grafica } from '../viz/grafica.js';
import { ajuste, nota, titulo } from './acto2_comun.js';
const esp = (e, t, marcas) => lineas([['amplitud', e.map(p => ({ x: p.frecuencia, y: p.amplitud }))]], t, marcas);
export default capitulo({ id: 'acto2-fft', acto: 2, titulo: 'FFT y espectro', pregunta: '¿Qué ritmo esconden los datos?',
  textos: [['Los datos oscilan. Probar frecuencias dentro del enumerador sería carísimo.'],
    ['La FFT calcula el espectro; sus picos proponen términos sin(2πft).'],
    ['La FFT calcula exactamente la transformada discreta. Elegir picos es, en cambio, una heurística.', 'Se separa en índices pares e impares: X[k] = P[k] + ω^k·I[k] y X[k+N/2] = P[k] − ω^k·I[k].'],
    ['La transformada directa cuesta N²; la FFT, N log N.', 'T(N) = 2T(N/2) + Θ(N) = Θ(N log N).'],
    ['Muestrear demasiado lento confunde frecuencias (aliasing). Ningún algoritmo recupera lo que no se midió.']],
  labs: [['t2_espectro', 'Espectro', d => [el('div', {}, esp(d.espectro, 'espectro y picos', d.picos.map(p => [p.frecuencia, `pico ${num(p.frecuencia_refinada)}`]))), filas(d.picos), nota('Términos propuestos: ' + d.terminos_propuestos.join(', ')), ajuste(d.resultado, d.puntos)]],
    ['t2_alias', 'Aliasing', d => [nota(d.hay_alias ? `Hay alias: ${num(d.frecuencia_verdadera)} se ve cerca de ${num(d.frecuencia_alias_predicha)}.` : 'No hay alias.'),
      ...[['Original', d.original], ['Submuestreado', d.submuestreado]].flatMap(([n, o]) => [titulo(`${n}: pico ${num(o.pico)}, Nyquist ${num(o.nyquist)}`), grafica({ puntos: o.puntos, titulo: 'señal' }), esp(o.espectro, 'espectro', [[o.pico, 'pico']])])]],
    ['t2_multiplicar_fft', 'Multiplicar', d => [lineas(['escolar', 'karatsuba', 'fft'].map(m => [m, d.filas.map(f => ({ x: f.n, y: f['operaciones_' + m] }))]), 'operaciones según n'), filas(d.filas), titulo('Redondeo'), filas(d.redondeo), nota(`Variante defectuosa (n = ${d.variante_defectuosa.n}): ${d.variante_defectuosa.correcta ? 'correcta' : 'falla en ' + d.variante_defectuosa.coeficientes_distintos + ' coeficiente(s)'}.`)]],
    ['t2_maestro', 'Teorema maestro', d => [el('p', { class: 'mono' }, `Caso: ${d.caso.caso} · ${d.caso.notacion}`), titulo('Trabajo por nivel del árbol de recurrencia'), barras(d.niveles.map(n => [`nivel ${n.nivel} (${num(n.subproblemas)})`, n.trabajo])), filas(d.clasicos, ['nombre', 'a', 'b', 'd'])]]],
  ejercicio: ['¿Cuántas operaciones usa el método escolar en el primer tamaño por defecto (n = 8)?', 't2_multiplicar_fft', d => d.filas[0].operaciones_escolar] });
