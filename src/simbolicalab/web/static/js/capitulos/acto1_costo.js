import { el, filas } from '../ui.js';
import { capitulo } from '../plantilla.js';
import { lineas } from '../viz/lineas.js';
export default capitulo({ id: 'acto1-costo', acto: 1, titulo: 'Operaciones y bits', pregunta: '¿Qué cuenta como un paso?',
  textos: [['Un número enorme cabe en pocos bits. Si no medimos bien la entrada, un algoritmo lento parece rápido.', 'El tamaño de la entrada es el número de bits: n ocupa ⌊log₂ n⌋ + 1.'],
    ['Probamos divisores, llenamos la tabla de la mochila y sumamos una lista, contando cada operación.'],
    ['La división por tentativa es correcta porque un compuesto n tiene un divisor no mayor que √n.', 'Si n = ab con a ≤ b, entonces a² ≤ ab = n.'],
    ['√n divisiones parece poco, pero en bits es 2^(b/2): exponencial. La mochila cuesta n·W, pseudopolinomial.', 'El modelo uniforme cobra 1 por operación; el de costo en bits cobra según la longitud de los operandos.'],
    ['Un computador más rápido ayuda mucho a lo polinomial y muy poco a lo exponencial.']],
  labs: [['t1_primalidad', 'Primalidad', d => [filas(d.filas), lineas([['divisiones', d.filas.map(f => ({ x: f.bits, y: f.divisiones }))]], 'divisiones según bits'), filas(d.tabla_tiempo)]],
    ['t1_mochila_bits', 'Mochila y bits', d => [el('p', {}, `${d.n_objetos} objetos, ${d.bits_entrada} bits de entrada.`), filas(d.filas), lineas([['celdas', d.filas.map(f => ({ x: f.bits_capacidad, y: f.celdas }))]], 'celdas según bits de la capacidad')]],
    ['t1_aritmetica', 'Modelo de costo', d => [el('h4', {}, 'Cuadrados repetidos'), filas(d.cuadrados_repetidos), el('h4', {}, 'Fibonacci'), filas(d.fibonacci)]],
    ['t1_suma_contada', 'Suma contada', d => [el('p', {}, `Ajuste: operaciones ≈ ${d.ajuste.a}·n + ${d.ajuste.b}`), filas(d.filas, ['n', 'operaciones', 'por_elemento', 'suma'])]],
    ['t1_hardware', 'Hardware', d => filas(d.filas)]],
  ejercicio: ['¿Cuántas divisiones hace el primer caso por defecto (n = 97)?', 't1_primalidad', d => d.filas[0].divisiones] });
