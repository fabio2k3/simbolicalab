from __future__ import annotations

from typing import Callable

from ..rs.datos import Datos
from ..rs.expresion import Expr, tamano
from ..rs.invariantes import bien_formada
from ..rs.error import METRICAS
from ..rs.gramatica import Gramatica
from .decision import ERROR_ALTO, MAL_FORMADA, OK, ResultadoBusqueda, Verificacion, cota_de_llamadas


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