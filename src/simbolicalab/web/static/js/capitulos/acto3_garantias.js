import { el, filas, insignia } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { tarjeta } from './acto3_comun.js';
export default capitulo({ id: 'acto3-garantias', acto: 3, titulo: 'Garantías', pregunta: '¿Qué está demostrado y qué no?',
  textos: [['Un método que acierta muchas veces no es un método demostrado.'],
    ['Cada solver declara su garantía: exacto, aproximación, certificado o sin garantía.'],
    ['Las pruebas delatan errores plantados, pero no sustituyen una demostración.', 'Una batería que pasa solo dice que no halló contraejemplos en las entradas probadas.'],
    ['Certificar también cuesta: una cota inferior exige cálculo adicional.'],
    ['Mejorar una garantía requiere un teorema, no un benchmark.']],
  labs: [['t3_mapa', 'Mapa de garantías', d => [el('div', { class: 'ancho' }, el('table', {}, el('tr', {}, ['método', 'garantía', 'si se agota', 'razón', 'alcance', 'costo'].map(t => el('th', {}, t))),
      d.metodos.map(m => el('tr', {}, el('td', {}, m.metodo), el('td', {}, insignia(m.garantia)), el('td', {}, m.si_se_agota ? insignia(m.si_se_agota) : '—'), [m.razon, m.alcance, m.costo].map(v => el('td', {}, v ?? '—')))))), filas(d.problemas, ['problema', 'lograda', 'posible', 'justa'])]],
    ['t3_afirmaciones', 'Afirmaciones', d => d.afirmaciones.map(tarjeta)],
    ['t3_baterias', 'Baterías de pruebas', d => [el('p', {}, `${d.ok} de ${d.total} baterías se comportan como se espera.`), filas(d.filas, ['id', 'error_plantado', 'entradas', 'correcta_en_verde', 'rota_en_rojo'])]]],
  ejercicio: ['¿Cuántos métodos del mapa son heurísticos?', 't3_mapa', d => d.heuristicos.length] });
