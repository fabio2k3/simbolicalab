import { el, num, filas, barras } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { ajuste, nota, titulo } from './acto2_comun.js';
export default capitulo({ id: 'acto2-mochila', acto: 2, titulo: 'Mochila', pregunta: '¿Qué términos caben en el presupuesto?',
  textos: [['Cada término aporta algo y cuesta complejidad. El presupuesto no alcanza para todos.'],
    ['Comparamos programación dinámica, fuerza bruta, ramificación y poda, y métodos aproximados.'],
    ['La tabla es exacta: cada celda elige entre tomar o no tomar un objeto.', 'V(i, c) = max(V(i−1, c), vᵢ + V(i−1, c−wᵢ)) si wᵢ ≤ c.'],
    ['O(n·W) es pseudopolinomial: W crece exponencialmente con sus bits.'],
    ['Si las ganancias no son aditivas (columnas no ortogonales), la mochila predice mal el error real.']],
  labs: [['t2_mochila', 'Métodos', d => [nota(`Capacidad ${d.capacidad}; óptimo ${num(d.optimo_dp)}.`), barras(d.filas.map(f => [f.metodo, f.operaciones])), filas(d.filas, ['metodo', 'valor', 'peso', 'operaciones', 'garantia', 'razon_obtenida', 'es_optimo']), titulo('Variantes de ramificación'), filas(d.bb_variantes)]],
    ['t2_mochila_terminos', 'Términos', d => [nota(`Error predicho ${num(d.resultado.error_predicho)}, real ${num(d.resultado.error)}; exacto ${num(d.exacto.error)}. Garantía de la mochila (${d.resultado.garantia}): ${d.resultado.descripcion_garantia}`), filas(d.columnas, ['termino', 'peso', 'ganancia', 'elegida']), ajuste({ formula: d.formula, error: d.error_ajuste, curva: d.curva }, d.puntos)]]],
  ejercicio: ['¿Cuál es el valor óptimo de la instancia por defecto?', 't2_mochila', d => d.optimo_dp] });
