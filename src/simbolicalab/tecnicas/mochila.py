from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Sequence
from fractions import Fraction
import math

from ..nucleo.contador import Contador

@dataclass(frozen=True)
class ResultadoMochila:
    valor: float
    objetos: tuple[int, ...]         
    peso: int
    operaciones: int
    nodos: int | None = None        
    metodo: str = ""


def validar_mochila(pesos: Sequence[int], valores: Sequence[float], W: int) -> None:
    if len(pesos) != len(valores):
        raise ValueError("pesos y valores deben tener la misma longitud")
    
    if not all(isinstance(p, int) and p >= 1 for p in pesos):
        raise ValueError("los pesos deben ser enteros positivos")
    
    if not all(v >= 0 and math.isfinite(v) for v in valores):
        raise ValueError("los valores deben ser números finitos no negativos")
    
    if not isinstance(W, int) or W < 0:
        raise ValueError("la capacidad debe ser un entero no negativo")



def _resultado(pesos, valores, objetos, contador, inicio, metodo, nodos=None) -> ResultadoMochila:
    objetos = tuple(sorted(objetos))
    return ResultadoMochila(sum(valores[i] for i in objetos), objetos, sum(pesos[i] for i in objetos),
                            contador.total - inicio, nodos, metodo)



def mochila_dp(pesos: Sequence[int], valores: Sequence[float], W: int, contador: Contador | None = None) -> ResultadoMochila:
    validar_mochila(pesos, valores, W)
    c = contador if contador is not None else Contador()
    inicio = c.total
    mejor = [0] * (W + 1)
    tomo: list[bytearray] = []
    for p, v in zip(pesos, valores):
        c.tick(W + 1, "celda")
        fila = bytearray(W + 1)
        for cap in range(W, p - 1, -1):
            cand = mejor[cap - p] + v
            if cand > mejor[cap]:
                mejor[cap] = cand
                fila[cap] = 1
        tomo.append(fila)

    objetos, cap = [], W
    for i in reversed(range(len(pesos))):
        if tomo[i][cap]:
            objetos.append(i)
            cap -= pesos[i]

    return _resultado(pesos, valores, objetos, c, inicio, "dp")



def mochila_bb(pesos: Sequence[int], valores: Sequence[float], W: int, ordenar: bool = True, podar: bool = True, contador: Contador | None = None) -> ResultadoMochila:
    validar_mochila(pesos, valores, W)
    c = contador if contador is not None else Contador()
    inicio = c.total
    n = len(pesos)
    orden = list(range(n))
    if ordenar:
        orden.sort(key=lambda i: valores[i] / pesos[i], reverse=True)

    p = [pesos[i] for i in orden]
    v = [valores[i] for i in orden]
    mejor, mejor_conj, nodos = 0, (), 0
    elegidos: list[int] = []

    def cota(i: int, cap: int) -> float:
        total = 0
        for j in range(i, n):
            c.tick(1, "cota")
            if p[j] <= cap:
                cap -= p[j]
                total += v[j]
            else:
                return total + v[j] * cap / p[j]
        return total

    def rama(i: int, cap: int, val: float) -> None:
        nonlocal mejor, mejor_conj, nodos
        nodos += 1
        c.tick(1, "nodo")
        if val > mejor:
            mejor, mejor_conj = val, tuple(elegidos)
        if i == n:
            return
        if podar and val + cota(i, cap) <= mejor:
            return
        if p[i] <= cap:
            elegidos.append(orden[i])
            rama(i + 1, cap - p[i], val + v[i])
            elegidos.pop()
        rama(i + 1, cap, val)

    rama(0, W, 0)
    return _resultado(pesos, valores, mejor_conj, c, inicio, "bb", nodos)



def mochila_valores(pesos: Sequence[int], valores: Sequence[int], W: int, contador: Contador | None = None) -> tuple[int, list[int]]:
    c = contador if contador is not None else Contador()
    V = sum(valores)
    peso = [0] + [math.inf] * V
    mejoro: list[bytearray] = []
    for i, (p, v) in enumerate(zip(pesos, valores)):
        c.tick(V + 1, "celda")
        fila = bytearray(V + 1)
        for x in range(V, v - 1, -1):
            if peso[x - v] + p < peso[x]:
                peso[x] = peso[x - v] + p
                fila[x] = 1
        mejoro.append(fila)

    mejor = max(x for x in range(V + 1) if peso[x] <= W)
    objetos, x = [], mejor
    for i in reversed(range(len(pesos))):
        if mejoro[i][x]:
            objetos.append(i)
            x -= valores[i]
    return mejor, objetos[::-1]


def fptas_mochila(pesos: Sequence[int], valores: Sequence[float], W: int, eps: Fraction | float, contador: Contador | None = None) -> ResultadoMochila:
    validar_mochila(pesos, valores, W)
    eps = Fraction(eps)
    if not 0 < eps < 1:
        raise ValueError("eps debe estar entre 0 y 1")
    
    c = contador if contador is not None else Contador()
    inicio = c.total
    caben = [i for i in range(len(pesos)) if pesos[i] <= W]              
    if not caben:
        return _resultado(pesos, valores, [], c, inicio, "fptas")
    
    n = len(caben)                                                      
    vmax = max(Fraction(valores[i]) for i in caben)
    if vmax == 0:
        return _resultado(pesos, valores, [], c, inicio, "fptas")
    vr = [int(Fraction(n) * Fraction(valores[i]) // (eps * vmax)) for i in caben]   
    _, sel = mochila_valores([pesos[i] for i in caben], vr, W, c)

    return _resultado(pesos, valores, [caben[j] for j in sel], c, inicio, "fptas")



def mochila_golosa(pesos: Sequence[int], valores: Sequence[float], W: int, contador: Contador | None = None) -> ResultadoMochila:
    validar_mochila(pesos, valores, W)
    c = contador if contador is not None else Contador()
    inicio = c.total
    caben = [i for i in range(len(pesos)) if pesos[i] <= W]
    c.tick(len(caben), "objeto")
    if not caben:
        return _resultado(pesos, valores, [], c, inicio, "golosa")
    
    caben.sort(key=lambda i: valores[i] / pesos[i], reverse=True)
    relleno, cap = [], W
    for i in caben:
        if pesos[i] <= cap:
            relleno.append(i)
            cap -= pesos[i]

    solo = max(caben, key=lambda i: valores[i])
    mejor = relleno if sum(valores[i] for i in relleno) >= valores[solo] else [solo]
    return _resultado(pesos, valores, mejor, c, inicio, "golosa")


def fuerza_bruta_mochila(pesos: Sequence[int], valores: Sequence[float], W: int) -> float:
    validar_mochila(pesos, valores, W)
    mejor = 0
    for r in range(len(pesos) + 1):
        for S in combinations(range(len(pesos)), r):
            if sum(pesos[i] for i in S) <= W:
                mejor = max(mejor, sum(valores[i] for i in S))
    return mejor