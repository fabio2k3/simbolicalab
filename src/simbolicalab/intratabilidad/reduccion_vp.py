from __future__ import annotations

from .rs_lineal import FuncionLineal, InstanciaRSLineal, decidir
from ..nucleo.contador import Contador

from typing import Sequence

def _validar(w: Sequence[int], t: int) -> None:
    if len(w) == 0 or not all(isinstance(p, int) and p >= 1 for p in w):
        raise ValueError("se necesita al menos un peso, y todos deben ser enteros positivos")
    if not isinstance(t, int) or t < 1:
        raise ValueError("el objetivo debe ser un entero positivo")


def reducir(w: Sequence[int], t: int, con_constante: bool = False) -> InstanciaRSLineal:
    _validar(w, t)
    fila = tuple(w)
    if not con_constante:
        return InstanciaRSLineal((fila,), (t,), con_constante=False)
    return InstanciaRSLineal((fila, (0,) * len(fila)), (t, 0), con_constante=True)


def hojas_maximas(w: Sequence[int], t: int) -> int:
    _validar(w, t)
    return t // min(w)


def codificar(m: Sequence[int]) -> FuncionLineal:
    return FuncionLineal(tuple(m))


def decodificar(f: FuncionLineal, w: Sequence[int], t: int) -> tuple[int, ...]:
    _validar(w, t)
    if f.c != 0:
        raise ValueError("un certificado de pérdida cero tiene c = 0")
    if sum(p * mj for p, mj in zip(w, f.m)) != t:
        raise ValueError("el certificado no suma el objetivo")
    return f.m


def resolver_ussp_con_rs(w: Sequence[int], t: int, con_constante: bool = False, contador: Contador | None = None) -> tuple[int, ...] | None:
    inst = reducir(w, t, con_constante)
    r = decidir(inst, hojas_maximas(w, t), contador)
    return decodificar(r.funcion, w, t) if r.respuesta else None