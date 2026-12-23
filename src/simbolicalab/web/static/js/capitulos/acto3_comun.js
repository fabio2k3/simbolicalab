import { el } from '../ui.js';
import { llamar } from '../api.js';
/* Insignias de estado tomadas de t3_afirmaciones. */
export const tarjeta = a => el('div', { class: 'afirmacion' },
  el('p', {}, el('strong', { class: 'insignia' }, `${a.es_hecho ? '✓' : '⚠'} ${a.estado}`), ' ' + a.enunciado),
  el('p', {}, el('a', { href: a.url, target: '_blank', rel: 'noopener' }, a.fuente), ` (consultada ${a.consultada})`),
  el('details', {}, el('summary', {}, 'Alcance y salvedades'), el('p', {}, a.notas)));
export function afirmaciones(ids) {
  const caja = el('div', {}, el('p', { class: 'cargando' }, 'Cargando el estado de las afirmaciones…'));
  llamar('t3_afirmaciones').then(j => caja.replaceChildren(...(j.ok ? j.datos.afirmaciones.filter(a => ids.includes(a.id)).map(tarjeta) : [el('p', { class: 'error' }, j.error.mensaje)])));
  return caja;
}
