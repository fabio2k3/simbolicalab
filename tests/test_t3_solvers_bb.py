import math
import pytest

from simbolicalab.nucleo import Garantia, Presupuesto, Solver, garantia_de
from simbolicalab.tecnicas import benchmarks
from simbolicalab.solvers import SolverGreedy
from simbolicalab.solvers.bb import SolverBB


BENCH = {b.nombre: b for b in benchmarks()}
DOS = BENCH["dos_terminos"]


def test_cumple_el_contrato_de_solver():
    assert isinstance(SolverBB(2, 4), Solver) and SolverBB(2, 4).nombre == "bb_lineal"


@pytest.mark.parametrize("malo", [dict(k=0, max_tam=4), dict(k=2, max_tam=0), dict(k=2, max_tam=4, reduccion="otra"),
                                  dict(k=2, max_tam=4, arranque="otro")])
def test_argumentos_invalidos(malo):
    with pytest.raises(ValueError):
        SolverBB(**malo)


def test_resuelve_donde_el_goloso_falla():
    greedy = SolverGreedy(2, 4).resolver(DOS.datos, DOS.gramatica, Presupuesto())
    r = SolverBB(2, 4).resolver(DOS.datos, DOS.gramatica, Presupuesto())
    assert greedy.error > 1e-3 and r.error < 1e-9
    assert not r.agotado and garantia_de(r) is Garantia.EXACTO
    assert r.detalle["error_incumbente"] is None                             
    assert len(r.detalle["terminos"]) == 2 and r.detalle["brecha"] <= 1e-9
    assert r.detalle["nodos"] <= r.detalle["combinaciones_exhaustivas"]


@pytest.mark.parametrize("nombre", list(BENCH))
def test_nunca_es_peor_que_el_goloso_en_la_misma_biblioteca(nombre):
    b = BENCH[nombre]
    g = SolverGreedy(2, 4).resolver(b.datos, b.gramatica, Presupuesto())
    r = SolverBB(2, 4).resolver(b.datos, b.gramatica, Presupuesto())
    if math.isfinite(g.error) and r.expresion is not None:
        assert r.error <= g.error + 1e-12 * max(1.0, g.error)


def test_el_arranque_goloso_se_usa_y_no_cambia_el_optimo():
    g = SolverGreedy(2, 4).resolver(DOS.datos, DOS.gramatica, Presupuesto())
    a = SolverBB(2, 4, arranque="goloso").resolver(DOS.datos, DOS.gramatica, Presupuesto())
    b = SolverBB(2, 4, arranque="ninguno").resolver(DOS.datos, DOS.gramatica, Presupuesto())
    assert abs(a.error - b.error) < 1e-9
    assert a.detalle["error_goloso"] == pytest.approx(g.error) == pytest.approx(a.detalle["error_incumbente"])
    assert "error_goloso" not in b.detalle and b.detalle["error_incumbente"] is None
    assert a.operaciones > b.operaciones - 1                                  # el goloso se paga; aquí no ahorra nodos


@pytest.mark.parametrize("reduccion", ["ninguna", "paralelas", "base"])
def test_todas_las_reducciones_funcionan(reduccion):
    r = SolverBB(2, 4, reduccion=reduccion).resolver(DOS.datos, DOS.gramatica, Presupuesto())
    assert r.expresion is not None and math.isfinite(r.error)
    assert r.detalle["terminos_tras_reducir"] <= r.detalle["terminos_de_la_biblioteca"]


def test_con_presupuesto_corto_devuelve_lo_hallado_con_su_cota_y_queda_certificado():
    solver = SolverBB(3, 5)
    pleno = solver.resolver(DOS.datos, DOS.gramatica, Presupuesto())
    assert not pleno.agotado
    vistos = set()
    for fraccion in (0.2, 0.5, 0.8, 0.95):
        r = solver.resolver(DOS.datos, DOS.gramatica, Presupuesto(int(pleno.operaciones * fraccion)))
        assert r.agotado
        if r.expresion is not None:
            vistos.add(garantia_de(r))
            assert r.error >= pleno.error - 1e-12
            assert r.detalle["cota_inferior"] <= pleno.error + 1e-8 * max(1.0, pleno.error)
    assert vistos <= {Garantia.CERTIFICADO}


def test_sin_presupuesto_para_la_biblioteca_no_devuelve_nada():
    r = SolverBB(2, 4).resolver(DOS.datos, DOS.gramatica, Presupuesto(10))
    assert r.agotado and r.expresion is None and r.error == math.inf


def test_pedir_mas_terminos_de_los_que_hay_lo_dice():
    r = SolverBB(500, 2).resolver(DOS.datos, DOS.gramatica, Presupuesto())
    assert r.expresion is None and "motivo" in r.detalle