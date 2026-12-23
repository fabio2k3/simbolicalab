import { el, num, filas } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { lineas } from '../viz/lineas.js';
import { ajuste, nota, titulo } from './acto2_comun.js';
export default capitulo({ id: 'acto2-dp', acto: 2, titulo: 'Programación dinámica', pregunta: '¿Qué puedes no recalcular?',
  textos: [['El enumerador reconstruye las mismas subexpresiones una y otra vez.'],
    ['Guardamos, para cada tamaño, un representante de cada comportamiento distinto.'],
    ['Dos fórmulas con los mismos valores son intercambiables dentro de otra mayor, sobre esos puntos.', 'Subestructura: eval(op(f, g)) depende solo de eval(f) y eval(g). Con tolerancias o poda por ancho, la garantía puede perderse.'],
    ['Se ahorra frente a la fuerza bruta, pero la cantidad de clases sigue creciendo mucho.'],
    ['Penalizar complejidad (BIC) evita ajustar el ruido. Elegir términos así es una heurística.']],
  labs: [['t2_dp_tamano', 'Tabla por tamaño', d => [nota(`Operaciones ${num(d.costo.real)} frente a ${num(d.costo.fuerza_bruta)} por fuerza bruta (ahorro ×${num(d.costo.ahorro)}).`), filas(d.niveles), ajuste(d.mejor, d.puntos)]],
    ['t2_biblioteca', 'Biblioteca', d => [nota(`${d.n_terminos} términos, rango ${d.rango}.`), titulo('Reducciones'), filas(d.reducciones, ['modo', 'cantidad']), filas(d.niveles), el('details', {}, el('summary', {}, 'Términos'), filas(d.terminos))]],
    ['t2_seleccion_modelo', 'Selección de modelo', d => [filas(d.pasos), lineas([['BIC desplazado al mínimo', d.pasos.map(p => ({ x: p.k, y: p.bic - Math.min(...d.pasos.map(q => q.bic)) }))]], 'BIC − mínimo según k', [[d.k_elegido, 'elegido']]), ajuste(d.modelo, d.puntos)]],
    ['t2_ajuste_lineal', 'Ajuste lineal', d => [filas(d.terminos), nota(`R² = ${num(d.r2)}`), ajuste(d, d.puntos)]]],
  ejercicio: ['¿Qué tamaño tiene la mejor fórmula que encuentra la tabla con los valores por defecto?', 't2_dp_tamano', d => d.mejor.tamano] });
