from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Estado(str, Enum):
    PUBLICADA = "publicada"  
    MANUSCRITO = "manuscrito"     
    PREPRINT = "preprint"        
     
@dataclass(frozen=True)
class Afirmacion:
    id: str
    enunciado: str
    fuente: str
    estado: Estado
    url: str | None
    consultada: str              
    notas: str = ""

    @property
    def es_hecho(self) -> bool:
        return self.estado is Estado.PUBLICADA

    def etiqueta(self) -> str:
        return f"{self.fuente} [{self.estado.value}]"


_LISTA = (
    Afirmacion(
        id="rs_np_dura",
        enunciado=("La regresión simbólica es NP-difícil: la versión de decisión de la suma de subconjuntos no acotada "
                   "se reduce a la versión de decisión de la regresión simbólica."),
        fuente="M. Virgolin y S. P. Pissis, «Symbolic Regression is NP-hard», Transactions on Machine Learning Research, 2022",
        estado=Estado.PUBLICADA,
        url="https://arxiv.org/abs/2207.01018",
        consultada="2026-11-30",
        notas=("Contrastado con el texto del artículo el 2026-11-30. Teorema 1: primitivas {+, x_1..x_k}, epsilon = 0 y una "
               "observación con x_j = w_j, y = t. Corolario 1: con constantes reales libres, funciones c + sum_j m_j x_j y una "
               "segunda observación con todo en 0 que fuerza c = 0. Alcance: el espacio de funciones no tiene cota de tamaño y "
               "el certificado es el vector de multiplicidades (o un DAG); el árbol mediría 2 * sum(m) - 1 nodos, exponencial en "
               "los bits de t. La variante con tamaño de árbol acotado en unario no es la que prueban los autores."),
    ),
    Afirmacion(
        id="ussp_np_completo",
        enunciado="La versión de decisión de la suma de subconjuntos no acotada (USSP-Dec) es NP-completa.",
        fuente="H. Kellerer, U. Pferschy y D. Pisinger, «Introduction to NP-Completeness of knapsack problems», en Knapsack Problems, Springer, 2004",
        estado=Estado.PUBLICADA,
        url=None,
        consultada="2026-11-30",
        notas=("Citada por Virgolin y Pissis; el proyecto no consultó el capítulo directamente. Las conferencias prueban la "
               "versión 0/1 (cap. 19), no la no acotada: ese eslabón queda como resultado citado."),
    ),
    Afirmacion(
        id="rs_np_dura_steiner",
        enunciado=("La regresión simbólica es equivalente a un problema de arborescencia de Steiner con restricción de "
                   "grado, que es NP-difícil; de ahí otra prueba de su NP-dureza."),
        fuente="J. Song y Q. Lu, «Prove Symbolic Regression is NP-hard by Symbol Graph», arXiv:2404.13820, 2024",
        estado=Estado.PREPRINT,
        url="https://arxiv.org/abs/2404.13820",
        consultada="2026-11-30",
        notas="Solo se encontró la versión de arXiv; no se verificó publicación en revista. Ninguna reducción del proyecto se apoya en ella.",
    ),
    Afirmacion(
        id="eth_refutada_2026",
        enunciado="Un manuscrito de octubre de 2026 afirma que la ETH es falsa.",
        fuente="Epílogo de las conferencias del Tema 3, §4 (manuscrito de OpenAI, sin revisión)",
        estado=Estado.MANUSCRITO,
        url=None,
        consultada="2026-11-30",
        notas=("No verificada de forma independiente por el proyecto. Ninguna cota condicionada a ETH o SETH se presenta "
               "como hecho."),
    ),
)


AFIRMACIONES: dict[str, Afirmacion] = {a.id: a for a in _LISTA}

def por_estado(estado: Estado) -> list[Afirmacion]:
    return [a for a in AFIRMACIONES.values() if a.estado is estado]

def obtener(id: str) -> Afirmacion:
    try:
        return AFIRMACIONES[id]
    except KeyError:
        raise KeyError(f"afirmación desconocida: {id!r}; opciones: {sorted(AFIRMACIONES)}") from None

def ids_desconocidos(ids) -> list[str]:
    return [i for i in ids if i not in AFIRMACIONES]


def resumen_por_estado() -> dict[str, int]:
    return {e.value: len(por_estado(e)) for e in Estado}