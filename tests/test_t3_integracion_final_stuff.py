import dataclasses

import pytest

from simbolicalab.nucleo import Presupuesto
from simbolicalab.solvers import SolverDP, SolverFuerzaBruta, SolverMedia, solvers_por_tecnica, crear_solvers
from simbolicalab.tecnicas import Fila, benchmarks, comparar, ganadores

BENCH = {b.nombre: b for b in benchmarks()}
ORIGINALES = ["media", "fuerza_bruta", "dp", "greedy", "espectral", "combinado"]
TEMA3 = ["bb", "recocido", "genetico", "aleatorio"]



def test_por_defecto_el_catalogo_no_cambia():
    """Lo que consume el sitio: las mismas seis claves, en el mismo orden."""
    assert list(solvers_por_tecnica()) == ORIGINALES


def test_con_el_interruptor_se_agregan_los_cuatro_solvers_del_tema_3():
    assert list(solvers_por_tecnica(incluir_tema3=True)) == ORIGINALES + TEMA3
    assert list(crear_solvers()) == TEMA3


def test_los_parametros_del_catalogo_llegan_a_los_solvers_nuevos():
    s = solvers_por_tecnica(max_tam=5, k_goloso=3, incluir_tema3=True)
    assert s["bb"].k == 3 and s["bb"].max_tam == 5 and s["recocido"].max_tam == 5 and s["genetico"].max_tam == 5
    t = crear_solvers(max_tam=6, k=1, pasos=77, poblacion=11, generaciones=3, semilla=9)
    assert t["recocido"].pasos == 77 and t["recocido"].semilla == 9 and t["genetico"].poblacion == 11
    assert t["genetico"].generaciones == 3 and t["aleatorio"].pasos == 77 and t["bb"].k == 1



def test_las_filas_siguen_siendo_construibles_como_antes_y_los_campos_nuevos_son_opcionales():
    f = Fila("b", "s", "x", 1, 0.5, 0.1, None, None, 10, False)                      
    assert f.garantia is None and f.nodos is None and f.cota_inferior is None
    assert [c.name for c in dataclasses.fields(Fila)][-3:] == ["garantia", "nodos", "cota_inferior"]


@pytest.fixture(scope="module")
def filas():
    bs = [BENCH["dos_terminos"]]
    return {f.solver: f for f in comparar(bs, solvers_por_tecnica(incluir_tema3=True), Presupuesto(3_000_000))}


def test_cada_solver_aparece_con_la_garantia_que_dice_el_mapa(filas):
    assert set(filas) == set(ORIGINALES + TEMA3)
    assert all(not f.agotado for f in filas.values())
    esperado = {"media": "exacto", "fuerza_bruta": "exacto", "dp": "exacto", "greedy": "sin_garantia", "espectral": "sin_garantia",
                "combinado": "sin_garantia", "bb": "exacto", "recocido": "sin_garantia", "genetico": "sin_garantia",
                "aleatorio": "sin_garantia"}
    assert {k: f.garantia for k, f in filas.items()} == esperado


def test_solo_el_branch_and_bound_reporta_nodos_y_cota(filas):
    assert filas["bb"].nodos is not None and filas["bb"].nodos > 0 and filas["bb"].cota_inferior is not None
    assert filas["bb"].cota_inferior <= filas["bb"].error + 1e-9
    assert all(f.nodos is None and f.cota_inferior is None for k, f in filas.items() if k != "bb")


def test_quedarse_sin_presupuesto_cambia_la_garantia_de_la_fila():
    f = {x.solver: x for x in comparar([BENCH["dos_terminos"]], {"fuerza_bruta": SolverFuerzaBruta(4)}, Presupuesto(2000))}["fuerza_bruta"]
    assert f.agotado and f.garantia == "sin_garantia"


def test_una_dp_con_poda_aparece_sin_garantia_aunque_se_le_ponga_otro_nombre():
    f = {x.solver: x for x in comparar([BENCH["dos_terminos"]], {"dp": SolverDP(4), "mi_dp_podada": SolverDP(4, ancho=3)},
                                       Presupuesto(3_000_000))}
    assert f["dp"].garantia == "exacto"
    assert f["mi_dp_podada"].garantia == "sin_garantia"   


def test_un_solver_que_el_mapa_no_conoce_queda_sin_etiqueta_y_no_se_inventa_nada():
    class Otro(SolverMedia):
        nombre = "algo_que_no_esta_en_el_mapa"

    f = comparar([BENCH["dos_terminos"]], {"otro": Otro()}, Presupuesto())[0]
    assert f.garantia is None and f.nodos is None and f.cota_inferior is None


def test_los_ganadores_siguen_siendo_el_de_menor_error_con_las_columnas_nuevas(filas):
    g = ganadores(list(filas.values()), fuera_de_muestra=False)
    mejor = min(f.error for f in filas.values())
    empatados = [f for f in filas.values() if f.error <= mejor * (1 + 1e-6) + 1e-12]
    assert g == {"dos_terminos": min(empatados, key=lambda f: (f.operaciones, f.solver)).solver}
    assert "bb" in {f.solver for f in empatados}              
