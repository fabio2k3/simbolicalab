import { el, num, filas, barras } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { lineas } from '../viz/lineas.js';
import { diagrama } from '../viz/reduccion.js';
import { afirmaciones } from './acto3_comun.js';
const p = t => el('p', {}, t);
export default capitulo({ id: 'acto3-np', acto: 3, titulo: 'P, NP y reducciones', pregunta: '¿Por qué sigue siendo difícil?',
  textos: [['Comprobar una fórmula es rápido. Encontrarla parece mucho más difícil.'],
    ['Transformamos una instancia de suma de subconjuntos en una de regresión simbólica.'],
    ['La transformación debe conservar la respuesta en ambos sentidos.', 'Si A se reduce a B en tiempo polinomial y A es NP-difícil, entonces B es NP-difícil.'],
    ['Verificar un certificado es polinomial en su tamaño; buscarlo por enumeración es exponencial.'],
    ['Salvo que P = NP, no hay algoritmo polinomial para el caso general. Casos restringidos sí pueden ser fáciles.']],
  extra: () => el('div', {}, diagrama(), afirmaciones(['ussp_np_completo', 'rs_np_dura', 'rs_np_dura_steiner'])),
  labs: [['t3_reduccion', 'Reducción', d => [p(`Suma de subconjuntos: ${d.ussp.respuesta ? 'sí' : 'no'}. Regresión simbólica: ${d.rs.respuesta ? 'sí' : 'no'}. ${d.equivalentes ? '✓ Coinciden.' : '✗ No coinciden.'}`), el('p', { class: 'mono' }, d.formula ?? 'Sin certificado'), filas(d.crecimiento_del_arbol)]],
    ['t3_decision', 'Decidir y verificar', d => [p(`¿Existe fórmula de tamaño ≤ ${d.existe.s} con error ≤ ${num(d.existe.epsilon)}? ${d.existe.respuesta ? 'Sí' : 'No'}.`), barras([['buscar', d.existe.operaciones], ...(d.verificacion ? [['verificar', d.verificacion.operaciones]] : [])]), p(`Tamaño mínimo: ${d.tamano_minimo.binaria.tamano ?? 'no hallado'}.`), filas(d.tamano_minimo.binaria.consultas)]],
    ['t3_parametro', 'Parámetros', d => [p(`Razón de crecimiento estimada: ${num(d.rho)}.`), lineas([['log10 de fórmulas', d.crecimiento.map(c => ({ x: c.s, y: Math.log10(Number(c.cuantas) || 1) }))]], 'crecimiento según s'), filas(d.crecimiento), filas(d.perfil)]]],
  ejercicio: ['¿Cuál es el tamaño mínimo de fórmula que encuentra la decisión por defecto?', 't3_decision', d => d.tamano_minimo.binaria.tamano] });
