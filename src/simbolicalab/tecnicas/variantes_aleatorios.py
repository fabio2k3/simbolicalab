from __future__ import annotations

import math
from .arboles_aleatorios import cruzar, vecino
from ..rs.expresion import Expr
from .recocido import Recocido
from .genetica import Genetica



class RecocidoDevuelveElUltimo(Recocido):
    def elegida(self, actual: Expr) -> Expr | None:
        return actual


class RecocidoAceptacionInvertida(Recocido):
    def aceptar(self, delta: float, T: float) -> bool:
        return delta > 0 or self.rng.random() < math.exp(-min(-delta / T, 700.0))


class RecocidoSinLimiteDeTamano(Recocido):
    def proponer(self, e: Expr) -> Expr:
        return vecino(e, self.g, self.rng, self.max_tam + 4, self.conteos, self.p_puntual)


class GeneticaTorneoAlReves(Genetica):
    def seleccionar(self, pob: list[tuple[float, Expr]]) -> Expr:
        return max((self.rng.choice(pob) for _ in range(self.torneo)), key=lambda p: p[0])[1]


class GeneticaCruceSinLimite(Genetica):
    def cruce(self, a: Expr, b: Expr) -> list[Expr]:
        return cruzar(a, b, self.rng, 10 ** 6)