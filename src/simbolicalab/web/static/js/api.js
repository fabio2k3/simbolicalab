let activas = 0; const cola = []; let catalogo;
const libre = () => new Promise(r => { if (activas < 2) { activas++; r(); } else cola.push(r); });
const soltar = () => cola.length ? cola.shift()() : activas--;
const pausa = ms => new Promise(r => setTimeout(r, ms));
export async function llamar(nombre, cuerpo = {}, vigente = () => true, reintento = true) {
  await libre(); let j;
  try {
    if (!vigente()) return null;
    const r = await fetch(`/api/${nombre}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) });
    j = await r.json();
  } catch { j = { ok: false, error: { tipo: 'red', mensaje: 'No se pudo contactar con el servidor.', parametro: null } }; }
  finally { soltar(); }
  if (reintento && ['servidor_ocupado', 'worker_caido'].includes(j.error?.tipo)) { await pausa(1500); return llamar(nombre, cuerpo, vigente, false); }
  return vigente() ? j : null;
}
export function cargarCatalogo() {
  return catalogo ??= fetch('/api/_catalogo').then(r => r.json()).catch(e => { catalogo = undefined; throw e; });
}
export function debounce(f, ms = 300) { let t; return () => { clearTimeout(t); t = setTimeout(f, ms); }; }
