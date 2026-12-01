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

def _validar_pesos(pesos: Sequence[int], objetivo: int) -> None:
    if not all(isinstance(p, int) and p >= 1 for p in pesos):
        raise ValueError("los pesos deben ser enteros positivos")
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

def sumas_de_subconjuntos(numeros: Sequence[int], contador: Contador | None = None) -> list[int]:
    sumas = [0]
    for a in numeros:
        if contador is not None:
            contador.tick(len(sumas), "suma")
        sumas = sumas + [s + a for s in sumas]
    return sumas


def suma_subconjuntos_mitm(numeros: Sequence[int], objetivo: int, contador: Contador | None = None) -> bool:
    _validar(numeros, objetivo)
    medio = len(numeros) // 2
    izq = sumas_de_subconjuntos(numeros[:medio], contador)
    der = sumas_de_subconjuntos(numeros[medio:], contador)
    if contador is not None:
        contador.tick(len(izq) * len(izq).bit_length(), "orden")
        contador.tick(len(der) * len(der).bit_length(), "orden")
    izq.sort()
    der.sort()
    i, j = 0, len(der) - 1
    while i < len(izq) and j >= 0:
        if contador is not None:
            contador.tick(1, "paso")
        s = izq[i] + der[j]
        if s == objetivo:
            return True
        if s < objetivo:
            i += 1
        else:
            j -= 1
    return False

def ussp_fuerza_bruta(pesos: Sequence[int], objetivo: int, contador: Contador | None = None) -> tuple[int, ...] | None:
    _validar_pesos(pesos, objetivo)
    k = len(pesos)
    m = [0] * k

    def search(j: int, resto: int) -> bool:
        if contador is not None:
            contador.tick(1, "nodo")
        if j == k:
            return resto == 0
        for veces in range(resto // pesos[j] + 1):
            m[j] = veces
            if search(j + 1, resto - veces * pesos[j]):
                return True
        m[j] = 0
        return False

    return tuple(m) if search(0, objetivo) else None


def ussp_dp(pesos: Sequence[int], objetivo: int, contador: Contador | None = None) -> tuple[int, ...] | None:
    _validar_pesos(pesos, objetivo)
    alcanzable = [False] * (objetivo + 1)
    alcanzable[0] = True
    via = [-1] * (objetivo + 1)
    for j, p in enumerate(pesos):
        if contador is not None:
            contador.tick(objetivo + 1, "celda")
        for s in range(p, objetivo + 1):
            if alcanzable[s - p] and not alcanzable[s]:
                alcanzable[s] = True
                via[s] = j

    if not alcanzable[objetivo]:
        return None
    m = [0] * len(pesos)
    s = objetivo
    while s > 0:
        j = via[s]
        m[j] += 1
        s -= pesos[j]
    return tuple(m)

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