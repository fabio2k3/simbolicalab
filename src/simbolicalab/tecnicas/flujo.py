from __future__ import annotations
from itertools import combinations
from typing import Sequence
from collections import deque
from dataclasses import dataclass

from ..nucleo.traza import TRAZA_NULA, Traza
from ..nucleo.contador import Contador
from ..rs.expresion import Expr, Op

Arista = tuple[int, int, "int | None"]

MAX_NODOS_FUERZA_BRUTA = 18
MAX_FORMULAS_FUERZA_BRUTA = 14

@dataclass(frozen=True)
class ResultadoFlujo:
    valor: int
    flujos: tuple[int, ...]           
    lado_fuente: tuple[int, ...]      #
    corte: tuple[int, ...]            
    capacidad_corte: int
    caminos: int                     


def _validar_red(n: int, aristas: Sequence[Arista], s: int, t: int) -> None:
    if n < 2:
        raise ValueError("la red necesita al menos 2 nodos")
    
    if not (0 <= s < n and 0 <= t < n):
        raise ValueError("la fuente y el sumidero deben ser nodos de la red")
    
    if s == t:
        raise ValueError("la fuente y el sumidero deben ser distintos")
    
    for u, v, cap in aristas:
        if not (0 <= u < n and 0 <= v < n):
            raise ValueError(f"arista ({u}, {v}) fuera de la red")
        if cap is not None and (not isinstance(cap, int) or cap < 0):
            raise ValueError("las capacidades deben ser enteros no negativos o None")



