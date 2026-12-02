from __future__ import annotations

from typing import Sequence

from .bb_seleccion import CotaDeRelajacion
from ..nucleo.contador import Contador
from .ajuste_lineal import Proyector



class CotaErrorParcial:
    def __init__(self, columnas: Sequence[Sequence[float]], y: Sequence[float], tol: float = 1e-9,
                 contador: Contador | None = None) -> None:
        self.columnas, self.y, self.tol, self.contador = columnas, y, tol, contador

    def __call__(self, S: Sequence[int], i: int) -> float:
        p = Proyector(self.y, self.tol, self.contador)
        for j in S:
            p.agregar(self.columnas[j])
        return p.error


class CotaOlvidaLosElegidos(CotaDeRelajacion):
    def __call__(self, S: Sequence[int], i: int) -> float:
        return super().__call__([], i)


class CotaGolosa:
    def __init__(self, columnas: Sequence[Sequence[float]], y: Sequence[float], k: int, tol: float = 1e-9,
                 contador: Contador | None = None) -> None:
        self.columnas, self.y, self.k, self.tol, self.contador = columnas, y, k, tol, contador

    def __call__(self, S: Sequence[int], i: int) -> float:
        p = Proyector(self.y, self.tol, self.contador)
        for j in S:
            p.agregar(self.columnas[j])
        usados = len(S)
        while usados < self.k:
            candidatas = range(i, len(self.columnas))
            if not candidatas:
                break
            j = max(candidatas, key=lambda c: p.ganancia(self.columnas[c]))
            p.agregar(self.columnas[j])
            usados += 1
        return p.error