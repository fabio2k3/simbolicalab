from __future__ import annotations

import math
from typing import Sequence
from .aproximacion import Certificado
from ..tecnicas.ajuste_lineal import Proyector

def cota_con_las_primeras_columnas(columnas: Sequence[Sequence[float]], y: Sequence[float], k: int, tol: float = 1e-9) -> float:
    p = Proyector(y, tol)
    usadas = 0
    for c in columnas:
        if usadas == k:
            break
        if p.ganancia(c) > 0:
            p.agregar(c)
            usadas += 1
    return p.error


def certificar_sin_comprobar(error: float, cota_inferior: float, y: Sequence[float]) -> Certificado:
    n = len(y)
    media = sum(y) / n
    var = sum((v - media) ** 2 for v in y) / n
    brecha = max(error - cota_inferior, 0.0)
    razon = error / cota_inferior if cota_inferior > 0 else None
    return Certificado(error, cota_inferior, brecha, brecha / max(var, 1e-300), razon, cota_inferior > 0, "sin comprobar",
                       math.isfinite(error) and error == 0.0)