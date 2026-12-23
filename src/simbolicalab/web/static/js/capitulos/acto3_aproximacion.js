import { el, num, filas, barras, insignia } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { ajuste } from './acto2_comun.js';
export default capitulo({ id: 'acto3-aproximacion', acto: 3, titulo: 'Aproximación', pregunta: '¿Cuán lejos estás del óptimo?',
  textos: [['Si el óptimo es caro, a veces basta una solución con una promesa sobre su calidad.'],
    ['La mochila golosa, un FPTAS y certificados a posteriori.'],
    ['La golosa mejorada logra al menos la mitad del óptimo.', 'La solución fraccionaria acota el óptimo y no supera la suma del prefijo goloso y el objeto que no cupo.'],
    ['El FPTAS cambia precisión por trabajo: es polinomial en n y en 1/ε.'],
    ['Un certificado no promete de antemano: mide la brecha de una respuesta concreta.']],
  labs: [['t3_aproximacion', 'Razones', d => { const r = d.resumen; return [[['Golosa', r.golosa], ...r.fptas.map(f => [`FPTAS ε = ${f.eps}`, f])].map(([n, f]) => el('div', {}, el('p', {}, n + ' ', insignia(f.garantia), f.cumple ? ' ✓ cumple' : ' ✗ no cumple'), barras([['peor obtenida', f.peor_razon_obtenida], ['garantizada', f.razon_garantizada]]))), filas(d.filas, ['instancia', 'n', 'capacidad', 'optimo'])]; }],
    ['t3_certificado', 'Certificado', d => { const c = d.certificado; return [el('p', {}, insignia(d.resultado.detalle.garantia), ` Razón certificada ${num(c.razon)}, brecha ${num(c.brecha)}.`), barras([['error obtenido', c.error], ['cota inferior', c.cota_inferior]]), ajuste(d.resultado, d.puntos ?? [])]; }]],
  ejercicio: ['¿Qué razón garantiza la mochila golosa?', 't3_aproximacion', d => d.resumen.golosa.razon_garantizada] });