def flujo_maximo(n: int, aristas: Sequence[Arista], s: int, t: int, contador: Contador | None = None, traza: Traza | None = None) -> ResultadoFlujo:
    _validar_red(n, aristas, s, t)
    tz = TRAZA_NULA if traza is None else traza
    infinito = sum(c for _, _, c in aristas if c is not None) + 1

    destino: list[int] = []
    residual: list[int] = []
    salientes: list[list[int]] = [[] for _ in range(n)]
    
    for u, v, cap in aristas:
        salientes[u].append(len(destino))
        destino.append(v)
        residual.append(infinito if cap is None else cap)
        salientes[v].append(len(destino))
        destino.append(u)
        residual.append(0)

    def bfs() -> dict[int, int]:
        llegada = {s: -1}
        cola = deque([s])
        while cola:
            u = cola.popleft()
            for a in salientes[u]:
                if contador is not None:
                    contador.tick(1, "arco")
                v = destino[a]
                if residual[a] > 0 and v not in llegada:
                    llegada[v] = a
                    if v == t:
                        return llegada
                    cola.append(v)
        return llegada

    valor = caminos = 0
    while True:
        llegada = bfs()
        if t not in llegada:
            break
        
        camino: list[int] = []
        v = t
        while v != s:
            a = llegada[v]
            camino.append(a)
            v = destino[a ^ 1]
        camino.reverse()
        cuello = min(residual[a] for a in camino)
        
        if cuello >= infinito:
            raise ValueError("el flujo no está acotado: hay un camino de capacidad infinita")
        for a in camino:
            if contador is not None:
                contador.tick(1, "aumento")
            residual[a] -= cuello
            residual[a ^ 1] += cuello
        
        valor += cuello
        caminos += 1
        tz.emitir("camino", numero=caminos, nodos=[s] + [destino[a] for a in camino],
                  arcos=[{"arista": a // 2, "sentido": "inverso" if a & 1 else "directo"} for a in camino],
                  cuello=cuello, flujo_total=valor)


    lado = tuple(sorted(llegada))
    en_lado = set(lado)
    corte = tuple(i for i, (u, v, _) in enumerate(aristas) if u in en_lado and v not in en_lado)
    capacidad = sum(aristas[i][2] or 0 for i in corte)
    tz.emitir("sin_camino", alcanzables=list(lado), flujo_total=valor)
    tz.emitir("corte", aristas=list(corte), capacidad=capacidad)
    flujos = tuple(residual[2 * i + 1] for i in range(len(aristas)))
    return ResultadoFlujo(valor, flujos, lado, corte, capacidad, caminos)


def es_flujo_valido(n: int, aristas: Sequence[Arista], s: int, t: int, flujos: Sequence[int]) -> bool:
    if len(flujos) != len(aristas):
        return False
    
    balance = [0] * n
    for (u, v, cap), f in zip(aristas, flujos):
        if f < 0 or (cap is not None and f > cap):
            return False
        balance[u] -= f
        balance[v] += f
    return all(b == 0 for x, b in enumerate(balance) if x not in (s, t))


def corte_minimo_por_fuerza_bruta(n: int, aristas: Sequence[Arista], s: int, t: int) -> int | None:
    _validar_red(n, aristas, s, t)
    if n > MAX_NODOS_FUERZA_BRUTA:
        raise ValueError(f"la fuerza bruta admite como máximo {MAX_NODOS_FUERZA_BRUTA} nodos")
    
    libres = [v for v in range(n) if v not in (s, t)]
    mejor: int | None = None
    for mascara in range(1 << len(libres)):
        lado = {s} | {v for i, v in enumerate(libres) if mascara >> i & 1}
        caps = [c for u, v, c in aristas if u in lado and v not in lado]
        if any(c is None for c in caps):
            continue
        total = sum(caps)
        if mejor is None or total < mejor:
            mejor = total
    
    return mejor



@dataclass(frozen=True)
class GrafoSubexpresiones:
    subexpresiones: tuple[Expr, ...]       
    hijos: tuple[tuple[int, ...], ...]     
    por_formula: tuple[tuple[int, ...], ...]  
    raices: tuple[int | None, ...]       

@dataclass(frozen=True)
class SeleccionCompartida:
    elegidas: tuple[int, ...]           
    subexpresiones: tuple[int, ...]     
    beneficio: int
    costo: int
    ganancia: int
    costo_sin_compartir: int
    grafo: GrafoSubexpresiones
    aristas: tuple[Arista, ...]            
    flujo: ResultadoFlujo


def grafo_de_subexpresiones(formulas: Sequence[Expr]) -> GrafoSubexpresiones:
    indice: dict[Expr, int] = {}
    hijos: list[tuple[int, ...]] = []

    def visitar(e: Expr, usadas: dict[int, None]) -> int | None:
        if not isinstance(e, Op):
            return None
        
        directos = [visitar(h, usadas) for h in e.hijos]
        if e not in indice:
            indice[e] = len(indice)
            hijos.append(tuple(dict.fromkeys(i for i in directos if i is not None)))
        usadas[indice[e]] = None
        return indice[e]


    por_formula, raices = [], []
    for f in formulas:
        usadas: dict[int, None] = {}
        raices.append(visitar(f, usadas))
        por_formula.append(tuple(sorted(usadas)))
    return GrafoSubexpresiones(tuple(indice), tuple(hijos), tuple(por_formula), tuple(raices))



def _validar_seleccion(formulas: Sequence[Expr], beneficios: Sequence[int], costo_operador: int) -> None:
    if len(formulas) != len(beneficios):
        raise ValueError("'formulas' y 'beneficios' deben tener la misma longitud")
    
    if any(not isinstance(b, int) or b < 0 for b in beneficios):
        raise ValueError("los beneficios deben ser enteros no negativos")
    
    if not isinstance(costo_operador, int) or costo_operador < 0:
        raise ValueError("el costo por operador debe ser un entero no negativo")



def elegir_subexpresiones(formulas: Sequence[Expr], beneficios: Sequence[int], costo_operador: int = 1, contador: Contador | None = None, traza: Traza | None = None) -> SeleccionCompartida:
    _validar_seleccion(formulas, beneficios, costo_operador)
    g = grafo_de_subexpresiones(formulas)
    m = len(formulas)
    base = 2 + m
    aristas: list[Arista] = []
    
    for i, b in enumerate(beneficios):
        aristas.append((0, 2 + i, b))
        raiz = g.raices[i]
        if raiz is not None:
            aristas.append((2 + i, base + raiz, None))
    
    for j, hs in enumerate(g.hijos):
        aristas.extend((base + j, base + h, None) for h in hs)
        aristas.append((base + j, 1, costo_operador))

    r = flujo_maximo(base + len(g.subexpresiones), aristas, 0, 1, contador, traza)
    lado = set(r.lado_fuente)
    elegidas = tuple(i for i in range(m) if 2 + i in lado)
    subs = tuple(j for j in range(len(g.subexpresiones)) if base + j in lado)
    beneficio = sum(beneficios[i] for i in elegidas)
    costo = costo_operador * len(subs)
    sin_compartir = costo_operador * sum(len(g.por_formula[i]) for i in elegidas)
    
    return SeleccionCompartida(elegidas, subs, beneficio, costo, beneficio - costo, sin_compartir, g, tuple(aristas), r)



def seleccion_por_fuerza_bruta(formulas: Sequence[Expr], beneficios: Sequence[int], costo_operador: int = 1) -> tuple[int, tuple[int, ...]]:
    _validar_seleccion(formulas, beneficios, costo_operador)
    m = len(formulas)
    
    if m > MAX_FORMULAS_FUERZA_BRUTA:
        raise ValueError(f"la fuerza bruta admite como máximo {MAX_FORMULAS_FUERZA_BRUTA} fórmulas")
    por_formula = grafo_de_subexpresiones(formulas).por_formula
    mejor, mejores = 0, ()
    
    for k in range(1, m + 1):
        for s in combinations(range(m), k):
            usadas = set().union(*(por_formula[i] for i in s))
            ganancia = sum(beneficios[i] for i in s) - costo_operador * len(usadas)
            if ganancia > mejor:
                mejor, mejores = ganancia, s
    return mejor, mejores