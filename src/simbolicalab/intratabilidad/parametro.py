from __future__ import annotations

import math
from typing import Sequence
from dataclasses import dataclass


from ..nucleo.contador import Contador
from ..rs.datos import Datos
from ..rs.error import error_cuadratico_medio
from ..rs.gramatica import Gramatica
from ..rs.enumerador import enumerar
from ..rs.espacio import contar_por_size, costo_fuerza_bruta


def tasa_asintotica(g: Gramatica) -> float:
    return len(g.unarios) + 2 * math.sqrt(len(g.binarios) * g.n_terminales)


@dataclass(frozen=True)
class FilaCrecimiento:
    s: int
    cuantas: int            
    razon: float | None      
    acumulado: int                   


def crecimiento_del_espacio(g: Gramatica, s_max: int) -> list[FilaCrecimiento]:
    n = contar_por_size(g, s_max)
    filas, acumulado = [], 0
    
    for s in range(1, s_max + 1):
        acumulado += n[s]
        filas.append(FilaCrecimiento(s, n[s], n[s] / n[s - 1] if s > 1 and n[s - 1] else None, acumulado))
    return filas


@dataclass(frozen=True)
class DescomposicionCosto:
    s_max: int
    n_puntos: int
    fija: int                       
    por_punto: int             
    total: int                   

    def con_puntos(self, n_puntos: int) -> int:
        return self.fija + self.por_punto * n_puntos


def descomponer_costo(g: Gramatica, s_max: int, n_puntos: int) -> DescomposicionCosto:
    n = contar_por_size(g, s_max)
    fija = sum(n[1:])
    por_punto = sum(s * n[s] for s in range(1, s_max + 1))
    return DescomposicionCosto(s_max, n_puntos, fija, por_punto, fija + por_punto * n_puntos)


def costo_medido(g: Gramatica, s_max: int, n_puntos: int) -> int:
    if len(g.variables) != 1:
        raise ValueError("Datos tiene una sola variable: medir exige una gramática con exactamente una")
    
    xs = tuple(float(i) for i in range(1, n_puntos + 1))
    datos = Datos(xs=xs, ys=xs, nombre_x=g.variables[0], nombre="sintético")
    c = Contador()

    for e in enumerar(g, s_max, c):
        error_cuadratico_medio(e, datos, c)
    return c.total


@dataclass(frozen=True)
class PuntoParametro:
    s: int
    n_puntos: int
    espacio: int
    predicho: int
    medido: int | None


def perfil_parametro(g: Gramatica, s_lista: Sequence[int], n_lista: Sequence[int], medir_hasta: int = 5) -> list[PuntoParametro]:
    puntos = []
    for s in s_lista:
        espacio = sum(contar_por_size(g, s)[1:])
        for n in n_lista:
            puntos.append(PuntoParametro(s, n, espacio, costo_fuerza_bruta(g, s, n), costo_medido(g, s, n) if s <= medir_hasta else None))
    return puntos