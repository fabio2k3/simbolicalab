"""El mapa de garantías del proyecto (Tema 3, capítulo 23 §12): qué se puede afirmar de cada método y de cada problema.

Dos tablas. La de MÉTODOS dice, para cada solver o algoritmo, qué garantía ofrece por sí mismo, cuál le queda si se agota el
presupuesto, sobre qué espacio vale, cuánto cuesta y de dónde sale. La de PROBLEMAS sigue el formato de la conferencia:
(problema, mejor garantía lograda, primera clase posible si P != NP, de dónde sale).

Solo depende de `Garantia`, así que `comparar` puede consultarlo sin importaciones circulares. Las afirmaciones teóricas se citan
por id; el registro con su fuente y su estado vive en `intratabilidad.afirmaciones`.
"""
from __future__ import annotations

from dataclasses import dataclass

from .garantia import Garantia

E, A, C, S = Garantia.EXACTO, Garantia.APROXIMACION, Garantia.CERTIFICADO, Garantia.SIN_GARANTIA


@dataclass(frozen=True)
class EntradaMapa:
    id: str                              # clave del catálogo ("bb") o del algoritmo ("mochila_fptas")
    metodo: str
    problema: str
    garantia: Garantia                   # lo que ofrece si termina
    si_se_agota: Garantia | None         # lo que ofrece si el presupuesto se agota antes (None: lo mismo que al terminar)
    razon: str | None                    # razón de aproximación declarada, si la hay
    alcance: str                         # sobre qué espacio vale la garantía
    costo: str
    fuente: str
    en_catalogo: bool                    # está en solvers_por_tecnica (o solo existe como algoritmo de la técnica)
    certificable: bool                   # su resultado se puede certificar a posteriori (intratabilidad.aproximacion)
    afirmaciones: tuple[str, ...] = ()   # ids del registro de afirmaciones en que se apoya


METODOS: tuple[EntradaMapa, ...] = (
    EntradaMapa("media", "Media de las etiquetas (línea base)", "Regresión simbólica restringida a constantes", E, S, "1",
                "la mejor función constante: la media minimiza el ECM", "O(N)", "Tema 1 (línea base)", True, False),

    EntradaMapa("fuerza_bruta", "Enumeración exhaustiva por tamaño (el oráculo)", "Regresión simbólica con tamaño acotado", E, S, "1",
                "la mejor expresión de a lo sumo max_tam nodos de la gramática", "Σₛ n[s]·(1 + s·N) = O(ρ^s·s·N), ρ = u + 2√(b·t)",
                "Tema 1 (enumerador); Tema 3, cap. 20 (parámetro fijo)", True, False),
                
    EntradaMapa("dp", "Programación dinámica por tamaño, un representante por firma", "Regresión simbólica con tamaño acotado", E, S, "1",
                "la mejor expresión de a lo sumo max_tam nodos, con ancho=None y sin redondear firmas; con poda por error (ancho) "
                "o redondeo se pierde la garantía (contraejemplo: sqrt(x + 1))",
                "a lo sumo el de la fuerza bruta; depende de las firmas distintas por tamaño", "Tema 2 (programación dinámica)", True, False),

    EntradaMapa("greedy", "Selección golosa hacia adelante de términos de la biblioteca", "Selección de k términos", S, None, None,
                "ninguna razón demostrada; es óptima solo con columnas ortogonales y presupuesto por cardinalidad (matroide uniforme) "
                "y falla en dos_terminos", "O(k²·m·N) sobre la biblioteca ya construida", "Tema 2 (matroides); Tema 3, cap. 21", True, True),

    EntradaMapa("espectral", "Picos de la FFT como términos periódicos", "Regresión simbólica de señales periódicas", S, None, None,
                "señales en rejilla uniforme; propone términos, no busca el óptimo", "O(N log N) la FFT, más el refinamiento y el ajuste",
                "Tema 2 (FFT)", True, False),

    EntradaMapa("combinado", "Biblioteca de la DP más términos espectrales, goloso y criterio EBIC", "Regresión simbólica", S, None, None,
                "ninguna razón demostrada; certificable contra la biblioteca unión", "DP + FFT + goloso + EBIC", "Tema 2", True, True),
                
    EntradaMapa("bb", "Branch and bound sobre el mejor subconjunto de k términos", "Selección de k términos", E, C, "1",
                "subconjuntos de k términos de la biblioteca tras la reducción; truncado, devuelve lo hallado con una cota inferior global",
                "exponencial en el peor caso; ayuda si n ≫ m o si hay un ajuste exacto (perfil_de_poda), y no ayuda si n < m",
                "Tema 3, cap. 20", True, True),

    EntradaMapa("recocido", "Recocido simulado sobre árboles de expresión", "Regresión simbólica con tamaño acotado", S, None, None,
                "mismo espacio que el enumerador; la tasa de éxito se estima, no se demuestra, y puede ser 0",
                "O(pasos·s·N)", "Tema 3 (heurísticas); cap. 21 (qué no es una aproximación)", True, False),

    EntradaMapa("genetico", "Programación genética sobre árboles de expresión", "Regresión simbólica con tamaño acotado", S, None, None,
                "mismo espacio que el enumerador; la tasa de éxito se estima, no se demuestra, y puede ser 0",
                "O(población·generaciones·s·N)", "Tema 3 (heurísticas); cap. 21", True, False),

    EntradaMapa("aleatorio", "Muestreo uniforme de expresiones (el control)", "Regresión simbólica con tamaño acotado", S, None, None,
                "la vara contra la que se miden las otras heurísticas", "O(pasos·s·N)", "Tema 3 (heurísticas)", True, False),
    EntradaMapa("mochila_dp", "Mochila 0-1: tabla por pesos", "Selección de términos bajo presupuesto (columnas ortogonales)", E, None, "1",
                "sobre la varianza explicada; equivale a la selección real solo con columnas ortogonales", "O(n·W), pseudopolinomial",
                "Tema 3, cap. 20", False, False),

    EntradaMapa("mochila_bb", "Mochila 0-1: branch and bound con cota fraccionaria", "Selección de términos bajo presupuesto (columnas ortogonales)",
                E, None, "1", "sobre la varianza explicada; objetos ordenados por densidad", "exponencial en el peor caso", "Tema 3, cap. 20", False, False),

    EntradaMapa("mochila_fptas", "Mochila 0-1: FPTAS por redondeo de valores", "Selección de términos bajo presupuesto (columnas ortogonales)",
                A, None, "1/(1-ε)", "sobre la varianza explicada, no sobre el error", "O(n³/ε)", "Tema 3, cap. 23 §4-5", False, False),

    EntradaMapa("mochila_golosa", "Mochila 0-1: densidad más el mejor objeto solo", "Selección de términos bajo presupuesto (columnas ortogonales)",
                A, None, "2", "sobre la varianza explicada; resultado clásico, la demostración está en el docstring y no en las conferencias",
                "O(n log n)", "Tema 3 (resultado clásico)", False, False),
)

