from __future__ import annotations

from typing import Callable, Sequence
from itertools import product

from ..rs.datos import Datos
from ..rs.expresion import Expr, tamano
from ..rs.invariantes import bien_formada
from ..rs.error import METRICAS
from ..rs.gramatica import Gramatica
from .decision import ERROR_ALTO, MAL_FORMADA, OK, ResultadoBusqueda, Verificacion, cota_de_llamadas
from ..nucleo.contador import Contador
from .reduccion_vp import _validar as _validar_vp
from .rs_lineal import InstanciaRSLineal, ajustar_multiplicidades
from .suma_subconjuntos import _validar, sumas_de_subconjuntos

def busqueda_binaria_sin_centinela(oraculo: Callable[[int], bool], s_max: int) -> ResultadoBusqueda:
    cota_de_llamadas(s_max)
    lo, hi = 1, s_max
    consultas: list[tuple[int, bool]] = []
    while lo < hi:
        mid = (lo + hi) // 2
        r = bool(oraculo(mid))
        consultas.append((mid, r))
        if r:
            hi = mid
        else:
            lo = mid + 1
    return ResultadoBusqueda(lo, tuple(consultas))


def busqueda_binaria_descarta_el_medio(oraculo: Callable[[int], bool], s_max: int) -> ResultadoBusqueda:
    cota_de_llamadas(s_max)
    lo, hi = 1, s_max + 1
    consultas: list[tuple[int, bool]] = []

    while lo < hi:
        mid = (lo + hi) // 2
        r = bool(oraculo(mid))
        consultas.append((mid, r))
        if r:
            hi = mid - 1
        else:
            lo = mid + 1

    return ResultadoBusqueda(None if lo >= s_max + 1 else lo, tuple(consultas))


def verificar_sin_tamano(expr: Expr, datos: Datos, gramatica: Gramatica, s: int, epsilon: float, metrica: str = "ecm") -> Verificacion:
    tam = tamano(expr)
    if not bien_formada(expr, gramatica):
        return Verificacion(False, MAL_FORMADA, tam, None, 0)
    err = METRICAS[metrica](expr, datos)
    
    return Verificacion(err <= epsilon, OK if err <= epsilon else ERROR_ALTO, tam, err, 0)

def mitm_sin_subconjunto_vacio(numeros: Sequence[int], objetivo: int, contador: Contador | None = None) -> bool:
    _validar(numeros, objetivo)
    medio = len(numeros) // 2
    izq = sorted(sumas_de_subconjuntos(numeros[:medio], contador)[1:])
    der = sorted(sumas_de_subconjuntos(numeros[medio:], contador)[1:])
    i, j = 0, len(der) - 1
    while i < len(izq) and j >= 0:
        s = izq[i] + der[j]
        if s == objetivo:
            return True
        if s < objetivo:
            i += 1
        else:
            j -= 1
    return False


def reducir_sin_segunda_observacion(w: Sequence[int], t: int) -> InstanciaRSLineal:
    """Corolario 1 sin la observación con todo en cero: la constante libre queda sin fijar y absorbe cualquier resto.

    Toda instancia sale 'sí' (basta c = t), así que solo la delatan las instancias 'no'.
    """
    _validar_vp(w, t)
    return InstanciaRSLineal((tuple(w),), (t,), con_constante=True)


def reducir_con_ancla_desplazada(w: Sequence[int], t: int) -> InstanciaRSLineal:
    """La segunda observación pide y = 1 en vez de 0: fuerza c = 1 y la instancia pregunta por t - 1, no por t."""
    _validar_vp(w, t)
    return InstanciaRSLineal((tuple(w), (0,) * len(w)), (t, 1), con_constante=True)


def decidir_cada_variable_una_vez(inst: InstanciaRSLineal, contador: Contador | None = None) -> bool:
    for m in product((0, 1), repeat=inst.d):
        if sum(m) == 0 and not inst.con_constante:
            continue
        if contador is not None:
            contador.tick(1, "candidato")
        if ajustar_multiplicidades(m, inst, contador) is not None:
            return True
    return False