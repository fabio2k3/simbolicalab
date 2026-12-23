import { llamar, cargarCatalogo, debounce } from './api.js';
import { operaciones } from './viz/operaciones.js';
export function el(tag, attrs = {}, ...hijos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k.startsWith('on') ? n[k] = v : n.setAttribute(k, v);
  n.append(...hijos.flat().filter(h => h != null)); return n;
}
export const num = v => v == null ? 'no definido' : typeof v === 'string' ? BigInt(v).toLocaleString('es') : Number.isInteger(v) ? v.toLocaleString('es') : v.toLocaleString('es', { maximumSignificantDigits: 5 });
export const tabla = (cab, filas) => el('div', { class: 'ancho' }, el('table', {}, el('tr', {}, cab.map(c => el('th', {}, c))), filas.map(f => el('tr', {}, f.map(c => el('td', {}, String(c)))))));
const GRUPOS = { 'Datos': 'conjunto n ruido semilla amplitud frecuencia paso amortiguamiento expresion variable x_min x_max puntos nombre_x', 'Gramática': 'constantes unarios binarios', 'Solver': 'solver solvers max_tam k m_frecuencias k_max pasos poblacion generaciones semilla_busqueda', 'Presupuesto y validación': 'presupuesto presupuesto_total reservar extrapolar tolerancia' };

const INICIALES = { t2_ajuste_lineal: { terminos: ['1', 'a', 'a * sqrt(a)'] } };

function campo(p, id) {
  const d = p.defecto, caja = el('div', { class: 'campo' }); let leer, poner, c;
  if (p.tipo === 'lista' && p.opciones) {
    const cs = p.opciones.map(o => el('input', { type: 'checkbox', value: o }));
    poner = v => cs.forEach(x => x.checked = (v || []).includes(x.value)); leer = () => cs.filter(x => x.checked).map(x => x.value);
    c = el('div', { id, role: 'group', 'aria-label': p.etiqueta }, cs.map(x => el('label', { class: 'chip' }, x, ' ' + x.value)));
  } else if (p.tipo === 'bool') {
    c = el('input', { id, type: 'checkbox' }); poner = v => c.checked = v; leer = () => c.checked;
  } else {
    c = p.tipo === 'enum' ? el('select', { id }, p.opciones.map(o => el('option', {}, o)))
      : p.tipo === 'csv' ? el('textarea', { id, rows: 4 })
      : el('input', { id, type: ['int', 'float'].includes(p.tipo) ? 'number' : 'text', step: p.tipo === 'int' ? 1 : 'any' });
    if (p.minimo != null && c.type === 'number') { c.min = p.minimo; c.max = p.maximo; }
    poner = v => c.value = Array.isArray(v) ? v.join(p.tipo === 'csv' ? '\n' : ', ') : v ?? '';
    leer = () => {
      const t = c.value.trim(); if (!t) return p.tipo === 'lista' ? [] : null;
      const n = s => p.tipo !== 'str' && s.trim() !== '' && isFinite(+s) ? +s : s.trim();
      if (p.tipo === 'lista') return t.split(',').map(s => p.elemento === 'str' ? s.trim() : n(s));
      return ['int', 'float'].includes(p.tipo) ? n(t) : t;
    };
  }
  poner(d);
  caja.append(el('label', { for: id }, p.etiqueta), c);
  if (p.tipo === 'csv') caja.append(el('input', { type: 'file', accept: '.csv,.txt', 'aria-label': 'Subir ' + p.etiqueta, onchange: async e => c.value = await e.target.files[0].text() }));
  if (p.ayuda) caja.append(el('small', {}, p.ayuda));
  if (c.type === 'number' && p.maximo - p.minimo <= 100) {
    const s = el('input', { type: 'range', min: p.minimo, max: p.maximo, step: p.tipo === 'int' ? 1 : .01, 'aria-label': p.etiqueta });
    s.value = d; s.oninput = () => { c.value = s.value; c.dispatchEvent(new Event('input', { bubbles: true })); };
    c.addEventListener('input', () => s.value = c.value); caja.append(s);
  }
  return { caja, c, leer, poner };
}

