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
        notas=("La reducción usa funciones c + sum_j x_j * m_j (c real, m_j entero no negativo) y dos observaciones; "
               "la segunda, con todas las variables y la etiqueta en 0, fuerza c = 0. La formulación exacta de las "
               "primitivas se revisa al implementar la Fase 2."),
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

