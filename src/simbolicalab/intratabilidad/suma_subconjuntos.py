from __future__ import annotations

import random
from typing import Sequence
from dataclasses import dataclass

from ..nucleo.contador import Contador
from ..costo.bits import tamaño_en_bits

def _validar(numeros: Sequence[int], objetivo: int) -> None:
    if not all(isinstance(a, int) and a >= 0 for a in numeros):
        raise ValueError("los números deben ser enteros no negativos")
    if not isinstance(objetivo, int) or objetivo < 0:
        raise ValueError("el objetivo debe ser un entero no negativo")


def suma_subconjuntos_fuerza_bruta(numeros: Sequence[int], objetivo: int, contador: Contador | None = None) -> bool:
    _validar(numeros, objetivo)
    n = len(numeros)
    for mascara in range(1 << n):
        if contador is not None:
            contador.tick(1, "subconjunto")
        if sum(a for i, a in enumerate(numeros) if mascara >> i & 1) == objetivo:
            return True
    return False


def suma_subconjuntos_dp(numeros: Sequence[int], objetivo: int, contador: Contador | None = None) -> bool:
    _validar(numeros, objetivo)
    alcanzable = [False] * (objetivo + 1)
    alcanzable[0] = True

    for a in numeros:
        if contador is not None:
            contador.tick(objetivo + 1, "celda")
        for w in range(objetivo, a - 1, -1):
            if alcanzable[w - a]:
                alcanzable[w] = True

    return alcanzable[objetivo]


def tamano_entrada_en_bits(numeros: Sequence[int], objetivo: int) -> int:
    _validar(numeros, objetivo)
    return sum(tamaño_en_bits(a) for a in numeros) + tamaño_en_bits(objetivo)


@dataclass(frozen=True)
class PuntoPseudopolinomial:
    bits: int
    objetivo: int
    entrada_bits: int
    operaciones: int
    celdas_predichas: int


def perfil_pseudopolinomial(n: int, bits_lista: Sequence[int], semilla: int = 0) -> list[PuntoPseudopolinomial]:
    if n < 1:
        raise ValueError("n debe ser al menos 1")
    
    rng = random.Random(semilla)
    puntos = []
    for b in bits_lista:
        if b < 1:
            raise ValueError("los bits deben ser al menos 1")
        objetivo = 2 ** b - 1
        numeros = [rng.randint(1, objetivo) for _ in range(n)]
        c = Contador()
        suma_subconjuntos_dp(numeros, objetivo, c)
        puntos.append(PuntoPseudopolinomial(b, objetivo, tamano_entrada_en_bits(numeros, objetivo), c.total, n * (objetivo + 1)))

    return puntos