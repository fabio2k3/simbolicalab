from __future__ import annotations

import random
import math

from ..nucleo.contador import Contador, PresupuestoAgotado
from ..rs.datos import Datos
from ..rs.expresion import Expr, tamano
from ..rs.gramatica import Gramatica
from ..rs.espacio import contar_por_size
from .arboles_aleatorios import muestrear_hasta, vecino
from .busqueda_estocastica import Evaluador, ResultadoEstocastico, resultado


class Recocido:
    def __init__(self, datos: Datos, g: Gramatica, max_tam: int, pasos: int, T0: float = 1.0, Tf: float = 0.01,
                 parsimonia: float = 0.0, p_puntual: float = 0.5, metrica: str = "ecm", semilla: int = 0,
                 contador: Contador | None = None, piso: float | None = None) -> None:
        if max_tam < 1 or pasos < 1:
            raise ValueError("max_tam y pasos deben ser al menos 1")
        
        if not 0 < Tf <= T0:
            raise ValueError("las temperaturas deben cumplir 0 < Tf <= T0")
        
        if not 0 <= p_puntual <= 1 or parsimonia < 0:
            raise ValueError("p_puntual debe estar en [0, 1] y la parsimonia no puede ser negativa")
        
        self.datos, self.g, self.max_tam, self.pasos = datos, g, max_tam, pasos
        self.T0, self.Tf, self.parsimonia, self.p_puntual, self.semilla = T0, Tf, parsimonia, p_puntual, semilla
        self.contador = contador if contador is not None else Contador()
        self.rng = random.Random(semilla)
        self.conteos = contar_por_size(g, max_tam)
        self.ev = Evaluador(datos, metrica, self.contador, piso)


    def temperatura(self, k: int) -> float:
        return self.T0 * (self.Tf / self.T0) ** (k / max(self.pasos - 1, 1))

    def proponer(self, e: Expr) -> Expr:
        return vecino(e, self.g, self.rng, self.max_tam, self.conteos, self.p_puntual)

    def aceptar(self, delta: float, T: float) -> bool:
        return delta <= 0 or self.rng.random() < math.exp(-min(delta / T, 700.0))

    def elegida(self, actual: Expr) -> Expr | None:
        return self.ev.mejor


    def correr(self) -> ResultadoEstocastico:
        inicio, hechos, agotado, actual = self.contador.total, 0, False, None
        try:
            actual = muestrear_hasta(self.g, self.max_tam, self.rng, self.conteos)
            energia = self.ev.energia(actual, self.parsimonia)
            for k in range(self.pasos):
                if self.ev.en_el_piso:
                    break                                    
                self.contador.tick(1, "paso")
                T = self.temperatura(k)
                cand = self.proponer(actual)
                e2 = self.ev.energia(cand, self.parsimonia)
                if self.aceptar(e2 - energia, T):
                    actual, energia = cand, e2
                hechos += 1
        except PresupuestoAgotado:
            agotado = True
        r = resultado(self.ev, hechos, agotado, self.semilla, inicio)
        elegida = self.elegida(actual) if actual is not None else r.expresion
        if elegida is not r.expresion and elegida is not None and elegida in self.ev.memoria:
            return ResultadoEstocastico(elegida, self.ev.memoria[elegida], tamano(elegida), r.evaluaciones, r.pasos,
                                        r.operaciones, r.agotado, r.historial, r.semilla)
        return r


def recocido(datos: Datos, g: Gramatica, max_tam: int, pasos: int, T0: float = 1.0, Tf: float = 0.01, parsimonia: float = 0.0,
             p_puntual: float = 0.5, metrica: str = "ecm", semilla: int = 0, contador: Contador | None = None,
             piso: float | None = None) -> ResultadoEstocastico:
    return Recocido(datos, g, max_tam, pasos, T0, Tf, parsimonia, p_puntual, metrica, semilla, contador, piso).correr()