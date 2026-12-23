import { el, num, filas, barras } from '../ui.js';
import { capitulo } from '../plantilla.js';
export default capitulo({ id: 'acto1-correctitud', acto: 1, titulo: 'Correctitud', pregunta: '¿Cómo sabes que no te saltas nada?',
  textos: [['Para ahorrar, descartamos fórmulas repetidas. Un descarte equivocado puede perder la ley.'],
    ['Enumeramos por niveles y comparamos fórmulas por su firma: sus valores en algunos puntos.'],
    ['Cada nivel debe generar exactamente las fórmulas que predice la recurrencia.', 'Inducción sobre el tamaño: si los niveles menores a s están completos, combinar sus fórmulas produce todo el nivel s.'],
    ['Comparar cada firma con todas las conservadas es cuadrático.'],
    ['Las rejillas de firmas son más rápidas, pero algunas variantes pierden vecinos. El experimento de detección los busca.', 'Pasar muchas pruebas aleatorias no demuestra que una variante sea correcta.']],
  labs: [['t1_enumeracion', 'Enumeración', d => [el('p', {}, d.invariante_ok ? '✓ El invariante se cumple en todos los niveles.' : `✗ Invariante violado: ${JSON.stringify(d.violacion)}`), filas(d.niveles)]],
    ['t1_dedup', 'Deduplicación', d => [barras(d.metodos.map(m => [m.nombre, m.operaciones])), filas(d.metodos, ['nombre', 'conservadas', 'operaciones', 'correcto', 'igual_al_cuadratico'])]],
    ['t1_deteccion', 'Detección de fallos', d => [el('p', {}, `Variante ${d.variante}, eps = ${num(d.eps)}.`), barras(d.filas.map(f => [`${f.cercanas} cercanas`, f.detectadas])), filas(d.filas)]]],
  ejercicio: ['Con la gramática por defecto, ¿cuántas fórmulas hay de tamaño exactamente 2?', 't1_enumeracion', d => d.niveles[1].generadas] });
