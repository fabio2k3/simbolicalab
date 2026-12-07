from __future__ import annotations

import math
from typing import Callable
from dataclasses import dataclass

from .seleccion_modelo import piso_de_error
from ..nucleo.contador import Contador, PresupuestoAgotado
from ..rs.expresion import Expr, tamano
from ..rs.datos import Datos
from ..rs.error import METRICAS

TOLERANCIA_RELATIVA = 1e-9
MAX_HISTORIAL = 500


@dataclass(frozen=True)
class ResultadoEstocastico:
    expresion: Expr | None
    error: float
    tamano: int
    evaluaciones: int                               
    pasos: int                                         
    operaciones: int
    agotado: bool                                  
    historial: tuple[tuple[int, float, int, Expr], ...] 
    semilla: int
    corridas: int = 1                                  


class Evaluador:
    def __init__(self, datos: Datos, metrica: str, contador: Contador, piso: float | None = None) -> None:
        self.datos, self.medir, self.contador = datos, METRICAS[metrica], contador
        self.piso = piso_de_error(datos.ys) if piso is None else piso
        self.memoria: dict[Expr, float] = {}
        self.mejor: Expr | None = None
        self.mejor_error = math.inf
        self.historial: list[tuple[int, float, int, Expr]] = []

    @property
    def evaluaciones(self) -> int:
        return len(self.memoria)

    def error(self, e: Expr) -> float:
        if e not in self.memoria:
            err = self.medir(e, self.datos, self.contador)       
            self.memoria[e] = err
            self._ver(e, err)
        return self.memoria[e]

    def energia(self, e: Expr, parsimonia: float = 0.0) -> float:
        return math.log(max(min(self.error(e), 1e300), self.piso)) + parsimonia * tamano(e)

    def _ver(self, e: Expr, err: float) -> None:
        nuevo, actual = max(err, self.piso), max(self.mejor_error, self.piso)
        if self.mejor is None or nuevo < actual * (1 - TOLERANCIA_RELATIVA) or (
                nuevo <= actual * (1 + TOLERANCIA_RELATIVA) and tamano(e) < tamano(self.mejor)):
            self.mejor, self.mejor_error = e, err
            if len(self.historial) < MAX_HISTORIAL:
                self.historial.append((self.contador.total, err, tamano(e), e))

    @property
    def en_el_piso(self) -> bool:
        return self.mejor is not None and self.mejor_error <= self.piso


def resultado(ev: Evaluador, pasos: int, agotado: bool, semilla: int, inicio_ops: int = 0) -> ResultadoEstocastico:
    return ResultadoEstocastico(ev.mejor, ev.mejor_error, tamano(ev.mejor) if ev.mejor is not None else 0, ev.evaluaciones,
                                pasos, ev.contador.total - inicio_ops, agotado, tuple(ev.historial), semilla)



def reiniciar(corrida: Callable[[int, Contador], ResultadoEstocastico], k: int, semilla: int, contador: Contador,
              piso: float, por_corrida: int | None = None) -> ResultadoEstocastico:
    mejor: ResultadoEstocastico | None = None
    pasos = evaluaciones = corridas = 0
    agotado = False
    inicio = contador.total
    historial: list[tuple[int, float, int, Expr]] = []
    for i in range(k):
        sub = contador
        if por_corrida is not None:
            restante = math.inf if contador.limite is None else max(contador.limite - contador.total, 0)
            sub = Contador(int(min(por_corrida, restante)))
        r = corrida(semilla + i, sub)
        corridas += 1
        if por_corrida is not None:
            try:
                contador.tick(sub.total, "corrida")
            except PresupuestoAgotado:
                r = ResultadoEstocastico(r.expresion, r.error, r.tamano, r.evaluaciones, r.pasos, r.operaciones, True,
                                         r.historial, r.semilla)
                
        pasos, evaluaciones = pasos + r.pasos, evaluaciones + r.evaluaciones
        historial += [h for h in r.historial if mejor is None or max(h[1], piso) < max(mejor.error, piso)]
        if r.expresion is not None and (mejor is None or max(r.error, piso) < max(mejor.error, piso) * (1 - TOLERANCIA_RELATIVA)):
            mejor = r
        if mejor is not None and mejor.error <= piso:
            break                                       
        if contador.limite is not None and contador.total >= contador.limite:
            agotado = True                                       
            break

    base = mejor if mejor is not None else r
    return ResultadoEstocastico(base.expresion, base.error, base.tamano, evaluaciones, pasos, contador.total - inicio, agotado,
                                tuple(historial[:MAX_HISTORIAL]), semilla, corridas)