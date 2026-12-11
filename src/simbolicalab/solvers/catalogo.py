from __future__ import annotations

from .aleatorio import SolverAleatorio
from .bb import SolverBB
from .combinado import SolverCombinado
from .espectral import SolverEspectral
from .fuerza_bruta import SolverFuerzaBruta
from .genetico import SolverGenetico
from .greedy import SolverGreedy
from .media import SolverMedia
from .dp import SolverDP
from .recocido import SolverRecocido


def crear_solvers(max_tam: int = 4, k: int = 2, pasos: int = 2000, poblacion: int = 30, generaciones: int = 30, semilla: int = 0) -> dict:
    return {
        "bb": SolverBB(k, max_tam),
        "recocido": SolverRecocido(max_tam, pasos=pasos, semilla=semilla),
        "genetico": SolverGenetico(max_tam, poblacion=poblacion, generaciones=generaciones, semilla=semilla),
        "aleatorio": SolverAleatorio(max_tam, pasos=pasos, semilla=semilla),
    }


def solvers_por_tecnica(max_tam: int = 4, k_goloso: int = 2, m_frecuencias: int = 2, k_max: int = 5, incluir_tema3: bool = False) -> dict:
    solvers = {
        "media": SolverMedia(),
        "fuerza_bruta": SolverFuerzaBruta(max_tam),
        "dp": SolverDP(max_tam),
        "greedy": SolverGreedy(k_goloso, max_tam),
        "espectral": SolverEspectral(m_frecuencias),
        "combinado": SolverCombinado(max_tam, k_max, m_frecuencias=m_frecuencias),
    }

    if incluir_tema3:
        solvers.update(crear_solvers(max_tam, k_goloso))
    return solvers
