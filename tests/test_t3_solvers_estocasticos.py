import json
import math
import random

import pytest

from simbolicalab.intratabilidad.aleatorios import optimo_exacto
from simbolicalab.nucleo import Garantia, Presupuesto, Solver, Traza, garantia_de
from simbolicalab.rs import Const, Gramatica, Op, Var, error_cuadratico_medio, evaluar, tamano
from simbolicalab.rs.datos import Datos
from simbolicalab.rs.invariantes import bien_formada
from simbolicalab.solvers import SolverFuerzaBruta
from simbolicalab.solvers.aleatorio import SolverAleatorio
from simbolicalab.solvers.genetico import SolverGenetico
from simbolicalab.solvers.recocido import SolverRecocido
from simbolicalab.tecnicas.seleccion_modelo import piso_de_error

G = Gramatica()
X = Var("x")
XS = tuple(float(i) for i in range(1, 9))


def datos(ley, ruido=0.0, semilla=0):
    rng = random.Random(semilla)
    return Datos(xs=XS, ys=tuple(evaluar(ley, {"x": x}) + (rng.gauss(0, ruido) if ruido else 0.0) for x in XS), nombre_x="x", nombre="t")


AGUJA = datos(Op("-", (Op("/", (Const(2.0), X)), Const(2.0))))
RUIDO = datos(Op("-", (Op("*", (X, X)), Const(1.0))), 0.8, 3)
FABRICAS = {
    "recocido": lambda **kw: SolverRecocido(5, pasos=kw.pop("pasos", 400), **kw),
    "genetico": lambda **kw: SolverGenetico(5, poblacion=kw.pop("poblacion", 20), generaciones=kw.pop("generaciones", 15), **kw),
    "aleatorio": lambda **kw: SolverAleatorio(5, pasos=kw.pop("pasos", 400), **kw),
}


@pytest.mark.parametrize("nombre", list(FABRICAS))
def test_cumple_el_contrato_y_se_declara_sin_garantia(nombre):
    s = FABRICAS[nombre]()
    assert isinstance(s, Solver) and s.nombre == nombre
    r = s.resolver(RUIDO, G, Presupuesto())
    assert garantia_de(r) is Garantia.SIN_GARANTIA and "falla" in r.detalle["motivo"]
    assert r.expresion is not None and bien_formada(r.expresion, G) and tamano(r.expresion) <= 5
    assert r.error == pytest.approx(error_cuadratico_medio(r.expresion, RUIDO)) and r.operaciones > 0


@pytest.mark.parametrize("nombre", list(FABRICAS))
def test_es_reproducible_con_la_misma_semilla(nombre):
    a = FABRICAS[nombre](semilla=7).resolver(RUIDO, G, Presupuesto())
    b = FABRICAS[nombre](semilla=7).resolver(RUIDO, G, Presupuesto())
    assert (a.expresion, a.error, a.operaciones, a.detalle) == (b.expresion, b.error, b.operaciones, b.detalle)


@pytest.mark.parametrize("nombre", list(FABRICAS))
def test_el_detalle_es_serializable_y_trae_el_historial(nombre):
    r = FABRICAS[nombre](semilla=1).resolver(RUIDO, G, Presupuesto())
    json.dumps({k: v for k, v in r.detalle.items()})                                 # no lanza: el sitio lo puede enviar
    assert r.detalle["historial"] and r.detalle["historial"][-1][1] == pytest.approx(r.error)
    assert r.detalle["motivo_de_parada"] == "pasos" and r.detalle["corridas"] == 1


@pytest.mark.parametrize("nombre", list(FABRICAS))
def test_emite_un_evento_de_mejora_por_cada_mejora_del_historial(nombre):
    t = Traza()
    r = FABRICAS[nombre](semilla=2).resolver(RUIDO, G, Presupuesto(), t)
    mejoras = [e for e in t.eventos if e.tipo == "mejora"]
    assert len(mejoras) == len(r.detalle["historial"]) and mejoras[-1].datos["error"] == pytest.approx(r.error)
    errores = [e.datos["error"] for e in mejoras]
    assert errores == sorted(errores, reverse=True)


