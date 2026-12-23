import fft from './capitulos/acto2_fft.js';
import golosos from './capitulos/acto2_golosos.js';
import dp from './capitulos/acto2_dp.js';
import mochila from './capitulos/acto2_mochila.js';
import flujo from './capitulos/acto2_flujo.js';
import garantias from './capitulos/acto3_garantias.js';
import np from './capitulos/acto3_np.js';
import exactos from './capitulos/acto3_exactos.js';
import aproximacion from './capitulos/acto3_aproximacion.js';
import aleatorios from './capitulos/acto3_aleatorios.js';
import libre from './capitulos/libre.js';
import capstone from './capitulos/capstone.js';
import { LOGROS } from './logros.js';
import { el } from './ui.js';
import { llamar } from './api.js';
import { grafica } from './viz/grafica.js';
import oraculo from './capitulos/acto1_oraculo.js';
import costo from './capitulos/acto1_costo.js';
import modelos from './capitulos/acto1_modelos.js';
import correctitud from './capitulos/acto1_correctitud.js';
import amortizado from './capitulos/acto1_amortizado.js';
import cotas from './capitulos/acto1_cotas.js';

const pronto = (id, acto, titulo, fase) => ({ id, acto, titulo, fase });
const CAPITULOS = [oraculo,
  costo, modelos, correctitud, amortizado, cotas,
  fft, golosos, dp, mochila, flujo,
  garantias, np, exactos, aproximacion, aleatorios,
  libre, capstone];
const ACTOS = ['', 'Acto I · Fundamentos', 'Acto II · Técnicas', 'Acto III · Intratabilidad', 'Laboratorio', 'Capstone'];
const leer = k => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } };
const guardar = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
let hechos = new Set(leer('hechos') || []), actual;
const logros = new Set(leer('logros') || []);
function lograr(id) {
  if (logros.has(id)) return;
  logros.add(id); guardar('logros', [...logros]);
  document.getElementById('toast').textContent = 'Logro: ' + LOGROS.find(l => l[0] === id)[1];
  setTimeout(() => document.getElementById('toast').textContent = '', 4000);
}

const raiz = document.documentElement;
if (leer('tema')) raiz.dataset.tema = leer('tema');
document.getElementById('tema').onclick = () => {
  const oscuro = raiz.dataset.tema ? raiz.dataset.tema === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  raiz.dataset.tema = oscuro ? 'light' : 'dark'; guardar('tema', raiz.dataset.tema);
};
const enlaces = a => CAPITULOS.filter(c => c.acto === a).map(c => el('a', { href: '#' + c.id, ...(c === actual ? { 'aria-current': 'page' } : {}) }, (hechos.has(c.id) ? '✓ ' : '') + c.titulo));
function navegacion() {
  document.getElementById('nav').replaceChildren(...[1, 2, 3, 4, 5].map(a => el('div', { class: 'acto' + a }, el('strong', {}, ACTOS[a]), enlaces(a))));
  document.getElementById('avance').textContent = `${hechos.size} de ${CAPITULOS.length} capítulos`;
}
function portada(m) {
  const visual = el('div', {}, el('p', { class: 'cargando' }, 'Buscando la ley…'));
  m.append(el('h1', {}, 'SimbólicaLab: la ley oculta'), el('p', { class: 'pregunta' }, 'Unos planetas, unos datos y una fórmula que nadie te dijo.'),
    el('a', { href: '#acto1-oraculo' }, el('button', { class: 'primario', tabindex: -1 }, 'Empezar el viaje')), visual,
    el('div', { class: 'mapa' }, [1, 2, 3, 4, 5].map(a => el('section', { class: 'acto' + a }, el('h2', {}, ACTOS[a]), enlaces(a)))),
    el('h2', {}, 'Logros'), el('ul', {}, LOGROS.map(([id, t, como]) => el('li', {}, el('strong', {}, (logros.has(id) ? '★ ' : '☆ ') + t), `: ${como} ${logros.has(id) ? '(conseguido)' : '(pendiente)'}`))));
  llamar('t1_pareto', {}, () => visual.isConnected).then(j => {
    if (!j) return;
    if (!j.ok) return visual.replaceChildren(el('p', { class: 'error' }, j.error.mensaje));
    const { frente, puntos } = j.datos, quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
    let i = quieto ? frente.length - 1 : 0;
    const pintar = () => visual.replaceChildren(grafica({ puntos, curva: frente[i].curva, titulo: `Kepler: ${frente[i].formula}` }));
    pintar();
    const reloj = setInterval(() => { if (!visual.isConnected || i >= frente.length - 1) return clearInterval(reloj); i++; pintar(); }, 1400);
  });
}
function ruta() {
  const m = document.getElementById('main'), id = location.hash.slice(1);
  actual = CAPITULOS.find(c => c.id === id);
  m.replaceChildren(); m.className = actual ? 'acto' + actual.acto : '';
  if (!actual) portada(m);
  else {
    m.append(el('h1', {}, actual.titulo));
    if (actual.render) { m.append(el('p', { class: 'pregunta' }, actual.pregunta)); actual.render(m); }
    else m.append(el('p', {}, `Este capítulo llega en la Fase ${actual.fase}.`));
  }
  navegacion(); document.title = (actual ? actual.titulo + ' · ' : '') + 'SimbólicaLab'; scrollTo(0, 0);
}
const completar = () => { if (actual) { hechos.add(actual.id); guardar('hechos', [...hechos]); navegacion(); } };
document.addEventListener('logro', () => { completar(); lograr('ojo'); });
document.addEventListener('resultado', e => {
  for (const [id, , , cumple] of LOGROS) if (cumple(e.detail.nombre, e.detail.datos)) lograr(id);
  /* Laboratorio libre y capstone no tienen ejercicio: se completan al ejecutar. */
  if ((actual?.id === 'libre' && e.detail.nombre === 'libre_resolver') || actual?.id === 'capstone') completar();
});
const menu = document.getElementById('menu'), nav = document.getElementById('nav');
const abrir = v => { nav.classList.toggle('abierto', v); menu.setAttribute('aria-expanded', v); };
menu.onclick = () => abrir(!nav.classList.contains('abierto'));
nav.addEventListener('click', e => e.target.tagName === 'A' && abrir(false));
addEventListener('keydown', e => e.key === 'Escape' && abrir(false));
addEventListener('hashchange', () => { ruta(); document.getElementById('main').focus({ preventScroll: true }); });
ruta();
