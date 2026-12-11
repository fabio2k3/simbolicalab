from .media import SolverMedia
from .fuerza_bruta import SolverFuerzaBruta
from .dp import SolverDP
from .greedy import SolverGreedy
from .espectral import SolverEspectral
from .combinado import SolverCombinado
from .catalogo import solvers_por_tecnica, crear_solvers
from .bb import SolverBB
from .recocido import SolverRecocido
from .genetico import SolverGenetico
from .aleatorio import SolverAleatorio

__all__ = ["SolverMedia", "SolverFuerzaBruta", "SolverDP", "SolverGreedy", "SolverEspectral",
           "SolverCombinado", "solvers_por_tecnica", "SolverBB", "SolverRecocido", "SolverGenetico", 
           "SolverAleatorio", "crear_solvers",]