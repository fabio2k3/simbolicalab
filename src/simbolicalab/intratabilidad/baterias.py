from __future__ import annotations

import random
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations_with_replacement
from typing import Any, Callable, Sequence

from ..conjuntos import datos_desde_expresion
from ..nucleo.contador import Contador
from ..rs.datos import Datos
from ..rs.invariantes import bien_formada
from ..rs import Const, Gramatica, Op, Var, enumerar, error_cuadratico_medio, evaluar, tamano
from ..tecnicas import variantes_aleatorios as va
from ..tecnicas import variantes_mochila as vm
from ..tecnicas.bb_seleccion import bb_seleccion, fuerza_bruta_seleccion
from ..tecnicas.genetica import Genetica
from ..tecnicas.mochila import fptas_mochila, mochila_bb, mochila_dp, mochila_golosa
from ..tecnicas.recocido import Recocido
from ..tecnicas.seleccion_modelo import piso_de_error
from ..tecnicas import variantes_bb as vb
from . import variantes_certificado as vc
from . import variantes_defectuosas as vd
from .reduccion_vp import hojas_maximas, reducir
from .rs_lineal import decidir
from .aproximacion import certificar, cota_inferior_biblioteca
from .decision import busqueda_binaria_minimo, busqueda_lineal_minimo, verificar_certificado
from .suma_subconjuntos import suma_subconjuntos_fuerza_bruta, suma_subconjuntos_mitm, ussp_dp


@dataclass(frozen=True)
class Bateria:
    id: str
    variante: str                     
    error_plantado: str
    se_delata_con: str            
    entradas: Callable[[], Sequence[Any]]
    oraculo: Callable[[Any], Any]
    correcta: Callable[[Any], Any]
    rota: Callable[[Any], Any]


@dataclass(frozen=True)
class ResultadoBateria:
    id: str
    variante: str
    entradas: int
    fallos_correcta: int                
    fallos_rota: int                   
    primer_contraejemplo: Any

    @property
    def correcta_en_verde(self) -> bool:
        return self.fallos_correcta == 0

    @property
    def rota_en_rojo(self) -> bool:
        return self.fallos_rota > 0

    @property
    def ok(self) -> bool:
        return self.correcta_en_verde and self.rota_en_rojo


def correr(b: Bateria) -> ResultadoBateria:
    entradas = list(b.entradas())
    fc = fr = 0
    primero = None
    for e in entradas:
        esperado = b.oraculo(e)
        fc += b.correcta(e) != esperado
        if b.rota(e) != esperado:
            fr += 1
            primero = e if primero is None else primero
    return ResultadoBateria(b.id, b.variante, len(entradas), fc, fr, primero)


def correr_todas() -> list[ResultadoBateria]:
    return [correr(b) for b in BATERIAS]



def _cuantizar(error: float, y: Sequence[float]) -> float:
    return float(f"{max(error, piso_de_error(y)):.9g}")


def _instancias_seleccion(semilla: int, cuantas: int, con_senuelo: bool) -> list[tuple]:
    rng, salida = random.Random(semilla), []
    for _ in range(cuantas):
        if not con_senuelo:
            n, m, k = 40, rng.randint(7, 10), rng.choice((2, 3))
            cols = [[rng.gauss(0, 1) for _ in range(n)] for _ in range(m)]
            a, b = rng.sample(range(m), 2)
            y = [2 * cols[a][t] - 3 * cols[b][t] + rng.gauss(0, 0.5) for t in range(n)]
        else:                               
            n, k = 40, 2
            az = lambda: [rng.gauss(0, 1) for _ in range(n)]
            a, b = az(), az()
            y = [p + q for p, q in zip(a, b)]
            cols = [[x + 0.05 * rng.gauss(0, 1) for x in a], [x + 0.05 * rng.gauss(0, 1) for x in b], a, b,
                    [t + 0.3 * rng.gauss(0, 1) for t in y]] + [az() for _ in range(rng.randint(1, 3))]
        salida.append((cols, y, k))
    return salida


def _error_con_cota(fabrica):
    def f(e):
        cols, y, k = e
        r = bb_seleccion(cols, y, k, cota=None if fabrica is None else fabrica(cols, y, k))
        return _cuantizar(r.error, y)
    return f


_EXACTO_SEL = lambda e: _cuantizar(fuerza_bruta_seleccion(*e)[1], e[1])


