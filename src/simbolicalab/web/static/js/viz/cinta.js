import { el } from '../ui.js';
export function cinta(d) {
  const ev = d.traza.eventos, celdas = el('div', { class: 'cinta mono' }), info = el('p', { role: 'status' });
  let k = 0, reloj;
  function pintar() {
    const t = new Map([...d.entrada].map((c, i) => [i, c]));
    for (const e of ev.slice(0, k)) t.set(e.posicion, e.escrito);
    const u = ev[k - 1], pos = u ? u.posicion + ({ R: 1, L: -1 }[u.mueve] || 0) : d.cabezal_inicial;
    celdas.replaceChildren(...Array.from({ length: 15 }, (_, i) => el('span', i === 7 ? { class: 'cabezal' } : {}, t.get(pos + i - 7) ?? '_')));
    info.textContent = `Paso ${k} de ${ev.length}. ${u ? `Estado ${u.estado}: leyó ${u.leido}, escribió ${u.escrito}, movió ${u.mueve}.` : `Estado ${d.estado_inicial}.`} ${k === ev.length && !d.traza.truncada ? (d.resultado.aceptada ? 'ACEPTA.' : 'RECHAZA.') : ''}`;
  }
  const parar = () => { clearInterval(reloj); reloj = null; play.textContent = 'Reproducir'; };
  const paso = () => { if (k < ev.length) { k++; pintar(); } else parar(); };
  const play = el('button', { type: 'button', onclick: () => { if (reloj) return parar(); play.textContent = 'Pausa'; reloj = setInterval(() => play.isConnected ? paso() : parar(), 350); } }, 'Reproducir');
  pintar();
  return el('div', {}, celdas, play, el('button', { type: 'button', onclick: () => { parar(); paso(); } }, 'Paso'), el('button', { type: 'button', onclick: () => { parar(); k = 0; pintar(); } }, 'Reiniciar'), info,
    d.traza.truncada ? el('p', { class: 'aviso' }, `Traza truncada: ${ev.length} de ${d.traza.total} pasos.`) : '');
}
