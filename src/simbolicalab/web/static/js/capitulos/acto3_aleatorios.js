import { el, num, filas, barras } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { lineas } from '../viz/lineas.js';
import { wilson } from '../viz/wilson.js';
const p = t => el('p', {}, t);
export default capitulo({ id: 'acto3-aleatorios', acto: 3, titulo: 'Azar sin garantía', pregunta: '¿Qué promete el azar?',
  textos: [['El recocido y la programación genética exploran al azar. A veces aciertan.'],
    ['Cada semilla es una corrida distinta, con un presupuesto de operaciones.'],
    ['Son heurísticas: no garantizan hallar la ley. Una tasa observada es solo una estimación.'],
    ['Reiniciar mejora la probabilidad de éxito si las corridas son independientes.', 'Con probabilidad p de éxito por corrida, k corridas tienen éxito con probabilidad 1 − (1 − p)^k.'],
    ['Monte Carlo es distinto: en la prueba de identidad de polinomios el error sí está acotado.']],
  labs: [['t3_aleatorios', 'Corridas', d => [p(`Éxitos: ${d.resumen.exitos} de ${d.resumen.n}. Intervalo de Wilson: ${d.resumen.intervalo_wilson.map(num).join(' a ')}.`),
      lineas(d.convergencia.map((c, i) => [`semilla ${d.semillas[i]}`, c.map(([x, e]) => ({ x, y: e == null ? null : Math.log10(1 + e) }))]), 'log10(1 + error) según operaciones'), filas(d.corridas)]],
    ['t3_curva_exito', 'Curva de éxito', d => [wilson(d.curva), filas(d.curva, ['presupuesto', 'exitos', 'n', 'tasa', 'error_mediano']), p(`Estimando p = ${num(d.reinicios.p_estimada)}, se necesitan ${num(d.reinicios.reinicios_con_confianza)} reinicios para confianza ${num(1 - d.reinicios.delta)}.`)]],
    ['t3_arboles', 'Árboles al azar', d => [p(`${num(d.distintas)} de ${num(d.tamano_del_espacio)} fórmulas vistas en ${num(d.muestras)} muestras; χ² por grado ${num(d.chi2_por_grado)}.`), barras(d.tabla.map(t => [t.formula, t.frecuencia]))]],
    ['t3_monte_carlo', 'Monte Carlo', d => { const e = d.error_de_un_lado; return [p(d.veredicto.equivalentes ? 'Veredicto: probablemente equivalentes.' : `Veredicto: distintos (testigo ${num(d.veredicto.testigo)}).`), p(`En ${e.ensayos} ensayos dijo «equivalentes» con tasa ${num(e.tasa_dicen_equivalentes)}; cota teórica ${num(e.cota_teorica_de_error)}.`)]; }]],
  ejercicio: ['¿Cuántas fórmulas tiene el espacio que se muestrea por defecto en «Árboles al azar»?', 't3_arboles', d => d.tamano_del_espacio] });
