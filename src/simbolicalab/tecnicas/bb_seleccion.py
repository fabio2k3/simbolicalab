from __future__ import annotations

import math
from dataclasses import dataclass
from math import comb
from typing import Callable, Sequence
from itertools import combinations


from ..nucleo.contador import Contador, PresupuestoAgotado
from .matroides import norma, producto
from .ajuste_lineal import MAX_COMBINACIONES, minimos_cuadrados
from .seleccion_modelo import piso_de_error

Cota = Callable[[Sequence[int], int], float]      


def _ortogonalizar(col: Sequence[float], base: Sequence[Sequence[float]], contador: Contador | None) -> list[float]:
    v = [float(a) for a in col]

    for _ in range(2):                                    
        for q in base:
            if contador is not None:
                contador.tick(2 * len(v), "op_vectorial")
            d = producto(q, v)
            v = [a - d * b for a, b in zip(v, q)]
    return v


def _direccion_nueva(col: Sequence[float], base: Sequence[Sequence[float]], tol: float, contador: Contador | None) -> list[float] | None:
    nc = norma(col)
    if nc == 0.0:
        return None
    v = _ortogonalizar(col, base, contador)
    nr = norma(v)
    if nr <= tol * nc:
        return None
    return [a / nr for a in v]


class CotaDeRelajacion:
    def __init__(self, columnas: Sequence[Sequence[float]], y: Sequence[float], tol: float = 1e-9,
                 contador: Contador | None = None) -> None:
        self.columnas = [[float(a) for a in c] for c in columnas]
        self.y = [float(v) for v in y]
        self.n, self.tol, self.contador = len(self.y), tol, contador
        self._yy = producto(self.y, self.y)
        m = len(self.columnas)
        self._q: list[list[float]] = []
        self._rango = [0] * (m + 1)             
        self._proy = [0.0] * (m + 1)            
        acumulado = 0.0
        for i in reversed(range(m)):
            u = _direccion_nueva(self.columnas[i], self._q, tol, contador)
            if u is not None:
                self._q.append(u)
                acumulado += producto(u, self.y) ** 2
            self._rango[i], self._proy[i] = len(self._q), acumulado


    def __call__(self, S: Sequence[int], i: int) -> float:
        base = self._q[: self._rango[i]]
        acumulado = self._proy[i]
        nuevas: list[list[float]] = []
        for j in S:
            u = _direccion_nueva(self.columnas[j], base + nuevas, self.tol, self.contador)
            if u is not None:
                nuevas.append(u)
                acumulado += producto(u, self.y) ** 2
        return max((self._yy - acumulado) / self.n, 0.0)



@dataclass(frozen=True)
class ResultadoBB:
    indices: tuple[int, ...] | None       
    error: float                          
    cota_inferior: float                  
    nodos: int
    podados: int
    hojas: int                            
    operaciones: int
    agotado: bool
    error_inicial: float | None = None    

    @property
    def optimo_probado(self) -> bool:
        return not self.agotado and self.indices is not None

    @property
    def brecha(self) -> float:
        return self.error - self.cota_inferior if math.isfinite(self.error) else math.inf


