from __future__ import annotations

from ..rs.datos import Datos
from ..rs.error import METRICAS
from ..rs.gramatica import Gramatica
from ..nucleo.contrato import Presupuesto, Resultado
from ..nucleo.traza import TRAZA_NULA, Traza
from .recocido import a_resultado
from ..tecnicas.busqueda_estocastica import reiniciar
from ..tecnicas.genetica import programacion_genetica
from ..tecnicas.seleccion_modelo import piso_de_error


class SolverGenetico:
    nombre = "genetico"

    def __init__(self, max_tam: int, poblacion: int = 40, generaciones: int = 30, torneo: int = 3, p_cruce: float = 0.7,
                 p_mutacion: float = 0.25, parsimonia: float = 0.01, elitismo: int = 1, metrica: str = "ecm",
                 semilla: int = 0, reinicios: int = 1, ops_por_corrida: int | None = None) -> None:
        if max_tam < 1 or poblacion < 2 or generaciones < 1 or torneo < 1 or reinicios < 1:
            raise ValueError("max_tam, generaciones, torneo y reinicios deben ser al menos 1 y la población al menos 2")
        
        if metrica not in METRICAS:
            raise ValueError(f"métrica desconocida: {metrica!r}; opciones: {sorted(METRICAS)}")
        
        if not 0 <= p_cruce <= 1 or not 0 <= p_mutacion <= 1 or p_cruce + p_mutacion > 1:
            raise ValueError("p_cruce y p_mutacion deben estar en [0, 1] y sumar a lo sumo 1")
        
        if not 0 <= elitismo < poblacion or parsimonia < 0:
            raise ValueError("el elitismo debe ser menor que la población y la parsimonia no negativa")
        
        self.max_tam, self.poblacion, self.generaciones, self.torneo = max_tam, poblacion, generaciones, torneo
        self.p_cruce, self.p_mutacion, self.parsimonia, self.elitismo = p_cruce, p_mutacion, parsimonia, elitismo
        self.metrica, self.semilla, self.reinicios = metrica, semilla, reinicios
        self.ops_por_corrida = ops_por_corrida



    def resolver(self, datos: Datos, gramatica: Gramatica, presupuesto: Presupuesto, traza: Traza | None = None) -> Resultado:
        traza = traza or TRAZA_NULA
        c = presupuesto.nuevo_contador()
        piso = piso_de_error(datos.ys)
        r = reiniciar(lambda s, cont: programacion_genetica(datos, gramatica, self.max_tam, self.poblacion, self.generaciones,
                                                            self.torneo, self.p_cruce, self.p_mutacion, self.parsimonia,
                                                            self.elitismo, self.metrica, s, cont, piso),
                      self.reinicios, self.semilla, c, piso, self.ops_por_corrida)
        
        detalle = {"max_tam": self.max_tam, "poblacion": self.poblacion, "generaciones_pedidas": self.generaciones,
                   "torneo": self.torneo, "p_cruce": self.p_cruce, "p_mutacion": self.p_mutacion,
                   "parsimonia": self.parsimonia, "elitismo": self.elitismo, "reinicios_pedidos": self.reinicios, "ops_por_corrida": self.ops_por_corrida,
                   "metrica": self.metrica}
        
        return a_resultado(r, detalle, piso, traza)