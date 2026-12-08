from __future__ import annotations

import math

from ..nucleo.contrato import Presupuesto, Resultado
from ..nucleo.garantia import Garantia, etiquetar
from ..nucleo.traza import TRAZA_NULA, Traza
from ..tecnicas.busqueda_estocastica import ResultadoEstocastico, reiniciar
from ..tecnicas.recocido import recocido
from ..tecnicas.seleccion_modelo import piso_de_error
from ..rs.datos import Datos
from ..rs.error import METRICAS
from ..rs.expresion import a_cadena
from ..rs.gramatica import Gramatica



def a_resultado(r: ResultadoEstocastico, detalle: dict, piso: float, traza: Traza) -> Resultado:
    for ops, err, tam, e in r.historial:
        traza.emitir("mejora", formula=a_cadena(e), tamano=tam, error=err, operaciones=ops)

    detalle.update({"evaluaciones": r.evaluaciones, "pasos": r.pasos, "corridas": r.corridas, "semilla": r.semilla,
                    "historial": [[ops, err, tam] for ops, err, tam, _ in r.historial],
                    "motivo_de_parada": "piso" if r.expresion is not None and r.error <= piso else
                                        ("presupuesto" if r.agotado else "pasos")})
    
    res = Resultado(r.expresion, r.error if r.expresion is not None else math.inf, r.operaciones, detalle, agotado=r.agotado)
    return etiquetar(res, Garantia.SIN_GARANTIA,
                     motivo="heurística aleatoria: ninguna afirmación sobre su distancia al óptimo; con probabilidad positiva falla")


class SolverRecocido:
    nombre = "recocido"

    def __init__(self, max_tam: int, pasos: int = 2000, T0: float = 1.0, Tf: float = 0.01, parsimonia: float = 0.0,
                 p_puntual: float = 0.5, metrica: str = "ecm", semilla: int = 0, reinicios: int = 1, ops_por_corrida: int | None = None) -> None:
        if max_tam < 1 or pasos < 1 or reinicios < 1:
            raise ValueError("max_tam, pasos y reinicios deben ser al menos 1")
        
        if metrica not in METRICAS:
            raise ValueError(f"métrica desconocida: {metrica!r}; opciones: {sorted(METRICAS)}")
        
        if not 0 < Tf <= T0:
            raise ValueError("las temperaturas deben cumplir 0 < Tf <= T0")
        
        self.max_tam, self.pasos, self.T0, self.Tf, self.parsimonia = max_tam, pasos, T0, Tf, parsimonia
        self.p_puntual, self.metrica, self.semilla, self.reinicios = p_puntual, metrica, semilla, reinicios
        self.ops_por_corrida = ops_por_corrida


    def resolver(self, datos: Datos, gramatica: Gramatica, presupuesto: Presupuesto, traza: Traza | None = None) -> Resultado:
        traza = traza or TRAZA_NULA
        c = presupuesto.nuevo_contador()
        piso = piso_de_error(datos.ys)
        r = reiniciar(lambda s, cont: recocido(datos, gramatica, self.max_tam, self.pasos, self.T0, self.Tf, self.parsimonia,
                                               self.p_puntual, self.metrica, s, cont, piso),
                      self.reinicios, self.semilla, c, piso, self.ops_por_corrida)
        detalle = {"max_tam": self.max_tam, "pasos_pedidos": self.pasos, "T0": self.T0, "Tf": self.Tf,
                   "reinicios_pedidos": self.reinicios, "ops_por_corrida": self.ops_por_corrida, "metrica": self.metrica}
        return a_resultado(r, detalle, piso, traza)