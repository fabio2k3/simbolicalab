from __future__ import annotations

from ..nucleo.contrato import Presupuesto, Resultado
from ..nucleo.traza import TRAZA_NULA, Traza
from ..tecnicas.genetica import busqueda_aleatoria
from ..tecnicas.seleccion_modelo import piso_de_error
from ..rs.datos import Datos
from ..rs.error import METRICAS
from ..rs.gramatica import Gramatica
from .recocido import a_resultado

class SolverAleatorio:
    nombre = "aleatorio"

    def __init__(self, max_tam: int, pasos: int = 2000, metrica: str = "ecm", semilla: int = 0) -> None:
        if max_tam < 1 or pasos < 1:
            raise ValueError("max_tam y pasos deben ser al menos 1")
        
        if metrica not in METRICAS:
            raise ValueError(f"métrica desconocida: {metrica!r}; opciones: {sorted(METRICAS)}")
        
        self.max_tam, self.pasos, self.metrica, self.semilla = max_tam, pasos, metrica, semilla

    def resolver(self, datos: Datos, gramatica: Gramatica, presupuesto: Presupuesto, traza: Traza | None = None) -> Resultado:
        traza = traza or TRAZA_NULA
        c = presupuesto.nuevo_contador()
        piso = piso_de_error(datos.ys)
        r = busqueda_aleatoria(datos, gramatica, self.max_tam, self.pasos, self.metrica, self.semilla, c, piso)
        return a_resultado(r, {"max_tam": self.max_tam, "pasos_pedidos": self.pasos, "metrica": self.metrica}, piso, traza)