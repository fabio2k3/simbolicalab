import json
from fractions import Fraction

import pytest

from simbolicalab.intratabilidad import ids_desconocidos, obtener, resumen_por_estado
from simbolicalab.nucleo import (METODOS, PROBLEMAS, EntradaProblema, Garantia, Presupuesto, clases_presentes, como_filas, garantia_de,
                                 garantia_efectiva, id_de, por_id, tabla_de_metodos, tabla_de_problemas)
from simbolicalab.solvers import SolverDP, SolverFuerzaBruta, solvers_por_tecnica
from simbolicalab.solvers.bb import SolverBB
from simbolicalab.tecnicas import benchmarks, biblioteca_armonica, datos_armonicos, resolver_con_mochila

BENCH = {b.nombre: b for b in benchmarks()}
CATALOGO = solvers_por_tecnica(incluir_tema3=True)



def test_las_cuatro_clases_de_garantia_aparecen_en_el_mapa():
    assert clases_presentes() == set(Garantia)


def test_los_ids_son_unicos_y_el_mapa_coincide_con_el_catalogo():
    ids = [e.id for e in METODOS]
    assert len(ids) == len(set(ids))
    assert {e.id for e in METODOS if e.en_catalogo} == set(CATALOGO)           


def test_el_nombre_de_cada_solver_se_resuelve_a_su_id():
    for clave, solver in CATALOGO.items():
        assert id_de(clave) == clave and id_de(solver.nombre) == clave
    assert id_de("no_existe") is None
    with pytest.raises(KeyError, match="opciones"):
        por_id("no_existe")


def test_las_reglas_internas_de_cada_entrada():
    for e in METODOS:
        assert e.alcance and e.costo and e.fuente and e.problema and e.metodo
        if e.garantia is Garantia.APROXIMACION:
            assert e.razon is not None                                      
        if e.garantia is Garantia.SIN_GARANTIA:
            assert e.razon is None                                           
        if e.garantia is Garantia.EXACTO:
            assert e.razon == "1"
        assert e.si_se_agota is None or e.si_se_agota in (Garantia.SIN_GARANTIA, Garantia.CERTIFICADO)


def test_solo_se_declara_certificable_lo_que_el_certificador_sabe_certificar():
    from simbolicalab.intratabilidad import terminos_del_solver
    b = BENCH["kepler_real"]
    for e in METODOS:
        if not e.en_catalogo:
            assert not e.certificable
            continue
        try:
            terminos_del_solver(CATALOGO[e.id], b.datos, b.gramatica)
            sabe = True
        except TypeError:
            sabe = False
        assert e.certificable == sabe, e.id


def test_ninguna_fila_se_apoya_en_algo_que_no_este_publicado():
    """El sitio presenta como hecho solo lo publicado: un preprint o un manuscrito no puede sostener una fila del mapa."""
    citadas = {i for e in METODOS for i in e.afirmaciones} | {i for p in PROBLEMAS for i in p.afirmaciones}
    assert citadas and not ids_desconocidos(citadas)
    assert all(obtener(i).es_hecho for i in citadas)
    assert resumen_por_estado() == {"publicada": 2, "preprint": 1, "manuscrito": 1}



def test_la_garantia_efectiva_distingue_terminar_de_quedarse_sin_presupuesto():
    assert garantia_efectiva("bb", agotado=False) is Garantia.EXACTO and garantia_efectiva("bb", agotado=True) is Garantia.CERTIFICADO
    assert garantia_efectiva("fuerza_bruta", False) is Garantia.EXACTO and garantia_efectiva("fuerza_bruta", True) is Garantia.SIN_GARANTIA
    assert garantia_efectiva("greedy", False) is garantia_efectiva("greedy", True) is Garantia.SIN_GARANTIA


def test_una_dp_con_poda_o_con_firmas_redondeadas_deja_de_ser_exacta():
    assert garantia_efectiva("dp", False, SolverDP(4)) is Garantia.EXACTO
    assert garantia_efectiva("dp", False, SolverDP(4, ancho=3)) is Garantia.SIN_GARANTIA
    assert garantia_efectiva("dp", False, SolverDP(4, cifras=3)) is Garantia.SIN_GARANTIA


