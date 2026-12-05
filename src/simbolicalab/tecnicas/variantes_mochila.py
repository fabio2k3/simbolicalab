from __future__ import annotations
from typing import Sequence
from fractions import Fraction
from .mochila import ResultadoMochila, mochila_bb, mochila_valores, validar_mochila
from ..nucleo.contador import Contador

def fptas_sin_filtro(pesos: Sequence[int], valores: Sequence[float], W: int, eps: Fraction | float) -> ResultadoMochila:
    validar_mochila(pesos, valores, W)
    eps = Fraction(eps)
    n, vmax = len(pesos), max(Fraction(v) for v in valores)
    if vmax == 0:
        return ResultadoMochila(0, (), 0, 0, None, "fptas_sin_filtro")
    
    vr = [int(Fraction(n) * Fraction(v) // (eps * vmax)) for v in valores]
    _, sel = mochila_valores(pesos, vr, W, Contador())

    return ResultadoMochila(sum(valores[i] for i in sel), tuple(sel), sum(pesos[i] for i in sel), 0, None, "fptas_sin_filtro")


def fptas_paso_fijo(pesos: Sequence[int], valores: Sequence[float], W: int, paso: float = 1000.0) -> ResultadoMochila:
    validar_mochila(pesos, valores, W)
    caben = [i for i in range(len(pesos)) if pesos[i] <= W]
    vr = [int(Fraction(valores[i]) // Fraction(paso)) for i in caben]
    _, sel = mochila_valores([pesos[i] for i in caben], vr, W, Contador())
    objetos = tuple(caben[j] for j in sel)
    return ResultadoMochila(sum(valores[i] for i in objetos), objetos, sum(pesos[i] for i in objetos), 0, None, "fptas_paso_fijo")


def mochila_bb_sin_ordenar(pesos: Sequence[int], valores: Sequence[float], W: int) -> ResultadoMochila:
    return mochila_bb(pesos, valores, W, ordenar=False)


def mochila_golosa_sin_objeto_solo(pesos: Sequence[int], valores: Sequence[float], W: int) -> ResultadoMochila:
    validar_mochila(pesos, valores, W)
    orden = sorted((i for i in range(len(pesos)) if pesos[i] <= W), key=lambda i: valores[i] / pesos[i], reverse=True)
    relleno, cap = [], W
    for i in orden:
        if pesos[i] <= cap:
            relleno.append(i)
            cap -= pesos[i]

    objetos = tuple(sorted(relleno))
    return ResultadoMochila(sum(valores[i] for i in objetos), objetos, sum(pesos[i] for i in objetos), 0, None, "golosa_sin_solo")


def mochila_golosa_por_valor(pesos: Sequence[int], valores: Sequence[float], W: int) -> ResultadoMochila:
    validar_mochila(pesos, valores, W)
    orden = sorted(range(len(pesos)), key=lambda i: valores[i], reverse=True)
    relleno, cap = [], W
    for i in orden:
        if pesos[i] <= cap:
            relleno.append(i)
            cap -= pesos[i]

    objetos = tuple(sorted(relleno))
    return ResultadoMochila(sum(valores[i] for i in objetos), objetos, sum(pesos[i] for i in objetos), 0, None, "golosa_por_valor")