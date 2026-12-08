from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Sequence
import statistics

from ..rs.datos import Datos
from ..rs.expresion import Expr, tamano
from ..rs.gramatica import Gramatica
from ..nucleo.contrato import Presupuesto
from ..tecnicas.seleccion_modelo import piso_de_error
from ..solvers.fuerza_bruta import SolverFuerzaBruta

TOLERANCIA_RELATIVA = 1e-9


def optimo_exacto(datos: Datos, gramatica: Gramatica, max_tam: int, metrica: str = "ecm") -> tuple[float, Expr]:
    r = SolverFuerzaBruta(max_tam, metrica).resolver(datos, gramatica, Presupuesto())
    assert r.expresion is not None and not r.agotado
    return r.error, r.expresion


def es_exito(error: float, optimo: float, piso: float) -> bool:
    return max(error, piso) <= max(optimo, piso) * (1 + TOLERANCIA_RELATIVA)


@dataclass(frozen=True)
class Corrida:
    semilla: int
    error: float
    tamano: int
    operaciones: int
    exito: bool
    ops_hasta_exito: int | None        
    agotado: bool


def repetir(fabrica: Callable[[int], object], datos: Datos, gramatica: Gramatica, presupuesto: Presupuesto,
            semillas: Sequence[int], optimo: float, piso: float | None = None) -> list[Corrida]:
    piso = piso_de_error(datos.ys) if piso is None else piso
    corridas = []
    for s in semillas:
        r = fabrica(s).resolver(datos, gramatica, presupuesto)                
        ok = r.expresion is not None and es_exito(r.error, optimo, piso)
        ops = next((h[0] for h in r.detalle.get("historial", []) if es_exito(h[1], optimo, piso)), None) if ok else None
        corridas.append(Corrida(s, r.error, 0 if r.expresion is None else tamano(r.expresion), r.operaciones, ok, ops, r.agotado))
    return corridas


def wilson(exitos: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = exitos / n
    den = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / den
    mitad = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centro - mitad), min(1.0, centro + mitad)


@dataclass(frozen=True)
class Resumen:
    n: int
    exitos: int
    tasa: float
    intervalo: tuple[float, float]       
    error_mediano: float
    mejor_error: float
    peor_error: float
    ops_medianas: float
    ops_hasta_exito_medianas: float | None


def resumir(corridas: Sequence[Corrida]) -> Resumen:
    if not corridas:
        raise ValueError("no hay corridas que resumir")
    
    exitos = sum(c.exito for c in corridas)
    errores = [c.error for c in corridas]
    hasta = [c.ops_hasta_exito for c in corridas if c.ops_hasta_exito is not None]
    return Resumen(len(corridas), exitos, exitos / len(corridas), wilson(exitos, len(corridas)), statistics.median(errores),
                   min(errores), max(errores), statistics.median(c.operaciones for c in corridas),
                   statistics.median(hasta) if hasta else None)



def corridas_esperadas(p: float) -> float:
    if not 0 <= p <= 1:
        raise ValueError("p debe estar en [0, 1]")
    return math.inf if p == 0 else 1 / p


def prob_exito_con_reinicios(p: float, k: int) -> float:
    if not 0 <= p <= 1 or k < 0:
        raise ValueError("p en [0, 1] y k no negativo")
    return 1 - (1 - p) ** k


def reinicios_necesarios(p: float, delta: float) -> float:
    if not 0 <= p <= 1 or not 0 < delta < 1:
        raise ValueError("p en [0, 1] y delta en (0, 1)")
    
    if p == 1:
        return 1
    
    if p == 0:
        return math.inf
    
    return math.ceil(math.log(delta) / math.log(1 - p))



def reinicios_con_confianza(exitos: int, n: int, delta: float) -> float:
    return reinicios_necesarios(wilson(exitos, n)[0], delta)


def curva_de_exito(fabrica: Callable[[int], object], datos: Datos, gramatica: Gramatica, presupuestos: Sequence[int],
                   semillas: Sequence[int], optimo: float) -> list[tuple[int, Resumen]]:
    return [(b, resumir(repetir(fabrica, datos, gramatica, Presupuesto(b), semillas, optimo))) for b in presupuestos]


def exito_predicho_por_reparto(curva: Sequence[tuple[int, Resumen]], total: int, ks: Sequence[int]) -> dict[int, float]:
    salida = {}
    for k in ks:
        por_corrida = [r.tasa for b, r in curva if b <= total / k]
        salida[k] = prob_exito_con_reinicios(por_corrida[-1] if por_corrida else 0.0, k)
    return salida