@pytest.mark.parametrize("clave", ["bb", "recocido", "genetico", "aleatorio"])
def test_lo_que_el_solver_declara_de_si_mismo_coincide_con_el_mapa(clave):
    b = BENCH["dos_terminos"]
    r = CATALOGO[clave].resolver(b.datos, b.gramatica, Presupuesto())
    assert garantia_de(r) is garantia_efectiva(clave, r.agotado, CATALOGO[clave])


def test_el_branch_and_bound_truncado_declara_lo_que_dice_el_mapa():
    b = BENCH["kepler_sintetico"]
    solver = SolverBB(2, 4)
    pleno = solver.resolver(b.datos, b.gramatica, Presupuesto())
    corto = solver.resolver(b.datos, b.gramatica, Presupuesto(int(pleno.operaciones * 0.9)))
    assert pleno.agotado is False and garantia_de(pleno) is garantia_efectiva("bb", False)
    assert corto.agotado is True and garantia_de(corto) is garantia_efectiva("bb", True) is Garantia.CERTIFICADO


def test_la_fuerza_bruta_sin_presupuesto_ya_no_es_exacta_y_el_mapa_lo_sabe():
    b = BENCH["dos_terminos"]
    r = SolverFuerzaBruta(4).resolver(b.datos, b.gramatica, Presupuesto(2000))
    assert r.agotado and garantia_efectiva("fuerza_bruta", r.agotado) is Garantia.SIN_GARANTIA


def _razon_del_mapa(texto, eps):
    return 1 / (1 - eps) if texto == "1/(1-ε)" else float(texto)


def test_los_algoritmos_de_la_mochila_declaran_lo_que_dice_el_mapa():
    lib = biblioteca_armonica(24, 4)
    cols, pesos = [t.columna for t in lib], [t.costo for t in lib]
    y = list(datos_armonicos(24, 0.5, {1: 2.0, 3: 1.0}, {2: 1.5}, 0.05, 1).ys)
    eps = Fraction(1, 4)
    for id, metodo in (("mochila_dp", "dp"), ("mochila_bb", "bb"), ("mochila_fptas", "fptas"), ("mochila_golosa", "golosa")):
        r = resolver_con_mochila(cols, y, pesos, 10, metodo, eps if metodo == "fptas" else None)
        entrada = por_id(id)
        assert r.garantia is entrada.garantia
        assert r.razon == pytest.approx(_razon_del_mapa(entrada.razon, float(eps)))  


def test_la_razon_del_fptas_del_mapa_es_la_de_la_conferencia():
    assert por_id("mochila_fptas").razon == "1/(1-ε)" and _razon_del_mapa("1/(1-ε)", 0.5) == 2.0


def test_una_fila_de_problemas_es_justa_solo_si_lo_logrado_es_lo_posible():
    assert EntradaProblema("p", "FPTAS", "FPTAS", "f").justa is True
    assert EntradaProblema("p", "PTAS", "FPTAS", "f").justa is False
    assert EntradaProblema("p", "exacto exponencial", None, "f").justa is None



def test_el_mapa_es_serializable_y_las_tablas_tienen_todas_las_filas():
    filas = como_filas()
    assert len(filas) == len(METODOS) and json.loads(json.dumps(filas)) == filas
    assert {f["garantia"] for f in filas} | {f["si_se_agota"] for f in filas} >= {g.value for g in Garantia}
    md = tabla_de_metodos().splitlines()
    assert len(md) == 2 + len(METODOS) and md[0].startswith("| método |")
    assert all(f"| {e.id} |" in tabla_de_metodos() for e in METODOS)


def test_el_mapa_de_problemas_sigue_el_formato_de_la_conferencia():
    assert [p.justa for p in PROBLEMAS] == [True, True, None, None]              
    md = tabla_de_problemas()
    assert "primera clase posible si P ≠ NP" in md and md.count("no se sabe") == 2 and md.count("| sí |") == 2
    assert "Virgolin y Pissis" in md and "no verificado" in md
