from __future__ import annotations

import time
import enum
import random
from fractions import Fraction
from dataclasses import dataclass

from ..nucleo_api import (Contexto, Param, Params, endpoint, param_max_eventos, param_presupuesto, param_semilla, traza_a_datos)
from ...rs import Const, Op, Var


class _Color(enum.Enum):
    ROJO = "rojo"


@dataclass
class _Punto:
    x: float
    y: float


@endpoint("_prueba_ejemplo", "auxiliar", "Pruebas", "Ejemplo con todos los tipos",
          "Endpoint de ejemplo: usa un parámetro de cada tipo, cuenta operaciones y emite una traza.",
          [Param("n", "int", 3, 1, 10, etiqueta="n"), Param("x", "float", 1.5, -10, 10),
           Param("texto", "str", "hola", max_largo=20), Param("activo", "bool", True),
           Param("modo", "enum", "a", opciones=("a", "b")),
           Param("valores", "lista", [1, 2], 0, 100, elemento="int", max_items=5),
           Param("puntos", "csv", None, opcional=True, min_items=2, max_items=50),
           Param("f", "expr", "x + 1", opciones=("x",)),
           param_presupuesto(1000, 10_000), param_max_eventos(5)],
          cuenta_operaciones=True)

def _ejemplo(p: Params, ctx: Contexto) -> dict:
    c = ctx.contador(p.presupuesto)
    tz = ctx.traza(p.max_eventos)
    total = 0
    for i in range(p.n):
        c.tick(2, "suma")
        total += i
        tz.emitir("paso", i=i, acumulado=total)
    return {"suma": total, "eco": {"x": p.x, "valores": list(p.valores)}, "traza": traza_a_datos(tz)}


@endpoint("_prueba_lento", "auxiliar", "Pruebas", "Cálculo lento", "Ocupa la CPU durante `segundos` (prueba del 504).",
          [Param("segundos", "float", 0.1, 0.0, 120.0)])
def _lento(p: Params, ctx: Contexto) -> dict:
    fin = time.perf_counter() + p.segundos
    while time.perf_counter() < fin:
        pass
    return {"dormido": p.segundos}


@endpoint("_prueba_azar", "auxiliar", "Pruebas", "Azar determinista", "Lista pseudoaleatoria reproducible por semilla.",
          [param_semilla(), Param("n", "int", 5, 1, 100)])
def _azar(p: Params, ctx: Contexto) -> dict:
    rng = random.Random(p.semilla)
    return {"valores": [rng.random() for _ in range(p.n)]}


@endpoint("_prueba_error", "auxiliar", "Pruebas", "Error interno", "Lanza una excepción con un mensaje secreto.")
def _error(p: Params, ctx: Contexto) -> dict:
    raise RuntimeError("secreto-interno-no-debe-salir")


@endpoint("_prueba_valor", "auxiliar", "Pruebas", "ValueError del paquete", "Lanza ValueError (entrada inválida, 422).")
def _valor(p: Params, ctx: Contexto) -> dict:
    raise ValueError("el conjunto de datos no puede estar vacío")


@endpoint("_prueba_serializacion", "auxiliar", "Pruebas", "Tipos exóticos", "Devuelve tipos que `limpiar` debe convertir.")
def _serial(p: Params, ctx: Contexto) -> dict:
    e = Op("+", (Var("x"), Const(1.0)))
    return {"entero_enorme": 2**80, "entero_seguro": 2**40, "nan": float("nan"), "inf": float("inf"),
            "fraccion": Fraction(1, 3), "conjunto": {3, 1, 2}, "tupla": (1, 2), "enum": _Color.ROJO,
            "dataclass": _Punto(1.0, 2.0), "expr": e, "claves": {1: "a", (1, 2): "b", e: "c"},
            "frozenset": frozenset({"b", "a"}), "complejo": 1 + 2j}
