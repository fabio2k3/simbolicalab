/* Cada logro: [id, título, cómo se consigue, condición sobre un resultado]. */
export const LOGROS = [
  ['primero', 'Primer experimento', 'Ejecuta cualquier laboratorio.', () => true],
  ['bruta', 'Rompiste la fuerza bruta', 'Iguala a la fuerza bruta con menos operaciones (programación dinámica o ramificación y poda).',
    (n, d) => (n === 't2_dp_tamano' && d.costo.real < d.costo.fuerza_bruta) || (n === 't3_bb' && d.mismo_error && d.bb.operaciones < d.fuerza_bruta.operaciones)],
  ['propia', 'Tu propia ley', 'Resuelve un conjunto en el laboratorio libre.', n => n === 'libre_resolver'],
  ['ojo', 'Buen ojo', 'Acierta un ejercicio.', () => false]
];