ALIAS = {"bb_lineal": "bb", "greedy_lineal": "greedy", "dp_tamano": "dp"}    


@dataclass(frozen=True)
class EntradaProblema:
    problema: str
    lograda: str                        
    posible: str | None               
    fuente: str
    afirmaciones: tuple[str, ...] = ()

    @property
    def justa(self) -> bool | None:
        """True si lo logrado es lo mejor posible si P != NP; None si no se sabe."""
        return None if self.posible is None else self.lograda == self.posible


PROBLEMAS: tuple[EntradaProblema, ...] = (
    EntradaProblema("Mochila 0-1", "FPTAS", "FPTAS", "cap. 23, §4-5 y §12"),
    EntradaProblema("Selección de términos bajo presupuesto (columnas ortogonales)", "FPTAS", "FPTAS",
                    "es una mochila: cap. 23 §12 y fase 4 del proyecto"),
    EntradaProblema("Selección de k términos (biblioteca cualquiera)", "exacto exponencial, con certificado a posteriori", None,
                    "cap. 20 y cap. 21; el proyecto no demostró ni encontró una razón de aproximación"),
    EntradaProblema("Regresión simbólica (funciones sin cota de tamaño)", "exacto exponencial, con certificado a posteriori", None,
                    "NP-difícil: Virgolin y Pissis (2022); el proyecto no verificó resultados de inaproximabilidad",
                    ("rs_np_dura", "ussp_np_completo")),
)



def por_id(id: str) -> EntradaMapa:
    for e in METODOS:
        if e.id == id:
            return e
    raise KeyError(f"método desconocido: {id!r}; opciones: {[e.id for e in METODOS]}")


def id_de(nombre: str) -> str | None:
    nombre = ALIAS.get(nombre, nombre)
    return nombre if any(e.id == nombre for e in METODOS) else None


def garantia_efectiva(id: str, agotado: bool, solver: object | None = None) -> Garantia | None:
    e = por_id(id)
    if id == "dp" and solver is not None and (getattr(solver, "ancho", None) is not None or getattr(solver, "cifras", None) is not None):
        return S
    return (e.si_se_agota or e.garantia) if agotado else e.garantia


def clases_presentes() -> set[Garantia]:
    """Las clases de garantía que aparecen en el mapa, ya sea al terminar o al agotarse el presupuesto."""
    return {e.garantia for e in METODOS} | {e.si_se_agota for e in METODOS if e.si_se_agota is not None}


def como_filas() -> list[dict]:
    return [{"id": e.id, "metodo": e.metodo, "problema": e.problema, "garantia": e.garantia.value,
             "si_se_agota": None if e.si_se_agota is None else e.si_se_agota.value, "razon": e.razon, "alcance": e.alcance,
             "costo": e.costo, "fuente": e.fuente, "en_catalogo": e.en_catalogo, "certificable": e.certificable,
             "afirmaciones": list(e.afirmaciones)} for e in METODOS]


def tabla_de_metodos() -> str:
    filas = ["| método | garantía | si se agota | razón | alcance | costo | fuente |", "|---|---|---|---|---|---|---|"]
    for e in METODOS:
        filas.append(f"| {e.id} | {e.garantia.value} | {e.si_se_agota.value if e.si_se_agota else '-'} | {e.razon or '-'} | "
                     f"{e.alcance} | {e.costo} | {e.fuente} |")
    return "\n".join(filas)


def tabla_de_problemas() -> str:
    filas = ["| problema | mejor garantía lograda | primera clase posible si P ≠ NP | ¿justa? | de dónde sale |", "|---|---|---|---|---|"]
    for p in PROBLEMAS:
        justa = {True: "sí", False: "no", None: "no se sabe"}[p.justa]
        filas.append(f"| {p.problema} | {p.lograda} | {p.posible or 'no verificado'} | {justa} | {p.fuente} |")
    return "\n".join(filas)
