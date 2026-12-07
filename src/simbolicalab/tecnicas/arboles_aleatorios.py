from __future__ import annotations

import random

from typing import Sequence

from ..rs.gramatica import Gramatica
from ..rs.espacio import contar_por_size
from ..rs.expresion import Expr, Op, tamano

Ruta = tuple[int, ...]

def muestrear_arbol(g: Gramatica, s: int, rng: random.Random, conteos: Sequence[int] | None = None) -> Expr:
    n = conteos if conteos is not None and len(conteos) > s else contar_por_size(g, s)
    if s < 1 or n[s] == 0:
        raise ValueError(f"no hay expresiones de {s} nodos en esta gramática")
    return _muestrear(g, s, rng, n)


def _muestrear(g: Gramatica, s: int, rng: random.Random, n: Sequence[int]) -> Expr:
    if s == 1:
        return rng.choice(g.terminales)
    u = len(g.unarios)
    r = rng.randrange(n[s])
    if r < u * n[s - 1]:
        return Op(g.unarios[r // n[s - 1]], (_muestrear(g, s - 1, rng, n),))
    r -= u * n[s - 1]
    por_operador = sum(n[k] * n[s - 1 - k] for k in range(1, s - 1))
    op = g.binarios[r // por_operador]
    r %= por_operador
    for k in range(1, s - 1):
        peso = n[k] * n[s - 1 - k]
        if r < peso:
            return Op(op, (_muestrear(g, k, rng, n), _muestrear(g, s - 1 - k, rng, n)))
        r -= peso
    raise AssertionError("el reparto de pesos no suma n[s]")


def tamanos_posibles(g: Gramatica, max_tam: int, conteos: Sequence[int] | None = None) -> list[int]:
    n = conteos if conteos is not None and len(conteos) > max_tam else contar_por_size(g, max_tam)
    return [s for s in range(1, max_tam + 1) if n[s] > 0]


def muestrear_hasta(g: Gramatica, tope: int, rng: random.Random, conteos: Sequence[int] | None = None) -> Expr:
    n = conteos if conteos is not None and len(conteos) > tope else contar_por_size(g, tope)
    posibles = tamanos_posibles(g, tope, n)
    if not posibles:
        raise ValueError(f"no hay expresiones de a lo sumo {tope} nodos en esta gramática")
    return _muestrear(g, rng.choice(posibles), rng, n)



def rutas(e: Expr) -> list[Ruta]:
    salida: list[Ruta] = [()]
    if isinstance(e, Op):
        for i, h in enumerate(e.hijos):
            salida += [(i,) + r for r in rutas(h)]

    return salida


def subarbol(e: Expr, ruta: Ruta) -> Expr:
    for i in ruta:
        e = e.hijos[i]                                    
    return e


def reemplazar(e: Expr, ruta: Ruta, nuevo: Expr) -> Expr:
    if not ruta:
        return nuevo
    assert isinstance(e, Op)
    i = ruta[0]
    return Op(e.nombre, e.hijos[:i] + (reemplazar(e.hijos[i], ruta[1:], nuevo),) + e.hijos[i + 1:])



def mutar_puntual(e: Expr, g: Gramatica, rng: random.Random) -> Expr:
    ruta = rng.choice(rutas(e))
    nodo = subarbol(e, ruta)
    if isinstance(nodo, Op):
        otros = [o for o in (g.unarios if len(nodo.hijos) == 1 else g.binarios) if o != nodo.nombre]
        return reemplazar(e, ruta, Op(rng.choice(otros), nodo.hijos)) if otros else e
    
    otros_t = [t for t in g.terminales if t != nodo]
    return reemplazar(e, ruta, rng.choice(otros_t)) if otros_t else e


def mutar_subarbol(e: Expr, g: Gramatica, rng: random.Random, max_tam: int, conteos: Sequence[int]) -> Expr:
    if tamano(e) > max_tam:
        raise ValueError(f"la expresión ya mide {tamano(e)} nodos y el tope es {max_tam}")
    
    ruta = rng.choice(rutas(e))
    resto = tamano(e) - tamano(subarbol(e, ruta))
    return reemplazar(e, ruta, muestrear_hasta(g, max_tam - resto, rng, conteos))


def vecino(e: Expr, g: Gramatica, rng: random.Random, max_tam: int, conteos: Sequence[int], p_puntual: float = 0.5) -> Expr:
    if rng.random() < p_puntual:
        return mutar_puntual(e, g, rng)
    
    return mutar_subarbol(e, g, rng, max_tam, conteos)


def cruzar(a: Expr, b: Expr, rng: random.Random, max_tam: int) -> list[Expr]:
    ra, rb = rng.choice(rutas(a)), rng.choice(rutas(b))
    sa, sb = subarbol(a, ra), subarbol(b, rb)
    hijos = [reemplazar(a, ra, sb), reemplazar(b, rb, sa)]
    return [h for h in hijos if tamano(h) <= max_tam]