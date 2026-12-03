from __future__ import annotations

import math
from math import comb
from dataclasses import replace

from ..nucleo.contador import PresupuestoAgotado
from ..nucleo.contrato import Presupuesto, Resultado
from ..nucleo.garantia import Garantia, etiquetar
from ..nucleo.traza import TRAZA_NULA, Traza
from ..tecnicas.ajuste_lineal import minimos_cuadrados, seleccion_hacia_adelante
from ..tecnicas.bb_seleccion import bb_seleccion
from ..tecnicas.biblioteca import REDUCCIONES, biblioteca_de_terminos, reducir_biblioteca
from ..rs.datos import Datos
from ..rs.expresion import a_cadena
from ..rs.gramatica import Gramatica
from .greedy import combinacion_lineal


ARRANQUES = ("goloso", "ninguno")


class SolverBB:
    nombre = "bb_lineal"

    def __init__(self, k: int, max_tam: int, reduccion: str = "paralelas", cifras: int | None = None, tol: float = 1e-9, arranque: str = "ninguno") -> None:
        if k < 1:
            raise ValueError("k debe ser al menos 1")
        if max_tam < 1:
            raise ValueError("max_tam debe ser al menos 1")
        if reduccion not in REDUCCIONES:
            raise ValueError(f"reducción desconocida: {reduccion!r}; opciones: {REDUCCIONES}")
        if arranque not in ARRANQUES:
            raise ValueError(f"arranque desconocido: {arranque!r}; opciones: {ARRANQUES}")
        self.k, self.max_tam, self.reduccion, self.cifras, self.tol, self.arranque = k, max_tam, reduccion, cifras, tol, arranque

    def resolver(self, datos: Datos, gramatica: Gramatica, presupuesto: Presupuesto, traza: Traza | None = None) -> Resultado:
        traza = traza or TRAZA_NULA
        c = presupuesto.nuevo_contador()
        detalle: dict = {"k": self.k, "max_tam": self.max_tam, "reduccion": self.reduccion, "arranque": self.arranque}

        try:
            terminos, t = biblioteca_de_terminos(datos, gramatica, self.max_tam, self.cifras, c)
            if t.agotado:
                raise PresupuestoAgotado(c.limite or 0, c.total)
            detalle["terminos_de_la_biblioteca"] = len(terminos)
            idx = reducir_biblioteca(terminos, self.reduccion, self.tol, c)
            detalle["terminos_tras_reducir"] = len(idx)
            cols = [terminos[i].columna for i in idx]
            if self.k > len(cols):
                detalle["motivo"] = f"hay {len(cols)} términos y se piden {self.k}"
                return Resultado(None, math.inf, c.total, detalle)
            inicial = None
            if self.arranque == "goloso":
                sel = seleccion_hacia_adelante(cols, datos.ys, self.k, [float(terminos[i].costo) for i in idx], self.tol, c)
                if len(sel.indices) == self.k:
                    inicial = sel.indices
                    detalle["error_goloso"] = sel.error
        except PresupuestoAgotado:
            return Resultado(None, math.inf, c.total, detalle, agotado=True)


        r = bb_seleccion(cols, datos.ys, self.k, tol=self.tol, incumbente=inicial, contador=c)
        detalle.update({"error_incumbente": r.error_inicial, "nodos": r.nodos, "podados": r.podados, "hojas": r.hojas,
                        "combinaciones_exhaustivas": comb(len(cols), self.k), "cota_inferior": r.cota_inferior})
        
        if r.indices is None:
            return Resultado(None, math.inf, c.total, detalle, agotado=r.agotado)

        elegidos = [idx[i] for i in r.indices]
        try:
            coefs, ecm = minimos_cuadrados([terminos[i].columna for i in elegidos], datos.ys, self.tol, c)
        except PresupuestoAgotado:
            coefs, ecm = minimos_cuadrados([terminos[i].columna for i in elegidos], datos.ys, self.tol)
            r = replace(r, agotado=True)
        expr = combinacion_lineal(coefs, [terminos[i].expr for i in elegidos])
        detalle.update({"terminos": [a_cadena(terminos[i].expr) for i in elegidos], "coeficientes": coefs,
                        "brecha": max(ecm - r.cota_inferior, 0.0),
                        "alcance": f"subconjuntos de {self.k} términos de la biblioteca tras la reducción {self.reduccion!r}"})
        
        traza.emitir("mejora", formula=a_cadena(expr), tamano=len(elegidos), error=ecm)
        resultado = Resultado(expr, ecm, c.total, detalle, agotado=r.agotado)
        return etiquetar(resultado, Garantia.CERTIFICADO if r.agotado else Garantia.EXACTO)