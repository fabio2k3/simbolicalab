from __future__ import annotations

import random

from ..nucleo.contador import Contador, PresupuestoAgotado
from ..rs.datos import Datos
from ..rs.gramatica import Gramatica
from ..rs.expresion import Expr
from ..rs.espacio import contar_por_size
from .busqueda_estocastica import Evaluador, ResultadoEstocastico, resultado
from .arboles_aleatorios import cruzar, muestrear_hasta, vecino

class Genetica:
    """La corrida es una clase con ganchos para poder plantar errores (ver variantes_aleatorios)."""

    def __init__(self, datos: Datos, g: Gramatica, max_tam: int, poblacion: int = 40, generaciones: int = 30, torneo: int = 3,
                 p_cruce: float = 0.7, p_mutacion: float = 0.25, parsimonia: float = 0.01, elitismo: int = 1,
                 metrica: str = "ecm", semilla: int = 0, contador: Contador | None = None, piso: float | None = None) -> None:
        
        if max_tam < 1 or poblacion < 2 or generaciones < 1 or torneo < 1:
            raise ValueError("max_tam, generaciones y torneo deben ser al menos 1 y la población al menos 2")
        
        if not 0 <= p_cruce <= 1 or not 0 <= p_mutacion <= 1 or p_cruce + p_mutacion > 1:
            raise ValueError("p_cruce y p_mutacion deben estar en [0, 1] y sumar a lo sumo 1")
        
        if not 0 <= elitismo < poblacion or parsimonia < 0:
            raise ValueError("el elitismo debe ser menor que la población y la parsimonia no negativa")
        
        self.datos, self.g, self.max_tam = datos, g, max_tam
        self.poblacion, self.generaciones, self.torneo = poblacion, generaciones, torneo
        self.p_cruce, self.p_mutacion, self.parsimonia, self.elitismo, self.semilla = p_cruce, p_mutacion, parsimonia, elitismo, semilla
        self.contador = contador if contador is not None else Contador()
        self.rng = random.Random(semilla)
        self.conteos = contar_por_size(g, max_tam)
        self.ev = Evaluador(datos, metrica, self.contador, piso)

  
    def seleccionar(self, pob: list[tuple[float, Expr]]) -> Expr:
        """Torneo: el de menor energía entre `torneo` elegidos al azar."""
        return min((self.rng.choice(pob) for _ in range(self.torneo)), key=lambda p: p[0])[1]

    def cruce(self, a: Expr, b: Expr) -> list[Expr]:
        return cruzar(a, b, self.rng, self.max_tam)

    def mutacion(self, e: Expr) -> Expr:
        return vecino(e, self.g, self.rng, self.max_tam, self.conteos)


    def _con_energia(self, e: Expr) -> tuple[float, Expr]:
        return self.ev.energia(e, self.parsimonia), e

    def correr(self) -> ResultadoEstocastico:
        inicio, producidos, agotado = self.contador.total, 0, False
        try:
            pob = [self._con_energia(muestrear_hasta(self.g, self.max_tam, self.rng, self.conteos)) for _ in range(self.poblacion)]
            producidos = self.poblacion
            for _ in range(self.generaciones):
                if self.ev.en_el_piso:
                    break                                    
                pob.sort(key=lambda p: p[0])
                nueva = pob[: self.elitismo]
                while len(nueva) < self.poblacion and not self.ev.en_el_piso:
                    self.contador.tick(1, "individuo")
                    r = self.rng.random()
                    if r < self.p_cruce:
                        hijos = self.cruce(self.seleccionar(pob), self.seleccionar(pob)) or [self.seleccionar(pob)]
                        hijo = self.rng.choice(hijos)
                    elif r < self.p_cruce + self.p_mutacion:
                        hijo = self.mutacion(self.seleccionar(pob))
                    else:
                        hijo = self.seleccionar(pob)
                    nueva.append(self._con_energia(hijo))
                    producidos += 1
                pob = nueva
        except PresupuestoAgotado:
            agotado = True
        return resultado(self.ev, producidos, agotado, self.semilla, inicio)


def programacion_genetica(datos: Datos, g: Gramatica, max_tam: int, poblacion: int = 40, generaciones: int = 30, torneo: int = 3,
                          p_cruce: float = 0.7, p_mutacion: float = 0.25, parsimonia: float = 0.01, elitismo: int = 1,
                          metrica: str = "ecm", semilla: int = 0, contador: Contador | None = None,
                          piso: float | None = None) -> ResultadoEstocastico:
    return Genetica(datos, g, max_tam, poblacion, generaciones, torneo, p_cruce, p_mutacion, parsimonia, elitismo, metrica,
                    semilla, contador, piso).correr()



def busqueda_aleatoria(datos: Datos, g: Gramatica, max_tam: int, pasos: int, metrica: str = "ecm", semilla: int = 0,
                       contador: Contador | None = None, piso: float | None = None) -> ResultadoEstocastico:
    c = contador if contador is not None else Contador()
    rng, conteos = random.Random(semilla), contar_por_size(g, max_tam)
    ev = Evaluador(datos, metrica, c, piso)
    inicio, hechos, agotado = c.total, 0, False
    try:
        for _ in range(pasos):
            if ev.en_el_piso:
                break
            c.tick(1, "paso")
            ev.error(muestrear_hasta(g, max_tam, rng, conteos))
            hechos += 1
    except PresupuestoAgotado:
        agotado = True
    return resultado(ev, hechos, agotado, semilla, inicio)