/* Laboratorio: formulario desde el catálogo, ejecución, errores y contador. */
export function laboratorio(nombre, pintar, preparar = x => x) {
  const raiz = el('div', { class: 'lab' }, el('p', { class: 'cargando' }, 'Cargando controles…'));
  cargarCatalogo().then(cat => {
    const ep = cat.endpoints.find(e => e.nombre === nombre), campos = {}; let turno = 0;
    const estado = el('p', { role: 'status', 'aria-live': 'polite' }), salida = el('div');
    const grupos = {};
    for (const p of ep.parametros) {
      const inicial = INICIALES[nombre]?.[p.nombre];
      const g = Object.keys(GRUPOS).find(k => GRUPOS[k].split(' ').includes(p.nombre)) || 'Parámetros';
      campos[p.nombre] = campo(p, `${nombre}-${p.nombre}`); (grupos[g] ??= []).push(campos[p.nombre].caja);
      if (inicial) campos[p.nombre].poner(inicial);
    }
    async function ejecutar() {
      const mio = ++turno, t0 = performance.now();
      boton.disabled = true; salida.setAttribute('aria-busy', 'true'); if (!salida.hasChildNodes()) salida.className = 'esqueleto';
      Object.values(campos).forEach(f => f.c.removeAttribute('aria-invalid'));
      estado.className = 'cargando';
      const reloj = setInterval(() => estado.textContent = `Calculando… ${((performance.now() - t0) / 1000).toFixed(1)} s`, 100);
      const cuerpo = preparar(Object.fromEntries(Object.entries(campos).map(([k, f]) => [k, f.leer()])));
      const j = await llamar(nombre, cuerpo, () => mio === turno);
      clearInterval(reloj); if (!j) return;
      boton.disabled = false; salida.removeAttribute('aria-busy'); salida.className = '';
      estado.className = '';
      if (!j.ok) {
        const e = j.error, extra = { presupuesto_agotado: ' Sube el presupuesto o reduce el tamaño.', tiempo_agotado: ' Reduce presupuesto, tamaño máximo o n.' }[e.tipo] || '';
        estado.className = 'error'; estado.textContent = e.mensaje + extra; salida.replaceChildren();
        const pr = ep.parametros.find(x => x.nombre === 'presupuesto');
        if (e.tipo === 'presupuesto_agotado' && pr?.maximo != null) salida.replaceChildren(el('button', { type: 'button', onclick: () => { campos.presupuesto.poner(pr.maximo); ejecutar(); } }, `Repetir con el presupuesto máximo (${num(pr.maximo)})`));
        const f = campos[e.parametro]; if (f) { f.c.setAttribute('aria-invalid', 'true'); f.c.closest('details')?.setAttribute('open', ''); f.c.focus(); }
        return;
      }
      estado.textContent = `Listo en ${num(j.tiempo_ms)} ms de cálculo.`;
      salida.replaceChildren(...[
        j.datos.resultado?.agotado || j.datos.agotado ? el('p', { class: 'aviso' }, 'Resultado parcial: se agotó el presupuesto.') : null,
        ...j.advertencias.map(a => el('p', { class: 'aviso' }, typeof a === 'string' ? a : JSON.stringify(a))),
        j.datos.aviso ? el('p', { class: 'aviso' }, insignia(j.datos.garantia), ' ' + j.datos.aviso) : null,
        operaciones(j.costo), ...[pintar(j.datos, j)].flat()].filter(Boolean));
      raiz.dispatchEvent(new CustomEvent('resultado', { bubbles: true, detail: { nombre, datos: j.datos } }));
    }
    const boton = el('button', { class: 'primario', type: 'button', onclick: ejecutar }, 'Ejecutar');
    const presets = campos.conjunto ? cat.presets.map(pr => el('button', { type: 'button', onclick: () => {
      const v = pr.parametros ?? {}; if (![...campos.conjunto.c.options].some(o => o.value === v.conjunto)) return;
      for (const [k, x] of Object.entries(v)) campos[k]?.poner(x); ejecutar();
    } }, pr.etiqueta)) : [];
    const cambio = debounce(ejecutar);
    raiz.replaceChildren(el('h3', {}, ep.titulo), el('p', {}, ep.descripcion), el('p', {}, presets),
      ...Object.entries(grupos).map(([g, cs], i) => el('details', i ? {} : { open: '' }, el('summary', {}, g), el('div', { class: 'campos' }, cs))), boton, estado, salida);
    raiz.addEventListener('input', e => e.target.type === 'range' && cambio());
  }).catch(() => raiz.replaceChildren(el('p', { class: 'error' }, 'No se pudo cargar el catálogo. Comprueba el servidor y recarga la página.')));
  return raiz;
}

const celda = v => v == null ? '—' : typeof v === 'boolean' ? (v ? '✓ sí' : '✗ no') : typeof v === 'number' ? num(v) : Array.isArray(v) ? v.map(celda).join(', ') : typeof v === 'object' ? v.texto ?? JSON.stringify(v) : String(v);
/* Tabla a partir de una lista de objetos; cols opcional limita y ordena las columnas. */
export function filas(lista, cols) {
  if (!lista?.length) return el('p', {}, 'Sin filas.');
  cols ??= Object.keys(lista[0]).filter(k => [lista[0][k]].flat().every(v => !v || typeof v !== 'object' || 'texto' in v));
  return tabla(cols.map(c => c.replaceAll('_', ' ')), lista.map(f => cols.map(c => celda(f[c]))));
}
export function barras(pares) {
  const max = Math.max(...pares.map(p => Number(p[1])), 1);
  return el('div', { class: 'ops' }, pares.map(([k, v]) => [el('span', {}, k), el('i', { style: `width:${100 * Number(v) / max}%` }), el('span', {}, num(v))]));
}

export const insignia = g => el('strong', { class: 'insignia' }, { sin_garantia: '⚠ sin garantía', exacto: '✓ exacto', aproximacion: '≈ aproximación', certificado: '◇ certificado' }[g] ?? String(g).replaceAll('_', ' '));
export function pasos(lista, pintar) {
  if (!lista?.length) return el('p', {}, 'No hay pasos.');
  let k = 0; const vista = el('div', { 'aria-live': 'polite' }), cuenta = el('span');
  const ir = d => { k = Math.max(0, Math.min(lista.length - 1, k + d)); cuenta.textContent = ` Paso ${k + 1} de ${lista.length}`; vista.replaceChildren(pintar(lista[k], k)); };
  ir(0);
  return el('div', {}, el('button', { type: 'button', onclick: () => ir(-1) }, '← Anterior'), el('button', { type: 'button', onclick: () => ir(1) }, 'Siguiente →'), cuenta, vista);
}