def bb_seleccion(columnas: Sequence[Sequence[float]], y: Sequence[float], k: int, *, tol: float = 1e-9, piso: float | None = None, 
                 holgura: float | None = None, cota: Cota | None = None, incumbente: Sequence[int] | None = None, contador: Contador | None = None) -> ResultadoBB:
    
    m, n = len(columnas), len(y)

    if k < 1:
        raise ValueError("k debe ser al menos 1")
    if k > m:
        raise ValueError(f"k = {k} supera el número de columnas ({m})")
    if n < 1 or any(len(c) != n for c in columnas):
        raise ValueError("cada columna debe tener un valor por observación")
    
    c = contador if contador is not None else Contador()
    inicio = c.total
    piso = piso_de_error(y) if piso is None else piso
    holgura = 1e-8 * producto(y, y) / n if holgura is None else holgura

    mejor_e, mejor_S, error_inicial = math.inf, None, None
    nodos = podados = hojas = 0
    pendientes: list[float] = []           
    actual = [0.0]                         

    def evaluar(S: Sequence[int]) -> float | None:
        try:
            return minimos_cuadrados([columnas[j] for j in S], y, tol, c)[1]
        except ValueError:
            return None                    

    def podar(cota_v: float) -> bool:
        if mejor_e == math.inf:
            return False
        mejor_q = max(mejor_e, piso)
        if mejor_q <= piso:
            return True                    
        return cota_v - holgura >= mejor_q

    def buscar(i: int, S: list[int], cota_v: float) -> None:
        nonlocal mejor_e, mejor_S, nodos, podados, hojas
        while True:
            nodos += 1
            c.tick(1, "nodo")
            actual[0] = cota_v
            if podar(cota_v):
                podados += 1
                return
            faltan = k - len(S)
            if faltan == 0:
                hojas += 1
                e = evaluar(S)
                if e is not None and max(e, piso) < max(mejor_e, piso):
                    mejor_e, mejor_S = e, tuple(S)
                return
            if m - i < faltan:
                return
            pendientes.append(cota_v)      
            buscar(i + 1, S + [i], cota_v)   
            pendientes.pop()
            i += 1                         
            if m - i < faltan:
                return
            pendientes.append(cota_v)
            cota_v = cota_fn(S, i)
            pendientes.pop()

    try:
        if incumbente is not None:
            S0 = tuple(sorted(incumbente))
            if len(S0) != k or len(set(S0)) != k or not all(0 <= j < m for j in S0):
                raise ValueError("el incumbente debe ser un subconjunto de k índices distintos")
            e0 = evaluar(S0)
            if e0 is not None:
                mejor_e, mejor_S, error_inicial = e0, S0, e0
        cota_fn = cota if cota is not None else CotaDeRelajacion(columnas, y, tol, c)
        buscar(0, [], cota_fn([], 0))
    except PresupuestoAgotado:
        lb = min(pendientes + [actual[0]])
        return ResultadoBB(mejor_S, mejor_e, min(lb, mejor_e), nodos, podados, hojas, c.total - inicio, True, error_inicial)

    if mejor_S is None:
        raise ValueError("ningún subconjunto de ese tamaño es independiente")
    return ResultadoBB(mejor_S, mejor_e, mejor_e, nodos, podados, hojas, c.total - inicio, False, error_inicial)


def fuerza_bruta_seleccion(columnas: Sequence[Sequence[float]], y: Sequence[float], k: int, tol: float = 1e-9,
                           contador: Contador | None = None, max_combinaciones: int = MAX_COMBINACIONES) -> tuple[tuple[int, ...], float]:
    if comb(len(columnas), k) > max_combinaciones:
        raise ValueError(f"C({len(columnas)}, {k}) supera {max_combinaciones} combinaciones")
    mejor, mejor_e = None, math.inf
    for S in combinations(range(len(columnas)), k):
        try:
            _, e = minimos_cuadrados([columnas[i] for i in S], y, tol, contador)
        except ValueError:
            continue
        if e < mejor_e:
            mejor, mejor_e = S, e
    if mejor is None:
        raise ValueError("ningún subconjunto de ese tamaño es independiente")
    return mejor, mejor_e


@dataclass(frozen=True)
class PerfilDePoda:
    m: int
    k: int
    n: int
    combinaciones: int         
    hojas_bb: int
    nodos_bb: int
    podados_bb: int
    operaciones_bb: int
    operaciones_fb: int
    mismo_error: bool

    @property
    def ahorro(self) -> float:
        return self.operaciones_fb / self.operaciones_bb if self.operaciones_bb else math.inf


def perfil_de_poda(columnas: Sequence[Sequence[float]], y: Sequence[float], k: int, tol: float = 1e-9, incumbente: Sequence[int] | None = None, 
                   max_combinaciones: int = MAX_COMBINACIONES) -> PerfilDePoda:
    cb, cf = Contador(), Contador()
    r = bb_seleccion(columnas, y, k, tol=tol, incumbente=incumbente, contador=cb)
    _, e_fb = fuerza_bruta_seleccion(columnas, y, k, tol, cf, max_combinaciones)
    mismo = max(r.error, piso_de_error(y)) == max(e_fb, piso_de_error(y)) or abs(r.error - e_fb) <= 1e-12 * max(e_fb, 1e-300)
    return PerfilDePoda(len(columnas), k, len(y), comb(len(columnas), k), r.hojas, r.nodos, r.podados, cb.total, cf.total, mismo)