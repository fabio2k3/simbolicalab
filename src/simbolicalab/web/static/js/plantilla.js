import { el, num, laboratorio } from './ui.js';
import { llamar } from './api.js';

function pestanas(labs) {
  const paneles = labs.map(([n, , pintar], i) => el('div', { role: 'tabpanel', id: 'panel-' + n, 'aria-labelledby': 'tab-' + n }, laboratorio(n, pintar)));
  const botones = labs.map(([n, titulo], i) => el('button', { type: 'button', role: 'tab', id: 'tab-' + n, 'aria-controls': 'panel-' + n, onclick: () => ver(i) }, titulo));
  const ver = i => botones.forEach((b, k) => { b.setAttribute('aria-selected', k === i); b.tabIndex = k === i ? 0 : -1; paneles[k].hidden = k !== i; });
  const lista = el('div', { role: 'tablist', onkeydown: e => {
    const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!d) return;
    const i = (botones.indexOf(e.target) + d + botones.length) % botones.length; ver(i); botones[i].focus();
  } }, botones);
  ver(0); return el('div', {}, lista, paneles);
}
function reto([pregunta, endpoint, extraer]) {
  const entrada = el('input', { type: 'number', 'aria-label': 'Tu predicción' }), res = el('p', { role: 'status' });
  return [el('p', {}, pregunta), entrada, ' ', el('button', { type: 'button', onclick: async () => {
    if (!entrada.value) return res.textContent = 'Escribe un número primero.';
    res.textContent = 'Comprobando…';
    const j = await llamar(endpoint);
    if (!j.ok) return res.textContent = j.error.mensaje;
    const v = extraer(j.datos), bien = Number(entrada.value) === Number(v);
    res.textContent = (bien ? 'Correcto: ' : 'El backend responde ') + num(v) + '.';
    if (bien) res.dispatchEvent(new CustomEvent('logro', { bubbles: true }));
  } }, 'Comprobar'), res];
}
/* Cada sección de texto es [intuición, capa formal]. */
export function capitulo({ textos, labs, ejercicio, extra, ...meta }) {
  const titulos = ['Problema', 'Algoritmo', 'Correctitud', 'Costo', '¿Se puede mejorar?'];
  return { ...meta, endpoints: labs.map(l => l[0]), render(c) {
    textos.forEach(([simple, formal], i) => c.append(el('h2', {}, titulos[i]), el('p', {}, simple), ...(formal ? [el('details', {}, el('summary', {}, 'Capa formal'), el('p', {}, formal))] : [])));
    if (extra) c.append(extra());
    c.append(el('h2', {}, 'Laboratorio'), pestanas(labs), el('h2', {}, 'Ejercicios'), ...reto(ejercicio));
  } };
}
