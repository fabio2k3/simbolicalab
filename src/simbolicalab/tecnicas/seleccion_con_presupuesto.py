from __future__ import annotations

import math
import random
from dataclasses import dataclass
from itertools import combinations
from typing import Sequence
from fractions import Fraction

from .mochila import fptas_mochila, mochila_bb, mochila_dp, mochila_golosa
from ..rs.datos import Datos
from ..rs.expresion import Const, Op, Var, tamano
from ..nucleo.contador import Contador
from ..nucleo.garantia import Garantia
from .biblioteca import Termino
from .ajuste_lineal import minimos_cuadrados
from .matroides import norma, producto

METODOS = ("dp", "bb", "fptas", "golosa")

def defecto_de_ortogonalidad(columnas: Sequence[Sequence[float]]) -> float:
    normas = [norma(c) for c in columnas]
    peor = 0.0
    for i, j in combinations(range(len(columnas)), 2):
        if normas[i] > 0 and normas[j] > 0:
            peor = max(peor, abs(producto(columnas[i], columnas[j])) / (normas[i] * normas[j]))

    return peor


def es_ortogonal(columnas: Sequence[Sequence[float]], tol: float = 1e-9) -> bool:
    return defecto_de_ortogonalidad(columnas) <= tol


def error_vacio(y: Sequence[float]) -> float:
    return producto(y, y) / len(y)


def ganancias(columnas: Sequence[Sequence[float]], y: Sequence[float]) -> list[float]:
    n = len(y)
    return [producto(c, y) ** 2 / producto(c, c) / n if producto(c, c) > 0 else 0.0 for c in columnas]


def error_real(columnas: Sequence[Sequence[float]], indices: Sequence[int], y: Sequence[float], tol: float = 1e-9) -> float:
    if not indices:
        return error_vacio(y)
    
    return minimos_cuadrados([columnas[i] for i in indices], y, tol)[1]



def seleccion_exacta_por_fuerza_bruta(columnas: Sequence[Sequence[float]], y: Sequence[float], pesos: Sequence[int], W: int, tol: float = 1e-9) -> tuple[tuple[int, ...], float]:
    mejor, mejor_e = (), error_vacio(y)
    for r in range(1, len(columnas) + 1):
        for S in combinations(range(len(columnas)), r):
            if sum(pesos[i] for i in S) > W:
                continue
            try:
                e = error_real(columnas, S, y, tol)
            except ValueError:
                continue
            if e < mejor_e:
                mejor, mejor_e = S, e
    return mejor, mejor_e


@dataclass(frozen=True)
class ResultadoSeleccion:
    indices: tuple[int, ...]
    valor: float                      
    peso: int
    error_vacio: float       
    error_predicho: float             
    error: float                    
    metodo: str
    operaciones: int
    garantia: Garantia
    razon: float | None               

    @property
    def predicho_coincide(self) -> bool:
        return abs(self.error_predicho - self.error) <= 1e-9 * max(self.error_vacio, 1e-300)


def resolver_con_mochila(columnas: Sequence[Sequence[float]], y: Sequence[float], pesos: Sequence[int], W: int, metodo: str = "dp", eps: Fraction | float | None = None, 
                         tol: float = 1e-9, exigir_ortogonal: bool = True, contador: Contador | None = None) -> ResultadoSeleccion:
    
    if metodo not in METODOS:
        raise ValueError(f"método desconocido: {metodo!r}; opciones: {METODOS}")
    
    if metodo == "fptas" and eps is None:
        raise ValueError("fptas necesita eps")
    
    if len(columnas) != len(pesos):
        raise ValueError("una columna por peso")
    
    ortogonal = es_ortogonal(columnas, tol)
    if exigir_ortogonal and not ortogonal:
        raise ValueError(f"las columnas no son ortogonales (|coseno| máximo {defecto_de_ortogonalidad(columnas):.3g}): "
                         "elegir términos ya no es una mochila")
    
    c = contador if contador is not None else Contador()
    inicio = c.total
    valores = ganancias(columnas, y)
    if metodo == "dp":
        r = mochila_dp(pesos, valores, W, c)
    elif metodo == "bb":
        r = mochila_bb(pesos, valores, W, contador=c)
    elif metodo == "fptas":
        r = fptas_mochila(pesos, valores, W, eps, c)
    else:
        r = mochila_golosa(pesos, valores, W, c)

    if not ortogonal:
        garantia, razon = Garantia.SIN_GARANTIA, None
    elif metodo in ("dp", "bb"):
        garantia, razon = Garantia.EXACTO, 1.0
    elif metodo == "fptas":
        garantia, razon = Garantia.APROXIMACION, float(1 / (1 - Fraction(eps)))
    else:
        garantia, razon = Garantia.APROXIMACION, 2.0
    e0 = error_vacio(y)
    return ResultadoSeleccion(r.objetos, r.valor, r.peso, e0, e0 - r.valor, error_real(columnas, r.objetos, y, tol), metodo, c.total - inicio, garantia, razon)


def _seno(k: int) -> Op:
    return Op("sin", (Var("x") if k == 1 else Op("*", (Const(float(k)), Var("x"))),))


def _coseno(k: int) -> Op:
    return Op("cos", (Var("x") if k == 1 else Op("*", (Const(float(k)), Var("x"))),))


def biblioteca_armonica(n: int, K: int) -> list[Termino]:
    if n < 4 or not 1 <= K < n / 2:
        raise ValueError("se necesita n >= 4 y 1 <= K < n / 2 para que los armónicos sean ortogonales")
    
    xs = [2 * math.pi * j / n for j in range(n)]
    terminos = [Termino(Const(1.0), tuple(1.0 for _ in xs), 1)]
    for k in range(1, K + 1):
        for e, f in ((_seno(k), math.sin), (_coseno(k), math.cos)):
            terminos.append(Termino(e, tuple(f(k * x) for x in xs), tamano(e)))
            
    return terminos



def datos_armonicos(n: int, constante: float = 0.0, senos: dict[int, float] | None = None, cosenos: dict[int, float] | None = None, ruido: float = 0.0, semilla: int = 0) -> Datos:
    rng = random.Random(semilla)
    xs = tuple(2 * math.pi * j / n for j in range(n))
    ys = tuple(constante + sum(a * math.sin(k * x) for k, a in (senos or {}).items())
               + sum(b * math.cos(k * x) for k, b in (cosenos or {}).items()) + rng.gauss(0, ruido) for x in xs)
    return Datos(xs=xs, ys=ys, nombre_x="x", nombre="armónicos")


def contraejemplo_no_ortogonal(semilla: int = 3) -> tuple[list[list[float]], list[float], list[int], int]:
    rng = random.Random(semilla)
    n = 24
    a = [rng.gauss(0, 1) for _ in range(n)]
    b = [x + 0.05 * rng.gauss(0, 1) for x in a]
    c = [rng.gauss(0, 1) for _ in range(n)]
    y = [2 * p + 0.5 * q for p, q in zip(a, c)]
    return [a, b, c], y, [2, 2, 2], 4