def _instancias_mochila(semilla: int, cuantas: int, conferencia: bool = True, maxv: int = 20):
    rng, salida = random.Random(semilla), []
    for _ in range(cuantas):
        n = rng.randint(2, 8)
        p, v = [rng.randint(1, 20 if conferencia else 10) for _ in range(n)], [rng.randint(1, maxv) for _ in range(n)]
        salida.append((p, v, max(1, sum(p) // 2)))
    return salida


def _garantiza(f_valor, eps: Fraction):
    return lambda e: Fraction(f_valor(*e).valor) >= (1 - eps) * mochila_dp(*e).valor


def _al_menos_la_mitad(f):
    return lambda e: f(*e).valor >= mochila_dp(*e).valor / 2



_GRILLA_VP = [(w, t) for k in (1, 2, 3) for w in combinations_with_replacement(range(1, 6), k) for t in range(1, 11)]
_RS_VP = lambda inst_f: (lambda e: decidir(inst_f(*e), hojas_maximas(*e)).respuesta)

_X = Var("x")
_XS = tuple(float(i) for i in range(1, 9))
_AGUJA = Datos(xs=_XS, ys=tuple(evaluar(Op("-", (Op("/", (Const(2.0), _X)), Const(2.0))), {"x": x}) for x in _XS), nombre_x="x", nombre="aguja")
_G, _M = Gramatica(), 5
_PISO = piso_de_error(_AGUJA.ys)


def _recocido(cls, s, pasos=10 ** 9, T0=1.0, Tf=0.01, presupuesto=8000):
    return cls(_AGUJA, _G, _M, pasos, T0, Tf, semilla=s, contador=Contador(presupuesto))


def _genetica(cls, s, presupuesto=8000):
    return cls(_AGUJA, _G, _M, 30, 10 ** 6, semilla=s, contador=Contador(presupuesto))


def _respeta_el_espacio(alg) -> bool:
    try:
        alg.correr()
    except ValueError:
        return False
    return all(tamano(e) <= _M and bien_formada(e, _G) for e in alg.ev.memoria)


def _tasa(fabrica, semillas=range(24)) -> float:
    return sum(fabrica(s).correr().error <= _PISO for s in semillas) / len(semillas)


_ENTRADAS_VERIFICADOR = lambda: [(e, s) for e in enumerar(_G, 4) for s in (2, 3)]
_KEPLER = datos_desde_expresion(Op("*", (_X, Op("sqrt", (_X,)))), range(1, 9), "x")


def _oraculo_verificador(e):
    expr, s = e
    return bien_formada(expr, _G) and tamano(expr) <= s and error_cuadratico_medio(expr, _KEPLER) <= 1e-9


def _entradas_mitm():
    rng = random.Random(0)
    listas = [[rng.randint(1, 9) for _ in range(rng.randint(1, 6))] for _ in range(25)]
    return [(nums, t) for nums in listas for t in range(0, sum(nums) + 2)]


_Y_CERT = [1.0, -1.0, 2.0, -2.0]
_HOLGURA_CERT = 1e-8 * sum(v * v for v in _Y_CERT) / len(_Y_CERT)       


def _certificados(e):                            
    error, cota = e
    try:
        certificar(error, cota, _Y_CERT)
        return True
    except ValueError:
        return False



BATERIAS: tuple[Bateria, ...] = (
    Bateria("binaria_sin_centinela", "variantes_defectuosas.busqueda_binaria_sin_centinela",
            "olvida que puede no haber respuesta y devuelve s_max", "instancias sin respuesta ('no')",
            lambda: [(s, k) for s in range(1, 13) for k in range(1, s + 2)],
            lambda e: busqueda_lineal_minimo(lambda s: s >= e[1], e[0]).valor,
            lambda e: busqueda_binaria_minimo(lambda s: s >= e[1], e[0]).valor,
            lambda e: vd.busqueda_binaria_sin_centinela(lambda s: s >= e[1], e[0]).valor),

    Bateria("binaria_descarta_el_medio", "variantes_defectuosas.busqueda_binaria_descarta_el_medio",
            "tras un sí hace hi = mid - 1 y pierde el tamaño que acaba de dar sí", "instancias con respuesta ('sí')",
            lambda: [(s, k) for s in range(1, 13) for k in range(1, s + 2)],
            lambda e: busqueda_lineal_minimo(lambda s: s >= e[1], e[0]).valor,
            lambda e: busqueda_binaria_minimo(lambda s: s >= e[1], e[0]).valor,
            lambda e: vd.busqueda_binaria_descarta_el_medio(lambda s: s >= e[1], e[0]).valor),

    Bateria("verificador_sin_tamano", "variantes_defectuosas.verificar_sin_tamano",
            "el verificador no comprueba que la fórmula quepa en s", "certificados correctos pero demasiado grandes",
            _ENTRADAS_VERIFICADOR, _oraculo_verificador,
            lambda e: verificar_certificado(e[0], _KEPLER, _G, e[1], 1e-9).acepta,
            lambda e: vd.verificar_sin_tamano(e[0], _KEPLER, _G, e[1], 1e-9).acepta),

    Bateria("mitm_sin_vacio", "variantes_defectuosas.mitm_sin_subconjunto_vacio",
            "descarta el subconjunto vacío de cada mitad", "instancias cuya solución usa números de una sola mitad",
            _entradas_mitm,
            lambda e: suma_subconjuntos_fuerza_bruta(*e), lambda e: suma_subconjuntos_mitm(*e),
            lambda e: vd.mitm_sin_subconjunto_vacio(*e)),

    Bateria("reduccion_sin_segunda_observacion", "variantes_defectuosas.reducir_sin_segunda_observacion",
            "la constante libre queda sin fijar: toda instancia sale sí", "instancias sin solución ('no')",
            lambda: _GRILLA_VP, lambda e: ussp_dp(*e) is not None, _RS_VP(lambda w, t: reducir(w, t, True)),
            _RS_VP(vd.reducir_sin_segunda_observacion)),

    Bateria("reduccion_ancla_desplazada", "variantes_defectuosas.reducir_con_ancla_desplazada",
            "la segunda observación pide y = 1: la instancia pregunta por t - 1", "instancias donde cambia la respuesta entre t y t - 1",
            lambda: _GRILLA_VP, lambda e: ussp_dp(*e) is not None, _RS_VP(lambda w, t: reducir(w, t, True)),
            _RS_VP(vd.reducir_con_ancla_desplazada)),

    Bateria("rs_cada_variable_una_vez", "variantes_defectuosas.decidir_cada_variable_una_vez",
            "trata las variables como un subconjunto: no puede repetir una", "instancias que exigen repetir una variable",
            lambda: _GRILLA_VP, lambda e: ussp_dp(*e) is not None, _RS_VP(lambda w, t: reducir(w, t, True)),
            lambda e: vd.decidir_cada_variable_una_vez(reducir(e[0], e[1], True))),
 
    Bateria("cota_error_parcial", "variantes_bb.CotaErrorParcial",
            "usa E(S) como cota: agregar columnas baja el error, no lo sube", "instancias con una señal de dos columnas",
            lambda: _instancias_seleccion(1, 30, False), _EXACTO_SEL, _error_con_cota(None),
            _error_con_cota(lambda c, y, k: vb.CotaErrorParcial(c, y))),

    Bateria("cota_olvida_los_elegidos", "variantes_bb.CotaOlvidaLosElegidos",
            "relaja solo los candidatos y se olvida de los ya elegidos", "instancias con una señal de dos columnas",
            lambda: _instancias_seleccion(1, 30, False), _EXACTO_SEL, _error_con_cota(None),
            _error_con_cota(lambda c, y, k: vb.CotaOlvidaLosElegidos(c, y))),

    Bateria("cota_golosa", "variantes_bb.CotaGolosa",
            "usa el error de la completación golosa como si fuera una cota inferior", "un señuelo alineado con y y un incumbente decente",
            lambda: _instancias_seleccion(2, 30, True), _EXACTO_SEL, _error_con_cota(None),
            _error_con_cota(lambda c, y, k: vb.CotaGolosa(c, y, k))),

    Bateria("fptas_sin_filtro", "variantes_mochila.fptas_sin_filtro",
            "mide n y v_max antes de tirar los objetos que no caben", "instancias con un objeto más pesado que la capacidad",
            lambda: _instancias_mochila(3, 300) + [([11] + [1] * 10, [1000] + [40] * 10, 10)], lambda e: True,
            _garantiza(lambda *a: fptas_mochila(*a, Fraction(1, 2)), Fraction(1, 2)),
            _garantiza(lambda *a: vm.fptas_sin_filtro(*a, Fraction(1, 2)), Fraction(1, 2))),

    Bateria("fptas_paso_fijo", "variantes_mochila.fptas_paso_fijo",
            "un paso de redondeo constante en vez de eps * v_max / n", "instancias con valores menores que el paso",
            lambda: _instancias_mochila(4, 100, maxv=30) + [([3, 4, 5], [10, 20, 30], 9)], lambda e: True,
            _garantiza(lambda *a: fptas_mochila(*a, Fraction(1, 2)), Fraction(1, 2)),
            _garantiza(lambda *a: vm.fptas_paso_fijo(*a), Fraction(1, 2))),

    Bateria("mochila_bb_sin_ordenar", "variantes_mochila.mochila_bb_sin_ordenar",
            "la cota fraccionaria sobre objetos sin ordenar por densidad", "instancias donde el orden de llegada no es el de densidad",
            lambda: _instancias_mochila(5, 300) + [([5, 5, 1], [2, 1, 8], 5)],
            lambda e: mochila_dp(*e).valor, lambda e: mochila_bb(*e).valor, lambda e: vm.mochila_bb_sin_ordenar(*e).valor),

    Bateria("golosa_sin_objeto_solo", "variantes_mochila.mochila_golosa_sin_objeto_solo",
            "no compara el relleno por densidad con el mejor objeto solo", "un objeto grande de baja densidad que gana a todo lo demás",
            lambda: _instancias_mochila(6, 200) + [([1, 100], [2, 100], 100)], lambda e: True,
            _al_menos_la_mitad(mochila_golosa), _al_menos_la_mitad(vm.mochila_golosa_sin_objeto_solo)),
            
    Bateria("golosa_por_valor", "variantes_mochila.mochila_golosa_por_valor",
            "llena por valor e ignora el peso de cada objeto", "un objeto caro y de poco valor contra muchos baratos",
            lambda: _instancias_mochila(7, 200) + [([100] + [2] * 50, [1.01] + [1.0] * 50, 100)], lambda e: True,
            _al_menos_la_mitad(mochila_golosa), _al_menos_la_mitad(vm.mochila_golosa_por_valor)),

    Bateria("cota_primeras_columnas", "variantes_certificado.cota_con_las_primeras_columnas",
            "calcula la cota con las primeras k columnas en vez de con todas", "instancias con la señal fuera de las primeras columnas",
            lambda: [(c, y) for c, y, _ in _instancias_seleccion(8, 30, False)], lambda e: True,
            lambda e: cota_inferior_biblioteca(*e) <= bb_seleccion(e[0], e[1], 2).error + 1e-9,
            lambda e: vc.cota_con_las_primeras_columnas(e[0], e[1], 2) <= bb_seleccion(e[0], e[1], 2).error + 1e-9),

    Bateria("certificar_sin_comprobar", "variantes_certificado.certificar_sin_comprobar",
            "acepta una cota mayor que el error de una solución real", "cotas falsas",
            lambda: [(error, cota) for error in (0.1, 0.5, 1.0) for cota in (0.05, 0.5, 0.9, 1.5)],
            lambda e: e[1] <= e[0] + _HOLGURA_CERT, _certificados,
            lambda e: vc.certificar_sin_comprobar(e[0], e[1], _Y_CERT) is not None),

    Bateria("recocido_devuelve_el_ultimo", "variantes_aleatorios.RecocidoDevuelveElUltimo",
            "devuelve el estado final de la cadena y no lo mejor visto", "una cadena que no termina en su mejor punto (caliente)",
            lambda: list(range(15)),
            lambda s: min((lambda a: (a.correr(), a)[1])(_recocido(Recocido, s, 300, 1.0, 1.0, 10 ** 9)).ev.memoria.values()),
            lambda s: _recocido(Recocido, s, 300, 1.0, 1.0, 10 ** 9).correr().error,
            lambda s: _recocido(va.RecocidoDevuelveElUltimo, s, 300, 1.0, 1.0, 10 ** 9).correr().error),

    Bateria("recocido_sin_limite_de_tamano", "variantes_aleatorios.RecocidoSinLimiteDeTamano",
            "propone vecinos con 4 nodos de más", "cualquier corrida (rompe un invariante)",
            lambda: list(range(10)), lambda s: True,
            lambda s: _respeta_el_espacio(_recocido(Recocido, s, 400, presupuesto=10 ** 9)),
            lambda s: _respeta_el_espacio(_recocido(va.RecocidoSinLimiteDeTamano, s, 400, presupuesto=10 ** 9))),

    Bateria("genetica_cruce_sin_limite", "variantes_aleatorios.GeneticaCruceSinLimite",
            "el cruce no descarta a los hijos que pasan del tope", "cualquier corrida (rompe un invariante)",
            lambda: list(range(10)), lambda s: True,
            lambda s: _respeta_el_espacio(_genetica(Genetica, s)), lambda s: _respeta_el_espacio(_genetica(va.GeneticaCruceSinLimite, s))),

    Bateria("recocido_aceptacion_invertida", "variantes_aleatorios.RecocidoAceptacionInvertida",
            "acepta lo que empeora y rechaza lo que mejora", "la tasa de éxito en varias corridas (estadística)",
            lambda: ["campaña de 24 semillas"], lambda e: True,
            lambda e: _tasa(lambda s: _recocido(Recocido, s)) >= 0.25,
            lambda e: _tasa(lambda s: _recocido(va.RecocidoAceptacionInvertida, s)) >= 0.25),

    Bateria("genetica_torneo_al_reves", "variantes_aleatorios.GeneticaTorneoAlReves",
            "el torneo elige al peor de los sorteados", "la tasa de éxito en varias corridas (estadística)",
            lambda: ["campaña de 24 semillas"], lambda e: True,
            lambda e: _tasa(lambda s: _genetica(Genetica, s)) >= 0.2,
            lambda e: _tasa(lambda s: _genetica(va.GeneticaTorneoAlReves, s)) >= 0.2),
)