@pytest.mark.parametrize("nombre", list(FABRICAS))
def test_con_presupuesto_agotado_devuelve_lo_mejor_visto(nombre):
    s = FABRICAS[nombre](**({"generaciones": 10 ** 6} if nombre == "genetico" else {"pasos": 10 ** 9}))
    r = s.resolver(RUIDO, G, Presupuesto(2500))
    assert r.agotado and r.detalle["motivo_de_parada"] == "presupuesto" and r.expresion is not None and r.operaciones <= 2501
    nada = FABRICAS[nombre]().resolver(RUIDO, G, Presupuesto(3))
    assert nada.agotado and nada.expresion is None and nada.error == math.inf


@pytest.mark.parametrize("nombre", ["recocido", "genetico"])
def test_al_hallar_la_ley_exacta_se_detiene_con_el_optimo_verificado(nombre):
    kw = {"pasos": 10 ** 6} if nombre == "recocido" else {"generaciones": 10 ** 6}
    halladas = []
    for semilla in range(40):
        r = FABRICAS[nombre](semilla=semilla, **dict(kw)).resolver(AGUJA, G, Presupuesto(40_000))
        if r.error <= piso_de_error(AGUJA.ys):
            halladas.append(r)
            if len(halladas) == 2:
                break
    assert len(halladas) == 2
    assert all(r.detalle["motivo_de_parada"] == "piso" and not r.agotado and r.operaciones < 40_000 for r in halladas)


@pytest.mark.parametrize("nombre", ["recocido", "genetico"])
def test_los_reinicios_con_tope_por_corrida_reparten_el_presupuesto(nombre):
    kw = {"pasos": 10 ** 9} if nombre == "recocido" else {"generaciones": 10 ** 6}
    r = FABRICAS[nombre](reinicios=4, ops_por_corrida=1500, **kw).resolver(RUIDO, G, Presupuesto(100_000))
    assert r.detalle["corridas"] == 4 and r.detalle["reinicios_pedidos"] == 4 and r.detalle["ops_por_corrida"] == 1500
    assert 4 * 1400 <= r.operaciones <= 4 * 1502 and not r.agotado


@pytest.mark.parametrize("nombre,malo", [("recocido", dict(max_tam=0)), ("recocido", dict(max_tam=5, reinicios=0)),
                                         ("recocido", dict(max_tam=5, metrica="otra")), ("recocido", dict(max_tam=5, Tf=2.0, T0=1.0)),
                                         ("genetico", dict(max_tam=5, poblacion=1)), ("genetico", dict(max_tam=5, p_cruce=0.9, p_mutacion=0.5)),
                                         ("genetico", dict(max_tam=5, metrica="otra")), ("aleatorio", dict(max_tam=5, pasos=0)),
                                         ("aleatorio", dict(max_tam=5, metrica="otra"))])
def test_argumentos_invalidos(nombre, malo):
    clase = {"recocido": SolverRecocido, "genetico": SolverGenetico, "aleatorio": SolverAleatorio}[nombre]
    with pytest.raises(ValueError):
        clase(**malo)


def test_ninguna_heuristica_puede_superar_al_optimo_exacto_porque_buscan_en_el_mismo_espacio():
    """La propiedad que hace comparables a la búsqueda exacta y a las aleatorias."""
    opt, _ = optimo_exacto(RUIDO, G, 5)
    assert opt == pytest.approx(SolverFuerzaBruta(5).resolver(RUIDO, G, Presupuesto()).error)
    for nombre in FABRICAS:
        for semilla in range(8):
            r = FABRICAS[nombre](semilla=semilla).resolver(RUIDO, G, Presupuesto())
            assert r.error >= opt * (1 - 1e-9)


def test_la_metrica_relativa_tambien_funciona():
    r = SolverRecocido(5, pasos=150, metrica="relativo", semilla=1).resolver(AGUJA_POSITIVA, G, Presupuesto())
    assert r.expresion is not None and r.detalle["metrica"] == "relativo"


AGUJA_POSITIVA = datos(Op("+", (X, Const(1.0))))